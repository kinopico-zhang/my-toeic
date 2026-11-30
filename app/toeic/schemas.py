"""My TOEIC 的请求/响应模型 (pydantic)。卡片字段与 vocab.json 词条同构,
多带学习状态 (box / reps)。"""
from datetime import datetime

from pydantic import BaseModel, Field


class CardOut(BaseModel):
    """一张卡: 词条全文 + 当前盒子状态。"""

    id: str
    word: str
    pos: str
    phonetic: str = ""
    zh: str
    en: str = ""
    example: str
    example_zh: str
    topics: list[str]
    audio: str
    box: int = 0
    reps: int = 0


class SessionOut(BaseModel):
    """一次学习会话: 到期复习卡 (due 升序) + 当日新词 (话题序) 补足配额。"""

    queue: list[CardOut]
    new_count: int            # 今日已见新词数
    new_per_day: int          # 每日新词配额
    streak: int


class GradeRequest(BaseModel):
    """判分: word = 词条 id (slug), known = 自评认识与否。"""

    word: str
    known: bool


class GradeResponse(BaseModel):
    """判分落库后的回执 (前端刷新牌面与余量)。"""

    word: str
    box: int
    due_at: datetime
    new_remaining: int
    streak: int


class SummaryOut(BaseModel):
    """总览: 词量 / 学习态 / 今日到期与余量 / 连续天数 / 盒子分布。"""

    total: int
    studied: int              # 见过的词 (有进度行)
    learned: int              # box ≥ 1
    mastered: int             # box = 6
    due: int                  # 当前到期该复习的
    new_remaining: int        # 今日新词余量
    new_per_day: int
    streak: int
    boxes: list[int]          # 盒子 0..6 的词数


class TopicOut(BaseModel):
    """话题 + 该话题的进度统计。"""

    id: str
    en: str
    zh: str
    order: int
    total: int
    studied: int
    learned: int
    mastered: int


class WordOut(BaseModel):
    """词库浏览的一行 (卡片字段 + 盒子状态 + 例句)。"""

    id: str
    word: str
    pos: str
    phonetic: str = ""
    zh: str
    audio: str
    box: int = 0
    example: str = ""
    example_zh: str = ""


class SettingsOut(BaseModel):
    """每日新词量设置。"""

    new_per_day: int = Field(ge=1, le=50)


class SettingsRequest(BaseModel):
    """改每日新词量 (夹进 [1, 50])。"""

    new_per_day: int = Field(ge=1, le=50)
