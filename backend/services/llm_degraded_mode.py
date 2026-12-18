"""v0.11.0 FR-2 — AI 降级模式一等产品状态 (D17=a).

「显式注册」的 SSOT 是 settings 键 ``llm_degraded_mode`` (JSON):
owner 在通道不达标 (无 ≥1 条 provider 7 日成功率 ≥80%) 时批准系统以降级
模式运行, 注册记录含判定快照与豁免依据, 可审计、可撤销。本模块只读
``llm_health_snapshot`` 的既有判定 (同一 route_gate, 不另立第二套口径),
并把结论透出到 health 响应顶层 ``degraded_mode``, 供全站横幅消费。

诚实约束 (Spec §0 防作弊): ``degraded`` 的 active 判定只来自路由/门禁事实
或显式注册记录, 不得由展示层臆测; 未注册且仍有可用通道 → active=False。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

DEGRADED_MODE_KEY = "llm_degraded_mode"


def _recently_unusable(stats_24h: Any) -> bool:
    """近 24h 灾难性失败（惰性 import，保持本模块对观测侧零硬依赖）。"""
    if not stats_24h:
        return False
    try:
        from backend.services.llm_usage_stats import is_recently_unusable

        return is_recently_unusable(stats_24h)
    except Exception:  # 聚合判定异常 → 不据此改判（保持旧口径）
        return False


def compute_live_state(snapshot: dict[str, Any]) -> dict[str, Any]:
    """从 llm_health_snapshot 结果确定性计算「是否全通道不可用」。

    口径: 至少一个 provider ``routing.allowed=True`` 即未降级。三态分列
    (复核 R1-P7): 明确 allowed=False → unavailable; ``routing=None`` /
    ``degraded_unknown`` (门禁异常, 不可判得) → **indeterminate**, 不计为
    可用也不计为确证不可用 —— 无可用且有不可判得时, 展示层必须说
    「无法确认」而不是断言「无可用通道」(不臆测承诺)。
    """
    if not snapshot.get("ok"):
        return {"available": False, "usable_providers": [], "unavailable": [],
                "indeterminate": ["snapshot_error"]}
    providers = snapshot.get("providers") or {}
    usable: list[str] = []
    unavailable: list[str] = []
    indeterminate: list[str] = []
    for name, snap in providers.items():
        routing = snap.get("routing")
        if routing is None or routing.get("degraded_unknown"):
            indeterminate.append(name)
        elif routing.get("allowed") and not _recently_unusable(snap.get("stats_24h")):
            usable.append(name)
        else:
            unavailable.append(name)
    return {
        "available": bool(usable),
        "usable_providers": usable,
        "unavailable": unavailable,
        "indeterminate": indeterminate,
    }


def get_degraded_status(snapshot: dict[str, Any], *, settings_repo: Any | None = None) -> dict[str, Any]:
    """降级模式一等状态: 实时判定 + 显式注册信息合并透出。

    ``active`` = 实时全通道不可用, 或存在未撤销的注册记录。注册记录只说明
    「owner 已批准降级运行」, 不伪造可用性: ``registered`` 与 ``available``
    分列, 横幅展示层据 ``active`` 决定显隐。
    """
    live = compute_live_state(snapshot)
    registered: dict[str, Any] | None = None
    if settings_repo is None:
        from backend.repository.settings_repo import SettingsRepository

        settings_repo = SettingsRepository()
    try:
        registered = settings_repo.get(DEGRADED_MODE_KEY)
    except Exception:  # 注册记录不可得不影响实时判定 (fail-soft)
        registered = None
    reg_active = bool(registered and not registered.get("revoked"))
    # indeterminate: 无确证可用、且存在「不可判得」通道 → 横幅用「无法确认」文案
    # (复核 R1-P7: 不可判得 ≠ 确证全断, 展示层不得臆测断言)。
    indeterminate = (not live["available"]) and bool(live["indeterminate"])
    return {
        "active": (not live["available"]) or reg_active,
        "available": live["available"],
        "indeterminate": indeterminate,
        "usable_providers": live["usable_providers"],
        "registered": registered if reg_active else None,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def register_degraded_mode(
    *, reason: str, basis: str, snapshot: dict[str, Any], settings_repo: Any | None = None
) -> dict[str, Any]:
    """显式注册降级运行 (owner 豁免的机器可读留痕)。幂等覆盖为最新一次。"""
    if settings_repo is None:
        from backend.repository.settings_repo import SettingsRepository

        settings_repo = SettingsRepository()
    record = {
        "reason": reason,
        "basis": basis,  # 豁免依据 (如 PRD §10.2 D17=a / owner 裁决时点)
        "registered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "metrics": compute_live_state(snapshot),
        "revoked": False,
    }
    settings_repo.set(DEGRADED_MODE_KEY, record)
    return record
