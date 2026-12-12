"""v0.9.0 V2 (K2) 自动执行 tick — queued+approved 全局枚举与派发纪律。

「为什么」: PRD §4 V2 退出条件要求「无 queued 悬挂 >24h」且行动由引擎代跑。
本文件钉住四条不能破的行为:
  1. 取数只认「queued 且信封 status=approved」—— L1 默认拒绝的审批语义不因自动化放宽;
  2. 两道闸 (feature gate / pi_executor_enabled) 任一关闭 → 整轮早退, 一行数据都不动;
  3. 单条异常不拖垮整轮 (继续下一条 + 计数), 且不把未认领的候选算成 attempted;
  4. 单轮批量上限存在 (节流 + 爆炸半径)。
"""
from __future__ import annotations

import sys

import pytest

from backend.config import config
from backend.repository.run_repo import RunRepository
from backend.scheduler.jobs.maintenance import (
    _RUN_AUTO_TICK_BATCH,
    _run_auto_execute_tick,
)
from backend.services.run_service import RunService

_ENVELOPE = {
    "status": "approved",
    "submitted_by": "tester",
    "plan": {
        "commands": [[sys.executable, "-c", "print('hi')"]],
        "writable_paths": ["out"],
        "readable_paths": ["."],
        "network": [],
        "output_artifact": {"kind": "report", "title": "auto brief"},
    },
}


@pytest.fixture(autouse=True)
def _executor_on(monkeypatch):
    """两道闸都放开 (与 v0.9.0 生产默认一致), 让用例默认走到派发分支。"""
    monkeypatch.setattr("backend.extensions.is_extension_enabled", lambda _n: True)
    monkeypatch.setattr(config, "pi_executor_enabled", True)


def _new_queued_run(tag: str, *, envelope: dict | None = _ENVELOPE,
                    trigger_source: str = "system") -> str:
    """建一条 queued run (可带/不带审批信封); envelope 走生产同一落列函数。"""
    run = RunService().create_or_replay(
        action_id=f"A{tag}" + "0" * (26 - len(tag) - 1),
        idempotency_key=f"idem-{tag}", attempt=1, protocol="pi",
        trigger_source=trigger_source,
    )["run"]
    if envelope is not None:
        RunRepository().set_execution_plan(
            run["id"], envelope, "b" * 64)
    return run["id"]


def _fake_settle(calls: list[tuple[str, dict, str | None]]):
    """假执行体: 记参数 → 写 artifact → finish(done)。不真起子进程。"""
    from backend.repository.artifact_repo import ArtifactRepository
    from backend.services.execution_runner import ExecutionResult
    from backend.services.execution_runner.runner import _materialize_artifact

    def _settle(run_id: str, envelope: dict, *, workspace: str | None = None,
                expected_hash: str | None = None):
        calls.append((run_id, envelope, workspace))
        _materialize_artifact(run_id, envelope, "自动执行产物")
        final = RunService().finish(run_id, outcome="done", result_excerpt="ok")
        assert ArtifactRepository().ids_by_run(run_id)
        return ExecutionResult(ok=True, boundary_hash=final.get("boundary_hash") or "")

    return _settle


# ---------------------------------------------------------------------------
# 全局 queued 枚举 (此前无此查询: list_by_action 强制 action_id)
# ---------------------------------------------------------------------------
def test_list_queued_with_approved_plan_only_returns_approved(temp_db) -> None:
    approved = _new_queued_run("ap")
    _new_queued_run("dr", envelope={**_ENVELOPE, "status": "draft"})
    _new_queued_run("rj", envelope={**_ENVELOPE, "status": "rejected"})
    _new_queued_run("np", envelope=None)

    rows = RunRepository().list_queued_with_approved_plan(10)
    assert [r["id"] for r in rows] == [approved]
    # 信封经 _row_to_dict 解析回 dict, job 直接用 row["execution_plan"]
    assert rows[0]["execution_plan"]["status"] == "approved"


def test_list_queued_respects_limit_and_terminal_state(temp_db) -> None:
    ids = [_new_queued_run(f"n{i}") for i in range(_RUN_AUTO_TICK_BATCH + 2)]
    svc = RunService()
    svc.claim(ids[0], executor="manual")   # claimed 不再是 queued
    got = RunRepository().list_queued_with_approved_plan(_RUN_AUTO_TICK_BATCH)
    assert [r["id"] for r in got] == ids[1:1 + _RUN_AUTO_TICK_BATCH]
    assert len(got) == _RUN_AUTO_TICK_BATCH


