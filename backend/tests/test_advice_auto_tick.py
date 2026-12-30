"""B2 advice_auto_tick (推手链路第二段) 单测。

断言意图 (Rule 9):
  - 每轮只处理 interest 加权后 top≤10 —— 一次 tick 不得烧穿 LLM 配额;
  - 兴趣引擎不可用 → 退回上游「最近优先」原序, 链路不停摆 (R2 可见降级);
  - ``generate_for_intel`` 返回 ``[]`` = 成功但已去重 / 无匹配画像, 不计失败
    (否则正常的第二轮 tick 会被误判成熔断);
  - 连续 3 次失败 → 本 tick 熔断且不再尝试剩余候选, 任一次成功清零计数。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

import backend.services.intel_service as intel_service
from backend.repository.settings_repo import SettingsRepository
from backend.scheduler.jobs import maintenance
from backend.services import advice_service

_FAIL_KEY = maintenance._ADVICE_TICK_FAIL_KEY


def _items(n: int) -> list[dict]:
    return [
        {
            "id": f"i{idx}",
            "intel_domain": "vulnerability" if idx % 2 == 0 else "compliance",
            "confidence": 0.5,
            "match_score": 0.0,
        }
        for idx in range(n)
    ]


def _patch_candidates(monkeypatch, items: list[dict]) -> None:
    """绕开 DB 候选装配, 只验 tick 自身的排序/熔断语义。"""
    monkeypatch.setattr(
        maintenance, "_recent_confirmed_intel", lambda *_a, **_k: list(items)
    )
    monkeypatch.setattr(maintenance, "_rank_by_interest", lambda its, **_kw: list(its))


def test_rank_by_interest_applies_domain_boost_and_caps_top(monkeypatch) -> None:
    """v0.9.0 V1-2: 消费**情报轴** boost (经桥映射), 而非 practice 轴恒 1.0 空转。"""

    class _Engine:
        def get_intel_domain_boost_map(self, **_kw) -> dict[str, float]:
            return {"vulnerability": 1.3, "compliance": 0.5}

    monkeypatch.setattr(
        "backend.services.interest_engine_service.InterestEngineService", lambda: _Engine()
    )

    ranked = maintenance._rank_by_interest(_items(14))

    assert maintenance._ADVICE_TICK_TOP == 10
    assert len(ranked) == 10
    # 高 boost 域排前, 低 boost 域被截断
    assert all(it["intel_domain"] == "vulnerability" for it in ranked[:7])
    assert all(it["intel_domain"] == "compliance" for it in ranked[7:])


def test_rank_by_interest_degrades_to_default_order(monkeypatch) -> None:
    def _boom():
        raise RuntimeError("interest unavailable")

    monkeypatch.setattr("backend.services.interest_engine_service.InterestEngineService", _boom)

    ranked = maintenance._rank_by_interest(_items(12))

    assert [it["id"] for it in ranked] == [f"i{n}" for n in range(10)]


def test_recent_confirmed_intel_filters_status_and_window(temp_db, monkeypatch) -> None:
    """候选只取 confirmed 且活跃时间 (updated_at, 缺失回退 created_at) 在窗口内。"""
    now = datetime.now(timezone.utc).isoformat()
    stale = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
    captured: dict = {}

    def _fake_list_items(**kwargs):
        captured.update(kwargs)
        return {"items": [
            {"id": "fresh", "updated_at": now},
            {"id": "stale", "updated_at": stale},
            {"id": "by-created", "updated_at": None, "created_at": now},
        ]}

    monkeypatch.setattr(intel_service, "list_items", _fake_list_items)

    picked = maintenance._recent_confirmed_intel(24)

    assert captured == {"status": "confirmed", "limit": 200}
    assert [p["id"] for p in picked] == ["fresh", "by-created"]


def test_run_advice_tick_breaks_after_three_consecutive_failures(temp_db, monkeypatch) -> None:
    _patch_candidates(monkeypatch, _items(6))
    seen: list[str] = []

    def _fail(intel_ref, **_kw):
        seen.append(intel_ref)
        return None

    monkeypatch.setattr(advice_service, "generate_for_intel", _fail)

    result = maintenance._run_advice_tick()

    assert seen == ["i0", "i1", "i2"]  # 第 3 次失败即熔断, i3..i5 不再尝试
    assert result["attempted"] == 3
    assert result["generated"] == 0
    assert result["fail_count"] == 3
    assert SettingsRepository().get(_FAIL_KEY) == 3


def test_run_advice_tick_success_clears_fail_streak(temp_db, monkeypatch) -> None:
    SettingsRepository().set(_FAIL_KEY, 2)
    _patch_candidates(monkeypatch, _items(2))
    monkeypatch.setattr(
        advice_service, "generate_for_intel", lambda ref, **_kw: [{"id": f"a-{ref}"}]
    )

    result = maintenance._run_advice_tick()

    assert result["generated"] == 2
    assert result["fail_count"] == 0
    assert SettingsRepository().get(_FAIL_KEY) == 0


def test_run_advice_tick_counts_exception_as_failure(temp_db, monkeypatch) -> None:
    """generate_for_intel 抛异常并入失败计数 (不让单条炸掉整轮)。"""
    _patch_candidates(monkeypatch, _items(5))
    seen: list[str] = []

    def _raise(intel_ref, **_kw):
        seen.append(intel_ref)
        raise RuntimeError("llm down")

    monkeypatch.setattr(advice_service, "generate_for_intel", _raise)

    result = maintenance._run_advice_tick()

    assert seen == ["i0", "i1", "i2"]
    assert result["fail_count"] == 3


def test_run_advice_tick_empty_list_is_dedup_skip_not_failure(temp_db, monkeypatch) -> None:
    _patch_candidates(monkeypatch, _items(4))
    monkeypatch.setattr(advice_service, "generate_for_intel", lambda ref, **_kw: [])

    result = maintenance._run_advice_tick()

    assert result == {
        "candidates": 4, "attempted": 4, "generated": 0, "fail_count": 0,
        "pool": 4, "suppressed": 0,
        # v0.11.0 FR-3: tick 新增 trial_generated 观测位 (三态化低相关产出数)
        "trial_generated": 0,
    }
    assert SettingsRepository().get(_FAIL_KEY) == 0


def test_run_advice_tick_skips_round_when_circuit_open(temp_db, monkeypatch) -> None:
    SettingsRepository().set(_FAIL_KEY, maintenance._ADVICE_TICK_FAIL_LIMIT)

    def _never(*_a, **_k):  # pragma: no cover - 熔断后不得触达
        raise AssertionError("熔断开启时不得再取候选/生成")

    monkeypatch.setattr(maintenance, "_recent_confirmed_intel", _never)
    monkeypatch.setattr(advice_service, "generate_for_intel", _never)

    result = maintenance._run_advice_tick()

    assert result["skipped"] == "circuit_open"
    assert result["generated"] == 0


@pytest.mark.asyncio
async def test_advice_auto_tick_job_swallows_tick_crash(temp_db, monkeypatch) -> None:
    """tick 内部异常不得冒泡到调度器 (一次坏轮不影响后续调度)。"""

    def _crash():
        raise RuntimeError("db locked")

    monkeypatch.setattr(maintenance, "_run_advice_tick", _crash)

    await maintenance.advice_auto_tick_job()  # 不抛


# ── v0.9.0 V1: K3 学习回路真生效 (DEV-0461) ─────────────────────────────────

_ENGINE_PATH = "backend.services.interest_engine_service.InterestEngineService"


def test_intel_domain_boost_bridge_axes_are_consistent() -> None:
    """桥表键轴契约 (V1-1): 键 = IntelDomain 除 other 外全部取值, 值 ⊆ PRACTICE_DOMAINS。

    同时断言「两轴原生交集为空」—— 这正是 V1 修复的动机, 若将来有人统一键轴,
    本断言会失败并强制重新审视桥是否还需要存在 (不留僵尸映射)。
    """
    from backend.domain.enums import IntelDomain
    from backend.services.auto_classifier import PRACTICE_DOMAINS
    from backend.services.interest_engine_service import INTEL_DOMAIN_BOOST_BRIDGE

    assert set(INTEL_DOMAIN_BOOST_BRIDGE) == {d.value for d in IntelDomain} - {
        IntelDomain.OTHER.value
    }
    practice = set(PRACTICE_DOMAINS)
    for intel_domain, domains in INTEL_DOMAIN_BOOST_BRIDGE.items():
        assert domains, f"{intel_domain} 桥映射为空"
        assert set(domains) <= practice, f"{intel_domain} 引用了未知 practice 域"
    assert not practice & {d.value for d in IntelDomain}


def test_intel_domain_boost_map_means_practice_boost(temp_db, monkeypatch) -> None:
    """聚合口径 = mean (V1-1 决策): max 会让负反馈永不生效, min 会单域误伤。"""
    from backend.services.interest_engine_service import InterestEngineService

    monkeypatch.setattr(
        InterestEngineService,
        "get_boost_map",
        lambda self, **_kw: {
            "vuln_research": 1.3,
            "pentest": 0.7,          # → vulnerability mean = 1.0
            "compliance": 1.0,
            "data_security": 0.5,    # → compliance_regulatory mean = 0.75
            "network_security": 1.0,
            "appsec": 1.0,
            "crypto_security": 1.0,
            "ai_security": 1.0,
            "threat_hunting": 1.0,
            "incident_response": 1.0,
        },
    )

    boost = InterestEngineService().get_intel_domain_boost_map()

    assert boost["vulnerability"] == pytest.approx(1.0)
    assert boost["compliance_regulatory"] == pytest.approx(0.75)
    assert "other" not in boost


def test_boost_ablation_changes_ranking(temp_db, monkeypatch) -> None:
    """K3 退出判据「关掉 boost 确实导致排序变化」的可复现断言 (V1-6 自动化侧)。

    构造偏好足以翻转名次的一对情报: boost 开 → 低置信热域胜出; boost 关
    (乘子恒 1.0) → 高置信冷域胜出。修复前 boost 恒 1.0, 两条路径同序。
    """
    from backend.services.interest_engine_service import InterestEngineService

    items = [
        {"id": "hot-lowconf", "intel_domain": "vulnerability", "confidence": 0.30, "match_score": 0.0},
        {"id": "cold-hiconf", "intel_domain": "compliance", "confidence": 0.50, "match_score": 0.0},
    ]
    monkeypatch.setattr(
        InterestEngineService, "get_intel_domain_boost_map",
        lambda self, **_kw: {"vulnerability": 2.0, "compliance": 0.5},
    )
    boosted = [it["id"] for it in maintenance._rank_by_interest(items)]
    monkeypatch.setattr(
        InterestEngineService, "get_intel_domain_boost_map",
        lambda self, **_kw: {"vulnerability": 1.0, "compliance": 1.0},
    )
    ablated = [it["id"] for it in maintenance._rank_by_interest(items)]

    assert boosted == ["hot-lowconf", "cold-hiconf"]
    assert ablated == ["cold-hiconf", "hot-lowconf"]
    assert boosted != ablated


def test_rank_by_interest_reports_boost_stats(temp_db, monkeypatch) -> None:
    """stats 三字段口径 (V1-2): applied=命中且乘子≠1, key_miss=未入桥, uniform=其余。"""

    class _Engine:
        def get_intel_domain_boost_map(self, **_kw):
            return {"vulnerability": 1.2, "compliance": 1.0}

    monkeypatch.setattr(_ENGINE_PATH, lambda: _Engine())
    items = _items(6) + [
        {"id": "x", "intel_domain": "other", "confidence": 0.5, "match_score": 0.0}
    ]
    stats: dict = {}

    maintenance._rank_by_interest(items, stats=stats)

    assert stats == {"boost_applied": 3, "boost_uniform": 4, "key_miss": 1}


def test_run_advice_tick_skips_and_counts_active_suppressions(temp_db, monkeypatch) -> None:
    """V1-3: 命中活跃阻断记录的情报既不生成也不计失败 (只从 LLM 配额里剔除)。"""
    _patch_candidates(monkeypatch, _items(3))
    monkeypatch.setattr(
        advice_service, "active_suppression",
        lambda ref, **_kw: ({"id": 1, "decision": "no_relevant_profile"} if ref == "i1" else None),
    )
    seen: list[str] = []
    monkeypatch.setattr(
        advice_service, "generate_for_intel",
        lambda ref, **_kw: (seen.append(ref), [{"id": f"a-{ref}"}])[1],
    )

    result = maintenance._run_advice_tick()

    assert seen == ["i0", "i2"]
    assert result["suppressed"] == 1
    assert result["attempted"] == 2
    assert result["fail_count"] == 0


def test_active_suppression_blocks_only_live_ai_negative(temp_db) -> None:
    """V1-3 判定口径: 仅 decision=no_relevant_profile 且 reverted=0 构成阻断。"""
    from backend.repository.advice_suppress_repo import AdviceSuppressRepository
    from backend.services.advice_service import active_suppression

    repo = AdviceSuppressRepository()
    assert active_suppression("intel-none", repo=repo) is None

    blocked = repo.record(
        intel_ref="intel-ai", decision="no_relevant_profile", judged_by="ai",
        candidate_profiles=["p1"], reason_summary="画像无关",
    )
    env_only = repo.record(intel_ref="intel-env", decision="no_profile", judged_by="literal_fallback")
    other = repo.record(intel_ref="intel-other", decision="other", judged_by="ai")

    hit = active_suppression("intel-ai", repo=repo)
    assert hit is not None and hit["id"] == blocked
    # no_profile 属环境态 (画像还没建), 不永久封禁; other 同理
    assert active_suppression("intel-env", repo=repo) is None
    assert active_suppression("intel-other", repo=repo) is None

    assert repo.mark_reverted(blocked) == 1
    assert active_suppression("intel-ai", repo=repo) is None
    assert env_only and other


def test_archive_downgrades_draft_without_reject_side_effects(temp_db) -> None:
    """V1-4: archive 走状态机但不记 dislike、不计人工驳回。"""
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-arch",
        payload={"title": "过期草案", "severity": "high"},
    )
    assert item["status"] == "draft"

    archived = intel_service.archive(item["id"], "auto_expired: age>7d & conf<0.6")

    assert archived["status"] == "archived"
    assert archived["reject_reason"] == "auto_expired: age>7d & conf<0.6"
    with pytest.raises(Exception):  # 非 draft 不可重复降级
        intel_service.archive(item["id"], "again")


def test_run_intel_backlog_sweep_confirms_and_expires(temp_db, monkeypatch) -> None:
    """V1-4: 高分历史 draft → confirm; 过期低分 draft → archive; 其余留队。

    v0.9.0 A-6 起自动确认门槛为 0.9, 故「高分」样本取 0.95 (旧样本 0.8 现属人审区间)。
    """
    now = datetime.now(timezone.utc).isoformat()
    stale = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    calls: dict[str, list] = {"confirm": [], "archive": []}

    monkeypatch.setattr(intel_service, "list_items", lambda **kw: {
        "items": [
            {"id": "d-high", "confidence": 0.95, "created_at": stale},
            {"id": "d-stale-low", "confidence": 0.2, "created_at": stale},
            {"id": "d-fresh-low", "confidence": 0.2, "created_at": now},
        ],
        "counts": {"draft": {"vulnerability": 3}, "confirmed": {"vulnerability": 1}},
    })
    monkeypatch.setattr(intel_service, "confirm", lambda i, **_kw: calls["confirm"].append(i))
    monkeypatch.setattr(
        intel_service, "archive",
        lambda i, reason=None, **_kw: calls["archive"].append((i, reason)),
    )

    result = maintenance._run_intel_backlog_sweep()

    assert calls["confirm"] == ["d-high"]
    assert [c[0] for c in calls["archive"]] == ["d-stale-low"]
    assert result["confirmed"] == 1
    assert result["archived"] == 1
    assert result["scanned"] == 3
    assert result["truncated"] is False
    # draft_before=3 / total=4 → 清理后剩 1 → 积压率 0.25
    assert result["draft_before"] == 3
    assert result["backlog_rate"] == pytest.approx(0.25)


def test_run_intel_backlog_sweep_gate_rejected_anchor_not_auto_confirmed(
    temp_db, monkeypatch
) -> None:
    """Item #26: gate rejected 锚点的 draft 即使 conf>=θ 也不 auto confirm (留 draft);
    allowed 锚点照常确认 (回归)。覆盖 6h sweep 旁路 (存量 draft 同口径)。"""
    from backend.repository import db

    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "0")
    conn = db.get_connection()
    for hid, gate in (("h-sweep-rej", "rejected"), ("h-sweep-ok", "allowed")):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", f"https://example.com/{hid}", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", "vulnerability", gate),
        )
    conn.commit()

    rejected = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-sweep-rej",
        payload={"summary": "rejected 锚点"}, confidence=0.95,
    )
    allowed = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-sweep-ok",
        payload={"summary": "allowed 锚点"}, confidence=0.95,
    )

    result = maintenance._run_intel_backlog_sweep()

    assert result["confirmed"] == 1
    rej_row = intel_service.get_item(rejected["id"])
    assert (rej_row["status"], rej_row["status_source"]) == ("draft", None)
    ok_row = intel_service.get_item(allowed["id"])
    assert (ok_row["status"], ok_row["status_source"]) == ("confirmed", "auto")


def test_run_intel_backlog_sweep_only_confirms_gate_allowed(temp_db, monkeypatch) -> None:
    """Item #34: 仅 allowed 锚点 draft 可 auto confirm; pending/error/未知/缺失全拒。"""
    from backend.repository import db

    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "0")
    conn = db.get_connection()
    for hid, gate in (
        ("h-sweep-allowed", "allowed"),
        ("h-sweep-pending", "pending"),
        ("h-sweep-error", "error"),
        ("h-sweep-unknown", "weird"),
    ):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", f"https://example.com/{hid}", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", "vulnerability", gate),
        )
    conn.commit()

    items = {
        hid: intel_service.create_manual(
            intel_domain="vulnerability", anchor_hotspot_id=hid,
            payload={"summary": hid}, confidence=0.95,
        )["id"]
        for hid in (
            "h-sweep-allowed", "h-sweep-pending", "h-sweep-error",
            "h-sweep-unknown", "h-sweep-missing",
        )
    }

    result = maintenance._run_intel_backlog_sweep()

    assert result["confirmed"] == 1
    for hid, item_id in items.items():
        row = intel_service.get_item(item_id)
        if hid == "h-sweep-allowed":
            assert (row["status"], row["status_source"]) == ("confirmed", "auto")
        else:
            assert (row["status"], row["status_source"]) == ("draft", None)


