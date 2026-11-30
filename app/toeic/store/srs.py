"""Leitner 盒子的纯逻辑 (无 IO, 好测; queries.py 负责落库)。

间隔表 (天): box 1..6 → 1 / 2 / 4 / 7 / 15 / 30。
判「认识」盒子升一级 (封顶 6, 已掌握的仍按 30 天周期回炉);
判「不认识」盒子归零, 当次会话内稍后再见 (due = now, 下次会话立刻到期)。
每日节奏按本地自然日 (config.LOCAL_TZ) 记账, 跨日归零。
"""
from datetime import date, datetime, timedelta, timezone

INTERVALS_DAYS: tuple[int, ...] = (1, 2, 4, 7, 15, 30)
MAX_BOX = 6
MIN_NEW_PER_DAY, MAX_NEW_PER_DAY = 1, 50


def utc_now() -> datetime:
    """当前 UTC (naive, 与库里存的口径一致)。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def next_state(box: int, known: bool,
               now: datetime | None = None) -> tuple[int, datetime]:
    """判分后的 (新盒子, 新到期时间)。

    认识: 盒子 +1 封顶 6, 到期 = now + 间隔[新盒子-1];
    不认识: 盒子归 0, 到期 = now (本会话重入队 / 下次会话立即到期)。"""
    if now is None:
        now = utc_now()
    if known:
        new_box = min(box + 1, MAX_BOX)
        return new_box, now + timedelta(days=INTERVALS_DAYS[new_box - 1])
    return 0, now


def is_due(due_at: datetime, now: datetime | None = None) -> bool:
    """到期 = 该再见的时候 (含「不认识」刚归零 due=now 的牌)。"""
    if now is None:
        now = utc_now()
    return due_at <= now


def rolled_over(daily_date: str, today: str) -> bool:
    """每日配额的「今天」已翻篇 (新词计数要归零)。"""
    return daily_date != today


def next_streak(last_study: str, streak: int, today: str) -> int:
    """今天第一次判分后的连续天数: 昨天学过 → +1; 断档 (或首次) → 1;
    today 已学过 (不该走到这) → 原值。"""
    if last_study == today:
        return streak
    try:
        yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    except ValueError:
        return 1
    return streak + 1 if last_study == yesterday else 1


def clamp_new_per_day(value: int) -> int:
    """每日新词量夹进 [1, 50]。"""
    return max(MIN_NEW_PER_DAY, min(MAX_NEW_PER_DAY, value))