def test_list_queued_survives_malformed_json_row(temp_db) -> None:
    """坏 JSON 只让该行出局, 不得让整轮枚举抛错 (调度器每 10min 跑一次)。"""
    good = _new_queued_run("gd")
    bad = _new_queued_run("bd")
    RunRepository()._c().execute(
        "UPDATE v1_runs SET execution_plan_json = ? WHERE id = ?", ("{not json", bad))
    RunRepository()._c().commit()

    assert [r["id"] for r in RunRepository().list_queued_with_approved_plan(10)] == [good]


# ---------------------------------------------------------------------------
# tick 派发
# ---------------------------------------------------------------------------
def test_tick_pushes_two_approved_runs_to_terminal(temp_db, monkeypatch) -> None:
    calls: list = []
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _fake_settle(calls))
    ids = [_new_queued_run(f"t{i}") for i in range(2)]

    stats = _run_auto_execute_tick()

    assert stats == {"attempted": 2, "done": 2, "failed": 0, "skipped": 0}
    assert [c[0] for c in calls] == ids
    # workspace 走既有锁定根约定 (workspace/<project>/), 按 run 隔离
    assert [c[2] for c in calls] == [f"workspace/runs/{i}" for i in ids]
    # 信封原样传给执行体 (审批边界不被 job 改写)
    assert all(c[1]["status"] == "approved" for c in calls)
    for rid in ids:
        row = RunRepository().get(rid)
        assert (row["status"], row["outcome"], row["executor"]) == (
            "succeeded", "done", "pi")


def test_tick_skips_entirely_when_gate_closed(temp_db, monkeypatch) -> None:
    """gate 关 → 早退: 不查不认领, run 仍 queued (回滚即回到 v0.8.10 行为)。"""
    monkeypatch.setattr("backend.extensions.is_extension_enabled", lambda _n: False)
    calls: list = []
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _fake_settle(calls))
    rid = _new_queued_run("g1")

    stats = _run_auto_execute_tick()

    assert stats["skipped"] == 1 and stats["attempted"] == 0
    assert calls == []
    assert RunRepository().get(rid)["status"] == "queued"


def test_tick_skips_entirely_when_executor_switch_off(temp_db, monkeypatch) -> None:
    monkeypatch.setattr(config, "pi_executor_enabled", False)
    calls: list = []
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _fake_settle(calls))
    rid = _new_queued_run("s1")

    assert _run_auto_execute_tick()["skipped"] == 1
    assert calls == [] and RunRepository().get(rid)["status"] == "queued"


def test_tick_ignores_queued_without_approved_plan(temp_db, monkeypatch) -> None:
    """未审批 (draft) / 无信封的 queued run 一律不动 — 自动化不得绕过 L1 审批。"""
    calls: list = []
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _fake_settle(calls))
    draft = _new_queued_run("d1", envelope={**_ENVELOPE, "status": "draft"})
    noplan = _new_queued_run("p1", envelope=None)

    stats = _run_auto_execute_tick()

    assert stats == {"attempted": 0, "done": 0, "failed": 0, "skipped": 0}
    assert calls == []
    assert RunRepository().get(draft)["status"] == "queued"
    assert RunRepository().get(noplan)["status"] == "queued"


def test_tick_caps_batch_and_isolates_single_failure(temp_db, monkeypatch) -> None:
    """一条炸 (执行体抛异常) 不影响下一条; 停在 running 的run被显式判失败。"""
    ids = [_new_queued_run(f"c{i}") for i in range(_RUN_AUTO_TICK_BATCH + 1)]
    from backend.services.execution_runner import ExecutionResult

    def _settle(run_id: str, envelope: dict, *, workspace: str | None = None,
                expected_hash: str | None = None):
        if run_id == ids[0]:
            raise RuntimeError("boom")   # tick 须把它从 running 收口成 failed
        return ExecutionResult(ok=False, reason_code="E_COMMAND_FAILED", error="x")

    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _settle)

    stats = _run_auto_execute_tick()

    assert stats["attempted"] == _RUN_AUTO_TICK_BATCH
    assert stats["done"] == 0 and stats["failed"] == _RUN_AUTO_TICK_BATCH
    first = RunRepository().get(ids[0])
    assert (first["status"], first["outcome"]) == ("failed", "failed")
    assert "E_EXECUTOR_ABORT" in (first["error"] or "")
    assert RunRepository().get(ids[_RUN_AUTO_TICK_BATCH])["status"] == "queued"


def test_tick_reports_missing_pieces_when_not_ok(temp_db, monkeypatch) -> None:
    """执行体返回 ok=False → 该 run 计入 failed (三件套缺件由 runner 侧给出)。"""
    from backend.services.execution_runner import ExecutionResult

    rid = _new_queued_run("m1")
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle",
        lambda run_id, envelope, **_kw: ExecutionResult(
            ok=False, reason_code="E_ARTIFACT_EMPTY", error="空产物"),
    )

    assert _run_auto_execute_tick()["failed"] == 1
    assert RunRepository().get(rid)["executor"] == "pi"


