"""規格 v3 階段三「最高 30 回合」：到達時以目前的真相度直接進入終局。"""

from uuid import uuid4

import pytest

from backend.content.demo_story import ACT3_LIMIT_EXIT_CHOICE_ID, available_demo_story_choices
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_action import PlayerAction


def library_state(phase_turns: int = 30, truth_level: int = 1, **kwargs) -> GameState:
    state = GameState(
        session_id="act3-exit",
        current_scene_id="memory_library",
        player=PlayerState(player_id="player"),
        story_phase=StoryPhase.ACT3_FREEDOM,
        phase_turns=phase_turns,
        truth_level=truth_level,
        **kwargs,
    )
    state.story_progress.node_id = "memory_library_arrival"
    state.story_progress.completed_choice_ids = ["border_help_both", "enter_memory_library_with_map"]
    state.story_progress.unlocked_scene_ids += ["lieyi_plains", "liuchen_valley", "memory_library"]
    return state


def ids(state: GameState) -> list[str]:
    return [choice.choice_id for choice in available_demo_story_choices(state)]


async def _play(tmp_path, state: GameState, *choice_ids: str) -> GameState:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'act3.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    for choice_id in choice_ids:
        current = await repository.get_state(state.session_id)
        choice = next(c for c in await orchestrator.get_player_choices(state.session_id) if c.choice_id == choice_id)
        await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id,
            action_id=uuid4(),
            message=choice.message,
            action_mode=choice.action_mode,
            target_npc_id=choice.target_npc_id,
            destination_scene_id=choice.destination_scene_id,
            story_choice_id=choice.choice_id,
            item_use_id=choice.item_use_id,
            expected_state_version=current.state_version,
        ))
    return await repository.get_state(state.session_id)


def test_exit_appears_only_after_thirty_act3_turns() -> None:
    assert ACT3_LIMIT_EXIT_CHOICE_ID not in ids(library_state(phase_turns=29))
    assert ACT3_LIMIT_EXIT_CHOICE_ID in ids(library_state(phase_turns=30))


def test_exit_is_never_crowded_out_by_other_choices() -> None:
    choices = ids(library_state())

    assert ACT3_LIMIT_EXIT_CHOICE_ID in choices
    assert len([c for c in choices if c != ACT3_LIMIT_EXIT_CHOICE_ID]) >= 1


def test_exit_not_offered_outside_act3_or_where_veta_is_already_reachable() -> None:
    act2 = library_state()
    act2.story_phase = StoryPhase.ACT2_MIDTERM
    countdown = library_state()
    countdown.story_phase = StoryPhase.USURP_COUNTDOWN
    ready = library_state()
    ready.current_scene_id = "minglin"
    ready.story_progress.node_id = "veta_route_ready"

    for state in (act2, countdown, ready):
        assert ACT3_LIMIT_EXIT_CHOICE_ID not in ids(state)


@pytest.mark.asyncio
async def test_exit_enters_veta_with_current_truth_and_closes_truth_endings(tmp_path) -> None:
    state = library_state(truth_level=1)
    state.npc_states["vidalia"].relation = 70
    state.npc_states["menmesvento"].relation = 70
    state.flags["has_dust_token"] = True

    stored = await _play(
        tmp_path, state, ACT3_LIMIT_EXIT_CHOICE_ID, "veta_q1_each_life", "veta_q2_release"
    )

    assert stored.current_scene_id == "veta_source"
    assert stored.truth_level == 1
    assert stored.story_progress.node_id == "veta_final_choice"
    finals = {c for c in ids(stored) if c.startswith("choose_")}
    assert "choose_new_dream" not in finals
    assert "choose_dust_return" not in finals
    assert {"choose_long_sleep", "choose_wake"} <= finals
