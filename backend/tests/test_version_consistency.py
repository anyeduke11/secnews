"""DEV-0530: 版本号单源一致性守卫。

`backend/version.py::APP_VERSION` 是应用版本的单一真相源。历史上它与
`frontend/package.json` 的 ``version`` 由发布批手工同步 (v0.8.10 置位记录
DEV-0437 明列 "version.py + frontend/package.json + AGENTS.md …")。此前只有
`generate_meta.check_agents_version` 守 AGENTS.md 那一处, frontend/package.json
无守卫 -> 易漂移。

本守卫钉死:
1. `frontend/package.json` version == `backend/version.py` APP_VERSION;
2. 两者都是合法 semver (MAJOR.MINOR.PATCH)。

**不校验** `desktop/package.json`: 它读的是 Electron 安装包版本, 由
`scripts/build_v5_dmg.sh` 消费以命名 DMG (`Hotspot-<version>.dmg`), 按里程碑
(DMG 已构建的发布线) 独立前置于后端版本, 属合法差异而非漂移。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _backend_version() -> str:
    text = (REPO_ROOT / "backend" / "version.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    assert m is not None, "backend/version.py 缺 APP_VERSION 常量"
    return m.group(1)


def _frontend_version() -> str:
    data = json.loads(
        (REPO_ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    )
    return str(data["version"])


def test_frontend_package_version_matches_backend() -> None:
    """frontend/package.json version 必须等于 backend/version.py APP_VERSION。"""
    backend = _backend_version()
    frontend = _frontend_version()
    assert frontend == backend, (
        f"版本漂移: backend/version.py APP_VERSION={backend!r} "
        f"!= frontend/package.json version={frontend!r}. "
        f"发布置位时两处必须同步 (见 DEV-0437 置位口径)。"
    )


def test_version_is_valid_semver() -> None:
    """两处版本号都应是 MAJOR.MINOR.PATCH 形态。"""
    semver = re.compile(r"^\d+\.\d+\.\d+$")
    assert semver.match(_backend_version()), "backend APP_VERSION 非 semver"
    assert semver.match(_frontend_version()), "frontend version 非 semver"
