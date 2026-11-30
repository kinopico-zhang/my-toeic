"""My TOEIC 更新日志数据: 每个版本 = 一批改动的合并, 文案站在使用者视角
(与家族仓同规矩, 数据/代码分离: 批次文案在 changelog_data/*.json, 本文件
只留装载逻辑)。"""
import json
from pathlib import Path
from typing import Final

from ..schemas import ChangelogItem, ChangelogVersion

_DATA_DIR = Path(__file__).parent / "changelog_data"


def _vkey(version: str) -> tuple[int, ...]:
    """「1.0.0」→ (1, 0, 0), 版本号降序的排序键。"""
    return tuple(int(p) for p in version.split("."))


def _load_all() -> list[ChangelogVersion]:
    """读 changelog_data/*.json, 全局按版本号降序。键名手写取值,
    json 里写错键当场 KeyError, 不静默吞。"""
    out: list[ChangelogVersion] = []
    for f in sorted(_DATA_DIR.glob("*.json")):
        for raw in json.loads(f.read_text(encoding="utf-8")):
            out.append(ChangelogVersion(
                version=raw["version"], date=raw["date"],
                items=[ChangelogItem(kind=i["kind"], text=i["text"])
                       for i in raw["items"]]))
    out.sort(key=lambda v: _vkey(v.version), reverse=True)
    return out


VERSIONS: Final[list[ChangelogVersion]] = _load_all()


def entries() -> list[ChangelogVersion]:
    """全部版本, 新→老。"""
    return VERSIONS
