"""NPC 第一次開口時自我介紹，只介紹一次；旁觀見證不算見過面。"""

from uuid import uuid4

import pytest

from backend.content.npc_introductions import (
    INTRODUCED_FLAG,
    NPC_INTRODUCTIONS,
    add_npc_introductions,
    record_npc_introductions,
)
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.orchestration.game_orchestrator import GameOrchestrator
from backend.schemas.game_state import GameState, PlayerState
from backend.schemas.player_action import PlayerAction
from backend.schemas.story import DialogueLine, SpeakerType, StoryProposal


def proposal(*lines: DialogueLine) -> StoryProposal:
    return StoryProposal(session_id="intro", turn_number=1, proposed_dialogue=list(lines))


def npc_line(npc_id: str, text: str) -> DialogueLine:
    return DialogueLine(speaker_type=SpeakerType.NPC, speaker_id=npc_id, speaker_name=npc_id, text=text)


def test_every_map_npc_has_an_introduction() -> None:
    assert set(NPC_INTRODUCTIONS) == {"andre", "vidalia", "menmesvento", "dasso", "seth", "syra"}


def test_first_line_gets_the_introduction_once() -> None:
    state = GameState(session_id="intro", player=PlayerState(player_id="player"))

    updated, added = add_npc_introductions(proposal(npc_line("seth", "第一句"), npc_line("seth", "第二句")), state)

    assert added == ["seth"]
    assert updated.proposed_dialogue[0].text == f"{NPC_INTRODUCTIONS['seth']}\n第一句"
    assert updated.proposed_dialogue[1].text == "第二句"
    record_npc_introductions(state, added)
    again, added_again = add_npc_introductions(proposal(npc_line("seth", "下一次")), state)
    assert added_again == []
    assert again.proposed_dialogue[0].text == "下一次"


def test_narrator_alan_and_veta_are_not_introduced() -> None:
    state = GameState(session_id="intro", player=PlayerState(player_id="player"))
    lines = (
        DialogueLine(speaker_type=SpeakerType.NARRATOR, speaker_name="旁白", text="塞特站在廢墟裡。"),
        npc_line("alan", "目標已建立。"),
        npc_line("veta", "回答我。"),
    )

    updated, added = add_npc_introductions(proposal(*lines), state)

    assert added == []
    assert updated.proposed_dialogue == list(lines)


def test_both_fugitives_are_introduced_in_the_same_turn() -> None:
    state = GameState(session_id="intro", player=PlayerState(player_id="player"))

    _, added = add_npc_introductions(proposal(npc_line("seth", "我"), npc_line("syra", "我也是")), state)

    record_npc_introductions(state, added)
    assert state.flags[INTRODUCED_FLAG] == ["seth", "syra"]


class AndreReplies:
    """自由對話用的假模型：安德烈固定回一句話。"""

    async def propose(self, action, _parsed_action, state, _guidance=None) -> StoryProposal:
        return StoryProposal(
            session_id=action.session_id,
            turn_number=state.turn_count + 1,
            proposed_dialogue=[npc_line("andre", "沿著前方的路走，議會庭就在林霧後面。")],
        )


@pytest.mark.asyncio
async def test_andre_introduces_himself_in_the_opening_and_only_once(tmp_path) -> None:
    state = GameState(session_id="intro", current_scene_id="minglin", player=PlayerState(player_id="player"))
    state.story_progress.node_id = "minglin_arrival"
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'intro.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=AndreReplies())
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
        assert andre_lines and andre_lines[0].startswith(NPC_INTRODUCTIONS["andre"])
        stored = await repository.get_state(state.session_id)
        assert stored.flags[INTRODUCED_FLAG] == ["andre"]

        response = await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id, action_id=uuid4(), message="我們接下來要去哪裡？",
            action_mode="dialogue", target_npc_id="andre", expected_state_version=stored.state_version,
        ))
        andre_lines = [line.text for line in response.story.dialogue if line.speaker_id == "andre"]
        assert andre_lines == ["沿著前方的路走，議會庭就在林霧後面。"]
    finally:
        await engine.dispose()
