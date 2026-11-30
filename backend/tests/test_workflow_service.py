"""v0.8.10 P5 workflow 投影 / 漏斗 / 积压 service 测试.

断言意图 (Rule 9):
  - 投影必须按 id 逐表探测归属阶段, 并从种子向上下游行补齐链路;
    未知 ref 一律 404 语义 (WorkflowRefNotFound), 不得静默返回空链;
  - ref_type 是收窄条件: 传入阶段与真实归属不符时必须判未命中;
  - 漏斗三段各自的分母口径固定 (四域资讯 / confirmed 情报 / 非 dismissed 建议),
    分母为 0 时 rate 为 None 而非 0, 避免把「无样本」误报成「0% 转化」;
  - 积压必须反映链路缺口: 确认情报尚未沉淀知识/建议才算 pending, 补齐后归零。
"""
from __future__ import annotations

import pytest

from backend.repository.db import get_connection
from backend.services import intel_service
from backend.services.workflow_service import (
    PIPELINE_STAGES,
    WorkflowRefNotFound,
    WorkflowService,
)


@pytest.fixture(autouse=True)
def _isolated_db(temp_db):
    """每个用例独立临时 SQLite (全量 schema), 隔离真实库数据。"""
    return temp_db


def _hotspot(hotspot_id: str, *, intel_domain: str = "vulnerability") -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, intel_domain, ingested_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            hotspot_id,
            f"title-{hotspot_id}",
            "src",
            f"https://example.test/{hotspot_id}",
            "security",
            "2026-11-20T00:00:00+00:00",
            "2026-11-20T00:00:00+00:00",
            intel_domain,
            "2026-11-20T00:00:00+00:00",
        ),
    )
    conn.commit()


def _confirmed_intel(hotspot_id: str, *, severity: str = "high") -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id=hotspot_id,
        payload={"title": "CVE-2026-9999", "severity": severity},
    )
    return intel_service.confirm(item["id"])


def _insert_advice(intel_ref: str, advice_type: str = "protection") -> str:
    advice_id = f"adv-{advice_type}"
    conn = get_connection()
    conn.execute(
        "INSERT INTO advice_drafts (id, profile_ref, intel_ref, advice_type) "
        "VALUES (?, ?, ?, ?)",
        (advice_id, "prof-1", intel_ref, advice_type),
    )
    conn.commit()
    return advice_id


def test_projection_from_intel_fills_hotspot_and_chain() -> None:
    _hotspot("h1")
    intel = _confirmed_intel("h1")
    proj = WorkflowService().projection(intel["id"])

    assert proj["stage"] == "intel"
    assert proj["focus_id"] == intel["id"]
    chain = proj["chain"]
    assert len(chain) == len(PIPELINE_STAGES) == 8
    # 向上回填: 情报的锚点资讯必须出现且 present
    assert chain[0]["stage"] == "hotspot"
    assert chain[0]["present"] is True and chain[0]["id"] == "h1"
    assert chain[1]["present"] is True and chain[1]["id"] == intel["id"]
    assert chain[1]["status"] == "confirmed"
    assert chain[1]["extra"]["severity"] == "high"
    # 无知识 / 建议 / case / run / 产物, 全部 present=False
    assert all(node["present"] is False for node in chain[2:])
    assert proj["next_hint"] == "情报已确认: 可沉淀知识或生成场景化建议"


def test_projection_from_hotspot_fills_intel() -> None:
    _hotspot("h2")
    intel = _confirmed_intel("h2")
    proj = WorkflowService().projection("h2", ref_type="hotspot")

    assert proj["stage"] == "hotspot"
    assert proj["chain"][0]["present"] is True
    # 向下补齐: 资讯已有情报, 必须带出 intel 节点
    assert proj["chain"][1]["present"] is True
    assert proj["chain"][1]["id"] == intel["id"]


def test_projection_unknown_ref_raises() -> None:
    with pytest.raises(WorkflowRefNotFound):
        WorkflowService().projection("does-not-exist")


def test_projection_ref_type_mismatch_raises() -> None:
    """ref_type 收窄到 advice, 但 h3 实际是资讯 → 必须判未命中。"""
    _hotspot("h3")
    with pytest.raises(WorkflowRefNotFound):
        WorkflowService().projection("h3", ref_type="advice")


def test_funnel_rates_and_anchor_domain() -> None:
    # 两条四域资讯 + 一条 other 域资讯: 分母只算四域
    _hotspot("h4")
    _hotspot("h5")
    _hotspot("h6", intel_domain="other")
    intel = _confirmed_intel("h4")

    funnel = WorkflowService().funnel()
    stages = funnel["stages"]
    assert stages[0]["numerator"] == 1
    assert stages[0]["denominator"] == 2
    assert stages[0]["rate"] == 0.5
    # 情报已确认但尚未沉淀知识/建议
    assert stages[1]["numerator"] == 0
    assert stages[1]["denominator"] == 1
    assert stages[1]["rate"] == 0.0
    # 无建议 → 分母 0 → rate 必须为 None
    assert stages[2]["denominator"] == 0
    assert stages[2]["rate"] is None

    # 补一条建议后: 转化率升为 1.0, 建议升格率变为 0.0 (有分母)
    _insert_advice(intel["id"])
    funnel2 = WorkflowService().funnel()
    assert funnel2["stages"][1]["numerator"] == 1
    assert funnel2["stages"][1]["rate"] == 1.0
    assert funnel2["stages"][2]["numerator"] == 0
    assert funnel2["stages"][2]["denominator"] == 1
    assert funnel2["stages"][2]["rate"] == 0.0


def test_backlog_reflects_gaps_and_total() -> None:
    _hotspot("h7")
    intel = _confirmed_intel("h7")

    backlog = WorkflowService().backlog()
    pending = {item["key"]: item for item in backlog["items"]}
    assert set(pending) == {
        "pending_intel",
        "pending_advice",
        "open_cases",
        "running_runs",
    }
    # 确认情报无知识/建议 → 计入 pending_intel, 最老年龄有值
    assert pending["pending_intel"]["count"] == 1
    assert pending["pending_intel"]["oldest_ref"] == intel["id"]
    assert pending["pending_intel"]["oldest_age_hours"] is not None
    assert pending["pending_advice"]["count"] == 0
    assert pending["pending_advice"]["oldest_ref"] is None
    assert backlog["total_in_flight"] == 1

    # 补上建议后: pending_intel 归零, pending_advice 记 1
    _insert_advice(intel["id"])
    backlog2 = WorkflowService().backlog()
    pending2 = {item["key"]: item for item in backlog2["items"]}
    assert pending2["pending_intel"]["count"] == 0
    assert pending2["pending_advice"]["count"] == 1
    assert backlog2["total_in_flight"] == 1