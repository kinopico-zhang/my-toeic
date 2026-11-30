"""离线补例句: 对 vocab.sqlite 里没有任何例句的词 (english-vocabulary 仓里
连英文例句都没有的那批), 从 Free Dictionary API (dictionaryapi.dev, 免key)
抓一条真实例句, 落 scripts/extra_examples.json 随仓提交。

用法: python3 scripts/fetch_examples.py <vocab.sqlite> <english-vocabulary 目录>
"""
import json
import sqlite3
import sys
import time
import urllib.request
from contextlib import closing
from pathlib import Path

OUT = Path(__file__).resolve().parent / "extra_examples.json"
API = "https://api.dictionaryapi.dev/api/v2/entries/en/{}"


def _repo_en_available(ev_dir: Path) -> set[str]:
    """english-vocabulary 里有英文例句的词 (小写拼写)。"""
    voc = json.loads((ev_dir / "tb_vocabulary.json").read_text(encoding="utf-8"))
    ex = json.loads((ev_dir / "tb_voc_examples.json").read_text(encoding="utf-8"))
    with_en = {str(e["wordid"]) for e in ex if e.get("en")}
    return {str(v["spelling"]).strip().lower()
            for v in voc if str(v["wordid"]) in with_en}


def _fetch_example(word: str) -> str | None:
    """抓一个词: 取第一个带例句的释义 (短句优先 —— 卡面一行放得下)。"""
    req = urllib.request.Request(
        API.format(word),
        headers={"User-Agent": "my-toeic-vocab-build/1.0 (offline data pipeline)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    candidates: list[str] = []
    for entry in data if isinstance(data, list) else []:
        for meaning in entry.get("meanings", []):
            for df in meaning.get("definitions", []):
                text = (df.get("example") or "").strip()
                if text:
                    candidates.append(text)
    if not candidates:
        return None
    return min(candidates, key=len)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("用法: fetch_examples.py <vocab.sqlite> <english-vocabulary 目录>")
    db, ev_dir = sys.argv[1], Path(sys.argv[2])
    with closing(sqlite3.connect(db)) as con:
        words = [r[0] for r in con.execute(
            "SELECT word FROM words WHERE example = '' ORDER BY sort")]
    repo_en = _repo_en_available(ev_dir)
    targets = [w for w in words if w.lower() not in repo_en]
    print(f"缺例句 {len(words)} 词, 其中仓内英文例句可兜 {len(words) - len(targets)}, "
          f"上网抓 {len(targets)}")
    out: dict[str, str] = {}
    if OUT.exists():
        out = json.loads(OUT.read_text(encoding="utf-8"))
    misses = []
    for i, word in enumerate(targets):
        if word in out:
            continue
        example = _fetch_example(word)
        if example:
            out[word] = example
        else:
            misses.append(word)
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{len(targets)} ...", flush=True)
            OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                           encoding="utf-8")
        time.sleep(0.25)   # 免费公共服务, 客气点
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"抓到 {len(out)} 条 -> {OUT}")
    print(f"没抓到 {len(misses)} 词: {misses[:20]}")


if __name__ == "__main__":
    main()
