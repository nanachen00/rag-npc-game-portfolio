"""場景卡：第一次抵達場景或進入新的一幕時跳出一次，旅人指南可重看目前場景的故事。"""

from uuid import uuid4

import pytest

from backend.content.scene_prologues import SEEN_FLAG, collect_new_prologues
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_action import PlayerAction
from backend.schemas.player_view import project_player_view


def at(scene_id: str, phase: StoryPhase = StoryPhase.ACT1_APPROACHING) -> GameState:
    return GameState(session_id="prologue", current_scene_id=scene_id, player=PlayerState(player_id="player"), story_phase=phase)


def test_new_act_and_new_scene_show_once_act_first() -> None:
    state = at("border_ruins", StoryPhase.ACT2_MIDTERM)

    cards = collect_new_prologues(state)

    assert [card.title for card in cards] == ["第二幕・異象擴散", "邊境廢墟"]
    assert state.flags[SEEN_FLAG] == ["act:Act2_Midterm", "scene:border_ruins"]
    assert collect_new_prologues(state) == []


def test_opening_cards_are_left_to_the_frontend() -> None:
    # 第一幕卡在關掉旅途前導時由前端顯示，回合結束時不再重複跳出
    assert collect_new_prologues(at("minglin")) == []


def test_guide_shows_the_opening_act_and_council() -> None:
    view = project_player_view(at("minglin"))

    assert view.act_story.title == "第一幕・林中的異象"
    assert view.scene_story.title == "平衡議會"


def test_veta_source_opens_the_final_act() -> None:
    cards = collect_new_prologues(at("veta_source", StoryPhase.ACT3_FREEDOM))

    assert "終幕・夢的去向" in [card.title for card in cards]


def test_finished_game_shows_no_card() -> None:
    state = at("lieyi_plains")
    state.game_status = "completed"

    assert collect_new_prologues(state) == []


def test_guide_can_reread_the_current_scene_and_act() -> None:
    view = project_player_view(at("lieyi_plains", StoryPhase.ACT2_MIDTERM))

    assert view.scene_story.title == "烈燚原"
    assert view.act_story.title == "第二幕・異象擴散"


@pytest.mark.asyncio
async def test_travelling_to_fire_plains_returns_its_card_once(tmp_path) -> None:
    state = at("minglin_life_spring")
    state.story_progress.node_id = "ember_route_ready"
    # 正常流程中，前一步讀懂泉面灰燼時已解鎖烈燚原，命脈之泉的卡也已看過
    state.story_progress.unlocked_scene_ids.append("lieyi_plains")
    state.flags[SEEN_FLAG] = ["scene:minglin_life_spring"]
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'prologue.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
        current = await repository.get_state(state.session_id)
        choice = next(c for c in await orchestrator.get_player_choices(state.session_id) if c.choice_id == "enter_lieyi_plains")
        response = await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id, action_id=uuid4(), message=choice.message,
            action_mode=choice.action_mode, target_npc_id=choice.target_npc_id,
            destination_scene_id=choice.destination_scene_id, story_choice_id=choice.choice_id,
            expected_state_version=current.state_version,
        ))
        stored = await repository.get_state(state.session_id)
        assert stored.current_scene_id == "lieyi_plains"
        assert [card.title for card in response.prologues] == ["烈燚原"]
        assert "scene:lieyi_plains" in stored.flags[SEEN_FLAG]
    finally:
        await engine.dispose()
