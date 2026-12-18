"""LLM 用量聚合 — 路由门禁与健康面板的**共同依赖**（单一真相源）。

为什么单独成模块（而不是留在 `observability_llm_health`）:
- 路由侧 `ai_hub.gateway` 需要「外部 provider 7 日失败率」做排除判定；
- 观测侧 `observability_llm_health` 需要同一聚合做面板展示。
若聚合放在观测模块，则 `ai_hub → observability_llm_health` 与
`observability_llm_health → ai_hub`（provider_health）成环，
`backend/tests/test_service_cycle_guard.py` 会判失败。下沉到本模块后两边
都只依赖它，依赖图保持单向无环。

数据源：持久化 `llm_usage_log`（不在内存 deque —— 后者只有 1h 窗口）。
缓存：30s，进程内按窗口分开；DB 不可用时返回空表 `{}`（观测不拖垮业务）。
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

_CACHE_LOCK = threading.Lock()
_CACHES: dict[str, dict[str, Any]] = {
    "7d": {"at": 0.0, "data": {}},
    "24h": {"at": 0.0, "data": {}},
}
CACHE_TTL_SECONDS = 30.0
WINDOW_DAYS = 7
RECENT_WINDOW_HOURS = 24
RECENT_FAILURE_RATE = 0.8
RECENT_MIN_SAMPLES = 4
CONSECUTIVE_FAILURE_LIMIT = 5


def clear_stats_cache() -> None:
    """测试/运维钩子: 清空全部窗口聚合缓存。"""
    with _CACHE_LOCK:
        for cache in _CACHES.values():
            cache["at"] = 0.0
            cache["data"] = {}


def _aggregate(*, hours: int, label: str) -> dict[str, dict[str, Any]]:
    """按 provider 聚合近 ``hours`` 小时 `llm_usage_log`（30s 缓存）。"""
    now = time.monotonic()
    cache = _CACHES[label]
    with _CACHE_LOCK:
        if now - float(cache["at"]) < CACHE_TTL_SECONDS:
            return dict(cache["data"])
    try:
        from backend.repository.db import get_connection

        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        # 裸列比较而非 `datetime(occurred_at) >= datetime(?)`：后者会让
        # `idx_llm_usage_cost(occurred_at)` 失效，退化成全表 SCAN（R4 N-R4-7）。
        # 安全性来自 `occurred_at` 一律由 `now_iso()` 写入、统一为
        # `YYYY-MM-DDTHH:MM:SS.ffffff+00:00`，字典序 == 时间序（活库异常格式 0 行）。
        rows = get_connection().execute(
            "SELECT id, provider, ok, latency_ms, error, occurred_at "
            "FROM llm_usage_log WHERE occurred_at >= ? "
            "ORDER BY occurred_at ASC, id ASC",
            (since,),
        ).fetchall()
        buckets: dict[str, dict[str, Any]] = {}
        for row in rows:
            name = str(row["provider"])
            b = buckets.setdefault(name, {
                "total": 0, "failures": 0, "latencies": [],
                "last_error": None, "last_error_at": None,
                "consecutive_failures": 0,
            })
            b["total"] += 1
            ok = bool(row["ok"])
            if ok:
                b["consecutive_failures"] = 0
            else:
                b["failures"] += 1
                b["consecutive_failures"] += 1
                err = row["error"]
                at = row["occurred_at"]
                if err and (b["last_error_at"] is None or str(at) > str(b["last_error_at"])):
                    b["last_error"] = str(err)
                    b["last_error_at"] = at
            try:
                b["latencies"].append(float(row["latency_ms"] or 0.0))
            except (TypeError, ValueError):
                pass
        out: dict[str, dict[str, Any]] = {}
        for name, b in buckets.items():
            total = int(b["total"])
            failures = int(b["failures"])
            lat = sorted(b["latencies"])
            p95 = None
            if lat:
                idx = max(0, math.ceil(len(lat) * 0.95) - 1)
                p95 = round(lat[idx], 1)
            out[name] = {
                "total": total,
                "failures": failures,
                "success_rate": round((total - failures) / total, 4) if total else None,
                "p95_latency_ms": p95,
                "last_error": b["last_error"],
                "last_error_at": b["last_error_at"],
                "consecutive_failures": int(b["consecutive_failures"]),
                "source": f"llm_usage_log ({label})",
            }
    except Exception:
        out = {}
    with _CACHE_LOCK:
        cache["at"] = now
        cache["data"] = out
    return dict(out)


def provider_stats_7d() -> dict[str, dict[str, Any]]:
    """按 provider 聚合近 7 日 `llm_usage_log`（30s 缓存）。

    每个 provider 返回 ``{total, failures, success_rate, p95_latency_ms,
    last_error, last_error_at, source}``；``success_rate`` 保留 4 位小数。

    DB 不可用或查询失败时返回空表 `{}` —— 调用方据此**跳过** 7 日判定，
    只保留同进程内的 5m 实时窗口与 breaker（本函数不产出窗口数据）。
    """
    return _aggregate(hours=WINDOW_DAYS * 24, label="7d")


def provider_stats_24h() -> dict[str, dict[str, Any]]:
    """按 provider 聚合近 24 小时 `llm_usage_log`（30s 缓存）。"""
    return _aggregate(hours=RECENT_WINDOW_HOURS, label="24h")


def is_recently_unusable(
    agg: dict[str, Any] | None,
    *,
    failure_rate: float = RECENT_FAILURE_RATE,
    min_samples: int = RECENT_MIN_SAMPLES,
    consecutive_limit: int = CONSECUTIVE_FAILURE_LIMIT,
) -> bool:
    """近 24h 是否已到「不可用」：高失败率（样本足够）或连续失败达到上限。"""
    if not agg:
        return False
    total = agg.get("total")
    failures = agg.get("failures")
    streak = agg.get("consecutive_failures")
    if isinstance(streak, int) and streak >= consecutive_limit:
        return True
    if isinstance(total, int) and isinstance(failures, int):
        if total >= min_samples and failures >= failure_rate * total:
            return True
        if total < min_samples:
            return False
    success = agg.get("success_rate")
    if isinstance(total, int) and total >= min_samples and success is not None:
        return (1.0 - float(success)) >= failure_rate - 1e-9
    return False


def is_degraded(agg: dict[str, Any] | None, threshold: float = 0.2) -> bool:
    """7 日失败率 **≥** 阈值（``threshold``）即 degraded；无记录/无成功率不算。

    优先用整数计数比较（``failures / total >= threshold``，等价于
    ``failures >= threshold * total``）而非 ``1 - success_rate``：后者受
    ``success_rate`` 四位小数舍入影响，恰好 20% 会算成 0.19999999999999996
    而被判成「未达阈值」，与 PRD 的「≥20%」字面不符（R4 N-R4-6）。
    """
    if not agg:
        return False
    total = agg.get("total")
    failures = agg.get("failures")
    if isinstance(total, int) and isinstance(failures, int) and total > 0:
        return failures >= threshold * total
    success = agg.get("success_rate")
    if success is None:
        return False
    return (1.0 - float(success)) >= threshold - 1e-9


__all__ = [
    "CONSECUTIVE_FAILURE_LIMIT",
    "RECENT_FAILURE_RATE",
    "RECENT_MIN_SAMPLES",
    "RECENT_WINDOW_HOURS",
    "WINDOW_DAYS",
    "clear_stats_cache",
    "is_degraded",
    "is_recently_unusable",
    "provider_stats_7d",
    "provider_stats_24h",
]
