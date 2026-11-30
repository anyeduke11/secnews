"""v0.8.10 P5 Watchdog 日报 service 测试.

断言意图 (Rule 9):
  - AI 可用 → source=watchdog 且正文含摘要; AI 不可用必须降级为确定性统计
    且正文首行标注降级 (FALLBACK_NOTICE), 不得静默产出一份「看起来正常」的空摘要;
  - 一天一期: 同日重新生成必须幂等返回既有行 (created=False), 不得出现
    同日两期或期号跳号;
  - backfill(days=5) 必须从 end_date 往前连续 5 期, period_no 单调递增 1..5,
    且重复回填不再新增 (owner 裁决 Q4=A: 允许回填补历史)。
"""
from __future__ import annotations

import pytest

from backend.services.workflow_brief_service import (
    FALLBACK_NOTICE,
    backfill,
    generate_daily,
    list_briefs,
)


@pytest.fixture(autouse=True)
def _isolated_db(temp_db):
    """每个用例独立临时 SQLite (全量 schema), 隔离真实库数据。"""
    return temp_db


def test_generate_daily_writes_watchdog_brief() -> None:
    brief = generate_daily(
        brief_date="2026-11-10", ai_caller=lambda prompt: "本期链路稳定, 无逾期。"
    )
    assert brief["created"] is True
    assert brief["source"] == "watchdog"
    assert brief["period_no"] == 1
    assert brief["brief_date"] == "2026-11-10"
    assert brief["id"] == "wb-2026-11-10"
    body = brief["body_md"]
    assert body.startswith("# 工作流日报 2026-11-10 (第 1 期)")
    assert "## 摘要" in body and "本期链路稳定" in body
    for section in ("## 链路漏斗", "## 在途积压", "## SLA", "## 当日动作"):
        assert section in body
    stats = brief["stats"]
    assert set(stats) >= {"brief_date", "funnel", "backlog", "sla", "today"}
    assert len(stats["funnel"]["stages"]) == 3


def test_generate_daily_is_idempotent_per_date() -> None:
    first = generate_daily(brief_date="2026-11-11", ai_caller=lambda p: "第一次")
    again = generate_daily(brief_date="2026-11-11", ai_caller=lambda p: "第二次")
    assert first["created"] is True
    assert again["created"] is False
    assert again["id"] == first["id"]
    assert again["period_no"] == first["period_no"]
    # 同日只有一期
    assert [b["brief_date"] for b in list_briefs(limit=10)] == ["2026-11-11"]


def test_generate_daily_falls_back_when_ai_fails() -> None:
    def _boom(prompt: str) -> str:
        raise RuntimeError("ai hub down")

    brief = generate_daily(brief_date="2026-11-12", ai_caller=_boom)
    assert brief["created"] is True
    assert brief["source"] == "deterministic"
    body = brief["body_md"]
    assert body.startswith(FALLBACK_NOTICE)
    assert "本期 AI 摘要不可用" in body
    # 降级也要保留确定性统计
    assert "## 链路漏斗" in body


def test_backfill_five_periods_then_idempotent() -> None:
    results = backfill(days=5, end_date="2026-11-20", ai_caller=lambda p: "回填")
    assert len(results) == 5
    assert all(r["created"] is True for r in results)
    assert [r["period_no"] for r in results] == [1, 2, 3, 4, 5]
    # Q4=A: 回填来源必须可区分于日常 watchdog (面板/审计据此判断是否为补录)
    assert all(r["source"] == "backfill" for r in results)
    assert [r["brief_date"] for r in results] == [
        "2026-11-16",
        "2026-11-17",
        "2026-11-18",
        "2026-11-19",
        "2026-11-20",
    ]

    # 重复回填同日 → 全部幂等, 不新增
    again = backfill(days=5, end_date="2026-11-20", ai_caller=lambda p: "回填")
    assert all(r["created"] is False for r in again)
    assert len(list_briefs(limit=10)) == 5