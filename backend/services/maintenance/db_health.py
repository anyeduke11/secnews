"""DB size / health / schema probe / stats (split from maintenance_service)."""

from __future__ import annotations

import logging
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from backend.repository.db import get_connection

log = logging.getLogger("hotspot.maintenance")


# ---------------------------------------------------------------------------
# DB size / health
# ---------------------------------------------------------------------------

def db_health() -> dict:
    """Return DB file size, page count, and journal mode."""
    conn = get_connection()
    try:
        page_count = conn.execute("PRAGMA page_count").fetchone()[0]
        page_size = conn.execute("PRAGMA page_size").fetchone()[0]
        freelist_count = conn.execute("PRAGMA freelist_count").fetchone()[0]
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    except Exception as e:
        log.warning(f"db_health pragma failed: {e}")
        page_count = page_size = freelist_count = 0
        journal_mode = "unknown"

    db_path = Path(os.environ.get("HOTSPOT_DB_PATH", "backend/hotspot.db"))
    size_bytes = db_path.stat().st_size if db_path.exists() else 0

    return {
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / 1024 / 1024, 2),
        "page_count": page_count,
        "page_size": page_size,
        "freelist_pages": freelist_count,
        "fragmentation_pct": round(freelist_count / max(page_count, 1) * 100, 1),
        "journal_mode": journal_mode,
        "db_path": str(db_path),
    }


def run_vacuum() -> dict:
    """VACUUM + reindex + analyze. Returns timing stats."""
    conn = get_connection()
    start = time.time()

    conn.execute("VACUUM")
    vac_time = time.time() - start

    start2 = time.time()
    conn.execute("REINDEX")
    reindex_time = time.time() - start2

    start3 = time.time()
    conn.execute("ANALYZE")
    analyze_time = time.time() - start3

    health = db_health()
    return {
        "status": "ok",
        "vacuum_seconds": round(vac_time, 3),
        "reindex_seconds": round(reindex_time, 3),
        "analyze_seconds": round(analyze_time, 3),
        "total_seconds": round(vac_time + reindex_time + analyze_time, 3),
        "health": health,
    }


def _quote_ident(name: str) -> str:
    """Quote a SQLite identifier received from sqlite_master/PRAGMA metadata."""
    return '"' + name.replace('"', '""') + '"'


def _fts5_tables(conn: sqlite3.Connection, schema: str) -> list[str]:
    """List real FTS5 virtual tables in one schema."""
    rows = conn.execute(
        f"SELECT name FROM {_quote_ident(schema)}.sqlite_master "
        "WHERE type='table' AND upper(sql) LIKE '%USING FTS5%' ORDER BY name"
    ).fetchall()
    return [str(r[0]) for r in rows]


def _is_fts5_probe_error(message: str, fts_tables: list[str]) -> bool:
    """Identify SQLite 3.54 xIntegrity noise already covered by native FTS5 checks."""
    if not message.startswith("fts5:"):
        return False
    return any(f'from table "{table}"' in message for table in fts_tables)


