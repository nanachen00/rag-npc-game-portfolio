"""場景卡：第一次抵達場景或進入新的一幕時，告訴玩家這裡的故事背景。

只寫玩家當下該知道的事，不提前揭露真相。每張卡只自動跳出一次（記在旗標），
目前場景與目前這一幕的內容另外放進玩家畫面，供旅人指南重看。
"""

from backend.schemas.game_state import GameState, StoryPhase
from backend.schemas.scene_story import SceneStory

SEEN_FLAG = "seen_prologues"

# 開場的第一幕卡由前端在關掉旅途前導時顯示（新遊戲沒有「抵達」的回合）；
# 平衡議會的場景卡只放進旅人指南。維塔沉眠之所作為終幕的開場。
OPENING_KEYS = frozenset(("act:Act1_Approaching", "scene:minglin"))

SCENE_PROLOGUES: dict[str, SceneStory] = {
    "minglin": SceneStory(
        kind="scene", title="平衡議會",
        narration="鳴霖的議會庭坐落在古林深處。維達利亞在這裡替人族與木乃伊調停，也守望著命脈之泉。",
        direction="向維達利亞報告你的所見，她會告訴你接下來該往哪裡去。",
    ),
    "minglin_life_spring": SceneStory(
        kind="scene", title="命脈之泉",
        narration="鳴霖的生命從這口泉水流出。最近它停止擴張，灰燼卻開始浮在水面上。",
        direction="查看泉邊的異狀，它會指向更遠的地方。",
    ),
    "minglin_rune_grove": SceneStory(
        kind="scene", title="符石林",
        narration="古老的符石刻著各族留下的記號。有些早已被風磨平，有些卻像剛刻上去。",
        direction="解讀符文，找出異象指向的方向。",
    ),
    "lieyi_plains": SceneStory(
        kind="scene", title="烈燚原",
        narration="人族在聖火旁出生、死去、再轉生。火焰長老會統治這裡，連記憶都有人管理。",
        direction="觀察聖火，弄清楚長老會在打算什麼。",
    ),
    "liuchen_valley": SceneStory(
        kind="scene", title="流塵谷",
        narration="木乃伊在黃沙中保存記憶，也背負著無法遺忘的痛苦。這裡的人害怕被遺忘，更勝於害怕死亡。",
        direction="聽聽他們記住的名字，找出谷地與異象的關係。",
    ),
    "border_ruins": SceneStory(
        kind="scene", title="邊境廢墟",
        narration="各族的邊界在這裡交會，也在這裡崩壞。逃離族群的人，躲在廢墟裡尋找出路。",
        direction="聽兩位逃亡者的請求，你的選擇會改變他們的命運。",
    ),
    "memory_library": SceneStory(
        kind="scene", title="古老記憶藏庫",
        narration="被封存的歷史沉睡在這裡，有些紀錄被刻意藏了起來。",
        direction="查閱紀錄，追問那些你一直沒有答案的問題。",
    ),
    "veta_source": SceneStory(
        kind="act", title="終幕・夢的去向",
        narration="所有的路都通向沉睡的巨龍。你接下來的回答，將決定這個世界醒來、繼續沉睡，或是被奪走。",
        direction="回答維塔的三個問題，選擇世界的去向。",
    ),
}

ACT_PROLOGUES: dict[StoryPhase, SceneStory] = {
    StoryPhase.ACT1_APPROACHING: SceneStory(
        kind="act", title="第一幕・林中的異象",
        narration="你在鳴霖的林間醒來，想不起自己從哪裡來。命脈之泉近來停止擴張，各地也開始出現說不清的異象。",
        direction="先跟安德烈和維達利亞談談，接下調查異象的任務。",
    ),
    StoryPhase.ACT2_MIDTERM: SceneStory(
        kind="act", title="第二幕・異象擴散",
        narration="鳴霖之外的異象不再是偶然。泉水、聖火與黃沙之間的平衡正在鬆動，各方也開始注意到你。",
        direction="調查邊境，決定你站在哪一邊，並尋找自己來歷的線索。",
    ),
    StoryPhase.ACT3_FREEDOM: SceneStory(
        kind="act", title="第三幕・真相的重量",
        narration="你開始看見這個世界不願被看見的一面。每一個真相都帶來選擇，而每個人都希望你選他們那一邊。",
        direction="拼湊真相，在前往維塔之前，決定你相信誰。",
    ),
}


def current_scene_story(state: GameState) -> SceneStory | None:
    return SCENE_PROLOGUES.get(state.current_scene_id)


def current_act_story(state: GameState) -> SceneStory | None:
    return ACT_PROLOGUES.get(state.story_phase)


def collect_new_prologues(state: GameState) -> list[SceneStory]:
    """回傳這回合該跳出的場景卡（先幕、後場景），並記為已看過。"""

    if state.game_status != "active":
        return []
    seen = list(state.flags.get(SEEN_FLAG) or [])
    cards: list[SceneStory] = []
    for key, card in (
        (f"act:{state.story_phase.value}", ACT_PROLOGUES.get(state.story_phase)),
        (f"scene:{state.current_scene_id}", SCENE_PROLOGUES.get(state.current_scene_id)),
    ):
        if card is not None and key not in seen and key not in OPENING_KEYS:
            seen.append(key)
            cards.append(card)
    if cards:
        state.flags[SEEN_FLAG] = seen
    return cards
