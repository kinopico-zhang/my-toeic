"""页面接线静态断言: 家规 (?v= / no-zoom 首位 / manifest / 脚本序) 不靠眼。"""
import re
from pathlib import Path

from app.toeic import vocab

STATIC = Path(vocab.__file__).resolve().parent / "static"
HTML = (STATIC / "toeic.html").read_text(encoding="utf-8")


def _refs(attr):
    return re.findall(rf'{attr}="(/[^"]+)"', HTML)


def test_all_assets_versioned():
    """家规: 页面引用的每个 js/css 都带 ?v= (改内容必升号)。"""
    refs = _refs("src") + _refs("href")
    assets = [r for r in refs
              if re.search(r"\.(js|css)(\?|$)", r)
              and not r.startswith("/toeic/static/audio/")]
    assert assets, "没抓到任何 js/css 引用"
    for a in assets:
        assert "?v=" in a, f"缺版本号: {a}"


def test_assets_exist():
    """引用的静态文件都在盘上 (裸 /static/ 引用走门厅共享层, 须在 root)。"""
    foyer = Path(__file__).resolve().parent.parent / "app" / "home" / "static"
    for a in _refs("src") + _refs("href"):
        path = a.split("?")[0]
        if path.startswith("/toeic/static/"):
            assert (STATIC / path.removeprefix("/toeic/static/")).is_file(), a
        elif path.startswith("/static/"):
            assert (foyer / path.removeprefix("/static/")).is_file(), a


def test_no_zoom_first_and_pwa_metas():
    """body 第一条脚本是 no-zoom.js; PWA meta 与 manifest 齐。"""
    body = HTML.split("<body>", 1)[1]
    m = re.search(r'<script src="([^"]+)"', body)
    assert m, "body 里没抓到脚本"
    assert m.group(1).startswith("/static/no-zoom.js")
    for meta in ("apple-mobile-web-app-capable",
                 "apple-mobile-web-app-status-bar-style", "viewport"):
        assert f'name="{meta}"' in HTML
    assert 'href="/toeic/static/manifest.json"' in HTML
    assert "maximum-scale=1, user-scalable=no" in HTML


def test_script_order():
    """脚本序: 纯逻辑 → state → 视图 → boot (依赖单向)。"""
    body = HTML.split("<body>", 1)[1]
    order = [m.group(1) for m in
             re.finditer(r'<script src="(/toeic/static/[^"]+)"', body)]
    assert order == [
        "/toeic/static/toeic-cards.js?v=1",
        "/toeic/static/toeic-state.js?v=1",
        "/toeic/static/toeic-study.js?v=3",
        "/toeic/static/toeic-topics.js?v=2",
        "/toeic/static/toeic-me.js?v=1",
        "/toeic/static/toeic-boot.js?v=1",
    ]


def test_audio_dir_flat():
    """音频目录扁平: 文件 = 声称带音频的词 (第一层; 第二三层走 TTS)。"""
    files = {p.name for p in (STATIC / "audio").glob("*.mp3")}
    slugs = {w["audio"] for w in vocab.WORDS if w["audio"]}
    assert files == slugs
