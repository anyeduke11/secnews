"""v0.8.10 P4 场景化建议 service 测试.

断言意图 (Rule 9):
  - 三类建议必须落三行且每行自带 type 标注 (G3 的 protection/detection/emergency);
  - 确定性匹配是闸门 → 低相关画像不应触发 AI 调用;
  - 幂等锚点 → 同一 (情报, 画像, 类型) 不重复生成, dismissed 后可重生;
  - AI 失败 fail-open → None, 不产生半截建议;
  - 升格只允许 confirmed, 回填 case_id 且重复调用幂等 (Q3=A: 不改 status)。
"""
from __future__ import annotations

import json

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
    _make_profile(repos["profile"], tech=["kafka 3.6"])
    intel = _make_intel()
    ai = FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"],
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
    assert "escalate" in confirmed["allowed_actions"]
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