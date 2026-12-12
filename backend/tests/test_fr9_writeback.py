"""v0.11.0 FR-9 守卫 — Pi 受控写回白名单 (默认关 + 防注入 + 双保险装载)。

红线对照: builtin_fetch 的 GET-only 纪律不受影响 (test_agent_engine.py 既有
断言全保留); 本文件只钉第二注册面 write_ops_registry 的独立契约。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.agent_engine import write_ops_registry as wor
from backend.agent_engine.write_ops_registry import (
    WRITEBACK_ENV,
    WriteOpError,
    read_write_ops,
    render_path,
    write_ops,
    write_ops_enabled,
    write_ops_file,
)

BUILTIN_IDS = {"alerts.ack", "intel.confirm", "artifact.register"}


# ---------------------------------------------------------------- 注册面契约
def test_three_builtin_ops_registered():
    ids = {o.id for o in write_ops()}
    assert ids >= BUILTIN_IDS
    assert len(ids) >= 3  # PRD: 白名单 ≥3 操作


def test_ops_map_to_real_routes():
    """每条 op 的路径模板必须对应 app 中真实注册的 POST 路由 (防幻影白名单)。

    本仓 include 是惰性 ``_IncludedRouter`` (route.path 不展开), 故以 openapi()
    为准 —— 它是运行时可达性的权威视图。
    """
    import re

    from backend.main import app

    paths = app.openapi()["paths"]
    posts = {p for p, ops in paths.items() if "post" in ops}

    def matches(pattern: str, concrete: str) -> bool:
        rx = "^" + re.sub(r"\{[^}]+\}", r"[^/]+", pattern) + "$"
        return re.match(rx, concrete) is not None

    for op in write_ops():
        if "{" in op.path_template:
            assert any(matches(op.path_template, p) for p in posts), op.id
        else:
            assert op.path_template in posts, op.id


def test_declared_body_params_exist_in_schema_or_are_optional():
    """body 参数只能是端点契约认识的字段 (以 alerts.ack note / artifacts 6 字段抽查)。"""
    by_id = {o.id: o for o in write_ops()}
    assert by_id["alerts.ack"].body_params == ("note",)
    assert set(by_id["artifact.register"].body_params) == {
        "run_id", "kind", "title", "content", "format", "content_ref",
    }
    assert by_id["intel.confirm"].body_params == ()


# ---------------------------------------------------------------- 声明校验
def test_add_write_op_rejects_bad_declarations():
    with pytest.raises(WriteOpError):
        wor.add_write_op(id="bad.q", path_template="/api/x?a=1", id_param="", description="d")
    with pytest.raises(WriteOpError):
        wor.add_write_op(id="bad.rel", path_template="api/x", id_param="", description="d")
    with pytest.raises(WriteOpError):  # 模板两个占位但只声明一个 id_param
        wor.add_write_op(id="bad.tpl", path_template="/api/{a}/{b}", id_param="a", description="d")
    with pytest.raises(WriteOpError):  # 静态路径不得带占位
        wor.add_write_op(id="bad.ph", path_template="/api/{ghost}", id_param="", description="d")
    with pytest.raises(WriteOpError):  # 参数名非法 (大写)
        wor.add_write_op(id="bad.param", path_template="/api/x", id_param="",
                         description="d", body_params=("BadName",))


# ---------------------------------------------------------------- 防注入 (越界拒 ≥2)
def test_render_path_injection_rejected():
    op = next(o for o in write_ops() if o.id == "alerts.ack")
    for bad in ("../../etc/passwd", "a/b", "a?x=1", "a b", "", "x" * 65, "1' OR '1'=1", "%2F"):
        with pytest.raises(WriteOpError):
            render_path(op, bad)


def test_render_path_legal_values():
    op = next(o for o in write_ops() if o.id == "alerts.ack")
    assert render_path(op, "01ABC_9-x"[:11]) == "/api/observability/alerts/01ABC_9-x/ack"
    static = next(o for o in write_ops() if o.id == "artifact.register")
    assert render_path(static) == "/api/v1/artifacts"
    with pytest.raises(WriteOpError):
        render_path(static, "should-fail")  # 静态 op 拒收 id


# ---------------------------------------------------------------- 默认关物化
def test_enabled_default_off(monkeypatch):
    monkeypatch.delenv(WRITEBACK_ENV, raising=False)
    assert write_ops_enabled() is False
    monkeypatch.setenv(WRITEBACK_ENV, "0")
    assert write_ops_enabled() is False
    monkeypatch.setenv(WRITEBACK_ENV, "true")  # 只认 "1", 其他值不算开
    assert write_ops_enabled() is False
    monkeypatch.setenv(WRITEBACK_ENV, "1")
    assert write_ops_enabled() is True


def test_materialize_roundtrip(tmp_path):
    target = tmp_path / "agent" / wor.WRITE_OPS_FILENAME
    write_ops_file(target)
    assert target.stat().st_mode & 0o777 == 0o600
    ops = read_write_ops(target)
    assert {o["id"] for o in ops} >= BUILTIN_IDS
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["tool"] == wor.WRITE_TOOL_NAME
    assert all(o["method"] == "POST" for o in payload["ops"])


def test_read_write_ops_fail_closed(tmp_path):
    missing = tmp_path / "nope.json"
    assert read_write_ops(missing) == []
    broken = tmp_path / "broken.json"
    broken.write_text("not json", encoding="utf-8")
    assert read_write_ops(broken) == []
    sneaky = tmp_path / "sneaky.json"
    sneaky.write_text(json.dumps({"ops": [
        {"id": "bad.get", "method": "GET", "path_template": "/api/x", "id_param": ""},
        {"id": "bad.q", "method": "POST", "path_template": "/api/x?a=1", "id_param": ""},
        {"id": "bad.tpl", "method": "POST", "path_template": "/api/{a}/{b}", "id_param": "a"},
        {"id": "ok", "method": "POST", "path_template": "/api/x", "id_param": ""},
    ]}), encoding="utf-8")
    assert [o["id"] for o in read_write_ops(sneaky)] == ["ok"]


def test_agent_dir_toggle_lifecycle(tmp_path, monkeypatch):
    """开关开启才物化; 关闭翻转清残留 (引擎不得读到旧白名单)。"""
    from dataclasses import replace

    from backend.agent_engine.agentdir import ensure_agent_dir
    from backend.agent_engine.config import load_config

    cfg = replace(load_config({}), agent_dir=tmp_path)
    monkeypatch.delenv(WRITEBACK_ENV, raising=False)
    ensure_agent_dir(cfg)
    assert not cfg.write_ops_path.exists()

    monkeypatch.setenv(WRITEBACK_ENV, "1")
    ensure_agent_dir(cfg)
    assert cfg.write_ops_path.is_file()

    monkeypatch.delenv(WRITEBACK_ENV)
    ensure_agent_dir(cfg)
    assert not cfg.write_ops_path.exists()  # 残留清理


def test_supervisor_env_injection_two_states(monkeypatch):
    from backend.agent_engine.config import load_config
    from backend.agent_engine.supervisor import _env

    monkeypatch.delenv(WRITEBACK_ENV, raising=False)
    monkeypatch.delenv(wor.WRITE_OPS_ENV, raising=False)
    cfg = load_config({})
    env = _env(cfg)
    assert WRITEBACK_ENV not in env and wor.WRITE_OPS_ENV not in env

    monkeypatch.setenv(WRITEBACK_ENV, "1")
    env2 = _env(cfg)
    assert env2[WRITEBACK_ENV] == "1"
    assert Path(env2[wor.WRITE_OPS_ENV]).name == wor.WRITE_OPS_FILENAME


def test_fetch_redline_untouched():
    """第二注册面不得污染 builtin_fetch GET-only 红线。"""
    from backend.agent_engine.tools_registry import registry

    eps = registry()
    assert eps, "取数白名单仍须有端点 (FR-8)"
    assert all(e.method == "GET" for e in eps)


# ---------------------------------------------------------------- 升级 job
def _seed_alert(conn, *, level="critical", acked=0, hours_ago=30, detail="{}"):
    from datetime import datetime, timedelta, timezone

    fired = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    cur = conn.execute(
        "INSERT INTO observability_alerts (level, metric, value, threshold, "
        "window_minutes, detail, fired_at, cooldown_until, acked) "
        "VALUES (?, 'api.error_rate_pct', 9.0, 5.0, 60, ?, ?, ?, ?)",
        (level, detail, fired, fired, acked),
    )
    return cur.lastrowid


def _run_sla_job():
    import asyncio

    from backend.scheduler.jobs.maintenance import alert_ack_sla_job

    return asyncio.run(alert_ack_sla_job())


def test_escalation_marks_stale_critical(temp_db, monkeypatch):
    """critical 未 ack 超 24h → detail 落 escalated_at + 不抛 (dispatch 无 channel 即空转)。"""
    from backend.repository import db

    conn = db.get_connection()
    aid = _seed_alert(conn)
    _run_sla_job()
    detail = json.loads(conn.execute(
        "SELECT detail FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0])
    assert "escalated_at" in detail and "escalation" in detail


def test_escalation_skips_fresh_and_acked(temp_db):
    from backend.repository import db

    conn = db.get_connection()
    fresh = _seed_alert(conn, hours_ago=2)          # 未到期
    acked = _seed_alert(conn, acked=1)              # 已闭环
    _run_sla_job()
    for aid in (fresh, acked):
        d = conn.execute("SELECT detail FROM observability_alerts WHERE id = ?", (aid,)).fetchone()[0]
        assert "escalated_at" not in json.loads(d or "{}")


def _load_triage():
    import importlib.util
    from pathlib import Path as _P

    spec = importlib.util.spec_from_file_location(
        "fr9_alert_triage",
        _P(__file__).resolve().parents[2] / "scripts" / "fr9_alert_triage.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_triage_classify_rules():
    """R1 F-I 回改钉值: boundary_violation 必须 detail 命中演练特征才归类,
    真实越界 (无 tmp/pytest/drill 特征) 归 None = 拒绝静默处置。"""
    tri = _load_triage()
    assert tri.classify("api.p95_latency_ms", "2026-12-01T00:00:00+00:00")[0] == "test_load"
    assert tri.classify("api.error_rate_pct", "2026-12-10T00:00:00+00:00")[0] == "llm_outage"
    assert tri.classify("api.error_rate_pct", "2026-11-20T00:00:00+00:00")[0] == "collector_errors"
    hit = tri.classify(
        "executor.boundary_violation", "2026-12-07T00:00:00+00:00",
        '{"run_id": "run-x", "message": "/var/folders/m5/T/tmp9w17xa05"}')
    assert hit is not None and hit[0] == "drill_test"
    real = tri.classify(
        "executor.boundary_violation", "2026-12-07T00:00:00+00:00",
        '{"run_id": "prod-run", "message": "真实生产越界"}')
    assert real is None  # 不可归类 → 脚本拒绝执行, 人工介入
    assert tri.classify("unknown.metric", "2026-12-07T00:00:00+00:00") is None


def test_escalation_cooldown_no_spam(temp_db):
    """24h 内已升级过的不再刷第二条 escalated_at。"""
    from datetime import datetime, timezone

    from backend.repository import db

    conn = db.get_connection()
    aid = _seed_alert(conn)
    _run_sla_job()
    first = json.loads(conn.execute(
        "SELECT detail FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0])["escalated_at"]
    _run_sla_job()
    second = json.loads(conn.execute(
        "SELECT detail FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0])["escalated_at"]
    assert first == second
    assert first.startswith(datetime.now(timezone.utc).strftime("%Y-%m-%d"))
