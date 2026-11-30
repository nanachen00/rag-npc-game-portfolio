"""終局維塔三問與五個結局（規格 v3「結局判定與終局對話」）。

第 1、2 題只記入尾聲旗標、不加數值；可選結局完全由進入終局時的主軸、
真相度、關係值與旗標決定。新夢要靠對話累積的關係值；一般主軸路線的塵歸
也要累積主軸。進入維塔源頭前的固定立場選項提供離線路線。
"""

from uuid import uuid4

import pytest

from backend.content.demo_story import available_demo_story_choices
from backend.content.ending_epilogue import ending_epilogue_text
from backend.database import create_async_session_factory, create_database_engine, create_schema
from backend.database.repository import SqlAlchemyGameRepository
from backend.generation.rule_based_planner import RuleBasedStoryPlanner
from backend.orchestration.game_orchestrator import GameOrchestrator, NpcUnavailableError
from backend.orchestration.demo_story_director import match_typed_story_dialogue
from backend.schemas.game_state import GameState, PlayerState, StoryPhase
from backend.schemas.player_view import project_navigation
from backend.schemas.player_action import PlayerAction
from backend.schemas.api_response import DeltaPayload, NarrativeAIResponse
from backend.schemas.story import DialogueLine, SpeakerType, StoryProposal


def veta_state(relations=None, axis=0, **flags) -> GameState:
    state = GameState(
        session_id="veta-endings",
        current_scene_id="minglin",
        player=PlayerState(player_id="player"),
        story_phase=StoryPhase.ACT3_FREEDOM,
        truth_level=3,
        axis=axis,
    )
    state.story_progress.node_id = "veta_route_ready"
    state.story_progress.completed_choice_ids = ["border_help_both", "contact_alan_observer"]
    state.story_progress.unlocked_scene_ids += ["lieyi_plains", "liuchen_valley", "memory_library"]
    state.flags.update(flags)
    for npc_id, relation in (relations or {}).items():
        state.npc_states[npc_id].relation = relation
    return state


async def _play(tmp_path, state: GameState, *choice_ids: str) -> GameState:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'veta.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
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
    finally:
        await engine.dispose()


_TO_FINAL_CHOICE = ("enter_veta_source", "veta_q1_each_life", "veta_q2_release")


def final_choices(state: GameState) -> set[str]:
    return {
        choice.choice_id
        for choice in available_demo_story_choices(state)
        if choice.choice_id.startswith("choose_")
    }


def test_final_question_objective_does_not_list_only_some_legal_options() -> None:
    state = veta_state(relations={"vidalia": 60, "menmesvento": 60}, axis=0)
    state.current_scene_id = "veta_source"
    state.story_progress.node_id = "veta_final_choice"
    assert len(available_demo_story_choices(state)) >= 4
    objective = project_navigation(state).objective
    assert "查看目前可選的結局與行動" in objective
    state.story_phase = StoryPhase.USURP_COUNTDOWN
    assert "查看目前可選的結局與行動" in project_navigation(state).objective


@pytest.mark.parametrize(
    ("node_id", "message", "expected"),
    [
        ("veta_question_one", "生命因只有一次而珍貴", "veta_q1_each_life"),
        ("veta_question_two", "記住痛苦，讓它成為見證", "veta_q2_remember"),
        ("veta_final_choice", "我選擇新夢", "choose_new_dream"),
        ("veta_final_choice", "我決定喚醒維塔", "choose_wake"),
        ("veta_final_choice", "我選擇長眠和醒來", None),
        ("veta_final_choice", "我選擇不要醒來", None),
        ("veta_final_choice", "喚醒維塔？", None),
        ("veta_final_choice", "維塔如果醒來會怎樣？", None),
    ],
)
def test_veta_speech_only_matches_one_legal_authored_choice(node_id, message, expected) -> None:
    state = veta_state(relations={"vidalia": 60, "menmesvento": 60}, axis=0)
    state.current_scene_id = "veta_source"
    state.story_progress.node_id = node_id
    action = PlayerAction(
        session_id=state.session_id,
        action_id=uuid4(),
        message=message,
        action_mode="dialogue",
        target_npc_id="veta",
        expected_state_version=state.state_version,
    )
    matched = match_typed_story_dialogue(action, state)
    assert (matched.choice_id if matched else None) == expected


