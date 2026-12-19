"""v0.8.1 Day 4 — LLM provider 健康度观测/运维 service.

原逻辑内联在 `backend/api/observability_router.py` (LLM health 两端点), 按
`backend/api/AGENTS.md` 硬约束 1「拆为 service + router 组合」下沉至此, 路由层
只保留 thin handler。端点路径、响应结构、audit_log 行为均不变。

v0.10.0 FR-6 扩展（向后兼容, 只增字段）:
- 每个 provider 追加 ``stats_7d``: 7 日成功率 / P95 延迟 / 最近错误;
- 数据源为持久化 ``llm_usage_log``, 不在内存 deque（后者只有 1h 窗口）;
- 仅出现在 DB 的 provider（如 pi 旁路）也返回, 面板不再「永远为空」。
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _clear_stats_cache() -> None:
    """测试/运维钩子: 清空 7 日聚合缓存（实现在 `llm_usage_stats`, 此处转调保留旧入口）。"""
    from backend.services.llm_usage_stats import clear_stats_cache

    clear_stats_cache()


def _stats_7d() -> dict[str, dict[str, Any]]:
    """7 日聚合（实现下沉 `llm_usage_stats`, 供路由与观测共用、避免双向依赖）。

    R5/R8 非阻塞项「双转调包装」已收口：只留本函数一个观测侧入口，
    `provider_stats_7d` 的重名包装已删除（无调用方，保留只会让「哪份是真相源」
    再度含糊）。
    """
    from backend.services.llm_usage_stats import provider_stats_7d as _agg

    return _agg()


def _stats_24h() -> dict[str, dict[str, Any]]:
    """近 24 小时聚合（与 7 日窗口并列，避免长窗口均值掩盖近期全断）。"""
    from backend.services.llm_usage_stats import provider_stats_24h as _agg

    return _agg()


def _default_route_gate(provider: str) -> dict[str, Any]:
    """默认门禁 = `ai_hub.route_gate.route_gate(..., consume_probe=False)`。

    函数内惰性 import：模块级 import 会与 `ai_hub`（本模块反向依赖 provider_health）
    成环，`test_service_cycle_guard` 会判失败；`route_gate` 自身不指向观测模块，
    所以惰性导入不构成环。
    """
    from backend.services.ai_hub.route_gate import route_gate

    return route_gate(provider, consume_probe=False)


def llm_health_snapshot(route_gate: Any | None = None) -> dict[str, Any]:
    """per-provider 健康度快照: 窗口 (1m/5m/60m 失败率) + breaker 三态 + 7 日聚合 + 路由结论。

    每个 provider 带 ``routing = {allowed, reasons}``，取自与真实路由**同一函数**
    的只读预判（``consume_probe=False``，不占用 half-open 探针）；前端据此显示
    degraded，不再自己复刻判定集，避免「面板标 degraded、路由仍选它」这类双口径
    漂移（R4 N-R4-1..3）。``route_gate`` 参数仅供测试注入；缺省用
    :func:`_default_route_gate`。
    """
    gate = route_gate or _default_route_gate
    try:
        from backend.services.ai_hub.provider_health import get_provider_health

        health = get_provider_health()
        providers = health.snapshot_all()
        stats = _stats_7d()
        stats_24h = _stats_24h()
        from backend.services.ai_hub.rate_limit import get_rate_limit_tracker
        from backend.utils.concurrency import concurrency_snapshot

        rate_limit_tracker = get_rate_limit_tracker()
        concurrency = concurrency_snapshot()
        for name in set(stats) | set(stats_24h):
            if name not in providers:
                providers[name] = health.snapshot(name)
        for name, agg in stats.items():
            providers[name]["stats_7d"] = agg
        for name, agg in stats_24h.items():
            providers[name]["stats_24h"] = agg
        for name, snap in providers.items():
            snap.setdefault("stats_7d", None)
            snap.setdefault("stats_24h", None)
            # 2026-12-19: 429 冷却/跳过计数 + 并发占用 (只增字段, 向后兼容)
            snap["rate_limit"] = rate_limit_tracker.snapshot(name)
            snap["concurrency"] = concurrency.get(
                f"llm:{name}", {"size": None, "in_flight": 0, "waiting": 0}
            )
            snap["routing"] = None
            # breaker 展示标签与 routing **出自同一次门禁判定**（R8 修复）：
            # 不再另算一次 would_allow()，否则两个时点的读值可让同一响应里
            # verdict 与 routing 相反。标签由门禁在 `breaker_verdict` 字段给出。
            try:
                verdict = gate(name)
            except Exception as e:  # 路由结论不可得 → 不臆测, 明确置 None
                logger.debug("routing gate unavailable for %s: %s", name, e)
                verdict = None
            if verdict is None:
                snap["breaker_verdict"] = (snap.get("breaker") or {}).get("state", "unknown")
            else:
                snap["routing"] = {
                    "allowed": verdict.get("allowed", True),
                    "reasons": verdict.get("reasons", []),
                    # 7 日降级由门禁判定并透传（pi 被排除在路由之外但仍需可见）。
                    "seven_day_degraded": verdict.get("seven_day_degraded", False),
                    # 近 24h 灾难性失败（pi 同样不放行），与 7 日滞后指标并列展示。
                    "recent_24h_degraded": verdict.get("recent_24h_degraded", False),
                    # 门禁走了异常分支 → 上述值为 fallback，展示侧可据此降低置信度
                    # （R9 阻塞 3：fail-open 与「降级可见」是两件事，不能一起吞）。
                    "degraded_unknown": verdict.get("degraded_unknown", False),
                }
                snap["breaker_verdict"] = verdict.get(
                    "breaker_verdict",
                    (snap.get("breaker") or {}).get("state", "unknown"),
                )
        # v0.11.0 FR-2: 降级模式一等状态 (D17=a), 横幅与运维共用同一判定
        from backend.services.llm_degraded_mode import get_degraded_status

        result = {"ok": True, "providers": providers}
        result["degraded_mode"] = get_degraded_status(result)
        return result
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
        except Exception:  # noqa: S110  # 审计写失败不阻塞熔断重置结果返回
            pass
        return {"ok": True, "provider": provider, "state": breaker.state}
    except Exception as e:
        return {"ok": False, "error": str(e)}
