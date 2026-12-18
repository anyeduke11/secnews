"""attention_events_service 单测 (Batch 2 SQL 下沉).

覆盖:
  - record_event: 写入 + 返回 lastrowid
  - heatmap_by_day_hour: 天×小时聚合 + days 截断
  - maybe_create_sm2_review: dwell<=30 不转化 / view 命中知识条目转化 /
    未知 item 静默跳过
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

import pytest

from backend.config import config
from backend.exceptions import NotFoundException
from backend.repository import db
from backend.services import attention_events_service as aes


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_attention_events_service.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


@pytest.fixture
def warm_temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """生产分库形态: knowledge_items 在 warm，attention_events 保留在 main。"""
    test_db = tmp_path / "test_attention_events_service.db"
    warm_db = tmp_path / "test-warm.db"
    warm = sqlite3.connect(warm_db)
    warm.execute(
        "CREATE TABLE knowledge_items ("
        "id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL, "
        "source_url TEXT, domain TEXT, topic TEXT, type TEXT, difficulty TEXT, "
        "tags TEXT, concepts TEXT, mastery INTEGER DEFAULT 0, compiled INTEGER DEFAULT 0, "
        "ingested_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
    )
    warm.commit()
    warm.close()
    monkeypatch.setattr(config, "db_path", test_db)
    monkeypatch.setattr(config, "warm_db_path", warm_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


def _insert_knowledge_item(item_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        f"""
        INSERT OR REPLACE INTO {db.knowledge_items_table()}
            (id, title, source, domain, topic, type, difficulty, tags, concepts,
             mastery, compiled, ingested_at, updated_at, source_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, f"Item {item_id}", "test", "security", "", "article",
         "beginner", "[]", "[]", 0, 0, now, now,
         f"https://example.com/{item_id}"),
    )
    conn.commit()


def _insert_v1_knowledge_item(knowledge_id: str, *, body: str = "v1 正文") -> None:
    """v1_knowledge 是生产知识主表（main），与旧 knowledge_items 并存。"""
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO v1_knowledge "
        "(id, kind, title, body, status, revision, created_at, updated_at) "
        "VALUES (?, 'principle', ?, ?, 'published', 1, ?, ?)",
        (knowledge_id, f"V1 {knowledge_id}", body, now, now),
    )
    conn.commit()


def test_record_event_inserts_and_returns_id(temp_db):
    _insert_knowledge_item("item-1")
    event_id = aes.record_event("item-1", "view", {"foo": "bar"})
    row = db.get_connection().execute(
        "SELECT * FROM attention_events WHERE id = ?", (event_id,)
    ).fetchone()
    assert row is not None
    assert row["item_id"] == "item-1"
    assert row["event_type"] == "view"
    assert '"foo"' in row["detail_json"]


def test_record_event_accepts_warm_knowledge_item(warm_temp_db):
    """生产分库形态下，warm 知识条目也能写入 main 注意力事件。"""
    _insert_knowledge_item("warm-item")
    assert db.knowledge_items_table() == "warm.knowledge_items"
    event_id = aes.record_event("warm-item", "view", {"source": "deep-read"})
    row = db.get_connection().execute(
        "SELECT item_id, event_type FROM attention_events WHERE id = ?", (event_id,)
    ).fetchone()
    assert row is not None
    assert row["item_id"] == "warm-item"
    assert row["event_type"] == "view"


def test_record_event_rejects_unknown_knowledge_item(temp_db):
    with pytest.raises(NotFoundException):
        aes.record_event("missing-item", "view", {})


def test_record_event_accepts_v1_knowledge_item(temp_db):
    """v0.11.0 FR-13: 活库知识在 v1_knowledge，阅读事件必须能写进来。"""
    _insert_v1_knowledge_item("V1KNOWLEDGE0000000000000001")
    event_id = aes.record_event(
        "V1KNOWLEDGE0000000000000001", "view", {"source": "deep-read"}
    )
    row = db.get_connection().execute(
        "SELECT item_id, event_type FROM attention_events WHERE id = ?", (event_id,)
    ).fetchone()
    assert row is not None
    assert row["item_id"] == "V1KNOWLEDGE0000000000000001"
    assert row["event_type"] == "view"


