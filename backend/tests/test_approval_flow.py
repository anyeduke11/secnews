"""v0.11.0 B2 FR-5 审批一屏六步流测试 (approval_flow_service + approval_flow_api)。

断言意图 (PRD FR-5 / spec §3.3):
  - 单屏走全链: 六步从 draft advice 一路到 plan approved, 全程无第 2 屏;
  - 三态派生: flow_state 纯读库, 刷新可恢复 (done/ready/pending 与库内实况一致);
  - 审计留痕 100%: 每步成功与业务失败都落 audit_log (flow.stepN.*);
  - 证据诚实: 锚定情报先登记 v1_materials 台账再作 evidence 引用, 不编造 hash;
  - 前置未满足 → ApprovalFlowError(409), 不静默跳步; escalate 端点退役 410;
  - LLM 降级 (ExecutionPlanGenerationError=HotspotException) 端点原语义透传。
"""
from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.exceptions import register_exception_handlers
from backend.repository.advice_repo import AdviceRepository
from backend.repository.db import get_connection
from backend.services import advice_service, intel_service, org_profile_service
from backend.services import approval_flow_service as flow
from backend.services.action_service import ActionService
from backend.services.judgment_service import JudgmentService


# --------------------------------------------------------------------------- #
# 种子与 canned
# --------------------------------------------------------------------------- #
def _seed_advice() -> str:
    org_profile_service.create_profile(
        name="某银行", industry="金融", tech_stack=["nginx 1.25"],
        compliance_obligations=["等保2.0"],
    )
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-flow",
        payload={"summary": "nginx 1.25 存在高危缺陷",
                 "title": "nginx 高危缺陷通报"},
    )
    intel_service.confirm(item["id"], source="human")
    created = advice_service.generate_for_intel(
        item["id"],
        ai_caller=lambda p: (
            '{"protection": {"items": ["升级 nginx"], "rationale": "受影响版本"}}'
        ),
    )
    assert created and len(created) == 1
    return created[0]["id"]


def _digest_of(advice_id: str) -> tuple[str, str]:
    """返回 (material_id=intel_ref, sha 台账 hash)。"""
    advice = AdviceRepository().get(advice_id)
    mat_id = str(advice["intel_ref"])
    intel_row = get_connection().execute(
        "SELECT * FROM intel_items WHERE id = ?", (mat_id,)
    ).fetchone()
    payload = json.loads(dict(intel_row)["payload"])
    return mat_id, flow._sha(json.dumps(payload, ensure_ascii=False, sort_keys=True))


def _judgment_ai(material_id: str, digest: str):
    def caller(_self, _prompt: str) -> str:
        return json.dumps({
            "claim_type": "finding",
            "claim": "## 影响\n该缺陷影响核心网关",
            "conditions": "适用于生产",
            "confidence": "high",
            "evidence_refs": [
                {"material_id": material_id, "hash": digest, "quote": "原文片段"},
            ],
            "counter_evidence_refs": [],
            "unknowns": ["待评估范围"],
        })
    return caller


def _action_ai(_self, _prompt: str) -> str:
    return json.dumps({
        "plan": "# Plan\n1. 升级\n2. 验证",
        "expected_artifacts": ["checklist", "report"],
        "success_criteria": "升级完成 + 验证通过",
        "tool_versions": {"patcher": "1.0"},
        "unknowns": ["缺文档"],
    })


def _patch_ai(monkeypatch, advice_id: str) -> None:
    mat_id, digest = _digest_of(advice_id)
    monkeypatch.setattr(JudgmentService, "_call_ai", _judgment_ai(mat_id, digest))
    monkeypatch.setattr(ActionService, "_call_ai", _action_ai)


