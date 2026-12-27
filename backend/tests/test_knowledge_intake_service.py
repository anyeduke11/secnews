"""v0.8.10 P3 知识沉淀链 service 测试.

断言意图 (Rule 9):
  - 四域 → kind 映射与 owner 裁决一致 (域错即 kind 错, 前置链产物失效);
  - 溯源不采信模型: evidence_refs 强制指向本条情报登记的 v1_materials,
    且 hash 与规范化情报内容一致 (审计可复算);
  - 同一情报只沉淀一条知识 (source_intel_id 幂等);
  - 非 confirmed / 不存在 → 明确拒绝, 不落任何数据;
  - AI/解析/校验任一失败 → None 且不落半截知识 (fail-open)。
"""
from __future__ import annotations

import hashlib
import json

import pytest

from backend.exceptions import InvalidParamException, NotFoundException
from backend.repository import db
from backend.repository.intel_repo import IntelRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services import knowledge_intake_service as intake

_AI_OK = json.dumps(
    {
        "title": "OpenSSH regreSSHion 检测要点",
        "body": "## 背景\nOpenSSH 预认证 RCE。\n\n## 检测\n比对版本并关注异常进程。",
        "prerequisites": ["具备 SSH 服务资产清单"],
        "counter_examples": ["仅内网且已打补丁的环境不适用"],
        "evidence_refs": [{"material_id": "model-fake", "hash": "model-fake"}],
        "review_at": "2027-03-01T00:00:00+00:00",
    },
    ensure_ascii=False,
)


@pytest.fixture()
def intel_repo(temp_db):
    return IntelRepository()


def _insert_intel(repo: IntelRepository, *, iid: str = "i1",
                  domain: str = "vulnerability", status: str = "confirmed") -> None:
    repo.insert(
        {
            "id": iid,
            "intel_domain": domain,
            "item_type": "vulnerability",
            "anchor_hotspot_id": f"h_{iid}",
            "payload": {"summary": "OpenSSH regreSSHion", "cve_ids": ["CVE-2024-6387"]},
            "confidence": 0.9,
            "status": status,
        }
    )


def test_domain_mapping_covers_four_domains() -> None:
    assert intake.INTEL_DOMAIN_TO_KIND == {
        "vulnerability": "detection_pattern",
        "threat_intel": "intel_brief",
        "compliance_regulatory": "compliance_obligation",
        "security_tech": "playbook",
    }


def test_generate_creates_draft_with_forced_evidence(intel_repo) -> None:
    _insert_intel(intel_repo)
    result = intake.generate_from_intel(
        "i1", ai_caller=lambda _p: _AI_OK, intel_repo=intel_repo
    )

    assert result is not None and result["idempotent"] is False
    k = result["knowledge"]
    assert k["status"] == "draft"
    assert k["kind"] == "detection_pattern"
    assert k["source_intel_id"] == "i1"
    assert k["evidence_refs"] == [
        {"material_id": "intel_i1", "hash": k["evidence_refs"][0]["hash"]}
    ]
    # 溯源 hash 与规范化情报内容一致 (审计可复算)
    intel = intake._to_intel_dict(intel_repo.get("i1"))
    expected = hashlib.sha256(intake._material_content(intel).encode("utf-8")).hexdigest()
    assert k["evidence_refs"][0]["hash"] == expected
    material = db.get_connection().execute(
        "SELECT content_hash, source_kind FROM v1_materials WHERE id = 'intel_i1'"
    ).fetchone()
    assert material["source_kind"] == "intel_item"
    assert material["content_hash"] == expected
    # 入队 + 候选互斥
    queue = intake.list_intake_queue()
    assert [row["id"] for row in queue] == [k["id"]]
    assert intake.list_intake_candidates(intel_repo=intel_repo) == []


def test_generate_is_idempotent_per_intel(intel_repo) -> None:
    _insert_intel(intel_repo)
    first = intake.generate_from_intel("i1", ai_caller=lambda _p: _AI_OK, intel_repo=intel_repo)
    second = intake.generate_from_intel(
        "i1", ai_caller=lambda _p: pytest.fail("幂等命中不应再调模型"), intel_repo=intel_repo
    )

    assert second["idempotent"] is True
    assert second["knowledge"]["id"] == first["knowledge"]["id"]
    assert len(V1KnowledgeRepository().list_intake_drafts()) == 1


def test_unconfirmed_intel_rejected(intel_repo) -> None:
    _insert_intel(intel_repo, status="draft")
    with pytest.raises(InvalidParamException):
        intake.generate_from_intel("i1", ai_caller=lambda _p: _AI_OK, intel_repo=intel_repo)
    assert V1KnowledgeRepository().list_intake_drafts() == []


def test_unknown_intel_raises_not_found(intel_repo) -> None:
    with pytest.raises(NotFoundException):
        intake.generate_from_intel("missing", ai_caller=lambda _p: _AI_OK, intel_repo=intel_repo)


def test_fail_open_on_ai_error(intel_repo) -> None:
    _insert_intel(intel_repo)

    def _boom(_prompt: str) -> str:
        raise RuntimeError("provider down")

    assert intake.generate_from_intel("i1", ai_caller=_boom, intel_repo=intel_repo) is None
    assert V1KnowledgeRepository().list_intake_drafts() == []


def test_fail_open_on_invalid_payload(intel_repo) -> None:
    _insert_intel(intel_repo)
    bad = json.dumps(
        {"title": "x", "body": "y", "prerequisites": [], "counter_examples": [],
         "evidence_refs": [{"material_id": "a", "hash": "b"}], "review_at": "2027-01-01"},
        ensure_ascii=False,
    )
    assert intake.generate_from_intel("i1", ai_caller=lambda _p: bad, intel_repo=intel_repo) is None
    assert V1KnowledgeRepository().list_intake_drafts() == []


def test_generate_succeeds_on_bare_key_malformed_response(intel_repo) -> None:
    """2026-12-27 实测：AI 输出对象键缺开引号 (`],evidence_refs":[`) → 修复后仍能产 draft。"""
    _insert_intel(intel_repo)
    malformed = (
        '{"title":"功能更新的非漏洞判定","body":"## 要点\\n\\n- 功能更新, 不含漏洞信息",'
        '"prerequisites":["理解 OTA 与安全公告的关系"],'
        '"counter_examples":["仅凭单一媒体来源判定"],'
        'evidence_refs":[{"material_id":"model-fake","hash":"system"}],'
        '"review_at":"2027-03-26T12:00:00+08:00"}'
    )
    result = intake.generate_from_intel(
        "i1", ai_caller=lambda _p: malformed, intel_repo=intel_repo
    )
    assert result is not None and result["idempotent"] is False
    k = result["knowledge"]
    assert k["status"] == "draft"
    # 溯源不采信模型: 仍强制指向本条情报的 material (模型自报 hash='system' 被覆盖)
    assert k["evidence_refs"][0]["material_id"] == "intel_i1"
    assert k["evidence_refs"][0]["hash"] != "system"
    assert k["review_at"] == "2027-03-26T12:00:00+08:00"


def test_candidates_suggest_kind_and_skip_generated(intel_repo) -> None:
    _insert_intel(intel_repo, iid="i1", domain="threat_intel")
    _insert_intel(intel_repo, iid="i2", domain="compliance_regulatory", status="draft")
    cands = intake.list_intake_candidates(intel_repo=intel_repo)
    assert [c["id"] for c in cands] == ["i1"]
    assert cands[0]["suggested_kind"] == "intel_brief"