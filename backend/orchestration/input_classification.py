"""Small deterministic helpers for routing player text safely."""

import re
import unicodedata


_EDGE_PUNCTUATION = "。．.!！?？,，、:：;；『』「」\"'“”‘’（）()【】[]"
_CLAUSE_BOUNDARY = re.compile(r"[。．.!！?？,，、:：;；]\s*")
_NEGATION_IN_CLAUSE = re.compile(
    r"(?:別|别|无须|無須|无需|無需|不用|不要|不想|不會|不会|不能|"
    r"不願|不愿|不打算|不準備|不准备|不答應|不答应|不承諾|不承诺|"
    r"不是|沒要|没要|沒有|没有|並非|并非|拒絕|拒绝|婉拒)"
)


def normalize_authored_choice_text(value: str) -> str:
    """Normalize harmless transcription differences without fuzzy matching.

    Authored story choices still require the same text after Unicode,
    whitespace, case, and surrounding-punctuation normalization.  Words are
    never added, removed, or semantically inferred here.
    """

    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = normalized.strip(f" \t\r\n{_EDGE_PUNCTUATION}")
    return re.sub(r"\s+", "", normalized)


def contains_non_negated_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    """Return true when at least one phrase is not immediately negated."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    for phrase in phrases:
        candidate = unicodedata.normalize("NFKC", phrase).casefold()
        start = 0
        while True:
            index = normalized.find(candidate, start)
            if index < 0:
                break
            prefix = _CLAUSE_BOUNDARY.split(normalized[:index])[-1]
            directly_negated = prefix.rstrip().endswith(("不", "沒", "没"))
            if not directly_negated and _NEGATION_IN_CLAUSE.search(prefix) is None:
                return True
            start = index + len(candidate)
    return False


def explicitly_requests_authored_event(choice_id: str, text: str) -> bool:
    """Recognize explicit dialogue intents before asking AI to review them.

    Only these authored dialogue actions may be inferred: the Act 2 border
    decision with Seth (E2-3), the burial-trial testimony (E2-2), and the Act 3
    dialogue events. Scene travel, rune
    removal, the pre-Veta ±20 stances, and endings still require their buttons.
    The AI must independently confirm the matching label before any event runs.
    """

    normalized = unicodedata.normalize("NFKC", text).casefold()

    def mentions(*phrases: str) -> bool:
        return any(phrase in normalized for phrase in phrases)

    if choice_id == "accept_dust_return_token":
        return mentions("塵歸令", "石牌") and contains_non_negated_phrase(
            normalized, ("收下", "接受", "拿起")
        )
    if choice_id == "decline_dust_return_token":
        return mentions("塵歸令", "石牌") and mentions(
            "不收", "不要", "拒絕", "不能接受", "不願接受"
        )
    if choice_id == "agree_wake_veta":
        return (
            contains_non_negated_phrase(normalized, ("答應", "同意", "願意"))
            and contains_non_negated_phrase(
                normalized, ("喚醒維塔", "叫醒維塔", "讓維塔醒來")
            )
        )
    if choice_id == "refuse_wake_veta":
        return mentions("喚醒維塔", "叫醒維塔", "讓維塔醒來") and mentions(
            "不答應", "不會", "不願", "不想", "拒絕", "不能答應"
        )
    if choice_id in {
        "vidalia_offer_weaving", "vidalia_confides_wavering", "vidalia_asks_outside"
    }:
        return (
            mentions("維達利亞", "妳", "你")
            and mentions("想對我說", "有話對我說", "想說的話", "心事")
            and contains_non_negated_phrase(normalized, ("說", "聊", "聽"))
        )
    if choice_id == "accept_dream_weaving":
        return mentions("織夢", "精靈") and contains_non_negated_phrase(
            normalized, ("接受", "答應", "願意", "想變成", "成為")
        )
    if choice_id == "decline_dream_weaving":
        return mentions("織夢", "精靈") and mentions(
            "不接受", "不能接受", "拒絕", "不願", "不想"
        )
    if choice_id == "andre_shows_breach":
        return mentions("裂縫", "屏障") and contains_non_negated_phrase(
            normalized, ("帶我去看", "去看", "一起看", "看看", "瞧瞧")
        )
    if choice_id == "testify_for_mummy":
        return contains_non_negated_phrase(
            normalized, ("為他作證", "替他作證")
        )
    if choice_id == "withhold_trial_testimony":
        return mentions(
            "不願為他作證", "不愿为他作证", "不會為他作證", "不会为他作证",
            "拒絕為他作證", "拒绝为他作证", "不記得他的名字", "不记得他的名字",
            "不願為這位木乃伊作證", "不愿为这位木乃伊作证", "我不願作證", "我不愿作证",
        )
    if choice_id == "accept_elder_proposal":
        return mentions("達索", "长老会", "長老會") and mentions("維塔", "维塔") and contains_non_negated_phrase(
            normalized, ("協助奪取", "协助夺取", "幫長老會奪取", "帮长老会夺取", "替長老會奪取", "替长老会夺取")
        )
    if choice_id == "refuse_elder_proposal":
        return mentions(
            "不會替長老會奪取", "不会替长老会夺取", "不願替長老會奪取", "不愿替长老会夺取",
            "拒絕協助長老會奪取", "拒绝协助长老会夺取", "不會幫長老會奪取", "不会帮长老会夺取",
            "不會替你奪取", "不会替你夺取",
        ) and mentions("維塔", "维塔", "他的力量", "牠的力量", "她的力量")
    # 階段二邊境抉擇（E2-3）：只在對塞特明確表態時才交給敘事 AI 複查。
    if choice_id == "border_help_both":
        # This choice gives both people help and awards items. A promise to
        # help just one person, or an explicit refusal to help either, is not
        # enough to propose that authored event.
        compact = re.sub(r"\s+", "", normalized)
        if re.search(
            r"(?:不|沒|没|拒絕|拒绝)(?:會|会|想|願意|愿意)?"
            r"(?:幫|帮|幫助|帮助|協助|协助|保護|保护|掩護|掩护|帶|带)"
            r"(?:你們|你们|塞特|希拉)", compact,
        ):
            return False
        plural_help = contains_non_negated_phrase(normalized, (
            "幫你們", "幫助你們", "幫忙你們", "協助你們", "保護你們", "掩護你們", "帶你們",
        ))
        help_seth = contains_non_negated_phrase(normalized, (
            "幫塞特", "幫助塞特", "協助塞特", "保護塞特", "掩護塞特",
        ))
        help_syra = contains_non_negated_phrase(normalized, (
            "幫希拉", "幫助希拉", "協助希拉", "保護希拉", "掩護希拉",
        ))
        joint_names = re.search(
            r"(?:幫|幫助|協助|保護|掩護|帶)"
            r"(?:塞特(?:和|與|及|跟|、)希拉|希拉(?:和|與|及|跟|、)塞特)",
            compact,
        )
        named_help = (help_seth and help_syra) or bool(joint_names)
        return plural_help or named_help
    if choice_id == "border_report":
        # Reporting the border encounter is the authored action. A mundane
        # message to the council, such as weather, cannot resolve E2-3.
        return (
            mentions("長老會", "長老", "議會")
            and mentions("這件事", "此事", "這次", "邊境", "裂隙", "塞特", "希拉", "你們", "你两", "你倆")
            and contains_non_negated_phrase(
                normalized, ("通報", "報告", "舉報", "上報", "回報", "告訴", "交給")
            )
        )
    if choice_id == "border_ignore":
        return contains_non_negated_phrase(normalized, (
            "不介入", "不插手", "不想管", "不管你們", "不想捲入", "不參與",
            "不關我的事", "與我無關", "跟我無關", "袖手旁觀",
        ))
    return False
