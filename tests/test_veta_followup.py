"""規格 v3 維塔三問：玩家用自己的話回答時依語意歸類，聽不出來由維塔追問，最多兩次。"""

from uuid import uuid4

import pytest

from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.demo_story_director import (
    VETA_FOLLOWUP_GIVE_UP,
    VETA_FOLLOWUP_LINES,
    match_typed_story_dialogue,
    veta_followup_proposal,
)
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_action import PlayerAction


def at_veta(node_id: str) -> GameState:
    state = GameState(
        session_id="veta-followup", current_scene_id="veta_source",
        player=PlayerState(player_id="player"), story_phase=StoryPhase.ACT3_FREEDOM,
    )
    state.story_progress.node_id = node_id
    state.story_progress.unlocked_scene_ids.append("veta_source")
    return state


def say(state: GameState, message: str) -> PlayerAction:
    return PlayerAction(
        session_id=state.session_id, action_id=uuid4(), message=message,
        action_mode="dialogue", target_npc_id="veta", expected_state_version=state.state_version,
    )


@pytest.mark.parametrize(
    ("node_id", "message", "expected"),
    [
        ("veta_question_one", "每個生命都有盡頭，所以才珍貴", "veta_q1_each_life"),
        ("veta_question_one", "就算一直輪迴，留下的感情也有意義", "veta_q1_recurring_life"),
        ("veta_question_one", "我覺得生命不會結束也沒關係", "veta_q1_recurring_life"),
        ("veta_question_one", "生命只有一次，但輪迴也很美", None),
        ("veta_question_one", "我不知道", None),
        ("veta_question_two", "那些痛苦也要記得", "veta_q2_remember"),
        ("veta_question_two", "我想讓大家放下過去", "veta_q2_release"),
        ("veta_question_two", "不要忘記任何人", "veta_q2_remember"),
        ("veta_question_two", "記憶可以放下嗎？", None),
    ],
)
def test_veta_answers_are_classified_by_meaning(node_id, message, expected) -> None:
    state = at_veta(node_id)

    matched = match_typed_story_dialogue(say(state, message), state)

    assert (matched.choice_id if matched else None) == expected


def test_veta_asks_twice_then_points_to_the_choices() -> None:
    state = at_veta("veta_question_one")
    lines = []
    for _ in range(4):
        proposal = veta_followup_proposal(say(state, "我還在想"), state)
        lines.append(proposal.proposed_dialogue[0].text if proposal else None)

    assert lines == [
        VETA_FOLLOWUP_LINES["veta_question_one"],
        VETA_FOLLOWUP_LINES["veta_question_one"],
        VETA_FOLLOWUP_GIVE_UP,
        None,
    ]
    assert state.flags["veta_followups"] == {"veta_question_one": 3}


def test_each_question_has_its_own_followup_count() -> None:
    state = at_veta("veta_question_one")
    state.flags["veta_followups"] = {"veta_question_one": 3}
    state.story_progress.node_id = "veta_question_two"

    proposal = veta_followup_proposal(say(state, "我還在想"), state)

    assert proposal.proposed_dialogue[0].text == VETA_FOLLOWUP_LINES["veta_question_two"]


@pytest.mark.parametrize("message", ["妳醒來後世界還在嗎", "為什麼要問我這個", "輪迴是什麼？"])
def test_questions_to_veta_stay_free_dialogue(message) -> None:
    assert veta_followup_proposal(say(at_veta("veta_question_one"), message), at_veta("veta_question_one")) is None


def test_no_followup_during_usurp_countdown() -> None:
    state = at_veta("veta_final_choice")
    state.story_phase = StoryPhase.USURP_COUNTDOWN

    assert veta_followup_proposal(say(state, "我還在想"), state) is None


@pytest.mark.asyncio
async def test_unclear_answer_gets_followup_then_meaning_advances(tmp_path) -> None:
    state = at_veta("veta_question_one")
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'veta-followup.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
        current = await repository.get_state(state.session_id)
        response = await orchestrator.process_turn(say(current, "我還在想"))
        stored = await repository.get_state(state.session_id)
        assert stored.story_progress.node_id == "veta_question_one"
        assert any(line.text == VETA_FOLLOWUP_LINES["veta_question_one"] for line in response.story.dialogue)

        await orchestrator.process_turn(say(stored, "每個生命都有盡頭，所以才珍貴"))
        stored = await repository.get_state(state.session_id)
        assert stored.story_progress.node_id == "veta_question_two"
        assert stored.flags["epilogue_flags"]["answer_q1"]
    finally:
        await engine.dispose()
