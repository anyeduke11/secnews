"""B-4 (DEV-0518): 运维/压测/演练脚本统一获取后端 API token。

与 backend/api/token_auth_middleware.py 的三态口径一致, 但不依赖 backend 包
(脚本可能在未装依赖的环境运行):

- ``HOTSPOT_API_TOKEN`` 显式设定 → 用其值 ("" = 关闭态, 不带头)
- 未设定 → 读 ``<HOTSPOT_DATA_DIR | repo>/backend/data>/api_token``
- 文件不存在 → 返回 "" (后端未启用过默认态; 直连接口将 401, 先启后端)

用法::

    from common.api_token import auth_headers
    req = urllib.request.Request(url, headers=auth_headers())
"""
from __future__ import annotations

import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def api_token() -> str:
    raw = os.environ.get("HOTSPOT_API_TOKEN")
    if raw is not None:
        return raw.strip()
    data_dir = os.environ.get("HOTSPOT_DATA_DIR", "").strip()
    root = Path(data_dir) if data_dir else _REPO_ROOT / "backend" / "data"
    token_file = root / "api_token"
    try:
        return token_file.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def auth_headers() -> dict[str, str]:
    """非空 token → ``X-Hotspot-Token`` 头; 关闭态/无 token → 空头。"""
    token = api_token()
    return {"X-Hotspot-Token": token} if token else {}


if __name__ == "__main__":  # 供 shell 侧取 token: TOKEN=$(python3 scripts/common/api_token.py)
    print(api_token())
