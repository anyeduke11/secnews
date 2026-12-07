"""v0.8.1 Day 4 — LLM provider 健康度观测/运维 service.

原逻辑内联在 `backend/api/observability_router.py` (LLM health 两端点), 按
`backend/api/AGENTS.md` 硬约束 1「拆为 service + router 组合」下沉至此, 路由层
只保留 thin handler。端点路径、响应结构、audit_log 行为均不变。
"""
from __future__ import annotations

from typing import Any


def llm_health_snapshot() -> dict[str, Any]:
    """per-provider 健康度快照: 窗口 (1m/5m/60m 失败率) + breaker 三态。"""
    try:
        from backend.services.ai_hub.provider_health import get_provider_health
        return {"ok": True, "providers": get_provider_health().snapshot_all()}
    except Exception as e:
        return {"ok": False, "error": str(e), "providers": {}}


def reset_provider_breaker(provider: str) -> dict[str, Any]:
    """手动复位 provider breaker (运维兜底; 迁移写 audit_log)。"""
    try:
        from backend.services.ai_hub.provider_health import get_provider_health
        breaker = get_provider_health().get_breaker(provider)
        pre = breaker.state
        breaker.reset()
        try:
            from backend.observability_records import record_audit
            record_audit(
                actor="web",
                action="llm_breaker.reset",
                target=provider,
                detail={"from": pre, "to": "closed", "reason": "manual"},
            )
        except Exception:
            pass
        return {"ok": True, "provider": provider, "state": breaker.state}
    except Exception as e:
        return {"ok": False, "error": str(e)}
