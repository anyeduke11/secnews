"""B-3 (v0.9.0) 保留策略 / URL 去重 守卫测试.

覆盖 (审计 P1-2 修复方向的可执行断言, 不靠口头约定 — 根 AGENTS.md §12):
  - H1 migration 151 在 main 幂等补建 quality_check_logs_archive (修漂移)。
  - H2 upsert_many 同 URL 不同 id → 收敛为一行, 且复用已有行 id (保留关联)。
  - H3 upsert_many 同 URL 重采不误删历史 favorites / tags (旧 id 存活)。
  - H4 item_id_from_url 为纯 URL 规范化哈希 (去采集器名/源前缀)。
  - H5 migration 152 去重 SQL: 同 URL 多行保留最高质量, 清子表孤儿。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.config import config
from backend.domain.enums import Category
from backend.domain.models import HotspotItem
from backend.repository import db
from backend.repository.db import get_connection
from backend.repository.hotspot_repo import HotspotRepository

_MIG_DIR = Path(__file__).resolve().parents[1] / "repository" / "migrations"


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_b3.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


def _item(id_: str, url: str, *, title: str = "T", source: str = "s",
          quality: int = 70) -> HotspotItem:
    now = datetime.now(timezone.utc) - timedelta(hours=1)
    return HotspotItem(
        id=id_, title=title, summary=None, source=source, url=url,  # type: ignore[arg-type]
        category=Category.AI, published_at=now, fetched_at=now,
        ingested_at=now, score=75, quality_score=quality,
    )


def _url_count(conn, url: str) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE url = ?", (url,)
    ).fetchone()[0]


# ---------------------------------------------------------------------------
# H1 — migration 151 补建归档表
# ---------------------------------------------------------------------------
def test_archive_table_exists_in_main(temp_db):
    """init_db 后 main 库应存在 quality_check_logs_archive (062 漂移修复)。"""
    conn = get_connection()
    row = conn.execute(
        "SELECT name FROM main.sqlite_master "
        "WHERE type='table' AND name='quality_check_logs_archive'"
    ).fetchone()
    assert row is not None, "migration 151 未在 main 补建 quality_check_logs_archive"


# ---------------------------------------------------------------------------
# H2 — 同 URL 不同 id 收敛为一行
# ---------------------------------------------------------------------------
def test_upsert_dedups_same_url(temp_db):
    """旧 id 行 + 新哈希 id 行同 URL → 只剩一行 (写入层去重不变量)。"""
    repo = HotspotRepository()
    url = "https://example.com/story/42"
    repo.upsert_many([_item("hn:legacy_42", url, title="V1")])
    # 模拟 item_builder 改哈希后的同 URL 重采 (id 形态不同)
    from backend.services.data_cleaning import item_id_from_url
    repo.upsert_many([_item(item_id_from_url(url), url, title="V2")])
    conn = get_connection()
    assert _url_count(conn, url) == 1
    # 内容 latest-wins 更新到 V2
    title = conn.execute(
        "SELECT title FROM hotspots WHERE url = ?", (url,)
    ).fetchone()[0]
    assert title == "V2"


# ---------------------------------------------------------------------------
# H3 — 去重复用旧 id, 保留历史关联 (favorites / tags 不孤悬)
# ---------------------------------------------------------------------------
def test_upsert_merge_keeps_legacy_id_and_refs(temp_db):
    repo = HotspotRepository()
    url = "https://example.com/keepme"
    repo.upsert_many([_item("legacy-ID", url, title="Old")])
    conn = get_connection()
    # favorites 逻辑外键指向 legacy-ID
    conn.execute(
        "INSERT INTO favorites (hotspot_id, category, title, source, url, favorited_at) "
        "VALUES ('legacy-ID','ai','Old','s',?,'2026-01-01T00:00:00')",
        (url,),
    )
    from backend.services.data_cleaning import item_id_from_url
    repo.upsert_many([_item(item_id_from_url(url), url, title="New")])
    # 唯一存活行仍是 legacy-ID (pre-lookup 复用旧 id)
    survivor = conn.execute(
        "SELECT id FROM hotspots WHERE url = ?", (url,)
    ).fetchone()[0]
    assert survivor == "legacy-ID"
    # 关联仍有效 (favorite 指向存在的 hotspots 行)
    assert conn.execute(
        "SELECT COUNT(*) FROM favorites f "
        "JOIN hotspots h ON h.id = f.hotspot_id WHERE f.hotspot_id='legacy-ID'"
    ).fetchone()[0] == 1


# ---------------------------------------------------------------------------
# H4 — id 为纯 URL 规范化哈希 (无采集器名/源前缀)
# ---------------------------------------------------------------------------
def test_item_id_is_canonical_url_hash():
    from backend.services.data_cleaning import item_id_from_url
    # 同指纹不同字面 (www / 尾斜杠 / 大小写) → 同 id
    a = item_id_from_url("https://Example.com/news/1/")
    b = item_id_from_url("http://www.Example.com/news/1?utm=x")
    assert a == b
    # 无采集器名前缀 (旧格式会是 collector_source_hash)
    assert "_" not in a and ":" not in a


# ---------------------------------------------------------------------------
# H5 — migration 152 去重 SQL: 保留最高质量 + 清子表孤儿
# ---------------------------------------------------------------------------
def test_migration_152_dedup_sql(temp_db):
    conn = get_connection()
    url = "https://example.com/dup"
    # 三行同 URL, 质量分不同: 应保 best(90), 删 mid(50)/low(10)
    conn.execute(
        "INSERT INTO hotspots (id,title,source,url,category,published_at,"
        "fetched_at,quality_score) VALUES "
        "('low','L','s',?, 'ai','2026-01-01','2026-01-01',10)", (url,))
    conn.execute(
        "INSERT INTO hotspots (id,title,source,url,category,published_at,"
        "fetched_at,quality_score) VALUES "
        "('best','B','s',?, 'ai','2026-01-01','2026-01-01',90)", (url,))
    conn.execute(
        "INSERT INTO hotspots (id,title,source,url,category,published_at,"
        "fetched_at,quality_score) VALUES "
        "('mid','M','s',?, 'ai','2026-01-01','2026-01-01',50)", (url,))
    # 落选行/胜者行各挂一条 tag; FK 临时关闭, 专注验证去重 SQL 的子表清理。
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute(
        "INSERT INTO hotspot_tags (hotspot_id, tag_id, created_at) "
        "VALUES ('best','t-keep','2026-01-01'),('low','t-drop','2026-01-01')")
    sql = (_MIG_DIR / "152_hotspot_url_dedup.sql").read_text(encoding="utf-8")
    conn.executescript(sql)
    assert _url_count(conn, url) == 1
    survivor = conn.execute(
        "SELECT id FROM hotspots WHERE url = ?", (url,)
    ).fetchone()[0]
    assert survivor == "best"
    # 落选行 (low/mid) 的 tag 被清, best 的 tag 保留
    assert conn.execute(
        "SELECT COUNT(*) FROM hotspot_tags WHERE hotspot_id='low'"
    ).fetchone()[0] == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM hotspot_tags WHERE hotspot_id='best'"
    ).fetchone()[0] == 1