def probe_schema(conn: sqlite3.Connection, schema: str, mode: str = "quick") -> dict:
    """Probe one schema without PRAGMA integrity_check false positives.

    SQLite 3.54 xIntegrity may report transient ``fts5: corruption found
    reading blob`` from both integrity_check and quick_check while another
    connection writes a contentless FTS5 table. The same database passes
    FTS5's native ``integrity-check`` immediately. Full mode therefore runs
    quick_check, filters only FTS5-table xIntegrity messages, and validates
    every FTS5 table with its native command. Non-FTS errors remain fatal.
    Schemas without FTS5 keep full integrity_check.
    """
    if mode not in ("quick", "full"):
        raise ValueError(f"invalid mode: {mode}")

    entry: dict = {
        "schema": schema,
        "user_indexes": 0,
        "auto_indexes": 0,
        "tables_with_indexes": 0,
        "stat1_covered": 0,
        "check": "error",
        "check_method": "pending",
        "check_errors": [],
        "ignored_fts_probe_errors": [],
        "check_ms": 0,
        "fts_tables": [],
        "fts_checks": [],
    }
    t0 = time.perf_counter()
    try:
        qschema = _quote_ident(schema)
        entry["user_indexes"] = conn.execute(
            f"SELECT COUNT(*) FROM {qschema}.sqlite_master "
            "WHERE type='index' AND name NOT LIKE 'sqlite_auto%'"
        ).fetchone()[0]
        entry["auto_indexes"] = conn.execute(
            f"SELECT COUNT(*) FROM {qschema}.sqlite_master "
            "WHERE type='index' AND name LIKE 'sqlite_auto%'"
        ).fetchone()[0]
        entry["tables_with_indexes"] = conn.execute(
            f"SELECT COUNT(DISTINCT tbl_name) FROM {qschema}.sqlite_master "
            "WHERE type='index' AND tbl_name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        try:
            entry["stat1_covered"] = conn.execute(
                f"SELECT COUNT(DISTINCT tbl) FROM {qschema}.sqlite_stat1 "
                f"WHERE tbl IN (SELECT DISTINCT tbl_name FROM {qschema}.sqlite_master "
                "WHERE type='index' AND tbl_name NOT LIKE 'sqlite_%')"
            ).fetchone()[0]
        except sqlite3.Error:
            entry["stat1_covered"] = 0

        fts_tables = _fts5_tables(conn, schema) if mode == "full" else []
        entry["fts_tables"] = fts_tables
        if mode == "full" and fts_tables:
            # Avoid SQLite 3.54 xIntegrity false positives under concurrent
            # FTS5 writes. quick_check covers B-tree pages; native checks the
            # FTS5 index itself using the same command as offline maintenance.
            rows = conn.execute(f"PRAGMA {qschema}.quick_check").fetchall()
            entry["check_method"] = "quick_check+fts5_native"
            for table in fts_tables:
                qtable = _quote_ident(table)
                try:
                    conn.execute(
                        f"INSERT INTO {qschema}.{qtable}({qtable}) "
                        "VALUES('integrity-check')"
                    )
                    entry["fts_checks"].append({"table": table, "ok": True, "error": None})
                except Exception as e:
                    entry["fts_checks"].append({
                        "table": table,
                        "ok": False,
                        "error": f"{type(e).__name__}: {e}",
                    })
        else:
            pragma = "integrity_check(100)" if mode == "full" else "quick_check"
            rows = conn.execute(f"PRAGMA {qschema}.{pragma}").fetchall()
            entry["check_method"] = "integrity_check" if mode == "full" else "quick_check"

        msgs = [str(r[0]) for r in rows]
        raw_errors = [] if len(msgs) == 1 and msgs[0] == "ok" else msgs
        if mode == "full" and fts_tables:
            # SQLite 3.54 quick_check may also invoke FTS5 xIntegrity and emit
            # the same transient blob error. Native checks below are the
            # authoritative FTS5 validation, so filter only those messages.
            entry["ignored_fts_probe_errors"] = [
                msg for msg in raw_errors if _is_fts5_probe_error(msg, fts_tables)
            ]
            errors = [
                msg for msg in raw_errors
                if not _is_fts5_probe_error(msg, fts_tables)
            ]
        else:
            errors = raw_errors
        errors += [
            f"{item['table']}: {item['error']}"
            for item in entry["fts_checks"] if not item["ok"]
        ]
        entry["check"] = "ok" if not errors else f"{len(errors)} issues"
        entry["check_errors"] = errors[:10]
    except Exception as e:
        entry["check"] = f"probe_failed: {type(e).__name__}: {e}"
        entry["check_errors"] = [entry["check"]]
    finally:
        entry["check_ms"] = int((time.perf_counter() - t0) * 1000)
    return entry


def index_health(mode: str = "quick") -> dict:
    """索引健康探测 (DEV-0320): 逐 schema 如实返回可证实的索引状态。

    ``full`` 对含 FTS5 的 schema 使用 ``quick_check + FTS5 native
    integrity-check``，规避 SQLite 3.54 xIntegrity 在并发写时的瞬时误报；
    无 FTS5 的 schema 仍执行完整 ``integrity_check``。所有失败均 fail-loud。
    """
    if mode not in ("quick", "full"):
        raise ValueError(f"invalid mode: {mode}")

    conn = get_connection()
    schemas: list[dict] = []
    for row in conn.execute("PRAGMA database_list").fetchall():
        schema, file_path = row[1], row[2]
        if schema == "temp":
            continue
        entry = probe_schema(conn, schema, mode)
        entry["file"] = Path(file_path).name if file_path else ""
        schemas.append(entry)

    return {
        "mode": mode,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "schemas": schemas,
        "totals": {
            "user_indexes": sum(s["user_indexes"] for s in schemas),
            "auto_indexes": sum(s["auto_indexes"] for s in schemas),
            "schemas_ok": sum(1 for s in schemas if s["check"] == "ok"),
            "schemas_total": len(schemas),
        },
    }


# ---------------------------------------------------------------------------
# knowledge items orphan detection
# ---------------------------------------------------------------------------

def detect_orphan_items() -> dict:
    """Find orphaned knowledge items (no concepts, no domain classification)."""
    from backend.repository.knowledge_repo import knowledge_repo

    items = knowledge_repo.list_items(limit=10000)
    no_domain = [i for i in items if not i.domain]
    no_concepts = [i for i in items if not i.concepts]

    return {
        "total_items": len(items),
        "no_domain": len(no_domain),
        "no_concepts": len(no_concepts),
        "orphan_items": len(no_domain) + len(no_concepts),  # may overlap
    }


# ---------------------------------------------------------------------------
# Detailed table statistics
# ---------------------------------------------------------------------------

def table_stats() -> list[dict]:
    """Return per-table row count, column count, and estimated size contribution."""
    conn = get_connection()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    results = []
    for (t,) in tables:
        if t.startswith("sqlite_") or any(
            t.endswith(sfx) for sfx in ("_fts", "_fts_data", "_fts_idx", "_fts_content", "_fts_docsize", "_fts_config")
        ):
            continue
        cols = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
        row_count = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        est_size = row_count * len(cols) * 32  # rough estimate in bytes
        results.append({
            "table": t,
            "rows": row_count,
            "columns": len(cols),
            "estimated_mb": round(est_size / 1024 / 1024, 3),
        })
    return results
