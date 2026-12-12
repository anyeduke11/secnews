"""v0.8.10 P4 场景化建议 service 测试.

断言意图 (Rule 9):
  - 三类建议必须落三行且每行自带 type 标注 (G3 的 protection/detection/emergency);
  - 确定性匹配是闸门 → 低相关画像不应触发 AI 调用;
  - 幂等锚点 → 同一 (情报, 画像, 类型) 不重复生成, dismissed 后可重生;
  - AI 失败 fail-open → None, 不产生半截建议;
  - 升格只允许 confirmed, 回填 case_id 且重复调用幂等 (Q3=A: 不改 status);
  - v0.8.12 B2: 情报驳回联动建议 dismissed + 留痕 (FR-P0-08/E-10), 已 dismissed
    行不改写理由链路; adopt = confirm+escalate 组合, 立项失败保留 confirmed
    且必须带可重试标记 (FR-P1-01/AC-09), 重复 adopt 幂等复用既有 Case (E-13)。
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from backend.exceptions import ConflictException, NotFoundException
from backend.repository.advice_repo import AdviceRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.services import advice_service, intel_service, org_profile_service


class FakeAI:
    def __init__(self, *, output: str | None = None, raise_exc: bool = False) -> None:
        self.output = output if output is not None else json.dumps(
            {
                "protection": {"items": ["将 nginx 升级到 1.26"], "rationale": "受影响版本"},
                "detection": {"items": ["监控 443 端口异常响应"], "rationale": "攻击面"},
                "emergency": {"items": ["隔离网关节点"], "rationale": "止损"},
            },
            ensure_ascii=False,
        )
        self.raise_exc = raise_exc
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        assert "组织画像" in prompt and "输入情报" in prompt
        if self.raise_exc:
            raise RuntimeError("llm down")
        return self.output


def _make_profile(repo, *, tech: list[str] | None = None) -> dict:
    return org_profile_service.create_profile(
        name="某银行",
        industry="金融",
        tech_stack=tech if tech is not None else ["nginx 1.25"],
        compliance_obligations=["等保2.0"],
        repo=repo,
    )


def _make_intel(status: str = "confirmed") -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id="h-p4",
        payload={"summary": "nginx 1.25 在金融行业广泛部署, 存在高危缺陷", "severity": "high"},
    )
    if status == "confirmed":
        intel_service.confirm(item["id"])
        item = intel_service.list_items(status="confirmed")["items"][0]
    return item


@pytest.fixture()
def repos(temp_db):
    return {
        "advice": AdviceRepository(),
        "profile": OrgProfileRepository(),
        "intel": IntelRepository(),
    }


def test_generate_three_types_and_idempotent(repos) -> None:
    profile = _make_profile(repos["profile"])
    intel = _make_intel()
    ai = FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=ai,
    )
    assert created is not None and len(created) == 3
    assert {d["advice_type"] for d in created} == {"protection", "detection", "emergency"}
    assert all(d["body"]["type"] == d["advice_type"] for d in created)
    assert all(d["body"]["items"] for d in created)
    assert all(d["profile_ref"] == profile["id"] for d in created)
    # 强制风险标注 (PRD §4.5): protection 无 / detection 需验证 / emergency 限授权环境
    by_type = {d["advice_type"]: d for d in created}
    assert by_type["protection"]["body"]["notice"] is None
    assert by_type["detection"]["body"]["notice"] == "AI 草稿，需验证"
    assert by_type["emergency"]["body"]["notice"] == "仅限授权环境"

    again = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=ai,
    )
    assert again == []
    assert ai.calls == 1


def test_low_match_skips_ai(repos) -> None:
    # v0.11.0 FR-3 三态化后: 0.3~0.5 属 trial 区间会照常生成并标低相关;
    # 本测试锁定「低于 TRIAL_THRESHOLD(0.3) 的真低分」仍不生成、不调 AI。
    profile = org_profile_service.create_profile(
        name="某电信运营商",
        industry="电信",
        tech_stack=["kafka 3.6"],
        compliance_obligations=["GDPR"],
        repo=repos["profile"],
    )
    intel = _make_intel()
    ai = FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"],
        profile_ref=profile["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=ai,
    )
    assert created == []
    assert ai.calls == 0


def test_ai_failure_returns_none(repos) -> None:
    _make_profile(repos["profile"])
    intel = _make_intel()
    assert (
        advice_service.generate_for_intel(
            intel["id"],
            repo=repos["advice"],
            profile_repo=repos["profile"],
            intel_repo=repos["intel"],
            ai_caller=FakeAI(raise_exc=True),
        )
        is None
    )
    assert (
        advice_service.generate_for_intel(
            intel["id"],
            repo=repos["advice"],
            profile_repo=repos["profile"],
            intel_repo=repos["intel"],
            ai_caller=FakeAI(output="not json"),
        )
        is None
    )


def test_dismiss_then_regenerate_one_type(repos) -> None:
    _make_profile(repos["profile"])
    intel = _make_intel()
    ai = FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=ai,
    )
    detection = next(d for d in created if d["advice_type"] == "detection")
    advice_service.dismiss(detection["id"], repo=repos["advice"])
    regenerated = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=ai,
    )
    assert regenerated is not None and len(regenerated) == 1
    assert regenerated[0]["advice_type"] == "detection"


def test_dismiss_with_reason_persists_trace(repos) -> None:
    """B3.1/AC-07: 人工驳回理由必须落 body_json (dismiss_reason='manual' + note) ——
    理由不回传则反馈回灌无输入; 不传理由时行为与旧版一致 (仅转状态, 不写留痕)。"""
    _make_profile(repos["profile"])
    intel = _make_intel()
    created = advice_service.generate_for_intel(
        intel["id"], repo=repos["advice"], profile_repo=repos["profile"],
        intel_repo=repos["intel"], ai_caller=FakeAI(),
    )
    out = advice_service.dismiss(
        created[0]["id"], reason="与本单位技术栈无关", repo=repos["advice"]
    )
    assert out["status"] == "dismissed"
    assert (out["body"] or {}).get("dismiss_reason") == "manual"
    assert (out["body"] or {}).get("dismiss_note") == "与本单位技术栈无关"
    out2 = advice_service.dismiss(created[1]["id"], repo=repos["advice"])
    assert out2["status"] == "dismissed"
    assert (out2["body"] or {}).get("dismiss_reason") is None


def test_non_confirmed_intel_conflicts(repos) -> None:
    profile = _make_profile(repos["profile"])
    draft = _make_intel(status="draft")
    with pytest.raises(ConflictException):
        advice_service.generate_for_intel(
            draft["id"],
            profile_ref=profile["id"],
            repo=repos["advice"],
            profile_repo=repos["profile"],
            intel_repo=repos["intel"],
        )


def test_unknown_refs_not_found(repos) -> None:
    with pytest.raises(NotFoundException):
        advice_service.generate_for_intel("missing", repo=repos["advice"])


def test_confirm_dismiss_conflicts_and_escalate(repos) -> None:
    _make_profile(repos["profile"])
    intel = _make_intel()
    created = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=FakeAI(),
    )
    draft = created[0]

    with pytest.raises(ConflictException):
        advice_service.escalate(draft["id"], repo=repos["advice"])

    confirmed = advice_service.confirm(draft["id"], repo=repos["advice"])
    assert confirmed["status"] == "confirmed"
    # v0.11.0 FR-5: escalate 端点退役, confirmed 的重试契约 = adopt (复核 R1-P6;
    # 精确断言 —— R2 变异实验证明包含式断言拦不住契约回退)
    assert confirmed["allowed_actions"] == ["adopt", "dismiss"]
    with pytest.raises(ConflictException):
        advice_service.confirm(draft["id"], repo=repos["advice"])

    escalated = advice_service.escalate(draft["id"], repo=repos["advice"])
    assert escalated["status"] == "confirmed"
    assert escalated["case_id"] and len(escalated["case_id"]) == 26
    again = advice_service.escalate(draft["id"], repo=repos["advice"])
    assert again["case_id"] == escalated["case_id"]

    other = created[1]
    advice_service.dismiss(other["id"], repo=repos["advice"])
    with pytest.raises(ConflictException):
        advice_service.dismiss(other["id"], repo=repos["advice"])


def test_list_filters_and_counts(repos) -> None:
    _make_profile(repos["profile"])
    intel = _make_intel()
    advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=FakeAI(),
    )
    result = advice_service.list_drafts(status="draft", repo=repos["advice"])
    assert len(result["items"]) == 3
    assert result["counts"]["draft:protection"] == 1
    filtered = advice_service.list_drafts(advice_type="detection", repo=repos["advice"])
    assert len(filtered["items"]) == 1


def test_match_score_ascii_word_boundary() -> None:
    """ASCII 词按词边界匹配: 短缩写 "AI" 不得命中 "said/email/main" 的子串."""
    from backend.domain.v1_0_models import OrgProfile, OrgProfileStatus

    profile = OrgProfile.model_construct(
        id="A" * 26,
        name="某机构",
        industry=None,
        tech_stack=["AI"],
        compliance_obligations=[],
        status=OrgProfileStatus.active,
    )
    assert advice_service.match_score(profile, {"summary": "said email main"}) == 0.0
    assert advice_service.match_score(profile, {"summary": "AI security platform"}) == 1.0


# ---------------------------------------------------------------------------
# v0.8.12 B2 — FR-P0-08 驳回联动 / FR-P1-01 adopt (DEV-0456)
# ---------------------------------------------------------------------------
class _FakeCaseSvc:
    """CaseService 桩: create_case 返回带 .id 的对象; fail=True 模拟立项失败。"""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.ids: list[str] = []

    def create_case(self, **_: object):
        if self.fail:
            raise RuntimeError("case store down")
        case_id = uuid.uuid4().hex[:26].upper()
        self.ids.append(case_id)
        return SimpleNamespace(id=case_id)


def _seed_advice_by_type(repos) -> dict:
    """confirmed 情报 × 匹配画像 → 三类 draft 建议, 返回 {advice_type: draft}。"""
    _make_profile(repos["profile"])
    intel = _make_intel()
    created = advice_service.generate_for_intel(
        intel["id"],
        repo=repos["advice"],
        profile_repo=repos["profile"],
        intel_repo=repos["intel"],
        ai_caller=FakeAI(),
    )
    assert created is not None and len(created) == 3
    return {d["advice_type"]: d for d in created}


def test_intel_reject_dismisses_advice_with_intel_rejected_trace(repos) -> None:
    """FR-P0-08 (E-10): 情报驳回 → 引用它的 draft/confirmed 建议全转 dismissed +
    留痕 intel_rejected; 已 dismissed 行不改写其理由链路; 联动幂等。

    状态机 A 下 confirmed 情报不可驳回, 故建议行直接经 repo 注入模拟
    「引用未驳回情报的建议」存在态 (联动本身按 intel_ref 匹配, 与来源无关)。
    """
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-rej",
        payload={"summary": "nginx 高危缺陷"},
    )
    ids: dict[str, str] = {}
    for advice_type, status in (
        ("protection", "draft"), ("detection", "confirmed"), ("emergency", "dismissed")
    ):
        ids[advice_type] = advice_service._new_advice_id()
        repos["advice"].insert({
            "id": ids[advice_type],
            "profile_ref": "P" * 26,
            "intel_ref": item["id"],
            "knowledge_refs": [],
            "advice_type": advice_type,
            "body": {"type": advice_type, "items": ["x"],
                     **({"dismiss_reason": "human"} if status == "dismissed" else {})},
            "match_score": 0.0,
            "status": status,
        })

    rejected = intel_service.reject(item["id"], "误报")
    assert rejected["status"] == "rejected"

    for advice_type in ("protection", "detection"):
        row = repos["advice"].get(ids[advice_type])
        assert row["status"] == "dismissed"
        body = json.loads(row["body_json"])
        assert body["dismiss_reason"] == "intel_rejected"
        assert body["dismiss_note"]

    # 已 dismissed 行保留人工驳回理由, 不被联动覆盖
    kept = json.loads(repos["advice"].get(ids["emergency"])["body_json"])
    assert kept["dismiss_reason"] == "human"
    # 幂等: 再联动一次 0 变更
    assert advice_service.dismiss_for_intel(item["id"]) == 0


def test_intel_reject_advice_linkage_failsoft(temp_db, monkeypatch) -> None:
    """无建议引用 → 联动返回 0 不报错; 联动抛错仅 warning, 驳回主流程不受影响。"""
    item = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-rej0", payload={"summary": "x"},
    )
    assert intel_service.reject(item["id"])["status"] == "rejected"

    def _boom(*_a, **_kw):
        raise RuntimeError("advice db busy")

    monkeypatch.setattr(advice_service, "dismiss_for_intel", _boom)
    item2 = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-rej1", payload={"summary": "y"},
    )
    assert intel_service.reject(item2["id"])["status"] == "rejected"


def test_adopt_confirms_and_backfills_case(repos) -> None:
    """AC-09 成功路径: draft → adopt → confirmed + case_id 回填 (status 不变, §6.3)。"""
    by_type = _seed_advice_by_type(repos)
    fake = _FakeCaseSvc()
    result = advice_service.adopt(
        by_type["protection"]["id"], repo=repos["advice"], case_service=fake
    )
    assert result["ok"] is True and result["phase"] == "done" and result["retry"] is False
    assert result["error"] is None
    assert result["advice"]["status"] == "confirmed"
    assert result["advice"]["case_id"] == fake.ids[0]
    assert len(fake.ids) == 1


def test_adopt_escalate_failure_keeps_confirmed_with_retry(repos) -> None:
    """AC-09 反例防线: 立项失败 → 建议保留 confirmed + retry=True + error,
    绝不出现「已采纳但无 Case 且无提示」被静默吞掉。"""
    by_type = _seed_advice_by_type(repos)
    result = advice_service.adopt(
        by_type["detection"]["id"],
        repo=repos["advice"],
        case_service=_FakeCaseSvc(fail=True),
    )
    assert result["ok"] is False and result["phase"] == "escalate" and result["retry"] is True
    assert "case store down" in result["error"]
    assert result["advice"]["status"] == "confirmed"
    assert result["advice"]["case_id"] is None


def test_adopt_repeated_returns_existing_case(repos) -> None:
    """E-13/AC-09: 重复 adopt 幂等 — 复用既有 Case, 不再造第二个。"""
    by_type = _seed_advice_by_type(repos)
    fake = _FakeCaseSvc()
    first = advice_service.adopt(
        by_type["emergency"]["id"], repo=repos["advice"], case_service=fake
    )
    second = advice_service.adopt(
        by_type["emergency"]["id"], repo=repos["advice"], case_service=fake
    )
    assert first["ok"] is True and second["ok"] is True
    assert second["advice"]["case_id"] == first["advice"]["case_id"]
    assert len(fake.ids) == 1


def test_adopt_dismissed_conflicts(repos) -> None:
    """dismissed 不可采纳 (409) — 采纳是人的正向决策, 驳回后只能重新生成。"""
    by_type = _seed_advice_by_type(repos)
    advice_service.dismiss(by_type["protection"]["id"], repo=repos["advice"])
    with pytest.raises(ConflictException):
        advice_service.adopt(by_type["protection"]["id"], repo=repos["advice"])