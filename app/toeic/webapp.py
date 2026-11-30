"""My TOEIC (背托业单词) 的路由层 —— 独立小应用, 挂在主应用的 /toeic 下。

与家族应用只共享账号体系: 同一枚会话 cookie (authentication) +
同一个账号库 (account_store / users.db)。页面、静态资源、进度库、
路由都在本包; 未登录拦截在主应用中间件 (页面 302 / API 401), 这里再兜一层。
"""
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import account_store, database
from ..home.staticfiles import VersionedStaticFiles
from ..models import User
from ..schemas import ChangelogVersion
from . import changelog, store, vocab
from .schemas import (GradeRequest, GradeResponse, SessionOut, SettingsOut,
                      SettingsRequest, SummaryOut, TopicOut, WordOut)

STATIC_DIR = Path(__file__).resolve().parent / "static"
HOME_STATIC_DIR = Path(__file__).resolve().parents[1] / "home" / "static"

toe_app = FastAPI(title="My TOEIC", docs_url=None, redoc_url=None,
                  openapi_url=None)
api = APIRouter(prefix="/api")


@toe_app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(
        _: Request, exc: SQLAlchemyError) -> JSONResponse:
    """数据库异常统一 503 (挂载的子应用各自处理, 主应用的兜不到这里)。"""
    return JSONResponse({"detail": f"数据库查询失败: {exc}"}, status_code=503)


def _page(fname: str, request: Request, directory: Path | None = None) -> FileResponse:
    """HTML 页面: 带 ?v= 的一年 immutable (?v= 家规配套), 不带的必须带
    ETag 重新校验 (与主应用同一策略)。

    目录缺省背单词应用自己的静态目录; 登录页是门厅共享层的。"""
    resp = FileResponse((directory or STATIC_DIR) / fname)
    resp.headers["Cache-Control"] = (
        "public, max-age=31536000, immutable"
        if "v" in request.query_params else "no-cache")
    return resp


def _require_user(request: Request, users: Session) -> User:
    """已登录账号, 否则 401 (中间件已拦, 这里兜底)。"""
    user = account_store.user_for_cookie(request.cookies.get("auth", ""), users)
    if user is None:
        raise HTTPException(401, "未登录")
    return user


@toe_app.get("/")
def toeic_page(request: Request) -> FileResponse:
    """背单词页: 翻卡自评 + 话题词库 + 进度。"""
    return _page("toeic.html", request)


bare_root = APIRouter()


@bare_root.get("/toeic", include_in_schema=False)
def toeic_root(request: Request) -> FileResponse:
    """背单词页, 挂载点裸地址版: /toeic (无斜杠) 是 manifest 的 start_url、
    门厅账号页链接、登录后回跳共同的落点, 而 Mount 不收裸地址 — 原先 307 跳
    /toeic/ 再取页, 手机公网冷启动每次白付一跳往返 (家族 2026-10-03 砍掉)。
    本路由由宿主 (组合仓 / 单仓跑) include, 认同一枚会话中间件。"""
    return _page("toeic.html", request)


@toe_app.get("/login")
def toeic_login_page(request: Request) -> FileResponse:
    """背单词应用 scope 内的登录页 (门厅那张): 会话过期 302 过来不越界。"""
    return _page("login.html", request, directory=HOME_STATIC_DIR)


@toe_app.get("/changelog")
def toeic_changelog_page() -> RedirectResponse:
    """更新日志页 (随「我的」视图进推入层): 老链接/收藏落回应用主页。"""
    return RedirectResponse("/toeic/", status_code=307)


@toe_app.get("/changelog/api/entries")
def toeic_changelog_entries(
        request: Request,
        users: Session = Depends(database.get_users_db)) -> list[ChangelogVersion]:
    """更新日志版本 (新→老), 每版是一批改动的合并。"""
    _require_user(request, users)
    return changelog.entries()


@api.post("/logout")
def logout() -> JSONResponse:
    """登出 (清本设备的 cookie; 与家族应用是同一枚会话)。"""
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("auth", path="/tesla")   # 单用户时代的旧 path cookie
    resp.delete_cookie("auth", path="/")
    return resp


@api.get("/summary", response_model=SummaryOut)
def toeic_summary(request: Request,
                  users: Session = Depends(database.get_users_db),
                  db: Session = Depends(store.get_db)) -> SummaryOut:
    """总览: 词量 / 学习态 / 到期 / 今日余量 / 连续天数 / 盒子分布。"""
    user = _require_user(request, users)
    return store.queries.summary(db, user.uuid)


@api.get("/session", response_model=SessionOut)
def toeic_session(request: Request,
                  users: Session = Depends(database.get_users_db),
                  db: Session = Depends(store.get_db)) -> SessionOut:
    """组一回合的队: 到期复习卡 + 新词补足当日配额 (整队一次下发)。"""
    user = _require_user(request, users)
    return store.queries.build_session(db, user.uuid)


@api.post("/grade", response_model=GradeResponse)
def toeic_grade(body: GradeRequest, request: Request,
                users: Session = Depends(database.get_users_db),
                db: Session = Depends(store.get_db)) -> GradeResponse:
    """判分: 认识 → 盒子升级; 不认识 → 归零本回合重见。"""
    user = _require_user(request, users)
    try:
        return store.queries.grade(db, user.uuid, body.word, body.known)
    except KeyError as exc:
        raise HTTPException(404, "词条不存在") from exc


@api.get("/topics", response_model=list[TopicOut])
def toeic_topics(request: Request,
                 users: Session = Depends(database.get_users_db),
                 db: Session = Depends(store.get_db)) -> list[TopicOut]:
    """50 话题 + 各自进度 (词库页)。"""
    user = _require_user(request, users)
    return store.queries.topic_progress(db, user.uuid)


@api.get("/words", response_model=list[WordOut])
def toeic_words(topic: str, request: Request,
                users: Session = Depends(database.get_users_db),
                db: Session = Depends(store.get_db)) -> list[WordOut]:
    """话题内词表 (浏览用, 带盒子状态)。"""
    user = _require_user(request, users)
    if topic not in vocab.TOPIC_BY_ID:
        raise HTTPException(404, "话题不存在")
    return store.queries.topic_words(db, user.uuid, topic)


@api.get("/settings", response_model=SettingsOut)
def toeic_settings_get(request: Request,
                       users: Session = Depends(database.get_users_db),
                       db: Session = Depends(store.get_db)) -> SettingsOut:
    """每日新词量。"""
    user = _require_user(request, users)
    return SettingsOut(new_per_day=store.queries.get_settings(db, user.uuid))


@api.post("/settings", response_model=SettingsOut)
def toeic_settings_set(body: SettingsRequest, request: Request,
                       users: Session = Depends(database.get_users_db),
                       db: Session = Depends(store.get_db)) -> SettingsOut:
    """改每日新词量 (夹 [1, 50])。"""
    user = _require_user(request, users)
    return SettingsOut(new_per_day=store.queries.set_settings(
        db, user.uuid, body.new_per_day))


toe_app.include_router(api)
# 背单词静态: 带 ?v= 的回一年 immutable (?v= 家规配套 — 手机公网导航提速)
toe_app.mount("/static", VersionedStaticFiles(directory=STATIC_DIR), name="static")
