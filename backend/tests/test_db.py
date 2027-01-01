"""DB 初始化 / 连接管理 / 迁移 单元测试

每个测试使用 tmp_path 隔离的临时 SQLite 文件，并通过 monkeypatch
重定向 ``backend.config.config.db_path``，确保不污染真实
``backend/hotspot.db``。
"""
from __future__ import annotations

import sqlite3
import threading

import pytest

from backend.config import config
from backend.repository import db


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """重定向 config.db_path 到 tmp_path 下的临时文件。

    测试结束后调用 close_db() 释放 thread-local 连接。
    """
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    yield test_db
    db.close_db()


def test_init_db_creates_schema(temp_db):
    """init_db 后应创建 hotspots / settings / schema_version 三张表。"""
    db.init_db()
    conn = db.get_connection()
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    ]
    assert "hotspots" in tables
    assert "settings" in tables
    assert "schema_version" in tables


def test_init_db_creates_indexes_and_fts_triggers(temp_db):
    """init_db 后应创建热点索引 + FTS5 同步触发器。"""
    db.init_db()
    conn = db.get_connection()

    indexes = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        ).fetchall()
    ]
    # 业务索引必须存在
    for expected in (
        "idx_cat_pub",
        "idx_pub",
        "idx_fallback",
        "idx_source",
    ):
        assert expected in indexes, f"missing index: {expected}"

    # FTS5 同步触发器必须存在
    triggers = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger'"
        ).fetchall()
    ]
    for expected in ("hotspots_ai", "hotspots_ad", "hotspots_au"):
        assert expected in triggers, f"missing trigger: {expected}"


def test_wal_mode(temp_db):
    """PRAGMA journal_mode 应返回 wal。"""
    db.init_db()
    conn = db.get_connection()
    row = conn.execute("PRAGMA journal_mode").fetchone()
    assert row is not None
    assert row[0].lower() == "wal"


def test_integrity_check_ok(temp_db):
    """init_db 内置的 integrity_check 应返回 ok。"""
    db.init_db()
    conn = db.get_connection()
    row = conn.execute("PRAGMA integrity_check").fetchone()
    assert row is not None
    assert row[0] == "ok"


def test_migration_idempotent(temp_db):
    """连续 init_db 两次不应报错，且 schema_version 不应重复增长。"""
    v1 = db.init_db()
    v2 = db.init_db()
    # 两次调用结果应一致（migration 在第二次时已全部跳过）
    assert v1 == v2
    assert v1 >= 1

    conn = db.get_connection()
    rows = conn.execute("SELECT version FROM schema_version").fetchall()
    # 每个 migration 只能被记录一次
    versions = [r[0] for r in rows]
    assert len(versions) == len(set(versions))


def test_get_connection_thread_local(temp_db):
    """同一 thread 多次 get_connection 应返回同一 conn。"""
    db.init_db()
    c1 = db.get_connection()
    c2 = db.get_connection()
    c3 = db.get_connection()
    assert c1 is c2 is c3


def test_close_db_clears_connection(temp_db):
    """close_db 后再 get_connection 应返回新 conn。"""
    db.init_db()
    first = db.get_connection()
    db.close_db()
    second = db.get_connection()
    assert first is not second
    # 新连接必须仍能正常使用
    cur = second.execute("SELECT 1").fetchone()
    assert cur is not None and cur[0] == 1


def test_get_connection_distinct_per_thread(temp_db):
    """不同 thread 应各自拿到独立的 conn（thread-local 隔离）。"""
    db.init_db()
    main_conn = db.get_connection()

    results: dict[str, sqlite3.Connection] = {}

    def worker() -> None:
        # 在子线程中获取连接并写入
        c = db.get_connection()
        results["worker"] = c
        db.close_db()

    t = threading.Thread(target=worker)
    t.start()
    t.join(timeout=5.0)
    assert "worker" in results
    assert results["worker"] is not main_conn


def test_worker_thread_reopens_when_db_path_changes(temp_db, tmp_path, monkeypatch):
    """复用 worker 线程（如 Starlette 同步端点线程池）在 config.db_path 切换后
    不得继续读旧库：close_db() 只关调用线程的连接，get_connection 需按当前
    db_path 失效缓存并重开。
    """
    db.init_db()
    second = tmp_path / "second.db"
    other = sqlite3.connect(str(second))
    other.execute("CREATE TABLE marker (v TEXT)")
    other.execute("INSERT INTO marker VALUES ('second')")
    other.commit()
    other.close()

    ready = threading.Event()
    switch = threading.Event()
    results: dict[str, object] = {}

    def worker() -> None:
        try:
            c1 = db.get_connection()
            results["c1"] = c1
            results["old_has_marker"] = bool(
                c1.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='marker'"
                ).fetchone()
            )
            ready.set()
            switch.wait(timeout=5.0)
            c2 = db.get_connection()
            results["c2"] = c2
            results["new_value"] = c2.execute("SELECT v FROM marker").fetchone()[0]
        finally:
            db.close_db()

    t = threading.Thread(target=worker)
    t.start()
    try:
        assert ready.wait(timeout=5.0)
        monkeypatch.setattr(config, "db_path", second)
        switch.set()
        t.join(timeout=5.0)
    finally:
        switch.set()
        t.join(timeout=5.0)

    assert results["old_has_marker"] is False
    assert results["c1"] is not results["c2"]
    assert results["new_value"] == "second"