# --------------------------------------------------------------------------- #
# 全链 (service 层, 真实状态机)
# --------------------------------------------------------------------------- #
def test_full_chain_six_steps(temp_db, monkeypatch) -> None:
    advice_id = _seed_advice()
    _patch_ai(monkeypatch, advice_id)

    st = flow.flow_state(advice_id)
    assert [s["key"] for s in st["steps"]] == list(flow.STEP_KEYS)
    assert st["steps"][0]["status"] == "ready"
    assert st["steps"][1]["status"] == "pending"

    # ① adopt: 真实 confirm + escalate → 真实 Case
    r1 = flow.advance(advice_id, "adopt")
    assert r1["ok"] and r1["artifact"]["type"] == "case"
    case_id = r1["artifact"]["id"]
    assert case_id and case_id != advice_id  # Case ULID, 非草稿主键 (R2-N1 语义)

    # ② case 回执: 校验式步, 无独立写
    r2 = flow.advance(advice_id, "case")
    assert r2["artifact"]["id"] == case_id

    # ③ judgment: 生成 (draft) → 发布 (published) 一步完成
    r3 = flow.advance(advice_id, "judgment")
    assert r3["artifact"]["type"] == "judgment" and "published" in r3["detail"]
    jrow = get_connection().execute(
        "SELECT status, case_id FROM v1_judgments WHERE id = ?",
        (r3["artifact"]["id"],),
    ).fetchone()
    assert jrow["status"] == "published" and jrow["case_id"] == case_id
    # 证据台账真实登记且 hash 可回溯 (非编造)
    mat_id, digest = _digest_of(advice_id)
    mrow = get_connection().execute(
        "SELECT content_hash FROM v1_materials WHERE id = ?", (mat_id,)).fetchone()
    assert mrow and mrow["content_hash"] == digest

    # ④ action: 生成 (planned) → 审批 (approved)
    r4 = flow.advance(advice_id, "action")
    assert "approved" in r4["detail"]

    # ⑤ run: start + plan 起草 (LLM 由测试注入 canned, 生产走 ai_hub)
    from backend.services.execution_plan import generator as gen
    from backend.services.execution_plan.service import ExecutionPlanService

    def _fake_draft(*, run_id: str, action: dict, submitted_by: str) -> dict:
        return ExecutionPlanService().submit(
            run_id,
            {"commands": [["python", "scripts/cve_brief.py", "--cve", "CVE-2026-1"]],
             "writable_paths": ["output/"], "readable_paths": ["materials/"],
             "network": [], "command_timeout_sec": 120, "total_timeout_sec": 900,
             "output_artifact": {"kind": "report", "title": "brief",
                                  "acceptance_notes": "含影响面"}},
            submitted_by=submitted_by, source="ai_draft",
        )
    monkeypatch.setattr(gen, "generate_plan_draft", _fake_draft)
    r5 = flow.advance(advice_id, "run")
    assert r5["artifact"]["type"] == "run" and "draft" in r5["detail"]

    # ⑥ plan 审批
    r6 = flow.advance(advice_id, "plan")
    assert "approved" in r6["detail"]

    st2 = flow.flow_state(advice_id)
    assert all(s["status"] == "done" for s in st2["steps"]), st2["steps"]
    assert st2["case_id"] == case_id and st2["run_id"] == r5["artifact"]["id"]

    # 审计留痕 100%: 每步 flow.stepN.*.done
    actions = [r["action"] for r in get_connection().execute(
        "SELECT action FROM audit_log WHERE target = ? ORDER BY id",
        (f"advice:{advice_id}",),
    ).fetchall()]
    for n, key in enumerate(flow.STEP_KEYS, start=1):
        assert f"flow.step{n}.{key}.done" in actions, (n, key, actions)


