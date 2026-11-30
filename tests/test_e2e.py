"""E2E 冒烟: 起真 uvicorn 子进程打真 HTTP —— CI 三平台矩阵跑的就是这套。

不走 TestClient: 完整过一遍 进程启动 → lifespan 建库种管理员 → 登录 →
页面 / 静态 / 音频 / API, 与 ./run.sh 生产路径同构 (uvicorn app.main:app)。
全部数据文件落在 pytest 临时目录, 不碰仓库 data/ 里的真实进度。
"""
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
APP_PATH = "/toeic"                # 本仓业务前缀
E2E_USER = "admin"
E2E_PASS = "e2e-smoke-pass"


def _free_port() -> int:
    """让系统分一个空闲口 (bind 0 后立刻放手, 给 uvicorn 用)。"""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def server(tmp_path_factory) -> Iterator[str]:
    """起一个真服务, 就绪后返回 base_url; 整模块共享, 收尾硬收进程。"""
    tmp = tmp_path_factory.mktemp("e2e")
    log = open(tmp / "server.log", "w+b")           # pylint: disable=consider-using-with
    env = {
        **os.environ,
        "AUTH_USER": E2E_USER,
        "AUTH_PASS": E2E_PASS,
        "MYHOME_USERS_DB": str(tmp / "users.db"),
        "MYHOME_SECRET_FILE": str(tmp / "session_secret"),
        "MYTOEIC_DB": f"sqlite:///{(tmp / 'mytoeic.db').as_posix()}",
    }
    port = _free_port()
    proc = subprocess.Popen(  # pylint: disable=consider-using-with
        [sys.executable, "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 30.0
    try:
        while time.monotonic() < deadline:
            assert proc.poll() is None, "服务启动即退出:\n" + _tail(log)
            try:
                httpx.get(base + "/login", timeout=1.0, follow_redirects=True)
                break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            raise AssertionError("服务 30s 未就绪:\n" + _tail(log))
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


def _tail(log) -> str:
    """服务日志尾 (失败诊断用)。"""
    log.flush()
    log.seek(0)
    return b"".join(log.readlines()[-30:]).decode("utf-8", "replace")


@pytest.fixture(scope="module")
def client(server) -> Iterator[httpx.Client]:  # pylint: disable=redefined-outer-name
    """带自动 cookie 的客户端 (base_url 已设, 重定向默认跟随)。"""
    with httpx.Client(base_url=server, timeout=10.0, follow_redirects=True) as c:
        yield c


def test_app_page_requires_login(client):  # pylint: disable=redefined-outer-name
    """未登录进业务页: 302 到登录页 (不越出 scope)。"""
    r = client.get(APP_PATH, follow_redirects=False)
    assert r.status_code == 302, r.text[:200]
    assert "/login" in r.headers["location"]


def test_login_page_renders(client):  # pylint: disable=redefined-outer-name
    """登录页本身可渲染。"""
    r = client.get("/login")
    assert r.status_code == 200
    assert "html" in r.headers["content-type"]


def test_wrong_password_rejected(client):  # pylint: disable=redefined-outer-name
    """错密码 401 (单次失败, 不触 5 次锁 60s)。"""
    r = client.post("/api/login", json={"user": E2E_USER, "password": "wrong"})
    assert r.status_code in (401, 403), r.text[:200]


def test_login_session_and_app_page(client):  # pylint: disable=redefined-outer-name
    """正确登录种 cookie → 业务页 200 / /api/me 报账号。"""
    r = client.post("/api/login", json={"user": E2E_USER, "password": E2E_PASS})
    assert r.status_code == 200, r.text[:200]
    r = client.get(APP_PATH)
    assert r.status_code == 200
    assert "html" in r.headers["content-type"]
    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["name"] == E2E_USER


def test_session_and_grade_over_http(client):  # pylint: disable=redefined-outer-name
    """会话出队 10 张 → 判一张认识 → 总览跟进 (真库真判分)。"""
    client.post("/api/login", json={"user": E2E_USER, "password": E2E_PASS})
    data = client.get(APP_PATH + "/api/session").json()
    assert len(data["queue"]) == 10
    card = data["queue"][0]
    r = client.post(APP_PATH + "/api/grade",
                    json={"word": card["id"], "known": True})
    assert r.status_code == 200
    assert r.json()["box"] == 1
    s = client.get(APP_PATH + "/api/summary").json()
    assert s["studied"] == 1


def test_changelog_api_after_login(client):  # pylint: disable=redefined-outer-name
    """更新日志接口可取 (登录态)。"""
    client.post("/api/login", json={"user": E2E_USER, "password": E2E_PASS})
    r = client.get(APP_PATH + "/changelog/api/entries")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_static_and_audio_assets(client):  # pylint: disable=redefined-outer-name
    """业务页引用的静态资源与音频可取 (含 ?v= 不可变缓存链路)。"""
    client.post("/api/login", json={"user": E2E_USER, "password": E2E_PASS})
    html = client.get(APP_PATH).text
    m = re.search(r'(?:src|href)="(/toeic/static/[^"]+\.(?:js|css)(?:\?[^"]*)?)"', html)
    assert m, "业务页里没抓到静态资源地址"
    r = client.get(m.group(1))
    assert r.status_code == 200, m.group(1)
    card = client.get(APP_PATH + "/api/session").json()["queue"][0]
    r = client.get(f"{APP_PATH}/static/audio/{card['audio']}")
    assert r.status_code == 200
