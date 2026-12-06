"""玩家可見的場景卡內容。"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SceneStory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["scene", "act"]
    title: str = Field(..., min_length=1, max_length=50)
    narration: str = Field(..., min_length=1, max_length=300)
    direction: str = Field(..., min_length=1, max_length=200)
