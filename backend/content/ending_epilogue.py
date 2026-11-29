"""Author-bounded epilogue variations from Veta's first two answers.

These lines describe the two world-impact questions without changing ending
eligibility, scores, or the fixed outcome of any of the five endings.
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


def ending_epilogue_text(state: GameState) -> str | None:
    """Return only fragments grounded in answers actually saved this run."""

    if state.game_status != "completed" or not state.final_ending:
        return None
    answers = state.flags.get("epilogue_flags")
    if not isinstance(answers, dict):
        return None
    fragments = [
        _LIFE_EPILOGUES.get(answers.get("answer_q1")),
        _MEMORY_EPILOGUES.get(answers.get("answer_q2")),
        _TRIAL_EPILOGUES.get(answers.get("e2_2_outcome")),
    ]
    visible = [fragment for fragment in fragments if fragment]
    return " ".join(visible) if visible else None
