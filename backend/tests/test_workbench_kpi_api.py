"""工作台 KPI 面板 API 测试 (v0.8.12 B4.1 / FR-P1-02 / AC-15)。

断言编码 WHY (对齐 scripts/ablation_workbench.py B1 口径):
- suppressed (AI 判无关阻断) 必须计入 K1 分子 —— 不计则与 harness
  「(case + suppressed) / n」口径断裂, 五桶中两条完成路径只剩一条;
- 但 literal_fallback / no_profile 阻断不得计入分子 (harness 分别对应
  字面兜底争议项与 config_or_error), 只计分母 —— 否则 K1 虚高;
- K4 的 intel_rejected 自动联动不是人工决策, 必须从分子剔除;
- 空库/无数据日返回 value=None 而非 0 或报错 (0 与「无样本」语义不同);
- days 参数越界 422 (API 门), 服务层再钳位 (直调防御)。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import workbench_kpi_api
from backend.repository.db import get_connection


@pytest.fixture()
def client(temp_db):
    app = FastAPI()
    app.include_router(workbench_kpi_api.router)
    return TestClient(app)


def _today(offset_days: int = 0) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) + timedelta(days=offset_days)).strftime("%Y-%m-%d")


def _ts(day: str, clock: str = "08:00:00.000") -> str:
    return f"{day}T{clock}+00:00"


def _draft(conn, aid, intel, score, status="draft", case_id=None,
           created=None, updated=None, body="{}", profile="PRF-X"):
    conn.execute(
        "INSERT INTO advice_drafts (id, profile_ref, intel_ref, knowledge_refs_json, "
        "advice_type, body_json, match_score, status, case_id, created_at, updated_at) "
        "VALUES (?, ?, ?, '[]', 'incident_playbook', ?, ?, ?, ?, ?, ?)",
        (aid, profile, intel, body, score, status, case_id,
         _ts(created or _today()), _ts(updated or _today())))


def _supp(conn, intel, decision, judged_by, reason, created=None, reverted=0):
    conn.execute(
        "INSERT INTO advice_suppressions (intel_ref, candidate_profiles, decision, "
        "reason_summary, judged_by, reverted, created_at) "
        "VALUES (?, '[]', ?, ?, ?, ?, ?)",
        (intel, decision, reason, judged_by, reverted, _ts(created or _today())))


def _seed_mixed(conn):
    """当日 5 判定条目: i1 立项 / i2 双建议 open / i3 AI 阻断 / i4 字面阻断 / i5 无画像。"""
    for i in range(1, 11):
        conn.execute(
            "INSERT INTO intel_items (id, intel_domain, item_type, anchor_hotspot_id, "
            "status) VALUES (?, 'vuln', 'brief', ?, 'confirmed')", (f"INTEL{i:02d}", f"H{i:03d}"))
    _draft(conn, "ADV01", "INTEL01", 0.8, status="confirmed", case_id="CASE01")
    _draft(conn, "ADV02", "INTEL02", 0.6)
    _draft(conn, "ADV02B", "INTEL02", 0.4, profile="PRF-Y")  # 同条目第二建议 → K3 取条目级最高分
    _supp(conn, "INTEL03", "no_relevant_profile", "ai", "画像均判无关")
    _supp(conn, "INTEL04", "no_relevant_profile", "literal_fallback", "match_score 判无关")
    _supp(conn, "INTEL05", "no_profile", "literal_fallback", "无启用画像")
    # 昨日: INTEL09 人工 confirm (变迁在今日) / INTEL10 intel_rejected 自动联动 (剔除)
    _draft(conn, "ADV09", "INTEL09", 0.7, status="confirmed",
           created=_today(-1), updated=_today())
    _draft(conn, "ADV10", "INTEL10", 0.5, status="dismissed",
           created=_today(-1), updated=_today(),
           body='{"dismiss_reason": "intel_rejected"}')
    # 昨日阻断 S6 空 reason → 昨日 K5 = 0/1 (审计缺失必须可见, 不能被默认成 100%)
    _supp(conn, "INTEL06", "no_relevant_profile", "ai", "", created=_today(-1))
    conn.commit()


def _day_item(payload, day):
    return next(it for it in payload["items"] if it["date"] == day)


class TestDailyAggregation:
    def test_five_metrics_numerator_denominator(self, client, temp_db):
        """K1~K5 分子分母逐项对账: 五桶归属决定数值, 不是拍脑袋均值。"""
        _seed_mixed(get_connection())
        r = client.get("/api/v1/workbench/kpi?days=7")
        assert r.status_code == 200
        d = _day_item(r.json(), _today())
        # K1: 分子 = {INTEL01(case), INTEL03(AI 阻断)}; literal/no_profile 只在分母
        assert d["k1"]["denominator"] == 5  # INTEL01..05
        assert d["k1"]["numerator"] == 2, "suppressed(ai) 不计入则与 harness 口径断裂"
        assert d["k1"]["case_entries"] == 1 and d["k1"]["suppressed_ai_entries"] == 1
        assert d["k1"]["value"] == pytest.approx(0.4)
        # K2: 有建议条目 INTEL01/02 ÷ 5
        assert d["k2"]["numerator"] == 2 and d["k2"]["value"] == pytest.approx(0.4)
        # K3: with_advice=(0.8+0.6)/2 (同条目取最高分); overall=1.4/5 (无建议计 0)
        assert d["k3"]["with_advice"] == pytest.approx(0.7)
        assert d["k3"]["overall"] == pytest.approx(0.28)
        assert d["k3"]["value"] == d["k3"]["with_advice"], "面板主列 = with_advice"
        # K4: 今日变迁 = ADV09 人工 1 行; ADV10 intel_rejected 自动联动剔除
        assert d["k4"]["numerator"] == 1
        assert d["k4"]["auto_excluded"] == 1, "自动联动计入会把系统行为伪装成人工干预"
        assert d["k4"]["value"] == pytest.approx(0.2)
        # K5: 今日 3 行全有 decision+reason → 1.0
        assert d["k5"] == {"value": 1.0, "numerator": 3, "denominator": 3,
                           "reverted_rows": 0}

    def test_yesterday_bucket(self, client, temp_db):
        """昨日桶: 判定条目 = INTEL09/10/06; S6 空 reason → K5=0/1 可见缺失。"""
        _seed_mixed(get_connection())
        d = _day_item(client.get("/api/v1/workbench/kpi?days=7").json(), _today(-1))
        assert d["k1"]["denominator"] == 3  # 09,10 (draft) + 06 (suppression)
        assert d["k1"]["numerator"] == 1   # INTEL06 ai 阻断 (无 case)
        assert d["k4"]["numerator"] == 0   # 变迁发生在今天, 不回溯昨日
        assert d["k5"] == {"value": 0.0, "numerator": 0, "denominator": 1,
                           "reverted_rows": 0}

    def test_notes_declare_harness_alignment(self, client):
        notes = client.get("/api/v1/workbench/kpi").json()["notes"]
        for key in ("k1", "k2", "k3", "k4", "k5", "harness"):
            assert notes.get(key), f"口径 {key} 缺 notes (与 harness 差异必须显式声明)"
        assert "ablation_workbench" in notes["harness"]


class TestBoundaries:
    def test_empty_db_returns_nulls_not_zero(self, client, temp_db):
        """空库: 7 日桶全在, value=None (无样本 ≠ 0%), 不报错。"""
        r = client.get("/api/v1/workbench/kpi?days=7")
        assert r.status_code == 200
        payload = r.json()
        assert payload["version"] and len(payload["items"]) == 7
        for it in payload["items"]:
            assert it["entries_judged"] == 0
            for k in ("k1", "k2", "k3", "k4", "k5"):
                assert it[k]["value"] is None
                assert it[k]["denominator"] == 0

    def test_days_query_bounds(self, client, temp_db):
        """API 门: days ∈ [1,90]; 越界 422 (拒绝静默钳位掩盖调用错误)。"""
        assert client.get("/api/v1/workbench/kpi?days=0").status_code == 422
        assert client.get("/api/v1/workbench/kpi?days=91").status_code == 422
        assert len(client.get("/api/v1/workbench/kpi?days=1").json()["items"]) == 1

    def test_service_clamps_direct_calls(self, temp_db):
        """服务层防御: 直调越界钳位到 [1,90], 不抛。"""
        from backend.services.workbench_kpi_service import get_daily_kpi
        assert len(get_daily_kpi(0)["items"]) == 1
        assert len(get_daily_kpi(999)["items"]) == 90


class TestRealAppRegistration:
    def test_route_reachable_in_production_app(self):
        """注册链路可达性 (B4 收口补强): 上方用例全部走裸 FastAPI(), 只证明
        handler 口径正确; 若漏改 `_registry_extensions.register_extensions` 或
        `core/routers.py` 白名单, 6 例仍全绿而面板实际 404。
        断言走 `app.openapi()` 而非 `app.routes` —— 本版本 include_router 生成
        `_IncludedRouter` 节点 (无 `.path`), 只有 openapi 契约面反映真实可达端点。
        """
        from backend.main import app

        paths = app.openapi()["paths"]
        assert "/api/v1/workbench/kpi" in paths, "工作台 KPI 未进入生产 app 装配"
        assert "get" in paths["/api/v1/workbench/kpi"], "KPI 必须以 GET 暴露 (面板只读)"


# ── v0.10.0 FR-1: 今日三件事（daily cockpit）────────────────────────────────

def test_daily_cockpit_counts_match_sql(client, temp_db):
    """三列计数必须与直接 SQL 同口径：draft 情报 / approved 未 run action / 到期 review。"""
    conn = get_connection()
    for iid, status in (("D1", "draft"), ("D2", "draft"), ("C1", "confirmed")):
        conn.execute(
            "INSERT INTO intel_items (id, intel_domain, item_type, "
            "anchor_hotspot_id, status) VALUES (?, 'vuln', 'brief', ?, ?)",
            (iid, f"H-{iid}", status))
    # 过期 draft（30 天前更新）不计入待研判 — 与 intel_backlog_sweep 同口径
    conn.execute(
        "INSERT INTO intel_items (id, intel_domain, item_type, anchor_hotspot_id, "
        "status, updated_at) VALUES ('S1', 'vuln', 'brief', 'H-S1', 'draft', "
        "'2020-01-01T00:00:00+00:00')")
    # A1 已审批无 run → 待执行; A2 已审批已有 run → 不计
    for aid in ("A1", "A2"):
        conn.execute(
            "INSERT INTO v1_actions (id, case_id, judgment_id, title, plan, "
            "plan_hash, status) VALUES (?, 'CASE1', 'J1', 't', 'p', 'h', 'approved')",
            (aid,))
    conn.execute(
        "INSERT INTO v1_runs (id, action_id, protocol, trigger_source, "
        "idempotency_key) VALUES ('R1', 'A2', 'pi', 'system', 'k1')")
    # K1 到期 published → 待复用; K2 未到期 / K3 draft 到期 → 均不计
    for kid, status, review_at in (
        ("K1", "published", "2020-01-01T00:00:00+00:00"),
        ("K2", "published", "2099-01-01T00:00:00+00:00"),
        ("K3", "draft", "2020-01-01T00:00:00+00:00"),
    ):
        conn.execute(
            "INSERT INTO v1_knowledge (id, kind, title, body, status, review_at) "
            "VALUES (?, 'principle', ?, 'b', ?, ?)", (kid, kid, status, review_at))
    conn.commit()

    payload = client.get("/api/v1/workbench/kpi").json()
    daily = payload["daily"]

    assert daily["triage"]["count"] == 2
    assert daily["execute"]["count"] == 1
    assert daily["reuse"]["count"] == 1
    assert daily["as_of"]
    # 对象链接：计数之外必须可下钻（PRD FR-1 验收）
    assert {o["id"] for o in daily["triage"]["items"]} == {"D1", "D2"}
    assert [o["id"] for o in daily["execute"]["items"]] == ["A1"]
    assert daily["reuse"]["items"][0]["id"] == "K1"
    assert daily["reuse"]["items"][0]["url"].startswith("/knowledge/v1?due=1#knowledge-")


def test_daily_reuse_timezone_mixed_offsets(client, temp_db):
    """review_at 混合偏移（Z / +00:00 / +08:00）必须按语义时间比较。

    回归背景: 字符串字典序会让 +08:00 的到期行最多晚 8 小时被计数。
    """
    conn = get_connection()
    rows = [
        # 语义均已到期: 2020-01-01T00:00Z / 2020-01-01T08:00+08:00 (=00:00Z)
        ("Z1", "2020-01-01T00:00:00Z"),
        ("P8", "2020-01-01T08:00:00+08:00"),
        # 未到期: 2099 年
        ("FUT", "2099-01-01T00:00:00+08:00"),
    ]
    for kid, review_at in rows:
        conn.execute(
            "INSERT INTO v1_knowledge (id, kind, title, body, status, review_at) "
            "VALUES (?, 'pattern', ?, 'b', 'published', ?)", (kid, kid, review_at))
    conn.commit()

    daily = client.get("/api/v1/workbench/kpi").json()["daily"]
    assert daily["reuse"]["count"] == 2, "Z/+08:00 应按语义时间到期，不得按字符串前缀漏计"
    assert {o["id"] for o in daily["reuse"]["items"]} == {"Z1", "P8"}
