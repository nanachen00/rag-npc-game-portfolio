"""Food dialogue classification shared by the model adapter and gateway."""

import re
from typing import Literal

from backend.generation.gateway import ModelTurnRequest
from backend.schemas.player_action import ActionMode


FOOD_TOPIC = re.compile(r"(?:早餐|午餐|晚餐|吃什麼|吃什么|吃飯|吃饭|食物|餓|饿)")
_UNSUPPORTED_FOOD_CLAIM = re.compile(
    r"(?:早餐|午餐|晚餐|餐點)(?:已(?:經)?|都)(?:準備好|備好|備妥|備|做好|煮好)"
    r"|(?:早餐|午餐|晚餐|餐點)(?:就是|都是|是)(?!否|什麼|什么|要|嗎|吗|不是)"
    r"|(?:早餐|午餐|晚餐|餐點)(?:有|供應|提供|備有)(?!沒有|什麼|什么|嗎|吗|點|点)"
    r"|(?:早餐|午餐|晚餐)(?:都|只|通常|總是)(?:會|会)?吃"
    r"|準備了.{0,12}(?:餐|湯|菜)|為你煮|我可以.{0,8}煮"
    r"|拿出.{0,8}食物|拿出自己帶|特有的.{0,10}(?:湯|菜|料理)"
)
_QUEST_REDIRECT = re.compile(
    r"(?:命脈之泉|前往|任務|任务|調查|调查|結界|輪迴|結局|解鎖)"
)
_MEAL_REPLY = re.compile(r"(?:想吃|吃[點点些]|先吃|用餐|餐點|口味|清淡|肚子)")
_MEAL_TIME_REFERENCE = re.compile(
    r"(?:吃完|用完)(?:早[餐飯]|午[餐飯]|晚[餐飯]|飯)"
    r"|(?:早餐|午餐|晚餐|吃飯|吃饭|用餐)(?:之|以)?[前後后時时]"
)
_CLAUSE_SEPARATOR = re.compile(r"[，,。！？!?；;：:\n…]+")
_MEAL_HESITATION = re.compile(
    r"(?:我(?:們)?)?(?:也|其實)?"
    r"(?:(?:還沒|沒(?:有)?)(?:想好|決定|主意|有主意|拿定主意)"
    r"|還在(?:想(?:一想)?|考慮|猶豫)"
    r"|(?:還)?不(?:太)?確定"
    r"|(?:還)?不(?:太)?(?:知道|清楚)你帶了?什麼)"
    r"[呢啊呀吧]?"
)
_MEAL_QUESTION = re.compile(
    r"(?:那)?(?:你(?:們)?)?(?:有(?:沒有|沒)?(?:什麼|甚麼)?|有何)"
    r"(?:好)?(?:推薦|建議|主意)[嗎呢呀]?"
    r"|(?:那)?你(?:們)?(?:有什麼想法|怎麼想|(?:會)?(?:怎麼選|選什麼|推薦什麼))"
)
_MEAL_ASIDE = re.compile(
    r"(?:嗯+|唔+|哦+|那)?(?:你呢)?"
    r"|(?:還是|不如)(?:先)?(?:找個地方)?(?:歇(?:一歇|口氣|一下)|休息(?:一下|一會兒)?)"
)

FoodReplyIssue = Literal["food_unsupported_claim", "food_quest_redirect", "food_unclear_reply"]


def is_food_small_talk(request: ModelTurnRequest) -> bool:
    """Keep questions with authorized story knowledge on the story path."""

    return (
        request.action_mode == ActionMode.DIALOGUE
        and bool(FOOD_TOPIC.search(request.action_message))
        and not request.target_context.knowledge
    )


def food_reply_issue(text: str) -> FoodReplyIssue | None:
    """Check a reply in a confirmed meal conversation and give a safe diagnostic code."""

    if _UNSUPPORTED_FOOD_CLAIM.search(text):
        return "food_unsupported_claim"
    if _QUEST_REDIRECT.search(text):
        return "food_quest_redirect"
    # A clock reference such as “after lunch” does not make a clause about food.
    clauses = [
        _MEAL_TIME_REFERENCE.sub("", clause).strip()
        for clause in _CLAUSE_SEPARATOR.split(text)
    ]
    substantive_clauses = [clause for clause in clauses if not _MEAL_ASIDE.fullmatch(clause)]
    if substantive_clauses and all(
        FOOD_TOPIC.search(clause)
        or _MEAL_REPLY.search(clause)
        or _MEAL_HESITATION.fullmatch(clause)
        or _MEAL_QUESTION.fullmatch(clause)
        for clause in substantive_clauses
    ):
        return None
    return "food_unclear_reply"