def test_run_intel_backlog_sweep_gate_read_failure_fails_closed(
    temp_db, monkeypatch
) -> None:
    """Item #34: sweep 读锚点 gate_status 失败必须 fail-closed (不确认) + warning。"""
    from backend.logging_config import logger as loguru_logger
    from backend.repository import db

    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "0")
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-sweep-ok",
        payload={"summary": "x"}, confidence=0.95,
    )
    conn = db.get_connection()
    conn.execute("DROP TABLE hotspots")
    conn.commit()

    messages: list[str] = []
    handler_id = loguru_logger.add(messages.append, level="WARNING", format="{message}")
    try:
        result = maintenance._run_intel_backlog_sweep()
    finally:
        loguru_logger.remove(handler_id)

    assert result["confirmed"] == 0
    row = intel_service.get_item(item["id"])
    assert (row["status"], row["status_source"]) == ("draft", None)
    assert any("fail-closed" in m and "h-sweep-ok" in m for m in messages)


@pytest.mark.asyncio
async def test_intel_backlog_sweep_job_swallows_crash(temp_db, monkeypatch) -> None:
    def _crash():
        raise RuntimeError("db locked")

    monkeypatch.setattr(maintenance, "_run_intel_backlog_sweep", _crash)

    await maintenance.intel_backlog_sweep_job()  # 不抛


