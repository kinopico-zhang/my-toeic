"""词汇表数据完整性: 构建管线产物对账 (词数 / 话题 / 字段 / 音频)。"""
from pathlib import Path

from app.toeic import vocab

STATIC = Path(vocab.__file__).resolve().parent / "static"


def test_counts_pinned():
    """词表规模钉死: 610 词 / 50 话题 (Barron's 600 口径)。"""
    assert vocab.TOTAL_WORDS == 610
    assert len(vocab.TOPICS) == 50


def test_word_fields_complete():
    """每个词: 关键字段齐, 话题引用有效, 音频文件在盘上。"""
    for w in vocab.WORDS:
        assert w["word"] and w["pos"] and w["zh"] and w["example"]
        assert w["example_zh"], f"{w['id']} 缺例句翻译"
        assert w["topics"] and len(w["topics"]) <= 2
        for tid in w["topics"]:
            assert tid in vocab.TOPIC_BY_ID
        assert (STATIC / "audio" / w["audio"]).is_file(), w["id"]


def test_ids_unique_and_audio_flat():
    """词 id 唯一; 音频文件数与词数一致 (扁平目录)。"""
    ids = [w["id"] for w in vocab.WORDS]
    assert len(ids) == len(set(ids))
    audio = list((STATIC / "audio").glob("*.mp3"))
    assert len(audio) == vocab.TOTAL_WORDS


def test_topic_fields_and_coverage():
    """话题: id 唯一、中文名齐、每个话题都有词。"""
    tids = [t["id"] for t in vocab.TOPICS]
    assert len(tids) == len(set(tids))
    for t in vocab.TOPICS:
        assert t["zh"] and t["en"] and t["zh"] != t["en"]
        assert 8 <= len(vocab.WORDS_BY_TOPIC[t["id"]]) <= 16


def test_order_index_matches():
    """ORDER_INDEX 与 WORDS 同构。"""
    assert vocab.ORDER_INDEX[vocab.WORDS[0]["id"]] == 0
    assert vocab.ORDER_INDEX[vocab.WORDS[-1]["id"]] == vocab.TOTAL_WORDS - 1
