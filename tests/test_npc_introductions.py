"""NPC 自我介紹寫在招呼語裡：第一次打開對話框就看得到，之後的回覆不再重複介紹。"""

import asyncio
from uuid import uuid4

import httpx
import pytest

from backend.content.characters import CHARACTER_PROFILES
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.alan_chat import AlanModelRequest
from backend.schemas.game_state import GameState, PlayerState
from backend.schemas.player_action import PlayerAction
from gpu_gateway.alan import AlanAdapter
from gpu_gateway.config import DEFAULT_NPC_MODEL_MAP, GatewaySettings


@pytest.mark.parametrize("npc_id", ["vidalia", "menmesvento", "dasso", "seth", "syra"])
def test_map_npc_greeting_introduces_the_character(npc_id) -> None:
    profile = CHARACTER_PROFILES[npc_id]

    assert profile.name in profile.greeting


def test_seth_now_gives_his_name_in_the_greeting() -> None:
    assert "別叫我的名字" not in CHARACTER_PROFILES["seth"].greeting


def test_andre_questions_the_stranger_before_introducing_himself() -> None:
    greeting = CHARACTER_PROFILES["andre"].greeting

    assert "我是安德烈" not in greeting
    assert "你是誰" in greeting


@pytest.mark.asyncio
async def test_andre_introduces_himself_after_the_player_answers(tmp_path) -> None:
    state = GameState(session_id="intro", current_scene_id="minglin", player=PlayerState(player_id="player"))
    state.story_progress.node_id = "minglin_arrival"
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'intro.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
        current = await repository.get_state(state.session_id)
        choice = next(c for c in await orchestrator.get_player_choices(state.session_id) if c.choice_id == "meet_andre")
        response = await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id, action_id=uuid4(), message=choice.message,
            action_mode=choice.action_mode, target_npc_id=choice.target_npc_id,
            destination_scene_id=choice.destination_scene_id, story_choice_id=choice.choice_id,
            expected_state_version=current.state_version,
        ))
        andre_lines = [line.text for line in response.story.dialogue if line.speaker_id == "andre"]
        assert andre_lines and andre_lines[0].startswith("……我是安德烈")
    finally:
        await engine.dispose()


def test_alan_adapter_uses_the_gateway_route_key() -> None:
    seen = {}

    def upstream(request: httpx.Request) -> httpx.Response:
        seen.update(__import__("json").loads(request.content))
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "先找安德烈。"}}]})

    adapter = AlanAdapter(GatewaySettings(npc_model_map=dict(DEFAULT_NPC_MODEL_MAP)), transport=httpx.MockTransport(upstream))
    result = asyncio.run(adapter.generate(AlanModelRequest(
        question="下一步？", scene_name="鳴霖", objective="與安德烈交談",
        available_actions=["與安德烈交談"], tone="calm",
    )))

    assert result.reply == "先找安德烈。"
    assert seen["model"] == "alan-lora"


def test_dasso_answers_only_after_the_player_reports_the_fire() -> None:
    from backend.content.demo_story import available_npc_dialogue_choices

    state = GameState(session_id="dasso", current_scene_id="lieyi_plains", player=PlayerState(player_id="player"))
    labels = lambda: [choice.label for choice in available_npc_dialogue_choices(state, "dasso")]
    refusal = next(choice for choice in available_npc_dialogue_choices(state, "dasso") if choice.label == "詢問聖火")

    assert refusal.response_text == "聖火與長老會的事，我沒有義務要告訴你。"
    assert refusal.aside_text is None and refusal.keep_authored_dialogue
    state.story_progress.completed_choice_ids.append("observe_sacred_fire")
    assert labels() == ["告知達索你觀察到的現象"]
    state.story_progress.completed_choice_ids.append("dasso_tell_observation")
    assert labels() == ["詢問聖火", "詢問長老會"]
    assert all("沒有義務" not in choice.response_text for choice in available_npc_dialogue_choices(state, "dasso"))


def test_seth_tells_his_story_when_the_player_waits() -> None:
    from backend.content.demo_story import available_npc_dialogue_choices

    state = GameState(session_id="seth", current_scene_id="border_ruins", player=PlayerState(player_id="player"))
    ids = lambda npc: [choice.choice_id for choice in available_npc_dialogue_choices(state, npc)]

    assert "seth_wait_for_story" not in ids("seth")
    state.story_progress.completed_choice_ids.append("seth_offer_to_listen")
    assert ids("seth")[-1] == "seth_wait_for_story"
    assert "seth_offer_to_listen" not in ids("seth")
    state.story_progress.completed_choice_ids.append("seth_wait_for_story")
    assert ids("seth") == ["seth_ask_1", "seth_ask_2"]


@pytest.mark.parametrize(
    ("decision", "seth_tone", "syra_tone"),
    [("border_help_both", "grateful", "grateful"), ("border_report", "hostile", "hostile")],
)
def test_border_decision_changes_how_both_fugitives_answer(decision, seth_tone, syra_tone) -> None:
    from backend.content.demo_story import available_npc_dialogue_choices

    state = GameState(session_id="border", current_scene_id="border_ruins", player=PlayerState(player_id="player"))
    state.story_progress.completed_choice_ids.append(decision)

    assert available_npc_dialogue_choices(state, "seth")[0].emotion == seth_tone
    assert available_npc_dialogue_choices(state, "syra")[0].emotion == syra_tone


def test_border_decision_moves_both_relations() -> None:
    from backend.rules.event_rules import EventRules

    assert EventRules.get_event_effect("E2-3_help_both")["relation"] == {"seth": 30, "syra": 30}
    assert EventRules.get_event_effect("E2-3_report")["relation"] == {"seth": -20, "syra": -20}
