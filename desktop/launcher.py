"""Hotspot Desktop 内嵌后端入口 (v0.9.0 V5)。

PyInstaller 冻结入口 — 与 `run.py` 同构但去掉了 dev 专用的单实例闸与
信号哨兵, 由 Electron 主进程负责进程生命周期 (SIGTERM/SIGKILL)。

env 由 Electron 注入 (见 desktop/main.js):
- HOTSPOT_HOST / HOTSPOT_PORT          回环 + 桌面专用端口
- HOTSPOT_DB_PATH / WARM / COLD        userData 下的 SQLite
- HOTSPOT_WIKI_ROOT / HOTSPOT_LLM_WIKI_V2_PATH  userData 下的 wiki 真源
- HOTSPOT_PROXY_* / AGENT_ENGINE_TOKEN  首启引导写入
"""
from __future__ import annotations

import multiprocessing
import os

import uvicorn


def main() -> None:
    # 先读 env 再 import backend: backend.config 会 load_dotenv(), 若先 import
    # 则 .env 的 HOTSPOT_HOST(如 0.0.0.0) 会覆盖桌面壳期望的回环绑定。
    host = os.environ.get("HOTSPOT_HOST", "127.0.0.1")
    port = int(os.environ.get("HOTSPOT_PORT", "8791"))

    from backend.main import app

    uvicorn.run(
        app,
        host=host,
        port=port,
        workers=1,  # SQLite WAL: 单 worker
        log_level="info",
        timeout_graceful_shutdown=15,
    )


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
