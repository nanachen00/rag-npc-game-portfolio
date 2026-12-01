"""規格 v3「關係值的回頭路」：門梅司文托 ≤ 10 閉門不見，作證或安德烈引薦可恢復。"""

from uuid import uuid4

import pytest

from backend.content.demo_story import (
    MENMESVENTO_RECOVERY_CHOICE_ID,
    available_demo_story_choices,
    menmesvento_door_closed,
)
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_action import PlayerAction


def at(node_id: str, scene_id: str, menmesvento: int, andre: int = 20, phase=StoryPhase.ACT3_FREEDOM) -> GameState:
    state = GameState(
        session_id="door", current_scene_id=scene_id, player=PlayerState(player_id="player"), story_phase=phase,
    )
    state.story_progress.node_id = node_id
    state.story_progress.completed_choice_ids = ["border_help_both"]
    state.story_progress.unlocked_scene_ids += ["lieyi_plains", "liuchen_valley", "memory_library"]
    state.npc_states["menmesvento"].relation = menmesvento
    state.npc_states["andre"].relation = andre
    return state


def ids(state: GameState) -> set[str]:
    return {choice.choice_id for choice in available_demo_story_choices(state)}


async def _play(tmp_path, state: GameState, *choice_ids: str) -> GameState:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'door.db'}")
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


def test_door_closes_at_ten_and_opens_above() -> None:
    assert menmesvento_door_closed(at("memory_library_arrival", "memory_library", 10))
    assert not menmesvento_door_closed(at("memory_library_arrival", "memory_library", 11))


@pytest.mark.parametrize(
    ("node_id", "scene_id", "choice_id"),
    [
        ("memory_library_arrival", "memory_library", "inspect_life_death_book"),
        ("memory_truths_complete", "liuchen_valley", "seek_menmesvento_after_truths"),
    ],
)
def test_choices_that_need_him_disappear_while_closed(node_id, scene_id, choice_id) -> None:
    assert choice_id not in ids(at(node_id, scene_id, 10))
    assert choice_id in ids(at(node_id, scene_id, 11))


def test_burial_trial_testimony_stays_open_as_a_way_back() -> None:
    choices = ids(at("burial_trial", "liuchen_valley", 5, phase=StoryPhase.ACT2_MIDTERM))

    assert "testify_for_mummy" in choices


def test_andre_offers_to_reconcile_only_when_closed_and_trusted() -> None:
    assert MENMESVENTO_RECOVERY_CHOICE_ID in ids(at("minglin_briefed", "minglin", 5, andre=60, phase=StoryPhase.ACT1_APPROACHING))
    assert MENMESVENTO_RECOVERY_CHOICE_ID not in ids(at("minglin_briefed", "minglin", 5, andre=59, phase=StoryPhase.ACT1_APPROACHING))
    assert MENMESVENTO_RECOVERY_CHOICE_ID not in ids(at("minglin_briefed", "minglin", 11, andre=60, phase=StoryPhase.ACT1_APPROACHING))


@pytest.mark.asyncio
async def test_andre_reconciliation_brings_him_back_to_twenty(tmp_path) -> None:
    state = at("minglin_briefed", "minglin", 5, andre=60, phase=StoryPhase.ACT1_APPROACHING)

    stored = await _play(tmp_path, state, MENMESVENTO_RECOVERY_CHOICE_ID)

    assert stored.npc_states["menmesvento"].relation == 20
    assert stored.story_progress.node_id == "minglin_briefed"
    assert MENMESVENTO_RECOVERY_CHOICE_ID not in ids(stored)


@pytest.mark.asyncio
async def test_andre_introduction_for_truth_a_also_reopens_the_door(tmp_path) -> None:
    state = at("demo_complete", "minglin", 5, andre=60, phase=StoryPhase.ACT2_MIDTERM)
    assert MENMESVENTO_RECOVERY_CHOICE_ID not in ids(state)  # 已能直接請安德烈引薦，不重複

    stored = await _play(tmp_path, state, "andre_introduces_menmesvento")

    assert stored.npc_states["menmesvento"].relation == 20
    assert stored.truth_level == 1
