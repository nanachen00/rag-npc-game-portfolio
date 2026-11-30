"""Author-bounded epilogue variations from Veta's first two answers.

These lines describe the two world-impact questions without changing ending
eligibility, scores, or the fixed outcome of any of the five endings.
規格 v3 尾聲另依邊境抉擇（E2-3）與守護者關係補一句；同樣不改結局與分數。
"""

from backend.schemas.game_state import GameState


_LIFE_ONCE = "生命因為終會結束，每一次選擇才真正重要。"
_LIFE_RECURRING = "即使生命重複，延續與守護仍然有價值。"
_PAIN_REMEMBER = "記憶即使痛苦，也不該被替他人抹去。"
_PAIN_RELEASE = "可以選擇放下痛苦，但不能把他人的歷史改成不存在。"

_LIFE_EPILOGUES = {
    _LIFE_ONCE: "即使生命只有一次，也仍值得珍惜；有限不等於沒有意義。",
    _LIFE_RECURRING: "延續與守護的歲月仍被珍惜；即使規則改變，過往的相遇也不是可以替換的。",
}
_MEMORY_EPILOGUES = {
    _PAIN_REMEMBER: "人族與木乃伊保留受苦者的名字與證言，把銘記當成一種慈悲。",
    _PAIN_RELEASE: "人族與木乃伊容許人放下痛苦，仍保存歷史，不讓別人替當事者抹去過去。",
}
_TRIAL_EPILOGUES = {
    "testified": "流塵谷那位受審者的名字仍有人記得；他沒有碎裂成裂沙者。",
    "shattered": "流塵谷的審判沒有人作證；那位受審者碎裂成裂沙者。",
}


# 邊境抉擇（E2-3）：依本局實際完成的固定選項
_BORDER_EPILOGUES = {
    "border_help_both": "塞特與希拉帶著你的協助離開邊境廢墟，繼續尋找屬於他們的出路。",
    "border_report": "邊境那次相遇被呈報給長老會；塞特與希拉的下落，從此只留在長老會的紀錄裡。",
    "border_ignore": "你沒有介入邊境那兩人的處境；他們後來去了哪裡，沒有人知道。",
}

# 守護者關係達 60（與新夢門檻相同）時各補一句。塵歸會讓主角從因果中消失，
# 角色不會記得主角，所以塵歸不加這幾句。
RELATION_EPILOGUE_THRESHOLD = 60
_RELATION_EPILOGUES = (
    ("vidalia", "維達利亞把與你共度的時光，收進了鳴霖千年的寧靜裡。"),
    ("menmesvento", "門梅司文托記得，曾有一位外來者願意聽他把關於死亡的話說完。"),
    ("andre", "安德烈仍在屏障邊巡查，偶爾會提起那位陪他一起追查真相的外來者。"),
)


def ending_epilogue_text(state: GameState) -> str | None:
    """Return only fragments grounded in answers actually saved this run."""

    if state.game_status != "completed" or not state.final_ending:
        return None
    answers = state.flags.get("epilogue_flags")
    if not isinstance(answers, dict):
        answers = {}
    completed = state.story_progress.completed_choice_ids
    fragments = [
        _LIFE_EPILOGUES.get(answers.get("answer_q1")),
        _MEMORY_EPILOGUES.get(answers.get("answer_q2")),
        _TRIAL_EPILOGUES.get(answers.get("e2_2_outcome")),
        next((text for choice_id, text in _BORDER_EPILOGUES.items() if choice_id in completed), None),
    ]
    if state.final_ending != "塵歸":
        fragments.extend(
            text
            for npc_id, text in _RELATION_EPILOGUES
            if npc_id in state.npc_states
            and state.npc_states[npc_id].relation >= RELATION_EPILOGUE_THRESHOLD
        )
    visible = [fragment for fragment in fragments if fragment]
    return " ".join(visible) if visible else None
