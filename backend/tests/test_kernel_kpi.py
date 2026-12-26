"""D7 / W-6 (v0.9.0 R2): 工作台 KPI 三内核守卫 — 与 drill_v3.py / run_receipt_stats 同源。

验收: 面板数字 = 复跑输出 —
- K1 转化率 = 近 N 日 v1_knowledge 增量 ÷ hotspots 增量 (D-04 主口径 published_at + quality_score>=60;
  独立 SQL 复算一致; 旧 ingested_at 口径仅作 intel_rows_ingested 对照);
- K1 溯源率 = intel 来源知识中 evidence material 全部可解析的占比 (drill traceability);
- K2 回执率 = kpi_service.run_receipt_stats 原样透传 (不造第二套口径);
- K3 boost_applied = advice_auto_tick 的 job_runs.meta_json (最近一次 + 窗口累计)。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import workbench_kpi_api
from backend.domain.enums import Category
from backend.domain.models import HotspotItem
from backend.repository.db import get_connection
from backend.repository.hotspot_repo import HotspotRepository
from backend.services import kernel_kpi_service


@pytest.fixture()
def client(temp_db):
    app = FastAPI()
    app.include_router(workbench_kpi_api.router)
    return TestClient(app)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hotspot(i: int) -> HotspotItem:
    now = datetime.now(timezone.utc) - timedelta(hours=1)
    return HotspotItem(
        id=f"H-KPI-{i}", title=f"t{i}", summary=None, source="s",
        url=f"https://example.com/kpi/{i}",  # type: ignore[arg-type]
        category=Category.AI, published_at=now, fetched_at=now,
        ingested_at=now, score=70, quality_score=70,
    )


def _hotspot_window(i: int, *, published_days_ago: float, ingested_days_ago: float, quality: int) -> HotspotItem:
    """published_at 与 ingested_at 可落在窗口两侧的热点 (D-04 口径守卫用)。"""
    now = datetime.now(timezone.utc)
    published = now - timedelta(days=published_days_ago)
    ingested = now - timedelta(days=ingested_days_ago)
    return HotspotItem(
        id=f"H-KPI-W-{i}", title=f"w{i}", summary=None, source="s",
        url=f"https://example.com/kpi/w/{i}",  # type: ignore[arg-type]
        category=Category.AI, published_at=published, fetched_at=ingested,
        ingested_at=ingested, score=quality, quality_score=quality,
    )


def _seed(conn) -> None:
    HotspotRepository().upsert_many([_hotspot(i) for i in range(3)])
    conn.execute(
        "INSERT INTO v1_materials (id, source_kind, title, content_hash, content_length, fetched_at) "
        "VALUES ('M1', 'url', 'm1', 'h1', 10, ?)", (_now(),)
    )
    rows = [
        ("K1", '[{"material_id": "M1"}]'),          # 溯源可解析
        ("K2", '[{"material_id": "M-MISSING"}]'),   # 材料不存在 → 不可溯源
    ]
    for kid, refs in rows:
        conn.execute(
            "INSERT INTO v1_knowledge (id, kind, title, body, evidence_refs_json, "
            "source_intel_id, created_at, updated_at) VALUES (?, 'pattern', ?, 'b', ?, ?, ?, ?)",
            (kid, kid, refs, f"INTEL-{kid}", _now(), _now()),
        )
    now = datetime.now(timezone.utc)
    conn.execute(
        "INSERT INTO job_runs (job_id, job_type, started_at, status, meta_json) "
        "VALUES ('a-1', 'advice_auto_tick', ?, 'ok', '{\"boost_applied\": 4}')",
        ((now - timedelta(hours=2)).isoformat(),),
    )
    conn.execute(
        "INSERT INTO job_runs (job_id, job_type, started_at, status, meta_json) "
        "VALUES ('a-2', 'advice_auto_tick', ?, 'ok', '{\"boost_applied\": 6}')",
        ((now - timedelta(hours=1)).isoformat(),),
    )
    conn.commit()


class TestKernelKpi:
    def test_k1_conversion_and_traceability(self, temp_db) -> None:
        conn = get_connection()
        _seed(conn)
        k1 = kernel_kpi_service.k1_conversion(7)
        # 独立 SQL 复算 (D-04 主口径: published_at + quality_score>=60)
        since = kernel_kpi_service._since(7)
        hs = conn.execute(
            "SELECT COUNT(*) FROM hotspots WHERE published_at >= ? AND COALESCE(quality_score, 0) >= 60",
            (since,),
        ).fetchone()[0]
        kn = conn.execute("SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ?", (since,)).fetchone()[0]
        assert k1["numerator"] == kn == 2
        assert k1["denominator"] == hs == 3
        assert k1["value"] == round(kn / hs, 4)
        assert k1["traced"] == 1 and k1["intel_rows"] == 2
        assert k1["trace_rate"] == 0.5
        assert "drill_v3" in k1["source"]

    def test_k1_denominator_is_published_at_with_quality_gate(self, temp_db) -> None:
        """D-04 守卫: 主分母按 published_at + quality_score>=60; 回退 ingested_at 必失败。"""
        conn = get_connection()
        HotspotRepository().upsert_many([
            # A: published 窗口内 / ingested 窗口外 → 只计 published
            _hotspot_window(1, published_days_ago=0.5, ingested_days_ago=10, quality=70),
            # B: published 窗口外 / ingested 窗口内 → 只计 ingested 对照
            _hotspot_window(2, published_days_ago=10, ingested_days_ago=0.5, quality=70),
            # C: 窗口内但 quality < 60 → 两口径主值都不计
            _hotspot_window(3, published_days_ago=0.5, ingested_days_ago=0.5, quality=30),
            # D: 窗口内且 quality == 60 (边界) → 计入
            _hotspot_window(4, published_days_ago=0.5, ingested_days_ago=0.5, quality=60),
        ])
        conn.execute(
            "INSERT INTO v1_materials (id, source_kind, title, content_hash, content_length, fetched_at) "
            "VALUES ('M1', 'url', 'm1', 'h1', 10, ?)", (_now(),)
        )
        conn.execute(
            "INSERT INTO v1_knowledge (id, kind, title, body, evidence_refs_json, "
            "source_intel_id, created_at, updated_at) VALUES ('K1', 'pattern', 'k1', 'b', ?, 'INTEL-K1', ?, ?)",
            ('[{"material_id": "M1"}]', _now(), _now()),
        )
        conn.commit()

        k1 = kernel_kpi_service.k1_conversion(7)
        since = kernel_kpi_service._since(7)
        published = conn.execute(
            "SELECT COUNT(*) FROM hotspots WHERE published_at >= ? AND COALESCE(quality_score, 0) >= 60",
            (since,),
        ).fetchone()[0]
        ingested = conn.execute(
            "SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?", (since,)
        ).fetchone()[0]
        # A + D = 2 (published 主口径); B + C + D = 3 (ingested 旧口径)
        assert published == 2 and ingested == 3
        assert k1["denominator"] == published == 2
        assert k1["intel_rows_published"] == 2
        assert k1["intel_rows_ingested"] == ingested == 3
        assert k1["denominator"] != k1["intel_rows_ingested"]  # 老口径回退会改变分母 → 失败
        assert k1["numerator"] == 1
        assert k1["value"] == round(1 / 2, 4)
        assert k1["value"] != round(1 / 3, 4)
        # 溯源率只取决于 knowledge 侧, 不受分母口径影响
        assert k1["intel_rows"] == 1 and k1["traced"] == 1 and k1["trace_rate"] == 1.0

    def test_k1_zero_published_denominator_returns_none(self, temp_db) -> None:
        """published 主分母为 0 时不除零: value=None, 且 ingested 对照仍可区分。"""
        conn = get_connection()
        HotspotRepository().upsert_many([
            _hotspot_window(1, published_days_ago=10, ingested_days_ago=0.5, quality=70),
        ])
        conn.execute(
            "INSERT INTO v1_knowledge (id, kind, title, body, evidence_refs_json, "
            "source_intel_id, created_at, updated_at) VALUES ('K1', 'pattern', 'k1', 'b', '[]', 'INTEL-K1', ?, ?)",
            (_now(), _now()),
        )
        conn.commit()

        k1 = kernel_kpi_service.k1_conversion(7)
        assert k1["denominator"] == 0 and k1["intel_rows_published"] == 0
        assert k1["intel_rows_ingested"] == 1
        assert k1["value"] is None
        assert k1["numerator"] == 1
        assert k1["trace_rate"] == 0.0 and k1["traced"] == 0 and k1["intel_rows"] == 1

    def test_k2_reuses_receipt_stats(self, temp_db) -> None:
        k2 = kernel_kpi_service.k2_receipt(7)
        from backend.services.kpi_service import run_receipt_stats

        base = run_receipt_stats(7)
        for key, value in base.items():
            assert k2[key] == value, f"K2 不得另立口径: {key}"
        assert "run_receipt_stats" in k2["source"]

    def test_k3_boost_from_job_runs(self, temp_db) -> None:
        _seed(get_connection())
        k3 = kernel_kpi_service.k3_boost(7)
        assert k3["latest_boost_applied"] == 6   # 最近一次
        assert k3["sum_boost_applied"] == 10     # 窗口累计
        assert k3["runs_with_meta"] == 2
        assert k3["last_run_at"]

    def test_empty_db_none_semantics(self, temp_db) -> None:
        k = kernel_kpi_service.kernel_kpis(7)
        assert k["k1"]["value"] is None and k["k1"]["trace_rate"] is None
        assert k["k2"]["receipt_rate"] is None
        assert k["k3"]["latest_boost_applied"] is None

    def test_api_payload_includes_kernels(self, client, temp_db) -> None:
        _seed(get_connection())
        body = client.get("/api/v1/workbench/kpi?days=7").json()
        assert body["kernels"]["window_days"] == 7
        assert body["kernels"]["k1"]["value"] == pytest.approx(round(2 / 3, 4))
        assert body["kernels"]["k3"]["latest_boost_applied"] == 6
