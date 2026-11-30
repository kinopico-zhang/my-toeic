"""离线数据管线: toeic-600 数据集 + english-vocabulary + ECDICT + 人工补丁
→ vocab.json + 音频。

用法 (源文件不在仓内, 以参数传入):
    python3 scripts/build_vocab.py <toeic_600_words.csv> <ecdict.csv> \
        <tflat media/audio 目录> <english-vocabulary 仓目录>

产物:
    app/toeic/vocab_data/vocab.sqlite 三层词库 (topics/words/word_topics,
                                      user_version 钉格式, 随仓只读分发)
    app/toeic/static/audio/<slug>.mp3 第一层自带发音 (第二三层走设备 TTS)

三层词库 (2026-11-30 扩容批 1.1.0 起):
    1. Barron's 商务核心 610 词 × 50 话题 (原 1.0.0 口径, 例句翻译人工译)
    2. 通用高频 = english-vocabulary「四级词汇乱序便携版」去重后,
       按 ECDICT COCA 词频升序 (高频先背), 50 词一组伪话题「通用高频 NN」
    3. 进阶高频 = 同仓「托福高频词汇精讲」同口径, 伪话题「进阶高频 NN」

第二三层的释义/音标/双语例句全部来自 english-vocabulary (zhenghaoyang24,
词频排序用 ECDICT 的 COCA frq 交叉)。清洗规则与断言见各函数; 全过才算成。
"""
import csv
import json
import re
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patches import AUDIO_ALIAS, MANUAL_IPA, MANUAL_ZH, TOPIC_ZH  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
VOCAB_DB = REPO / "app" / "toeic" / "vocab_data" / "vocab.sqlite"
USER_VERSION = 1   # 词库文件格式版本 (vocab.py 同步认这个号)
AUDIO_DIR = REPO / "app" / "toeic" / "static" / "audio"

_SCHEMA = """
CREATE TABLE topics (
  id TEXT PRIMARY KEY,
  en  TEXT NOT NULL,
  zh  TEXT NOT NULL,
  sort INTEGER NOT NULL UNIQUE
);
CREATE TABLE words (
  id TEXT PRIMARY KEY,
  word TEXT NOT NULL,
  pos TEXT NOT NULL DEFAULT '',
  phonetic TEXT NOT NULL DEFAULT '',
  zh TEXT NOT NULL,
  en TEXT NOT NULL DEFAULT '',
  example TEXT NOT NULL DEFAULT '',
  example_zh TEXT NOT NULL DEFAULT '',
  audio TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL UNIQUE
);
CREATE TABLE word_topics (
  word_id TEXT NOT NULL,
  topic_id TEXT NOT NULL,
  PRIMARY KEY (word_id, topic_id)
);
CREATE INDEX ix_word_topics_topic ON word_topics(topic_id);
"""

# ECDICT 领域行里对托业有意义的保留集合 (经济/商务/贸易), 其余领域行丢弃
KEEP_DOMAINS = {"经", "商", "贸易"}

# 第二三层的组大小 (伪话题 = 组; 50 词一组, 每组背 5 天)
GROUP_SIZE = 50
# 词性前缀 (english-vocabulary 释义形如 "adj.真诚的,...")
_POS_RE = re.compile(r"^(abbr|adj|adv|art|aux|conj|int|n|num|prep|pron|v|vi|vt)\.\s*")


def _slug(text: str) -> str:
    """词条 slug: 小写, 空格/连字符 → 下划线, 去撇号 (与音频文件名同口径)。"""
    return (text.strip().lower().replace("'", "").replace(" ", "_")
            .replace("-", "_"))


def _topic_id(name: str) -> str:
    """话题 id: 小写, & → and, 去撇号, 非字母数字段折叠成 '-'。"""
    cleaned = name.replace("&", " and ").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")


def _clean_phonetic(raw: str) -> str:
    """ECDICT 音标轻规范: ә→ə, 重音符 '→ˈ, 去原斜杠后统一包 / /。"""
    text = raw.strip().strip("/").strip()
    if not text:
        return ""
    return "/" + text.replace("ә", "ə").replace("'", "ˈ") + "/"


def _clean_ev_phonetic(raw: str) -> str:
    """english-vocabulary 音标 (多为真 IPA): 冒号长音符归一 (mu:d → muːd),
    'None' 清空, 统一包 / /。"""
    text = str(raw).strip().strip("/").strip()
    if not text or text == "None":
        return ""
    return "/" + text.replace(":", "ː") + "/"


