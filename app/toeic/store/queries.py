"""进度查询与判分落库 (webapp 之下的业务层; srs.py 是纯逻辑)。"""
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...config import LOCAL_TZ
from .. import vocab
from ..schemas import (CardOut, GradeResponse, SessionOut, SummaryOut,
                       TopicOut, WordOut)
from . import srs
from .models import Daily, Progress


def _local_today(now: datetime | None = None) -> str:
    """本地自然日 (进度记账日, 默认北京时间)。"""
    if now is None:
        now = srs.utc_now()
    return now.replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ).date().isoformat()


def _ensure_daily(db: Session, user_id: str, today: str) -> Daily:
    """取/建每日节奏行, 顺手处理跨日归零 (new_count 只算「今天」的)。"""
    row = db.get(Daily, user_id)
    if row is None:
        row = Daily(user_id=user_id, new_per_day=10, new_date=today,
                    new_count=0, streak=0, last_study_date="")
        db.add(row)
    elif srs.rolled_over(row.new_date, today):
        row.new_date = today
        row.new_count = 0
    return row


def _progress_rows(db: Session, user_id: str) -> dict[str, Progress]:
    """该用户全部进度行 (词 id → 行; 词汇表换血后不认识的 id 照样带着,
    统计时按 WORD_BY_ID 过滤)。"""
    rows = db.execute(
        select(Progress).where(Progress.user_id == user_id)).scalars().all()
    return {r.word_id: r for r in rows}


def _card(word: dict[str, Any], row: Progress | None) -> CardOut:
    """词条 + 状态 → 卡片。"""
    return CardOut(
        id=word["id"], word=word["word"], pos=word["pos"],
        phonetic=word["phonetic"], zh=word["zh"], en=word["en"],
        example=word["example"], example_zh=word["example_zh"],
        topics=word["topics"], audio=word["audio"],
        box=row.box if row else 0, reps=row.reps if row else 0)


def summary(db: Session, user_id: str) -> SummaryOut:
    """总览 (前端「我的」页 + 会话头部)。"""
    today = _local_today()
    daily = _ensure_daily(db, user_id, today)
    now = srs.utc_now()
    boxes = [0] * (srs.MAX_BOX + 1)
    studied = learned = mastered = due = 0
    for row in _progress_rows(db, user_id).values():
        if row.word_id not in vocab.WORD_BY_ID:
            continue
        studied += 1
        boxes[row.box] += 1
        if row.box >= 1:
            learned += 1
        if row.box >= srs.MAX_BOX:
            mastered += 1
        if srs.is_due(row.due_at, now):
            due += 1
    return SummaryOut(
        total=vocab.TOTAL_WORDS, studied=studied, learned=learned,
        mastered=mastered, due=due,
        new_remaining=max(0, daily.new_per_day - daily.new_count),
        new_per_day=daily.new_per_day, streak=daily.streak, boxes=boxes)


def build_session(db: Session, user_id: str) -> SessionOut:
    """组队: 到期复习卡 (due 升序, 同刻按词序) + 新词按话题序补足当日余量。

    新词的配额在判分时才记账 (build 时不烧) —— 半途弃卡不算见过。"""
    today = _local_today()
    daily = _ensure_daily(db, user_id, today)
    now = srs.utc_now()
    rows = _progress_rows(db, user_id)
    due_rows = [r for r in rows.values()
                if r.word_id in vocab.WORD_BY_ID and srs.is_due(r.due_at, now)]
    due_rows.sort(key=lambda r: (r.due_at,
                                  vocab.ORDER_INDEX.get(r.word_id, 0)))
    remaining = max(0, daily.new_per_day - daily.new_count)
    fresh = [w for w in vocab.WORDS if w["id"] not in rows][:remaining]
    queue = [_card(vocab.WORD_BY_ID[r.word_id], r) for r in due_rows] \
        + [_card(w, None) for w in fresh]
    return SessionOut(queue=queue, new_count=daily.new_count,
                      new_per_day=daily.new_per_day, streak=daily.streak)


def grade(db: Session, user_id: str, word_id: str, known: bool) -> GradeResponse:
    """判分落库: 盒子推进 + 新词记账 + 连续天数。

    首见 (无进度行) 的词按新词计一口配额; 不认识的盒子归零、本会话重见。"""
    word = vocab.WORD_BY_ID.get(word_id)
    if word is None:
        raise KeyError(word_id)
    today = _local_today()
    daily = _ensure_daily(db, user_id, today)
    now = srs.utc_now()
    row = db.get(Progress, (user_id, word_id))
    if row is None:
        row = Progress(user_id=user_id, word_id=word_id, box=0, due_at=now,
                        reps=0, lapses=0)
        db.add(row)
        daily.new_count += 1
    new_box, due_at = srs.next_state(row.box, known, now)
    row.box, row.due_at, row.last_seen = new_box, due_at, now
    row.reps += 1
    if not known:
        row.lapses += 1
    if daily.last_study_date != today:
        daily.streak = srs.next_streak(
            daily.last_study_date, daily.streak, today)
        daily.last_study_date = today
    db.commit()
    return GradeResponse(
        word=word_id, box=new_box, due_at=due_at,
        new_remaining=max(0, daily.new_per_day - daily.new_count),
        streak=daily.streak)


def topic_progress(db: Session, user_id: str) -> list[TopicOut]:
    """50 话题 × 各自的进度 (词库页)。"""
    rows = _progress_rows(db, user_id)
    out: list[TopicOut] = []
    for topic in vocab.TOPICS:
        studied = learned = mastered = 0
        for w in vocab.WORDS_BY_TOPIC[topic["id"]]:
            row = rows.get(w["id"])
            if row is None:
                continue
            studied += 1
            if row.box >= 1:
                learned += 1
            if row.box >= srs.MAX_BOX:
                mastered += 1
        out.append(TopicOut(
            id=topic["id"], en=topic["en"], zh=topic["zh"],
            order=topic["order"], total=len(vocab.WORDS_BY_TOPIC[topic["id"]]),
            studied=studied, learned=learned, mastered=mastered))
    return out


def topic_words(db: Session, user_id: str, topic_id: str) -> list[WordOut]:
    """话题内的词表 (浏览用, 带盒子状态)。"""
    if topic_id not in vocab.TOPIC_BY_ID:
        raise KeyError(topic_id)
    rows = _progress_rows(db, user_id)
    return [WordOut(
        id=w["id"], word=w["word"], pos=w["pos"], phonetic=w["phonetic"],
        zh=w["zh"], audio=w["audio"],
        box=rows[w["id"]].box if w["id"] in rows else 0,
        example=w["example"], example_zh=w["example_zh"])
        for w in vocab.WORDS_BY_TOPIC[topic_id]]


def get_settings(db: Session, user_id: str) -> int:
    """每日新词量 (没行 = 默认 10)。"""
    daily = db.get(Daily, user_id)
    return daily.new_per_day if daily else 10


def set_settings(db: Session, user_id: str, new_per_day: int) -> int:
    """改每日新词量 (夹 [1, 50]), 顺手把当日记账翻到今天。"""
    today = _local_today()
    daily = _ensure_daily(db, user_id, today)
    daily.new_per_day = srs.clamp_new_per_day(new_per_day)
    db.commit()
    return daily.new_per_day
