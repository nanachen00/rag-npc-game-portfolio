"""主線換階段：把規格 v3 的四個階段對應到固定選項主線的劇情節點。"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.content.demo_story import available_demo_story_choices
from backend.rules.scene_rules import SceneRules
from backend.schemas.game_state import GameState, StoryPhase


OPENING = ("meet_andre", "walk_to_council", "meet_vidalia", "ask_for_task")
TO_BORDER = (
    "travel_to_minglin_life_spring",
    "study_spring_ash",
    "enter_lieyi_plains",
    "observe_sacred_fire",
    "return_with_fire_findings",
    "travel_to_minglin_rune_grove",
    "trace_dust_runes",
    "enter_liuchen_valley",
    "listen_to_forgotten_names",
    "return_with_dust_findings",
)
TO_VETA = (
    "border_help_both",
    "return_after_border_choice",
    "enter_memory_library_with_map",
    "inspect_life_death_book",
    "inspect_invasion_archive",
    "contact_alan_observer",
    "seek_menmesvento_after_truths",
    "accept_dust_return_token",
    "return_to_minglin_for_veta",
    "enter_veta_source",
)


@pytest.mark.parametrize(
    ("current", "choice_id", "expected"),
    [
        (StoryPhase.ACT1_APPROACHING, "preview_border_ruins", StoryPhase.ACT2_MIDTERM),
        (StoryPhase.ACT2_MIDTERM, "enter_memory_library_alone", StoryPhase.ACT3_FREEDOM),
        (StoryPhase.ACT1_APPROACHING, "enter_veta_source", StoryPhase.ACT3_FREEDOM),
        (StoryPhase.ACT3_FREEDOM, "preview_border_ruins", StoryPhase.ACT3_FREEDOM),
        (StoryPhase.ACT2_MIDTERM, "observe_sacred_fire", StoryPhase.ACT2_MIDTERM),
        (StoryPhase.USURP_COUNTDOWN, "enter_memory_library_alone", StoryPhase.USURP_COUNTDOWN),
        (StoryPhase.ACT4_ENDING, "enter_veta_source", StoryPhase.ACT4_ENDING),
    ],
)
def test_phase_only_moves_forward_at_mapped_choices(current, choice_id, expected) -> None:
    state = GameState(session_id="phase-unit", story_phase=current)

    assert SceneRules.phase_after_story_choice(state, choice_id) == expected


def test_entering_a_phase_resets_phase_turns_and_dialogue_counters() -> None:
    state = GameState(
        session_id="phase-unit",
        phase_turns=12,
        phase_usurp_dialogue_gain=10,
        phase_relation_dialogue_gain={"andre": 40, "vidalia": 15, "menmesvento": 0},
    )

    changed = SceneRules.enter_phase(state, StoryPhase.ACT2_MIDTERM)

    assert changed is True
    assert state.story_phase == StoryPhase.ACT2_MIDTERM
    assert state.phase_turns == 0
    assert state.phase_usurp_dialogue_gain == 0
    assert state.phase_relation_dialogue_gain == {"andre": 0, "vidalia": 0, "menmesvento": 0}
    assert state.dialogue_counters_phase == StoryPhase.ACT2_MIDTERM
    assert SceneRules.enter_phase(state, StoryPhase.ACT2_MIDTERM) is False


def test_dialogue_after_phase_change_uses_the_new_phase_cap() -> None:
    from backend.rules.state_rules import StateRules

    state = GameState(session_id="phase-unit", axis=-20)
    SceneRules.enter_phase(state, StoryPhase.ACT2_MIDTERM)

    applied = StateRules.apply_dialogue_delta(state, axis_delta=-5, player_message="我想留在這裡")

    assert applied.axis == -5
    assert state.axis == -25


def _submit(client: TestClient, session_id: str, choice_id: str) -> dict:
    state = client.get(f"/api/game/{session_id}/state").json()
    choices = client.get(f"/api/game/{session_id}/choices").json()
    choice = next(choice for choice in choices if choice["choice_id"] == choice_id)
    response = client.post(
        "/api/game/turn",
        json={
            "session_id": session_id,
            "action_id": str(uuid4()),
            "message": choice["message"],
            "input_type": "text",
            "target_npc_id": choice["target_npc_id"],
            "action_mode": choice["action_mode"],
            "destination_scene_id": choice["destination_scene_id"],
            "story_choice_id": choice["choice_id"],
            "item_use_id": choice.get("item_use_id"),
            "expected_state_version": state["state_version"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_main_story_moves_through_three_phases(tmp_path) -> None:
    app = create_app(f"sqlite+aiosqlite:///{tmp_path / 'phases.db'}")
    session_id = "phase-flow"

    def phase() -> StoryPhase:
        state = client.portal.call(app.state.game_orchestrator.get_state, session_id)
        return state.story_phase

    with TestClient(app) as client:
        assert client.post("/api/game/start", json={"session_id": session_id}).status_code == 201
        for choice_id in OPENING + TO_BORDER:
            _submit(client, session_id, choice_id)
        assert phase() == StoryPhase.ACT1_APPROACHING

        _submit(client, session_id, "preview_border_ruins")
        assert phase() == StoryPhase.ACT2_MIDTERM

        for choice_id in TO_VETA:
            _submit(client, session_id, choice_id)
            if choice_id == "enter_memory_library_with_map":
                assert phase() == StoryPhase.ACT3_FREEDOM
                state = client.portal.call(app.state.game_orchestrator.get_state, session_id)
                assert state.phase_turns == 1
        assert phase() == StoryPhase.ACT3_FREEDOM


@pytest.mark.parametrize("route", ["andre_introduces_menmesvento", "menmesvento_truth_fallback"])
def test_second_truth_a_routes_continue_to_an_ending(tmp_path, route: str) -> None:
    app = create_app(f"sqlite+aiosqlite:///{tmp_path / 'truth-routes.db'}")
    state = GameState(session_id="truth-routes", story_phase=StoryPhase.ACT2_MIDTERM)
    state.current_scene_id = "minglin"
    state.story_progress.node_id = "demo_complete"
    state.story_progress.completed_choice_ids = ["border_help_both"]
    state.story_progress.unlocked_scene_ids.extend(["liuchen_valley", "memory_library"])
    if route == "andre_introduces_menmesvento":
        state.npc_states["andre"].relation = 60
    else:
        state.phase_turns = 30

    with TestClient(app) as client:
        client.portal.call(app.state.game_orchestrator._repository.create_or_get_session, state)
        choices = client.get("/api/game/truth-routes/choices").json()
        ids = {choice["choice_id"] for choice in choices}
        assert route in ids
        if route == "andre_introduces_menmesvento":
            assert "menmesvento_truth_fallback" not in ids

        _submit(client, state.session_id, route)
        after_a = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert after_a.truth_level == 1
        assert after_a.story_phase == StoryPhase.ACT3_FREEDOM
        assert after_a.current_scene_id == "liuchen_valley"

        for choice_id in (
            "inspect_invasion_archive", "contact_alan_observer",
            "seek_menmesvento_after_truths", "decline_dust_return_token",
            "return_to_minglin_for_veta", "enter_veta_source",
            "veta_q1_each_life", "veta_q2_remember", "choose_long_sleep",
        ):
            _submit(client, state.session_id, choice_id)
        ended = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert ended.truth_level == 3
        assert ended.final_ending == "長眠"


@pytest.mark.parametrize(
    ("route", "threshold", "node", "scene", "truth_level", "next_choice"),
    [
        ("follow_syra_to_invasion_archive", 15, "memory_truth_a", "liuchen_valley", 1, "contact_alan_observer"),
        ("question_alan_after_interference", 20, "memory_truth_ab", "memory_library", 2, None),
        ("question_alan_after_interference", 20, "memory_truth_ab", "liuchen_valley", 2, None),
    ],
)
def test_timed_truth_routes_keep_the_main_story_playable(
    tmp_path, route: str, threshold: int, node: str, scene: str,
    truth_level: int, next_choice: str | None,
) -> None:
    app = create_app(f"sqlite+aiosqlite:///{tmp_path / 'timed-truth.db'}")
    state = GameState(
        session_id="timed-truth", story_phase=StoryPhase.ACT3_FREEDOM,
        current_scene_id=scene, phase_turns=threshold - 1,
        truth_level=truth_level,
    )
    state.story_progress.node_id = node
    state.story_progress.unlocked_scene_ids.extend(["liuchen_valley", "memory_library"])
    state.flags["truth_a_unlocked"] = True
    state.flags["truth_b_unlocked"] = truth_level == 2
    assert route not in {choice.choice_id for choice in available_demo_story_choices(state)}
    state.phase_turns = threshold

    with TestClient(app) as client:
        client.portal.call(app.state.game_orchestrator._repository.create_or_get_session, state)
        choices = client.get("/api/game/timed-truth/choices").json()
        assert route in {choice["choice_id"] for choice in choices}
        assert ("inspect_invasion_archive" if truth_level == 1 else "contact_alan_observer") in {
            choice["choice_id"] for choice in choices
        }
        _submit(client, state.session_id, route)
        if next_choice:
            _submit(client, state.session_id, next_choice)
        after_truths = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert after_truths.truth_level == 3
        assert after_truths.story_progress.node_id == "memory_truths_complete"

        for choice_id in (
            "seek_menmesvento_after_truths", "decline_dust_return_token",
            "return_to_minglin_for_veta", "enter_veta_source",
            "veta_q1_each_life", "veta_q2_remember", "choose_long_sleep",
        ):
            _submit(client, state.session_id, choice_id)
        ended = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert ended.final_ending == "長眠"


@pytest.mark.parametrize(
    "truth_route",
    [
        ("inspect_life_death_book", "confront_alan_after_truth_a", "inspect_archive_after_alan"),
        ("inspect_invasion_archive", "confront_alan_after_truth_b", "verify_life_death_book_after_alan"),
    ],
)
def test_alan_truth_can_be_second_and_still_reach_an_ending(tmp_path, truth_route: tuple[str, ...]) -> None:
    app = create_app(f"sqlite+aiosqlite:///{tmp_path / 'truth-order.db'}")
    state = GameState(
        session_id="truth-order", story_phase=StoryPhase.ACT3_FREEDOM,
        current_scene_id="memory_library",
    )
    state.story_progress.node_id = "memory_library_arrival"
    state.story_progress.unlocked_scene_ids.extend(["memory_library", "liuchen_valley"])

    with TestClient(app) as client:
        client.portal.call(app.state.game_orchestrator._repository.create_or_get_session, state)
        opening_choices = client.get("/api/game/truth-order/choices").json()
        assert all(not choice["choice_id"].startswith("confront_alan_after_truth") for choice in opening_choices)

        for index, choice_id in enumerate(truth_route, start=1):
            _submit(client, state.session_id, choice_id)
            progressed = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
            assert progressed.truth_level == index

        completed = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert completed.story_progress.node_id == "memory_truths_complete"
        assert all(completed.flags[f"truth_{truth}_unlocked"] for truth in "abc")
        assert {
            "truth_a_blank_page", "truth_b_invasion_record", "truth_c_alan_transmission"
        }.issubset(completed.story_progress.public_clue_ids)

        for choice_id in (
            "seek_menmesvento_after_truths", "decline_dust_return_token",
            "return_to_minglin_for_veta", "enter_veta_source",
            "veta_q1_each_life", "veta_q2_remember", "choose_long_sleep",
        ):
            _submit(client, state.session_id, choice_id)
        ended = client.portal.call(app.state.game_orchestrator.get_state, state.session_id)
        assert ended.final_ending == "長眠"
