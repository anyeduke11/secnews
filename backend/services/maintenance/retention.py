"""History cleanup + quality_check_logs archive/tier logic (split from maintenance_service)."""

from __future__ import annotations

import logging

from backend.repository.db import get_connection

from .telemetry import load_telemetry_specs

log = logging.getLogger("hotspot.maintenance")

# 默认清理阈值
DEFAULT_HISTORY_DAYS = 90
# DEV-0322 三档模型: 保留窗口 = 3 档 × 档宽 7 天 (档宽唯一事实源 =
# retention.json qcl retention_days / 3; 本常数为无台账消费处的兜底)
DEFAULT_QUALITY_LOG_DAYS = 21
DEFAULT_QUALITY_LOG_TIERS = 3


# ---------------------------------------------------------------------------
# Data cleanup
# ---------------------------------------------------------------------------

def cleanup_history(
    days: int = DEFAULT_HISTORY_DAYS,
    dry_run: bool = True,
) -> dict:
    """Delete old records from legacy history tables.

    **表存在性 (2026-12-07 根因修复)**: 原实现对 ``sync_history`` /
    ``collection_history`` / ``hotspot_history`` / ``export_cache`` 一律
    ``except Exception: pass`` 静默吞没, 但其中三张表已在 migration 137
    (四域删除) 被 DROP、``export_cache`` 实为文件缓存 (``data/export_cache.html``)
    而非 DB 表 — 即本函数对全部目标表都查不到, 永远返回 ``total_rows=0`` 并让
    调用方误以为"清理成功"。这违反"失败显式可归因": 表不存在应**如实报告**,
    而真正的 DB 错误 (锁 / 约束 / SQL 损坏) 必须**抛出**, 不得吞没。

    现在按表存在性分流:
    - 表存在 → 正常 count/delete, 计入 ``deleted``
    - 表不存在 (``no such table``) → 记入 ``missing_tables`` (显式, 非静默)
    - 其他 DB 错误 → 原样抛出 (不再 ``except: pass``)

    Args:
        days: 保留最近 N 天的记录
        dry_run: True 只预览, False 实际删除

    Returns:
        {"dry_run": bool, "deleted": {表名: 行数},
         "missing_tables": [表名, ...], "retention_days": int, "cutoff": str}
    """
    import sqlite3
    from datetime import datetime, timedelta, timezone

    conn = get_connection()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    results: dict[str, int] = {}
    missing: list[str] = []

    def _cleanup_one(table: str, ts_col: str) -> None:
        """count + (可选) delete 单张表; 表不存在记 missing, 其他错误上抛。"""
        try:
            rows = conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {ts_col} < ?", (cutoff,)
            ).fetchone()[0]
            if rows > 0 and not dry_run:
                conn.execute(
                    f"DELETE FROM {table} WHERE {ts_col} < ?", (cutoff,)
                )
            if rows > 0:
                results[table] = rows
        except sqlite3.OperationalError as e:
            if "no such table" in str(e).lower():
                missing.append(table)  # 显式记录, 不再静默 pass
            else:
                raise  # 锁 / 约束 / SQL 损坏 → 可归因, 必须上抛

    # sync_history: finished_at 时间列 (migration 014 schema)
    _cleanup_one("sync_history", "finished_at")
    # collection_history / hotspot_history: ingested_at 时间列 (若存在)
    for table in ("collection_history", "hotspot_history"):
        _cleanup_one(table, "ingested_at")
    # export_cache 历史上被误当 DB 表清理; 实为文件缓存, 此处如实暴露其不存在
    _cleanup_one("export_cache", "cached_at")

    if missing:
        log.info(
            "cleanup_history: %d 张目标表不存在 (跳过, 非清理失败): %s",
            len(missing), ", ".join(missing),
        )

    return {
        "dry_run": dry_run,
        "deleted": results,
        "missing_tables": missing,
        "retention_days": days,
        "cutoff": cutoff,
        "total_rows": sum(results.values()),
    }


# ---------------------------------------------------------------------------
# quality_check_logs cleanup
# ---------------------------------------------------------------------------

