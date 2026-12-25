"""A8 (自动化评审 2026-12-25): observability 写失败不再静默.

背景 (DEV-0593): ``start_job_run`` 的 INSERT 失败 → return None →
``finish_job_run(None)`` 直接 return (只 UPDATE 不 INSERT) → 整轮 job 无行,
「执行了但没记录」的漏记通道不可见 (此前仅 log.debug, 生产 INFO 基线不落盘)。
本测试钉:
  1. start_job_run 写失败 → 返回 None 且 write_failures_snapshot() 计数 +1;
  2. 写成功路径不误计;
  3. /api/observability/summary 响应自带 write_failures 块 (暴露面)。
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import observability_records
from backend.api.middleware import TraceIDMiddleware
from backend.api.observability_router import router as obs_router
from backend.observability_records import (
    start_job_run,
    write_failures_snapshot,
)


class _BoomConn:
    def execute(self, *args, **kwargs):
        raise RuntimeError("db is locked (simmulat)")


def test_start_job_run_failure_is_counted(monkeypatch):
    before = write_failures_snapshot().get("start_job_run", 0)
    monkeypatch.setattr(observability_records, "get_connection", lambda: _BoomConn())

    rid = start_job_run("t", "t-a8-fail")

    assert rid is None
    assert write_failures_snapshot().get("start_job_run", 0) == before + 1


def test_start_job_run_success_does_not_count(temp_db):
    before = write_failures_snapshot().get("start_job_run", 0)

    rid = start_job_run("t", "t-a8-ok")

    assert rid is not None
    assert write_failures_snapshot().get("start_job_run", 0) == before


def test_summary_endpoint_surfaces_write_failures(temp_db):
    app = FastAPI()
    app.add_middleware(TraceIDMiddleware, exclude_paths=["/api/health"])
    app.include_router(obs_router)
    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.get("/api/observability/summary")
        assert r.status_code == 200, r.text[:200]
        data = r.json()
        assert "write_failures" in data
        assert isinstance(data["write_failures"], dict)
