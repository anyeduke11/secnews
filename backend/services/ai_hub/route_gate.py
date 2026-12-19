"""路由门禁 — AI provider 是否参与默认路由的**单一真相源**。

为什么独立成模块:
`gateway.py` 是已登记的巨型文件（`test_large_file_guard` 锁「只减不增」），
门禁逻辑放回去会顶破基线；同时门禁要同时被 gateway（真实路由）与
`observability_llm_health`（面板展示）使用，独立模块使依赖单向、无环。

口径（v0.10.0 FR-6 + v0.11.0 FR-2 + v0.11.0 PRD D18「三云主链 + pi 兜底」）:
- 近 24h 失败率 ≥80%（样本 ≥4）或连续失败 ≥5 次 → 排除（pi 同样适用，
  因为这是近期灾难性失败，不是 7 日历史滞后指标）；
- 外部 provider 7 日失败率 ≥20% → 排除；
- 5m 失败率 ≥20%（样本达 ``min_samples``）→ 实时排除；**整数计数**判定
  （``failures * 5 >= total``），不读 ``round(rate, 4)`` 的 ``failure_rate``；
- 429 冷却期（``rate_limit.RateLimitTracker``，仅配置 ``retry`` 的 provider）→
  排除，reason ``"429"``；``consume_probe=True`` 且 429 是首个/唯一排除原因时
  计入 skipped（拒绝 ≠ 失败）；异常分支也先检查冷却，避免统计读取失败绕过 429；
- breaker 不放行 → 排除。**最后判**，且 ``consume_probe=True`` 时只在「7d / 5m
  均未排除」的情况下才调 ``allow()`` 取探针 —— 被排除的 provider 不该占探针；
  判 breaker 本身先用 ``would_allow()`` 只读预判；
- **pi 例外（兜底豁免，D18 遗产保留）**: pi 自 2026-12-19 起不再是主通道（三云
  主链），但仍保留 7 日豁免作为云端全败时的本地兜底（否则全部 provider 均 >20%
  时无可用通道），面板仍如实显示其 degraded；pi 仍受 breaker 与 5m 门禁约束。

拒绝 ≠ 失败：拒绝不计入健康窗口（否则拒绝会持续恶化窗口，provider 永远无法经
探针恢复）。检查失败按放行处理（观测不可拖垮业务）。
"""
from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)

DEGRADED_FAILURE_RATE = 0.2
MIN_SAMPLES_DEFAULT = 4


def _breaker_label(state: str, allowable: bool) -> str:
    """breaker 的**路由口径**标签 — 与本次判定共用同一次 ``would_allow()``。

    为什么需要: 裸 ``state`` 描述的是「状态机现在在哪」，而 ``routing.allowed``
    描述的是「这一次调用会不会被放行」。两者在两种状态下必然不同，直接并排展示
    会读成矛盾（R8 实测反例）：
    - ``open`` 且恢复期已过 → 会授予探针并放行，标签应是 ``probing``；
    - ``half_open`` 且探针滞留超时 → 会重新授予并放行，标签应是 ``stale``。
    这两种「可放行」态必须与裸 ``open`` / ``half_open``（拒绝语气）区分开。

    标签值域：``closed`` / ``probing`` / ``stale``（三者都表示**放行**）与
    ``open`` / ``half_open``（**排除**）。因此不变量成立：
    ``"breaker" in routing.reasons`` ⟺ ``label in {open, half_open}``。
    """
    if state == "closed":
        return "closed"
    if allowable and state == "open":
        return "probing"      # 恢复期已过，下一次调用即探针
    if allowable and state == "half_open":
        return "stale"        # 探针滞留超时，将被重新授予
    return state