def test_get_connection_reopens_when_db_file_replaced(tmp_path, monkeypatch):
    """同路径库文件被删除/替换（inode 变化）后，缓存连接必须重开。"""
    target = tmp_path / "swap.db"
    monkeypatch.setattr(config, "db_path", target)
    db.close_db()
    try:
        conn = db.get_connection()
        conn.execute("CREATE TABLE marker (v TEXT)")
        conn.execute("INSERT INTO marker VALUES ('old')")
        for p in (target, target.with_name(target.name + "-wal"), target.with_name(target.name + "-shm")):
            if p.exists():
                p.unlink()
        fresh = sqlite3.connect(str(target))
        fresh.execute("CREATE TABLE marker (v TEXT)")
        fresh.execute("INSERT INTO marker VALUES ('new')")
        fresh.commit()
        fresh.close()

        reopened = db.get_connection()
        assert reopened is not conn
        assert reopened.execute("SELECT v FROM marker").fetchone()[0] == "new"
    finally:
        db.close_db()


def _make_marker_db(path, value: str) -> None:
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("CREATE TABLE marker (v TEXT)")
        conn.execute("INSERT INTO marker VALUES (?)", (value,))
        conn.commit()
    finally:
        conn.close()


def test_worker_thread_reopens_when_warm_path_changes(temp_db, tmp_path, monkeypatch):
    """复用 worker 线程在 config.warm_db_path 变化后必须重开并重新 ATTACH。

    缓存键除主库路径/inode 外还覆盖 warm/cold 附着路径与 inode；否则旧连接仍
    指向旧 warm 库, 复用线程会读到上一个测试/租户的数据。
    """
    db.init_db()
    warm1 = tmp_path / "warm1.db"
    warm2 = tmp_path / "warm2.db"
    _make_marker_db(warm1, "warm1")
    _make_marker_db(warm2, "warm2")
    monkeypatch.setattr(config, "warm_db_path", warm1)

    ready = threading.Event()
    switch = threading.Event()
    results: dict[str, object] = {}

    def worker() -> None:
        try:
            c1 = db.get_connection()
            results["c1"] = c1
            results["warm1"] = c1.execute("SELECT v FROM warm.marker").fetchone()[0]
            ready.set()
            switch.wait(timeout=5.0)
            c2 = db.get_connection()
            results["c2"] = c2
            results["warm2"] = c2.execute("SELECT v FROM warm.marker").fetchone()[0]
        finally:
            db.close_db()

    t = threading.Thread(target=worker)
    t.start()
    try:
        assert ready.wait(timeout=5.0)
        monkeypatch.setattr(config, "warm_db_path", warm2)
        switch.set()
        t.join(timeout=5.0)
    finally:
        switch.set()
        t.join(timeout=5.0)

    assert results["warm1"] == "warm1"
    assert results["c1"] is not results["c2"]
    assert results["warm2"] == "warm2"


def test_get_connection_reopens_when_warm_file_replaced(tmp_path, monkeypatch):
    """warm 库文件被删除/替换 (inode 变化) 后, 已缓存连接必须重开并重新 ATTACH 新文件。"""
    monkeypatch.setattr(config, "db_path", tmp_path / "main.db")
    warm = tmp_path / "warm-swap.db"
    monkeypatch.setattr(config, "warm_db_path", warm)
    monkeypatch.setattr(config, "cold_db_path", tmp_path / "cold-none.db")
    db.close_db()
    _make_marker_db(warm, "old")
    try:
        conn = db.get_connection()
        assert conn.execute("SELECT v FROM warm.marker").fetchone()[0] == "old"
        for p in (warm, warm.with_name(warm.name + "-wal"), warm.with_name(warm.name + "-shm")):
            if p.exists():
                p.unlink()
        _make_marker_db(warm, "new")
        reopened = db.get_connection()
        assert reopened is not conn
        assert reopened.execute("SELECT v FROM warm.marker").fetchone()[0] == "new"
    finally:
        db.close_db()


