"""Provider-neutral model planner timeout, retry, and context-boundary tests."""

import asyncio
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

import pytest

from backend.content.characters import CHARACTER_DEFINITIONS, CHARACTER_PROFILES
from backend.content.context_repository import NPCContextRepository
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.generation.gateway import (
    ModelGatewayPermanentError,
    ModelGatewayResponseRejectedError,
    ModelTurnRequest,
    TurnGuidance,
    TurnGuidanceAction,
)
from backend.generation.planner import GatewayStoryPlanner, StoryGenerationUnavailableError
from backend.schemas.content import NPCGenerationContext
from backend.schemas.game_state import GameState, PlayerState
from backend.schemas.parsed_action import ParsedAction
from backend.schemas.player_action import PlayerAction


class FixedContextProvider:
    async def get_generation_context(
        self, session_id, npc_id, current_turn, *, scene_id=None, dialogue_query=None,
    ):
        return NPCGenerationContext(
            npc_id=npc_id,
            setting_version=1,
            public_profile=CHARACTER_PROFILES["vidalia"].model_dump(mode="json"),
            private_profile={"core_constraint": "Do not invent missing canon."},
            knowledge=[],
            memories=[],
            missing_data=["character_definition_incomplete"],
        )


class SequenceGateway:
    def __init__(self, *results: object) -> None:
        self.results = list(results)
        self.requests: list[ModelTurnRequest] = []

    async def generate_story(self, request: ModelTurnRequest) -> Mapping[str, Any]:
        self.requests.append(request)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def make_inputs() -> tuple[PlayerAction, ParsedAction, GameState]:
    action = PlayerAction(
        session_id="model-session",
        action_id=uuid4(),
        message="你願意交換線索嗎？",
        target_npc_id="vidalia",
        expected_state_version=1,
    )
    parsed = ParsedAction(intent="dialogue", target_ids=["vidalia"])
    state = GameState(
        session_id=action.session_id,
        current_scene_id="minglin",
        player=PlayerState(player_id="player", inventory=["map_fragment"]),
        axis=50,
        truth_level=2,
        flags={"private_secret": True},
    )
    return action, parsed, state


@pytest.mark.parametrize(
    ("npc_id", "scene_id", "message", "expected"),
    [
        ("vidalia", "minglin", "能說說泉水的異象嗎？", ["vidalia.life_spring"]),
        ("vidalia", "minglin", "維達利亞，午餐吃什麼？", []),
        ("vidalia", "minglin", "古卷記下了誰的姓名？", []),
        ("vidalia", "minglin", "維塔醒來，世界真的會消失嗎？", []),
        ("veta", "minglin", "維塔醒來，世界真的會消失嗎？", []),
        ("veta", "veta_source", "維塔醒來，世界真的會消失嗎？", ["veta.awakening"]),
    ],
)
@pytest.mark.asyncio
async def test_free_dialogue_sends_only_matching_revealed_knowledge(
    tmp_path, npc_id, scene_id, message, expected,
) -> None:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'retrieval.db'}")
    try:
        await create_schema(engine)
        context = NPCContextRepository(create_async_session_factory(engine))
        await context.ensure_character_definition(CHARACTER_DEFINITIONS[npc_id])
        draft = "我聽見你的問題了。"
        if npc_id == "vidalia":
            draft = (
                "泉水停止流動是因為維塔改變了輪迴。居民此後只有一條命。"
            )
        gateway = SequenceGateway({
            "intent_summary": "Respond to the player.",
            "npc_dialogue": [{"text": draft}],
            "event_proposals": [],
        })
        planner = GatewayStoryPlanner(gateway, context)
        action, parsed, state = make_inputs()
        action = action.model_copy(update={"message": message, "target_npc_id": npc_id})
        parsed = parsed.model_copy(update={"target_ids": [npc_id]})
        state.current_scene_id = scene_id

        result = await planner.propose(action, parsed, state)

        assert len(gateway.requests) == 1
        sent = gateway.requests[0].target_context
        assert [item.subject_key for item in sent.knowledge] == expected
        if "veta.awakening" not in expected:
            assert "居民此後只有一條命" not in sent.model_dump_json()
        if expected == ["vidalia.life_spring"]:
            assert result.proposed_dialogue[0].text == sent.knowledge[0].provenance["spoken_reply"]
            assert "還不知道兩者是否有關" in result.proposed_dialogue[0].text
        if "維塔醒來" in message and not expected:
            assert "我也不知道維塔醒來後會怎樣" in result.proposed_dialogue[0].text
            assert "只有一條命" not in result.proposed_dialogue[0].text
        if expected == ["vidalia.life_spring"] or ("維塔醒來" in message and not expected):
            assert gateway.requests[0].allowed_operations == []
            assert result.event_proposals == []
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_planner_sends_only_explicit_authorized_context() -> None:
    gateway = SequenceGateway(
        {
            "intent_summary": "Respond cautiously.",
            "npc_dialogue": [{"text": "我會先聽聽你的條件。", "emotion": "cautious"}],
            "event_proposals": [],
        }
    )
    planner = GatewayStoryPlanner(gateway, FixedContextProvider())
    action, parsed, state = make_inputs()
    guidance = TurnGuidance(
        objective="下一步：前往命脈之泉／符石林，繼續調查。",
        scene_name="鳴霖",
        available_actions=[
            TurnGuidanceAction(
                label="前往命脈之泉",
                action_mode="movement",
                destination_scene_id="minglin_life_spring",
            )
        ],
    )

    proposal = await planner.propose(action, parsed, state, guidance)

    assert proposal.session_id == action.session_id
    assert proposal.turn_number == 1
    assert proposal.intent_summary == "Respond cautiously."
    assert proposal.proposed_dialogue[0].speaker_id == "vidalia"
    assert proposal.proposed_dialogue[0].text == "我會先聽聽你的條件。"
    request_json = gateway.requests[0].model_dump_json()
    assert "private_secret" not in request_json
    assert "truth_level" not in request_json
    assert '"axis"' not in request_json
    assert "character_definition_incomplete" in request_json
    assert "map_fragment" in request_json
    assert gateway.requests[0].turn_guidance == guidance
    assert "change_scene" not in gateway.requests[0].allowed_operations

    request_guidance = gateway.requests[0].turn_guidance
    assert request_guidance.scene_name == "鳴霖"
    assert request_guidance.objective == guidance.objective
    assert request_guidance.available_actions == guidance.available_actions


