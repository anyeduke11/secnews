"""Report overview statistics must be full-window counts, not sample sizes."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.repository import db
from backend.services.daily_report_overview_service import generate_daily_overview
from backend.services.monthly_report_service import generate_monthly_overview
from backend.services.report_window import load_report_window
from backend.services.weekly_report_overview_service import generate_weekly_overview


def _seed(rows: int = 501) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.executemany(
        "INSERT INTO hotspots (id, title, summary, source, url, category, "
        "published_at, fetched_at, ingested_at, is_fallback, quality_score) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
        [
            (
                f"report-{i}",
                f"Report item {i}",
                f"Summary {i}",
                f"source-{i % 7}",
                f"https://example.com/{i}",
                ("ai", "security", "tech", "paper")[i % 4],
                now,
                now,
                now,
                100 - (i % 20),
            )
            for i in range(rows)
        ],
    )
    conn.commit()


def test_report_window_separates_full_counts_from_sample(temp_db):
    _seed()
    now = datetime.now(timezone.utc)
    window = load_report_window(
        (now - timedelta(seconds=1)).isoformat(),
        (now + timedelta(seconds=1)).isoformat(),
        sample_limit=2,
    )

    assert window["total"] == 501
    assert window["sample_size"] == 2
    assert window["truncated"] is True
    assert sum(window["category_counts"].values()) == 501
    assert window["source_count"] == 7
    assert window["daily_reports"] == 1


def test_daily_overview_uses_full_total_and_bounded_sample(temp_db):
    _seed()
    result = generate_daily_overview()

    assert result["total"] == 501
    assert result["sample_size"] == 200
    assert result["truncated"] is True
    assert result["stats"]["events"] == 501
    assert result["stats"]["selected"] == 200
    assert result["stats"]["reading_time"] == round(501 * 0.5)
    assert sum(result["category_counts"].values()) == 501
    assert result["timezone"] == "Asia/Shanghai"


def test_weekly_overview_uses_full_total_and_bounded_sample(temp_db):
    _seed()
    now = datetime.now(timezone.utc)
    monday = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
    result = generate_weekly_overview(monday)

    assert result["total"] == 501
    assert result["sample_size"] == 300
    assert result["truncated"] is True
    assert result["stats"]["events"] == 501
    assert result["stats"]["selected"] == 300
    assert result["stats"]["reading_time"] == round(501 * 0.5)
    assert sum(result["category_counts"].values()) == 501
    assert result["timezone"] == "UTC"


def test_monthly_overview_uses_full_total_and_bounded_sample(temp_db):
    _seed()
    result = generate_monthly_overview(0)

    assert result["total"] == 501
    assert result["sample_size"] == 500
    assert result["truncated"] is True
    assert result["stats"]["events"] == 501
    assert result["stats"]["selected"] == 500
    assert result["stats"]["reading_time"] == round(501 * 0.5)
    assert sum(result["category_counts"].values()) == 501
    assert result["timezone"] == "UTC"


def test_empty_report_window_is_not_truncated(temp_db):
    result = generate_daily_overview()

    assert result["total"] == 0
    assert result["sample_size"] == 0
    assert result["truncated"] is False
    assert result["stats"]["events"] == 0
    assert result["stats"]["selected"] == 0
