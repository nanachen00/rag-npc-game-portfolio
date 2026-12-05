"""Authorized context assembly, timeout, retry, and structured-output validation."""

import asyncio
from collections.abc import Mapping
from typing import Any, Protocol

from pydantic import ValidationError

from backend.content.context_repository import CharacterDefinitionNotFoundError
from backend.content.items import vidalia_page_dialogue_reference
from backend.content.rag_corpus import withheld_dialogue_reply
from backend.generation.gateway import (
    GenerationBudget,
    ModelGateway,
    ModelGatewayPermanentError,
    ModelGatewayResponseRejectedError,
    ModelGatewayTransientError,
    ModelNPCDialogue,
    ModelStoryOutput,
    ModelTurnRequest,
    TurnGuidance,
    TurnGuidanceAction,
)
from backend.orchestration.player_choices import build_player_choices
from backend.rules.state_rules import npc_behavior_mode, npc_trust_tier
from backend.schemas.content import KnowledgeItem, NPCGenerationContext
from backend.schemas.game_state import GameState
from backend.schemas.parsed_action import ParsedAction
from backend.schemas.player_action import ActionMode, PlayerAction
from backend.schemas.player_view import project_navigation
from backend.schemas.story import DialogueLine, OperationType, SpeakerType, StoryProposal


class NPCContextProvider(Protocol):
    async def get_generation_context(
        self,
        session_id: str,
        npc_id: str,
        current_turn: int,
        *,
        scene_id: str | None = None,
        dialogue_query: str | None = None,
    ) -> NPCGenerationContext: ...


class StoryGenerationUnavailableError(RuntimeError):
    """Safe public failure raised when no valid proposal can be obtained."""

    def __init__(self, code: str, attempts: int) -> None:
        self.code = code
        self.attempts = attempts
        super().__init__("Story generation is temporarily unavailable")


def _build_turn_guidance(state: GameState, npc_id: str) -> TurnGuidance:
    """Expose only player-visible objectives and currently legal action labels."""

    navigation = project_navigation(state)
    current_scene = next(
        (scene.display_name for scene in navigation.scenes if scene.current),
        "目前場景",
    )
    candidates = [
        *build_player_choices(state, [], npc_id),
        *build_player_choices(state, []),
    ]
    actions: list[TurnGuidanceAction] = []
    seen_choice_ids: set[str] = set()
    for choice in candidates:
        if choice.choice_id in seen_choice_ids:
            continue
        seen_choice_ids.add(choice.choice_id)
        actions.append(
            TurnGuidanceAction(
                label=choice.label,
                action_mode=choice.action_mode,
            )
        )
    return TurnGuidance(
        objective=navigation.objective,
        scene_name=current_scene,
        available_actions=actions[:8],
    )


