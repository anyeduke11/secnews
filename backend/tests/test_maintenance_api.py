"""DEV-0318: /api/maintenance/cleanup-quality-logs 契约测试。

测试意图 (Rule 9): 该端点是 /maint 清理卡与 /settings DatabaseMaintenance
共同的清理入口。历史两层痛点由本测试钉死:
1. /maint 前端曾用 POST /cleanup + body{cutoff_days} —— 后端只认 query 参数
   (days/dry_run) 且 dry_run 默认 true → 按钮永远空跑, 53 万行积压两个月;
2. 真实归档 (53 万行 DELETE+INSERT) 曾在 async 端点内同步执行冻结事件循环
   (已改 asyncio.to_thread)。
本测试锁定「参数走 query + 响应为归档语义 dict 形状」这一前后端契约。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def client(temp_db):
    from backend.api.maintenance import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _seed_qcl(db_path, rows: int, days_ago: int) -> None:
    """按生产存储的 T 格式 isoformat 时间戳灌 quality_check_logs 行。"""
    conn = sqlite3.connect(str(db_path))
    ts = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    conn.executemany(
        "INSERT INTO quality_check_logs (item_id, gate_name, passed, checked_at) "
        "VALUES (?, ?, ?, ?)",
        [(f"i{days_ago}-{i}", "gate1", 1, ts) for i in range(rows)],
    )
    conn.commit()
    conn.close()


def _counts(db_path):
    conn = sqlite3.connect(str(db_path))
    main = conn.execute("SELECT COUNT(*) FROM quality_check_logs").fetchone()[0]
    arch = conn.execute(
        "SELECT COUNT(*) FROM quality_check_logs_archive"
    ).fetchone()[0]
    conn.close()
    return main, arch


def test_dry_run_previews_without_modifying(client, temp_db):
    """dry_run=true 只报 rows_to_delete, 主表/archive 均不动。"""
    _seed_qcl(temp_db, rows=3, days_ago=30)

    r = client.post("/api/maintenance/cleanup-quality-logs?days=7&dry_run=true")
    assert r.status_code == 200
    body = r.json()
    # 前端清理卡读取的真实字段 (想象契约 deleted:number 永不存在)
    assert body["rows_to_delete"] == 3
    assert body["rows_archived"] == 0
    assert body["dry_run"] is True
    assert body["retention_days"] == 7
    assert _counts(temp_db) == (3, 0)


def test_real_run_archives_old_rows(client, temp_db):
    """dry_run=false 真实执行: 老行归档进 archive 表, 窗口内行保留。"""
    _seed_qcl(temp_db, rows=2, days_ago=30)  # 超 7 天窗口 → 应归档
    _seed_qcl(temp_db, rows=1, days_ago=1)  # 窗口内 → 保留

    r = client.post("/api/maintenance/cleanup-quality-logs?days=7&dry_run=false")
    assert r.status_code == 200
    body = r.json()
    assert body["rows_archived"] == 2
    assert body["rows_remaining_after"] == 1
    assert _counts(temp_db) == (1, 2)


# ---------------------------------------------------------------------------
# DEV-0320: GET /index-health 契约 (前端索引状态块依赖此形状)
# ---------------------------------------------------------------------------
def test_index_health_shape_and_ok(client):
    """响应必须含 mode/schemas[]/totals — 前端按实测形状渲染, 漂移即 CI 红。"""
    r = client.get("/api/maintenance/index-health")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "full"  # 默认深度检查
    assert body["schemas"], "temp_db 全 schema 下 main 必有索引"
    for s in body["schemas"]:
        for k in ("schema", "file", "user_indexes", "auto_indexes",
                  "tables_with_indexes", "stat1_covered", "check",
                  "check_method", "check_errors", "ignored_fts_probe_errors",
                  "check_ms", "fts_tables", "fts_checks"):
            assert k in s, f"schema 条目缺字段 {k}"
        assert s["check"] == "ok", f"新建库不应有 integrity 问题: {s}"
        # 统计覆盖分子 ≤ 分母 (口径一致性守卫)
        assert s["stat1_covered"] <= s["tables_with_indexes"]
    totals = body["totals"]
    assert totals["schemas_total"] == len(body["schemas"])
    assert totals["user_indexes"] == sum(s["user_indexes"] for s in body["schemas"])


def test_index_health_rejects_unknown_mode(client):
    """mode 白名单 (quick|full), 脏参数 422 而非静默兜底。"""
    r = client.get("/api/maintenance/index-health?mode=lucky")
    assert r.status_code == 422


def test_probe_schema_full_uses_quick_check_and_native_fts5():
    """R0-1: 含 FTS5 的 full 探测不得调用会误报的 PRAGMA integrity_check。"""
    from backend.services.maintenance_service import probe_schema

    conn = sqlite3.connect(":memory:")
    conn.executescript(
        "CREATE TABLE hotspots(id TEXT PRIMARY KEY, title TEXT, summary TEXT);"
        "CREATE VIRTUAL TABLE hotspots_fts USING fts5("
        "id UNINDEXED, title, summary, content='', tokenize='unicode61');"
    )
    conn.execute("INSERT INTO hotspots VALUES('h1','Agent security','summary')")
    statements: list[str] = []
    conn.set_trace_callback(statements.append)

    result = probe_schema(conn, "main", "full")

    assert result["check"] == "ok"
    assert result["check_method"] == "quick_check+fts5_native"
    assert result["fts_tables"] == ["hotspots_fts"]
    assert result["ignored_fts_probe_errors"] == []
    assert result["fts_checks"] == [
        {"table": "hotspots_fts", "ok": True, "error": None}
    ]
    assert any(sql == 'PRAGMA "main".quick_check' for sql in statements)
    assert any("VALUES('integrity-check')" in sql for sql in statements)
    assert not any('PRAGMA "main".integrity_check' in sql for sql in statements)
    conn.close()


def test_probe_schema_full_without_fts5_keeps_integrity_check():
    """无 FTS5 的 schema 仍保留完整 integrity_check 语义。"""
    from backend.services.maintenance_service import probe_schema

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE items(id TEXT PRIMARY KEY)")
    statements: list[str] = []
    conn.set_trace_callback(statements.append)

    result = probe_schema(conn, "main", "full")

    assert result["check"] == "ok"
    assert result["check_method"] == "integrity_check"
    assert result["fts_tables"] == []
    assert any(sql == 'PRAGMA "main".integrity_check(100)' for sql in statements)
    conn.close()


def test_probe_schema_quick_does_not_run_native_fts5():
    """quick 模式只做 B-tree 结构检查，不执行 FTS5 原生命令。"""
    from backend.services.maintenance_service import probe_schema

    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE VIRTUAL TABLE hotspots_fts USING fts5(title, content='')"
    )
    statements: list[str] = []
    conn.set_trace_callback(statements.append)

    result = probe_schema(conn, "main", "quick")

    assert result["check"] == "ok"
    assert result["check_method"] == "quick_check"
    assert result["fts_tables"] == []
    assert not any("integrity-check" in sql for sql in statements)
    conn.close()


def test_probe_schema_attached_warm_fts5():
    """attached warm schema 的 FTS5 原生命令必须带 schema 限定名。"""
    from backend.services.maintenance_service import probe_schema

    conn = sqlite3.connect(":memory:")
    conn.execute("ATTACH DATABASE ':memory:' AS warm")
    conn.execute(
        "CREATE VIRTUAL TABLE warm.knowledge_chunks_fts "
        "USING fts5(content, content='')"
    )

    result = probe_schema(conn, "warm", "full")

    assert result["check"] == "ok"
    assert result["check_method"] == "quick_check+fts5_native"
    assert result["fts_tables"] == ["knowledge_chunks_fts"]
    assert result["fts_checks"][0]["ok"] is True
    conn.close()


def test_probe_schema_filters_only_fts5_xintegrity_noise():
    """quick_check 的 FTS5 xIntegrity 噪声可过滤，非 FTS 错误仍必须失败。"""
    from backend.services.maintenance_service import probe_schema

    class Rows(list):
        def fetchall(self):
            return list(self)

    class FilteringConn:
        def __init__(self, real: sqlite3.Connection):
            self.real = real

        def execute(self, sql: str, *args):
            if sql == 'PRAGMA "main".quick_check':
                return Rows([
                    ("fts5: corruption found reading blob 1 from table \"hotspots_fts\"",)
                ])
            return self.real.execute(sql, *args)

    real = sqlite3.connect(":memory:")
    real.execute("CREATE VIRTUAL TABLE hotspots_fts USING fts5(title, content='')")

    result = probe_schema(FilteringConn(real), "main", "full")

    assert result["check"] == "ok"
    assert result["ignored_fts_probe_errors"] == [
        'fts5: corruption found reading blob 1 from table "hotspots_fts"'
    ]
    assert result["fts_checks"][0]["ok"] is True
    real.close()


def test_probe_schema_non_fts_quick_error_remains_fatal():
    """过滤器只忽略已知 FTS5 表噪声，普通 B-tree 错误必须失败。"""
    from backend.services.maintenance_service import probe_schema

    class Rows(list):
        def fetchall(self):
            return list(self)

    class NonFtsErrorConn:
        def __init__(self, real: sqlite3.Connection):
            self.real = real

        def execute(self, sql: str, *args):
            if sql == 'PRAGMA "main".quick_check':
                return Rows([("database disk image is malformed",)])
            return self.real.execute(sql, *args)

    real = sqlite3.connect(":memory:")
    real.execute("CREATE VIRTUAL TABLE hotspots_fts USING fts5(title, content='')")

    result = probe_schema(NonFtsErrorConn(real), "main", "full")

    assert result["check"] != "ok"
    assert result["ignored_fts_probe_errors"] == []
    assert "database disk image is malformed" in result["check_errors"]
    real.close()


def test_probe_schema_native_failure_is_fail_loud():
    """FTS5 原生命令失败必须进入 check_errors，不得静默返回 ok。"""
    from backend.services.maintenance_service import probe_schema

    class FailingNativeConn:
        def __init__(self, real: sqlite3.Connection):
            self.real = real

        def execute(self, sql: str, *args):
            if "integrity-check" in sql:
                raise sqlite3.DatabaseError("synthetic native failure")
            return self.real.execute(sql, *args)

    real = sqlite3.connect(":memory:")
    real.execute("CREATE VIRTUAL TABLE hotspots_fts USING fts5(title, content='')")

    result = probe_schema(FailingNativeConn(real), "main", "full")

    assert result["check"] != "ok"
    assert result["fts_checks"] == [{
        "table": "hotspots_fts",
        "ok": False,
        "error": "DatabaseError: synthetic native failure",
    }]
    assert any("synthetic native failure" in err for err in result["check_errors"])
    real.close()


# ---------------------------------------------------------------------------
# DEV-0322: 三档模型 (quality_log_tiers / 台账默认 / 可清理行同源)
# ---------------------------------------------------------------------------
def test_quality_log_tiers_bands(client, temp_db):
    """分档行数正确: 档1(0-7d)/档2(7-14d)/档3(14-21d)/超窗口(>21d)。"""
    _seed_qcl(temp_db, rows=3, days_ago=2)   # 档1
    _seed_qcl(temp_db, rows=2, days_ago=9)   # 档2
    _seed_qcl(temp_db, rows=1, days_ago=16)  # 档3
    _seed_qcl(temp_db, rows=4, days_ago=30)  # 超窗口

    r = client.get("/api/maintenance/quality-log-tiers?days=7")
    assert r.status_code == 200
    body = r.json()
    assert body["tier_days"] == 7 and body["tiers"] == 3
    assert body["window_days"] == 21
    assert body["ledger_retention_days"] == 21
    assert body["total_rows"] == 10
    bands = body["bands"]
    assert [b["rows"] for b in bands] == [3, 2, 1, 4]
    assert [b["in_window"] for b in bands] == [True, True, True, False]
    out = bands[3]
    assert out["from_days"] is None and out["to_days"] == 21
    assert out["est_bytes"] == 4 * body["avg_row_bytes"] > 0


def test_quality_log_tiers_default_reads_ledger(client, temp_db):
    """不传 days → 档宽 = 台账 retention/tiers = 7 (单一事实源)。"""
    r = client.get("/api/maintenance/quality-log-tiers")
    assert r.status_code == 200
    assert r.json()["tier_days"] == 7
    assert r.json()["window_days"] == 21


def test_cleanup_endpoint_default_days_is_ledger(client, temp_db):
    """cleanup-quality-logs 不带 days → 保留窗口 = 台账 21 (3档×7),
    与 /maint 清理卡 days=档宽×3 同口径。"""
    _seed_qcl(temp_db, rows=2, days_ago=16)  # 档3 内 → 21d 窗口不动
    _seed_qcl(temp_db, rows=1, days_ago=30)  # 超窗口

    r = client.post("/api/maintenance/cleanup-quality-logs?dry_run=true")
    body = r.json()
    assert body["retention_days"] == 21
    assert body["rows_to_delete"] == 1


def test_dirty_report_cleanable_equals_out_window_band(client, temp_db):
    """「可清理行」(dirty-report) 与「超窗口档」(tiers) 必须同源恒等 —
    展示与执行两套数字正是 DEV-0318 想象契约的教训形态。"""
    _seed_qcl(temp_db, rows=5, days_ago=30)
    _seed_qcl(temp_db, rows=3, days_ago=1)

    d = client.get("/api/maintenance/dirty-report").json()["quality_check_logs"]
    t = client.get("/api/maintenance/quality-log-tiers?days=7").json()
    assert d["older_than_retention"] == 5
    assert d["retention_days"] == 21
    out_band = next(b for b in t["bands"] if not b["in_window"])
    assert d["older_than_retention"] == out_band["rows"]
