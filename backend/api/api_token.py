"""API token 三态原语 — B-4 默认鉴权的凭据解析单点 (v0.9.0 DEV-0518)。

token 三态 (裁决 D1=A, FULLSITE_AUDIT_2026-12-05 §5 卡 1 方案 A):
- ``HOTSPOT_API_TOKEN`` 显式设为空 → 完全关闭 (§8 回滚口径 / 测试直通态)
- 设为非空 → 使用设定值
- **未设置 → 默认启用**: 读 ``<data_dir>/api_token``, 不存在则生成随机
  token (secrets.token_urlsafe) 并 0600 落盘, 进程内缓存

env 每请求读取, 便于测试 monkeypatch 与运行期热切换; 默认态 token 走
进程缓存 (首次解析后不再读盘)。消费方: ``TokenAuthMiddleware`` /
``RequestGuardMiddleware`` / agent_engine supervisor & agentdir / 运维脚本
(脚本侧同源镜像见 ``scripts/common/api_token.py``, 不依赖 backend 包)。
"""
from __future__ import annotations

import hashlib
import os
import secrets
import threading

from backend.observability import log_event

# Token 鉴权 (P0): 头名 / env 键名 / 默认豁免路径 / 默认态持久化文件名
API_TOKEN_HEADER = "X-Hotspot-Token"
API_TOKEN_ENV = "HOTSPOT_API_TOKEN"
API_TOKEN_FILE = "api_token"
API_TOKEN_EXEMPT_PATHS = ["/api/health"]
#: 引擎 builtin_fetch 取数只读凭据 (supervisor 注入子进程的 env 键名)
ENGINE_FETCH_TOKEN_ENV = "AGENT_ENGINE_FETCH_TOKEN"

# 默认启用态的进程内缓存 (env 显式设定不走此处, 保持每请求可热切换)
_cached_default_token: str | None = None
# 冷启动生成锁 (F5 复核 B-4 Minor): 全新安装无文件 + 首批并发时, 无锁会让
# 各线程各自生成不同 token 并互相截断覆盖同一文件; 锁 + 原子改名闭合该窗口。
_token_lock = threading.Lock()


def _persisted_default_token() -> str:
    """默认启用态: 读 data/api_token, 缺失/为空则生成随机 token 并 0600 落盘。

    并发安全 (F5 复核 B-4 Minor 修复): 缓存 miss 后进 ``_token_lock`` 二次
    检查 (重读缓存与文件), 落盘走临时文件 + ``os.replace`` 原子改名 —
    首批并发最终只会产生并持久化一个 token。

    落盘失败 (只读挂载等) 回退进程内随机 token 并 log_event 告警 —
    重启后 token 会变化, 但不阻断启动 (fail-soft)。
    """
    global _cached_default_token
    if _cached_default_token is not None:
        return _cached_default_token
    with _token_lock:
        # double-check: 等锁期间其他线程可能已完成读取/生成
        if _cached_default_token is not None:
            return _cached_default_token
        token = secrets.token_urlsafe(32)
        try:
            from backend.config import config

            path = config.data_dir / API_TOKEN_FILE
            path.parent.mkdir(parents=True, exist_ok=True)
            stored = ""
            if path.exists():
                stored = path.read_text(encoding="utf-8").strip()
            if stored:
                token = stored
            else:
                # 原子落盘: 0600 临时文件 → os.replace, 杜绝并发 O_TRUNC 覆盖
                tmp = path.with_name(f"{API_TOKEN_FILE}.{os.getpid()}.tmp")
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as fh:
                        fh.write(f"{token}\n")
                    os.replace(tmp, path)
                finally:
                    if os.path.exists(tmp):  # replace 成功即不存在; 失败清理
                        try:
                            os.unlink(tmp)
                        except OSError:  # pragma: no cover
                            pass
        except Exception as exc:  # pragma: no cover - 仅异常环境触发
            log_event("api_token_persist_failed", error=type(exc).__name__)
        _cached_default_token = token
    return _cached_default_token


def resolve_api_token() -> str:
    """token 三态解析: "" = 关闭; env 非空 = 设定值; 未设置 = 默认持久化 token。"""
    raw = os.environ.get(API_TOKEN_ENV)
    if raw is None:
        return _persisted_default_token()
    return raw.strip()


def resolve_fetch_token() -> str:
    """引擎 builtin_fetch 取数只读凭据 (v0.11.0 P1 修复, 2026-12-28).

    由后端 token 经 sha256 标签域派生 — 引擎拿到它无法反推 admin token; 后端
    TokenAuthMiddleware 只放行「GET + builtin_fetch 白名单路径」, 写请求/越界
    路径仍 401. 后端鉴权关闭态 (token == "") 返回 "" (引擎不带 Bearer).
    """
    admin = resolve_api_token()
    if not admin:
        return ""
    return hashlib.sha256(
        f"hotspot-engine-fetch-v1:{admin}".encode()
    ).hexdigest()


__all__ = [
    "API_TOKEN_ENV",
    "API_TOKEN_EXEMPT_PATHS",
    "API_TOKEN_FILE",
    "API_TOKEN_HEADER",
    "ENGINE_FETCH_TOKEN_ENV",
    "resolve_api_token",
    "resolve_fetch_token",
]