def route_gate(provider_name: str, *, consume_probe: bool = True) -> dict[str, Any]:
    """返回 ``{allowed, reasons, breaker_verdict, seven_day_degraded}``。

    执行顺序（R5 修复）：**先判 7d / 5m，再判 breaker**。上一版先 ``allow()``
    后判 7d/5m，被 7 日排除的 provider 仍会占用 half-open 探针，把 breaker
    推进到 ``half_open`` —— 一个根本不会被使用的 provider 因此进入探针在途态。
    ``consume_probe=True`` 只在「其它排除项全部为空」时才真的取探针。

    ``breaker_verdict`` 出自**同一次** ``would_allow()``（R8 修复）：展示侧不再
    另算一次，否则两个时点的读值可让同一响应里 ``verdict`` 与 ``routing`` 相反。
    """
    try:
        from backend.services.ai_hub.provider_health import get_provider_health

        health = get_provider_health()
        reasons: list[str] = []
        seven_day_degraded = False

        from backend.services.llm_usage_stats import (
            is_degraded,
            is_recently_unusable,
            provider_stats_7d,
            provider_stats_24h,
            stats_unavailable,
        )

        recent_24h_degraded = is_recently_unusable(
            provider_stats_24h().get(provider_name)
        )
        if recent_24h_degraded:
            reasons.append("24h")

        seven_day_degraded = is_degraded(
            provider_stats_7d().get(provider_name), DEGRADED_FAILURE_RATE
        )
        if seven_day_degraded and provider_name != "pi":
            # pi 为兜底通道（D18；原 D3=b 遗产）：7 日降级不排除路由，但必须让 UI 看得见。
            reasons.append("7d")

        snap = health.snapshot(provider_name)
        window = (snap.get("windows") or {}).get("5m") or {}
        min_samples = int(
            (snap.get("thresholds") or {}).get("min_samples", MIN_SAMPLES_DEFAULT)
            or MIN_SAMPLES_DEFAULT
        )
        total = int(window.get("total", 0) or 0)
        failures = int(window.get("failures", 0) or 0)
        # 整数计数比较（``failures * 5 >= total`` 等价于 ``failures / total >= 0.2``），
        # 不读 ``failure_rate``: 该字段是 ``round(rate, 4)``, 会把 19.995%
        # (4001 次 800 失败) 舍成 0.2 而误排除（R5 问题 6.2）。
        if total >= min_samples and failures * 5 >= total:
            reasons.append("5m")

        from backend.services.ai_hub.rate_limit import get_rate_limit_tracker

        tracker = get_rate_limit_tracker()
        had_other_reasons = bool(reasons)
        cooling = tracker.is_cooling_down(provider_name)
        if cooling:
            reasons.append("429")

        breaker = health.get_breaker(provider_name)
        # **原子读**（R8 第六态）：state 与预判必须同锁同时点，否则两次读之间
        # 一次 trip()/reset() 就能造出 ``reasons=['breaker']`` + ``label='closed'``。
        # 只读预判，结果同时驱动「是否排除」与「展示标签」——不消费探针。
        state, breaker_ok = breaker.would_allow_with_state()
        if not breaker_ok:
            reasons.append("breaker")
        elif consume_probe and not reasons:
            # 仅当其它排除项全为空时才真正取探针（会推进 open → half_open）。
            # 已被 7d/5m 排除的 provider 不该占用一个它永远不会用的探针。
            breaker.allow()
        if consume_probe and cooling and not had_other_reasons and breaker_ok:
            tracker.mark_skipped(provider_name)

        return {
            "allowed": not reasons,
            "reasons": reasons,
            "breaker_verdict": _breaker_label(state, breaker_ok),
            # 近 24h 灾难性失败是近期事实，连兜底通道 pi 也不放行。
            "recent_24h_degraded": recent_24h_degraded,
            # 7 日降级是**展示事实**（不管是否排除路由）。UI 直接呈现，不许自己
            # 再算阈值 —— PRD FR-6「不得在前端复刻阈值或窗口」（R8 阻塞 3）。
            "seven_day_degraded": seven_day_degraded,
            # 与异常分支同构：统计读取失败时聚合返回空表，不能伪装成「确认未降级」。
            # 正常拿到统计（含真实空库）才为 False。
            "degraded_unknown": bool(stats_unavailable()),
        }
    except Exception as e:
        log.warning("route gate check failed (ignored, allow-by-default): %s", e)
        try:
            from backend.services.ai_hub.rate_limit import get_rate_limit_tracker

            tracker = get_rate_limit_tracker()
            if tracker.is_cooling_down(provider_name):
                if consume_probe:
                    tracker.mark_skipped(provider_name)
                return {
                    "allowed": False, "reasons": ["429"], "breaker_verdict": "unknown",
                    "seven_day_degraded": _retry_seven_day_degraded(provider_name),
                    "recent_24h_degraded": _retry_recent_24h_degraded(provider_name),
                    "degraded_unknown": True, "error": str(e),
                }
        except Exception as cooldown_err:
            log.debug("route gate cooldown fallback failed (ignored): %s", cooldown_err)
        return {
            "allowed": True, "reasons": [], "breaker_verdict": "unknown",
            # 字段结构必须与正常分支同构，否则前端读 `=== true` 会拿到 undefined
            # （方向安全但会让「降级可见」在异常时静默失效）。
            #
            # 7 日降级**单独重试一次**（R9 阻塞 3）：路由 fail-open 是刻意的容错，
            # 但「降级可见」是 PRD FR-6 的硬要求，不该被同一次异常一起吞掉。
            # 若聚合本身挂了就只能是 False（无数据即不宣称降级），这是唯一接受的情形。
            "seven_day_degraded": _retry_seven_day_degraded(provider_name),
            "recent_24h_degraded": _retry_recent_24h_degraded(provider_name),
            "degraded_unknown": True,  # 提示展示侧「此值不可信」，有别于「确认未降级」
            "error": str(e),
        }


def _retry_seven_day_degraded(provider_name: str) -> bool:
    """异常路径下的 7 日降级重试 —— 失败即 False，绝不抛出。"""
    try:
        from backend.services.llm_usage_stats import is_degraded, provider_stats_7d

        return is_degraded(provider_stats_7d().get(provider_name), DEGRADED_FAILURE_RATE)
    except Exception:
        return False


def _retry_recent_24h_degraded(provider_name: str) -> bool:
    """异常路径下的 24h 不可用重试 —— 失败即 False，绝不抛出。"""
    try:
        from backend.services.llm_usage_stats import (
            is_recently_unusable,
            provider_stats_24h,
        )

        return is_recently_unusable(provider_stats_24h().get(provider_name))
    except Exception:
        return False


__all__ = [
    "DEGRADED_FAILURE_RATE",
    "MIN_SAMPLES_DEFAULT",
    "_breaker_label",
    "route_gate",
]
