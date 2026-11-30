"""词汇表装载: vocab_data/vocab.sqlite 随仓分发, import 时一次读入建索引。

数据由 scripts/build_vocab.py 离线生成 (三层词库: Barron's 商务核心 +
通用高频 + 进阶高频, 中文释义与例句翻译构建期固化) —— 运行时只读,
不再碰外部数据源。

存储口径 (1.1.1 起): SQLite 单库随仓走 (topics / words / word_topics
三表, user_version 钉格式版本), 只读模式打开 —— 词库是随仓分发的只读
数据, 必须跟代码一起 rsync 上 NAS (data/ 是 NAS 自留地, 放那儿发不了
版); 可写的进度库在 data/mytoeic.db (store 包), 两库分离。
"""
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Final

_DB_PATH = Path(__file__).resolve().parent / "vocab_data" / "vocab.sqlite"
_USER_VERSION: Final[int] = 1   # 词库文件格式版本 (schema 变更时升)


def _connect() -> sqlite3.Connection:
    """只读连接 (mode=ro): 词库永不运行时写入, 双进程共用也无锁竞争。"""
    return sqlite3.connect(f"{_DB_PATH.as_uri()}?mode=ro", uri=True)


def _load() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """读出 topics / words (按建库序), 组装每词的话题引用表。"""
    with closing(_connect()) as con:
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version != _USER_VERSION:
            raise RuntimeError(f"词库格式版本不符: {version} != {_USER_VERSION}")
        con.row_factory = sqlite3.Row
        topics = [{"id": r["id"], "en": r["en"], "zh": r["zh"],
                   "order": r["sort"]}
                  for r in con.execute(
                      "SELECT id, en, zh, sort FROM topics ORDER BY sort")]
        words = [{"id": r["id"], "word": r["word"], "pos": r["pos"],
                  "phonetic": r["phonetic"], "zh": r["zh"], "en": r["en"],
                  "example": r["example"], "example_zh": r["example_zh"],
                  "audio": r["audio"], "topics": []}
                 for r in con.execute(
                     "SELECT id, word, pos, phonetic, zh, en, example, "
                     "example_zh, audio FROM words ORDER BY sort")]
        links = [(r["word_id"], r["topic_id"]) for r in con.execute(
            "SELECT word_id, topic_id FROM word_topics ORDER BY word_id")]
    topic_sort = {t["id"]: i for i, t in enumerate(topics)}
    by_id = {w["id"]: w for w in words}
    for word_id, topic_id in links:
        word = by_id.get(word_id)
        if word is not None and topic_id in topic_sort:
            word["topics"].append(topic_id)
    for word in words:   # 话题引用按教材序 (跨双话题的 Barron's 词稳定)
        word["topics"].sort(key=topic_sort.__getitem__)
    return topics, words


_TOPICS, _WORDS = _load()

TOPICS: Final[list[dict[str, Any]]] = _TOPICS      # 按教材/词频序 (sort 同下标)
WORDS: Final[list[dict[str, Any]]] = _WORDS        # 三层拼接序 = 新词发放序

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


def db_path() -> Path:
    """词库文件路径 (构建/诊断用)。"""
    return _DB_PATH
