"""7 日 LLM 用量聚合 — 路由门禁与健康面板的**共同依赖**（单一真相源）。

为什么单独成模块（而不是留在 `observability_llm_health`）:
- 路由侧 `ai_hub.gateway` 需要「外部 provider 7 日失败率」做排除判定；
- 观测侧 `observability_llm_health` 需要同一聚合做面板展示。
若聚合放在观测模块，则 `ai_hub → observability_llm_health` 与
`observability_llm_health → ai_hub`（provider_health）成环，
`backend/tests/test_service_cycle_guard.py` 会判失败。下沉到本模块后两边
都只依赖它，依赖图保持单向无环。

数据源：持久化 `llm_usage_log`（不在内存 deque —— 后者只有 1h 窗口）。
缓存：30s，进程内单条；DB 不可用时返回空表 `{}`（观测不拖垮业务）。
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {"at": 0.0, "data": {}}
CACHE_TTL_SECONDS = 30.0
WINDOW_DAYS = 7


def clear_stats_cache() -> None:
    """测试/运维钩子: 清空 7 日聚合缓存。"""
    with _CACHE_LOCK:
        _CACHE["at"] = 0.0
        _CACHE["data"] = {}


def provider_stats_7d() -> dict[str, dict[str, Any]]:
    """按 provider 聚合近 7 日 `llm_usage_log`（30s 缓存）。

    每个 provider 返回 ``{total, failures, success_rate, p95_latency_ms,
    last_error, last_error_at, source}``；``success_rate`` 保留 4 位小数。

    DB 不可用或查询失败时返回空表 `{}` —— 调用方据此**跳过** 7 日判定，
    只保留同进程内的 5m 实时窗口与 breaker（本函数不产出窗口数据）。
    """
    now = time.monotonic()
    with _CACHE_LOCK:
        if now - float(_CACHE["at"]) < CACHE_TTL_SECONDS:
            return dict(_CACHE["data"])
    try:
        from backend.repository.db import get_connection

        since = (datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)).isoformat()
        # 裸列比较而非 `datetime(occurred_at) >= datetime(?)`：后者会让
        # `idx_llm_usage_cost(occurred_at)` 失效，退化成全表 SCAN（R4 N-R4-7）。
        # 安全性来自 `occurred_at` 一律由 `now_iso()` 写入、统一为
        # `YYYY-MM-DDTHH:MM:SS.ffffff+00:00`，字典序 == 时间序（活库异常格式 0 行）。
        rows = get_connection().execute(
            "SELECT provider, ok, latency_ms, error, occurred_at "
            "FROM llm_usage_log WHERE occurred_at >= ?",
            (since,),
        ).fetchall()
        buckets: dict[str, dict[str, Any]] = {}
        for row in rows:
            name = str(row["provider"])
            b = buckets.setdefault(name, {
                "total": 0, "failures": 0, "latencies": [],
                "last_error": None, "last_error_at": None,
            })
            b["total"] += 1
            ok = bool(row["ok"])
            if not ok:
                b["failures"] += 1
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
                "source": f"llm_usage_log ({WINDOW_DAYS}d)",
            }
    except Exception:
        out = {}
    with _CACHE_LOCK:
        _CACHE["at"] = now
        _CACHE["data"] = out
    return dict(out)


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


__all__ = ["WINDOW_DAYS", "clear_stats_cache", "is_degraded", "provider_stats_7d"]