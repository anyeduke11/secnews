"""v0.9.0 V3-1: knowledge_intake 自动推进器 (run_publish_tick) 单测。

不碰真实 DB / AI: 全部经 module 属性 monkeypatch 注入假实现。
覆盖: 正常生成+发布 / 幂等跳过 / 无 kind 跳过 / 状态竞态跳过 / 连续失败熔断 /
publish 失败不抛 / 取候选失败 fail-open。
"""
from __future__ import annotations

import pytest

from backend.domain.enums import Category
from backend.services import knowledge_intake_service as svc


class _FakeKnowledgeService:
    def __init__(self) -> None:
        self.published: list[tuple[str, int]] = []
        self.fail_ids: set[str] = set()

    def publish(self, knowledge_id: str, *, expected_revision: int):
        if knowledge_id in self.fail_ids:
            raise RuntimeError("wiki write failed")
        self.published.append((knowledge_id, expected_revision))
        return {"id": knowledge_id, "status": "published"}


def _cand(intel_id: str, kind: str | None = "intel_brief") -> dict:
    return {
        "id": intel_id,
        "suggested_kind": kind,
        "intel_domain": "threat_intel",
        "anchor_hotspot_id": f"h-{intel_id}",
    }


def _patch(monkeypatch, candidates, results, fake_svc, *, security: bool = True):
    monkeypatch.setattr(svc, "list_intake_candidates", lambda limit=50: candidates)
    monkeypatch.setattr(svc, "KnowledgeService", lambda: fake_svc)
    # A-6 发布闸默认放行 (security=True); 闸门行为单独用下面的用例断言
    monkeypatch.setattr(svc, "_source_is_security", lambda _aid: security)

    def fake_generate(intel_id, *, ai_caller=None):
        outcome = results[intel_id]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(svc, "generate_from_intel", fake_generate)


def test_tick_generates_and_publishes(monkeypatch):
    fake_svc = _FakeKnowledgeService()
    results = {
        "i1": {"idempotent": False, "knowledge": {"id": "k1", "revision": 1}},
        "i2": {"idempotent": False, "knowledge": {"id": "k2", "revision": 3}},
    }
    _patch(monkeypatch, [_cand("i1"), _cand("i2")], results, fake_svc)

    stats = svc.run_publish_tick(limit=5)

    assert stats["candidates"] == 2
    assert stats["generated"] == 2
    assert stats["published"] == 2
    assert stats["failed"] == 0
    assert fake_svc.published == [("k1", 1), ("k2", 3)]


def test_tick_skips_idempotent_and_no_kind(monkeypatch):
    fake_svc = _FakeKnowledgeService()
    results = {"i1": {"idempotent": True, "knowledge": {"id": "k1", "revision": 1}}}
    _patch(monkeypatch, [_cand("i1"), _cand("i2", kind=None)], results, fake_svc)

    stats = svc.run_publish_tick(limit=5, publish=False)

    assert stats["idempotent"] == 1
    assert stats["skipped_no_kind"] == 1
    assert stats["generated"] == 0
    assert fake_svc.published == []


def test_tick_skips_invalid_without_breaker(monkeypatch):
    fake_svc = _FakeKnowledgeService()
    results = {
        "i1": svc.InvalidParamException("bad status"),
        "i2": {"idempotent": False, "knowledge": {"id": "k2", "revision": 1}},
    }
    _patch(monkeypatch, [_cand("i1"), _cand("i2")], results, fake_svc)

    stats = svc.run_publish_tick(limit=5)

    assert stats["skipped_invalid"] == 1
    assert stats["generated"] == 1
    assert stats["failed"] == 0


def test_tick_breaks_after_consecutive_failures(monkeypatch):
    fake_svc = _FakeKnowledgeService()
    results = {f"i{n}": None for n in range(1, 6)}
    _patch(monkeypatch, [_cand(f"i{n}") for n in range(1, 6)], results, fake_svc)

    stats = svc.run_publish_tick(limit=5)

    assert stats["failed"] == svc._KNOWLEDGE_TICK_FAIL_LIMIT
    assert stats["generated"] == 0
    assert any("熔断" in e for e in stats["errors"])


