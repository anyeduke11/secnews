"""v0.11.0 FR-16 — 许可三态 + Ed25519 验签 + 防回拨 + 付费面锁定守卫.

PRD 验收映射: 三态各有测试 (1-4) / 过期付费功能 100% 锁定不崩溃 (9-12) /
时钟回拨防御 ≥1 (6-8) / 校验 P95<100ms (14) / 离线可激活 (4, 纯本地)。
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.license import license_service as ls
from backend.license.gate import LicenseGateMiddleware, locked_rule

_T0 = datetime(2026, 12, 13, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def clock(monkeypatch):
    """可控时钟 + 固定机器指纹 (模块级函数, 内部调用同解析)。"""
    state = {"now": _T0}
    monkeypatch.setattr(ls, "_now", lambda: state["now"])
    monkeypatch.setattr(ls, "machine_id", lambda: "m-testmachine")
    return state


@pytest.fixture
def pubkey(monkeypatch):
    """临时 Ed25519 密钥对: 返回 (私钥, sign 助手) 并把公钥灌进常量。"""
    priv = Ed25519PrivateKey.generate()
    pub_b64 = base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode()
    monkeypatch.setattr(ls, "PUBLIC_KEY_B64", pub_b64)

    def issue(machine: str = "m-testmachine", *, expires: str | None = None,
              product: str = "hotspot") -> str:
        payload = {
            "product": product, "tier": "pro", "v": 1,
            "machine_id": machine,
            "issued_at": _T0.isoformat(), "expires_at": expires,
        }
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        sig = priv.sign(body)
        return (
            base64.urlsafe_b64encode(body).decode().rstrip("=")
            + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")
        )

    return issue


# ---------- 三态 (PRD「trial/active/expired 各有测试」) ----------

def test_trial_starts_lazy(temp_db, clock):
    st = ls.get_status()
    assert st["state"] == "trial" and st["trial_days_left"] == 14
    assert st["trial_started_at"] == _T0.isoformat()
    assert ls._read()["trial_started_at"]  # 持久化


def test_trial_counts_down(temp_db, clock):
    ls.get_status()
    clock["now"] = _T0 + timedelta(days=10)
    st = ls.get_status()
    assert st["state"] == "trial" and st["trial_days_left"] == 4


def test_trial_expires_after_14_days(temp_db, clock):
    ls.get_status()
    clock["now"] = _T0 + timedelta(days=14, minutes=1)
    st = ls.get_status()
    assert st["state"] == "expired" and st["trial_days_left"] == 0


def test_activate_success_and_survives_trial_end(temp_db, clock, pubkey):
    ls.get_status()
    st = ls.activate(pubkey())
    assert st["state"] == "active" and st["activated"] is True
    clock["now"] = _T0 + timedelta(days=365)  # license 永久 → 仍 active
    assert ls.get_status()["state"] == "active"


def test_activate_bad_signature_rejected(temp_db, clock, pubkey):
    blob = pubkey() + "tampered"
    with pytest.raises(ValueError, match="signature invalid"):
        ls.activate(blob)
    assert ls.get_status()["state"] == "trial"  # 失败不污染状态


def test_activate_machine_mismatch(temp_db, clock, pubkey):
    with pytest.raises(ValueError, match="machine_mismatch"):
        ls.activate(pubkey(machine="m-other-box"))


def test_activate_product_mismatch(temp_db, clock, pubkey):
    with pytest.raises(ValueError, match="product mismatch"):
        ls.activate(pubkey(product="other-app"))


def test_activate_expired_license(temp_db, clock, pubkey):
    past = (_T0 + timedelta(days=1)).isoformat()
    ls.get_status()
    clock["now"] = _T0 + timedelta(days=2)
    with pytest.raises(ValueError, match="license_expired"):
        ls.activate(pubkey(expires=past))


def test_active_license_expiry_transitions_to_expired(temp_db, clock, pubkey):
    fut = (_T0 + timedelta(days=30)).isoformat()
    ls.activate(pubkey(expires=fut))
    clock["now"] = _T0 + timedelta(days=31)
    assert ls.get_status()["state"] == "expired"


# ---------- 防时钟回拨 (PRD ≥1 用例) ----------

def test_rollback_beyond_grace_locks_paid(temp_db, clock):
    ls.get_status()
    clock["now"] = _T0 - timedelta(hours=1)  # 回拨超宽限 300s
    st = ls.get_status()
    assert st["state"] == "expired" and st["reason"] == "clock_rollback"


def test_rollback_within_grace_tolerated(temp_db, clock):
    ls.get_status()
    clock["now"] = _T0 - timedelta(seconds=60)
    assert ls.get_status()["state"] == "trial"  # NTP 抖动不误伤


def test_rollback_recovers_after_clock_fix(temp_db, clock):
    ls.get_status()
    clock["now"] = _T0 - timedelta(hours=2)
    assert ls.get_status()["state"] == "expired"
    clock["now"] = _T0 + timedelta(minutes=5)
    st = ls.get_status()
    assert st["state"] == "trial" and st["reason"] is None


# ---------- 付费面锁定 (PRD「过期后 100% 锁定且不崩溃」) ----------

def _mini_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(LicenseGateMiddleware)

    @app.post("/api/v1/runs")
    def create_run():
        return {"ok": True}

    @app.get("/api/v1/runs")
    def list_runs():
        return {"ok": True}

    @app.post("/api/intel/items/x/confirm")
    def confirm_intel():
        return {"ok": True}

    @app.post("/api/observability/alerts/1/ack")
    def ack():
        return {"ok": True}

    @app.get("/api/observability/alerts/active")
    def alerts():
        return {"ok": True}

    return app


def _expired(monkeypatch):
    monkeypatch.setattr(ls, "get_status", lambda: {
        "state": "expired", "reason": None, "trial_days_left": 0,
    })


def test_gate_locks_run_create_when_expired(temp_db, monkeypatch):
    _expired(monkeypatch)
    r = TestClient(_mini_app()).post("/api/v1/runs")
    assert r.status_code == 402
    body = r.json()
    assert body["code"] == "license_expired" and "激活码" in body["message"]
    assert body["locked_domain"] == "/api/v1/runs" and body["retryable"] is False


def test_gate_allows_read_and_free_domains(temp_db, monkeypatch):
    _expired(monkeypatch)
    c = TestClient(_mini_app())
    assert c.get("/api/v1/runs").status_code == 200          # 只读浏览免费
    assert c.post("/api/intel/items/x/confirm").status_code == 200  # 研判域免费
    assert c.get("/api/observability/alerts/active").status_code == 200  # 告警浏览免费
    assert c.post("/api/observability/alerts/1/ack").status_code == 402  # 告警闭环付费


def test_gate_trial_passthrough(temp_db, clock):
    ls.get_status()  # trial 起算
    assert TestClient(_mini_app()).post("/api/v1/runs").status_code == 200


def test_gate_escape_valve(temp_db, monkeypatch):
    _expired(monkeypatch)
    monkeypatch.setenv("HOTSPOT_LICENSE_ENFORCE", "0")
    assert TestClient(_mini_app()).post("/api/v1/runs").status_code == 200


def test_locked_rule_table_pinning():
    """D12 切分表钉值: 行域写全锁 / 告警仅 POST / 其余直通。

    R1 回改补 artifacts (回执) + proposals (审批→双签 Run) — 切分表「行动链
    (审批/run/回执)」三项须齐, 缺任一即 expired 用户可绕直接 API 完成行链。
    """
    W = ("POST", "PUT", "PATCH", "DELETE")
    for p in ("/api/v1/cases", "/api/v1/actions", "/api/v1/runs",
              "/api/proposals", "/api/v1/artifacts",
              "/api/agent-engine", "/api/mcp"):
        for m in W:
            assert locked_rule(p, m) == p, (p, m)
    # v0.11.0 R1: 旧 /api/agents 已转 410 垫片 (不再可写), 前缀锁同步摘除。
    assert locked_rule("/api/agents", "POST") is None
    assert locked_rule("/api/observability/alerts/9/ack", "POST") == "/api/observability/alerts"
    assert locked_rule("/api/observability/alerts/active", "GET") is None
    assert locked_rule("/api/intel/items/1/confirm", "POST") is None
    assert locked_rule("/api/hotspots", "POST") is None
    assert locked_rule("/api/v1/runs", "OPTIONS") is None
    # 读面直通 (免费=只读浏览) + 建议起草域不锁 (研判免费口径, DEV-0551)
    assert locked_rule("/api/v1/artifacts", "GET") is None
    assert locked_rule("/api/proposals/1/approve", "POST") == "/api/proposals"
    # v0.11.0 P1 修复: MCP 写工具直打的 3 个前缀纳入锁表; 只读类 POST 仍免费
    for p in ("/api/favorites", "/api/annotations", "/api/knowledge/items"):
        for m in W:
            assert locked_rule(p, m) == p, (p, m)
    # FR18 边界① owner 裁定 a (2026-12-28): 知识库写免费 → /api/wiki/write 解锁
    assert locked_rule("/api/wiki/write", "POST") is None
    assert locked_rule("/api/wiki/search", "POST") is None
    assert locked_rule("/api/wiki/trace", "POST") is None


# MCP_TOOLS 里 category=read 但走 POST 的只读工具 (不吃付费墙; 显式豁免锁死)
_MCP_READ_POST_EXEMPT = {"wiki_search", "db_trace"}
# FR18 边界① owner 裁定 a (2026-12-28): 知识库写免费 — MCP 卖接入方式不是能力；
# wiki_write 是写工具但 HTTP 面 /api/wiki/write 不锁 (显式免费写豁免，与只读名单分开)
_MCP_FREE_WRITE_EXEMPT = {"wiki_write"}


def test_mcp_non_get_tools_locked_or_exempt():
    """MCP_TOOLS 里所有非 GET 工具: 必须命中锁表, 或在只读豁免名单内 (钉死名单)。

    v0.11.0 P1 修复 (2026-12-28 自动审查 item 11): 此前 /api/mcp 只锁 MCP debug
    路由, add_favorite / remove_favorite / add_annotation / update_knowledge_item
    4 个写工具直打业务路由可绕付费墙; wiki_write 按 FR18 边界① owner 裁定 a
    属免费写豁免 (知识库写免费)。
    """
    from backend.api.mcp_types import MCP_TOOLS

    non_get = [t for t in MCP_TOOLS if t["method"] != "GET"]
    _exempt = _MCP_READ_POST_EXEMPT | _MCP_FREE_WRITE_EXEMPT
    unlocked = [
        t["name"] for t in non_get
        if t["name"] not in _exempt
        and locked_rule(t["fastapi_path"], t["method"]) is None
    ]
    assert unlocked == [], f"MCP 非 GET 工具可绕锁: {unlocked}"
    # 豁免名单只许放行「只读类 POST」, 写工具永不得进名单 (防名单静默扩大)
    by_name = {t["name"]: t for t in MCP_TOOLS}
    for name in _MCP_READ_POST_EXEMPT:
        assert name in by_name, f"豁免名单里的工具不在 MCP_TOOLS: {name}"
        assert by_name[name]["category"] == "read", f"{name} 是写工具, 不得豁免"
    actual_read_post = {
        t["name"] for t in non_get if t["category"] == "read"
    }
    assert actual_read_post == _MCP_READ_POST_EXEMPT
    # 免费写豁免 (owner 裁定 a): 只许 wiki_write，且其路由确实未锁
    for name in _MCP_FREE_WRITE_EXEMPT:
        assert name in by_name, f"免费写豁免里的工具不在 MCP_TOOLS: {name}"
        assert by_name[name]["category"] == "write", f"{name} 是只读工具, 该进只读名单"
        assert locked_rule(by_name[name]["fastapi_path"], by_name[name]["method"]) is None
    actual_unlocked_write = {
        t["name"] for t in non_get
        if t["category"] == "write" and locked_rule(t["fastapi_path"], t["method"]) is None
    }
    assert actual_unlocked_write == _MCP_FREE_WRITE_EXEMPT


def test_gate_mounted_in_production_app():
    from backend.main import app

    assert any(m.cls is LicenseGateMiddleware for m in app.user_middleware)


def test_status_check_p95_local(temp_db, clock):
    ls.get_status()
    t0 = time.perf_counter()
    for _ in range(200):
        ls.get_status()
    per_call_ms = (time.perf_counter() - t0) / 200 * 1000
    assert per_call_ms < 100, f"P95 线 100ms, 实测均值 {per_call_ms:.2f}ms"


def test_issue_cli_contract_matches_service(temp_db, clock, monkeypatch, tmp_path):
    """签发脚本与验签服务契约同源 (payload canonical/编码形态漂移即红)。"""
    import importlib.util
    from pathlib import Path

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        NoEncryption,
        PrivateFormat,
        PublicFormat,
    )

    spec = importlib.util.spec_from_file_location(
        "license_issue", Path(__file__).resolve().parents[2] / "scripts" / "license_issue.py")
    li = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(li)

    key = tmp_path / "ed25519.pem"
    priv = Ed25519PrivateKey.generate()
    key.write_bytes(priv.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    monkeypatch.setattr(ls, "PUBLIC_KEY_B64", base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode())

    ns = argparse.Namespace(key_file=str(key), machine="m-testmachine",
                            days=30, expires=None, tier="pro")
    out = io.StringIO()
    with monkeypatch.context() as m:
        m.setattr("sys.stdout", out)
        assert li.cmd_issue(ns) == 0
    blob = out.getvalue().strip()
    payload = ls.verify_blob(blob)
    assert payload["machine_id"] == "m-testmachine" and payload["product"] == "hotspot"
    assert ls.activate(blob)["state"] == "active"


# ---------- P0-2 (F-02): 服务层付费域兜底 (免费域前缀内的付费动作) ----------

def _seed_draft_advice(tag: str) -> str:
    """在 trial 态种一条 draft advice 并返回其 id (tag 唯一化锚点防止撞键)。"""
    from backend.services import advice_service, intel_service, org_profile_service

    org_profile_service.create_profile(
        name="某银行", industry="金融", tech_stack=["nginx 1.25"],
        compliance_obligations=["等保2.0"],
    )
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id=f"h-p02-{tag}",
        payload={"summary": "nginx 1.25 存在高危缺陷", "title": "nginx 高危缺陷通报"},
    )
    intel_service.confirm(item["id"], source="human")
    created = advice_service.generate_for_intel(
        item["id"],
        ai_caller=lambda p: (
            '{"protection": {"items": ["升级 nginx"], "rationale": "受影响版本"}}'
        ),
    )
    return created[0]["id"]


def _advice_client() -> TestClient:
    from backend.api import advice_api, advice_qa_api, approval_flow_api
    from backend.exceptions import register_exception_handlers

    app = FastAPI()
    app.include_router(advice_api.router)
    app.include_router(advice_qa_api.router)
    app.include_router(approval_flow_api.router)
    register_exception_handlers(app)
    return TestClient(app)


def _case_count() -> int:
    from backend.repository.db import get_connection

    return get_connection().execute("SELECT COUNT(*) FROM v1_cases").fetchone()[0]


def _advice_status(advice_id: str) -> str:
    from backend.repository.advice_repo import AdviceRepository

    return AdviceRepository().get(advice_id)["status"]


def test_service_gate_adopt_402_no_side_effects(temp_db, monkeypatch):
    """过期态 adopt: 先判后确认 → 402 同信封, advice 仍 draft, 零 Case。"""
    aid = _seed_draft_advice("adopt")
    before = _case_count()
    _expired(monkeypatch)

    r = _advice_client().post(f"/api/v1/advice/{aid}/adopt")
    assert r.status_code == 402
    body = r.json()
    assert body["code"] == "license_expired"
    assert body["error_code"] == "license_expired"
    assert body["retryable"] is False and "激活码" in body["message"]
    assert body["locked_domain"] == "cases" and body["license_state"] == "expired"
    assert _advice_status(aid) == "draft"
    assert _case_count() == before


@pytest.mark.parametrize("step", ["adopt", "case", "judgment", "action", "run", "plan"])
def test_service_gate_flow_advance_402_zero_side_effects(temp_db, monkeypatch, step):
    """过期态 flow/advance 任意 step: 入口即 402, 零副作用。"""
    aid = _seed_draft_advice(f"flow-{step}")
    before = _case_count()
    _expired(monkeypatch)

    r = _advice_client().post(
        f"/api/v1/advice/{aid}/flow/advance", json={"step": step}
    )
    assert r.status_code == 402
    assert r.json()["code"] == "license_expired"
    assert r.json()["locked_domain"] == "approval_flow"
    assert _case_count() == before
    assert _advice_status(aid) == "draft"


def test_service_gate_free_domains_still_open(temp_db, monkeypatch):
    """过期态免费域 (confirm/dismiss/qa/GET flow) 不受服务层兜底影响。"""
    from backend.services import advice_qa_service

    aid_confirm = _seed_draft_advice("free-confirm")
    aid_dismiss = _seed_draft_advice("free-dismiss")
    _expired(monkeypatch)
    monkeypatch.setattr(
        advice_qa_service, "qa_draft", lambda _aid: {"ok": True, "stub": True}
    )
    c = _advice_client()
    assert c.post(f"/api/v1/advice/{aid_confirm}/confirm").status_code == 200
    assert c.post(
        f"/api/v1/advice/{aid_dismiss}/dismiss", json={"reason": "过期态仍可关闭"}
    ).status_code == 200
    assert c.post(f"/api/v1/advice/{aid_confirm}/qa").status_code == 200
    assert c.get(f"/api/v1/advice/{aid_confirm}/flow").status_code == 200
    # 中间件切分表不锁 advice 前缀 (防误锁免费域)
    assert locked_rule(f"/api/v1/advice/{aid_confirm}/adopt", "POST") is None


def test_service_gate_trial_passthrough(temp_db):
    """trial 态 (未锁定) adopt 原行为不变: 200 + 真实建 Case。"""
    aid = _seed_draft_advice("trial")
    before = _case_count()
    r = _advice_client().post(f"/api/v1/advice/{aid}/adopt")
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True
    assert _case_count() == before + 1
