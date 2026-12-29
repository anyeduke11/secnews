"""observability_alerts 发射服务 — 写表 + SSE 广播 + 渠道投递 (单一实现)。

本模块是 v0.7 Batch ④ 告警基建的**唯一写入口**: 原先逻辑内嵌在
``backend/scheduler/jobs/maintenance.py::_fire_alert``, v0.8.9 P5 需要从
services 层 (执行体 runner, 同步上下文) 发射越界告警 → 下沉到 services 层,
scheduler 侧改为委托, 避免两份实现漂移。

三条通道 (与 v0.7 语义一致):
1. ``observability_alerts`` 表 — 持久化 + cooldown (同 metric+level 防刷屏)
2. SSE ``observability.breach`` — 前端横幅 / StatusBar 角标
3. ``alert_dispatcher`` — 外部渠道 (webhook / email / slack …) 投递

失败语义: 告警自身失败 **只 log 不抛** — 告警链路故障不得拖垮被观察的主链
(与 v0.7 Batch ④ 契约一致)。注意: 越界事实本身仍由 run.error / agent_runs
显式承载, 告警是附加可见性, 不是唯一真相来源。
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.logging_config import logger

_log = logger.bind(component="observability_alert")

DEFAULT_WINDOW_MINUTES = 10080  # 7d (v0.7 默认)
DEFAULT_COOLDOWN_MINUTES = 1440  # 1d (v0.7 默认)

# ── 告警 ack 规则 (v0.11.0 P2 2026-12-28) — 未 ack 数有界, 不再累积 ──────
# ① 同作用域未 ack 只保留最新一条 —— 新告警落库前, 旧未 ack 行自动标
#    acked=1 (`acked_by='auto:superseded'`), 不删行 (追溯链保留);
#    作用域 = (metric, level, detail._dedupe_key):
#    - 无 _dedupe_key 的指标型: 同 (metric, level) 一组 (api.error_rate_pct 等);
#    - 有 _dedupe_key 的: 同源同 key 一组 (workflow-sla per tracked_ref 重复触发
#      合并); 不同 key 各自独立 (executor.boundary_violation 跨 run 各自可见)。
# ② warn 未 ack 超 7 天自动 ack (`acked_by='auto:warn_ageout'`)
#    — v0.10.0 PRD「warn 7 天未 ack 汇总」口径。
# ③ critical 不因龄自动 ack (留给人工 ack 与 24h SLA escalation)。
WARN_ACK_AGE_DAYS = 7
ACKED_BY_SUPERSEDED = "auto:superseded"
ACKED_BY_WARN_AGE_OUT = "auto:warn_ageout"
# Item 27: critical 顶替时把「本组最早未 ack 时刻」沿 detail 带到留下的新行,
# 使 24h escalation 按「critical 连续未 ack 多久」判定, 不再被高频重发顶替成
# 永远新鲜的一行 (否则 sweep 在 24h 前就把旧 critical 遮蔽掉)。
CHAIN_STARTED_KEY = "_chain_started_at"


def _dedupe_key_of(detail_raw: str | None) -> str | None:
    """行 detail 的 ``_dedupe_key`` (无 → None)。"""
    if not detail_raw:
        return None
    try:
        detail = json.loads(detail_raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(detail, dict):
        return None
    key = detail.get("_dedupe_key")
    return str(key) if key is not None else None


def _detail_of(detail_raw: str | None) -> dict[str, Any]:
    """detail JSON → dict (损坏/非对象 → 空 dict)。"""
    if not detail_raw:
        return {}
    try:
        detail = json.loads(detail_raw)
    except (TypeError, ValueError):
        return {}
    return detail if isinstance(detail, dict) else {}


def _merge_chain(
    kept: dict[str, Any], old_detail: dict[str, Any], old_fired_at: str | None
) -> bool:
    """把被顶替 critical 的链起点 (min) / 升级戳 (max) 并入留下的行, 就地修改。

    升级戳取最新: 防止「升级过一次又被高频顶替」后每小时重复升级。
    """
    dirty = False
    start = str(old_detail.get(CHAIN_STARTED_KEY) or old_fired_at or "")
    current = str(kept.get(CHAIN_STARTED_KEY) or "")
    if start and (not current or start < current):
        kept[CHAIN_STARTED_KEY] = start
        dirty = True
    last = old_detail.get("escalated_at")
    if last and str(last) > str(kept.get("escalated_at") or ""):
        kept["escalated_at"] = str(last)
        if old_detail.get("escalation"):
            kept["escalation"] = str(old_detail["escalation"])
        dirty = True
    return dirty


def _scope_unacked_rows(
    conn: Any, *, metric: str, level: str, dedupe_key: str | None
) -> list[Any]:
    """同作用域 (metric, level, dedupe_key) 的未 ack 行 (带 fired_at, 供链起点)。"""
    rows = conn.execute(
        "SELECT id, detail, fired_at FROM observability_alerts "
        "WHERE metric = ? AND level = ? AND COALESCE(acked, 0) = 0",
        (metric, level),
    ).fetchall()
    return [r for r in rows if _dedupe_key_of(r["detail"]) == dedupe_key]


def _supersede_scope(
    conn: Any, *, metric: str, level: str, now_iso: str,
    dedupe_key: str | None = None,
) -> tuple[list[int], dict[str, Any]]:
    """规则①作用域顶替: 返回 (被顶替行 id 列表, critical 链元数据 carry)。"""
    ids: list[int] = []
    carry: dict[str, Any] = {}
    for row in _scope_unacked_rows(conn, metric=metric, level=level, dedupe_key=dedupe_key):
        if level == "critical":
            _merge_chain(carry, _detail_of(row["detail"]), row["fired_at"])
        conn.execute(
            "UPDATE observability_alerts SET acked = 1, acked_at = ?, acked_by = ? "
            "WHERE id = ?",
            (now_iso, ACKED_BY_SUPERSEDED, row["id"]),
        )
        ids.append(int(row["id"]))
    return ids, carry


def supsede_stale_unacked(
    conn: Any, *, metric: str, level: str, now_iso: str,
    dedupe_key: str | None = None,
) -> list[int]:
    """规则①: 新告警落库前, 同作用域旧未 ack 行 → acked 顶替 (不删行)。

    作用域 = 同 (metric, level, dedupe_key): 新行 ``dedupe_key=None`` 时顶替
    无 ``_dedupe_key`` 的指标型行; 有 ``dedupe_key`` 时只顶替同 ``_dedupe_key``
    的行 (同事件源重复触发合并, 不同事件源互不顶替)。
    返回被顶替的行 id 列表 (不删行)。
    """
    ids, _ = _supersede_scope(
        conn, metric=metric, level=level, now_iso=now_iso, dedupe_key=dedupe_key
    )
    return ids


def ack_stale_warn(conn: Any, *, now_iso: str, cutoff_iso: str) -> int:
    """规则②: warn 未 ack 且 fired_at 早于 cutoff → 自动 ack. 返回行数。"""
    cur = conn.execute(
        "UPDATE observability_alerts SET acked = 1, acked_at = ?, acked_by = ? "
        "WHERE level = 'warn' AND COALESCE(acked, 0) = 0 AND fired_at <= ?",
        (now_iso, ACKED_BY_WARN_AGE_OUT, cutoff_iso),
    )
    return int(cur.rowcount)


def apply_ack_rules_sweep(
    conn: Any, *, now_iso: str, warn_cutoff_iso: str
) -> dict[str, int]:
    """把 ack 规则套到存量 (周期/一次性): 每组留最新未 ack + warn 超龄 ack。

    组 = (metric, level, detail._dedupe_key).
    critical 组顶替时会把「本组最早未 ack 时刻」并入留下的新行 (见
    ``CHAIN_STARTED_KEY``) —— 留最新一条的降噪语义不变, 但 24h escalation
    仍能看到该组已连续未 ack 多久。
    幂等: 扫完再跑一遍 → supreseded=0 / warn_ageout=0。
    """
    supreseded = 0
    rows = conn.execute(
        "SELECT id, metric, level, detail, fired_at FROM observability_alerts "
        "WHERE COALESCE(acked, 0) = 0 ORDER BY fired_at DESC, id DESC"
    ).fetchall()
    # group → 留下的行 {id, detail, fired_at, dirty}
    kept: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for row in rows:
        group = (str(row["metric"]), str(row["level"]), _dedupe_key_of(row["detail"]))
        if group not in kept:
            kept[group] = {
                "id": int(row["id"]),
                "detail": _detail_of(row["detail"]),
                "fired_at": row["fired_at"],
                "dirty": False,
            }
            continue
        if str(row["level"]) == "critical":
            if _merge_chain(kept[group]["detail"], _detail_of(row["detail"]), row["fired_at"]):
                kept[group]["dirty"] = True
        conn.execute(
            "UPDATE observability_alerts SET acked = 1, acked_at = ?, acked_by = ? "
            "WHERE id = ?",
            (now_iso, ACKED_BY_SUPERSEDED, row["id"]),
        )
        supreseded += 1
    for entry in kept.values():
        if entry["dirty"]:
            conn.execute(
                "UPDATE observability_alerts SET detail = ? WHERE id = ?",
                (json.dumps(entry["detail"], ensure_ascii=False), entry["id"]),
            )
    warn_acked = ack_stale_warn(conn, now_iso=now_iso, cutoff_iso=warn_cutoff_iso)
    return {"superseded": supreseded, "warn_ageout": warn_acked}


def _fire_alert_row(
    *,
    metric: str,
    level: str,
    value: float,
    detail: dict[str, Any] | None,
    threshold: float,
    window_minutes: int,
    cooldown_minutes: int,
    dedupe_key: str | None,
    now: datetime,
) -> int | None:
    """D-3: ``observability_alerts`` 同步 sqlite 段 (cooldown 判定 + INSERT)。

    从 ``fire_alert`` 体内提出, 由 async 侧经 ``asyncio.to_thread`` 调用,
    避免阻塞事件循环。语义与原内联实现一致: 被 cooldown 抑制返回 None,
    否则返回新行 id。
    """
    from backend.repository.db import get_connection

    conn = get_connection()
    existing = conn.execute(
        "SELECT id, detail, cooldown_until FROM observability_alerts "
        "WHERE metric = ? AND level = ? AND acked = 0 "
        "ORDER BY fired_at DESC LIMIT 1",
        (metric, level),
    ).fetchone()
    suppressed = bool(
        existing and existing["cooldown_until"] > now.isoformat()
    )
    if suppressed and dedupe_key is not None:
        # 同 (metric, level) 但**不同** dedupe_key → 不抑制 (各自可见)。
        try:
            prev = json.loads(existing["detail"] or "{}")
        except (TypeError, ValueError):
            prev = {}
        suppressed = prev.get("_dedupe_key") == dedupe_key
    if suppressed:
        return None
    # 规则①: 同作用域旧未 ack 告警顶替 (新事实取代旧事实, 不删行)。
    # critical 顶替时把链起点 / 升级戳带到新行 (Item 27: 高频重发不得遮蔽
    # 24h escalation)。
    carry: dict[str, Any] = {}
    try:
        _, carry = _supersede_scope(
            conn, metric=metric, level=level, now_iso=now.isoformat(),
            dedupe_key=dedupe_key,
        )
    except Exception as e:
        _log.warning(f"supersede alerts failed ({metric}/{level}): {e}")
    payload = dict(detail or {})
    if dedupe_key is not None:
        payload["_dedupe_key"] = dedupe_key
    if level == "critical":
        payload.update(carry)
    conn.execute(
        "INSERT INTO observability_alerts "
        "(level, metric, value, threshold, window_minutes, detail, "
        "fired_at, cooldown_until, acked) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
        (
            level, metric, value, threshold,
            window_minutes, json.dumps(payload, ensure_ascii=False),
            now.isoformat(),
            (now + timedelta(minutes=cooldown_minutes)).isoformat(),
        ),
    )
    return conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]


async def fire_alert(
    *,
    metric: str,
    level: str,
    value: float = 0.0,
    detail: dict[str, Any] | None = None,
    source: str = "observability",
    threshold: float = 0.0,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
    cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES,
    dedupe_key: str | None = None,
) -> int | None:
    """发射一条告警 → 返回 observability_alerts 行 id (被 cooldown 抑制则 None)。

    ``dedupe_key``: 去重维度 (默认 None = 保持 v0.7 语义: 同 (metric, level)
    在 cooldown 窗口内只发一条)。给定时, 抑制判定额外要求 **同 dedupe_key**
    —— 即「同一事件源内的重复合并, 不同事件源各自可见」。

    为何需要: 执行体越界若沿用全局 cooldown, 一个窗口内多个不同 run 的
    真实越界会被吞掉 (演练④ 实测: 6 次越界只落 1 条告警) —— 违反「失败必
    可见」。执行体传 ``dedupe_key=run_id``, 既防同一 run 重复刷屏, 又不吞
    跨 run 的真实越界。

    任何内部失败只 log — 告警链路不抛 (主链不被告警拖垮)。
    """
    now = datetime.now(timezone.utc)
    alert_id: int | None = None
    try:
        # D-3: async 内同步 sqlite → to_thread
        alert_id = await asyncio.to_thread(
            _fire_alert_row,
            metric=metric,
            level=level,
            value=value,
            detail=detail,
            threshold=threshold,
            window_minutes=window_minutes,
            cooldown_minutes=cooldown_minutes,
            dedupe_key=dedupe_key,
            now=now,
        )
    except Exception as e:
        _log.error(f"{metric} alert write failed: {e}")

    if alert_id is None:
        return None

    try:
        from backend.core.events import publish_event

        await publish_event("observability.breach", {
            "alert_id": alert_id,
            "level": level,
            "metric": metric,
            "value": value,
            "threshold": threshold,
        })
    except Exception as e:
        _log.debug(f"publish_event {metric} failed: {e}")

    try:
        from backend.services.alert_channels import AlertPayload
        from backend.services.alert_dispatcher import dispatch

        await dispatch(
            AlertPayload(
                metric=metric,
                level=level,
                value=value,
                threshold=threshold,
                window_minutes=window_minutes,
                detail=detail or {},
                fired_at=now.isoformat(),
                source=source,
            ),
            alert_id=alert_id,
        )
    except Exception as e:
        _log.debug(f"dispatch {metric} failed: {e}")

    return alert_id


def fire_alert_sync(
    *,
    metric: str,
    level: str,
    value: float = 0.0,
    detail: dict[str, Any] | None = None,
    source: str = "observability",
    threshold: float = 0.0,
    window_minutes: int = DEFAULT_WINDOW_MINUTES,
    cooldown_minutes: int = DEFAULT_COOLDOWN_MINUTES,
    dedupe_key: str | None = None,
) -> int | None:
    """同步上下文的发射入口 (执行体 runner 在工作线程里调用)。

    已在事件循环中 → 建 task (不阻塞调用方); 无事件循环 → ``asyncio.run``。
    与 ``backend/services/alert_service.py`` 的同步→异步桥接同款。
    """
    kwargs = dict(
        metric=metric,
        level=level,
        value=value,
        detail=detail,
        source=source,
        threshold=threshold,
        window_minutes=window_minutes,
        cooldown_minutes=cooldown_minutes,
        dedupe_key=dedupe_key,
    )
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        loop.create_task(fire_alert(**kwargs))
        return None
    return asyncio.run(fire_alert(**kwargs))


__all__ = [
    "ACKED_BY_SUPERSEDED",
    "ACKED_BY_WARN_AGE_OUT",
    "CHAIN_STARTED_KEY",
    "WARN_ACK_AGE_DAYS",
    "ack_stale_warn",
    "apply_ack_rules_sweep",
    "fire_alert",
    "fire_alert_sync",
    "supsede_stale_unacked",
]
