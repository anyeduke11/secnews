"""intel_extraction job 返回可观测 metrics (job_runs.meta_json) 的守卫测试。

背景 (审计 2026-12-22 FR-3 供给盲区): 该 job 连续多轮 ok 但零产出, 因函数返回
None → ``@instrument_job`` 不写 meta_json, 「ok=没东西可做」与「ok=提取了 N 条」
在 job_runs 里完全无法区分。本测试锁定返回值契约:
  - 无可提取资讯 → outcome='no_candidates' (不是崩溃、也不是有产出)
  - draft 队列背压 → outcome='queue_full'
  - 有候选并建草案 → created/confirmed 计数 + outcome='extracted'
业务逻辑回退 (重新 return None) 时本测试失败。
"""
from __future__ import annotations

import pytest

from backend.scheduler.jobs import maintenance


@pytest.mark.asyncio
async def test_no_candidates_returns_metrics_not_none(monkeypatch):
    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)

    from backend.services import intel_service

    monkeypatch.setattr(
        intel_service, "list_hotspot_candidates", lambda **_: []
    )

    result = await maintenance.intel_extraction_job()

    assert isinstance(result, dict), "job 必须返回 dict 才能落 job_runs.meta_json"
    assert result["outcome"] == "no_candidates"
    assert result["candidates"] == 0
    assert result["created"] == 0


@pytest.mark.asyncio
async def test_extracted_metrics_recorded(temp_db, monkeypatch):
    from backend.repository import db

    conn = db.get_connection()
    for hid in ("h1", "h2"):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", f"https://example.com/{hid}", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", "vulnerability", "allowed"),
        )
    conn.commit()

    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)

    from backend.services import intel_service

    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_: [
            {"id": "h1", "gate_status": "allowed"},
            {"id": "h2", "gate_status": "allowed"},
        ],
    )
    monkeypatch.setattr(
        intel_service,
        "create_draft_from_hotspot",
        lambda hotspot, **_: {"id": f"it-{hotspot['id']}", "confidence": 0.95},
    )
    monkeypatch.setattr(intel_service, "confirm", lambda item_id, source="auto": True)

    result = await maintenance.intel_extraction_job()

    assert result["outcome"] == "extracted"
    assert result["candidates"] == 2
    assert result["created"] == 2
    assert result["confirmed"] == 2


@pytest.mark.asyncio
async def test_queue_full_backpressure_recorded(monkeypatch):
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 10)
    monkeypatch.setattr(maintenance, "_intel_draft_count", lambda: 50)

    result = await maintenance.intel_extraction_job()

    assert result["outcome"] == "queue_full"
    assert result["backlog"] == 50
    assert result["cap"] == 10


@pytest.mark.asyncio
async def test_crash_surfaces_as_errors_so_decorator_marks_failed(monkeypatch):
    # 异常必须被记为 errors>0 —— @instrument_job 据此把 job_runs.status 置 failed;
    # 否则外层吞异常 + 返回 dict 会被记成 status=ok (旧全绿假象重演)。
    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)

    from backend.services import intel_service

    def _boom(**_):
        raise RuntimeError("supply exploded")

    monkeypatch.setattr(intel_service, "list_hotspot_candidates", _boom)

    result = await maintenance.intel_extraction_job()

    assert result["outcome"] == "crashed"
    assert result.get("errors", 0) > 0
