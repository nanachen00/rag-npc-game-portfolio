"""Turn validated fallback choices into ordinary story proposals."""

import re

from backend.content.characters import CHARACTER_PROFILES
from backend.content.demo_story import DemoStoryChoiceDefinition, available_demo_story_choices, available_npc_dialogue_choices
from backend.content.story_findings import finding_report
from backend.orchestration.input_classification import contains_non_negated_phrase, normalize_authored_choice_text
from backend.schemas.game_state import GameState, StoryPhase
from backend.schemas.player_action import PlayerAction
from backend.schemas.story import (
    AdvanceStoryOperation,
    ChangeSceneOperation,
    DialogueLine,
    EventProposal,
    SpeakerType,
    StoryProposal,
)


# 規格 v3 維塔三問：玩家用自己的話回答時，先依語意歸到前兩題的固定選項；
# 聽不出來就由維塔追問，最多兩次，之後請玩家用畫面上的選項回答。
# 最後一題決定結局、無法反悔，仍要明說「選擇＋結局名稱」才會成立。
VETA_ANSWER_PHRASES: dict[str, tuple[str, ...]] = {
    "veta_q1_each_life": (
        "只有一次", "只活一次", "終會結束", "會結束", "有終點", "有盡頭", "珍貴", "有限",
        "不能重來", "無法重來", "獨一無二", "唯一", "接受死亡",
    ),
    "veta_q1_recurring_life": (
        "延續", "重複", "輪迴", "繼續活", "活下去", "永遠", "可以重來", "不會結束",
        "不必結束", "長久", "生生不息",
    ),
    "veta_q2_remember": (
        "記得", "記住", "銘記", "不該抹去", "不能抹去", "不該被抹去", "不能忘", "不該忘",
        "不要忘", "不可以忘", "保留記憶", "留下記憶", "承擔",
    ),
    "veta_q2_release": (
        "放下", "忘記", "忘掉", "遺忘", "釋懷", "放手", "可以忘",
    ),
}
VETA_FOLLOWUP_LIMIT = 2
VETA_FOLLOWUP_LINES = {
    "veta_question_one": "你的話我聽見了，卻還分不清。告訴我：生命是因為只有一次而珍貴，還是延續本身就有價值？",
    "veta_question_two": "那記憶呢？痛苦的過去該被記住，還是可以選擇放下？再說得清楚一些。",
    "veta_final_choice": "這個世界要走向哪裡？說出你的選擇。",
}
VETA_FOLLOWUP_GIVE_UP = "……也許言語說不清。用你眼前的選擇回答我吧。"
_QUESTION_PATTERN = re.compile(r"[?？]|嗎[。！!…\s]*$|呢[。！!…\s]*$|為什麼|为什么|什麼|什么|怎麼|怎么|如何|是不是")


def classify_veta_answer(
    message: str,
    choices: tuple[DemoStoryChoiceDefinition, ...],
) -> DemoStoryChoiceDefinition | None:
    """依語意把玩家的回答歸到唯一一個固定選項；兩邊都像或都不像就不歸類。"""

    matches = [
        choice for choice in choices
        if choice.choice_id in VETA_ANSWER_PHRASES
        and contains_non_negated_phrase(message, VETA_ANSWER_PHRASES[choice.choice_id])
    ]
    return matches[0] if len(matches) == 1 else None


VETA_ANSWER_LABEL_PREFIX = "回答維塔："


def veta_answer_candidates(action: PlayerAction, state: GameState) -> tuple[DemoStoryChoiceDefinition, ...]:
    """關鍵詞聽不出答案時，交給敘事 AI 判斷的候選：只有目前這一題的固定答案。

    最後一題決定結局、無法反悔，不交給 AI 推測；提問也不算回答。
    """

    if (
        action.action_mode != "dialogue"
        or action.target_npc_id != "veta"
        or state.current_scene_id != "veta_source"
        or state.story_progress.node_id not in {"veta_question_one", "veta_question_two"}
        or _QUESTION_PATTERN.search(action.message.strip())
    ):
        return ()
    return tuple(
        choice for choice in available_demo_story_choices(state)
        if choice.choice_id in VETA_ANSWER_PHRASES
    )


def veta_followup_proposal(action: PlayerAction, state: GameState) -> StoryProposal | None:
    """玩家對維塔的陳述聽不出答案時，維塔追問；會更新 state 裡的追問次數。

    提問仍交給一般對話；追問兩次後再提醒一次用選項回答，之後回到一般對話。
    """

    node_id = state.story_progress.node_id
    if (
        action.action_mode != "dialogue"
        or action.target_npc_id != "veta"
        or state.current_scene_id != "veta_source"
        or state.story_phase == StoryPhase.USURP_COUNTDOWN
        or node_id not in VETA_FOLLOWUP_LINES
        or _QUESTION_PATTERN.search(action.message.strip())
    ):
        return None
    counts = dict(state.flags.get("veta_followups") or {})
    count = int(counts.get(node_id, 0))
    if count > VETA_FOLLOWUP_LIMIT:
        return None
    counts[node_id] = count + 1
    state.flags["veta_followups"] = counts
    return StoryProposal(
        session_id=action.session_id,
        turn_number=state.turn_count + 1,
        intent_summary="Veta asks the player to clarify an answer to the authored question.",
        proposed_dialogue=[
            DialogueLine(
                speaker_type=SpeakerType.NPC,
                speaker_id="veta",
                speaker_name=CHARACTER_PROFILES["veta"].name,
                text=VETA_FOLLOWUP_LINES[node_id] if count < VETA_FOLLOWUP_LIMIT else VETA_FOLLOWUP_GIVE_UP,
                emotion="focused",
            )
        ],
    )


