"""A-5 量化验收 — intel_domain 分类器金标准确率 ≥85%（≥100 条）。

验收口径原文: docs/audit/FULLSITE_AUDIT_2026-12-05.md A-5
「≥100 条人工金标准确率 ≥85%；存量 threat_intel 无威胁词占比 <10%」。

金标集纪律 (防自证循环): fixtures/intel_domain_golden.json 的 expected 标签
由 agent 按 _LLM_PROMPT 四域语义定义逐条独立判定 (AI-annotated golden set +
rubric, 非人工), 未参照 classify_intel_domain 输出; 抽样口径与标注 rubric 记录
在 fixture `_meta`。第二条验收 (存量 threat_intel 无威胁词占比) 由
scripts/retag_intel_domain.py --measure 实测, 不在本测试内触库。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.services.intel_domain_service import classify_intel_domain

FIXTURE = Path(__file__).parent / "fixtures" / "intel_domain_golden.json"
THRESHOLD = 0.85


@pytest.fixture(scope="module")
def golden() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_golden_set_size_and_schema(golden: dict) -> None:
    items = golden["items"]
    assert len(items) >= 100, f"金标集须 ≥100 条, 实测 {len(items)}"
    valid = {"compliance_regulatory", "security_tech", "vulnerability", "threat_intel", "other"}
    for it in items:
        assert it["expected"] in valid
        assert it["title"].strip()


def test_golden_accuracy_meets_acceptance(golden: dict) -> None:
    items = golden["items"]
    mismatches = []
    for it in items:
        domain, _tier = classify_intel_domain(it["source"], it["title"], it["summary"])
        if domain != it["expected"]:
            mismatches.append(
                f"  [{it['source'][:14]}] {it['title'][:48]} → got={domain} want={it['expected']}"
            )
    acc = 1 - len(mismatches) / len(items)
    assert acc >= THRESHOLD, (
        f"A-5 金标准确率 {acc:.1%} < {THRESHOLD:.0%} "
        f"({len(mismatches)}/{len(items)} 误判):\n" + "\n".join(mismatches)
    )
