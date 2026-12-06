"""Prepared public replies; no model call or private character facts required."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NPCDialogueDefinition:
    choice_id: str
    label: str
    message: str
    response_text: str
    emotion: str = "attentive"
    aside_text: str | None = None  # 回覆後的旁白小字（括號），例如提示
    keep_authored_dialogue: bool = False  # AI 模式也保留寫好的台詞，不交給模型改說


_ELDER_REPLY = "聖火與長老會的事，我沒有義務要告訴你。"
_SETH_REPLY = "風把每條路都吹得模糊。我還在找能走出去的方向。"
_SYRA_REPLY = "這只盒子裝著我不想遺失的記錄。其他事，等我確定能信任你再說。"

NPC_DIALOGUE_CHOICES = {
    "vidalia": (
        NPCDialogueDefinition("vidalia_ask_spring", "詢問泉水的變化", "泉水最近有什麼能確認的變化？",
            "命脈之泉已經很久沒有向外延伸；最近又出現異象，我還不知道兩者是否相關。", "thoughtful"),
        NPCDialogueDefinition("vidalia_ask_inspection", "詢問如何調查泉眼", "在泉眼附近應該先觀察什麼？",
            "先在岸邊查探灰燼與裂響，記下親眼確認的痕跡，再根據結果比對。", "focused"),
    ),
    "andre": (
        NPCDialogueDefinition("andre_ask_anomaly", "詢問林地異象", "你在林地邊緣觀察到什麼異象？",
            "林地邊緣的地脈最近有幾次不尋常的震顫，泉水也久未向外延伸。我正在核對兩者是否相關。", "cautious"),
        NPCDialogueDefinition("andre_ask_trail", "詢問調查路線", "我可以從哪裡開始調查？",
            "先去命脈之泉與符石林看看。把你親眼確認的變化記下來，回來再與我比對。", "focused"),
    ),
    "menmesvento": (
        NPCDialogueDefinition("menmesvento_ask_names", "詢問流塵谷的名字", "為什麼這裡的人如此重視名字？",
            "這裡的風很快就會抹去足跡。有些人只盼自己的名字仍有人願意聽見；先聽他們說吧。", "solemn"),
        NPCDialogueDefinition("menmesvento_ask_record", "詢問手中的古卷", "你在古卷裡記錄什麼？",
            "我記下願意留下的名字與親眼可證的往事。書頁上還有許多未釐清的痕跡，現在不能把猜測當成答案。", "thoughtful"),
    ),
    "dasso": (
        NPCDialogueDefinition("dasso_ask_1", "詢問聖火", "這裡的聖火目前有什麼異常？", _ELDER_REPLY, "firm",
            keep_authored_dialogue=True),
        NPCDialogueDefinition("dasso_ask_2", "詢問長老會", "長老會正在調查什麼？", _ELDER_REPLY, "guarded",
            keep_authored_dialogue=True),
    ),
    "seth": (
        NPCDialogueDefinition("seth_ask_1", "詢問去向", "你想往哪個方向走？", _SETH_REPLY, "wary"),
        NPCDialogueDefinition("seth_ask_2", "詢問風沙", "流塵谷最近的風沙有什麼變化？", _SETH_REPLY, "guarded"),
        NPCDialogueDefinition("seth_offer_to_listen", "表示願意先聽", "我不替你決定去向；你可以先說發生了什麼。",
            "你願意先聽？……我沒想到。先別靠太近，讓我把話說完。", "surprised", keep_authored_dialogue=True),
    ),
    "syra": (
        NPCDialogueDefinition("syra_ask_1", "詢問記錄盒", "你懷裡的記錄盒是做什麼的？", _SYRA_REPLY, "guarded"),
        NPCDialogueDefinition("syra_ask_2", "詢問旅途", "你是怎麼來到流塵谷的？", _SYRA_REPLY, "wary"),
        NPCDialogueDefinition("syra_ask_elder_pursuit", "提到長老會", "長老會是不是正在追查這只記錄盒？",
            "先別在這裡提他們。……也別碰這只盒子。", "fearful"),
    ),
}

# 達索的回應依玩家進度改變：未調查聖火 → 拒答並提示；調查過、還沒告知 → 可以告知；
# 告知之後 → 詢問聖火、長老會都會得到回答。
DASSO_TELL_OBSERVATION_ID = "dasso_tell_observation"
DASSO_TELL_OBSERVATION = NPCDialogueDefinition(
    DASSO_TELL_OBSERVATION_ID, "告知達索你觀察到的現象",
    "我告訴達索：聖火的火焰忽大忽小，很不穩定，連木乃伊也被送進火裡輪迴。",
    "……你倒是看得仔細。聖火燒去前世的記憶，讓靈魂重新開始，這是人族的根本。火焰最近確實不太穩，長老會自然會處理——用不著外人操心。",
    "measured", keep_authored_dialogue=True,
)
# 塞特：表示願意先聽之後，可以安靜等他把自己的事說完（邊境抉擇之前）。
SETH_WAIT_ID = "seth_wait_for_story"
SETH_WAIT = NPCDialogueDefinition(
    SETH_WAIT_ID, "安靜等塞特說下去", "我沒有催他，安靜地等塞特說下去。",
    "……我在流塵谷醒過四次了。每過一百年，族人就因為思念把我埋得更深，我就得再醒來一次，重新記起每一個死去的人。"
    "最近，我開始記不清了——我見過同伴碎成裂沙者的樣子，我不要變成那樣。所以我逃出來……人族的聖火，是我唯一能忘記一切的地方。",
    "pleading", keep_authored_dialogue=True,
)
# 邊境抉擇之後，塞特與希拉依玩家的選擇改變態度（關係值也會跟著變化）
SETH_AFTER_HELP = (
    NPCDialogueDefinition("seth_ask_way_after_help", "詢問去向", "接下來你們要往哪裡走？",
        "有你幫忙，我總算看得見出口了。等走到聖火那裡……我想，我終於可以休息了。", "grateful",
        keep_authored_dialogue=True),
    NPCDialogueDefinition("seth_ask_wind_after_help", "詢問風沙", "這一路的風沙還好嗎？",
        "風還是一樣大。可是這次，我不用再一個人頂著它走了。", "warm", keep_authored_dialogue=True),
)
SETH_AFTER_REPORT = (
    NPCDialogueDefinition("seth_ask_after_report", "詢問去向", "接下來你們要往哪裡走？",
        "……你把我們交給了長老會。我沒什麼好跟你說的。", "hostile", keep_authored_dialogue=True),
)
SYRA_AFTER_HELP = (
    NPCDialogueDefinition("syra_ask_box_after_help", "詢問記錄盒", "那只記錄盒現在安全了嗎？",
        "暫時是。謝謝你願意幫我們——等我被好好埋下，這一世記下的事才不會白白消失。", "grateful",
        keep_authored_dialogue=True),
    NPCDialogueDefinition("syra_ask_journey_after_help", "詢問旅途", "你們打算怎麼走下去？",
        "我和塞特會繼續往前走。如果你哪天在圖書館看見被刻意抹去的紀錄……那就是我們想留給你的東西。", "warm",
        keep_authored_dialogue=True),
)
SYRA_AFTER_REPORT = (
    NPCDialogueDefinition("syra_ask_after_report", "詢問旅途", "你們打算怎麼走下去？",
        "別再問了。你已經做了選擇，我們只能自己想辦法。", "hostile", keep_authored_dialogue=True),
)

DASSO_AFTER_OBSERVATION = (
    NPCDialogueDefinition("dasso_ask_fire_after", "詢問聖火", "聖火最近的不穩定，是怎麼回事？",
        "聖火燃燒了千年，偶有起伏並不稀奇。長老會已經在看著它——你不必知道得更多。", "firm",
        keep_authored_dialogue=True),
    NPCDialogueDefinition("dasso_ask_elders_after", "詢問長老會", "長老會打算怎麼處理聖火？",
        "長老會守護人族的秩序，聖火的事自有長老們決定。等你更值得信任，或許會有人告訴你更多。", "guarded",
        keep_authored_dialogue=True),
)

NPC_DIALOGUE_BY_ID = {
    choice.choice_id: choice
    for choices in (
        *NPC_DIALOGUE_CHOICES.values(), (DASSO_TELL_OBSERVATION,), DASSO_AFTER_OBSERVATION,
        (SETH_WAIT,), SETH_AFTER_HELP, SETH_AFTER_REPORT, SYRA_AFTER_HELP, SYRA_AFTER_REPORT,
    )
    for choice in choices
}


def npc_dialogue_definitions(npc_id: str, completed_choice_ids: set[str]) -> tuple[NPCDialogueDefinition, ...]:
    """目前可用的固定對話；達索依是否調查過聖火、是否已告知而不同。"""

    if npc_id == "dasso":
        if DASSO_TELL_OBSERVATION_ID in completed_choice_ids:
            return DASSO_AFTER_OBSERVATION
        if "observe_sacred_fire" in completed_choice_ids:
            return (DASSO_TELL_OBSERVATION,)
    if npc_id in {"seth", "syra"}:
        if "border_report" in completed_choice_ids:
            return SETH_AFTER_REPORT if npc_id == "seth" else SYRA_AFTER_REPORT
        if "border_help_both" in completed_choice_ids:
            return SETH_AFTER_HELP if npc_id == "seth" else SYRA_AFTER_HELP
    if npc_id == "seth" and "seth_offer_to_listen" in completed_choice_ids:
        # 表示願意先聽之後，這個選項就不再出現；改成可以安靜等他說完（只能一次）
        remaining = tuple(choice for choice in NPC_DIALOGUE_CHOICES["seth"] if choice.choice_id != "seth_offer_to_listen")
        if SETH_WAIT_ID not in completed_choice_ids and "border_ignore" not in completed_choice_ids:
            return (*remaining, SETH_WAIT)
        return remaining
    return NPC_DIALOGUE_CHOICES.get(npc_id, ())
