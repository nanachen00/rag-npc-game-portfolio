"""NPC 第一次開口時的自我介紹：幫第一次接觸的玩家認識角色。

固定台詞、不呼叫模型；只說玩家初見時就該知道的公開身分，不提前揭露真相或伏筆。
"""

from backend.schemas.game_state import GameState
from backend.schemas.story import SpeakerType, StoryProposal

INTRODUCED_FLAG = "npc_introduced"

NPC_INTRODUCTIONS: dict[str, str] = {
    "andre": "我是安德烈，鳴霖的精靈，平常在各地邊界追查裂隙和地脈的異動。",
    "vidalia": "我是維達利亞，鳴霖最早的精靈，也在議會裡替人族與木乃伊調停。很少有東西能讓我好奇了——你是其中之一。",
    "menmesvento": "我是門梅司文托，住在流塵谷的隱者。這片沙谷裡每一個名字，我都替它們記著。你若只是路過，就別打擾太久。",
    "dasso": "我是達索，火焰長老會的首席長老。烈燚原的聖火、法律與秩序，都在長老會的掌握之中。外來者，你最好說清楚來意。",
    "seth": "……我叫塞特，從流塵谷來的。別問我為什麼離開，那些事我已經記得太久了。",
    "syra": "我是希拉，以前在烈燚原的記憶圖書館當助理記錄員。現在……我只是一個不想被忘記的逃亡者。",
}


def add_npc_introductions(proposal: StoryProposal, state: GameState) -> tuple[StoryProposal, list[str]]:
    """在尚未自我介紹過的 NPC 第一句台詞前加上自我介紹。

    回傳更新後的提案與這次介紹的角色；呼叫端在回合成立後再把角色記入旗標，
    所以回合失敗時下次仍會介紹。只看「角色有沒有親口說話」，旁觀見證不算。
    """

    introduced = set(state.flags.get(INTRODUCED_FLAG) or [])
    added: list[str] = []
    lines = []
    for line in proposal.proposed_dialogue:
        npc_id = line.speaker_id or ""
        if (
            line.speaker_type == SpeakerType.NPC
            and npc_id in NPC_INTRODUCTIONS
            and npc_id not in introduced
            and npc_id not in added
        ):
            line = line.model_copy(update={"text": f"{NPC_INTRODUCTIONS[npc_id]}\n{line.text}"})
            added.append(npc_id)
        lines.append(line)
    if not added:
        return proposal, []
    return proposal.model_copy(update={"proposed_dialogue": lines}), added


def record_npc_introductions(state: GameState, npc_ids: list[str]) -> None:
    introduced = list(state.flags.get(INTRODUCED_FLAG) or [])
    state.flags[INTRODUCED_FLAG] = introduced + [npc_id for npc_id in npc_ids if npc_id not in introduced]
