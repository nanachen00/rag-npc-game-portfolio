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


@pytest.mark.parametrize("npc_id", ["vidalia", "andre", "menmesvento", "dasso", "seth", "syra"])
def test_map_npc_greeting_introduces_the_character(npc_id) -> None:
    profile = CHARACTER_PROFILES[npc_id]

    assert profile.name in profile.greeting


def test_seth_now_gives_his_name_in_the_greeting() -> None:
    assert "別叫我的名字" not in CHARACTER_PROFILES["seth"].greeting


@pytest.mark.asyncio
async def test_first_reply_is_not_prefixed_with_another_introduction(tmp_path) -> None:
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
        assert andre_lines and all("我是安德烈" not in text for text in andre_lines)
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
