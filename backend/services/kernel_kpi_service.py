"""D7 / W-6 (v0.9.0 R2): 工作台 KPI 三内核 — 与 drill_v3.py / run_receipt_stats 同源可复跑。

口径（PRD §1.2 三内核 / 审计 W-6 / D-04）:
- **K1 知识转化率**: 近 N 日 `v1_knowledge.created_at` 增量 ÷ `hotspots` 增量
  （主口径 D-04：`published_at >= since AND COALESCE(quality_score, 0) >= 60`；
  同时返回 `intel_rows_ingested` = `ingested_at >= since` 旧口径对照，仅作对照不参与主值）；
  附**溯源率**（intel 来源知识的 `evidence_refs_json` 可解析且 `material_id` 均存在于 `v1_materials`，
  = drill 的 `traceability` 口径）。
- **K2 回执率**: 直接复用 `kpi_service.run_receipt_stats(N)`
  （auto_run_7d / receipt_rate / queued_over_24h — 与退出条件同源）。
- **K3 boost_applied**: `job_runs` 中 `job_type=advice_auto_tick` 的 `meta_json`
  （V1 起随 `instrument_job` 落库）；取窗口内最近一次与累计值。

只读：全部 SELECT，不写表、不缓存。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.repository.db import get_connection

DEFAULT_DAYS = 7


def _since(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=int(days))).isoformat()


def _evidence_material_ids(raw: str | None) -> list[str]:
    """与 drill_v3.py::_evidence_material_ids 同口径。"""
    try:
        refs = json.loads(raw or "[]")
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(refs, list):
        return []
    return [r.get("material_id") for r in refs if isinstance(r, dict) and r.get("material_id")]


def k1_conversion(days: int = DEFAULT_DAYS) -> dict[str, Any]:
    """K1 转化率 + 溯源率（D-04 主口径 published_at + quality_score>=60；drill_v3.py 溯源同源）。"""
    since = _since(days)
    conn = get_connection()
    published_7d = int(conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE published_at >= ? AND COALESCE(quality_score, 0) >= 60",
        (since,),
    ).fetchone()[0])
    ingested_7d = int(conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?", (since,)
    ).fetchone()[0])
    new_7d = int(conn.execute(
        "SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ?", (since,)
    ).fetchone()[0])

    rows = conn.execute(
        "SELECT evidence_refs_json FROM v1_knowledge WHERE source_intel_id IS NOT NULL"
    ).fetchall()
    known = {r[0] for r in conn.execute("SELECT id FROM v1_materials")}
    traced = 0
    for row in rows:
        ids = _evidence_material_ids(row[0])
        if ids and all(m in known for m in ids):
            traced += 1
    n_intel = len(rows)
    return {
        "value": round(new_7d / published_7d, 4) if published_7d else None,
        "numerator": new_7d,
        "denominator": published_7d,
        "intel_rows_published": published_7d,
        "intel_rows_ingested": ingested_7d,
        "trace_rate": round(traced / n_intel, 4) if n_intel else None,
        "traced": traced,
        "intel_rows": n_intel,
        "source": (
            "D-04: hotspots.published_at(quality_score>=60) / v1_knowledge.created_at; "
            "intel_rows_ingested = ingested_at 旧口径对照; traceability 同 scripts/drill_v3.py"
        ),
    }


def k2_receipt(days: int = DEFAULT_DAYS) -> dict[str, Any]:
    """K2 回执率（复用 K2 三件套取证，避免第二套口径）。"""
    from backend.services.kpi_service import run_receipt_stats

    return {**run_receipt_stats(days), "source": "kpi_service.run_receipt_stats"}


def k3_boost(days: int = DEFAULT_DAYS) -> dict[str, Any]:
    """K3 boost_applied（advice_auto_tick 的 job_runs.meta_json 痕迹）。"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT started_at, meta_json FROM job_runs "
        "WHERE job_type = 'advice_auto_tick' AND status = 'ok' AND started_at >= ? "
        "ORDER BY started_at DESC",
        (_since(days),),
    ).fetchall()
    applied: list[int] = []
    for row in rows:
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except (TypeError, ValueError):
            continue
        if isinstance(meta, dict) and isinstance(meta.get("boost_applied"), (int, float)):
            applied.append(int(meta["boost_applied"]))
    return {
        "latest_boost_applied": applied[0] if applied else None,
        "sum_boost_applied": sum(applied),
        "runs_with_meta": len(applied),
        "last_run_at": rows[0]["started_at"] if rows else None,
        "source": "job_runs.meta_json (job_type=advice_auto_tick)",
    }


def kernel_kpis(days: int = DEFAULT_DAYS) -> dict[str, Any]:
    """三内核窗口汇总（挂入既有 /api/v1/workbench/kpi 响应, 不新增端点 — CR-1）。"""
    days = max(1, min(int(days), 90))
    return {
        "window_days": days,
        "k1": k1_conversion(days),
        "k2": k2_receipt(days),
        "k3": k3_boost(days),
    }


__all__ = ["k1_conversion", "k2_receipt", "k3_boost", "kernel_kpis"]