@pytest.mark.asyncio
async def test_movement_request_limits_model_to_scene_change_operation() -> None:
    gateway = SequenceGateway(
        {
            "intent_summary": "Acknowledge the requested movement.",
            "npc_dialogue": [{"text": "我會在這裡等你。"}],
            "event_proposals": [],
        }
    )
    planner = GatewayStoryPlanner(gateway, FixedContextProvider())
    action, _parsed, state = make_inputs()
    action = action.model_copy(
        update={
            "action_mode": "movement",
            "destination_scene_id": "minglin_life_spring",
        }
    )
    parsed = ParsedAction(
        intent="move",
        action_type="movement",
        target_ids=["minglin_life_spring"],
        parameters={"destination_scene_id": "minglin_life_spring"},
    )

    await planner.propose(action, parsed, state)

    assert gateway.requests[0].allowed_operations == ["change_scene"]


@pytest.mark.asyncio
async def test_invalid_output_is_retried_once_then_accepted() -> None:
    gateway = SequenceGateway(
        {"unexpected": "shape"},
        {
            "intent_summary": "Valid second response.",
            "npc_dialogue": [{"text": "第二次輸出有效。"}],
            "event_proposals": [],
        },
    )
    planner = GatewayStoryPlanner(gateway, FixedContextProvider(), max_attempts=2)
    action, parsed, state = make_inputs()

    proposal = await planner.propose(action, parsed, state)

    assert proposal.intent_summary == "Valid second response."
    assert len(gateway.requests) == 2


@pytest.mark.asyncio
async def test_timeout_stops_after_configured_attempts() -> None:
    class NeverReturnsGateway:
        def __init__(self) -> None:
            self.calls = 0

        async def generate_story(self, request):
            self.calls += 1
            await asyncio.Event().wait()

    gateway = NeverReturnsGateway()
    planner = GatewayStoryPlanner(
        gateway,
        FixedContextProvider(),
        timeout_seconds=0.001,
        max_attempts=2,
    )
    action, parsed, state = make_inputs()

    with pytest.raises(StoryGenerationUnavailableError) as error:
        await planner.propose(action, parsed, state)

    assert error.value.code == "model_timeout"
    assert error.value.attempts == 2
    assert gateway.calls == 2


@pytest.mark.asyncio
async def test_permanent_gateway_error_is_not_retried() -> None:
    gateway = SequenceGateway(ModelGatewayPermanentError("bad credentials"))
    planner = GatewayStoryPlanner(gateway, FixedContextProvider(), max_attempts=3)
    action, parsed, state = make_inputs()

    with pytest.raises(StoryGenerationUnavailableError) as error:
        await planner.propose(action, parsed, state)

    assert error.value.code == "model_configuration_error"
    assert error.value.attempts == 1
    assert len(gateway.requests) == 1


@pytest.mark.asyncio
async def test_refused_model_response_is_not_reported_as_configuration_error() -> None:
    gateway = SequenceGateway(ModelGatewayResponseRejectedError("content filter"))
    planner = GatewayStoryPlanner(gateway, FixedContextProvider(), max_attempts=3)
    action, parsed, state = make_inputs()

    with pytest.raises(StoryGenerationUnavailableError) as error:
        await planner.propose(action, parsed, state)

    assert error.value.code == "model_response_rejected"
    assert error.value.attempts == 1
    assert len(gateway.requests) == 1
