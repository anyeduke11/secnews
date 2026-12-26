"""v0.8.6 P0-5: E4 misfire 声明 + run record 统一 + /api/ops/runs。

- E4: create_scheduler job_defaults 全量 misfire_grace_time=900 (58 job
  统一继承, 不再 55 个裸奔默认 1s 静默丢弃)
- A8②: intel_extraction / knowledge_intake 两个供给型 hourly job 显式覆盖为
  coalesce=False + misfire_grace_time=3600; 其他 job 保持 900s/合并
- run record 统一: ensure_instrumented 注册口幂等包装 + scheduler
  _ensure_run_records 对全部 job 换 func
- 丢弃→记录: EVENT_MISSED listener → record_missed_job_run (status=missed)
- /api/ops/runs: 失败优先列表 + 窗口 summary + stale_running 僵尸检测

验收 (PRD P0-5): 任一 job 失败 24h 内可在 UI 查到原因。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.ops_runs_api import router as ops_router
from backend.observability_records import record_missed_job_run
from backend.repository.db import get_connection
from backend.scheduler import jobs as jobs_mod
from backend.scheduler.scheduler import HotspotScheduler, create_scheduler

# ---------------------------------------------------------------------------
# E4: misfire 全量声明
# ---------------------------------------------------------------------------


def test_job_defaults_declare_misfire_grace() -> None:
    """E4: job_defaults 必须全量声明 misfire_grace_time (默认 1s 的静默丢弃修复)。"""
    defaults = create_scheduler()._job_defaults  # type: ignore[attr-defined]
    assert defaults.get("misfire_grace_time") == 900
    assert defaults.get("max_instances") == 1
    assert defaults.get("coalesce") is True


def test_started_job_inherits_grace_900() -> None:
    """E4 生效证明: start 后 pending job 从 job_defaults 填充 grace=900。

    (APScheduler 语义: undefined 选项在调度时才被 defaults 替换 —
    pending 阶段 hasattr 为 False, 必须启动后断言。)
    """
    import asyncio

    async def scenario() -> None:
        s = create_scheduler()

        async def dummy() -> None:
            return None

        s.add_job(dummy, trigger="interval", seconds=3600, id="x")
        s.start()
        try:
            assert s.get_jobs()[0].misfire_grace_time == 900
        finally:
            s.shutdown(wait=False)

    asyncio.run(scenario())


def test_misfire_overrides_are_limited_to_strict_hourly_jobs() -> None:
    """A8② 策略边界: 只有两个供给型 hourly job 可覆盖 misfire/coalesce。

    其他 add_job 继续继承 job_defaults=900s + coalesce=True; 若新增 per-job
    覆盖却没有显式纳入本白名单, 该用例会拦住, 避免静默重开补跑风暴或 E4 缺口。
    """
    import ast
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    paths = sorted((repo_root / "backend/scheduler").rglob("*.py"))
    policy_keys = ("coalesce", "misfire_grace_time", "max_instances")
    overrides: dict[str, dict[str, object]] = {}
    modify_offenders: list[tuple[str, str]] = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_job"
            ):
                kwargs = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                policy = {
                    key: ast.literal_eval(kwargs[key])
                    for key in policy_keys
                    if key in kwargs
                }
                if policy:
                    job_id = ast.literal_eval(kwargs["id"])
                    overrides[str(job_id)] = policy
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "modify_job"
            ):
                kwargs = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                for key in policy_keys:
                    if key in kwargs:
                        modify_offenders.append((path.name, key))

    assert overrides == {
        "intel_extraction": {
            "coalesce": False,
            "misfire_grace_time": 3600,
            "max_instances": 1,
        },
        "knowledge_intake": {
            "coalesce": False,
            "misfire_grace_time": 3600,
            "max_instances": 1,
        },
    }
    assert modify_offenders == [], (
        f"modify_job 不得绕过白名单修改调度策略: {modify_offenders}"
    )


# ---------------------------------------------------------------------------
# run record 统一: ensure_instrumented / _ensure_run_records
# ---------------------------------------------------------------------------


async def _plain_job() -> None:
    return None


def test_ensure_instrumented_wraps_plain_func() -> None:
    wrapped = jobs_mod.ensure_instrumented(_plain_job, "sm2_daily_push")
    assert wrapped is not _plain_job
    assert getattr(wrapped, "_instrument_job_type", None) == "sm2_daily_push"


def test_ensure_instrumented_sync_job_awaitable(temp_db) -> None:
    """DEV-0287 (D1): 同步 def job 被包装后必须可 await 且返回值正确。

    回归根因: sync def 直接进 async wrapper → `await coro()` 对 dict 抛
    `'dict' object can't be awaited` — legacy 双 job + knowledge_review_due
    生产 failed 200+ 条 (每 30/60min 必炸)。
    """
    import asyncio

    def _sync_job() -> dict:
        return {"ok": 1}

    wrapped = jobs_mod.ensure_instrumented(_sync_job, "legacy_promote_due")
    assert asyncio.iscoroutinefunction(wrapped)
    result = asyncio.run(wrapped())
    assert result == {"ok": 1}


def test_ensure_instrumented_sync_job_exception_recorded(temp_db) -> None:
    """同步 job 抛错 → wrapper 正常落 job_runs failed (而非误报 awaited 错)。"""
    import asyncio

    def _boom() -> dict:
        raise ValueError("sync boom")

    wrapped = jobs_mod.ensure_instrumented(_boom, "legacy_migrate_resume")
    try:
        asyncio.run(wrapped())
        raised = False
    except ValueError as e:
        raised = True
        assert str(e) == "sync boom"
    assert raised
    row = get_connection().execute(
        "SELECT status, error FROM job_runs WHERE job_type='legacy_migrate_resume' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert row is not None and row[0] == "failed" and "sync boom" in row[1]


def test_ensure_instrumented_idempotent() -> None:
    """已插桩的 job 不双重包装 (双重包装 = 一次执行写两行 job_runs)。"""
    once = jobs_mod.ensure_instrumented(_plain_job, "collect_all")
    twice = jobs_mod.ensure_instrumented(once, "collect_all")
    assert once is twice


def test_module_decorated_jobs_pass_through() -> None:
    """模块级 @instrument_job 的 job (如 telemetry_window_job) 原样通过。"""
    out = jobs_mod.ensure_instrumented(jobs_mod.telemetry_window_job, "telemetry_window")
    assert out is jobs_mod.telemetry_window_job


def test_ensure_run_records_swaps_all_funcs() -> None:
    """scheduler 注册口统一补插桩: 未装饰 job 的 func 被换成带标记的 wrapper。"""
    s = HotspotScheduler()
    s.scheduler = create_scheduler()
    s.scheduler.add_job(_plain_job, trigger="interval", seconds=60, id="plain_job")
    s._ensure_run_records()
    (job,) = s.scheduler.get_jobs()
    assert getattr(job.func, "_instrument_job_type", None) == "plain_job"


# ---------------------------------------------------------------------------
# v0.9.0 B-2: job 失败面如实 (errors>0 / 超时 / 启动对账)
# ---------------------------------------------------------------------------


def _last_run(job_type: str):
    return get_connection().execute(
        "SELECT status, error, meta_json FROM job_runs WHERE job_type = ? "
        "ORDER BY id DESC LIMIT 1",
        (job_type,),
    ).fetchone()


def test_job_dict_errors_marks_failed(temp_db) -> None:
    """job 返回 dict 且 errors>0 → status=failed (此前一律 ok, 掩盖内部失败)。"""
    import asyncio

    async def _partial_failure() -> dict:
        return {"ok": 3, "errors": 5}

    wrapped = jobs_mod.ensure_instrumented(_partial_failure, "quality_gate_probe")
    asyncio.run(wrapped())

    row = _last_run("quality_gate_probe")
    assert row is not None
    assert row["status"] == "failed"
    assert "5 sub-errors" in row["error"]
    # 失败 job 的指标 meta 仍要落库, 否则错误计数不可查
    assert '"errors": 5' in row["meta_json"]


def test_job_dict_zero_errors_keeps_ok(temp_db) -> None:
    """errors=0 或缺省 → 仍为 ok (不得把正常 job 误判失败)。"""
    import asyncio

    async def _clean() -> dict:
        return {"ok": 3, "errors": 0}

    wrapped = jobs_mod.ensure_instrumented(_clean, "clean_probe")
    asyncio.run(wrapped())
    row = _last_run("clean_probe")
    assert row is not None and row["status"] == "ok"


def test_job_timeout_marks_failed(temp_db, monkeypatch) -> None:
    """逐 job 硬超时: 卡死 job 以 failed 收尾, 不再永久 running。"""
    import asyncio

    monkeypatch.setattr(
        "backend.scheduler.jobs._runtime.JOB_TIMEOUT_SECONDS", 0.05
    )

    async def _hang() -> None:
        await asyncio.sleep(5)

    wrapped = jobs_mod.ensure_instrumented(_hang, "hang_probe")
    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(wrapped())

    row = _last_run("hang_probe")
    assert row is not None
    assert row["status"] == "failed"
    assert "TimeoutError" in row["error"]


def test_reconcile_interrupted_job_runs(temp_db) -> None:
    """启动对账: 进程中断残留的 running 行收尾为 failed, 且幂等。"""
    from backend.observability_records import reconcile_interrupted_job_runs

    conn = get_connection()
    conn.execute(
        "INSERT INTO job_runs (job_id, job_type, trace_id, started_at, status) "
        "VALUES ('collect_all-1', 'collect_all', NULL, ?, 'running')",
        (datetime.now(tz=timezone.utc).isoformat(),),
    )
    assert reconcile_interrupted_job_runs() >= 1

    row = _last_run("collect_all")
    assert row is not None
    assert row["status"] == "failed"
    assert "interrupted" in row["error"]
    # 幂等: 已无 running 行 → 0
    assert reconcile_interrupted_job_runs() == 0


# ---------------------------------------------------------------------------
# 丢弃 → 记录: EVENT_MISSED listener
# ---------------------------------------------------------------------------


class _FakeMissedEvent:
    """APScheduler JobExecutionEvent (EVENT_MISSED) 最小复刻。"""

    def __init__(self, job_id: str, scheduled_run_time: datetime):
        self.job_id = job_id
        self.scheduled_run_time = scheduled_run_time


def test_on_job_missed_records_job_run(temp_db) -> None:
    """E4 验收: 错过 grace 的 run 落 job_runs (status=missed), 不再静默丢弃。"""
    s = HotspotScheduler()
    scheduled = datetime.now(tz=timezone.utc) - timedelta(minutes=30)
    s._on_job_missed(_FakeMissedEvent("sm2_daily_push", scheduled))

    row = get_connection().execute(
        "SELECT job_type, status, started_at, error FROM job_runs "
        "WHERE job_type = 'sm2_daily_push'"
    ).fetchone()
    assert row is not None, "misfire 事件未落 job_runs (E4 静默丢弃未修)"
    assert row["status"] == "missed"
    assert row["started_at"] == scheduled.isoformat()
    assert "misfire" in row["error"]


def test_record_missed_job_run_tolerates_db_error(temp_db, monkeypatch) -> None:
    """观测写入吞错契约: DB 不可用时返回 None, 不抛异常。"""
    from backend.observability_records import get_connection as _gc

    def _boom():
        raise RuntimeError("db down")

    monkeypatch.setattr("backend.observability_records.get_connection", _boom)
    assert record_missed_job_run("x", "x-1", "2026-10-02T00:00:00+00:00") is None
    del _gc


# ---------------------------------------------------------------------------
# /api/ops/runs
# ---------------------------------------------------------------------------


@pytest.fixture()
def api_client(temp_db):
    app = FastAPI()
    app.include_router(ops_router)
    with TestClient(app) as c:
        yield c


def _seed_runs() -> None:
    """造 4 类 run: failed / missed / ok / stale running (2h 前)。"""
    now = datetime.now(tz=timezone.utc)
    conn = get_connection()
    rows = [
        # (job_type, status, started_at 偏移分, error)
        ("collect_all", "failed", -10, "RuntimeError: proxy timeout"),
        ("sm2_daily_push", "missed", -20, "misfire: ..."),
        ("collect_all", "ok", -5, None),
        ("kl_trigger_t1", "running", -180, None),  # stale (>2h)
    ]
    for jt, st, off_min, err in rows:
        conn.execute(
            "INSERT INTO job_runs (job_id, job_type, trace_id, started_at, "
            "status, duration_ms, error) VALUES (?, ?, NULL, ?, ?, ?, ?)",
            (f"{jt}-{off_min}", jt,
             (now + timedelta(minutes=off_min)).isoformat(), st,
             1000 if st == "ok" else None, err),
        )


def test_runs_failure_first_with_summary(api_client: TestClient) -> None:
    """默认失败优先: failed → missed 排前, summary 含四态计数 + stale_running。"""
    _seed_runs()
    r = api_client.get("/api/ops/runs")
    assert r.status_code == 200
    body = r.json()
    types = [x["job_type"] for x in body["runs"]]
    # failed 最先, missed 次之 (窗口内只有这两类被默认过滤)
    assert types[0] == "collect_all" and body["runs"][0]["status"] == "failed"
    assert types[1] == "sm2_daily_push" and body["runs"][1]["status"] == "missed"
    assert len(body["runs"]) == 2
    assert body["summary"] == {
        "ok": 1, "failed": 1, "missed": 1, "running": 1, "stale_running": 1,
    }


def test_runs_all_filter_and_job_type(api_client: TestClient) -> None:
    """status=all + job_type 精确过滤。"""
    _seed_runs()
    r = api_client.get("/api/ops/runs", params={"status": "all", "job_type": "collect_all"})
    body = r.json()
    assert all(x["job_type"] == "collect_all" for x in body["runs"])
    assert {x["status"] for x in body["runs"]} == {"failed", "ok"}


def test_runs_invalid_status_400(api_client: TestClient) -> None:
    assert api_client.get("/api/ops/runs", params={"status": "bogus"}).status_code == 400


def test_runs_empty_window(api_client: TestClient) -> None:
    """无记录窗口: 空列表 + 零 summary (面板空态)。"""
    r = api_client.get("/api/ops/runs")
    assert r.status_code == 200
    assert r.json()["runs"] == []
    assert r.json()["summary"]["failed"] == 0
