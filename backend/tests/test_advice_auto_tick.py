"""B2 advice_auto_tick (推手链路第二段) 单测。

断言意图 (Rule 9):
  - 每轮只处理 interest 加权后 top≤10 —— 一次 tick 不得烧穿 LLM 配额;
  - 兴趣引擎不可用 → 退回上游「最近优先」原序, 链路不停摆 (R2 可见降级);
  - ``generate_for_intel`` 返回 ``[]`` = 成功但已去重 / 无匹配画像, 不计失败
    (否则正常的第二轮 tick 会被误判成熔断);
  - 连续 3 次失败 → 本 tick 熔断且不再尝试剩余候选, 任一次成功清零计数。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

import backend.services.intel_service as intel_service
from backend.repository.settings_repo import SettingsRepository
from backend.scheduler.jobs import maintenance
from backend.services import advice_service

_FAIL_KEY = maintenance._ADVICE_TICK_FAIL_KEY


def _items(n: int) -> list[dict]:
    return [
        {
            "id": f"i{idx}",
            "intel_domain": "vulnerability" if idx % 2 == 0 else "compliance",
            "confidence": 0.5,
            "match_score": 0.0,
        }
        for idx in range(n)
    ]


def _patch_candidates(monkeypatch, items: list[dict]) -> None:
    """绕开 DB 候选装配, 只验 tick 自身的排序/熔断语义。"""
    monkeypatch.setattr(
        maintenance, "_recent_confirmed_intel", lambda *_a, **_k: list(items)
    )
    monkeypatch.setattr(maintenance, "_rank_by_interest", lambda its: list(its))


def test_rank_by_interest_applies_domain_boost_and_caps_top(monkeypatch) -> None:
    class _Engine:
        def get_boost_map(self) -> dict[str, float]:
            return {"vulnerability": 1.3, "compliance": 0.5}

    monkeypatch.setattr(
        "backend.services.interest_engine_service.InterestEngineService", lambda: _Engine()
    )

    ranked = maintenance._rank_by_interest(_items(14))

    assert maintenance._ADVICE_TICK_TOP == 10
    assert len(ranked) == 10
    # 高 boost 域排前, 低 boost 域被截断
    assert all(it["intel_domain"] == "vulnerability" for it in ranked[:7])
    assert all(it["intel_domain"] == "compliance" for it in ranked[7:])


def test_rank_by_interest_degrades_to_default_order(monkeypatch) -> None:
    def _boom():
        raise RuntimeError("interest unavailable")

    monkeypatch.setattr("backend.services.interest_engine_service.InterestEngineService", _boom)

    ranked = maintenance._rank_by_interest(_items(12))

    assert [it["id"] for it in ranked] == [f"i{n}" for n in range(10)]


def test_recent_confirmed_intel_filters_status_and_window(temp_db, monkeypatch) -> None:
    """候选只取 confirmed 且活跃时间 (updated_at, 缺失回退 created_at) 在窗口内。"""
    now = datetime.now(timezone.utc).isoformat()
    stale = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
    captured: dict = {}

    def _fake_list_items(**kwargs):
        captured.update(kwargs)
        return {"items": [
            {"id": "fresh", "updated_at": now},
            {"id": "stale", "updated_at": stale},
            {"id": "by-created", "updated_at": None, "created_at": now},
        ]}

    monkeypatch.setattr(intel_service, "list_items", _fake_list_items)

    picked = maintenance._recent_confirmed_intel(24)

    assert captured == {"status": "confirmed", "limit": 200}
    assert [p["id"] for p in picked] == ["fresh", "by-created"]


def test_run_advice_tick_breaks_after_three_consecutive_failures(temp_db, monkeypatch) -> None:
    _patch_candidates(monkeypatch, _items(6))
    seen: list[str] = []

    def _fail(intel_ref, **_kw):
        seen.append(intel_ref)
        return None

    monkeypatch.setattr(advice_service, "generate_for_intel", _fail)

    result = maintenance._run_advice_tick()

    assert seen == ["i0", "i1", "i2"]  # 第 3 次失败即熔断, i3..i5 不再尝试
    assert result["attempted"] == 3
    assert result["generated"] == 0
    assert result["fail_count"] == 3
    assert SettingsRepository().get(_FAIL_KEY) == 3


def test_run_advice_tick_success_clears_fail_streak(temp_db, monkeypatch) -> None:
    SettingsRepository().set(_FAIL_KEY, 2)
    _patch_candidates(monkeypatch, _items(2))
    monkeypatch.setattr(
        advice_service, "generate_for_intel", lambda ref, **_kw: [{"id": f"a-{ref}"}]
    )

    result = maintenance._run_advice_tick()

    assert result["generated"] == 2
    assert result["fail_count"] == 0
    assert SettingsRepository().get(_FAIL_KEY) == 0


def test_run_advice_tick_counts_exception_as_failure(temp_db, monkeypatch) -> None:
    """generate_for_intel 抛异常并入失败计数 (不让单条炸掉整轮)。"""
    _patch_candidates(monkeypatch, _items(5))
    seen: list[str] = []

    def _raise(intel_ref, **_kw):
        seen.append(intel_ref)
        raise RuntimeError("llm down")

    monkeypatch.setattr(advice_service, "generate_for_intel", _raise)

    result = maintenance._run_advice_tick()

    assert seen == ["i0", "i1", "i2"]
    assert result["fail_count"] == 3


def test_run_advice_tick_empty_list_is_dedup_skip_not_failure(temp_db, monkeypatch) -> None:
    _patch_candidates(monkeypatch, _items(4))
    monkeypatch.setattr(advice_service, "generate_for_intel", lambda ref, **_kw: [])

    result = maintenance._run_advice_tick()

    assert result == {
        "candidates": 4, "attempted": 4, "generated": 0, "fail_count": 0,
    }
    assert SettingsRepository().get(_FAIL_KEY) == 0


def test_run_advice_tick_skips_round_when_circuit_open(temp_db, monkeypatch) -> None:
    SettingsRepository().set(_FAIL_KEY, maintenance._ADVICE_TICK_FAIL_LIMIT)

    def _never(*_a, **_k):  # pragma: no cover - 熔断后不得触达
        raise AssertionError("熔断开启时不得再取候选/生成")

    monkeypatch.setattr(maintenance, "_recent_confirmed_intel", _never)
    monkeypatch.setattr(advice_service, "generate_for_intel", _never)

    result = maintenance._run_advice_tick()

    assert result["skipped"] == "circuit_open"
    assert result["generated"] == 0


@pytest.mark.asyncio
async def test_advice_auto_tick_job_swallows_tick_crash(temp_db, monkeypatch) -> None:
    """tick 内部异常不得冒泡到调度器 (一次坏轮不影响后续调度)。"""

    def _crash():
        raise RuntimeError("db locked")

    monkeypatch.setattr(maintenance, "_run_advice_tick", _crash)

    await maintenance.advice_auto_tick_job()  # 不抛
