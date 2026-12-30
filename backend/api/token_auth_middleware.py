"""TokenAuthMiddleware — B-4 默认 token 鉴权 (v0.9.0 DEV-0518 由 opt-in 转默认启用)。

token 三态解析在 ``backend.api.api_token`` (裁决 D1=A, FULLSITE_AUDIT_2026-12-05
§5 卡 1 方案 A)；本文件只做 HTTP 层校验与放行判定。

校验范围 (token 启用时, 除公共资产外全部入口):
* ``/api/*`` — 既有行为
* ``/mcp/sse`` 等非 /api/ 端点 — v0.8.6 P0-3 (审计 S1: 此前非 /api/
  整类直通, MCP 19 工具含写绕过唯一鉴权层)
* ``/docs`` / ``/openapi.json`` — 接口自描述同样属暴露面
* 公共资产放行: ``/`` (SPA 首页壳)、favicon、/assets/、/static/
凭据携带双通道 (方案 α, 引擎 pi SDK 零改动):
* ``X-Hotspot-Token: <token>`` — 前端/桌面壳/脚本主通道
* ``Authorization: Bearer <token>`` — 引擎→后端出站网关 (models.json apiKey)
"""
from __future__ import annotations

import secrets
import threading

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from backend.api.api_token import (
    API_TOKEN_EXEMPT_PATHS,
    API_TOKEN_HEADER,
    resolve_api_token,
    resolve_fetch_token,
)
from backend.observability import log_event

# v0.8.6 P0-3 (审计 S1 / D7 全入口覆盖): 非 /api/ 路径不再是"直通整类"。
# 仅放行单用户 SPA 必需的公共资产; /mcp/sse (19 工具含写)、/docs、
# /openapi.json 在 token 启用时一并校验 — 设了 token 就锁住全部入口。
# 判定: 精确匹配 "/" 与 favicon; 其余按公共资产目录前缀 (静态资源经
# FastAPI StaticFiles 挂载, 前缀集合固定)。
_PUBLIC_PATH_PREFIXES = ("/assets/", "/static/")
_PUBLIC_PATHS = frozenset({"/", "/favicon.ico", "/favicon.svg"})

# Item 27: 取数白名单缓存 (版本号, 路径集)。此前每次带 token 的 GET 都调
# ``_fetch_scoped_paths()`` 重建 frozenset + 排序 registry → 每请求一次无谓分配。
# 缓存以 registry 版本号为键: 登记/清空白名单即失效, 不跨配置泄漏。
_fetch_scope_cache: tuple[int, frozenset[str]] | None = None
_fetch_scope_lock = threading.Lock()


def _fetch_scoped_paths() -> frozenset[str]:
    """builtin_fetch 端点白名单的静态路径集 (fetch token 只许 GET 这些路径)."""
    global _fetch_scope_cache
    from backend.agent_engine import tools_registry as reg

    generation = reg.registry_generation()
    cached = _fetch_scope_cache
    if cached is not None and cached[0] == generation:
        return cached[1]
    with _fetch_scope_lock:
        cached = _fetch_scope_cache
        if cached is not None and cached[0] == generation:
            return cached[1]
        scope = frozenset(e.path for e in reg.registry() if e.method == "GET")
        _fetch_scope_cache = (generation, scope)
        return scope


def reset_fetch_scope_cache() -> None:
    """清掉取数白名单缓存 (测试隔离用; 生产路径靠 registry 版本号自动失效)。"""
    global _fetch_scope_cache
    with _fetch_scope_lock:
        _fetch_scope_cache = None


class TokenAuthMiddleware(BaseHTTPMiddleware):
    """B-4 默认 token 鉴权 — 除公共资产外全入口校验 ``X-Hotspot-Token`` / Bearer。"""

    def __init__(
        self,
        app: ASGIApp,
        *,
        header: str = API_TOKEN_HEADER,
        exempt_paths: list[str] | None = None,
    ):
        super().__init__(app)
        self.header = header
        self.exempt_paths = set(exempt_paths if exempt_paths is not None else API_TOKEN_EXEMPT_PATHS)

    @staticmethod
    def _is_public(path: str) -> bool:
        """单用户 SPA 必需的公共资产 (token 启用时仍放行)。"""
        return path in _PUBLIC_PATHS or path.startswith(_PUBLIC_PATH_PREFIXES)

    @staticmethod
    def _supplied_token(request: Request, header: str) -> str:
        """凭据提取: X-Hotspot-Token 优先, 回退 ``Authorization: Bearer``。

        Bearer 通道打通引擎出站回调 (pi SDK 按 models.json apiKey 发
        ``Authorization: Bearer``), 后端网关路由本体无需另做鉴权。
        """
        supplied = request.headers.get(header, "")
        if supplied:
            return supplied
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[len("bearer ") :].strip()
        return ""

    async def dispatch(self, request: Request, call_next) -> Response:
        expected = resolve_api_token()
        if not expected:
            return await call_next(request)
        path = request.url.path
        if path in self.exempt_paths or self._is_public(path):
            return await call_next(request)
        supplied = self._supplied_token(request, self.header)
        # encode 为 bytes 再比较: compare_digest 对非 ASCII str 抛 TypeError → 500
        if supplied and secrets.compare_digest(
            supplied.encode("utf-8"), expected.encode("utf-8")
        ):
            return await call_next(request)
        # v0.11.0 P1 修复: 引擎取数只读凭据 (scope = GET + builtin_fetch 白名单)
        if supplied and request.method.upper() == "GET":
            fetch_expected = resolve_fetch_token()
            if (
                fetch_expected
                and path in _fetch_scoped_paths()
                and secrets.compare_digest(
                    supplied.encode("utf-8"), fetch_expected.encode("utf-8")
                )
            ):
                return await call_next(request)
        log_event(
            "api_auth_rejected",
            method=request.method,
            path=path,
        )
        return JSONResponse(
            status_code=401,
            content={"detail": "missing or invalid API token"},
        )


__all__ = ["TokenAuthMiddleware", "reset_fetch_scope_cache"]
