"""v0.11.0 B2 FR-5「审批一屏」六步流服务 (8 跳 → 1 屏)。

设计 (PRODUCT_DESIGN §3.3 / D15=b):
- 状态**从库中沿链派生** (advice→case→judgment→action→run→plan), 无会话态,
  刷新/重入可恢复; 每步三态 ready/done/failed (+pending 前置未满足)。
- 人工只保留决策闸按钮; 非决策动作按 spec「job 自动化承接」并入闸步:
  ① 确认并立项(adopt) ② 立项回执(纯校验) ③ 研判生成+发布 ④ 行动生成+审批
  ⑤ 发起 run + plan 起草 ⑥ 计划审批。
- 每步 `record_audit("web", "flow.stepN.<action>", target=锚点)` —— 决策证据
  100% 留痕 (audit_log, 与 execution_plan._audit 同型); 步失败原样带 reason,
  不吞不假成功。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

STEP_KEYS = ("adopt", "case", "judgment", "action", "run", "plan")
STEP_LABELS = {
    "adopt": "① 确认并立项", "case": "② 立项回执", "judgment": "③ 研判发布",
    "action": "④ 行动生成+审批", "run": "⑤ 发起 run", "plan": "⑥ 计划审批",
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _audit(step_no: int, action: str, target: str, detail: dict[str, Any]) -> None:
    from backend.observability_records import record_audit

    try:
        record_audit("web", f"flow.step{step_no}.{action}",
                     target=target, detail=dict(detail))
    except Exception:  # noqa: S110  # 审计写失败不阻断业务 (observability fail-soft 口径)
        pass


class ApprovalFlowError(Exception):
    """步执行的业务拒绝 (API 层按 status 映射, 带 step + reason)。"""

    def __init__(self, step: str, reason: str, status: int = 409) -> None:
        super().__init__(reason)
        self.step = step
        self.reason = reason
        self.status = status


# --------------------------------------------------------------------------- #
# 链上下文派生
# --------------------------------------------------------------------------- #
def _chain(advice_id: str) -> dict[str, Any]:
    """沿链读现状; 缺失环节为 None。只读, 无副作用。"""
    from backend.repository.action_repo import ActionRepository
    from backend.repository.advice_repo import AdviceRepository
    from backend.repository.intel_repo import IntelRepository
    from backend.repository.judgment_repo import JudgmentRepository
    from backend.repository.run_repo import RunRepository

    advice = AdviceRepository().get(advice_id)
    if advice is None:
        raise ApprovalFlowError("adopt", f"advice {advice_id} 不存在", status=404)
    case_id = advice["case_id"]
    judgment = action = run = plan = None
    if case_id:
        jrows, _ = JudgmentRepository().list_by_case(case_id)
        judgment = jrows[0] if jrows else None
        arows, _ = ActionRepository().list_by_case(
            case_id, judgment_id=judgment["id"] if judgment else None)
        action = arows[0] if arows else None
        if action is not None:
            rrows, _ = RunRepository().list_by_action(action["id"])
            run = rrows[0] if rrows else None
            if run is not None:
                from backend.services.execution_plan.service import ExecutionPlanService

                try:
                    plan = ExecutionPlanService().get(run["id"])
                except Exception:
                    plan = None
    return {"advice": advice, "case_id": case_id, "judgment": judgment,
            "action": action, "run": run, "plan": plan,
            "intel": (IntelRepository().get(advice["intel_ref"])
                      if advice["intel_ref"] else None)}


def _intel_materials(advice: Any, intel: Any, content_hash: str) -> list[dict[str, Any]]:
    """把建议锚定的情报合成一条证据材料 (最小写面: 引用真实情报, 不编造)。"""
    payload = _payload_of(intel)
    title = str(payload.get("title") or (dict(intel).get("item_type") if intel else "")
                 or "锚定情报")
    summary = str(payload.get("summary") or "")[:800]
    if not summary:
        try:
            body = json.loads(advice["body_json"] or "{}")
            summary = str(body.get("rationale") or "")[:800]
        except (ValueError, IndexError, KeyError):
            summary = ""
    return [{
        "id": str(advice["intel_ref"]),
        "title": title[:200],
        "content_hash": content_hash,
        "url": str(payload.get("url") or ""),
        "summary": summary,
    }]


def _ensure_material(advice: Any, intel: Any) -> str:
    """把锚定情报登记进 v1_materials 台账 (judgment 校验链要求 material_id 存在,
    hash 必须是台账值)。已登记 → 复用其 content_hash; 未登记 → 插入。返有效 hash。
    """
    from backend.repository.db import get_connection

    payload = _payload_of(intel)
    digest = _sha(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    mat_id = str(advice["intel_ref"])
    url = str(payload.get("url") or "")
    title = str(payload.get("title") or "锚定情报")[:200]
    row = get_connection().execute(
        "SELECT content_hash FROM v1_materials WHERE id = ?", (mat_id,)
    ).fetchone()
    if row is not None:
        return str(row[0])
    get_connection().execute(
        "INSERT INTO v1_materials (id, source_kind, url, title, content_hash, "
        " content_length, fetched_at, created_at, updated_at) "
        "VALUES (?, 'intel', ?, ?, ?, ?, datetime('now'), datetime('now'), datetime('now'))",
        (mat_id, url, title, digest, len(json.dumps(payload, ensure_ascii=False))),
    )
    return digest


# --------------------------------------------------------------------------- #
# 状态
# --------------------------------------------------------------------------- #
def flow_state(advice_id: str) -> dict[str, Any]:
    """六步三态汇总 (前端 stepper 数据源)。"""
    c = _chain(advice_id)
    advice, judgment, action, run, plan = (
        c["advice"], c["judgment"], c["action"], c["run"], c["plan"])
    steps: list[dict[str, Any]] = []

    def st(key: str, status: str, detail: str = "") -> None:
        steps.append({"n": STEP_KEYS.index(key) + 1, "key": key,
                      "label": STEP_LABELS[key], "status": status, "detail": detail})

    # 状态值与库内真实状态机对齐 (复核 R1-P2/P5): advice ∈ draft/confirmed/dismissed;
    # judgment ∈ draft/published/superseded/retracted; action 7 态含 succeeded 非 completed;
    # run 终态 failed/cancelled/timed_out 不得标 done; plan 信封仅 draft/approved/rejected
    st("adopt", "done" if advice["status"] == "confirmed" and c["case_id"]
       else "ready" if advice["status"] != "dismissed" else "failed",
       f"advice={advice['status']}")
    st("case", "done" if c["case_id"] else ("pending" if advice["status"] == "draft" else "ready"))
    if judgment is None:
        st("judgment", "ready" if c["case_id"] else "pending")
    elif judgment["status"] == "draft":
        st("judgment", "ready", "draft 待发布")
    elif judgment["status"] in ("published", "superseded"):
        st("judgment", "done", judgment["status"])
    else:  # retracted — 链已撤回, 需屏外重走研判
        st("judgment", "failed", judgment["status"])
    if action is None:
        st("action", "ready" if judgment and judgment["status"] == "published" else "pending")
    elif action["status"] in ("approved", "running", "succeeded"):
        st("action", "done", action["status"])
    elif action["status"] in ("rejected", "cancelled", "failed"):
        st("action", "failed", action["status"])
    else:  # planned
        st("action", "ready", action["status"])
    if run is None:
        st("run", "ready" if action and action["status"] in ("approved", "running") else "pending")
    elif run["status"] in ("failed", "cancelled", "timed_out"):
        st("run", "failed", run["status"])
    else:
        st("run", "done", f"{run['status']}")
    env_status = (plan or {}).get("status") if isinstance(plan, dict) else None
    if env_status == "approved":
        st("plan", "done", "approved")
    elif env_status == "draft":
        st("plan", "ready", env_status)
    elif env_status == "rejected":
        st("plan", "failed", "plan 已驳回 (屏外重交表单后可回到本步)")
    else:
        st("plan", "ready" if run is not None else "pending",
           "缺信封 → 人工兜底 POST /runs/{id}/plan" if run is not None else "")
    return {"advice_id": advice_id, "case_id": c["case_id"],
            "run_id": run["id"] if run else None, "steps": steps}


# --------------------------------------------------------------------------- #
# 步执行
# --------------------------------------------------------------------------- #
def advance(advice_id: str, step: str, *, operator: str = "web") -> dict[str, Any]:
    """执行一步决策闸; 返回 {step, ok, artifact, detail}。前置未满足抛 ApprovalFlowError。"""
    # F-02 服务层兜底: 过期态任何 step 入口即 402, 零副作用 (在解析/分派之前)
    from backend.license.gate import require_paid_domain

    require_paid_domain("approval_flow")
    if step not in STEP_KEYS:
        raise ApprovalFlowError(step, f"未知步骤: {step}", status=400)
    n = STEP_KEYS.index(step) + 1
    c = _chain(advice_id)
    fn = {
        "adopt": _step_adopt, "case": _step_case, "judgment": _step_judgment,
        "action": _step_action, "run": _step_run, "plan": _step_plan,
    }[step]
    try:
        out = fn(advice_id, c, operator)
    except Exception as e:
        # 失败同样留痕 (验收: 每步审计 100%, 成功+失败都可回溯)
        _audit(n, f"{step}.failed", f"advice:{advice_id}",
               {"reason": f"{type(e).__name__}: {e}"[:500], "operator": operator})
        raise
    _audit(n, f"{step}.done", f"advice:{advice_id}",
           {"case_id": c.get("case_id") or out.get("case_id"),
            "artifact": out.get("artifact"), "operator": operator})
    return {"step": step, "ok": True, **out}


def _step_adopt(advice_id: str, c: dict, _op: str) -> dict[str, Any]:
    from backend.services import advice_service

    res = advice_service.adopt(advice_id)
    if not res.get("ok"):
        raise ApprovalFlowError("adopt", res.get("error") or "adopt 失败 (可重试)")
    adv = res.get("advice") or {}
    return {"artifact": {"type": "case", "id": adv.get("case_id")},
            "case_id": adv.get("case_id"), "detail": "已确认并立项"}


def _step_case(_advice_id: str, c: dict, _op: str) -> dict[str, Any]:
    if not c["case_id"]:
        raise ApprovalFlowError("case", "case 尚未创建 (先完成步骤①)")
    return {"artifact": {"type": "case", "id": c["case_id"]},
            "detail": "立项回执就绪"}


def _step_judgment(_advice_id: str, c: dict, op: str) -> dict[str, Any]:
    from backend.services.judgment_service import JudgmentService

    if not c["case_id"]:
        raise ApprovalFlowError("judgment", "缺 case (先完成①)")
    j = c["judgment"]
    svc = JudgmentService()
    if j is None:
        payload = _intel_payload(c)
        digest = _ensure_material(c["advice"], c["intel"])
        j = svc.create_with_ai(
            case_id=c["case_id"],
            cve_id=_cve_of(payload, c),
            subject_name=_subject_of(c),
            evidence_materials=_intel_materials(c["advice"], c["intel"], digest),
            submitted_by=op,
        )["judgment"]
    # 复核 R1-P5: publish 只收 draft —— superseded/retracted 原样返回会假 done+409 死区
    if j["status"] == "draft":
        j = svc.publish(j["id"], expected_revision=j["revision"])
    elif j["status"] != "published":
        raise ApprovalFlowError(
            "judgment", f"judgment 状态 {j['status']} 不可发布 (链已撤回/取代, 需屏外重建研判)")
    return {"artifact": {"type": "judgment", "id": j["id"]},
            "detail": f"judgment {j['status']}"}


def _step_action(_advice_id: str, c: dict, op: str) -> dict[str, Any]:
    from backend.services.action_service import ActionService

    j = c["judgment"]
    if j is None or j["status"] != "published":
        raise ApprovalFlowError("action", "研判未 published (先完成③)")
    a = c["action"]
    svc = ActionService()
    payload = _intel_payload(c)
    if a is None:
        digest = _ensure_material(c["advice"], c["intel"])
        a = svc.create_with_ai(
            case_id=c["case_id"], judgment_id=j["id"],
            title=f"落地行动: {_cve_of(payload, c)}"[:120],
            subject_name=_subject_of(c), cve_id=_cve_of(payload, c),
            scope=f"case:{c['case_id']}",
            evidence_materials=_intel_materials(c["advice"], c["intel"], digest),
            submitted_by=op,
        )["action"]
    if a["status"] == "planned":
        a = svc.approve(a["id"], expected_revision=a["revision"], approved_by=op)
    elif a["status"] not in ("approved", "running", "succeeded"):
        # 复核 R1-P3: 拒绝/取消/失败态不得假 done — 显式失败 + 出路指引
        raise ApprovalFlowError(
            "action", f"action 状态 {a['status']} 已终局, 一屏不可复活 "
                      "(需屏外重新 generate 行动后回步骤④)")
    return {"artifact": {"type": "action", "id": a["id"]}, "detail": a["status"]}


def _step_run(_advice_id: str, c: dict, op: str) -> dict[str, Any]:
    from backend.services.action_service import ActionService
    from backend.services.execution_plan.generator import generate_plan_draft

    a = c["action"]
    if a is None or a["status"] not in ("approved", "running"):
        raise ApprovalFlowError("run", "行动未 approved (先完成④)")
    if c["run"] is not None and c["run"]["status"] in ("failed", "cancelled", "timed_out"):
        # 复核 R2-①: run 终态与 action/judgment/plan 同款守卫, 显示/可达一致
        raise ApprovalFlowError(
            "run", f"run 状态 {c['run']['status']} 已终局 (重试需屏外走 "
                   "action retry 路径新建 run)")
    if a["status"] == "running" and c["run"] is None:
        # 复核 R1-P4: start 两步非原子的残缺中间态 (action 已 running 无 run)
        raise ApprovalFlowError(
            "run", "行动已 running 但无 run (start 中断残留) — 无公开补建端点, "
                   "需运维直调 RunService.create_or_replay; 一屏不代偿")
    svc = ActionService()
    if c["run"] is None:
        out = svc.start(
            a["id"], expected_revision=a["revision"],
            idempotency_key=f"flow-{_advice_id}", protocol="pi",
            trigger_source="user",
        )
        run = out["run"]
    else:
        run = c["run"]
    if c["plan"] is None:
        env = generate_plan_draft(run_id=run["id"], action=a, submitted_by=op)
        plan_status = env.get("status")
    else:
        plan_status = c["plan"].get("status")
    return {"artifact": {"type": "run", "id": run["id"]},
            "detail": f"run {run['status']} · plan {plan_status}"}


def _step_plan(_advice_id: str, c: dict, op: str) -> dict[str, Any]:
    from backend.services.execution_plan.service import ExecutionPlanService

    run = c["run"]
    if run is None:
        raise ApprovalFlowError("plan", "缺 run (先完成⑤)")
    env = c["plan"]
    if env is None:
        raise ApprovalFlowError("plan", "缺 plan 草稿 (先完成⑤)")
    if env.get("status") == "approved":
        return {"artifact": {"type": "run", "id": run["id"]}, "detail": "已审批 (幂等)"}
    if env.get("status") not in (None, "draft"):
        raise ApprovalFlowError(
            "plan", f"plan 状态 {env.get('status')} 不可审批 (驳回后需屏外重交表单)")
    env = ExecutionPlanService().approve(run["id"], reviewed_by=op)
    return {"artifact": {"type": "run", "id": run["id"]},
            "detail": f"plan {env.get('status')}"}


# --------------------------------------------------------------------------- #
# 输入派生 (真实锚定, 不编造)
# --------------------------------------------------------------------------- #
def _payload_of(intel: Any) -> dict[str, Any]:
    if intel is None:
        return {}
    raw = dict(intel).get("payload") or {}
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError:
            return {}
    return raw


def _intel_payload(c: dict) -> dict[str, Any]:
    return _payload_of(c.get("intel"))


def _cve_of(payload: dict[str, Any], c: dict) -> str:
    import re

    cves = payload.get("cve_ids") or []
    if cves:
        return str(cves[0])
    text = json.dumps(payload, ensure_ascii=False)
    m = re.search(r"CVE-\d{4}-\d{4,7}", text)
    return m.group(0) if m else f"INTEL-{str(c['advice']['intel_ref'])[:8]}"


def _subject_of(c: dict) -> str:
    it = c.get("intel")
    dom = str(dict(it).get("intel_domain") or "安全资产") if it is not None else "安全资产"
    return {"vulnerability": "漏洞影响资产", "threat_intel": "威胁目标",
            "compliance_regulatory": "合规对象", "security_tech": "技术栈"}.get(dom, dom)
