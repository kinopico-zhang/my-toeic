"""进度库模型: 每用户两行量的「每日节奏」表 + 每词一行的「盒子」表。

盒子 (Leitner): 0 = 生词/答错的词, 1..6 = 间隔递增的记忆盒, 6 = 已掌握
(仍按 30 天周期复习)。due_at 是下一次该见的时间 (UTC)。
"""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class ToeicBase(DeclarativeBase):
    """进度库自己的基类 (与账号库的 UsersBase 分开)。"""


class Progress(ToeicBase):
    """一个用户对一个词的记忆状态 (word_id = vocab.json 的 slug)。"""

    __tablename__ = "progress"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    word_id: Mapped[str] = mapped_column(String(96), primary_key=True)
    box: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime)
    reps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lapses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Daily(ToeicBase):
    """每用户一行的每日节奏: 新词配额与连续学习天数 (按本地自然日)。"""

    __tablename__ = "daily"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    new_per_day: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    # 配额记账的「今天」: 本地日期 YYYY-MM-DD (跨日自动归零)
    new_date: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    new_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_study_date: Mapped[str] = mapped_column(String(10), nullable=False,
                                                 default="")