class GatewayStoryPlanner:
    """Turn authorized NPC context into a validated untrusted StoryProposal."""

    def __init__(
        self,
        gateway: ModelGateway,
        context_provider: NPCContextProvider,
        *,
        timeout_seconds: float = 15.0,
        max_attempts: int = 2,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")
        if not 1 <= max_attempts <= 3:
            raise ValueError("max_attempts must be between one and three")
        self._gateway = gateway
        self._context_provider = context_provider
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts

    async def propose(
        self,
        action: PlayerAction,
        parsed_action: ParsedAction,
        state: GameState,
        turn_guidance: TurnGuidance | None = None,
        *,
        search_dialogue_knowledge: bool = True,
    ) -> StoryProposal:
        npc_id = action.target_npc_id or "vidalia"
        dialogue_query = (
            action.message
            if search_dialogue_knowledge and action.action_mode == ActionMode.DIALOGUE
            and action.story_choice_id is None
            else None
        )
        try:
            target_context = await self._context_provider.get_generation_context(
                action.session_id,
                npc_id,
                state.turn_count,
                scene_id=state.current_scene_id,
                dialogue_query=dialogue_query,
            )
        except CharacterDefinitionNotFoundError as exc:
            raise StoryGenerationUnavailableError("character_context_missing", 0) from exc

        approved_reply = None
        if dialogue_query is not None:
            approved_reply = withheld_dialogue_reply(
                dialogue_query,
                npc_id=npc_id,
                current_turn=state.turn_count,
                setting_version=target_context.setting_version,
                scene_id=state.current_scene_id,
            )
            if approved_reply is None and target_context.knowledge:
                best_match = target_context.knowledge[0]
                if (
                    best_match.source_kind == "reviewed_rag_corpus"
                    and best_match.epistemic_status == "confirmed"
                ):
                    spoken_reply = best_match.provenance.get("spoken_reply")
                    if isinstance(spoken_reply, str) and spoken_reply.strip():
                        approved_reply = spoken_reply

        if npc_id == "vidalia":
            page_reference = vidalia_page_dialogue_reference(state)
            if page_reference:
                target_context = target_context.model_copy(
                    update={
                        "knowledge": [
                            *target_context.knowledge,
                            KnowledgeItem(
                                knowledge_id="held_item.vidalia_observation_page",
                                subject_key="vidalia_observation_page",
                                content=page_reference,
                                epistemic_status="confirmed",
                                source_kind="player_visible_item",
                                source_id="vidalia_observation_page",
                                acquired_turn=state.turn_count,
                                provenance={
                                    "visibility": "player_owned_item",
                                    "reference_kind": "handwritten_page_text",
                                },
                            ),
                        ]
                    }
                )

        allowed_operations = (
            [OperationType.CHANGE_SCENE]
            if action.action_mode == ActionMode.MOVEMENT
            else [
                OperationType.TRANSFER_ITEM,
                OperationType.ESTABLISH_COMMITMENT,
                OperationType.OFFER_QUEST,
            ]
        )
        if approved_reply is not None:
            allowed_operations = []
        request = ModelTurnRequest(
            session_id=action.session_id,
            turn_number=state.turn_count + 1,
            state_version=state.state_version,
            current_scene_id=state.current_scene_id,
            player_id=state.player.player_id,
            player_inventory=list(state.player.inventory),
            action_message=action.message,
            action_mode=action.action_mode,
            parsed_action=parsed_action,
            target_context=target_context,
            npc_trust=(
                npc_trust_tier(npc_id, state.npc_states[npc_id].relation)
                if npc_id in state.npc_states
                else None
            ),
            npc_mode=(
                npc_behavior_mode(
                    npc_id, state.npc_states[npc_id].relation, state.axis, state.story_phase
                )
                if npc_id in state.npc_states
                else None
            ),
            turn_guidance=turn_guidance or _build_turn_guidance(state, npc_id),
            allowed_operations=allowed_operations,
            generation_budget=GenerationBudget(max_model_calls=self._max_attempts),
        )
        output = await self._generate_valid_output(request)
        if approved_reply is not None:
            output = ModelStoryOutput(
                intent_summary="依據已審核的知識與揭露條件回答。",
                npc_dialogue=[ModelNPCDialogue(text=approved_reply, emotion="calm")],
            )
        return StoryProposal(
            session_id=action.session_id,
            turn_number=state.turn_count + 1,
            intent_summary=output.intent_summary,
            proposed_dialogue=[
                DialogueLine(
                    speaker_type=SpeakerType.NPC,
                    speaker_id=npc_id,
                    speaker_name=target_context.public_profile.get("name", npc_id),
                    text=line.text,
                    emotion=line.emotion,
                )
                for line in output.npc_dialogue
            ],
            event_proposals=output.event_proposals,
        )

    async def _generate_valid_output(self, request: ModelTurnRequest) -> ModelStoryOutput:
        failure_code = "model_unavailable"
        attempts = 0
        for attempts in range(1, self._max_attempts + 1):
            try:
                raw_output = await asyncio.wait_for(
                    self._gateway.generate_story(request),
                    timeout=self._timeout_seconds,
                )
                return self._validate_output(raw_output)
            except TimeoutError:
                failure_code = "model_timeout"
            except ModelGatewayTransientError:
                failure_code = "model_unavailable"
            except ModelGatewayResponseRejectedError as exc:
                raise StoryGenerationUnavailableError(
                    "model_response_rejected", attempts
                ) from exc
            except ModelGatewayPermanentError as exc:
                raise StoryGenerationUnavailableError("model_configuration_error", attempts) from exc
            except ValidationError:
                failure_code = "invalid_model_output"
            except Exception:
                failure_code = "model_unavailable"

        raise StoryGenerationUnavailableError(failure_code, attempts)

    @staticmethod
    def _validate_output(raw_output: Mapping[str, Any]) -> ModelStoryOutput:
        return ModelStoryOutput.model_validate(raw_output)
