"""knowledge_intake job 返回可观测 metrics (job_runs.meta_json) 的守卫测试。

背景 (自动化评审 A5 扩面 + 审计 2026-12-22 FR-3 供给盲区): 该 job 是 K1 主线
(已确认情报 → 知识 → wiki) 的唯一自动推进点, 但函数返回 None → ``@instrument_job``
不写 meta_json, 「ok=没东西可沉淀」与「ok=生成并发布了 N 条」在 job_runs 里完全
无法区分。本测试锁定返回值契约:
  - 无已确认情报可沉淀 → outcome='no_candidates'
  - 有候选并发布 → generated/published 计数 + outcome='published'
  - 幂等复跑 (候选已沉淀) → outcome='idempotent'
  - 单条失败 → outcome='crashed' + errors>0 (让 @instrument_job 记 status=failed,
    避免「crashed 仍记 ok」重演旧全绿假象)
业务逻辑回退 (重新 return None) 时本测试失败。
"""
from __future__ import annotations

import pytest

from backend.scheduler.jobs import maintenance


def _patch_tick(monkeypatch, stats):
    from backend.services import knowledge_intake_service

    monkeypatch.setattr(
        knowledge_intake_service,
        "run_publish_tick",
        lambda **_: stats,
    )
    return stats


@pytest.mark.asyncio
async def test_no_candidates_returns_metrics_not_none(monkeypatch):
    _patch_tick(monkeypatch, {
        "candidates": 0, "generated": 0, "published": 0, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 0,
        "failed": 0, "errors": [],
    })

    result = await maintenance.knowledge_intake_job()

    assert isinstance(result, dict), "job 必须返回 dict 才能落 job_runs.meta_json"
    assert result["outcome"] == "no_candidates"
    assert result["candidates"] == 0
    assert result["published"] == 0


@pytest.mark.asyncio
async def test_published_metrics_recorded(monkeypatch):
    _patch_tick(monkeypatch, {
        "candidates": 3, "generated": 3, "published": 2, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 1,
        "failed": 0, "errors": [],
    })

    result = await maintenance.knowledge_intake_job()

    assert result["outcome"] == "published"
    assert result["candidates"] == 3
    assert result["generated"] == 3
    assert result["published"] == 2


@pytest.mark.asyncio
async def test_idempotent_rerun_recorded(monkeypatch):
    _patch_tick(monkeypatch, {
        "candidates": 2, "generated": 0, "published": 0, "idempotent": 2,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 0,
        "failed": 0, "errors": [],
    })

    result = await maintenance.knowledge_intake_job()

    assert result["outcome"] == "idempotent"
    assert result["candidates"] == 2
    assert result["idempotent"] == 2


@pytest.mark.asyncio
async def test_crash_surfaces_as_errors_so_decorator_marks_failed(monkeypatch):
    _patch_tick(monkeypatch, {
        "candidates": 1, "generated": 0, "published": 0, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 0,
        "failed": 1, "errors": ["it-1: boom"],
    })

    result = await maintenance.knowledge_intake_job()

    assert result["outcome"] == "crashed"
    assert result.get("errors", 0) > 0