def archive_quality_logs(
    days: int = DEFAULT_QUALITY_LOG_DAYS,
    dry_run: bool = True,
) -> dict:
    """将超过保留窗口的 quality_check_logs 归档到 archive 表。

    P0.1: 替代原直接 DELETE 策略。归档后数据可追溯 90 天,
    同时通过 incremental_vacuum 回收主表磁盘空间。

    Args:
        days: 主表保留天数 (默认 7 天)
        dry_run: True 只预览不实际移动

    Returns:
        dict with rows_to_archive, rows_archived, main_remaining, archive_total
    """
    from datetime import datetime, timedelta, timezone

    conn = get_connection()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 方案 A: 裸表名 (跟随迁移后的实际位置, 见 _cleanup_old_data 注释)
    qcl = "quality_check_logs"

    # 统计待归档行数
    to_archive = conn.execute(
        f"SELECT COUNT(*) FROM {qcl} WHERE checked_at < ?", (cutoff,)
    ).fetchone()[0]

    # 主表当前总行数
    main_total = conn.execute(f"SELECT COUNT(*) FROM {qcl}").fetchone()[0]

    if not dry_run and to_archive > 0:
        # 事务: 先归档再删除再回收空间
        conn.execute("BEGIN")
        try:
            conn.execute(
                "INSERT INTO quality_check_logs_archive "
                "(id, item_id, gate_name, passed, score_deduction, flags, "
                "reason, error_msg, checked_at, mode, archived_at) "
                "SELECT id, item_id, gate_name, passed, score_deduction, flags, "
                "reason, error_msg, checked_at, mode, ? "
                f"FROM {qcl} WHERE checked_at < ?",
                (now_iso, cutoff),
            )
            conn.execute(
                f"DELETE FROM {qcl} WHERE checked_at < ?", (cutoff,)
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

        # 回收主表空间 (incremental_vacuum 需要 auto_vacuum=1, 否则降级为 VACUUM)
        try:
            auto_vacuum = conn.execute("PRAGMA auto_vacuum").fetchone()[0]
            if auto_vacuum == 1:
                conn.execute("PRAGMA incremental_vacuum(500)")
                log.info("archive_quality_logs: incremental_vacuum done")
            else:
                log.info("archive_quality_logs: auto_vacuum off, skip space reclaim")
        except Exception as e:
            log.warning(f"archive_quality_logs: vacuum failed (non-fatal): {e}")

        log.info(
            f"archive_quality_logs: archived {to_archive} rows older than {cutoff}, "
            f"main remaining {main_total - to_archive}"
        )

    main_remaining = conn.execute(
        f"SELECT COUNT(*) FROM {qcl}"
    ).fetchone()[0]
    archive_total_after = conn.execute(
        "SELECT COUNT(*) FROM quality_check_logs_archive"
    ).fetchone()[0]

    return {
        "dry_run": dry_run,
        "retention_days": days,
        "cutoff": cutoff,
        "rows_to_archive": to_archive,
        "rows_archived": 0 if dry_run else to_archive,
        "main_remaining": main_remaining,
        "archive_total": archive_total_after,
    }


def _qcl_retention_days() -> int:
    """qcl 保留窗口唯一事实源 = retention.json 台账 (缺声明兜底常量)。"""
    try:
        for s in load_telemetry_specs():
            if s.get("table") == "quality_check_logs":
                rd = s.get("retention_days")
                if isinstance(rd, int) and rd >= 1:
                    return rd
    except Exception as e:
        log.warning(f"_qcl_retention_days: ledger read failed: {e}")
    return DEFAULT_QUALITY_LOG_DAYS


def quality_log_tiers(
    tier_days: int | None = None,
    tiers: int = DEFAULT_QUALITY_LOG_TIERS,
) -> dict:
    """DEV-0322 三档模型: quality_check_logs 按档宽分档统计行数与估算体积。

    口径与 ``archive_quality_logs`` 完全同源 (Python UTC isoformat cutoff,
    字符串前缀比较), 因此 ``bands`` 最后一档 (in_window=False) 的 rows
    **就是此刻点"清理"会归档掉的量** — 展示与执行不可能是两套数字。

    - tier_days 缺省读台账 (retention.json qcl retention_days / tiers)
    - 体积为估算: avg_row_bytes = (全表文本列 SUM(LENGTH) + 数值列按
      ~10B/行) / 总行数; 逐档 est_bytes = rows × avg_row_bytes
    """
    from datetime import datetime, timedelta, timezone

    conn = get_connection()
    retention = _qcl_retention_days()
    if tier_days is None:
        tier_days = max(1, retention // tiers)

    now = datetime.now(timezone.utc)
    qcl = "quality_check_logs"

    total_rows = conn.execute(f"SELECT COUNT(*) FROM {qcl}").fetchone()[0]
    text_bytes = conn.execute(
        f"SELECT COALESCE(SUM(LENGTH(COALESCE(item_id, '')) "
        f"+ LENGTH(COALESCE(gate_name, '')) + LENGTH(COALESCE(flags, '')) "
        f"+ LENGTH(COALESCE(reason, '')) + LENGTH(COALESCE(error_msg, '')) "
        f"+ LENGTH(COALESCE(checked_at, '')) + LENGTH(COALESCE(mode, ''))), 0) "
        f"FROM {qcl}"
    ).fetchone()[0]
    # id/passed/score_deduction 三个数值列粗估 10B/行 (est 口径, 文档化)
    avg_row_bytes = round((text_bytes + total_rows * 10) / total_rows) if total_rows else 0

    def _iso(dt):
        return dt.isoformat()

    bands: list[dict] = []
    for i in range(tiers):
        lo = _iso(now - timedelta(days=(i + 1) * tier_days))
        hi = _iso(now - timedelta(days=i * tier_days)) if i else None
        sql = f"SELECT COUNT(*) FROM {qcl} WHERE checked_at >= ?"
        args: list = [lo]
        if hi:
            sql += " AND checked_at < ?"
            args.append(hi)
        rows = conn.execute(sql, args).fetchone()[0]
        bands.append({
            "index": i + 1, "in_window": True,
            "from_days": (i + 1) * tier_days, "to_days": i * tier_days,
            "rows": rows, "est_bytes": rows * avg_row_bytes,
        })
    cutoff = _iso(now - timedelta(days=tier_days * tiers))
    out_rows = conn.execute(
        f"SELECT COUNT(*) FROM {qcl} WHERE checked_at < ?", (cutoff,)
    ).fetchone()[0]
    bands.append({
        "index": tiers + 1, "in_window": False,
        "from_days": None, "to_days": tier_days * tiers,
        "rows": out_rows, "est_bytes": out_rows * avg_row_bytes,
    })

    return {
        "tier_days": tier_days,
        "tiers": tiers,
        "window_days": tier_days * tiers,
        "ledger_retention_days": retention,
        "checked_at": now.isoformat(),
        "total_rows": total_rows,
        "avg_row_bytes": avg_row_bytes,
        "total_est_bytes": total_rows * avg_row_bytes,
        "bands": bands,
    }


def cleanup_quality_logs(
    days: int = DEFAULT_QUALITY_LOG_DAYS,
    dry_run: bool = True,
) -> dict:
    """清理 quality_check_logs (P0.1: 先归档再删除)。

    薄包装: 调用 archive_quality_logs, 保持 API 向后兼容。
    原 API 响应字段 (rows_to_delete 等) 保留, 新增 rows_archived。
    """
    result = archive_quality_logs(days=days, dry_run=dry_run)

    return {
        "dry_run": dry_run,
        "retention_days": days,
        "cutoff": result["cutoff"],
        "total_rows_before": result["main_remaining"] + result["rows_archived"],
        "rows_to_delete": result["rows_to_archive"],
        "rows_archived": result["rows_archived"],
        "rows_remaining_after": result["main_remaining"],
        "monthly_breakdown": {},  # P0.1: 不再需要月度明细 (归档表可查)
    }
