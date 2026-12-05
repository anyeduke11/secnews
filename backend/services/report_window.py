"""Shared report window query: full statistics plus a bounded article sample."""
from __future__ import annotations

import sqlite3
from typing import Any

from backend.repository.db import get_connection

_SELECT_COLUMNS = (
    "id, title, summary, source, url, category, published_at, ingested_at, "
    "score, quality_score"
)


def _row_dict(row: sqlite3.Row | tuple) -> dict[str, Any]:
    return {
        "id": row[0],
        "title": row[1],
        "summary": row[2] or "",
        "source": row[3],
        "url": row[4],
        "category": row[5],
        "published_at": row[6],
        "ingested_at": row[7],
        "score": row[8] or 0,
        "quality_score": row[9] or 0,
    }


def load_report_window(
    start_iso: str,
    end_iso: str,
    sample_limit: int,
) -> dict[str, Any]:
    """Load full counts and a Top-N sample for one report window.

    ``total`` and category/source/day counts always cover the full window;
    ``items`` is only the bounded sample used for titles and article cards.
    """
    if sample_limit <= 0:
        raise ValueError("sample_limit must be positive")

    conn = get_connection()
    where = "ingested_at >= ? AND ingested_at < ? AND is_fallback = 0"
    params = (start_iso, end_iso)
    total = conn.execute(
        f"SELECT COUNT(*) FROM hotspots WHERE {where}", params
    ).fetchone()[0]
    category_rows = conn.execute(
        f"SELECT category, COUNT(*) FROM hotspots WHERE {where} "
        "GROUP BY category ORDER BY COUNT(*) DESC, category",
        params,
    ).fetchall()
    category_source_rows = conn.execute(
        f"SELECT category, COUNT(DISTINCT source) FROM hotspots WHERE {where} "
        "GROUP BY category",
        params,
    ).fetchall()
    source_count = conn.execute(
        f"SELECT COUNT(DISTINCT source) FROM hotspots WHERE {where}", params
    ).fetchone()[0]
    day_count = conn.execute(
        f"SELECT COUNT(DISTINCT substr(ingested_at, 1, 10)) "
        f"FROM hotspots WHERE {where}",
        params,
    ).fetchone()[0]
    rows = conn.execute(
        f"SELECT {_SELECT_COLUMNS} FROM hotspots WHERE {where} "
        "ORDER BY COALESCE(quality_score, score, 0) DESC, ingested_at DESC "
        "LIMIT ?",
        (*params, sample_limit),
    ).fetchall()

    return {
        "total": int(total),
        "sample_size": len(rows),
        "truncated": int(total) > len(rows),
        "category_counts": {str(r[0]): int(r[1]) for r in category_rows},
        "category_source_counts": {
            str(r[0]): int(r[1]) for r in category_source_rows
        },
        "source_count": int(source_count),
        "daily_reports": int(day_count),
        "items": [_row_dict(r) for r in rows],
    }


__all__ = ["load_report_window"]
