"""v0.11.0 FR-7 — adoption→boost 接线守卫 (PRD: 采用→boost→排序变化可见).

钉住 knowledge_reuse.auto_recall_for_case 的 boost 语义七条:
1. 采用后分数上升且 reasons 可解释 (诚实可解释, 非黑盒);
2. 封顶 +3 (防单条刷量统治排序);
3. **不放宽文本门槛** — 零文本相关的知识不因采用史被召回;
4. 30 天窗口外不计 (含边界钉值: 播种用生产 isoformat, 窗口以
   UTC isoformat cutoff 比较 — R1 复核 P3-1 修复回归);
5. skipped/rejected 决策不产生 boost (只数 adopted);
6. my_decision 回填既有决策 (已决徽标跨刷新的数据源 — R1 P3-2);
7. 无 case id 调用时 my_decision 恒 None (兼容旧调用方)。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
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


def _adopted_at(minutes_ago: int) -> str:
    """与生产写侧 (_utcnow_iso) 同格式的窗口时间。"""
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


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
            " adopted_at) VALUES (?, 1, ?, ?, 'owner', ?)",
            (kid, case, decision, _adopted_at(days_ago * 1440)),
        )
    conn.commit()


def _recall(case_id: str | None = None):
    case = {**_CASE_TEXT, "id": case_id} if case_id else _CASE_TEXT
    return auto_recall_for_case(case, limit=5)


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


def test_window_boundary_isoformat_pinning(temp_db: Path):
    """R1 P3-1 回归: 阈值日窗口外 2 分钟必须不计 (旧空格格式比较会误计),
    窗口内 1 分钟必须计。"""
    _seed_knowledge(_KA, "Log4j 边界一", "漏洞 如何处置")
    _seed_knowledge(_KB, "Log4j 边界二", "漏洞 如何处置")
    conn = get_connection()
    for kid, minutes in ((_KA, 30 * 1440 + 2), (_KB, 30 * 1440 - 60)):
        case = f"CASEFR7B{minutes:018d}"
        conn.execute(
            "INSERT OR IGNORE INTO v1_cases (id, title, question, status, "
            "revision, created_at, updated_at) "
            "VALUES (?, 'b', 'q', 'open', 1, datetime('now'), datetime('now'))",
            (case,),
        )
        conn.execute(
            "INSERT INTO v1_knowledge_adoptions "
            "(knowledge_id, knowledge_revision, case_id, decision, decided_by, "
            " adopted_at) VALUES (?, 1, ?, 'adopted', 'owner', ?)",
            (kid, case, _adopted_at(minutes)),
        )
    conn.commit()
    by_id = {r["id"]: r for r in _recall()}
    assert not any("boost" in s for s in by_id[_KA]["reasons"]), by_id[_KA]["reasons"]
    assert any("boost +1" in s for s in by_id[_KB]["reasons"]), by_id[_KB]["reasons"]


def test_skipped_rejected_no_boost(temp_db: Path):
    _seed_knowledge(_KA, "Log4j 被拒经验", "漏洞 如何处置")
    _adopt(_KA, n=2, decision="skipped")
    _adopt(_KA, n=1, decision="rejected", start=2)
    r = {x["id"]: x for x in _recall()}[_KA]
    assert not any("boost" in s for s in r["reasons"]), r["reasons"]


def test_my_decision_backfill(temp_db: Path):
    """R1 P3-2: 带 case id 召回时, 候选回填该 case 既有决策, 未决为 None。"""
    _seed_knowledge(_KA, "Log4j 已采用", "漏洞 如何处置")
    _seed_knowledge(_KB, "Log4j 已跳过", "漏洞 如何处置")
    _adopt(_KA, n=1)  # decision=adopted, case=_CASE
    _adopt(_KB, n=1, decision="skipped")  # case=_CASE (n==1 start==0)
    by_id = {r["id"]: r for r in _recall(case_id=_CASE)}
    assert by_id[_KA]["my_decision"] == "adopted"
    assert by_id[_KB]["my_decision"] == "skipped"
    # 另一 case 看不到本案决策
    other = {r["id"]: r for r in _recall(case_id=f"{_CASE[:-1]}9")}
    assert other[_KA]["my_decision"] is None


def test_my_decision_none_without_case_id(temp_db: Path):
    """兼容旧调用方: 不带 id 的 case dict → my_decision 恒 None, 无异常。"""
    _seed_knowledge(_KA, "Log4j 无案主", "漏洞 如何处置")
    r = _recall()[0]
    assert r["my_decision"] is None