def test_run_intel_backlog_sweep_archives_queue_overflow_low_conf_first(temp_db, monkeypatch) -> None:
    """V1-4 (c): 存活 draft 超上限 → 低分先出队, 同分最旧先出 (可复现消融/续跑)。

    三条 draft 全部 age < 7d 且 conf < θ, 故 (a)(b) 零命中 —— 若没有 (c),
    积压率永远收敛不到 < 30% (真库实测 161 条全为单日批量产出)。
    """
    now = datetime.now(timezone.utc)
    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "1")
    monkeypatch.setattr(intel_service, "list_items", lambda **kw: {
        "items": [
            {"id": "d-mid", "confidence": 0.3, "created_at": now.isoformat()},
            {"id": "d-low", "confidence": 0.1, "created_at": now.isoformat()},
            {"id": "d-low-old", "confidence": 0.1,
             "created_at": (now - timedelta(days=1)).isoformat()},
        ],
        "counts": {"draft": {"vulnerability": 3}},
    })
    calls: list = []
    monkeypatch.setattr(
        intel_service, "archive",
        lambda i, reason=None, **_kw: calls.append((i, reason)),
    )
    monkeypatch.setattr(intel_service, "confirm", lambda i, **_kw: None)

    result = maintenance._run_intel_backlog_sweep()

    assert [c[0] for c in calls] == ["d-low-old", "d-low"]  # 同分按最旧先出
    assert all("queue_overflow" in c[1] for c in calls)
    assert result["archived_overflow"] == 2
    assert result["queue_cap"] == 1
    assert result["confirmed"] == 0 and result["archived"] == 0
    assert result["draft_remaining"] == 1
    assert result["backlog_rate"] == pytest.approx(0.3333, abs=1e-4)  # 1/3, 四位舍入


