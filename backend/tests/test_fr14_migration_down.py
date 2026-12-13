"""FR-14② 守卫: 最近迁移 (151-161) 补 down + `up→down→up` 回归 0 fail。

PRD 验收: 「未解释立即 pass=0; up→down→up 回归 0 fail; …」(FR-14)。

约定 (db.py:414): ``*_down.sql`` 是手工回滚脚本, runner 绝不自动执行 —
本测试直接 executescript 模拟人工回滚链。原则:
- schema 变更 (151/153/154/158/159/160/161) down 真实可逆, 复原断言到列/表/索引级;
- 数据变更 (152/155/156/157) down 为 best-effort 标记回滚, 断言「可执行、
  不破坏、重放幂等」; 不可逆损失在 down 文件头注释如实登记。
161 (E2E D2 自愈重立) 额外单测条件补建语义, 见 test_161_recreates_missing_table。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.repository import db as db_mod

MIG = Path(db_mod.__file__).resolve().parent / "migrations"
RANGE = list(range(151, 162))


def _up(n: int) -> Path:
    hits = [f for f in MIG.glob(f"{n}_*.sql") if not f.stem.endswith("_down")]
    assert len(hits) == 1, f"迁移 {n} up 文件应恰 1 个, 实得 {hits}"
    return hits[0]


def _down(n: int) -> Path:
    p = _up(n).with_name(_up(n).stem + "_down.sql")
    assert p.exists(), f"缺 down 文件: {p.name} (FR-14② 要求 151-161 全补)"
    return p


def _state(conn: sqlite3.Connection) -> dict:
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    indexes = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
    cols = {}
    for t in ("hotspots", "advice_drafts", "intel_items"):
        if t in tables:
            cols[t] = {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}
    return {"tables": tables, "indexes": indexes, "cols": cols}


@pytest.fixture()
def migrated() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    db_mod.apply_migrations(conn)  # 真实迁移链 001→161 全量
    yield conn
    conn.close()


def test_all_down_files_exist():
    """防回潮: 151-161 每个 up 必须配 down (手工回滚脚本纪律)。"""
    for n in RANGE:
        _down(n)


def test_up_down_up_roundtrip_schema(migrated: sqlite3.Connection) -> None:
    """核心回归: 全量 up → 逆序 down → 再 up, 0 fail 且 schema 快照复原。"""
    s0 = _state(migrated)
    # 关键存在性预检 (防止空快照假通过); 注意 153 已把 command_log DROP,
    # 全链后 fresh 库本就没有它 — 恰由「153 down 重建 → 再 up 又删」验证闭环
    assert "quality_check_logs_archive" in s0["tables"]
    assert "command_log" not in s0["tables"]
    assert {"gate_status", "enrich_status"} <= s0["cols"]["hotspots"]
    assert {"low_relevance", "provider"} <= s0["cols"]["advice_drafts"]
    assert "status_source" in s0["cols"]["intel_items"]

    for n in reversed(RANGE):
        migrated.executescript(_down(n).read_text(encoding="utf-8"))

    s1 = _state(migrated)
    assert "quality_check_logs_archive" not in s1["tables"]
    assert "command_log" in s1["tables"]  # 153 down 重建
    assert not ({"gate_status", "enrich_status"} & s1["cols"]["hotspots"])
    assert not ({"low_relevance", "provider"} & s1["cols"]["advice_drafts"])
    assert "status_source" not in s1["cols"]["intel_items"]
    assert not {"idx_hotspots_gate_status", "idx_qcl_archive_time"} & s1["indexes"]

    for n in RANGE:
        migrated.executescript(_up(n).read_text(encoding="utf-8"))

    s2 = _state(migrated)
    assert s2["tables"] == s0["tables"]
    assert s2["indexes"] == s0["indexes"]
    assert s2["cols"] == s0["cols"]


def test_152_data_roundtrip_semantics(migrated: sqlite3.Connection) -> None:
    """152 数据语义: 同 URL 重复行 → up 去重留最优 → down no-op → 再 up 幂等。"""
    migrated.executescript(
        "INSERT INTO hotspots (id,title,source,url,category,published_at,fetched_at,"
        " quality_score) VALUES"
        " ('h1','t1','s','https://x.com/a','ai','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z',50),"
        " ('h2','t2','s','https://x.com/a','ai','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z',90),"
        " ('h3','t3','s','https://x.com/a','ai','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z',10);"
    )
    migrated.executescript(_up(152).read_text(encoding="utf-8"))
    rows = {r[0] for r in migrated.execute(
        "SELECT id FROM hotspots WHERE url='https://x.com/a'")}
    assert rows == {"h2"}, "去重应保留 quality_score 最高的 h2"
    migrated.executescript(_down(152).read_text(encoding="utf-8"))
    assert migrated.execute(
        "SELECT COUNT(*) FROM hotspots WHERE url='https://x.com/a'").fetchone()[0] == 1
    migrated.executescript(_up(152).read_text(encoding="utf-8"))
    assert migrated.execute(
        "SELECT COUNT(*) FROM hotspots WHERE url='https://x.com/a'").fetchone()[0] == 1


def test_wechat_chain_marker_roundtrip(migrated: sqlite3.Connection) -> None:
    """155→156→157 链: 停用标记写入后, 按序 down 应摘净标记且不再抛错。"""
    cs = migrated
    cs.execute(
        "INSERT INTO crawler_sources (name,category,url,status,enabled,media_kind,priority)"
        " VALUES ('微步在线','security','https://mp.weixin.qq.com/x','active',1,'web',83)"
    )  # 若 055 DDL 有必填列缺省, 由异常直接暴露, 不静默
    cs.executescript(_up(155).read_text(encoding="utf-8"))
    cs.executescript(_up(156).read_text(encoding="utf-8"))
    cs.executescript(_up(157).read_text(encoding="utf-8"))
    r = cs.execute("SELECT enabled, notes FROM crawler_sources WHERE name='微步在线'").fetchone()
    assert r[0] == 0 and "DEV-0533" in (r[1] or "")
    for n in (157, 156, 155):
        cs.executescript(_down(n).read_text(encoding="utf-8"))
    r = cs.execute(
        "SELECT enabled, status, notes FROM crawler_sources WHERE name='微步在线'").fetchone()
    assert r[0] == 1 and r[1] == "active", "155 down 应恢复启用"
    assert "DEV-053" not in (r[2] or ""), "回滚链必须摘净停用/恢复标记"


def test_161_recreates_missing_table(migrated: sqlite3.Connection) -> None:
    """E2E D2 语义: 表缺失 (活库漂移态) → 161 up 补建到 041 终态且 running 可写;
    表已存在 (健康态) → 重放 no-op 不毁数据。"""
    migrated.execute("INSERT INTO collection_runs (category, started_at, status)"
                     " VALUES ('ai', '2026-01-01T00:00:00', 'running')")
    migrated.executescript("DROP TABLE collection_runs;")
    migrated.executescript(_up(161).read_text(encoding="utf-8"))
    cols = {r[1] for r in migrated.execute("PRAGMA table_info(collection_runs)")}
    assert {"category", "started_at", "finished_at", "status",
            "item_count", "fallback_count", "error_msg"} <= cols
    migrated.execute("INSERT INTO collection_runs (category, started_at, status)"
                     " VALUES ('security', '2026-01-02T00:00:00', 'running')")  # CHECK 含 running
    idx = {r[0] for r in migrated.execute(
        "SELECT name FROM sqlite_master WHERE type='index'"
        " AND tbl_name='collection_runs'")}
    assert {"idx_runs_started", "idx_runs_category", "idx_runs_status_started"} <= idx
    # 健康态重放 no-op (数据不毁)
    migrated.executescript(_up(161).read_text(encoding="utf-8"))
    assert migrated.execute("SELECT COUNT(*) FROM collection_runs").fetchone()[0] == 1
