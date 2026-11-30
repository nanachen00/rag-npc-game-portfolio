"""規格 v3 尾聲：邊境抉擇與守護者關係各補一句，不改結局與分數。"""

import pytest

from backend.content.ending_epilogue import ending_epilogue_text
from backend.schemas.game_state import GameState, PlayerState


def ended(ending: str = "長眠", completed=(), relations=None, answers=None, axis=0, usurp=0) -> GameState:
    state = GameState(session_id="epilogue", current_scene_id="veta_source", player=PlayerState(player_id="p"))
    state.game_status = "completed"
    state.final_ending = ending
    state.story_progress.completed_choice_ids = list(completed)
    state.axis = axis
    state.usurp = usurp
    for npc_id, relation in (relations or {}).items():
        state.npc_states[npc_id].relation = relation
    if answers is not None:
        state.flags["epilogue_flags"] = answers
    return state


@pytest.mark.parametrize(
    ("choice_id", "phrase"),
    [
        ("border_help_both", "帶著你的協助離開邊境廢墟"),
        ("border_report", "呈報給長老會"),
        ("border_ignore", "沒有介入邊境那兩人的處境"),
    ],
)
def test_border_choice_adds_its_own_line(choice_id, phrase) -> None:
    text = ending_epilogue_text(ended(completed=["preview_border_ruins", choice_id]))

    assert phrase in text


def test_border_line_needs_no_veta_answers() -> None:
    state = ended(completed=["border_help_both"])
    state.flags.pop("epilogue_flags", None)

    assert ending_epilogue_text(state)


def test_guardian_relation_line_starts_at_sixty() -> None:
    below = ending_epilogue_text(ended(relations={"vidalia": 59, "menmesvento": 59, "andre": 59}))
    at = ending_epilogue_text(ended(relations={"vidalia": 60, "menmesvento": 70, "andre": 60}))

    assert "維達利亞" not in below and "門梅司文托" not in below and "安德烈" not in below
    assert "維達利亞" in at and "門梅司文托" in at and "安德烈" in at


@pytest.mark.parametrize("ending", ["醒來", "篡夢"])
def test_guardian_lines_do_not_preserve_a_broken_barrier_or_claim_peace(ending) -> None:
    text = ending_epilogue_text(ended(
        ending, relations={"vidalia": 60, "andre": 60},
    ))

    assert "曾在鳴霖共度的時光" in text
    assert "追查裂隙與世界真相" in text
    assert "屏障邊巡查" not in text
    assert "千年的寧靜" not in text


def test_dust_return_skips_relation_lines_because_the_player_is_erased() -> None:
    text = ending_epilogue_text(
        ended("塵歸", completed=["border_ignore"], relations={"vidalia": 80, "menmesvento": 80})
    )

    assert "沒有介入邊境" in text
    assert "維達利亞" not in text and "門梅司文托" not in text


def test_lines_keep_order_after_veta_answers() -> None:
    text = ending_epilogue_text(ended(
        completed=["border_help_both"],
        relations={"vidalia": 60},
        answers={"answer_q1": "生命因為終會結束，每一次選擇才真正重要。"},
    ))

    assert text.index("有限不等於沒有意義") < text.index("離開邊境廢墟") < text.index("維達利亞")


def test_unfinished_game_has_no_epilogue() -> None:
    state = ended(completed=["border_help_both"], relations={"vidalia": 80})
    state.game_status = "active"

    assert ending_epilogue_text(state) is None


@pytest.mark.parametrize(
    ("ending", "axis", "phrase", "excluded"),
    [
        ("長眠", -25, "最後讓維塔繼續長眠", "清醒"),
        ("長眠", 0, "最後讓維塔繼續長眠", "第三條路"),
        ("長眠", 25, "缺少喚醒維塔的助力", "世界帶著那份清醒"),
        ("醒來", 0, "最後仍選擇喚醒維塔", "繼續長眠"),
        ("醒來", 25, "最後選擇喚醒維塔", "繼續長眠"),
        ("新夢", 0, "找到第三條路", "遺憾"),
        ("塵歸", -25, "不替世界決定去向", "世界帶著那份安穩"),
        ("塵歸", 0, "不替世界決定去向", "遺憾"),
        ("塵歸", 25, "不替世界決定去向", "世界帶著那份清醒"),
    ],
)
def test_axis_position_sets_the_tone_for_the_actual_ending(ending, axis, phrase, excluded) -> None:
    text = ending_epilogue_text(ended(ending, axis=axis))

    assert phrase in text
    assert excluded not in text


def test_usurp_ending_has_no_tone_or_scar_line() -> None:
    text = ending_epilogue_text(ended("篡夢", axis=-30, usurp=95))

    assert text is None


@pytest.mark.parametrize(
    ("usurp", "phrase", "absent"),
    [(40, None, "裂痕"), (60, "細小裂痕", "陌生的符號"), (80, "陌生的符號", "細小裂痕")],
)
def test_usurp_below_ninety_leaves_scars(usurp, phrase, absent) -> None:
    text = ending_epilogue_text(ended(usurp=usurp))

    if phrase:
        assert phrase in text
    assert absent not in text


def test_elder_cooperation_marks_the_council() -> None:
    state = ended()
    state.flags["elder_cooperation"] = True

    assert "長老會曾與外界合作" in ending_epilogue_text(state)
