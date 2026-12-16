"""DEV-0532 准入闸门 / 分阶段加工 — 守卫测试。

覆盖四类不变量 (不依赖真实网络: ai_hub 调用被替换):
1. 闸门判据: allow / reject / 坏 JSON / 空响应 的结果映射。
2. 加工合流: 双成功 → ready; 单成功 → partial; 双失败 → failed。
3. 写库语义: rejected 打 is_hidden=1; allowed **不**复位 is_hidden。
4. 租约: 卡在 processing 的条目在租约过期后可被重新领取。
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.services import intel_gate_service as svc


def _now_iso(minutes_ago: int = 0) -> str:
    """相对墙钟的 UTC ISO 时间戳 (DEV-0565 手法: 测试与固定日期解耦)。

    闸门窗口 (``DEFAULT_WINDOW_HOURS=168``) 与租约 (``LEASE_TIMEOUT=10min``)
    都相对 ``_utcnow()`` 计算; 硬编码日期会随墙钟推移滑出窗口, 导致守卫测试
    在若干天后变红。这里只换时间来源, 断言意图与断言值不变。
    """
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


@pytest.fixture
def fake_llm(monkeypatch):
    """替换 ai_hub 调用: 按 task 返回预置响应。"""
    state = {"gate": "", "struct": "", "brief": "", "calls": []}

    async def _fake_generate(prompt, *, task="summary", max_tokens=None, temperature=None):
        state["calls"].append(task)
        if task == "gate_verdict":
            return state["gate"]
        if task == "enrich_struct":
            return state["struct"]
        if task == "enrich_brief":
            return state["brief"]
        return ""

    from backend.services.ai_hub import llm_service
    monkeypatch.setattr(llm_service, "generate", _fake_generate)
    return state


def _row(**kw):
    base = {"id": "h1", "title": "某漏洞", "summary": "摘要", "source": "FreeBuf"}
    base.update(kw)
    return base


def test_gate_allow_maps_fields(fake_llm):
    fake_llm["gate"] = json.dumps({
        "verdict": "allow", "role_fit": 4, "topic": "安全", "reason": "漏洞情报",
    })
    out = asyncio.run(svc.judge_one(_row()))
    assert out["gate_status"] == "allowed"
    assert out["gate_verdict"] == "allow"
    assert out["gate_role_fit"] == 4.0
    assert out["gate_topic"] == "安全"


def test_gate_reject_maps_fields(fake_llm):
    fake_llm["gate"] = json.dumps({
        "verdict": "reject", "role_fit": 0, "topic": "其他", "reason": "手机导购",
    })
    out = asyncio.run(svc.judge_one(_row(title="小米 18 开售")))
    assert out["gate_status"] == "rejected"
    assert out["gate_verdict"] == "reject"


@pytest.mark.parametrize("raw", ["", "not json at all", '{"verdict":"maybe"}'])
def test_gate_bad_output_is_error_not_allow(fake_llm, raw):
    """关键契约: 闸门失败**不放行** (与采集热路径 fail-open 语义相反)。"""
    fake_llm["gate"] = raw
    out = asyncio.run(svc.judge_one(_row()))
    assert out["gate_status"] == "error"


def test_gate_exception_is_error(monkeypatch):
    from backend.services.ai_hub import llm_service

    async def boom(*a, **kw):
        raise RuntimeError("provider down")

    monkeypatch.setattr(llm_service, "generate", boom)
    out = asyncio.run(svc.judge_one(_row()))
    assert out["gate_status"] == "error"
    assert "provider down" in out["gate_reason"]


def test_enrich_ready_when_both_succeed(fake_llm):
    fake_llm["struct"] = json.dumps({
        "title_zh": "漏洞标题", "summary": "三句话", "key_points": ["a", "b"],
        "topic": "安全", "severity": "high",
        "entities": {"cve": ["CVE-2026-1"], "product": [], "company": [], "attack_type": []},
        "tags": ["rce"], "confidence": 0.8,
    })
    fake_llm["brief"] = "这是一段导读。"
    out = asyncio.run(svc.enrich_one(_row()))
    assert out["enrich_status"] == "ready"
    assert json.loads(out["enrich_payload"])["severity"] == "high"
    assert out["enrich_brief"] == "这是一段导读。"


def test_enrich_partial_when_one_side_fails(fake_llm):
    fake_llm["struct"] = "not json"
    fake_llm["brief"] = "导读还在。"
    out = asyncio.run(svc.enrich_one(_row()))
    assert out["enrich_status"] == "partial"
    assert out["enrich_payload"] is None
    assert json.loads(out["enrich_errors"])["struct"] == "parse_failed"


def test_enrich_failed_when_both_fail(fake_llm):
    fake_llm["struct"] = ""
    fake_llm["brief"] = ""
    out = asyncio.run(svc.enrich_one(_row()))
    assert out["enrich_status"] == "failed"


def test_empty_struct_json_is_not_ready(fake_llm):
    """复核 B-0532 §2: 模型吐 {} 时不得记成 ready (没内容 ≠ 加工成功)。"""
    fake_llm["struct"] = "{}"
    fake_llm["brief"] = "导读正常。"
    out = asyncio.run(svc.enrich_one(_row()))
    assert out["enrich_status"] == "partial"
    assert out["enrich_payload"] is None
    assert json.loads(out["enrich_errors"])["struct"] == "empty_struct"


def test_struct_normalises_dirty_values(fake_llm):
    """模型给出超长/非法值时必须被收窄, 不能原样进库。"""
    fake_llm["struct"] = json.dumps({
        "title_zh": "x" * 200, "summary": "y" * 900,
        "key_points": ["p"] * 20, "topic": "瞎写", "severity": "URGENT",
        "entities": {"cve": ["a"] * 50}, "tags": ["t"] * 30, "confidence": 9,
    })
    fake_llm["brief"] = "ok"
    out = asyncio.run(svc.enrich_one(_row()))
    payload = json.loads(out["enrich_payload"])
    assert len(payload["title_zh"]) <= 80
    assert len(payload["summary"]) <= 400
    assert len(payload["key_points"]) <= 5
    assert len(payload["tags"]) <= 6
    assert payload["topic"] == "其他"
    assert payload["severity"] == "info"
    assert payload["confidence"] == 1.0


def test_save_gate_hides_on_reject_but_not_unhide_on_allow(temp_db):
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, is_hidden) VALUES ('h1','t','s','https://a/1','tech',"
        "'2026-12-08T00:00:00+00:00','2026-12-08T00:00:00+00:00',0)"
    )
    conn.commit()

    svc.save_gate("h1", {"gate_status": "rejected", "gate_verdict": "reject"})
    assert conn.execute("SELECT is_hidden FROM hotspots WHERE id='h1'").fetchone()[0] == 1

    # 其它路径 (质量检查) 隐藏的条目, 闸门放行不得擅自复位
    svc.save_gate("h1", {"gate_status": "allowed", "gate_verdict": "allow"})
    assert conn.execute("SELECT is_hidden FROM hotspots WHERE id='h1'").fetchone()[0] == 1


def test_expired_lease_is_reclaimable(temp_db):
    from backend.repository.db import get_connection

    conn = get_connection()
    # 条目在窗口内 (1h 前入库), 租约已过期 (60min 前领取 > LEASE_TIMEOUT 10min)
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, gate_status, enrich_status, enrich_leased_at, ingested_at) "
        "VALUES ('h1','t','s','https://a/1','tech',?,?,"
        "'allowed','processing',?,?)",
        (_now_iso(60), _now_iso(60), _now_iso(60), _now_iso(60)),
    )
    conn.commit()
    claimed = svc.claim_enrich_batch(5)
    assert [r["id"] for r in claimed] == ["h1"]


# ── 批次互斥: 手动推进与调度 job 不重复消费同一条 ────────────────────
def test_concurrent_gate_batch_is_skipped_not_duplicated(temp_db, fake_llm):
    """已在跑批次时, 第二次调用直接空跑 (claimed=0), 不再领同一批条目。"""
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, gate_status, ingested_at) VALUES "
        "('h1','某漏洞','s','https://a/1','tech',?,?,'pending',?)",
        (_now_iso(60), _now_iso(60), _now_iso(60)),
    )
    conn.commit()
    fake_llm["gate"] = json.dumps({
        "verdict": "allow", "role_fit": 4, "topic": "安全", "reason": "漏洞",
    })

    async def _race():
        # 第一个批次持锁期间, 第二个批次必须空跑
        async with svc._BATCH_LOCK:
            return await svc.run_gate_batch(5), await svc.run_enrich_batch(5)

    gate_stats, enrich_stats = asyncio.run(_race())
    # skipped=1 让调用方区分「被让行」与「队列真空」(复核 B-0532 §4 补充)
    assert gate_stats == {"claimed": 0, "allowed": 0, "rejected": 0, "error": 0, "skipped": 1}
    assert enrich_stats == {"claimed": 0, "ready": 0, "partial": 0, "failed": 0, "skipped": 1}

    # 锁释放后仍能正常跑
    assert asyncio.run(svc.run_gate_batch(5))["claimed"] == 1


# ── 复核 B-0532 修复项 ────────────────────────────────────────────────
def test_backlog_counts_out_of_window_pending(temp_db):
    """超窗存量必须单列 backlog, 不能被算成「近期待判」(B-0532 §1a)。"""
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.executemany(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, gate_status, ingested_at) VALUES (?,?,?,?,?,?,?,?,?)",
        [
            # 40 天前 → 超窗现存 (> DEFAULT_WINDOW_HOURS=168h)
            ("old", "旧闻", "s", "https://a/old", "tech",
             _now_iso(40 * 24 * 60), _now_iso(40 * 24 * 60),
             "pending", _now_iso(40 * 24 * 60)),
            # 1 小时前 → 窗口内
            ("new", "新闻", "s", "https://a/new", "tech",
             _now_iso(60), _now_iso(60),
             "pending", _now_iso(60)),
        ],
    )
    conn.commit()
    counts = svc.pipeline_counts()
    assert counts["gate"]["pending"] == 2
    assert counts["gate"]["backlog"] == 1

    # 默认窗口只领窗口内那条; 显式 None 才清仓
    assert [r["id"] for r in svc.claim_batch(10)] == ["new"]
    assert {r["id"] for r in svc.claim_batch(10, window_hours=None)} == {"old", "new"}


def test_reset_item_clears_semantic_flags(temp_db):
    """reset_item 恢复可见时必须摘语义门标记, 否则该条永不重扫 (B-0532 §3)。"""
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, is_hidden, quality_flags) VALUES ('r1','t','s','https://a/r1',"
        "'tech','2026-12-08T00:00:00+00:00','2026-12-08T00:00:00+00:00',1,?)",
        (json.dumps(["semantic_checked", "semantic_reject"]),),
    )
    conn.commit()

    assert svc.reset_item("r1") == 1
    row = conn.execute(
        "SELECT is_hidden, quality_flags FROM hotspots WHERE id='r1'"
    ).fetchone()
    assert row["is_hidden"] == 0
    assert json.loads(row["quality_flags"]) == []
    # 事实性隐藏标记不应被清掉
    conn.execute(
        "UPDATE hotspots SET quality_flags=? WHERE id='r1'",
        (json.dumps(["semantic_checked", "no_published_at"]),),
    )
    conn.commit()
    svc.reset_item("r1")
    assert json.loads(
        conn.execute("SELECT quality_flags FROM hotspots WHERE id='r1'").fetchone()[0]
    ) == ["no_published_at"]
    assert svc.reset_item("does-not-exist") == 0
