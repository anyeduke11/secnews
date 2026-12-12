from __future__ import annotations

from datetime import datetime, timedelta, timezone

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


def test_registry_has_ten_complete_metrics() -> None:
    assert set(METRICS) == {
        "today_intake", "rolling_24h", "weekly_report", "monthly_report", "knowledge_items", "reviews_due",
        "ai_extracted_today", "sources_total", "intel_pending", "hotspots_total",
    }
    # signals_today 已于 2026-12-08 退役 (DEV-0531): v1_signals 停写后该 metric 恒为陈旧计数。
    assert len(METRICS) >= 10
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
    # reviews_due 口径是 `due_at <= now` 且 metric_value 默认取真实 now —— 原先
    # 硬编码 2026-12-06 作「未到期」样本, 跨到该日即变成到期 (3≠2), 属时间腐坏。
    # 改为相对 now 偏移: r1/r2 已到期, r3 未来到期, r4 已到期但 suspended。
    _now = datetime.now(timezone.utc)
    _due = [
        ("r1", (_now - timedelta(days=2)).isoformat(), 0),
        ("r2", (_now - timedelta(days=1)).isoformat(), 0),
        ("r3", (_now + timedelta(days=2)).isoformat(), 0),
        ("r4", (_now - timedelta(days=1)).isoformat(), 1),
    ]
    for review_id, due_at, suspended in _due:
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


def test_intel_signal_and_source_metrics(temp_db) -> None:
    conn = db.get_connection()
    now = datetime(2026, 12, 5, 0, 30, tzinfo=timezone.utc)
    # intel_items: 今日 AI 抽取与待确认口径 —— 今日一条 draft, 一条 confirmed, 窗口外一条。
    for item_id, status, created_at in (
        ("i-today-draft", "draft", "2026-12-04T18:00:00+00:00"),
        ("i-today-confirmed", "confirmed", "2026-12-04T19:00:00+00:00"),
        ("i-old", "draft", "2026-12-01T00:00:00+00:00"),
    ):
        conn.execute(
            "INSERT INTO intel_items (id, intel_domain, item_type, anchor_hotspot_id, status, created_at) "
            "VALUES (?, 'security', 'advisory', ?, ?, ?)",
            (item_id, item_id, status, created_at),
        )
    # v1_signals: 今日 occurred_at 两条, 窗口外一条 (先建 FK 父行 subject/material)。
    conn.execute(
        "INSERT INTO v1_subjects (id, entity_type, canonical_name, first_seen_at, last_seen_at) "
        "VALUES ('subj', 'cve', 'CVE-X', '2026-12-01', '2026-12-01')"
    )
    conn.execute(
        "INSERT INTO v1_materials (id, source_kind, title, content_hash, content_length, fetched_at) "
        "VALUES ('mat', 'url', 'M', 'hash', 1, '2026-12-01')"
    )
    for sig_id, occurred_at in (
        ("s-today-1", "2026-12-04T17:00:00+00:00"),
        ("s-today-2", "2026-12-04T20:00:00+00:00"),
        ("s-old", "2026-12-01T00:00:00+00:00"),
    ):
        conn.execute(
            "INSERT INTO v1_signals (id, subject_id, material_id, summary, occurred_at, admission_rule_version) "
            "VALUES (?, 'subj', 'mat', ?, ?, 'v1')",
            (sig_id, sig_id, occurred_at),
        )
    # crawler_sources: 已由迁移种入一批启用源 —— 以基线差验证「仅计启用」口径。
    base_sources = metric_value("sources_total", now)
    for src_id, enabled in (("src-on-1", 1), ("src-on-2", 1), ("src-off", 0)):
        conn.execute(
            "INSERT INTO crawler_sources (id, category, name, enabled) VALUES (?, 'security', ?, ?)",
            (src_id, src_id, enabled),
        )

    assert metric_value("ai_extracted_today", now) == 2
    assert metric_value("intel_pending", now) == 2
    assert metric_value("sources_total", now) == base_sources + 2
    assert metric_value("hotspots_total", now) == 0


def test_metric_endpoint_is_registered(e2e_api_client, temp_db) -> None:
    conn = db.get_connection()
    # 端点走真实 now (Asia/Shanghai 日窗), 不能用写死的 2026-12-04 时间戳 —
    # 否则跨天后窗内无行, value 恒 0 (2026-12-06 全量跑实测)。
    _insert_hotspot(conn, "today", datetime.now(timezone.utc).isoformat())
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