def _chain_to_step5(temp_db, monkeypatch) -> tuple[str, dict]:
    """把六步链推进到 ⑤ 完成 (run+plan draft), 返回 (advice_id, 各步 artifact)。"""
    advice_id = _seed_advice()
    _patch_ai(monkeypatch, advice_id)
    from backend.services.execution_plan import generator as gen
    from backend.services.execution_plan.service import ExecutionPlanService

    def _fake_draft(*, run_id: str, action: dict, submitted_by: str) -> dict:
        return ExecutionPlanService().submit(
            run_id,
            {"commands": [["true"]], "writable_paths": ["output/"],
             "readable_paths": ["materials/"], "network": [],
             "command_timeout_sec": 60, "total_timeout_sec": 300,
             "output_artifact": {"kind": "report", "title": "t",
                                  "acceptance_notes": "n"}},
            submitted_by=submitted_by, source="ai_draft",
        )
    monkeypatch.setattr(gen, "generate_plan_draft", _fake_draft)
    arts: dict = {}
    for s in ("adopt", "case", "judgment", "action", "run"):
        arts[s] = flow.advance(advice_id, s)["artifact"]
    return advice_id, arts


def test_terminal_states_honest_mapping(temp_db, monkeypatch) -> None:
    """复核 R1-P2/P5 回归: 真实终态 (succeeded/failed/rejected) 的三态映射诚实。"""
    advice_id, arts = _chain_to_step5(temp_db, monkeypatch)
    conn = get_connection()

    # action succeeded (真实 7 态终值, 非 completed) → ④ done (P2 误标 ready 的反证)
    conn.execute("UPDATE v1_actions SET status='succeeded' WHERE id=?",
                 (arts["action"]["id"],))
    steps = {s["key"]: s for s in flow.flow_state(advice_id)["steps"]}
    assert steps["action"]["status"] == "done" and steps["action"]["detail"] == "succeeded"

    # run failed → ⑤ 不得 done (P5)
    conn.execute("UPDATE v1_runs SET status='failed' WHERE id=?", (arts["run"]["id"],))
    steps = {s["key"]: s for s in flow.flow_state(advice_id)["steps"]}
    assert steps["run"]["status"] == "failed"
    # R2-①: ⑤步门同样拒绝 (action 回 running 态下 advance 不再放行终局 run)
    conn.execute("UPDATE v1_actions SET status='running' WHERE id=?",
                 (arts["action"]["id"],))
    with pytest.raises(flow.ApprovalFlowError, match="已终局"):
        flow.advance(advice_id, "run")

    # plan 信封 rejected → ⑥ failed 且 advance 抛错 (P5 误导按钮反证)
    import json as _json
    row = conn.execute("SELECT execution_plan_json FROM v1_runs WHERE id=?",
                       (arts["run"]["id"],)).fetchone()
    env = _json.loads(row["execution_plan_json"])
    env["status"] = "rejected"
    conn.execute("UPDATE v1_runs SET execution_plan_json=? WHERE id=?",
                 (_json.dumps(env), arts["run"]["id"]))
    steps = {s["key"]: s for s in flow.flow_state(advice_id)["steps"]}
    assert steps["plan"]["status"] == "failed"
    with pytest.raises(flow.ApprovalFlowError):
        flow.advance(advice_id, "plan")

    # judgment retracted → ③ failed + advance 抛错不假 done (P5)
    conn.execute("UPDATE v1_judgments SET status='retracted' WHERE id=?",
                 (arts["judgment"]["id"],))
    steps = {s["key"]: s for s in flow.flow_state(advice_id)["steps"]}
    assert steps["judgment"]["status"] == "failed"
    with pytest.raises(flow.ApprovalFlowError, match="不可发布"):
        flow.advance(advice_id, "judgment")


