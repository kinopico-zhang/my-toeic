"""API 层测试: 鉴权门 / 会话 / 判分 / 话题 / 设置 / 更新日志 / 页面与静态。"""
from app.toeic import vocab


def test_app_page_requires_login(client):
    """未登录进 /toeic: 302 到 scope 内登录页。"""
    r = client.get("/toeic", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/toeic/login")


def test_api_requires_login(client):
    """未登录 API: 401 JSON。"""
    r = client.get("/toeic/api/summary")
    assert r.status_code == 401
    assert r.json()["detail"] == "未登录"


def test_root_redirects_to_toeic(client):
    """根路径 (独立仓) 直落 /toeic。"""
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/toeic"


def test_bare_and_slash_pages(auth):  # pylint: disable=redefined-outer-name
    """/toeic 与 /toeic/ 同页直出 (裸地址不 307)。"""
    for path in ("/toeic", "/toeic/"):
        r = auth.get(path, follow_redirects=False)
        assert r.status_code == 200, path


def test_page_versioned_cache(auth):  # pylint: disable=redefined-outer-name
    """页面 ?v= 一年 immutable; 不带 ?v= 必须 no-cache。"""
    r = auth.get("/toeic?v=1")
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    r = auth.get("/toeic")
    assert r.headers["cache-control"] == "no-cache"


def test_login_page_in_scope(auth):  # pylint: disable=redefined-outer-name
    """/toeic/login 用门厅那张登录页。"""
    r = auth.get("/toeic/login")
    assert r.status_code == 200
    assert "html" in r.headers["content-type"]


def test_summary_after_login(auth):  # pylint: disable=redefined-outer-name
    """总览: 610 词零状态。"""
    r = auth.get("/toeic/api/summary")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == vocab.TOTAL_WORDS
    assert data["new_per_day"] == 10


def test_session_shape(auth):  # pylint: disable=redefined-outer-name
    """会话: 10 张卡, 卡片字段齐 (含例句翻译与音频名)。"""
    r = auth.get("/toeic/api/session")
    assert r.status_code == 200
    data = r.json()
    assert len(data["queue"]) == 10
    card = data["queue"][0]
    for key in ("id", "word", "pos", "zh", "example", "example_zh",
                "topics", "audio", "box"):
        assert card.get(key) is not None, f"卡片缺字段 {key}"


def test_grade_flow(auth):  # pylint: disable=redefined-outer-name
    """判分回执: 盒子/余量/连续天数; 不存在的词 404。"""
    card = auth.get("/toeic/api/session").json()["queue"][0]
    r = auth.post("/toeic/api/grade", json={"word": card["id"], "known": True})
    assert r.status_code == 200
    data = r.json()
    assert data["box"] == 1
    assert data["new_remaining"] == 9
    assert data["streak"] == 1
    # API 层统计跟着变
    s = auth.get("/toeic/api/summary").json()
    assert s["studied"] == 1 and s["learned"] == 1
    r = auth.post("/toeic/api/grade", json={"word": "no-such", "known": True})
    assert r.status_code == 404


def test_topics_and_words(auth):  # pylint: disable=redefined-outer-name
    """话题列表 50 条; 话题词表可取, 未知话题 404。"""
    r = auth.get("/toeic/api/topics")
    assert r.status_code == 200
    topics = r.json()
    assert len(topics) == len(vocab.TOPICS)
    first = topics[0]
    assert first["total"] >= 10
    r = auth.get("/toeic/api/words", params={"topic": first["id"]})
    assert r.status_code == 200
    words = r.json()
    assert len(words) == first["total"]
    for key in ("example", "example_zh"):
        assert key in words[0], f"词表缺字段 {key}"
    r = auth.get("/toeic/api/words", params={"topic": "no-such"})
    assert r.status_code == 404


def test_settings_roundtrip(auth):  # pylint: disable=redefined-outer-name
    """每日新词量 GET/POST; 越界 422 (pydantic 层拦)。"""
    r = auth.get("/toeic/api/settings")
    assert r.json() == {"new_per_day": 10}
    r = auth.post("/toeic/api/settings", json={"new_per_day": 25})
    assert r.json() == {"new_per_day": 25}
    r = auth.post("/toeic/api/settings", json={"new_per_day": 500})
    assert r.status_code == 422


def test_changelog_api(auth):  # pylint: disable=redefined-outer-name
    """更新日志: 新→老 (顶上是最新批)。"""
    r = auth.get("/toeic/changelog/api/entries")
    assert r.status_code == 200
    entries = r.json()
    assert entries[0]["version"] == "1.2.0"
    assert entries[0]["items"]
    versions = [e["version"] for e in entries]
    assert versions == sorted(versions, key=lambda v: tuple(map(int, v.split("."))),
                              reverse=True)


def test_changelog_page_redirects(auth):  # pylint: disable=redefined-outer-name
    """老链接 /toeic/changelog 落回应用主页。"""
    r = auth.get("/toeic/changelog", follow_redirects=False)
    assert r.status_code == 307


def test_static_and_audio(auth):  # pylint: disable=redefined-outer-name
    """静态资产: JS 带 ?v= immutable; 音频可取。"""
    r = auth.get("/toeic/static/toeic-cards.js?v=1")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    r = auth.get("/toeic/static/toeic-cards.js")
    assert r.headers["cache-control"] == "no-cache"
    card = auth.get("/toeic/api/session").json()["queue"][0]
    r = auth.get(f"/toeic/static/audio/{card['audio']}")
    assert r.status_code == 200
    assert "audio" in r.headers["content-type"]


def test_manifest_and_icons(auth):  # pylint: disable=redefined-outer-name
    """manifest 指到 /toeic scope, 图标齐。"""
    r = auth.get("/toeic/static/manifest.json")
    assert r.status_code == 200
    data = r.json()
    assert data["scope"] == "/toeic" and data["start_url"] == "/toeic"
    for icon in ("icon-192.png", "icon-512.png", "apple-touch-icon.png",
                 "favicon-32.png"):
        rr = auth.get(f"/toeic/static/{icon}")
        assert rr.status_code == 200, icon