def _clean_translation(raw: str) -> str:
    """ECDICT 中文释义按行清洗: 丢 [网络] 行与无关领域行, 最多留 4 行。"""
    kept = []
    for line in raw.replace("\\n", "\n").split("\n"):
        line = line.strip()
        if not line:
            continue
        match = re.match(r"^(\[[^\]]+\])\s*(.*)$", line)
        if match:
            domain, rest = match.group(1)[1:-1], match.group(2)
            if domain not in KEEP_DOMAINS or not rest:
                continue
            line = rest
        kept.append(line)
        if len(kept) >= 4:
            break
    return "\n".join(kept)


def load_ecdict(ecdict_csv: str) -> dict[str, dict]:
    """ECDICT → {word小写: {phonetic, translation, frq}} (首现优先)。

    frq = COCA 词频序号 (越小越常用), 第二三层的组内排序键。"""
    index: dict[str, dict] = {}
    with open(ecdict_csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            word = row["word"].strip().lower()
            if word and word not in index:
                try:
                    frq = int(row["frq"]) if row["frq"] else 0
                except ValueError:
                    frq = 0
                index[word] = {
                    "phonetic": row["phonetic"] or "",
                    "translation": row["translation"] or "",
                    "frq": frq,
                }
    return index


def _usable_example(text: str) -> bool:
    """像样的例句: 够长、有空格、以句读结尾 (仓内 en-only 混着 "1." 碎片)。"""
    t = text.strip()
    return len(t) >= 20 and " " in t and t[-1] in ".?!’'\""


def _load_ev(ev_dir: Path) -> tuple[dict[str, dict], dict[str, dict],
                dict[str, str]]:
    """english-vocabulary → (词表, {wordid: 最优双语例句}, {wordid: 仅英文例句})。

    最优例句 = heat 最高的双语例句 (无 cn 的不算); 仅英文例句是次选兜底
    (cn 由人工译表 example_zh_extra.json 补)。"""
    voc = {str(v["wordid"]): v for v in json.loads(
        (ev_dir / "tb_vocabulary.json").read_text(encoding="utf-8"))}
    best: dict[str, dict] = {}
    en_only: dict[str, str] = {}
    for e in json.loads((ev_dir / "tb_voc_examples.json").read_text(encoding="utf-8")):
        wid = str(e["wordid"])
        en = (e.get("en") or "").strip()
        if not en:
            continue
        cn = (e.get("cn") or "").strip()
        try:
            heat = int(e.get("heat") or 0)
        except (TypeError, ValueError):
            heat = 0
        if cn:
            if wid not in best or heat > best[wid]["heat"]:
                best[wid] = {"en": en, "cn": cn, "heat": heat}
        elif wid not in en_only and _usable_example(en):
            en_only[wid] = en
    return voc, best, en_only


def _ev_entry(spelling: str, phonetic: str, paraphrase: str,
              example: dict | None) -> dict:
    """english-vocabulary 词条 → vocab.json 词条 (pos 从释义前缀抽, 音频空)。"""
    pos_match = _POS_RE.match(paraphrase)
    pos = f"{pos_match.group(1)}." if pos_match else ""
    zh = paraphrase[pos_match.end():] if pos_match else paraphrase
    return {
        "id": _slug(spelling),
        "word": spelling.strip(),
        "pos": pos,
        "phonetic": _clean_ev_phonetic(phonetic),
        "zh": zh.strip(),
        "en": "",
        "example": example["en"] if example else "",
        "example_zh": example["cn"] if example else "",
        "topics": [],
        "audio": "",
    }


def _tier2_words(ev_dir: Path, ecdict: dict[str, dict], covered: set[str],
                 book_id: int, ev_voc: dict[str, dict], ev_best: dict[str, dict],
                 ev_en_only: dict[str, str]) -> list[dict]:
    """english-vocabulary 一本书 → 去重词条列表, 按 COCA 词频升序
    (词表/例句表由 main 一次装载传入)。"""
    voc, en_only = ev_voc, ev_en_only
    vb = json.loads((ev_dir / "tb_voc_book.json").read_text(encoding="utf-8"))
    out = []
    for link in vb:
        if link["bookid"] != book_id:
            continue
        v = voc.get(str(link["wordid"]))
        if v is None:
            continue
        spelling = str(v["spelling"]).strip()
        sid = _slug(spelling)
        if not sid or sid in covered:
            continue
        covered.add(sid)
        _w, wid = str(link["wordid"]), str(link["wordid"])
        out.append(_ev_entry(spelling, v["UKphonetic"], str(v["paraphrase"]),
                             ev_best.get(wid)))
    out.sort(key=lambda w: (ecdict.get(w["word"].lower(), {}).get("frq") or 99999,
                            w["word"].lower()))
    return out


def main() -> None:
    if len(sys.argv) != 5:
        sys.exit("用法: build_vocab.py <toeic csv> <ecdict csv> <audio 目录> "
                 "<english-vocabulary 目录>")
    toeic_csv, ecdict_csv = sys.argv[1], sys.argv[2]
    audio_root, ev_dir = Path(sys.argv[3]), Path(sys.argv[4])
    with open(toeic_csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    ecdict = load_ecdict(ecdict_csv)

    # ---- 第一层: Barron's 话题表 + 词条表 (首现为准, 重复词合并话题) ----
    topics, topic_order = [], {}
    for row in rows:
        name = row["topic"]
        if name not in topic_order:
            topic_order[name] = len(topics)
            topics.append({
                "id": _topic_id(name), "en": name,
                "zh": TOPIC_ZH.get(name, name), "order": len(topics),
            })

    words, seen = [], {}
    covered: set[str] = set()
    for row in rows:
        raw = row["english"].strip()
        sid = _slug(raw)
        covered.add(sid)
        entry = seen.get(sid)
        if entry is None:
            hit = ecdict.get(raw.lower(), {})
            zh = _clean_translation(hit.get("translation", "")) or MANUAL_ZH.get(raw, "")
            phonetic = _clean_phonetic(hit.get("phonetic", "")) or MANUAL_IPA.get(raw, "")
            entry = {
                "id": sid,
                "word": raw,
                # 源表个别短语词性为空, 按短语型补 "phr."
                "pos": row["type"].strip() or ("phr." if " " in raw else ""),
                "phonetic": phonetic,
                "zh": zh,
                "en": row["explain"].strip(),
                "example": row["example"].strip(),
                "example_zh": "",
                "topics": [],
                "audio": f"{sid}.mp3",
            }
            seen[sid] = entry
            words.append(entry)
        tid = topics[topic_order[row["topic"]]]["id"]
        if tid not in entry["topics"]:
            entry["topics"].append(tid)

    # ---- 第一层例句中文翻译 (人工译表) ----
    example_zh = json.loads(
        (Path(__file__).resolve().parent / "example_zh.json").read_text(encoding="utf-8"))
    for entry in words:
        entry["example_zh"] = example_zh.get(entry["id"], "")

    # ---- 第二三层: 通用高频 (四级书) / 进阶高频 (托福书), 50 词一组伪话题 ----
    tier_specs = ((1, "通用高频", "Core"), (5, "进阶高频", "TOEFL"))
    tier_counts = {}
    ev_voc, ev_best, ev_en_only = _load_ev(ev_dir)   # 130MB 只解析一次
    wid_by_spelling = {str(v["spelling"]).strip().lower(): str(v["wordid"])
                       for v in ev_voc.values()}
    for book_id, zh_name, en_name in tier_specs:
        tier = _tier2_words(ev_dir, ecdict, covered, book_id,
                            ev_voc, ev_best, ev_en_only)
        tier_counts[zh_name] = len(tier)
        for i in range(0, len(tier), GROUP_SIZE):
            group = tier[i:i + GROUP_SIZE]
            num = i // GROUP_SIZE + 1
            tid = f"{en_name.lower()}-{num:02d}"
            topics.append({"id": tid, "en": f"{en_name} {num:02d}",
                           "zh": f"{zh_name} {num:02d}", "order": len(topics)})
            for entry in group:
                entry["topics"] = [tid]
                words.append(entry)
                seen[entry["id"]] = entry

    # ---- 缺例句词的兜底合并: 仓内仅英文例句 → 网抓例句, cn 走人工译表 ----
    scripts_dir = Path(__file__).resolve().parent
    fetched = json.loads(
        (scripts_dir / "extra_examples.json").read_text(encoding="utf-8")) \
        if (scripts_dir / "extra_examples.json").exists() else {}
    zh_extra = json.loads(
        (scripts_dir / "example_zh_extra.json").read_text(encoding="utf-8")) \
        if (scripts_dir / "example_zh_extra.json").exists() else {}
    en_only_by_spelling = {spelling: ev_en_only[wid]
                           for spelling, wid in wid_by_spelling.items()
                           if wid in ev_en_only}
    filled_repo = filled_web = 0
    for entry in words:
        if entry["example"]:
            continue
        spelling = entry["word"].lower()
        if spelling in en_only_by_spelling:
            entry["example"] = en_only_by_spelling[spelling]
            filled_repo += 1
        elif spelling in fetched:
            entry["example"] = fetched[spelling]
            filled_web += 1
        if entry["example"] and not entry["example_zh"]:
            entry["example_zh"] = zh_extra.get(spelling, "")
    untranslated = [w["word"] for w in words if w["example"] and not w["example_zh"]]
    print(f"  例句兜底: 仓内英文 {filled_repo} + 网抓 {filled_web}; "
          f"未译中文 {len(untranslated)} 词")

    # ---- 第一层音频扁平化拷贝 (按行走: 首现行的话题目录优先) ----
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for stale in AUDIO_DIR.glob("*.mp3"):
        stale.unlink()
    audio_sources = {}
    for row in rows:
        sid = _slug(row["english"])
        if sid in audio_sources:
            continue
        src = None
        rel = AUDIO_ALIAS.get(row["english"])
        if rel:
            src = audio_root / rel
        else:
            raw_name = row["english"].strip().replace(" ", "_")
            for cand in (f"{sid}.mp3", f"{raw_name}.mp3"):  # 下划线/连字符两种拼法都试
                src = audio_root / row["topic"] / cand
                if src.exists():
                    break
            if not src.exists():
                candidates = [p for p in audio_root.glob("*/*.mp3")
                              if p.stem.lower() in (sid, raw_name)]
                if not candidates:
                    sys.exit(f"音频定位失败: {row['english']} -> {src}")
                src = candidates[0]
        entry = seen[sid]
        shutil.copy2(src, AUDIO_DIR / entry["audio"])
        audio_sources[sid] = src.relative_to(audio_root).as_posix()

    # ---- 断言对账 ----
    errors = []
    barrons = [w for w in words if w["audio"]]
    if len(barrons) != 610:
        errors.append(f"第一层词数 {len(barrons)} != 610")
    if len(topics) != 50 + sum(
            -(-tier_counts[n] // GROUP_SIZE) for _, n in ((1, "通用高频"), (5, "进阶高频"))):
        errors.append(f"话题数 {len(topics)} 与词数不符")
    if len({t["id"] for t in topics}) != len(topics):
        errors.append("话题 id 撞车")
    if len({w["id"] for w in words}) != len(words):
        errors.append("词条 id 撞车")
    for entry in words:
        if not entry["zh"]:
            errors.append(f"无中文释义: {entry['word']}")
        if entry["audio"] and not entry["example_zh"]:
            errors.append(f"第一层无例句翻译: {entry['word']}")
        if not entry["topics"]:
            errors.append(f"无话题: {entry['word']}")
        if entry["audio"] and not (AUDIO_DIR / entry["audio"]).exists():
            errors.append(f"无音频: {entry['word']}")
    no_ex = sum(1 for w in words if not w["example"])
    if len(list(AUDIO_DIR.glob("*.mp3"))) != len(barrons):
        errors.append("音频文件数与第一层词数不一致")
    for name in TOPIC_ZH:
        if name not in topic_order:
            errors.append(f"话题译表多余: {name}")
    if errors:
        for e in errors[:20]:
            print("FAIL:", e)
        sys.exit(f"对账失败, 共 {len(errors)} 项")

    VOCAB_DB.parent.mkdir(parents=True, exist_ok=True)
    stale_json = VOCAB_DB.parent / "vocab.json"
    if stale_json.exists():   # 1.1.1 前的产物退役
        stale_json.unlink()
    if VOCAB_DB.exists():
        VOCAB_DB.unlink()
    with closing(sqlite3.connect(VOCAB_DB)) as con:
        con.executescript(_SCHEMA)
        con.executemany(
            "INSERT INTO topics (id, en, zh, sort) VALUES (?, ?, ?, ?)",
            [(t["id"], t["en"], t["zh"], i) for i, t in enumerate(topics)])
        con.executemany(
            "INSERT INTO words (id, word, pos, phonetic, zh, en, example, "
            "example_zh, audio, sort) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(w["id"], w["word"], w["pos"], w["phonetic"], w["zh"], w["en"],
              w["example"], w["example_zh"], w["audio"], i)
             for i, w in enumerate(words)])
        con.executemany(
            "INSERT INTO word_topics (word_id, topic_id) VALUES (?, ?)",
            [(w["id"], tid) for w in words for tid in w["topics"]])
        con.execute(f"PRAGMA user_version = {USER_VERSION}")
        con.commit()
        # 完整性对账: 读回来数一遍再交卷
        n_topics = con.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        n_words = con.execute("SELECT COUNT(*) FROM words").fetchone()[0]
        n_links = con.execute("SELECT COUNT(*) FROM word_topics").fetchone()[0]
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    assert (n_topics, n_words, integrity) == (len(topics), len(words), "ok"), \
        (n_topics, n_words, integrity)
    assert n_links == sum(len(w["topics"]) for w in words)

    print(f"OK: {len(words)} 词 / {len(topics)} 话题 / {len(barrons)} 音频 "
          f"(sqlite {VOCAB_DB.stat().st_size // 1024} KB)")
    print(f"  第一层 Barron's 610 × 50 话题; " +
          " ".join(f"{n} {c} 词" for n, c in tier_counts.items()))
    print(f"  无例句词条 {no_ex} 个 (第二三层无例句源, 卡背略过例句区)")
    print(f"vocab.sqlite -> {VOCAB_DB} (integrity {integrity}, "
          f"user_version {USER_VERSION})")
    print(f"audio      -> {AUDIO_DIR}")


if __name__ == "__main__":
    main()
