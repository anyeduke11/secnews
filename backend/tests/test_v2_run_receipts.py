"""v0.9.0 V2 (K2 / v27) — run 回执落表 + 三件套口径。

「为什么」: K2 退出条件要求「一次行动 = run + artifact + receipt 三件套齐」且
`run_receipt_rate = 100%`。此前 run 侧只有 observability 审计流水 (不可按 run 聚合),
所以本文件必须钉住:
  1. 回执只在「artifact 已登记 + run 已 done」后落表, 且同 run 幂等 (一行);
  2. 失败 / 空产物的 run **不写**回执, 缺件在返回结果里显式可见 (不造空回执);
  3. ``run_receipt_stats`` 是退出条件的取证工具 — 数字必须与手工种下的行一致, 且
     全部由 SQL 聚合得出 (可在真实库上复跑)。
"""
from __future__ import annotations

import sys

import pytest

from backend.config import config
from backend.repository.run_receipt_repo import RunReceiptRepository
from backend.repository.run_repo import RunRepository
from backend.services.execution_runner import execute_and_settle
from backend.services.kpi_service import run_receipt_stats
from backend.services.run_service import RunService

_WS = "workspace/demo"


@pytest.fixture(autouse=True)
def _gates_on(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.extensions.is_extension_enabled", lambda _n: True)
    monkeypatch.setattr(config, "pi_executor_enabled", True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / _WS).mkdir(parents=True)
    return tmp_path


def _plan(code: str) -> dict:
    return {
        "status": "approved",
        "submitted_by": "tester",
        "plan": {
            "commands": [[sys.executable, "-c", code]],
            "writable_paths": ["out"],
            "readable_paths": ["."],
            "network": [],
            "output_artifact": {"kind": "report", "title": "receipt brief"},
        },
    }


def _seed_queued(action: str, **kw) -> str:
    return RunService().create_or_replay(
        action_id=action, idempotency_key=f"idem-{action}", attempt=1,
        protocol="pi", trigger_source=kw.get("trigger_source", "system"),
    )["run"]["id"]


def _receipts(run_id: str) -> list:
    return RunRepository()._c().execute(
        "SELECT * FROM v1_run_receipts WHERE run_id = ?", (run_id,)
    ).fetchall()


# ---------------------------------------------------------------------------
# 仓储幂等 + 拒绝空回执
# ---------------------------------------------------------------------------
def test_upsert_receipt_is_idempotent_per_run(temp_db) -> None:
    """同 run 重复写只留一行 (K2 计数不得被重放灌水), 内容列按最新覆盖。"""
    rid = _seed_queued("A" * 26)
    repo = RunReceiptRepository()

    first = repo.upsert_receipt(run_id=rid, artifact_id="art1", receipt_hash="h1",
                                executor="pi", summary="首写")
    second = repo.upsert_receipt(run_id=rid, artifact_id="art1", receipt_hash="h2",
                                 executor="pi", summary="重放后内容变了")

    rows = _receipts(rid)
    assert len(rows) == 1
    assert repo.count_for_run(rid) == 1
    assert rows[0]["receipt_hash"] == "h2" and rows[0]["summary"] == "重放后内容变了"
    # 首写 id / created_at 不漂移 (回执的出现时间是取证锚点)
    assert first["id"] == second["id"] == rows[0]["id"]
    assert rows[0]["created_at"] == first["created_at"]
    assert rows[0]["updated_at"] >= first["updated_at"]


def test_upsert_receipt_refuses_empty_pieces(temp_db) -> None:
    """缺 artifact_id / hash 一律抛 — 「有回执」不能靠空值凑数。"""
    repo = RunReceiptRepository()
    with pytest.raises(ValueError):
        repo.upsert_receipt(run_id="run-x", artifact_id="", receipt_hash="h")
    with pytest.raises(ValueError):
        repo.upsert_receipt(run_id="run-x", artifact_id="art", receipt_hash="")
    assert repo.count_for_run("run-x") == 0


# ---------------------------------------------------------------------------
# 执行链: 成功写回执 / 失败不写
# ---------------------------------------------------------------------------
def test_success_path_writes_receipt_with_artifact_hash(temp_db) -> None:
    """三件套齐: run(succeeded) + artifact(v1_artifacts) + receipt(hash 对齐产物)。"""
    from backend.repository.artifact_repo import ArtifactRepository

    rid = _seed_queued("B" * 26)
    svc = RunService()
    svc.claim(rid, executor="pi")
    svc.start(rid)

    result = execute_and_settle(rid, _plan("print('回执正文')"), workspace=_WS)

    assert result.ok is True and result.missing == []
    art = ArtifactRepository().ids_by_run(rid)
    rows = _receipts(rid)
    assert len(rows) == 1
    row = dict(rows[0])
    assert row["run_id"] == rid and row["artifact_id"] == art[0]
    assert row["executor"] == "pi" and row["outcome"] == "done"
    # receipt_hash = artifact 内容 sha256 (见 migration 146 理由), 不是 boundary_hash
    assert row["receipt_hash"] == ArtifactRepository().get(art[0])["content_hash"]
    assert row["receipt_hash"] != result.boundary_hash
    assert "回执正文" in (row["summary"] or "")
    assert row["id"].startswith("rcpt_")


def test_empty_stdout_writes_no_receipt_and_lists_missing(temp_db) -> None:
    """ok 但 stdout 空 → 无 artifact 可回执: 必须显式 failed + 缺件清单, 不造空回执。"""
    rid = _seed_queued("C" * 26)
    svc = RunService()
    svc.claim(rid, executor="pi")
    svc.start(rid)

    result = execute_and_settle(rid, _plan("pass"), workspace=_WS)

    assert result.ok is False and result.reason_code == "E_ARTIFACT_EMPTY"
    assert result.missing == ["artifact", "receipt"]
    assert _receipts(rid) == []
    assert RunRepository().get(rid)["status"] == "failed"


def test_failed_command_writes_no_receipt(temp_db) -> None:
    rid = _seed_queued("D" * 26)
    svc = RunService()
    svc.claim(rid, executor="pi")
    svc.start(rid)

    result = execute_and_settle(rid, _plan("import sys; sys.exit(7)"), workspace=_WS)

    assert result.ok is False and "artifact" in result.missing
    assert "receipt" in result.missing
    assert _receipts(rid) == []


# ---------------------------------------------------------------------------
# 统计取证
# ---------------------------------------------------------------------------
def test_stats_counts_match_manually_seeded_rows(temp_db) -> None:
    """stats 六个数逐一对上手插入的行 (退出条件取证必须可复跑、可对账)。"""
    from datetime import datetime, timedelta, timezone

    conn = RunRepository()._c()
    now = datetime.now(timezone.utc)
    fresh = now.isoformat()
    old = (now - timedelta(hours=30)).isoformat()

    # r1: 窗口内 + pi 执行 + artifact + receipt → 全部计入
    # r2: 窗口内 + user 触发 + 有 artifact 无 receipt → 拉低 receipt_rate
    # r3: 窗口内 + agent 触发 + 什么都没有
    # r4: 30h 前 queued → 仍在 7 天窗内 (计入 runs_7d), 同时计入 queued_over_24h
    ids = {"r1": _seed_queued("E" * 26, trigger_source="system"),
           "r2": _seed_queued("F" * 26, trigger_source="user"),
           "r3": _seed_queued("G" * 26, trigger_source="agent")}
    conn.execute("UPDATE v1_runs SET executor='pi', created_at=? WHERE id=?",
                 (fresh, ids["r1"]))
    conn.execute("UPDATE v1_runs SET created_at=? WHERE id=?", (fresh, ids["r2"]))
    conn.execute("UPDATE v1_runs SET created_at=? WHERE id=?", (fresh, ids["r3"]))
    for tag, kind in (("r1", "report"), ("r2", "report")):
        conn.execute(
            "INSERT INTO v1_artifacts (id, run_id, kind, title, content_hash, format, "
            "status, created_at, updated_at) VALUES (?,?,?,?,?,?, 'pending', ?, ?)",
            (f"art-{tag}", ids[tag], kind, "t", f"hash-{tag}", "md", fresh, fresh))
    conn.execute(
        "INSERT INTO v1_run_receipts (id, run_id, artifact_id, executor, outcome, "
        "receipt_hash, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
        ("rcpt_r1", ids["r1"], "art-r1", "pi", "done", "hash-r1", fresh, fresh))
    stale_id = _seed_queued("H" * 26, trigger_source="system")
    conn.execute("UPDATE v1_runs SET created_at=? WHERE id=?", (old, stale_id))
    conn.commit()

    stats = run_receipt_stats(7)

    assert stats["runs_7d"] == 4          # r1~r3 + 30h 前的 r4 (仍落在 7 天窗内)
    assert stats["auto_run_7d"] == 3      # r1(system) + r3(agent) + r4(system); r2 user 除外
    assert stats["pi_executed_7d"] == 1   # 只有 r1 被引擎代跑
    assert stats["with_artifact"] == 2
    assert stats["with_receipt"] == 1
    assert stats["receipt_rate"] == pytest.approx(1 / 4, abs=1e-4)
    assert stats["queued_over_24h"] == 1
    assert stats["window_days"] == 7


def test_stats_empty_window_is_not_div_by_zero(temp_db) -> None:
    stats = run_receipt_stats(7)
    assert stats["runs_7d"] == 0 and stats["receipt_rate"] is None
    assert stats["auto_run_7d"] == 0 and stats["queued_over_24h"] == 0


def test_settle_helper_is_pure_sql_no_full_scan(temp_db) -> None:
    """取证工具必须是聚合查询 — 全表捞进 Python 数行数在真实库上不可复跑。"""
    import inspect

    body = inspect.getsource(run_receipt_stats)
    assert "COUNT(*)" in body and "fetchall()" not in body
