"""离线数据管线: toeic-600 数据集 + ECDICT + 人工补丁 → vocab.json + 音频。

用法 (源文件不在仓内, 以参数传入):
    python3 scripts/build_vocab.py <toeic_600_words.csv> <ecdict.csv> <media/audio 目录>

产物:
    app/toeic/vocab_data/vocab.json   610 词 × 50 话题 (含中文释义/音标/例句/例句翻译)
    app/toeic/static/audio/<slug>.mp3 扁平化音频 (源文件按话题分目录, 名字有 tflat 后缀)

清洗规则见 README 与 patches.py; 断言全过才算构建成功。
"""
import csv
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from patches import AUDIO_ALIAS, MANUAL_IPA, MANUAL_ZH, TOPIC_ZH  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
VOCAB_JSON = REPO / "app" / "toeic" / "vocab_data" / "vocab.json"
AUDIO_DIR = REPO / "app" / "toeic" / "static" / "audio"

# ECDICT 领域行里对托业有意义的保留集合 (经济/商务/贸易), 其余领域行丢弃
KEEP_DOMAINS = {"经", "商", "贸易"}


def _slug(text: str) -> str:
    """词条 slug: 小写, 空格/连字符 → 下划线 (与音频文件名同口径)。"""
    return text.strip().lower().replace(" ", "_").replace("-", "_")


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


def _clean_translation(raw: str) -> str:
    """ECDICT 中文释义按行清洗: 丢 [网络] 行与无关领域行, 最多留 4 行。

    ECDICT 的换行是字面 "\\n" 转义 (不是真换行), 先还原再按行拆。"""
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
    """ECDICT → {word小写: {phonetic, translation}} (首现优先)。"""
    index: dict[str, dict] = {}
    with open(ecdict_csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            word = row["word"].strip().lower()
            if word and word not in index:
                index[word] = {
                    "phonetic": row["phonetic"] or "",
                    "translation": row["translation"] or "",
                }
    return index


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit("用法: build_vocab.py <toeic_600_words.csv> <ecdict.csv> <audio 目录>")
    toeic_csv, ecdict_csv, audio_root = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    with open(toeic_csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    ecdict = load_ecdict(ecdict_csv)

    # ---- 话题表 (按 CSV 首现顺序 = 教材顺序) ----
    topics, topic_order = [], {}
    for row in rows:
        name = row["topic"]
        if name not in topic_order:
            topic_order[name] = len(topics)
            topics.append({
                "id": _topic_id(name), "en": name,
                "zh": TOPIC_ZH.get(name, name), "order": len(topics),
            })

    # ---- 词条表 (首现为准, 重复词合并话题) ----
    words, seen = [], {}
    for row in rows:
        raw = row["english"].strip()
        sid = _slug(raw)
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

    # ---- 例句中文翻译 (人工译表) ----
    example_zh = json.loads(
        (Path(__file__).resolve().parent / "example_zh.json").read_text(encoding="utf-8"))
    for entry in words:
        entry["example_zh"] = example_zh.get(entry["id"], "")

    # ---- 音频扁平化拷贝 (按行走: 首现行的话题目录优先, 重复词取首现那份) ----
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
    if len(words) != 610:
        errors.append(f"词数 {len(words)} != 610")
    if len(topics) != 50:
        errors.append(f"话题数 {len(topics)} != 50")
    if len({t["id"] for t in topics}) != len(topics):
        errors.append("话题 id 撞车")
    for entry in words:
        if not entry["zh"]:
            errors.append(f"无中文释义: {entry['word']}")
        if not entry["example_zh"]:
            errors.append(f"无例句翻译: {entry['word']}")
        if not entry["example"] or not entry["pos"]:
            errors.append(f"字段缺失: {entry['word']}")
        if not entry["topics"]:
            errors.append(f"无话题: {entry['word']}")
        if not (AUDIO_DIR / entry["audio"]).exists():
            errors.append(f"无音频: {entry['word']}")
        if entry["id"] not in example_zh:
            errors.append(f"译文表缺: {entry['id']}")
    if len(list(AUDIO_DIR.glob("*.mp3"))) != len(words):
        errors.append("音频文件数与词数不一致")
    for name in TOPIC_ZH:
        if name not in topic_order:
            errors.append(f"话题译表多余: {name}")
    if errors:
        for e in errors[:20]:
            print("FAIL:", e)
        sys.exit(f"对账失败, 共 {len(errors)} 项")

    VOCAB_JSON.parent.mkdir(parents=True, exist_ok=True)
    VOCAB_JSON.write_text(
        json.dumps({"topics": topics, "words": words},
                   ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    used_alias = sum(1 for e in words if e["word"] in AUDIO_ALIAS)
    no_phonetic = sum(1 for e in words if not e["phonetic"])
    print(f"OK: {len(words)} 词 / {len(topics)} 话题 / {len(audio_sources)} 音频 "
          f"({VOCAB_JSON.stat().st_size // 1024} KB, 别名 {used_alias} 条, "
          f"无音标 {no_phonetic} 条)")
    print(f"vocab.json -> {VOCAB_JSON}")
    print(f"audio      -> {AUDIO_DIR}")


if __name__ == "__main__":
    main()
