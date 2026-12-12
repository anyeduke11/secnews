"""v0.11.0 FR-3 门禁三态化 (D14=d) 测试.

断言意图 (Rule 9):
  - allowed: score >= 0.5 照常生成, low_relevance=0;
  - trial: 0.3 <= score < 0.5 不再静默丢弃 —— 照常生成但 low_relevance=1
    (带低相关标注, K3 学习回路可见);
  - blocked: score < 0.3 落 no_relevant_profile 阻断记录, 不生成 (现状语义);
  - trial 不阻断: trial 产出后 active_suppression 仍为 None;
  - 预置画像包: 迁移 158 后 org_profiles 含互联网/制造业 2 条 preset 且 active。
"""
from __future__ import annotations

import json

from backend.domain.v1_0_models import OrgProfileStatus
from backend.repository.advice_repo import AdviceRepository
from backend.repository.advice_suppress_repo import AdviceSuppressRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.services import advice_service, intel_service, org_profile_service


class FakeAI:
    def __init__(self) -> None:
        self.output = json.dumps(
            {
                "protection": {"items": ["将 nginx 升级到 1.26"], "rationale": "受影响版本"},
                "detection": {"items": ["监控 443 端口异常响应"], "rationale": "攻击面"},
                "emergency": {"items": ["隔离网关节点"], "rationale": "止损"},
            },
            ensure_ascii=False,
        )
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        return self.output


def _profile(repo, *, industry: str, tech: list[str], compliance: list[str]) -> dict:
    return org_profile_service.create_profile(
        name=f"某{industry}单位",
        industry=industry,
        tech_stack=tech,
        compliance_obligations=compliance,
        repo=repo,
    )


def _intel(anchor: str = "h-fr3") -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id=anchor,
        payload={"summary": "nginx 1.25 在金融行业广泛部署, 存在高危缺陷", "severity": "high"},
    )
    intel_service.confirm(item["id"])
    return intel_service.list_items(status="confirmed")["items"][0]


def _generate(profile: dict, intel: dict) -> tuple[list[dict], FakeAI]:
    ai = FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"],
        profile_ref=profile["id"],
        repo=AdviceRepository(),
        profile_repo=OrgProfileRepository(),
        intel_repo=IntelRepository(),
        suppress_repo=AdviceSuppressRepository(),
        ai_caller=ai,
    )
    assert created is not None
    return created, ai


def test_allowed_tier_generates_without_low_relevance(temp_db) -> None:
    profile = _profile(OrgProfileRepository(), industry="金融", tech=["nginx"], compliance=[])
    intel = _intel("h-fr3-a")
    created, ai = _generate(profile, intel)
    assert len(created) == 3
    assert ai.calls == 1
    assert all(d["low_relevance"] == 0 for d in created)


def test_trial_tier_generates_with_low_relevance(temp_db) -> None:
    # 命中「金融」1/3 词 = 0.333 -> [0.3, 0.5) trial 区间
    profile = _profile(
        OrgProfileRepository(), industry="金融", tech=["kafka 3.6"], compliance=["等保2.0"]
    )
    intel = _intel("h-fr3-t")
    created, ai = _generate(profile, intel)
    assert len(created) == 3, "trial 区间必须照常生成, 不得静默丢弃"
    assert ai.calls == 1
    assert all(d["low_relevance"] == 1 for d in created)
    # trial 不是阻断: 不应落 no_relevant_profile 记录
    assert (
        advice_service.active_suppression(
            intel["id"],
            repo=AdviceSuppressRepository(),
            profile_repo=OrgProfileRepository(),
        )
        is None
    )


def test_blocked_tier_records_suppression(temp_db) -> None:
    # 画像词全部不命中 -> score 0 < 0.3 -> blocked
    profile = _profile(
        OrgProfileRepository(), industry="电信", tech=["kafka 3.6"], compliance=["GDPR"]
    )
    intel = _intel("h-fr3-b")
    created, ai = _generate(profile, intel)
    assert created == []
    assert ai.calls == 0
    rec = advice_service.active_suppression(
        intel["id"],
        repo=AdviceSuppressRepository(),
        profile_repo=OrgProfileRepository(),
    )
    assert rec is not None
    assert rec["decision"] == "no_relevant_profile"


def test_preset_pack_seeded_idempotent(temp_db) -> None:
    # 种子在应用启动执行 (main.py); 测试库不启动应用, 此处直接验证幂等性与可解析性
    r = OrgProfileRepository()
    res1 = org_profile_service.ensure_preset_pack(repo=r)
    assert res1["seeded"] == 2
    res2 = org_profile_service.ensure_preset_pack(repo=r)  # 幂等
    assert res2["seeded"] == 0
    rows = {row["id"]: row for row in r.list_profiles(status="active")}
    assert {"PRESETCLOUDINTERNETPROF222", "PRESETMANUFACTURINGPRF2222"} <= set(rows)
    # ULID 约束防回归: 行必须能被 OrgProfile 模型解析 (迁移版曾用非法小写 id 翻车)
    for pid in ("PRESETCLOUDINTERNETPROF222", "PRESETMANUFACTURINGPRF2222"):
        model = org_profile_service.row_to_model(r.get(pid))
        assert model.status == OrgProfileStatus.active