def test_v1_knowledge_event_is_not_orphan(temp_db):
    """孤儿清理不得把 v1_knowledge 的阅读事件当孤儿删掉。"""
    _insert_v1_knowledge_item("V1KNOWLEDGE0000000000000002")
    event_id = aes.record_event("V1KNOWLEDGE0000000000000002", "view", {})

    assert aes.list_orphan_events(10) == []
    assert aes.cleanup_orphan_events(dry_run=True) == {
        "dry_run": True, "orphan_count": 0, "deleted": 0,
    }
    assert aes.cleanup_orphan_events(dry_run=False)["deleted"] == 0
    assert db.get_connection().execute(
        "SELECT COUNT(*) FROM attention_events WHERE id = ?", (event_id,)
    ).fetchone()[0] == 1


def test_v1_item_view_does_not_create_unenriched_sm2_card(temp_db):
    """v1 阅读事件写入成功，但 SM-2 暂不建卡（review_enrich 尚未接 v1_knowledge）。"""
    _insert_v1_knowledge_item("V1KNOWLEDGE0000000000000003")
    aes.record_event("V1KNOWLEDGE0000000000000003", "view", {})
    aes.maybe_create_sm2_review("view", "V1KNOWLEDGE0000000000000003", {})
    assert db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM sm2_reviews"
    ).fetchone()["n"] == 0


def test_heatmap_aggregates_by_day_hour(temp_db):
    _insert_knowledge_item("item-1")
    aes.record_event("item-1", "view", {})
    aes.record_event("item-1", "view", {})
    # 手工插入一条 3 天前的事件 (应被 days=1 截断, days=30 命中)
    old = "2020-01-01T05:30:00+00:00"
    db.get_connection().execute(
        "INSERT INTO attention_events (item_id, event_type, detail_json, created_at) "
        "VALUES (?, ?, ?, ?)",
        ("item-1", "dwell", "{}", old),
    )
    db.get_connection().commit()

    events = aes.heatmap_by_day_hour(days=30)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    hour = datetime.now(timezone.utc).hour
    # 2020-01-01 的事件也命中 days=30? 不 — 2020 距今超过 30 天, 被截断
    buckets = {(e["date"], e["hour"]): e["count"] for e in events}
    assert buckets.get((today, hour)) == 2
    assert ("2020-01-01", 5) not in buckets

    for e in events:
        assert set(e.keys()) == {"date", "hour", "count"}
        assert 0 <= e["hour"] <= 23


def test_maybe_create_sm2_review_dwell_under_threshold_skipped(temp_db):
    _insert_knowledge_item("item-1")
    aes.maybe_create_sm2_review("dwell", "item-1", {"dwell_seconds": 30})
    assert db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM sm2_reviews"
    ).fetchone()["n"] == 0


def test_maybe_create_sm2_review_view_converts(temp_db):
    _insert_knowledge_item("item-1")
    aes.maybe_create_sm2_review("view", "item-1", {})
    assert db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM sm2_reviews"
    ).fetchone()["n"] == 1


def test_maybe_create_sm2_review_unknown_item_skipped(temp_db):
    # item 不在 knowledge_items → 静默跳过, 不抛异常
    aes.maybe_create_sm2_review("view", "no-such-item", {})
    assert db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM sm2_reviews"
    ).fetchone()["n"] == 0


def test_orphan_event_audit_and_cleanup_dry_run(temp_db):
    _insert_knowledge_item("deleted-item")
    event_id = aes.record_event("deleted-item", "view", {})
    db.get_connection().execute("DELETE FROM knowledge_items WHERE id = ?", ("deleted-item",))
    db.get_connection().commit()

    orphans = aes.list_orphan_events(10)
    assert [row["id"] for row in orphans] == [event_id]

    preview = aes.cleanup_orphan_events(dry_run=True)
    assert preview == {"dry_run": True, "orphan_count": 1, "deleted": 0}
    assert db.get_connection().execute(
        "SELECT COUNT(*) FROM attention_events WHERE id = ?", (event_id,)
    ).fetchone()[0] == 1

    cleaned = aes.cleanup_orphan_events(dry_run=False)
    assert cleaned == {"dry_run": False, "orphan_count": 1, "deleted": 1}
    assert aes.list_orphan_events(10) == []