def test_run_intel_backlog_sweep_queue_cap_zero_disables_overflow_step(temp_db, monkeypatch) -> None:
    """owner 回退口: ``HOTSPOT_INTEL_DRAFT_QUEUE_CAP=0`` 关闭有界队列, 不清溢出。"""
    now = datetime.now(timezone.utc).isoformat()
    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "0")
    monkeypatch.setattr(intel_service, "list_items", lambda **kw: {
        "items": [{"id": f"d{n}", "confidence": 0.1, "created_at": now} for n in range(5)],
        "counts": {"draft": {"vulnerability": 5}},
    })
    monkeypatch.setattr(intel_service, "archive", lambda *a, **k: None)

    result = maintenance._run_intel_backlog_sweep()

    assert result["queue_cap"] == 0
    assert result["archived_overflow"] == 0
    assert result["draft_remaining"] == 5


@pytest.mark.asyncio
async def test_intel_extraction_job_backpressure_skips_feeding(temp_db, monkeypatch) -> None:
    """V1-4 创建侧背压: draft 队列已满 → 本轮不投料, 让清理侧先收敛。"""
    monkeypatch.setenv("HOTSPOT_INTEL_DRAFT_QUEUE_CAP", "50")
    monkeypatch.setattr(maintenance, "_intel_draft_count", lambda: 51)

    def _never(*_a, **_k):  # pragma: no cover - 背压开启时不得触达
        raise AssertionError("背压早退后不得再取候选/建草案")

    monkeypatch.setattr(intel_service, "list_hotspot_candidates", _never)

    await maintenance.intel_extraction_job()  # 不抛 = 早退生效


