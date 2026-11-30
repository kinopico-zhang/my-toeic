"""SRS 纯逻辑单测: 盒子推进 / 到期 / 每日节奏 / 连续天数 (无 IO)。"""
from datetime import datetime, timedelta

from app.toeic.store import srs


NOW = datetime(2026, 11, 30, 12, 0, 0)


def test_known_advances_box_and_due():
    """认识: 盒子逐级升, 到期间隔按新盒子取。"""
    assert srs.next_state(0, True, NOW) == (1, NOW + timedelta(days=1))
    assert srs.next_state(1, True, NOW) == (2, NOW + timedelta(days=2))
    assert srs.next_state(2, True, NOW) == (3, NOW + timedelta(days=4))
    assert srs.next_state(3, True, NOW) == (4, NOW + timedelta(days=7))
    assert srs.next_state(4, True, NOW) == (5, NOW + timedelta(days=15))
    assert srs.next_state(5, True, NOW) == (6, NOW + timedelta(days=30))


def test_known_caps_at_mastered():
    """已掌握 (盒 6) 再认识: 原地 6, 仍按 30 天周期回炉。"""
    assert srs.next_state(6, True, NOW) == (6, NOW + timedelta(days=30))


def test_unknown_resets_to_zero_due_now():
    """不认识: 归 0 且立即到期 (本回合重见 / 下次组队立刻排队)。"""
    assert srs.next_state(5, False, NOW) == (0, NOW)


def test_is_due_boundary():
    """到期含等于当下; 未来不到期。"""
    assert srs.is_due(NOW, NOW)
    assert srs.is_due(NOW - timedelta(seconds=1), NOW)
    assert not srs.is_due(NOW + timedelta(seconds=1), NOW)


def test_rolled_over():
    """跨日翻篇: 日期串不同即翻篇。"""
    assert srs.rolled_over("2026-11-29", "2026-11-30")
    assert not srs.rolled_over("2026-11-30", "2026-11-30")


def test_next_streak_chain_and_break():
    """昨天学过 → +1; 断档/首次 → 1。"""
    assert srs.next_streak("2026-11-29", 4, "2026-11-30") == 5
    assert srs.next_streak("2026-11-28", 4, "2026-11-30") == 1
    assert srs.next_streak("", 0, "2026-11-30") == 1


def test_next_streak_same_day_keeps():
    """同日再判: 原值 (调用方保证只在首次时调, 这里兜口径)。"""
    assert srs.next_streak("2026-11-30", 7, "2026-11-30") == 7


def test_clamp_new_per_day():
    """配额夹 [1, 50]。"""
    assert srs.clamp_new_per_day(0) == 1
    assert srs.clamp_new_per_day(10) == 10
    assert srs.clamp_new_per_day(99) == 50
