"""v0.11.0 FR-7 — adoption→boost 接线守卫 (PRD: 采用→boost→排序变化可见).

钉住 knowledge_reuse.auto_recall_for_case 的 boost 语义五条:
1. 采用后分数上升且 reasons 可解释 (诚实可解释, 非黑盒);
2. 封顶 +3 (防单条刷量统治排序);
3. **不放宽文本门槛** — 零文本相关的知识不因采用史被召回;
4. 30 天窗口外不计;
5. skipped/rejected 决策不产生 boost (只数 adopted)。
"""
from __future__ import annotations

from pathlib import Path

from backend.repository.db import get_connection
from backend.services.knowledge_reuse import auto_recall_for_case

_KA = "KA" + "A" * 24
_KB = "KB" + "B" * 24
_CASE = "CASEFR7" + "0" * 19


_CASE_TEXT = {"title": "Log4j 应急排查", "question": "漏洞 如何处置"}
# words = {log4j, 应急排查, 漏洞, 如何处置} — 知识 seed 至少含 2 词过 threshold=2


def _seed_knowledge(kid: str, title: str, body: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO v1_knowledge (id, kind, title, body, status, revision) "
        "VALUES (?, 'pattern', ?, ?, 'published', 1)",
        (kid, title, body),
    )
    conn.commit()


def _adopt(kid: str, *, n: int = 1, decision: str = "adopted",
           days_ago: int = 0, start: int = 0) -> None:
    """写 n 条 adoption (case_id 逐条不同 — FK 要求父行先播种;
    start 供多条 decision 用例错开 UNIQUE(knowledge_id, revision, case_id))。"""
    conn = get_connection()
    for i in range(start, start + n):
        case = _CASE if n == 1 and start == 0 else f"{_CASE[:-2]}{i:02d}"
        conn.execute(
            "INSERT OR IGNORE INTO v1_cases (id, title, question, status, "
            "revision, created_at, updated_at) "
            "VALUES (?, ?, ?, 'open', 1, datetime('now'), datetime('now'))",
            (case, f"boost case {i}", "q"),
        )
        conn.execute(
            "INSERT INTO v1_knowledge_adoptions "
            "(knowledge_id, knowledge_revision, case_id, decision, decided_by, "
            " adopted_at) VALUES (?, 1, ?, ?, 'owner', "
            " datetime('now', ?))",
            (kid, case, decision, f"-{days_ago} days"),
        )
    conn.commit()


def _recall():
    return auto_recall_for_case(_CASE_TEXT, limit=5)


def test_boost_lifts_and_explains(temp_db: Path):
    """同等文本分下, 有采用史的候选升到前面且 reasons 带 boost 说明。"""
    _seed_knowledge(_KA, "Log4j 通用说明", "漏洞 如何处置 背景")
    _seed_knowledge(_KB, "Log4j 处置手册", "漏洞 如何处置 详尽")
    before = _recall()
    by_id = {r["id"]: r for r in before}
    assert by_id[_KA]["score"] == by_id[_KB]["score"]  # 同分基线

    _adopt(_KB, n=2)
    after = {r["id"]: r for r in _recall()}
    assert after[_KB]["score"] == by_id[_KB]["score"] + 2
    assert any("boost +2" in s for s in after[_KB]["reasons"]), after[_KB]["reasons"]
    assert after[_KA]["score"] == by_id[_KA]["score"]  # 无采用史不受影响


def test_boost_capped_at_three(temp_db: Path):
    _seed_knowledge(_KA, "Log4j 背景", "漏洞 如何处置")
    _adopt(_KA, n=5)
    r = {x["id"]: x for x in _recall()}[_KA]
    assert any("×5 (boost +3)" in s for s in r["reasons"]), r["reasons"]


def test_boost_does_not_widen_gate(temp_db: Path):
    """零文本命中 + 有采用史 → 仍不入选 (boost 不改门槛)。"""
    _seed_knowledge(_KA, "无关主题", "与本案文本无交集")
    _adopt(_KA, n=3)
    ids = [r["id"] for r in _recall()]
    assert _KA not in ids


def test_window_excludes_old_adoption(temp_db: Path):
    _seed_knowledge(_KA, "Log4j 旧记录", "漏洞 如何处置")
    _adopt(_KA, n=2, days_ago=40)
    r = {x["id"]: x for x in _recall()}[_KA]
    assert not any("boost" in s for s in r["reasons"]), r["reasons"]


def test_skipped_rejected_no_boost(temp_db: Path):
    _seed_knowledge(_KA, "Log4j 被拒经验", "漏洞 如何处置")
    _adopt(_KA, n=2, decision="skipped")
    _adopt(_KA, n=1, decision="rejected", start=2)
    r = {x["id"]: x for x in _recall()}[_KA]
    assert not any("boost" in s for s in r["reasons"]), r["reasons"]