# ---------------------------------------------------------------------------
# 注册面 (gate 归属 + 调度器接线)
# ---------------------------------------------------------------------------
def test_job_registered_under_agent_engine_gate() -> None:
    """job 必须挂 agent_engine 扩展: gate 回关即停摆 (否则关 gate 仍会真起子进程)。"""
    from backend.extensions import EXTENSION_JOBS, JOB_TO_EXTENSION

    assert "run_auto_execute_tick" in EXTENSION_JOBS["agent_engine"]
    assert JOB_TO_EXTENSION["run_auto_execute_tick"] == "agent_engine"


class _Recorder:
    """最小调度器替身: 只记 add_job, 不真起 APScheduler (避免测试里触发真任务)。"""

    def __init__(self) -> None:
        self.jobs: dict[str, object] = {}

    def add_job(self, func, trigger=None, id=None, name=None,
                replace_existing=False, **_kw) -> None:
        self.jobs[id] = (func, trigger)


def _registered_workflow_jobs() -> dict:
    from datetime import datetime, timezone

    from backend.scheduler.scheduler import HotspotScheduler

    sched = HotspotScheduler()
    rec = _Recorder()
    sched.scheduler = rec
    sched._register_workflow_jobs(datetime.now(tz=timezone.utc))
    return rec.jobs


def test_scheduler_registers_job_under_gate(temp_db) -> None:
    """调度器实注册: gate 开 → job 在册且间隔 600s; gate 关 → 整条 add_job 不发生。

    为什么实测而非读源码: 「加了函数但忘了 add_job」是本仓 job 的历史遗漏模式,
    EXTENSION_JOBS 登记与注册守卫两处必须同时成立。
    """
    jobs = _registered_workflow_jobs()
    assert "run_auto_execute_tick" in jobs
    _func, trigger = jobs["run_auto_execute_tick"]
    assert trigger.interval.total_seconds() == 600

    blocker = pytest.MonkeyPatch()
    # scheduler 模块级绑定了 is_extension_enabled, 必须打它自己的名字空间
    blocker.setattr("backend.scheduler.scheduler.is_extension_enabled", lambda _n: False)
    try:
        assert "run_auto_execute_tick" not in _registered_workflow_jobs()
    finally:
        blocker.undo()


# ---------------------------------------------------------------------------
# B2-FR-6 (DEV-0545): job 层返回结构化 dict —— instrument_job 据此落
# job_runs.meta_json。此前返回 None → run tick meta 316 条全 NULL (K2 缺口)。
# ---------------------------------------------------------------------------
def test_job_returns_structured_dict_for_meta(temp_db, monkeypatch) -> None:
    import asyncio

    from backend.scheduler.jobs import maintenance as mj

    calls: list = []
    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle", _fake_settle(calls))
    _new_queued_run("jm1")

    out = asyncio.run(mj.run_auto_execute_tick_job())

    assert isinstance(out, dict), "非 dict 返回 = instrument_job 不落 meta (回归)"
    assert {"attempted", "done", "failed", "skipped", "errors"} <= set(out)
    assert out["attempted"] == 1 and out["done"] == 1 and out["errors"] == 0


def test_job_business_failed_keeps_errors_zero(temp_db, monkeypatch) -> None:
    """单条 run 执行未成功 (业务 failed) ≠ job 错误: errors 保持 0,
    否则 job_runs 会被业务噪音刷红 (与 advice_tick fail_count 先例一致)。"""
    import asyncio

    from backend.scheduler.jobs import maintenance as mj
    from backend.services.execution_runner import ExecutionResult

    monkeypatch.setattr(
        "backend.services.execution_runner.execute_and_settle",
        lambda *a, **k: ExecutionResult(ok=False, reason_code="E_TEST",
                                        error="x", boundary_hash=""))
    _new_queued_run("jf1")

    out = asyncio.run(mj.run_auto_execute_tick_job())

    assert out == {"attempted": 1, "done": 0, "failed": 1, "skipped": 0,
                   "errors": 0}


def test_job_exception_path_returns_errors_one_not_raise(temp_db, monkeypatch) -> None:
    """tick 本体抛异常 → 返回 errors=1 的 dict 且不冒泡给调度器:
    instrument_job 据 errors 记 ok=False —— 既不吞成假成功也不炸循环。"""
    import asyncio

    from backend.scheduler.jobs import maintenance as mj

    def _boom() -> dict:
        raise RuntimeError("repo down")

    monkeypatch.setattr(mj, "_run_auto_execute_tick", _boom)

    out = asyncio.run(mj.run_auto_execute_tick_job())

    assert out["errors"] == 1
    assert "RuntimeError: repo down" in out["error"]
