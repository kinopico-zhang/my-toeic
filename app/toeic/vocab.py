"""词汇表装载: vocab_data/vocab.json 随仓分发, import 时一次读入建索引。

数据由 scripts/build_vocab.py 离线生成 (Barron's 600 Essential Words 口径,
610 词 × 50 话题, 中文释义与例句翻译构建期固化) —— 运行时只读, 不再碰
外部数据源。"""
import json
from pathlib import Path
from typing import Any, Final

_DATA_PATH = Path(__file__).resolve().parent / "vocab_data" / "vocab.json"
_DATA: Final[dict[str, Any]] = json.loads(_DATA_PATH.read_text(encoding="utf-8"))

TOPICS: Final[list[dict[str, Any]]] = _DATA["topics"]          # 按教材顺序 (order 同下标)
WORDS: Final[list[dict[str, Any]]] = _DATA["words"]            # 首现顺序 = 话题分组顺序

WORD_BY_ID: Final[dict[str, dict[str, Any]]] = {w["id"]: w for w in WORDS}
TOPIC_BY_ID: Final[dict[str, dict[str, Any]]] = {t["id"]: t for t in TOPICS}
ORDER_INDEX: Final[dict[str, int]] = {w["id"]: i for i, w in enumerate(WORDS)}
# 话题 → 词 (保词序); 重复词会出现在多个话题里
WORDS_BY_TOPIC: Final[dict[str, list[dict[str, Any]]]] = {t["id"]: [] for t in TOPICS}
for _w in WORDS:
    for _tid in _w["topics"]:
        WORDS_BY_TOPIC[_tid].append(_w)

TOTAL_WORDS: Final[int] = len(WORDS)


def word_ids() -> list[str]:
    """全部词 id (词序)。"""
    return [w["id"] for w in WORDS]
