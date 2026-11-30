"""Author-bounded epilogue variations from Veta's first two answers.

These lines describe the two world-impact questions without changing ending
eligibility, scores, or the fixed outcome of any of the five endings.
規格 v3 尾聲另依邊境抉擇（E2-3）、主軸位置、篡奪值、長老協力與守護者關係各補一句；同樣不改結局與分數。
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

# 主軸只描述玩家的立場，語氣仍須符合實際結局。醒夢區若缺少門梅司文托的
# 助力會退回長眠；新夢也不是「猶豫」造成的遺憾。
_AXIS_TONES = {
    "長眠": (
        "你一路傾向守護既有的夢，最後讓維塔繼續長眠。",
        "你曾在守護與醒來之間猶豫，最後讓維塔繼續長眠。",
        "你曾想打破循環，卻缺少喚醒維塔的助力；世界最後仍留在原有的輪迴中。",
    ),
    "醒來": (
        None,
        "你曾在守護與醒來之間猶豫，最後仍選擇喚醒維塔。",
        "你一路傾向打破循環，最後選擇喚醒維塔。",
    ),
    "新夢": (
        None,
        "你在守護與醒來之間找到第三條路，協助維塔開始新的創造。",
        None,
    ),
    "塵歸": (
        "你曾傾向守護既有的夢，最後選擇抹除自己，不替世界決定去向。",
        "你尚未選定守護或醒來，最後選擇抹除自己，不替世界決定去向。",
        "你曾傾向打破循環，最後選擇抹除自己，不替世界決定去向。",
    ),
}

# 篡奪值（未達 90）：世界殘留的傷痕與異象程度
_USURP_SCAR_MILD = "世界邊緣仍留著被外力撕開的細小裂痕，偶爾還能看見不屬於夢境的光。"
_USURP_SCAR_DEEP = "外界留下的裂痕始終沒有完全癒合；在某些夜裡，天空仍會閃過陌生的符號。"

# 長老協力：長老會在尾聲的處境
_ELDER_COOPERATION = "長老會曾與外界合作的事沒有被遺忘；議會內部從此多了一道難以抹去的裂痕。"


def _world_fragments(state: GameState) -> list[str]:
    fragments: list[str] = []
    if state.final_ending != "篡夢":
        tones = _AXIS_TONES.get(state.final_ending)
        if tones:
            axis_region = 0 if state.axis <= -20 else 2 if state.axis >= 20 else 1
            tone = tones[axis_region]
            if tone:
                fragments.append(tone)
        if 75 <= state.usurp < 90:
            fragments.append(_USURP_SCAR_DEEP)
        elif 50 <= state.usurp < 75:
            fragments.append(_USURP_SCAR_MILD)
    if state.flags.get("elder_cooperation"):
        fragments.append(_ELDER_COOPERATION)
    return fragments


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
        *_world_fragments(state),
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
