"""v0.9.0 V3-1: knowledge_intake 自动推进器 (run_publish_tick) 单测。

不碰真实 DB / AI: 全部经 module 属性 monkeypatch 注入假实现。
覆盖: 正常生成+发布 / 幂等跳过 / 无 kind 跳过 / 状态竞态跳过 / 连续失败熔断 /
publish 失败不抛 / 取候选失败 fail-open。
"""
from __future__ import annotations

import pytest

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
    return {"id": intel_id, "suggested_kind": kind, "intel_domain": "threat_intel"}


def _patch(monkeypatch, candidates, results, fake_svc):
    monkeypatch.setattr(svc, "list_intake_candidates", lambda limit=50: candidates)
    monkeypatch.setattr(svc, "KnowledgeService", lambda: fake_svc)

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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
