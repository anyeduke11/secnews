"""v0.11.0 FR-13 — 学习回路面板聚合快照守卫 (GET /api/attention/learning-loop).

钉住 attention_events_service.learning_loop_snapshot 五条契约:
1. 空库诚实空态: 各计数为 0, k3.state=not_recorded, 无伪造;
2. attention 日聚合 + 类型分布 + days 窗口截断;
3. K3 三态判定: demo_user 不计 real → not_recorded; 有 real 无 boost → no_boost;
   有 real 且窗口内 advice_auto_tick meta.boost_applied>0 → normal;
4. recent 联查 v1_knowledge.title (面板可读);
5. 产出目录计数忽略 .gitkeep; 端点真实注册且 200。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.config import config
from backend.repository import db
from backend.repository.db import get_connection
from backend.services import attention_events_service as aes


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_fr13_learning_loop.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


@pytest.fixture(autouse=True)
def fake_wiki_root(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """产出目录指向 tmp, 不读真实 llm-wiki-2.0。"""
    root = tmp_path / "wiki"
    for name in ("digest", "sources", "summaries", "feed"):
        (root / name).mkdir(parents=True)
    (root / "digest" / ".gitkeep").touch()
    (root / "sources" / ".gitkeep").touch()
    (root / "summaries" / "weekly-2026-W50.md").write_text("x")
    (root / "summaries" / "weekly-2026-W49.md").write_text("x")
    from backend.services import knowledge_sync
    monkeypatch.setattr(knowledge_sync, "KNOWLEDGE_DIR", root, raising=False)
    return root


def _now_iso(minutes_ago: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def _attention_at(item_id: str, event_type: str, created_at: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO attention_events (item_id, event_type, detail_json, created_at) "
        "VALUES (?, ?, '{}', ?)",
        (item_id, event_type, created_at),
    )


def _attention(item_id: str, event_type: str, minutes_ago: int) -> None:
    _attention_at(item_id, event_type, _now_iso(minutes_ago))


def _adopt(kid: str, case: str, decided_by: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO v1_knowledge (id, kind, title, body, status, revision) "
        "VALUES (?, 'pattern', ?, 'b', 'published', 1)",
        (kid, f"知识 {kid}"),
    )
    conn.execute(
        "INSERT INTO v1_cases (id, title, question, status, revision, "
        "created_at, updated_at) VALUES (?, 'c', 'q', 'open', 1, "
        "datetime('now'), datetime('now'))",
        (case,),
    )
    conn.execute(
        "INSERT INTO v1_knowledge_adoptions (knowledge_id, knowledge_revision, "
        "case_id, decision, decided_by, adopted_at) "
        "VALUES (?, 1, ?, 'adopted', ?, datetime('now'))",
        (kid, case, decided_by),
    )


def _tick_with_boost(boost: int, minutes_ago: int = 10) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO job_runs (job_id, job_type, started_at, status, meta_json) "
        "VALUES (?, 'advice_auto_tick', ?, 'ok', ?)",
        (f"advice_auto_tick-{minutes_ago}", _now_iso(minutes_ago),
         json.dumps({"boost_applied": boost})),
    )


# ------------------------------------------------------------------ 空态
def test_empty_db_honest_zero_state(temp_db: Path):
    snap = aes.learning_loop_snapshot(30)
    assert snap["attention"]["total_events"] == 0
    assert snap["attention"]["daily"] == []
    assert snap["k3"]["state"] == "not_recorded"
    assert snap["k3"]["state_label"] == "未落账"
    assert snap["k3"]["adoptions"] == {"total": 0, "real": 0, "demo": 0, "by_decision": {}}
    assert snap["k3"]["boost"]["sum_boost_applied"] == 0
    assert snap["dead_letters"]["total"] == 0


# ------------------------------------------------------------------ 回流聚合
def test_attention_daily_and_type_with_window(temp_db: Path):
    # 日桶断言不能依赖墙钟「now-N 分钟」——CI 凌晨 UTC 跑时 now-120min 会跨日
    # (substr(created_at,1,10) 两个键 → daily=2, 2026-12-13 run 49048909031 实证)。
    # 显式锚定今日 UTC 两个固定时刻, 跨午夜/跨时区全免疫。
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    _attention_at("k1", "view", f"{today}T01:30:00+00:00")
    _attention_at("k1", "dwell", f"{today}T09:00:00+00:00")
    _attention("k2", "view", minutes_ago=45 * 24 * 60)  # 45 天前 → 窗口外
    snap = aes.learning_loop_snapshot(30)
    att = snap["attention"]
    assert att["total_events"] == 2  # 窗口外事件不计
    assert att["by_type"] == {"dwell": 1, "view": 1}
    assert len(att["daily"]) == 1  # 两条同属今日
    assert att["daily"][0]["count"] == 2
    assert att["active_days"] == 1
    assert att["first_event_at"] and att["last_event_at"]


# ------------------------------------------------------------------ K3 三态
def test_demo_only_counts_as_not_recorded(temp_db: Path):
    _adopt("KDEMO", "CDEMO0000000000000000000001", "demo_user")
    snap = aes.learning_loop_snapshot(30)
    assert snap["k3"]["adoptions"] == {
        "total": 1, "real": 0, "demo": 1, "by_decision": {"adopted": 1},
    }
    assert snap["k3"]["state"] == "not_recorded"


def test_real_adoption_without_boost_is_no_boost(temp_db: Path):
    _adopt("KREAL", "CREAL0000000000000000000001", "owner")
    snap = aes.learning_loop_snapshot(30)
    assert snap["k3"]["state"] == "no_boost"
    assert snap["k3"]["state_label"] == "无 boost"
    # recent 联查 title (面板可读)
    assert snap["k3"]["recent"][0]["knowledge_title"] == "知识 KREAL"
    assert snap["k3"]["recent"][0]["decided_by"] == "owner"


def test_real_adoption_with_boost_is_normal(temp_db: Path):
    _adopt("KREAL", "CREAL0000000000000000000001", "owner")
    _tick_with_boost(2)
    _tick_with_boost(3, minutes_ago=20)
    snap = aes.learning_loop_snapshot(30)
    assert snap["k3"]["state"] == "normal"
    assert snap["k3"]["boost"]["sum_boost_applied"] == 5
    assert snap["k3"]["boost"]["latest_boost_applied"] == 2  # started_at DESC 首条
    assert snap["k3"]["boost"]["runs_with_meta"] == 2


def test_null_decided_by_not_real(temp_db: Path):
    """decided_by 为 NULL 不计 real (无法证明人工采用) — 钉值防口径漂移。"""
    conn = get_connection()
    conn.execute(
        "INSERT INTO v1_knowledge (id, kind, title, body, status, revision) "
        "VALUES ('KNULL', 'pattern', 't', 'b', 'published', 1)")
    conn.execute(
        "INSERT INTO v1_cases (id, title, question, status, revision, "
        "created_at, updated_at) VALUES ('CNULL0000000000000000000001', "
        "'c', 'q', 'open', 1, datetime('now'), datetime('now'))")
    conn.execute(
        "INSERT INTO v1_knowledge_adoptions (knowledge_id, knowledge_revision, "
        "case_id, decision, adopted_at) VALUES ('KNULL', 1, "
        "'CNULL0000000000000000000001', 'skipped', datetime('now'))")
    snap = aes.learning_loop_snapshot(30)
    assert snap["k3"]["adoptions"]["real"] == 0
    assert snap["k3"]["state"] == "not_recorded"


# ------------------------------------------------------------------ 目录现状
def test_output_dirs_ignore_gitkeep(temp_db: Path, fake_wiki_root: Path):
    snap = aes.learning_loop_snapshot(30)
    dirs = snap["output_dirs"]
    assert dirs["digest"] == {"exists": True, "files": 0, "newest": None}
    assert dirs["summaries"]["files"] == 2
    assert dirs["summaries"]["newest"] in ("weekly-2026-W49.md", "weekly-2026-W50.md")
    assert dirs["feed"]["files"] == 0


# ------------------------------------------------------------------ 端点契约
def test_endpoint_registered_and_200(temp_db: Path):
    from fastapi.testclient import TestClient

    from backend.main import app

    paths = app.openapi()["paths"]
    assert "/api/attention/learning-loop" in paths
    client = TestClient(app)
    _adopt("KEP", "CEP00000000000000000000001", "owner")
    resp = client.get("/api/attention/learning-loop?days=30")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) >= {"window_days", "attention", "k3", "dead_letters", "output_dirs"}
    assert body["k3"]["recent"][0]["knowledge_id"] == "KEP"
