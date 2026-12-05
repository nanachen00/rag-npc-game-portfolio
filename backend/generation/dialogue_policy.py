"""Food dialogue classification shared by the model adapter and gateway."""

import re


FOOD_TOPIC = re.compile(r"(?:早餐|午餐|晚餐|吃什麼|吃什么|吃飯|吃饭|食物|餓|饿)")
UNSUPPORTED_FOOD_CLAIM = re.compile(
    r"(?:午餐已備|餐點已備|準備了.{0,12}(?:餐|湯|菜)|為你煮|我可以.{0,8}煮|"
    r"拿出.{0,8}食物|拿出自己帶|特有的.{0,10}(?:湯|菜|料理))"
)
