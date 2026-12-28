"""v0.11.0 FR-16 — 付费面锁定中间件 (D12=a+b 切分表的机器执行面).

expired 态下, 对「行」域写操作返回 402 + 统一错误 envelope (提示购买/
激活, 不崩溃); 「知」域 (采集/研判/知识库/告警浏览) 与一切 GET 不受影响。
判定源: license_service.paid_locked() — 每次写请求实时算 (本地 KV 读,
P95 远低于 100ms), 无缓存失效问题。

锁定面 (与 PRODUCT_DESIGN §6.3 切分表逐行对齐, 测试钉值):
- 行动链 审批/run/回执: /api/v1/cases /api/v1/actions /api/v1/runs
  /api/proposals (提案审批→双签 Run) /api/v1/artifacts (回执登记与校验)
- Pi agent 执行体:      /api/agent-engine (旧 /api/agents 已于 v0.11.0 R1 转 410, 无需锁)
- MCP debug 路由:       /api/mcp  (SSE 装配层在 main.py 判定, 过期不挂载)
- MCP 21 tools 写面:    /api/favorites /api/annotations /api/knowledge/items 的写方法
  (与 /api/mcp 合集覆盖 6 个写工具; 2026-12-28 P1 修复)。/api/wiki/write 不锁 —
  FR18 边界① owner 裁定 a (2026-12-28): 知识库写免费, MCP 卖接入方式不是能力
- 告警闭环 ack:         /api/observability/alerts 的 POST (浏览 GET 免费)
「研判队列」按切分表属免费域 — intel/advice 写面不锁 (口径登记 DEV-0551,
FR-18 定价页素材须与此一致)。
"""
from __future__ import annotations

import uuid

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.exceptions import HotspotException
from backend.license import license_service
from backend.version import APP_VERSION as API_VERSION

# 过期 402 文案 (中间件与服务层共用单一源)
LOCKED_MESSAGE = (
    "14 天全功能试用已结束或许可失效 — 该功能属付费能力"
    " (行动链 / Pi / MCP / 告警处置)。请在 设置 → 个人画像 "
    "的许可卡输入激活码, 或查看购买说明。"
)

# 写方法集 (SAFE 之外全锁 — OPTIONS 留给 CORS preflight 直通)
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# 前缀 → 允许的锁定方法 (alerts 仅 POST=ack; 前缀域其余写方法不存在, 收紧无副作用)
_LOCKED_PREFIXES: dict[str, frozenset[str]] = {
    "/api/v1/cases": _WRITE_METHODS,
    "/api/v1/actions": _WRITE_METHODS,
    "/api/v1/runs": _WRITE_METHODS,
    # R1 回改 (F-A/F-B): 切分表「行动链 (审批/run/回执)」三项须齐 — proposals
    # 域 = 提案审批→双签 Run (M1 账本), artifacts = 回执登记/verify/accept/reject
    "/api/proposals": _WRITE_METHODS,
    "/api/v1/artifacts": _WRITE_METHODS,
    "/api/agent-engine": _WRITE_METHODS,
    "/api/mcp": _WRITE_METHODS,
    # v0.11.0 P1 修复 (2026-12-28 自动审查 item 11): MCP 写工具直打到这些业务
    # 路由, 只锁 /api/mcp 时 4 个写工具可绕付费墙 → 按切分表「行域」补锁。
    # (owner 裁定 FR18 边界①=a: /api/wiki/write 不锁 — 知识库写免费, MCP 卖
    # 接入方式不是能力; 故此处不列它。)
    "/api/favorites": _WRITE_METHODS,
    "/api/annotations": _WRITE_METHODS,
    "/api/knowledge/items": _WRITE_METHODS,
    "/api/observability/alerts": frozenset({"POST"}),
}


def locked_rule(path: str, method: str) -> str | None:
    """命中返回前缀, 否则 None (纯函数, 守卫测试直接钉表)。"""
    if method not in _WRITE_METHODS:
        return None
    for prefix, methods in _LOCKED_PREFIXES.items():
        if path.startswith(prefix) and method in methods:
            return prefix
    return None


def locked_extras(domain: str) -> dict:
    """402 信封附加字段 (中间件与服务层共用, 勿两套)。"""
    status = license_service.get_status()
    return {
        "locked_domain": domain,
        "license_state": status["state"],
        "reason": status.get("reason"),
    }


def require_paid_domain(domain: str) -> None:
    """服务层付费域兜底 (F-02): 过期态抛 HotspotException(402), 同源同信封。

    中间件只锁前缀, 免费域前缀内的付费动作 (advice/adopt、flow/advance) 需在
    服务入口先判后动, 避免先写后排。
    """
    if not license_service.enforce_enabled() or not license_service.paid_locked():
        return
    raise HotspotException(
        "license_expired", LOCKED_MESSAGE, http_status=402,
        extras=locked_extras(domain),
    )


class LicenseGateMiddleware(BaseHTTPMiddleware):
    """expired 且未走逃生阀时拦截付费面写请求 → 402。"""

    async def dispatch(self, request: Request, call_next) -> Response:
        if not license_service.enforce_enabled():
            return await call_next(request)
        hit = locked_rule(request.url.path, request.method.upper())
        if hit is None or not license_service.paid_locked():
            return await call_next(request)
        tid = getattr(request.state, "trace_id", None) or uuid.uuid4().hex
        return JSONResponse(
            status_code=402,
            content={
                "code": "license_expired",
                "error_code": "license_expired",
                "retryable": False,
                "message": LOCKED_MESSAGE,
                "trace_id": tid,
                "version": API_VERSION,
                **locked_extras(hit),
            },
        )