# ---------------------------------------------------------------------------
# V1-4 env 门槛解析 (F5 reviews/B-V1.md #9): 文档承诺的默认值与钳位必须有断言,
# 否则 owner 按文档设 env 会得到与文档相反的行为 (age=0 → 全量过期)。
# ---------------------------------------------------------------------------
def test_intel_backlog_age_days_default_and_clamp_floor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``HOTSPOT_INTEL_BACKLOG_AGE_DAYS``: 默认 7; ≤0 钳为 1; 非数字回落默认。

    钳 1 而非 0 是刻意的 —— 0 会让 (b) 步 cutoff 落在「现在」, 等于把所有
    低置信 draft 一次性清空, 与 owner 想要的「年龄保护」语义相反。
    """
    monkeypatch.delenv("HOTSPOT_INTEL_BACKLOG_AGE_DAYS", raising=False)
    assert maintenance._intel_backlog_age_days() == 7
    monkeypatch.setenv("HOTSPOT_INTEL_BACKLOG_AGE_DAYS", "30")
    assert maintenance._intel_backlog_age_days() == 30
    monkeypatch.setenv("HOTSPOT_INTEL_BACKLOG_AGE_DAYS", "0")
    assert maintenance._intel_backlog_age_days() == 1
    monkeypatch.setenv("HOTSPOT_INTEL_BACKLOG_AGE_DAYS", "-5")
    assert maintenance._intel_backlog_age_days() == 1
    monkeypatch.setenv("HOTSPOT_INTEL_BACKLOG_AGE_DAYS", "abc")
    assert maintenance._intel_backlog_age_days() == 7


def test_intel_auto_confirm_conf_default_and_clamp_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``HOTSPOT_INTEL_AUTO_CONFIRM_CONF``: 默认 0.9 (v0.9.0 A-6); 钳位 [0,1]; 非数字回落默认。

    该 θ 同时是 sweep (a) 步「自动确认」与 (b) 步「过期降级」的判据, 越界值
    (>1 永不确认 / <0 全部确认) 会让 draft 队列单向堆积或单向清空。
    v0.9.0 A-6 把默认门槛由 0.6 提到 0.9 (自证循环加闸, 卡2 方案 A), 0.6~0.9 留人审。
    """
    monkeypatch.delenv("HOTSPOT_INTEL_AUTO_CONFIRM_CONF", raising=False)
    assert maintenance._intel_auto_confirm_conf() == 0.9
    monkeypatch.setenv("HOTSPOT_INTEL_AUTO_CONFIRM_CONF", "0.8")
    assert maintenance._intel_auto_confirm_conf() == 0.8
    monkeypatch.setenv("HOTSPOT_INTEL_AUTO_CONFIRM_CONF", "1.5")
    assert maintenance._intel_auto_confirm_conf() == 1.0
    monkeypatch.setenv("HOTSPOT_INTEL_AUTO_CONFIRM_CONF", "-0.2")
    assert maintenance._intel_auto_confirm_conf() == 0.0
    monkeypatch.setenv("HOTSPOT_INTEL_AUTO_CONFIRM_CONF", "oops")
    assert maintenance._intel_auto_confirm_conf() == 0.9


