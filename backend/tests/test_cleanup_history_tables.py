"""DEV-0529: cleanup_history 表存在性显式化回归守卫。

背景 (根因): ``cleanup_history`` 原对 sync_history / collection_history /
hotspot_history / export_cache 一律 ``except Exception: pass`` 静默吞没。但
- sync_history 已在 migration 137 (四域删除) 被 DROP;
- collection_history / hotspot_history 从未建表;
- export_cache 实为文件缓存 (data/export_cache.html) 而非 DB 表。
即本函数对全部目标表都查不到, 永远返回 ``total_rows=0`` 却让调用方误以为
"清理成功" — 违反「失败显式可归因」公理。

本测试钉死修复后的契约:
1. 表不存在 → 记入 ``missing_tables`` (显式), 不静默;
2. 真实存在的表 → 正常 count/delete, 计入 ``deleted``;
3. 非 "no such table" 的 DB 错误 → 原样上抛, 绝不吞没。
"""
from __future__ import annotations

import sqlite3

import pytest

from backend.services.maintenance.retention import cleanup_history


def test_missing_tables_reported_not_swallowed(temp_db):
    """四张目标表在当前 schema 均不存在 → missing_tables 如实列出 4 张,
    deleted 为空, total_rows=0 (但不再静默, 而是显式报告缺失)。"""
    result = cleanup_history(days=90, dry_run=True)

    assert set(result["missing_tables"]) == {
        "sync_history", "collection_history", "hotspot_history", "export_cache",
    }
    assert result["deleted"] == {}
    assert result["total_rows"] == 0
    assert result["dry_run"] is True
    assert "cutoff" in result and "retention_days" in result


def test_existing_table_is_counted_and_deleted(temp_db):
    """真实存在的表 → 正常 count (dry_run) / delete (非 dry_run), 不计入 missing。"""
    conn = sqlite3.connect(str(temp_db))
    # 建一张符合 cleanup_history 期望时间列的测试表 (用 sync_history 名)
    conn.execute(
        "CREATE TABLE sync_history (id INTEGER PRIMARY KEY, finished_at TEXT)"
    )
    old = "2020-01-01T00:00:00+00:00"
    new = "2999-01-01T00:00:00+00:00"
    conn.executemany(
        "INSERT INTO sync_history (finished_at) VALUES (?)",
        [(old,), (old,), (new,)],
    )
    conn.commit()
    conn.close()

    # dry_run: 预览到 2 条过期, 不删
    preview = cleanup_history(days=90, dry_run=True)
    assert preview["deleted"] == {"sync_history": 2}
    assert "sync_history" not in preview["missing_tables"]
    assert preview["total_rows"] == 2

    # 非 dry_run: 真删, 只剩 1 条未来记录
    done = cleanup_history(days=90, dry_run=False)
    assert done["deleted"] == {"sync_history": 2}

    conn = sqlite3.connect(str(temp_db))
    left = conn.execute("SELECT COUNT(*) FROM sync_history").fetchone()[0]
    conn.close()
    assert left == 1


def test_real_db_error_propagates(temp_db, monkeypatch):
    """非 "no such table" 的 DB 错误必须上抛, 不得吞没 (可归因)。

    用一张会抛 OperationalError (非 missing) 的方式: monkeypatch get_connection
    返回一个 execute 抛 "database is locked" 的假连接。
    """
    from backend.services.maintenance import retention as mod

    class _LockedConn:
        def execute(self, *a, **kw):
            raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(mod, "get_connection", lambda: _LockedConn())

    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        cleanup_history(days=90, dry_run=True)
