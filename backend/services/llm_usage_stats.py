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

import hashlib
import json
import logging
import math
import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)

_CACHE_LOCK = threading.Lock()
_CACHES: dict[str, dict[str, Any]] = {
    "7d": {"at": 0.0, "data": {}, "failed": False},
    "24h": {"at": 0.0, "data": {}, "failed": False},
}
CACHE_TTL_SECONDS = 30.0
WINDOW_DAYS = 7
RECENT_WINDOW_HOURS = 24
RECENT_FAILURE_RATE = 0.8
RECENT_MIN_SAMPLES = 4
CONSECUTIVE_FAILURE_LIMIT = 5

# 2026-12-19: 凭据/端点/模型轮换后的评估基线 (settings 键)。
# 只影响聚合窗口起点, 不删 llm_usage_log 历史; 记录含 reason/basis/指纹,
# 可审计。用于解决「新 key/新域名被旧配置累积的 7 日失败挡住」问题。
BASELINE_KEY = "llm_provider_baseline"

# 基线写入后的进程内复位钩子：由 ai_hub 侧在导入时注册（provider_health），
# 本模块不反向 import ai_hub —— test_service_cycle_guard 要求服务依赖图无环。
_BASELINE_RESET_HOOKS: list[Callable[[str], None]] = []


def register_baseline_reset_hook(hook: Callable[[str], None]) -> None:
    """注册基线写入后要执行的复位钩子（幂等）。"""
    if hook not in _BASELINE_RESET_HOOKS:
        _BASELINE_RESET_HOOKS.append(hook)


def clear_stats_cache() -> None:
    """测试/运维钩子: 清空全部窗口聚合缓存。"""
    with _CACHE_LOCK:
        for cache in _CACHES.values():
            cache["at"] = 0.0
            cache["data"] = {}
            cache["failed"] = False


def stats_unavailable() -> bool:
    """最近一次 7d/24h 聚合是否因底层读取失败而返回空表。

    路由门禁据此标 ``degraded_unknown=True``：统计不可得时仍 fail-open 放行，
    但不把它伪装成「确认未降级」。缓存过期后重新聚合成功即自动复位。
    """
    with _CACHE_LOCK:
        return any(bool(_CACHES[key].get("failed")) for key in _CACHES)


def get_provider_baselines(*, strict: bool = False) -> dict[str, dict[str, Any]]:
    """读取各 provider 的评估基线记录。

    ``strict=False`` (默认/CLI 查看): 失败返回空表(fail-soft)。
    ``strict=True`` (路由聚合): settings 读取失败向上抛，由 ``_aggregate``
    返回空统计（观测不可用 ≠ 把旧失败重新当作基线后数据）。
    """
    try:
        from backend.repository.settings_repo import SettingsRepository

        raw = SettingsRepository().get(BASELINE_KEY)
    except Exception:
        if strict:
            raise
        return {}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for name, rec in raw.items():
        if isinstance(rec, dict) and isinstance(rec.get("since"), str) and rec["since"]:
            out[str(name)] = rec
    return out


