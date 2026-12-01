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


class StubJudge:
    def __init__(self, event_done=None, reviewed=True, error=None, axis=0) -> None:
        self.event_done, self.reviewed, self.error, self.axis = event_done, reviewed, error, axis
        self.requests = []

    async def judge(self, request):
        from backend.schemas.api_response import DeltaPayload, NarrativeAIResponse
        self.requests.append(request)
        if self.error:
            raise self.error
        return NarrativeAIResponse(
            scene=request.scene_id, speaker="veta", delta=DeltaPayload(axis=self.axis),
            event_done=self.event_done, event_reviewed=self.reviewed,
        )


async def _veta_turn(tmp_path, node_id: str, message: str, judge):
    state = at_veta(node_id)
    state.axis = 5
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'veta-judge.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None), narrative_judge=judge)
    try:
        current = await repository.get_state(state.session_id)
        response = await orchestrator.process_turn(say(current, message))
        return response, await repository.get_state(state.session_id)
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_narrative_ai_classifies_an_answer_keywords_miss(tmp_path) -> None:
    judge = StubJudge(event_done="回答維塔：生命因只有一次而珍貴", axis=5)

    _, stored = await _veta_turn(tmp_path, "veta_question_one", "人生要是可以一直重新開始，就沒有一刻值得在乎了", judge)

    assert judge.requests[0].legal_event_labels == ["回答維塔：生命因只有一次而珍貴", "回答維塔：延續本身也有價值"]
    assert stored.story_progress.node_id == "veta_question_two"
    assert stored.axis == 5  # 只用來選答案，不套用敘事 AI 的數值


@pytest.mark.parametrize("judge", [StubJudge(event_done=None), StubJudge(event_done="回答維塔：延續本身也有價值", reviewed=False), StubJudge(error=RuntimeError("down"))])
@pytest.mark.asyncio
async def test_unconfirmed_or_failed_judgement_falls_back_to_followup(tmp_path, judge) -> None:
    response, stored = await _veta_turn(tmp_path, "veta_question_one", "大家能一直待在一起就好", judge)

    assert stored.story_progress.node_id == "veta_question_one"
    assert any(line.text == VETA_FOLLOWUP_LINES["veta_question_one"] for line in response.story.dialogue)


@pytest.mark.asyncio
async def test_final_choice_is_never_guessed_by_narrative_ai(tmp_path) -> None:
    judge = StubJudge(event_done="回答維塔：讓維塔繼續長眠")

    _, stored = await _veta_turn(tmp_path, "veta_final_choice", "長眠聽起來很安靜", judge)

    assert judge.requests == []
    assert stored.game_status == "active"