def test_get_connection_reopens_when_cold_path_changes(tmp_path, monkeypatch):
    """cold 附着路径变化同样使缓存连接失效 (缓存键覆盖 cold)。"""
    monkeypatch.setattr(config, "db_path", tmp_path / "main-cold.db")
    monkeypatch.setattr(config, "warm_db_path", tmp_path / "warm-none.db")
    cold1 = tmp_path / "cold1.db"
    cold2 = tmp_path / "cold2.db"
    _make_marker_db(cold1, "cold1")
    _make_marker_db(cold2, "cold2")
    monkeypatch.setattr(config, "cold_db_path", cold1)
    db.close_db()
    try:
        conn = db.get_connection()
        assert conn.execute("SELECT v FROM cold.marker").fetchone()[0] == "cold1"
        monkeypatch.setattr(config, "cold_db_path", cold2)
        reopened = db.get_connection()
        assert reopened is not conn
        assert reopened.execute("SELECT v FROM cold.marker").fetchone()[0] == "cold2"
    finally:
        db.close_db()


def test_cached_connection_sees_committed_writes_from_other_connection(temp_db):
    """同 inode 的正常提交无需重开缓存连接: SQLite 事务/变更计数保证可见性。"""
    db.init_db()
    conn = db.get_connection()
    conn.execute("CREATE TABLE shared_marker (v TEXT)")
    other = sqlite3.connect(str(temp_db))
    try:
        other.execute("INSERT INTO shared_marker VALUES ('committed')")
        other.commit()
    finally:
        other.close()
    assert db.get_connection() is conn
    assert conn.execute("SELECT v FROM shared_marker").fetchone()[0] == "committed"


def test_first_open_caches_connection_after_creating_db_file(tmp_path, monkeypatch):
    """首连时主库文件尚不存在: 建库后写回的缓存键必须用真实 inode。

    若把「打开前」算出的键 (主库 file_id=None) 写回线程缓存, 第二次调用会因
    None -> 真实 inode 误判失效并关闭刚建好的连接, 让仍持有首次返回连接的
    调用方 (如 init_db 后的测试/服务) 拿到 closed database。
    """
    target = tmp_path / "brand-new.db"
    monkeypatch.setattr(config, "db_path", target)
    monkeypatch.setattr(config, "warm_db_path", tmp_path / "absent-warm.db")
    monkeypatch.setattr(config, "cold_db_path", tmp_path / "absent-cold.db")
    db.close_db()
    try:
        assert not target.exists()
        first = db.get_connection()
        assert target.exists()
        second = db.get_connection()
        assert second is first
        assert second.execute("SELECT 1").fetchone()[0] == 1
    finally:
        db.close_db()


def test_get_connection_reopens_when_cold_file_replaced(tmp_path, monkeypatch):
    """cold 库文件被删除/替换 (inode 变化) 后, 已缓存连接必须重开并重新 ATTACH 新文件。"""
    monkeypatch.setattr(config, "db_path", tmp_path / "main-cold-swap.db")
    monkeypatch.setattr(config, "warm_db_path", tmp_path / "warm-none.db")
    cold = tmp_path / "cold-swap.db"
    monkeypatch.setattr(config, "cold_db_path", cold)
    db.close_db()
    _make_marker_db(cold, "old")
    try:
        conn = db.get_connection()
        assert conn.execute("SELECT v FROM cold.marker").fetchone()[0] == "old"
        for p in (cold, cold.with_name(cold.name + "-wal"), cold.with_name(cold.name + "-shm")):
            if p.exists():
                p.unlink()
        _make_marker_db(cold, "new")
        reopened = db.get_connection()
        assert reopened is not conn
        assert reopened.execute("SELECT v FROM cold.marker").fetchone()[0] == "new"
    finally:
        db.close_db()


def test_get_connection_attaches_warm_and_cold_created_after_first_open(tmp_path, monkeypatch):
    """warm/cold 首次打开时不存在 (未 ATTACH) → 文件随后出现必须使缓存失效并补 ATTACH。"""
    main = tmp_path / "main-late-attach.db"
    warm = tmp_path / "late-warm.db"
    cold = tmp_path / "late-cold.db"
    monkeypatch.setattr(config, "db_path", main)
    monkeypatch.setattr(config, "warm_db_path", warm)
    monkeypatch.setattr(config, "cold_db_path", cold)
    db.close_db()
    try:
        conn = db.get_connection()
        attached = {r[1] for r in conn.execute("PRAGMA database_list").fetchall()}
        assert attached == {"main"}, f"warm/cold 文件不存在时不应 ATTACH: {attached}"
        assert not warm.exists() and not cold.exists()

        _make_marker_db(warm, "late-warm")
        _make_marker_db(cold, "late-cold")

        reopened = db.get_connection()
        assert reopened is not conn
        attached2 = {r[1] for r in reopened.execute("PRAGMA database_list").fetchall()}
        assert {"main", "warm", "cold"} <= attached2
        assert reopened.execute("SELECT v FROM warm.marker").fetchone()[0] == "late-warm"
        assert reopened.execute("SELECT v FROM cold.marker").fetchone()[0] == "late-cold"
    finally:
        db.close_db()
