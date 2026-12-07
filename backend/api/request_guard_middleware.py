"""RequestGuardMiddleware — B-4 请求来源守卫 (v0.9.0 DEV-0518)。

对应 FULLSITE_AUDIT_2026-12-05 P0-4 / §5 卡 1 方案 A「Origin/Sec-Fetch-Site
校验」+ TrustedHost 语义 (Starlette TrustedHostMiddleware 的等价定向实现,
默认只认回环, 不引入全局 Host 白名单依赖):

1. **Host 回环校验** — Host 头 hostname 必须 ∈ {127.0.0.1, localhost, ::1}
   (可经 ``HOTSPOT_TRUSTED_HOSTS`` 逗号追加), 阻断 DNS rebinding。
2. **Origin / Sec-Fetch-Site** — state-changing 方法 (非 GET/HEAD/OPTIONS/
   TRACE) 若带 Origin, 其 hostname 必须同属可信集; 无 Origin 时
   ``Sec-Fetch-Site: cross-site`` 直接拒绝 (curl / 本机客户端无此头, 不受影响)。
3. **写接口强制 JSON** — 带请求体的写方法 Content-Type ∈ {x-www-form-urlencoded,
   multipart/form-data, text/plain} → 415。这三类是浏览器「简单请求」可无
   preflight 直发的形态; 全仓零 UploadFile 消费点, 故无 multipart 豁免面。

门控: 跟随 token 三态 (``resolve_api_token()`` 为空 = 显式关闭 → 全部直通),
与 §8 回滚口径一致 (token 可关; 也保护 TestClient Host=testserver 场景 —
守卫类测试经 ``HOTSPOT_TRUSTED_HOSTS`` 追加 testserver)。
"""
from __future__ import annotations

import os

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.api.api_token import resolve_api_token
from backend.observability import log_event

# 默认可信 Host: 仅回环 (单机部署红线; 局域网需求显式配 HOTSPOT_TRUSTED_HOSTS)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
TRUSTED_HOSTS_ENV = "HOTSPOT_TRUSTED_HOSTS"
# RFC 9110 安全方法: 不做 Origin / Content-Type 校验 (OPTIONS 为 CORS preflight)
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
# 浏览器简单请求体形态: 写接口接受即构成 CSRF 面 → 415
FORM_CONTENT_TYPES = frozenset(
    {
        "application/x-www-form-urlencoded",
        "multipart/form-data",
        "text/plain",
    }
)


def _host_name(value: str) -> str:
    """Host / Origin 值去端口取 hostname (::1 带 [] 形式由 urlsplit 处理)。"""
    if not value:
        return ""
    from urllib.parse import urlsplit

    candidate = value if "//" in value else f"//{value}"
    try:
        return (urlsplit(candidate).hostname or "").lower()
    except ValueError:
        return ""


def trusted_hosts() -> frozenset[str]:
    """回环 + ``HOTSPOT_TRUSTED_HOSTS`` 追加项 (逗号分隔, 不含端口)。"""
    extra = {
        h.strip().lower()
        for h in os.environ.get(TRUSTED_HOSTS_ENV, "").split(",")
        if h.strip()
    }
    return LOOPBACK_HOSTS | extra if extra else LOOPBACK_HOSTS


def _has_body(request: Request) -> bool:
    if request.headers.get("transfer-encoding", "").lower() == "chunked":
        return True
    try:
        return int(request.headers.get("content-length", "0") or 0) > 0
    except ValueError:
        return True


def _reject(request: Request, reason: str, status: int, detail: str) -> Response:
    log_event("request_guard_rejected", reason=reason, method=request.method, path=request.url.path)
    return JSONResponse(status_code=status, content={"detail": detail})


class RequestGuardMiddleware(BaseHTTPMiddleware):
    """B-4 来源守卫 — Host 回环 + Origin/Sec-Fetch-Site + 写接口 JSON 强制。"""

    async def dispatch(self, request: Request, call_next) -> Response:
        if not resolve_api_token():
            # token 三态=显式关闭 → 守卫直通 (§8 回滚口径; 测试基线态)
            return await call_next(request)
        trusted = trusted_hosts()

        host = _host_name(request.headers.get("host", ""))
        if host and host not in trusted:
            return _reject(request, "untrusted_host", 400, "untrusted host")

        if request.method.upper() in SAFE_METHODS:
            return await call_next(request)

        origin = _host_name(request.headers.get("origin", ""))
        if origin:
            if origin not in trusted:
                return _reject(request, "cross_origin_write", 403, "cross-origin write rejected")
        elif request.headers.get("sec-fetch-site", "").lower() == "cross-site":
            return _reject(request, "cross_site_fetch", 403, "cross-site write rejected")

        if _has_body(request):
            content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
            if content_type in FORM_CONTENT_TYPES:
                return _reject(request, "non_json_write", 415, "write requests must use application/json")

        return await call_next(request)


__all__ = [
    "FORM_CONTENT_TYPES",
    "LOOPBACK_HOSTS",
    "SAFE_METHODS",
    "TRUSTED_HOSTS_ENV",
    "RequestGuardMiddleware",
    "trusted_hosts",
]