def test_rejected_action_blocks_and_audits(temp_db, monkeypatch) -> None:
    """复核 R1-P3 回归: 被拒 action 不得假 ok + 假 done 留痕。"""
    advice_id, arts = _chain_to_step5(temp_db, monkeypatch)
    get_connection().execute(
        "UPDATE v1_actions SET status='rejected' WHERE id=?", (arts["action"]["id"],))
    steps = {s["key"]: s for s in flow.flow_state(advice_id)["steps"]}
    assert steps["action"]["status"] == "failed"
    with pytest.raises(flow.ApprovalFlowError, match="已终局"):
        flow.advance(advice_id, "action")
    # ⑤ 同被前置挡住 (rejected ∉ approved/running)
    with pytest.raises(flow.ApprovalFlowError, match="先完成④"):
        flow.advance(advice_id, "run")
    audits = [r["action"] for r in get_connection().execute(
        "SELECT action FROM audit_log WHERE target = ? AND action LIKE 'flow.step4%'",
        (f"advice:{advice_id}",),
    ).fetchall()]
    assert "flow.step4.action.failed" in audits
    assert audits.count("flow.step4.action.done") == 1  # 仅 ④ 正常推进那一次


def test_step_order_enforced(temp_db, monkeypatch) -> None:
    """前置未满足 → 409 业务拒绝, 不静默跳步。"""
    advice_id = _seed_advice()
    with pytest.raises(flow.ApprovalFlowError) as ei:
        flow.advance(advice_id, "judgment")
    assert ei.value.status == 409 and "先完成①" in ei.value.reason
    with pytest.raises(flow.ApprovalFlowError):
        flow.advance(advice_id, "plan")


def test_failed_step_audited(temp_db, monkeypatch) -> None:
    """步失败同样留痕 flow.stepN.*.failed (验收: 每步审计 100%)。"""
    advice_id = _seed_advice()
    with pytest.raises(flow.ApprovalFlowError):
        flow.advance(advice_id, "judgment")
    rows = get_connection().execute(
        "SELECT action FROM audit_log WHERE target = ?", (f"advice:{advice_id}",),
    ).fetchall()
    assert any(r["action"] == "flow.step3.judgment.failed" for r in rows)


def test_adopt_retry_semantics(temp_db, monkeypatch) -> None:
    """adopt 失败 (ok=False) → 步失败带原 error, advice 保持 confirmed (AC-09)。"""
    advice_id = _seed_advice()
    monkeypatch.setattr(advice_service, "adopt", lambda _id: {
        "ok": False, "phase": "escalate", "retry": True,
        "error": "case service unavailable", "advice": {},
    })
    with pytest.raises(flow.ApprovalFlowError) as ei:
        flow.advance(advice_id, "adopt")
    assert "case service unavailable" in ei.value.reason


# --------------------------------------------------------------------------- #
# API 层
# --------------------------------------------------------------------------- #
@pytest.fixture()
def client(temp_db):
    from backend.api import advice_api, approval_flow_api

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(advice_api.router)
    app.include_router(approval_flow_api.router)
    return TestClient(app)


def test_flow_endpoint_get(client) -> None:
    advice_id = _seed_advice()
    r = client.get(f"/api/v1/advice/{advice_id}/flow")
    assert r.status_code == 200
    body = r.json()
    assert body["version"] and len(body["steps"]) == 6
    assert body["steps"][0]["label"].startswith("①")


def test_flow_endpoint_errors(client) -> None:
    assert client.get("/api/v1/advice/ADV-MISSING/flow").status_code == 404
    advice_id = _seed_advice()
    r = client.post(f"/api/v1/advice/{advice_id}/flow/advance",
                    json={"step": "bogus"})
    assert r.status_code == 400


def test_escalate_retired_410(client) -> None:
    advice_id = _seed_advice()
    r = client.post(f"/api/v1/advice/{advice_id}/escalate")
    assert r.status_code == 410
    # 全局 handler 扁平化错误体 (D13): code/message 平铺, 非 FastAPI 默认 detail 嵌套
    assert r.json()["code"] == "E_RETIRED"


def test_advance_endpoint_success_shape(client, monkeypatch) -> None:
    advice_id = _seed_advice()
    r = client.post(f"/api/v1/advice/{advice_id}/flow/advance",
                    json={"step": "adopt"})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["step"] == "adopt"
    assert body["flow"]["steps"][0]["status"] == "done"