def test_tick_publish_failure_keeps_going(monkeypatch):
    fake_svc = _FakeKnowledgeService()
    fake_svc.fail_ids = {"k1"}
    results = {
        "i1": {"idempotent": False, "knowledge": {"id": "k1", "revision": 1}},
        "i2": {"idempotent": False, "knowledge": {"id": "k2", "revision": 1}},
    }
    _patch(monkeypatch, [_cand("i1"), _cand("i2")], results, fake_svc)

    stats = svc.run_publish_tick(limit=5)

    assert stats["generated"] == 2
    assert stats["published"] == 1
    assert stats["failed"] == 1
    assert fake_svc.published == [("k2", 1)]


def test_tick_candidate_query_failure_is_fail_open(monkeypatch):
    def boom(limit=50):
        raise RuntimeError("db down")

    monkeypatch.setattr(svc, "list_intake_candidates", boom)
    stats = svc.run_publish_tick(limit=5)

    assert stats["candidates"] == 0
    assert stats["failed"] == 0
    assert stats["errors"]


def test_candidate_list_pages_past_sunk_window(monkeypatch):
    """最新窗口 (limit*3) 全被沉淀后仍能翻页取到更早 confirmed (漏斗不饿死)。"""
    rows = [
        {"id": f"i{n}", "intel_domain": "threat_intel", "item_type": "t",
         "anchor_hotspot_id": None, "payload": {}, "confidence": 0.9,
         "updated_at": "2026-12-02"}
        for n in range(1, 21)
    ]

    class _FakeIntelRepo:
        def list_items(self, *, status=None, limit=50, offset=0):
            return rows[offset:offset + limit]

    class _FakeKRepo:
        def get_by_source_intel(self, intel_id):
            # 前 15 条已沉淀 = 占满首窗口 (limit=2 → page=15), 必须翻页才能取到
            return {"id": "k"} if intel_id in {f"i{n}" for n in range(1, 16)} else None

    monkeypatch.setattr(svc, "V1KnowledgeRepository", _FakeKRepo)
    got = svc.list_intake_candidates(limit=2, intel_repo=_FakeIntelRepo())

    assert [c["id"] for c in got] == ["i16", "i17"]


def test_parse_output_repairs_unescaped_quotes_and_newlines():
    """模型输出里中英混排直引号 / 裸换行不应让整条知识抽取失败。"""
    raw = (
        '{"title":"数据处置","body":"评估"企业破产 → 资产批量转让"路径\n\n'
        '## 适用条件","prerequisites":["关注数据合规"],"counter_examples":[],'
        '"evidence_refs":[{"material_id":"intel_i1"}],"review_at":"2026-03-01"}'
    )
    obj = svc._parse_output(raw)
    assert '"企业破产 → 资产批量转让"' in obj["body"]
    assert "\n" in obj["body"]
    assert obj["evidence_refs"][0]["material_id"] == "intel_i1"


def test_parse_output_repairs_bare_object_key_missing_opening_quote():
    """2026-12-27 实测失败样本 (intel e057f407): 对象键缺开引号 `],evidence_refs":[`。

    原报错 `Expecting property name enclosed in double quotes: line 1 column 1752
    (char 1751)`。修复须补回开引号, 修复结果仍过 parse_knowledge_publish_response
    全字段校验 (title/body/prerequisites/counter_examples/evidence_refs/review_at)。
    """
    raw = (
        '{"title":"版本更新的非漏洞判定","body":"## 要点\\n\\n- 功能更新, 不含漏洞信息",'
        '"prerequisites":["理解 OTA 与安全公告关系"],'
        '"counter_examples":["仅凭单一来源判定"],'
        'evidence_refs":[{"material_id":"intel_i1","hash":"system"}],'
        '"review_at":"2027-03-26T12:00:00+08:00"}'
    )
    obj = svc._parse_output(raw)
    assert obj["evidence_refs"] == [{"material_id": "intel_i1", "hash": "system"}]
    assert obj["review_at"] == "2027-03-26T12:00:00+08:00"
    assert obj["prerequisites"] == ["理解 OTA 与安全公告关系"]