def match_typed_story_dialogue(action: PlayerAction, state: GameState) -> DemoStoryChoiceDefinition | None:
    """An exact typed dialogue choice has the same effect as its button.

    No fuzzy intent inference or automatic travel: arbitrary chat still goes
    through the configured planner and cannot unlock an unavailable choice.
    """
    if action.action_mode != "dialogue" or action.destination_scene_id:
        return None
    text = normalize_authored_choice_text(action.message)
    choices = (*available_demo_story_choices(state), *available_npc_dialogue_choices(state, action.target_npc_id or ""))
    if action.target_npc_id == "veta" and state.current_scene_id == "veta_source":
        # Veta's authored questions are interaction buttons, but the player
        # may speak the same visible answer. Only currently legal choices can
        # pass through the normal resolver; free questions remain dialogue.
        question_nodes = {"veta_question_one", "veta_question_two", "veta_final_choice"}
        if state.story_progress.node_id in question_nodes:
            if "?" in action.message or "？" in action.message:
                return None
            spoken = [
                choice for choice in choices
                if text in {
                    normalize_authored_choice_text(choice.label),
                    normalize_authored_choice_text(choice.message),
                }
            ]
            if len(spoken) == 1:
                return spoken[0]
            classified = classify_veta_answer(action.message, choices)
            if classified is not None:
                return classified
        if state.story_progress.node_id == "veta_final_choice" and re.search(
            r"我(?:選擇|决定|決定|要|想選)|選擇|选择", action.message
        ):
            ending_phrases = {
                "choose_long_sleep": ("長眠", "长眠"),
                "choose_wake": ("醒來", "醒来", "喚醒維塔", "唤醒维塔"),
                "choose_new_dream": ("新夢", "新梦"),
                "choose_dust_return": ("塵歸", "尘归", "塵歸令", "尘归令"),
                "choose_usurp": ("篡夢", "篡梦", "評議會奪權", "评议会夺权"),
            }
            matches = [
                choice for choice in choices
                if choice.choice_id in ending_phrases
                and contains_non_negated_phrase(action.message, ending_phrases[choice.choice_id])
            ]
            if len(matches) == 1:
                return matches[0]
    exact_choice = next((choice for choice in choices
                 if choice.action_mode == "dialogue"
                 and choice.target_npc_id == action.target_npc_id
                 and text in {
                     normalize_authored_choice_text(choice.label),
                     normalize_authored_choice_text(choice.message),
                 }), None)
    if exact_choice:
        return exact_choice

    # The opening beat is advanced by natural conversation because the UI
    # hides the redundant authored shortcut. The orchestrator still generates
    # the NPC's spoken reply through the configured model; only progression is
    # taken from this authored choice.
    opening_choice_ids = {
        ("minglin_arrival", "andre"): "meet_andre",
        ("minglin_council", "vidalia"): "meet_vidalia",
        ("minglin_orientation", "vidalia"): "ask_for_task",
    }
    choice_id = opening_choice_ids.get((state.story_progress.node_id, action.target_npc_id or ""))
    return next((choice for choice in choices if choice.choice_id == choice_id), None)


def story_choice_action_matches(
    action: PlayerAction,
    choice: DemoStoryChoiceDefinition,
) -> bool:
    """Prevent a client from attaching a valid choice ID to different content."""

    return (
        action.message == choice.message
        and action.target_npc_id == choice.target_npc_id
        and action.action_mode == choice.action_mode
        and action.destination_scene_id == choice.destination_scene_id
        and action.item_use_id == choice.item_use_id
    )


def build_demo_story_proposal(
    action: PlayerAction,
    state: GameState,
    choice: DemoStoryChoiceDefinition,
) -> StoryProposal:
    """Create a proposal; the resolver remains authoritative for every effect."""

    operations = [AdvanceStoryOperation(story_choice_id=choice.choice_id)]
    if choice.destination_scene_id:
        operations.append(
            ChangeSceneOperation(
                destination_scene_id=choice.destination_scene_id,
                story_choice_id=choice.choice_id,
            )
        )

    speaker_npc_id = choice.speaker_npc_id or (
        choice.target_npc_id if not choice.narrate_response else None
    )
    if speaker_npc_id:
        dialogue = DialogueLine(
            speaker_type=SpeakerType.NPC,
            speaker_id=speaker_npc_id,
            speaker_name=CHARACTER_PROFILES[speaker_npc_id].name,
            text=(f"我記下了你這次的回報：\n{finding_report(state)}\n我們先保留這些紀錄，再比對另一條路線。"
                  if choice.choice_id == "review_demo_findings" else choice.response_text),
            emotion=choice.emotion or "focused",
        )
    else:
        dialogue = DialogueLine(
            speaker_type=SpeakerType.NARRATOR,
            speaker_name="旁白",
            text=choice.response_text,
        )

    lines = [dialogue]
    if choice.aside_text:
        # 現場狀況或提示：另起一行、以括號顯示的旁白
        lines.append(DialogueLine(speaker_type=SpeakerType.NARRATOR, speaker_name="旁白", text=f"（{choice.aside_text}）"))

    return StoryProposal(
        session_id=action.session_id,
        turn_number=state.turn_count + 1,
        intent_summary=f"Resolve bounded demo story choice '{choice.choice_id}'.",
        proposed_dialogue=lines,
        event_proposals=[
            EventProposal(
                event_type="demo_story_progressed",
                description="Player selected an available bounded story choice.",
                actor_id=state.player.player_id,
                target_id=choice.destination_scene_id or choice.target_npc_id,
                operations=operations,
                witness_ids=list(dict.fromkeys([state.player.player_id, *([choice.target_npc_id] if choice.target_npc_id else []), *choice.witness_npc_ids])),
                visible_to_player=True,
            )
        ],
    )
