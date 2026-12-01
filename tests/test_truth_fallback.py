"""規格 v3 真相時間保底：時間到時保底事件跟著玩家走，任何場景都會出現。"""

from uuid import uuid4

import pytest

from backend.content.demo_story import available_demo_story_choices
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_action import PlayerAction



def at(node_id: str, scene_id: str, phase: StoryPhase, turns: int, *, menmesvento: int = 30, flags=()) -> GameState:
    state = GameState(session_id="fallback", current_scene_id=scene_id, player=PlayerState(player_id="player"), story_phase=phase)
    state.phase_turns = turns
    state.story_progress.node_id = node_id
    state.story_progress.completed_choice_ids = ["border_help_both", "enter_lieyi_plains", "enter_liuchen_valley"]
    state.story_progress.unlocked_scene_ids += ["lieyi_plains", "liuchen_valley", "memory_library", "border_ruins"]
    state.npc_states["menmesvento"].relation = menmesvento
    for flag in flags:
        state.flags[flag] = True
    return state


def choice(state: GameState, choice_id: str):
    return next((c for c in available_demo_story_choices(state) if c.choice_id == choice_id), None)


async def _play(tmp_path, state: GameState, *choice_ids: str) -> GameState:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'fallback.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    for choice_id in choice_ids:
        current = await repository.get_state(state.session_id)
        c = next(c for c in await orchestrator.get_player_choices(state.session_id) if c.choice_id == choice_id)
        await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id,
            action_id=uuid4(),
            message=c.message,
            action_mode=c.action_mode,
            target_npc_id=c.target_npc_id,
            destination_scene_id=c.destination_scene_id,
            story_choice_id=c.choice_id,
            item_use_id=c.item_use_id,
            expected_state_version=current.state_version,
        ))
    return await repository.get_state(state.session_id)


@pytest.mark.parametrize("scene_id", ["lieyi_plains", "liuchen_valley", "minglin_life_spring"])
def test_truth_a_fallback_follows_the_player_after_thirty_turns(scene_id) -> None:
    assert choice(at("demo_complete", scene_id, StoryPhase.ACT2_MIDTERM, 30), "menmesvento_truth_fallback")
    assert not choice(at("demo_complete", scene_id, StoryPhase.ACT2_MIDTERM, 29), "menmesvento_truth_fallback")


def test_truth_a_fallback_respects_the_closed_door() -> None:
    assert not choice(at("demo_complete", "lieyi_plains", StoryPhase.ACT2_MIDTERM, 30, menmesvento=10), "menmesvento_truth_fallback")


def test_fallback_at_its_destination_happens_in_place() -> None:
    found = choice(at("demo_complete", "liuchen_valley", StoryPhase.ACT2_MIDTERM, 30), "menmesvento_truth_fallback")

    assert found.destination_scene_id is None


@pytest.mark.parametrize("scene_id", ["minglin", "lieyi_plains", "memory_library"])
def test_truth_b_fallback_follows_the_player_after_fifteen_turns(scene_id) -> None:
    state = at("memory_truth_a", scene_id, StoryPhase.ACT3_FREEDOM, 15, flags=("truth_a_unlocked",))
    assert choice(state, "follow_syra_to_invasion_archive")
    state.phase_turns = 14
    assert not choice(state, "follow_syra_to_invasion_archive")


@pytest.mark.parametrize("scene_id", ["minglin", "lieyi_plains"])
def test_truth_c_fallback_follows_the_player_after_twenty_turns(scene_id) -> None:
    state = at("memory_truth_ab", scene_id, StoryPhase.ACT3_FREEDOM, 20, flags=("truth_a_unlocked", "truth_b_unlocked"))
    assert choice(state, "question_alan_after_interference")
    state.phase_turns = 19
    assert not choice(state, "question_alan_after_interference")


def test_authored_scene_keeps_a_single_fallback() -> None:
    choices = available_demo_story_choices(at("demo_complete", "minglin", StoryPhase.ACT2_MIDTERM, 30))

    assert [c.choice_id for c in choices].count("menmesvento_truth_fallback") == 1


@pytest.mark.asyncio
async def test_truth_a_fallback_from_fire_plains_reaches_the_blank_page(tmp_path) -> None:
    state = at("demo_complete", "lieyi_plains", StoryPhase.ACT2_MIDTERM, 30)

    stored = await _play(tmp_path, state, "menmesvento_truth_fallback")

    assert stored.current_scene_id == "liuchen_valley"
    assert stored.story_progress.node_id == "memory_truth_a"
    assert stored.truth_level == 1


@pytest.mark.asyncio
async def test_truth_c_fallback_away_from_library_completes_the_truths(tmp_path) -> None:
    state = at("memory_truth_ab", "minglin", StoryPhase.ACT3_FREEDOM, 20, flags=("truth_a_unlocked", "truth_b_unlocked"))
    state.truth_level = 2

    stored = await _play(tmp_path, state, "question_alan_after_interference")

    assert stored.story_progress.node_id == "memory_truths_complete"
    assert stored.truth_level == 3
