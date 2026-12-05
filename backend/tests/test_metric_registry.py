from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.config.metric_registry import METRICS, metric_window
from backend.repository import db
from backend.services.metric_service import metric_payload, metric_value


def _insert_hotspot(conn, item_id: str, ingested_at: str, *, fallback: int = 0, hidden: int = 0) -> None:
    conn.execute(
        "INSERT INTO hotspots "
        "(id, title, source, url, category, published_at, fetched_at, ingested_at, is_fallback, is_hidden) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (item_id, item_id, "test", "https://example.com", "security", ingested_at, ingested_at, ingested_at, fallback, hidden),
    )


def test_registry_has_six_complete_metrics() -> None:
    assert set(METRICS) == {
        "today_intake", "rolling_24h", "weekly_report", "monthly_report", "knowledge_items", "reviews_due",
    }
    required = {"label", "window", "timezone", "exclusions", "source_table", "cutoff_field", "sample_limit", "consumers"}
    for metric_id, definition in METRICS.items():
        assert required <= set(definition), metric_id
        assert definition["consumers"], metric_id


def test_metric_windows_are_half_open_and_timezone_aware() -> None:
    now = datetime(2026, 12, 5, 0, 30, tzinfo=timezone.utc)
    start, end, timezone_name = metric_window("today_intake", now)
    assert (start, end, timezone_name) == (
        "2026-12-04T16:00:00+00:00",
        "2026-12-05T16:00:00+00:00",
        "Asia/Shanghai",
    )
    start, end, timezone_name = metric_window("rolling_24h", now)
    assert (start, end, timezone_name) == (
        "2026-12-04T00:30:00+00:00",
        "2026-12-05T00:30:00+00:00",
        "UTC",
    )
    start, end, _ = metric_window("weekly_report", now, week_start="2026-11-30")
    assert (start, end) == ("2026-11-30T00:00:00+00:00", "2026-12-07T00:00:00+00:00")
    start, end, _ = metric_window("monthly_report", now, offset=0)
    assert (start, end) == ("2026-12-01T00:00:00+00:00", "2027-01-01T00:00:00+00:00")


def test_metric_values_use_registry_windows_and_exclusions(temp_db) -> None:
    conn = db.get_connection()
    _insert_hotspot(conn, "today", "2026-12-04T17:00:00+00:00")
    _insert_hotspot(conn, "rolling-only", "2026-12-04T06:00:00+00:00")
    _insert_hotspot(conn, "old", "2026-12-03T00:00:00+00:00")
    _insert_hotspot(conn, "fallback", "2026-12-04T18:00:00+00:00", fallback=1)
    _insert_hotspot(conn, "hidden", "2026-12-04T19:00:00+00:00", hidden=1)

    now = datetime(2026, 12, 5, 0, 30, tzinfo=timezone.utc)
    assert metric_value("today_intake", now) == 1
    assert metric_value("rolling_24h", now) == 2
    # 周/月窗按注册表定义为完整日历区间 (见 test_metric_windows_are_half_open…:
    # 周 = [week_start, +7d), 月 = [月首, 次月首)), 不做「截至 now」截断 ——
    # 落在区间内的 old(2026-12-03) 同样计入; 只有 fallback/hidden 被排除。
    assert metric_value("weekly_report", now, week_start="2026-11-30") == 3
    assert metric_value("monthly_report", now, offset=0) == 3


def test_knowledge_and_review_metrics(temp_db) -> None:
    conn = db.get_connection()
    # today_intake 的 payload.value 需要窗内真实行才有意义 (Shanghai 日窗
    # [2026-12-04T16:00Z, 2026-12-05T16:00Z)), 否则断言恒为 0 无法证伪。
    _insert_hotspot(conn, "today", "2026-12-04T17:00:00+00:00")
    conn.execute(
        "INSERT INTO knowledge_items (id, title, source, ingested_at, updated_at) VALUES (?, ?, ?, ?, ?)",
        ("k-1", "K1", "test", "2026-12-04T00:00:00+00:00", "2026-12-04T00:00:00+00:00"),
    )
    for review_id, due_at, suspended in (
        ("r1", "2026-12-04T00:00:00+00:00", 0),
        ("r2", "2026-12-04T01:00:00+00:00", 0),
        ("r3", "2026-12-06T00:00:00+00:00", 0),
        ("r4", "2026-12-04T02:00:00+00:00", 1),
    ):
        conn.execute(
            "INSERT INTO sm2_reviews "
            "(id, entity_type, entity_id, due_at, created_at, updated_at, suspended) "
            "VALUES (?, 'concept', ?, ?, ?, ?, ?)",
            (review_id, review_id, due_at, due_at, due_at, suspended),
        )

    assert metric_value("knowledge_items") == 1
    assert metric_value("reviews_due") == 2
    payload = metric_payload("today_intake", datetime(2026, 12, 5, 0, 30, tzinfo=timezone.utc))
    assert payload["value"] == 1
    assert payload["window_start"] == "2026-12-04T16:00:00+00:00"
    assert payload["sample_limit"] == 1


def test_metric_endpoint_is_registered(e2e_api_client, temp_db) -> None:
    conn = db.get_connection()
    _insert_hotspot(conn, "today", "2026-12-04T17:00:00+00:00")
    response = e2e_api_client.get("/api/metrics/today_intake")
    assert response.status_code == 200
    body = response.json()
    assert body["metric_id"] == "today_intake"
    assert body["value"] == 1
    assert body["timezone"] == "Asia/Shanghai"
    assert e2e_api_client.get("/api/metrics/not-a-metric").status_code == 404


@pytest.mark.parametrize("metric_id", list(METRICS))
def test_metric_endpoint_accepts_all_registry_ids(e2e_api_client, temp_db, metric_id: str) -> None:
    response = e2e_api_client.get(f"/api/metrics/{metric_id}")
    assert response.status_code == 200
    assert response.json()["metric_id"] == metric_id
