"""Duplicate detection & cleanup + dirty-data report (split from maintenance_service)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from backend.repository.db import get_connection, knowledge_items_table

from .retention import _qcl_retention_days

log = logging.getLogger("hotspot.maintenance")


# ---------------------------------------------------------------------------
# Duplicate detection & cleanup
# ---------------------------------------------------------------------------

def detect_duplicate_hotspots() -> list[dict]:
    """Find duplicate hotspots by URL (same URL, multiple IDs)."""
    conn = get_connection()
    results = []
    rows = conn.execute(
        "SELECT url, COUNT(*) as cnt, GROUP_CONCAT(id) as ids "
        "FROM hotspots WHERE url != '' GROUP BY url HAVING cnt > 1 "
        "ORDER BY cnt DESC LIMIT 50"
    ).fetchall()
    for url, cnt, ids in rows:
        results.append({
            "url": url,
            "count": cnt,
            "ids": ids.split(","),
        })
    return results


def detect_duplicate_knowledge_items() -> list[dict]:
    """Find duplicate knowledge items by title."""
    conn = get_connection()
    ki = knowledge_items_table()
    results = []
    rows = conn.execute(
        f"SELECT title, COUNT(*) as cnt, GROUP_CONCAT(id) as ids "
        f"FROM {ki} WHERE title != '' GROUP BY title HAVING cnt > 1 "
        "ORDER BY cnt DESC LIMIT 50"
    ).fetchall()
    for title, cnt, ids in rows:
        results.append({
            "title": title,
            "count": cnt,
            "ids": ids.split(","),
        })
    return results


def cleanup_duplicate_hotspots(dry_run: bool = True) -> dict:
    """Deduplicate hotspots to reduce storage (v4.4 增强: 保最高质量).

    - 分组键: ``canonicalize_url``（移除 www. / 丢弃 query / 去尾部斜杠），
      比旧实现「URL 全字面相等」覆盖更多真实重复。
    - 保留: 组内 ``quality_score`` 最高者；同分取 ``ROWID`` 最新（晚入库）。
      —— 从旧「保最早插入」改为「保最高质量」。
    - 纯内存分组后批量 DELETE，不引入新表。

    注意: 纯 SQL GROUP BY canonical 需 count 无法直接复用现有表达式，
    因此在 Python 侧按 canonical 分组（规模 ~3300 行, 无性能顾虑）。
    """
    from backend.quality.url_canonicalize import canonicalize_url

    conn = get_connection()
    results: dict[str, int] = {}

    # 读全量 id/title/url/quality/rowid（分组在内存做）
    rows = conn.execute(
        "SELECT id, url, quality_score, ROWID as _row FROM hotspots WHERE url != ''"
    ).fetchall()

    # 按 canonical url 分组
    groups: dict[str, list[tuple[str, int, int]]] = {}  # canon -> [(id, q, rowid)]
    for row in rows:
        _id, url, q, rid = row[0], row[1], row[2] or 0, row[3]
        try:
            canon = canonicalize_url(str(url))
        except Exception:
            canon = str(url)
        groups.setdefault(canon, []).append((_id, q, rid))

    to_delete = 0
    for canon, members in groups.items():
        if len(members) <= 1:
            continue
        # 保: quality_score 最高; 同分取 ROWID 最新(large)
        members_sorted = sorted(members, key=lambda m: (m[1], m[2]))
        keep_id = members_sorted[-1][0]
        delete_ids = [m[0] for m in members_sorted[:-1]]
        if not dry_run and delete_ids:
            placeholders = ",".join("?" for _ in delete_ids)
            conn.execute(
                f"DELETE FROM hotspots WHERE id IN ({placeholders})",
                delete_ids,
            )
            log.info(
                f"dedup hotspots: kept q{members_sorted[-1][1]} {keep_id[:36]}, "
                f"deleted {len(delete_ids)} for canon={canon[:60]}"
            )
        to_delete += len(delete_ids)

    results["hotspots"] = to_delete

    # Recalculate tags after dedup
    if not dry_run and to_delete > 0:
        try:
            conn.execute("DELETE FROM hotspot_tags WHERE hotspot_id NOT IN (SELECT id FROM hotspots)")
        except Exception:  # noqa: S110  # 残留 tag 清理失败不阻塞去重主流程, 下次维护重试
            pass

    return {
        "dry_run": dry_run,
        "deleted": results,
        "total_deleted": to_delete,
    }


def cleanup_duplicate_knowledge_items(dry_run: bool = True) -> dict:
    """Deduplicate knowledge items by keeping the earliest-inserted row per title.

    Deletes all but the first (lowest rowid) entry for each duplicate title.
    """
    conn = get_connection()
    ki = knowledge_items_table()
    results: dict[str, int] = {}

    dupes = conn.execute(
        f"SELECT title, COUNT(*) as cnt FROM {ki} "
        "WHERE title != '' GROUP BY title HAVING cnt > 1"
    ).fetchall()

    to_delete = 0
    for title, _cnt in dupes:
        ids = [
            r[0] for r in conn.execute(
                f"SELECT id FROM {ki} WHERE title = ? ORDER BY ROWID ASC",
                (title,),
            ).fetchall()
        ]
        if len(ids) > 1:
            delete_ids = ids[1:]
            if not dry_run:
                placeholders = ",".join("?" for _ in delete_ids)
                conn.execute(
                    f"DELETE FROM {ki} WHERE id IN ({placeholders})",
                    delete_ids,
                )
                log.info(f"dedup knowledge_items: kept {ids[0]}, deleted {len(delete_ids)} for title {title[:60]}")
            to_delete += len(delete_ids)

    results["knowledge_items"] = to_delete
    return {
        "dry_run": dry_run,
        "deleted": results,
        "total_deleted": to_delete,
    }


# ---------------------------------------------------------------------------
# Comprehensive dirty-data report
# ---------------------------------------------------------------------------

def dirty_data_report() -> dict:
    """Generate a comprehensive report of all detected dirty / invalid data."""
    conn = get_connection()
    qcl = "quality_check_logs"
    ki = knowledge_items_table()
    ri = "raw_items"

    # quality_check_logs — DEV-0322: 口径从台账 retention 动态读取
    # (旧 SQL 硬编码 '-7 days' 且 datetime('now') 空格格式与 T 格式存储
    # 存在字符序偏差); 现在与 archive_quality_logs 同一 isoformat cutoff,
    # "可清理行"与"点清理真实归档量"恒等
    qcl_retention = _qcl_retention_days()
    qcl_cutoff = (datetime.now(timezone.utc)
                  - timedelta(days=qcl_retention)).isoformat()
    qcl_total = conn.execute(f"SELECT COUNT(*) FROM {qcl}").fetchone()[0]
    qcl_old = conn.execute(
        f"SELECT COUNT(*) FROM {qcl} WHERE checked_at < ?", (qcl_cutoff,)
    ).fetchone()[0]

    # Duplicate hotspots
    dup_hotspots = len(conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE url != '' "
        "GROUP BY url HAVING COUNT(*) > 1"
    ).fetchall())

    # Duplicate knowledge items
    dup_ki = len(conn.execute(
        f"SELECT COUNT(*) FROM {ki} WHERE title != '' "
        "GROUP BY title HAVING COUNT(*) > 1"
    ).fetchall())

    # Orphaned raw_items
    orphan_raw = conn.execute(
        f"SELECT COUNT(*) FROM {ri} WHERE item_id NOT IN (SELECT id FROM hotspots)"
    ).fetchone()[0]

    # Invalid URLs in hotspots
    invalid_urls = conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE url LIKE 'javascript:%' OR url = ''"
    ).fetchone()[0]

    return {
        "quality_check_logs": {
            "total": qcl_total,
            # DEV-0322: 口径 = 台账 retention (21d=3档), 与归档执行同源
            "older_than_retention": qcl_old,
            "retention_days": qcl_retention,
        },
        "duplicate_hotspots": dup_hotspots,
        "duplicate_knowledge_items": dup_ki,
        "orphan_raw_items": orphan_raw,
        "invalid_urls": invalid_urls,
    }
