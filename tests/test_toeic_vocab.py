"""词汇表数据完整性: 构建管线产物对账 (词数 / 话题 / 字段 / 音频)。

三层词库 (1.1.0 扩容批): Barron's 610 (带例句翻译与音频) + 通用高频 +
进阶高频 (释义/音标/双语例句来自 english-vocabulary, 无音频走 TTS)。
1.1.1 起存储在随仓只读 vocab.sqlite (topics/words/word_topics)。"""
import sqlite3
from contextlib import closing
from pathlib import Path

from app.toeic import vocab

STATIC = Path(vocab.__file__).resolve().parent / "static"


def test_sqlite_store_sound():
    """词库 SQLite 文件本体: user_version 钉版本, integrity ok, 表数 = 装载数。"""
    assert vocab.db_path().is_file()
    with closing(sqlite3.connect(f"{vocab.db_path().as_uri()}?mode=ro", uri=True)) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == 1
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        n_topics = con.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        n_words = con.execute("SELECT COUNT(*) FROM words").fetchone()[0]
        n_links = con.execute("SELECT COUNT(*) FROM word_topics").fetchone()[0]
    assert n_topics == len(vocab.TOPICS)
    assert n_words == vocab.TOTAL_WORDS
    assert n_links == sum(len(w["topics"]) for w in vocab.WORDS)
    assert not (vocab.db_path().parent / "vocab.json").exists()   # 旧产物退役


def test_counts_pinned():
    """词表规模: 第一层钉死 610; 三层合计与音频/例句结构自洽。"""
    barrons = [w for w in vocab.WORDS if w["audio"]]
    assert len(barrons) == 610
    assert vocab.TOTAL_WORDS == len(vocab.WORDS) >= 4000   # 扩容后 ≈ 4900
    assert len(vocab.TOPICS) == 50 + sum(
        1 for t in vocab.TOPICS if t["id"].startswith(("core-", "toefl-")))


def test_word_fields_complete():
    """每个词: 中文释义与双语例句必有 (1.2.0 起全覆盖); 第一层音频在盘上。"""
    for w in vocab.WORDS:
        assert w["word"] and w["zh"], w["id"]
        assert w["example"] and w["example_zh"], f"{w['id']} 缺双语例句"
        assert w["topics"] and len(w["topics"]) <= 2   # Barron's 个别词跨双话题
        for tid in w["topics"]:
            assert tid in vocab.TOPIC_BY_ID
        if w["audio"]:
            assert (STATIC / "audio" / w["audio"]).is_file(), w["id"]


def test_ids_unique_and_audio_flat():
    """词 id 唯一; 音频文件 = 声称带音频的词 (扁平目录)。"""
    ids = [w["id"] for w in vocab.WORDS]
    assert len(ids) == len(set(ids))
    audio = list((STATIC / "audio").glob("*.mp3"))
    assert len(audio) == sum(1 for w in vocab.WORDS if w["audio"])


def test_topics_shape():
    """话题: id 唯一、中文名齐; Barron's 每话题 8-16 词, 伪话题 50 词一组。"""
    tids = [t["id"] for t in vocab.TOPICS]
    assert len(tids) == len(set(tids))
    for t in vocab.TOPICS:
        assert t["zh"] and t["en"] and t["zh"] != t["en"]
        n = len(vocab.WORDS_BY_TOPIC[t["id"]])
        if t["id"].startswith(("core-", "toefl-")):
            # 伪话题 50 词一组, 每层末组余数收尾
            assert 1 <= n <= 50, t["id"]
        else:
            assert 8 <= n <= 16, t["id"]


def test_order_index_matches():
    """ORDER_INDEX 与 WORDS 同构。"""
    assert vocab.ORDER_INDEX[vocab.WORDS[0]["id"]] == 0
    assert vocab.ORDER_INDEX[vocab.WORDS[-1]["id"]] == vocab.TOTAL_WORDS - 1