# ── v0.10.0 FR-5: job 必须返回 dict, 否则 instrument_job 不落 meta_json ──────

def test_advice_tick_job_returns_result_dict_for_meta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FR-5 守卫: 正常 tick 的返回必须原样含 boost_applied, 供 job_runs.meta_json 落账。

    回归背景: v0.9.0 该函数返回 None, 108 条 advice tick 的 meta 全空, K3 KPI 恒 null。
    """
    payload = {
        "pool": 3, "candidates": 2, "attempted": 2, "generated": 1,
        "boost_applied": 1, "key_miss": 0, "suppressed": 0, "fail_count": 0,
    }
    monkeypatch.setattr(maintenance, "_run_advice_tick", lambda: dict(payload))

    result = asyncio.run(maintenance.advice_auto_tick_job())

    assert result["boost_applied"] == 1
    assert result["generated"] == 1


def test_advice_tick_job_circuit_open_still_returns_meta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """熔断也是「tick 已执行」——必须落 meta 且 boost_applied=0, 不能与未执行混淆。"""
    monkeypatch.setattr(
        maintenance, "_run_advice_tick",
        lambda: {"skipped": "circuit_open", "generated": 0, "fail_count": 3},
    )

    result = asyncio.run(maintenance.advice_auto_tick_job())

    assert result["skipped"] == "circuit_open"
    assert result["boost_applied"] == 0


def test_advice_tick_job_exception_returns_errors_for_failed_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """异常必须返回 errors>0: instrument_job 据此落 ok=False, 不再伪装成功。"""
    def _boom() -> dict:
        raise RuntimeError("tick exploded")

    monkeypatch.setattr(maintenance, "_run_advice_tick", _boom)

    result = asyncio.run(maintenance.advice_auto_tick_job())

    assert result["errors"] == 1
    assert "tick exploded" in result["error"]
    assert result["boost_applied"] == 0


def test_instrumented_tick_lands_meta_and_k3_non_null(
    temp_db, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FR-5 端到端守卫: 经真实 instrument_job 后 meta_json 落库, K3 不得为 null。

    单测此前只验证 job 返回值; 本用例把「返回值 → instrument_job → job_runs →
    kernel_kpi_service.k3_boost」整条链钉死, 防再次出现「返回 dict 但装饰器没落账」。
    """
    from backend.scheduler.jobs._runtime import instrument_job
    from backend.services import kernel_kpi_service

    monkeypatch.setattr(
        maintenance, "_run_advice_tick",
        lambda: {"boost_applied": 3, "generated": 1},
    )
    job = instrument_job("advice_auto_tick")(maintenance.advice_auto_tick_job)
    asyncio.run(job())

    k3 = kernel_kpi_service.k3_boost(1)
    assert k3["runs_with_meta"] == 1
    assert k3["latest_boost_applied"] == 3
    assert k3["latest_boost_applied"] is not None


def test_boost_ordering_flip_pair_ablation(monkeypatch: pytest.MonkeyPatch) -> None:
    """FR-5 消融: 固定池删除 boost 后 ordering_changed=True（翻转对）。"""
    pool = [
        {"id": "c", "intel_domain": "compliance", "confidence": 0.9, "match_score": 0.0},
        {"id": "v", "intel_domain": "vulnerability", "confidence": 0.6, "match_score": 0.0},
    ]

    class _Boosted:
        def get_intel_domain_boost_map(self, **_kw) -> dict[str, float]:
            return {"vulnerability": 2.0, "compliance": 0.5}

    class _NoBoost:
        def get_intel_domain_boost_map(self, **_kw) -> dict[str, float]:
            return {}

    import backend.services.interest_engine_service as ies
    monkeypatch.setattr(ies, "InterestEngineService", _Boosted)
    boosted = [it["id"] for it in maintenance._rank_by_interest(pool)]

    monkeypatch.setattr(ies, "InterestEngineService", _NoBoost)
    plain = [it["id"] for it in maintenance._rank_by_interest(pool)]

    ordering_changed = boosted != plain
    assert boosted == ["v", "c"]
    assert plain == ["c", "v"]
    assert ordering_changed is True