def test_parse_output_repairs_real_2026_12_27_failure_fixture():
    """回灌真实失败样本 (workspace/ai-failures 原件): 修复后应解析出完整 6 字段。"""
    import json as _json
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "knowledge_intake_bare_key_2026_12_27.json"
    raw = _json.loads(fixture.read_text(encoding="utf-8"))["raw"]
    obj = svc._parse_output(raw)
    assert set(obj) >= {"title", "body", "prerequisites", "counter_examples",
                        "evidence_refs", "review_at"}
    assert obj["evidence_refs"][0]["material_id"] == "intel_e057f40714ec411b843cf42f248f343b"
    assert len(obj["prerequisites"]) == 4
    assert len(obj["counter_examples"]) == 4


def test_parse_output_still_rejects_truncated_json():
    """兜底修复不得把『真截断/真残缺』的输出当作可解析 (fail-open 仍须报错)。"""
    raw = (
        '{"title":"x","body":"y","prerequisites":["a"],"counter_examples":[],'
        '"evidence_refs":[{"material_id":"intel_i1","hash":"'
    )
    with pytest.raises(ValueError):
        svc._parse_output(raw)


def test_repair_bare_key_does_not_touch_string_content():
    """字符串内容里出现 identifier+引号 形态时, 裸键补引号逻辑不得改写它。"""
    raw = (
        '{"title":"t","body":"示例 foo"bar 说明文字","prerequisites":["a"],'
        '"counter_examples":[],"evidence_refs":[{"material_id":"i"}],'
        '"review_at":"2027-01-01"}'
    )
    obj = svc._parse_output(raw)
    assert 'foo"bar' in obj["body"]
    assert obj["evidence_refs"][0]["material_id"] == "i"


class _FakeHotspot:
    def __init__(self, category):
        self.category = category


class _FakeHotspotRepo:
    def __init__(self, hotspot):
        self._hotspot = hotspot

    def get_by_id(self, _id):
        return self._hotspot


def _patch_hotspot_repo(monkeypatch, repo):
    monkeypatch.setattr(svc, "HotspotRepository", lambda: repo)


@pytest.mark.parametrize("category", [Category.SECURITY, Category.AI_SECURITY])
def test_source_is_security_accepts_security_domains(monkeypatch, category):
    """A-6 类目闸: security / ai_security 视为安全域, 允许自动发布。"""
    _patch_hotspot_repo(monkeypatch, _FakeHotspotRepo(_FakeHotspot(category)))
    assert svc._source_is_security("h1") is True


@pytest.mark.parametrize("category", [Category.PAPER, Category.AI, Category.TECH])
def test_source_is_security_rejects_non_security_domains(monkeypatch, category):
    """A-6 类目闸: 非安全类目 (paper/ai/tech) 不放行, 只进人审队列。"""
    _patch_hotspot_repo(monkeypatch, _FakeHotspotRepo(_FakeHotspot(category)))
    assert svc._source_is_security("h1") is False


def test_source_is_security_false_without_anchor():
    """无锚点热点 → 保守判非安全 (进人审, 不自动发布)。"""
    assert svc._source_is_security(None) is False
    assert svc._source_is_security("") is False


def test_source_is_security_false_when_lookup_fails(monkeypatch):
    """取热点异常 (DB 故障等) → fail-closed 判非安全, 不冒进发布。"""

    class _RaisingRepo:
        def get_by_id(self, _id):
            raise RuntimeError("db down")

    _patch_hotspot_repo(monkeypatch, _RaisingRepo())
    assert svc._source_is_security("h1") is False


def test_source_is_security_false_when_hotspot_missing(monkeypatch):
    """锚点 hotspot 查不到 (已清理) → None → 判非安全。"""
    _patch_hotspot_repo(monkeypatch, _FakeHotspotRepo(None))
    assert svc._source_is_security("h1") is False


def test_tick_skips_publish_for_non_security_source(monkeypatch):
    """A-6 发布闸: 非安全来源生成 draft 但不 publish, 计 skipped_non_security。"""
    fake_svc = _FakeKnowledgeService()
    results = {"i1": {"idempotent": False, "knowledge": {"id": "k1", "revision": 1}}}
    _patch(monkeypatch, [_cand("i1")], results, fake_svc, security=False)

    stats = svc.run_publish_tick(limit=5)

    assert stats["generated"] == 1
    assert stats["published"] == 0
    assert stats["skipped_non_security"] == 1
    assert fake_svc.published == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