def test_veta_speech_cannot_unlock_unavailable_ending() -> None:
    state = veta_state(relations={"menmesvento": 40}, axis=0)
    state.current_scene_id = "veta_source"
    state.story_progress.node_id = "veta_final_choice"
    action = PlayerAction(
        session_id=state.session_id,
        action_id=uuid4(),
        message="我選擇新夢",
        action_mode="dialogue",
        target_npc_id="veta",
        expected_state_version=state.state_version,
    )
    assert match_typed_story_dialogue(action, state) is None


@pytest.mark.asyncio
async def test_spoken_veta_final_choice_uses_existing_ending_rules(tmp_path) -> None:
    state = veta_state(relations={"vidalia": 60, "menmesvento": 60}, axis=0)
    state.current_scene_id = "veta_source"
    state.story_progress.node_id = "veta_question_one"
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'spoken-ending.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
        for message in ("生命因只有一次而珍貴", "記住痛苦，讓它成為見證", "我選擇新夢"):
            current = await repository.get_state(state.session_id)
            response = await orchestrator.process_turn(PlayerAction(
                session_id=state.session_id,
                action_id=uuid4(),
                message=message,
                action_mode="dialogue",
                target_npc_id="veta",
                expected_state_version=current.state_version,
            ))
        saved = await repository.get_state(state.session_id)
        assert saved.game_status == "completed"
        assert saved.final_ending == "新夢"
        assert saved.axis == 0
        assert response.state.final_ending == "新夢"
    finally:
        await engine.dispose()


def test_burial_trial_outcome_changes_ending_tail_without_changing_scores() -> None:
    state = veta_state(relations={"menmesvento": 40}, axis=0)
    state.game_status = "completed"
    state.final_ending = "長眠"
    state.flags["epilogue_flags"] = {"e2_2_outcome": "testified"}
    saved = ending_epilogue_text(state)
    state.flags["epilogue_flags"]["e2_2_outcome"] = "shattered"
    shattered = ending_epilogue_text(state)
    assert "沒有碎裂" in saved
    assert "碎裂成裂沙者" in shattered
    assert state.axis == 0
    assert state.usurp == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("q2_choice", ["veta_q2_remember", "veta_q2_release"])
async def test_first_two_questions_only_record_epilogue_flags(tmp_path, q2_choice) -> None:
    state = veta_state(relations={"vidalia": 50, "menmesvento": 50}, axis=5)

    stored = await _play(tmp_path, state, "enter_veta_source", "veta_q1_each_life", q2_choice)

    assert stored.story_progress.node_id == "veta_final_choice"
    assert stored.axis == 5
    assert stored.usurp == 0
    assert stored.npc_states["vidalia"].relation == 50
    assert stored.npc_states["menmesvento"].relation == 50
    assert set(stored.flags["epilogue_flags"]) == {"answer_q1", "answer_q2"}


