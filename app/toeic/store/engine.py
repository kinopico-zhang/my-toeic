"""学习进度库引擎: 独立文件 data/mytoeic.db (与账号库分开), 默认路径可用
MYTOEIC_DB 覆盖 (组合仓装载前由外层 _env_defaults 指到共享 data/)。

词汇表本身 (vocab.json) 是随仓分发的只读数据, 不入库 —— 库里只存每个
用户的盒子/到期/每日节奏。create_all 只建新表; 进度表结构从 v1.0 起就有
migrate 的口子 (幂等)。"""
import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .models import ToeicBase

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DB_URL = (os.environ.get("MYTOEIC_DB")
                  or f"sqlite:///{PROJECT_DIR / 'data' / 'mytoeic.db'}")


# 引擎持有者 (与主应用各自的库同构: 启动 init, 关闭 dispose, 测试注入别的 SQLite)
class _EngineState:
    """进程级引擎持有者 (避免 global 语句)。"""

    engine: Engine | None = None
    factory: sessionmaker[Session] | None = None


_state = _EngineState()


def init_engine(url: str | None = None) -> None:
    """创建引擎 (缺省 data/mytoeic.db)。"""
    if url is None:
        url = DEFAULT_DB_URL
    if url.startswith("sqlite:///"):
        parent = Path(url.removeprefix("sqlite:///")).parent
        if str(parent):
            parent.mkdir(parents=True, exist_ok=True)
    _state.engine = create_engine(url, connect_args={"check_same_thread": False})
    _state.factory = sessionmaker(_state.engine, expire_on_commit=False)


def dispose_engine() -> None:
    """释放连接池 (测试隔离也用它)。"""
    if _state.engine is not None:
        _state.engine.dispose()
    _state.engine = None
    _state.factory = None


def engine() -> Engine:
    """进度库引擎 (启动时建表用)。"""
    if _state.engine is None:
        raise RuntimeError("进度库引擎未初始化 (init_engine 未调用)")
    return _state.engine


def session_factory() -> sessionmaker[Session]:
    """进度库会话工厂。"""
    if _state.factory is None:
        raise RuntimeError("进度库引擎未初始化 (init_engine 未调用)")
    return _state.factory


def get_db() -> Iterator[Session]:
    """FastAPI 依赖: 每请求一个进度库会话, 请求结束自动关闭。"""
    with session_factory()() as session:  # pylint: disable=not-callable
        yield session


def create_all() -> None:
    """建表 (启动时调用)。"""
    ToeicBase.metadata.create_all(engine())