def set_provider_baseline(
    provider: str,
    *,
    reason: str,
    basis: str,
    config: Any = None,
    settings_repo: Any = None,
) -> dict[str, Any]:
    """记录 provider 的新评估基线 (owner/运维在凭据或端点轮换后执行)。

    - ``since`` = 当前 UTC 时刻; 聚合只看 ``since`` 之后的调用, 历史行保留在
      ``llm_usage_log`` 可审计;
    - 记录配置指纹与密钥指纹 (sha256 截断, 不落明文密钥), 写入 settings 键
      ``llm_provider_baseline`` 并写 audit_log;
    - 不修改任何历史用量行。
    """
    provider = (provider or "").strip()
    if not provider:
        raise ValueError("provider 不能为空")
    if not (reason or "").strip() or not (basis or "").strip():
        raise ValueError("reason 与 basis 必须同时提供 (审计留痕完整性)")
    if config is None:
        from backend.config.llm_schema import load_llm_config

        config = load_llm_config()
    if config is None or provider not in getattr(config, "providers", {}):
        raise ValueError(f"provider {provider!r} 不在 config/llm.yaml")

    pcfg = config.providers[provider]
    import os

    key = os.environ.get(pcfg.api_key_env or "", "")
    key_fp = (
        hashlib.sha256(("hotspot-llm-key:" + key).encode()).hexdigest()[:16]
        if key else "none"
    )
    cfg_payload = {
        "type": pcfg.type,
        "base_url": pcfg.base_url,
        "api_key_env": pcfg.api_key_env,
        "models": pcfg.models.model_dump(),
        "extra_request_body": pcfg.extra_request_body,
        "timeout_seconds": pcfg.timeout_seconds,
        "max_concurrent": pcfg.max_concurrent,
    }
    cfg_fp = hashlib.sha256(
        json.dumps(cfg_payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()[:16]

    if settings_repo is None:
        from backend.repository.settings_repo import SettingsRepository

        settings_repo = SettingsRepository()
    existing = settings_repo.get(BASELINE_KEY, {})
    if not isinstance(existing, dict):
        existing = {}
    since = datetime.now(timezone.utc).isoformat()
    record = {
        "since": since,
        "recorded_at": since,
        "provider": provider,
        "reason": reason.strip(),
        "basis": basis.strip(),
        "key_fingerprint": key_fp,
        "config_fingerprint": cfg_fp,
        "base_url": pcfg.base_url,
        "models": pcfg.models.model_dump(),
    }
    existing[provider] = record
    settings_repo.set(BASELINE_KEY, existing)
    clear_stats_cache()
    # 同进程调用（脚本/测试）时同步复位 5m 窗口与 breaker；跨进程由后端
    # 重启或 5m 窗口滚出自然生效（30s 聚合缓存也会随 TTL 失效）。
    for hook in list(_BASELINE_RESET_HOOKS):
        try:
            hook(provider)
        except Exception as e:
            logger.warning("baseline reset hook failed (ignored): %s", e)
    try:
        from backend.observability_records import record_audit

        record_audit(
            actor="cli",
            action="llm_provider.baseline.set",
            target=provider,
            detail={
                "since": since,
                "reason": record["reason"],
                "basis": record["basis"],
                "key_fingerprint": key_fp,
                "config_fingerprint": cfg_fp,
                "base_url": pcfg.base_url,
            },
        )
    except Exception as e:
        logger.warning("baseline audit write failed (baseline stored): %s", e)
    return record


def _aggregate(*, hours: int, label: str) -> dict[str, dict[str, Any]]:
    """按 provider 聚合近 ``hours`` 小时 `llm_usage_log`（30s 缓存）。"""
    now = time.monotonic()
    cache = _CACHES[label]
    with _CACHE_LOCK:
        if now - float(cache["at"]) < CACHE_TTL_SECONDS:
            return dict(cache["data"])
    failed = False
    try:
        from backend.repository.db import get_connection

        baselines = get_provider_baselines(strict=True)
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
        excluded: dict[str, dict[str, int]] = {}
        for row in rows:
            name = str(row["provider"])
            base = baselines.get(name)
            if base and str(row["occurred_at"]) < str(base["since"]):
                ex = excluded.setdefault(name, {"total": 0, "failures": 0})
                ex["total"] += 1
                if not bool(row["ok"]):
                    ex["failures"] += 1
                continue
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
        # 有基线的 provider 即使基线后尚无调用也保留条目 (total=0, 供面板显示
        # 「已重置基线」并让路由按无样本放行, 与全新 provider 语义一致)。
        for name in baselines:
            buckets.setdefault(name, {
                "total": 0, "failures": 0, "latencies": [],
                "last_error": None, "last_error_at": None,
                "consecutive_failures": 0,
            })
        out: dict[str, dict[str, Any]] = {}
        for name, b in buckets.items():
            total = int(b["total"])
            failures = int(b["failures"])
            lat = sorted(b["latencies"])
            p95 = None
            if lat:
                idx = max(0, math.ceil(len(lat) * 0.95) - 1)
                p95 = round(lat[idx], 1)
            entry = {
                "total": total,
                "failures": failures,
                "success_rate": round((total - failures) / total, 4) if total else None,
                "p95_latency_ms": p95,
                "last_error": b["last_error"],
                "last_error_at": b["last_error_at"],
                "consecutive_failures": int(b["consecutive_failures"]),
                "source": f"llm_usage_log ({label})",
            }
            base = baselines.get(name)
            if base:
                ex = excluded.get(name, {"total": 0, "failures": 0})
                entry["baseline_at"] = base["since"]
                entry["baseline_reason"] = base.get("reason")
                entry["excluded_pre_baseline_total"] = ex["total"]
                entry["excluded_pre_baseline_failures"] = ex["failures"]
            out[name] = entry
    except Exception:
        out = {}
        failed = True
    with _CACHE_LOCK:
        cache["at"] = now
        cache["data"] = out
        cache["failed"] = failed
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
    "BASELINE_KEY",
    "CONSECUTIVE_FAILURE_LIMIT",
    "RECENT_FAILURE_RATE",
    "RECENT_MIN_SAMPLES",
    "RECENT_WINDOW_HOURS",
    "WINDOW_DAYS",
    "clear_stats_cache",
    "get_provider_baselines",
    "is_degraded",
    "is_recently_unusable",
    "provider_stats_7d",
    "provider_stats_24h",
    "set_provider_baseline",
    "stats_unavailable",
]