@pytest.mark.asyncio
async def test_both_veta_answers_change_epilogue_without_changing_ending_scores(tmp_path) -> None:
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'epilogue.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    tails = set()
    base_endings = set()
    try:
        for index, (q1, q2) in enumerate((
            ("veta_q1_each_life", "veta_q2_remember"),
            ("veta_q1_each_life", "veta_q2_release"),
            ("veta_q1_recurring_life", "veta_q2_remember"),
            ("veta_q1_recurring_life", "veta_q2_release"),
        )):
            state = veta_state(relations={"menmesvento": 40})
            state.session_id = f"epilogue-{index}"
            state.current_scene_id = "veta_source"
            state.story_progress.node_id = "veta_question_one"
            await repository.create_or_get_session(state)
            final_response = None
            for choice_id in (q1, q2, "choose_long_sleep"):
                current = await repository.get_state(state.session_id)
                choice = next(c for c in await orchestrator.get_player_choices(state.session_id) if c.choice_id == choice_id)
                final_response = await orchestrator.process_turn(PlayerAction(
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
            stored = await repository.get_state(state.session_id)
            assert stored.axis == 0
            assert stored.usurp == 0
            assert stored.final_ending == "長眠"
            base_endings.add(final_response.story.dialogue[0].text)
            tails.add(final_response.story.dialogue[-1].text)
        assert len(base_endings) == 1
        assert len(tails) == 4
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_free_speech_at_veta_cannot_change_ending_scores(tmp_path) -> None:
    class CountingJudge:
        calls = 0

        async def judge(self, request):
            self.calls += 1
            return NarrativeAIResponse(
                scene=request.scene_name,
                speaker=request.target_npc_id,
                delta=DeltaPayload(axis=5, usurp=2),
                reason="不應在維塔問答時套用",
            )

    class PassivePlanner:
        async def propose(self, action, parsed_action, state, turn_guidance):
            return StoryProposal(
                session_id=action.session_id,
                turn_number=state.turn_count + 1,
                intent_summary="維塔聽見玩家回答。",
                proposed_dialogue=[DialogueLine(
                    speaker_type=SpeakerType.NPC,
                    speaker_id="veta",
                    speaker_name="維塔",
                    text="我聽見了。請從眼前的道路中選擇。",
                )],
            )

    state = veta_state(relations={"vidalia": 60, "menmesvento": 60}, axis=5)
    state.current_scene_id = "veta_source"
    state.story_progress.node_id = "veta_question_one"
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'veta-speech.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    judge = CountingJudge()
    orchestrator = GameOrchestrator(repository, story_planner=PassivePlanner(), narrative_judge=judge)

    await orchestrator.process_turn(PlayerAction(
        session_id=state.session_id,
        action_id=uuid4(),
        message="如果只有一次生命，我仍願意活著。",
        target_npc_id="veta",
        expected_state_version=state.state_version,
    ))

    stored = await repository.get_state(state.session_id)
    assert judge.calls == 0
    assert stored.axis == 5
    assert stored.usurp == 0
    assert stored.npc_states["vidalia"].relation == 60
    assert stored.npc_states["menmesvento"].relation == 60


@pytest.mark.asyncio
async def test_veta_cannot_be_addressed_before_reaching_the_source(tmp_path) -> None:
    state = veta_state(relations={"menmesvento": 40})
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'veta-presence.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(repository, story_planner=RuleBasedStoryPlanner(None))
    try:
        with pytest.raises(NpcUnavailableError):
            await orchestrator.process_turn(PlayerAction(
                session_id=state.session_id,
                action_id=uuid4(),
                message="維塔，妳醒來後世界還會存在嗎？",
                target_npc_id="veta",
                expected_state_version=state.state_version,
            ))
        stored = await repository.get_state(state.session_id)
        assert stored.state_version == state.state_version
        assert stored.turn_count == state.turn_count
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    ("relations", "axis", "flags", "expected", "chosen", "ending"),
    [
        # 中間區：長眠、醒來（門梅司文托 ≥ 40）、新夢（雙 60、真相 3、未轉化）
        (
            {"vidalia": 60, "menmesvento": 60}, 0, {},
            {"choose_long_sleep", "choose_wake", "choose_new_dream"}, "choose_new_dream", "新夢",
        ),
        # 守夢區：長眠，持有塵歸令再加塵歸
        (
            {}, -25, {"has_dust_token": True},
            {"choose_long_sleep", "choose_dust_return"}, "choose_dust_return", "塵歸",
        ),
        # 醒夢區：醒來（門梅司文托 ≥ 40）
        ({"menmesvento": 40}, 25, {}, {"choose_wake"}, "choose_wake", "醒來"),
        # 醒夢區但門梅司文托不到 40：醒來退回長眠
        ({"menmesvento": 39}, 25, {}, {"choose_long_sleep"}, "choose_long_sleep", "長眠"),
    ],
)
@pytest.mark.asyncio
async def test_final_choice_follows_values_at_entry(
    tmp_path, relations, axis, flags, expected, chosen, ending
) -> None:
    state = veta_state(relations=relations, axis=axis, **flags)

    at_choice = await _play(tmp_path, state, *_TO_FINAL_CHOICE)
    assert final_choices(at_choice) == expected

    stored = await _play(tmp_path, at_choice, chosen)
    assert stored.game_status == "completed"
    assert stored.final_ending == ending


@pytest.mark.asyncio
async def test_transformed_player_loses_new_dream_and_dust_return(tmp_path) -> None:
    state = veta_state(
        relations={"vidalia": 70, "menmesvento": 70}, axis=0, has_dust_token=True, is_transformed=True
    )

    at_choice = await _play(tmp_path, state, *_TO_FINAL_CHOICE)

    assert final_choices(at_choice) == {"choose_long_sleep", "choose_wake"}


@pytest.mark.asyncio
async def test_offline_fixed_choices_can_reach_dust_return_during_usurp_countdown(tmp_path) -> None:
    state = veta_state(has_dust_token=True)

    at_choice = await _play(
        tmp_path, state, "enter_veta_source", "veta_q1_recurring_life",
        "veta_q2_release", "veta_begin_usurp",
        *("wait_out_usurp_warning",) * 5, "confirm_usurp_after_warning",
    )

    assert at_choice.usurp >= 90
    assert "choose_dust_return" in final_choices(at_choice)
    at_choice = await _play(
        tmp_path, at_choice,
        "wait_during_usurp_countdown", "wait_during_usurp_countdown",
    )
    assert at_choice.usurp_countdown_turns == 1
    stored = await _play(tmp_path, at_choice, "choose_dust_return")
    assert stored.final_ending == "塵歸"


@pytest.mark.asyncio
async def test_final_usurp_attempt_can_be_cancelled_after_warning(tmp_path) -> None:
    state = veta_state(relations={"menmesvento": 40})

    warned = await _play(
        tmp_path, state, "enter_veta_source", "veta_q1_each_life",
        "veta_q2_remember", "veta_begin_usurp",
    )
    assert warned.usurp == 75
    assert warned.warning_triggered

    cancelled = await _play(tmp_path, warned, "cancel_usurp_after_warning")
    assert cancelled.story_progress.node_id == "veta_final_choice"
    assert cancelled.usurp == 75
    assert "veta_begin_usurp" not in {choice.choice_id for choice in available_demo_story_choices(cancelled)}
    assert final_choices(cancelled) == {"choose_long_sleep", "choose_wake"}


@pytest.mark.asyncio
async def test_final_usurp_attempt_is_hidden_after_prior_warning(tmp_path) -> None:
    state = veta_state(relations={"menmesvento": 40})
    state.usurp = 75
    state.warning_triggered = True
    state.flags["warning_event_done"] = True

    at_choice = await _play(tmp_path, state, *_TO_FINAL_CHOICE)

    assert "veta_begin_usurp" not in {choice.choice_id for choice in available_demo_story_choices(at_choice)}
    assert final_choices(at_choice) == {"choose_long_sleep", "choose_wake"}


@pytest.mark.asyncio
async def test_prior_warning_can_reach_usurp_after_remaining_cooldown(tmp_path) -> None:
    state = veta_state(relations={"menmesvento": 40}, has_dust_token=True)
    state.usurp = 75
    state.warning_triggered = True
    state.warning_cooldown_turns = 5
    warned = await _play(tmp_path, state, "warning_witness")
    assert warned.flags["warning_event_done"] is True
    assert warned.warning_cooldown_turns == 5

    at_choice = await _play(tmp_path, warned, *_TO_FINAL_CHOICE)
    assert at_choice.warning_cooldown_turns == 2
    assert "resume_usurp_after_prior_warning" not in {
        choice.choice_id for choice in available_demo_story_choices(at_choice)
    }
    cooled = await _play(tmp_path, at_choice, "wait_for_prior_warning", "wait_for_prior_warning")
    assert cooled.warning_cooldown_turns == 0
    assert "resume_usurp_after_prior_warning" in {
        choice.choice_id for choice in available_demo_story_choices(cooled)
    }

    countdown = await _play(tmp_path, cooled, "resume_usurp_after_prior_warning")
    assert countdown.usurp == 90
    assert countdown.story_phase == StoryPhase.USURP_COUNTDOWN
    assert "choose_dust_return" in final_choices(countdown)


@pytest.mark.asyncio
async def test_veta_warning_requires_five_turns_before_countdown(tmp_path) -> None:
    state = veta_state()
    warned = await _play(tmp_path, state, *_TO_FINAL_CHOICE, "veta_begin_usurp")
    assert warned.warning_cooldown_turns == 5
    assert "confirm_usurp_after_warning" not in {
        choice.choice_id for choice in available_demo_story_choices(warned)
    }

    cooled = await _play(tmp_path, warned, *("wait_out_usurp_warning",) * 5)
    assert cooled.warning_cooldown_turns == 0
    assert "confirm_usurp_after_warning" in {
        choice.choice_id for choice in available_demo_story_choices(cooled)
    }
    countdown = await _play(tmp_path, cooled, "confirm_usurp_after_warning")
    assert countdown.story_phase == StoryPhase.USURP_COUNTDOWN
    assert countdown.usurp_countdown_turns == 3


@pytest.mark.asyncio
async def test_usurp_countdown_finishes_after_three_turns(tmp_path) -> None:
    state = veta_state()
    countdown = await _play(
        tmp_path, state, *_TO_FINAL_CHOICE, "veta_begin_usurp",
        *("wait_out_usurp_warning",) * 5, "confirm_usurp_after_warning",
    )
    for remaining in (2, 1):
        countdown = await _play(tmp_path, countdown, "wait_during_usurp_countdown")
        assert countdown.game_status == "active"
        assert countdown.usurp_countdown_turns == remaining
    ended = await _play(tmp_path, countdown, "wait_during_usurp_countdown")
    assert ended.usurp_countdown_turns == 0
    assert ended.game_status == "completed"
    assert ended.final_ending == "篡夢"
    assert ended.story_progress.node_id == "ending_usurp"
    assert available_demo_story_choices(ended) == ()


@pytest.mark.asyncio
async def test_new_dream_is_reachable_by_bounded_dialogue_relationship_gains(tmp_path) -> None:
    class AffinityJudge:
        async def judge(self, request):
            return NarrativeAIResponse(
                scene=request.scene_name,
                speaker=request.target_npc_id,
                delta=DeltaPayload(relation={request.target_npc_id: 10}),
                reason="對話增進信任",
            )

    class PassivePlanner:
        async def propose(self, action, parsed_action, state, turn_guidance):
            npc = state.npc_states[action.target_npc_id]
            return StoryProposal(
                session_id=action.session_id,
                turn_number=state.turn_count + 1,
                intent_summary="NPC 回應玩家。",
                proposed_dialogue=[DialogueLine(
                    speaker_type=SpeakerType.NPC,
                    speaker_id=action.target_npc_id,
                    speaker_name=npc.name,
                    text="我聽見你的想法。",
                )],
            )

    state = veta_state(relations={"menmesvento": 40, "vidalia": 30}, has_dust_token=True)
    state.current_scene_id = "liuchen_valley"
    state.story_progress.node_id = "dust_token_decided"
    engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'new-dream.db'}")
    await create_schema(engine)
    repository = SqlAlchemyGameRepository(create_async_session_factory(engine))
    await repository.create_or_get_session(state)
    orchestrator = GameOrchestrator(
        repository, story_planner=PassivePlanner(), narrative_judge=AffinityJudge()
    )

    async def talk_to(npc_id: str, message: str) -> None:
        current = await repository.get_state(state.session_id)
        await orchestrator.process_turn(PlayerAction(
            session_id=state.session_id,
            action_id=uuid4(),
            message=message,
            target_npc_id=npc_id,
            expected_state_version=current.state_version,
        ))

    async def choose(choice_id: str) -> None:
        current = await repository.get_state(state.session_id)
        choice = next(
            choice for choice in await orchestrator.get_player_choices(state.session_id)
            if choice.choice_id == choice_id
        )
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

    for message in (
        "我想了解你記下的那些名字。",
        "謝謝你告訴我他們的故事。",
        "我想知道這段記憶對你意味著什麼。",
        "你願意再說說他們的願望嗎？",
    ):
        await talk_to("menmesvento", message)
    await choose("return_to_minglin_for_veta")
    for message in (
        "我想聽聽妳以前走過哪些地方。",
        "那些旅行之後，妳最懷念什麼？",
        "謝謝妳願意和我分享回憶。",
        "妳第一次看見這座森林時是什麼感覺？",
        "我們可以再聊聊妳走過的地方嗎？",
    ):
        await talk_to("vidalia", message)
    for choice_id in _TO_FINAL_CHOICE:
        await choose(choice_id)

    at_choice = await repository.get_state(state.session_id)
    assert at_choice.axis == 0
    assert at_choice.npc_states["menmesvento"].relation == 64
    assert at_choice.npc_states["vidalia"].relation == 60
    assert "choose_new_dream" in final_choices(at_choice)
    await choose("choose_new_dream")
    stored = await repository.get_state(state.session_id)
    assert stored.final_ending == "新夢"
    await engine.dispose()
