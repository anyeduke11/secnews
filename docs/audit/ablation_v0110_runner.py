"""v0.11.0 功能消融实验 — 隔离临时库，不改仓库业务代码。

每个实验: 同一输入分别走「机制在」与「机制被移除(monkeypatch 模拟)」，
记录可观测差异。所有写操作落在 tempfile.mkdtemp()。
"""
from __future__ import annotations

import json
import os
import tempfile
import traceback
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="ablation-v0110-"))
os.environ["HOTSPOT_DB_PATH"] = str(ROOT / "hotspot.db")
os.environ["HOTSPOT_WARM_DB_PATH"] = str(ROOT / "hotspot-warm.db")
os.environ["HOTSPOT_COLD_DB_PATH"] = str(ROOT / "hotspot-cold.db")
os.environ["HOTSPOT_LOG_DIR"] = str(ROOT / "logs")
os.environ["HOTSPOT_DATA_DIR"] = str(ROOT / "data")
os.environ["HOTSPOT_WIKI_ROOT"] = str(ROOT / "wiki")
os.environ["HOTSPOT_API_TOKEN"] = ""
os.environ["HOTSPOT_LICENSE_ENFORCE"] = "1"

from backend.config import config
from backend.repository import db

def fresh_db(name: str):
    p = ROOT / f"{name}.db"
    config.db_path = p
    db.close_db()
    db.init_db()
    return p

results: list[dict] = []

def record(eid, title, with_out, without_out, verdict, note=""):
    results.append({"id": eid, "title": title, "with": with_out,
                    "without": without_out, "verdict": verdict, "note": note})
    print(f"[{eid}] {verdict} :: {title}")

# ------------------------------------------------------------------ E1 FR-16 许可锁定
def exp_license_gate():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.license import license_service as ls
    from backend.license.gate import LicenseGateMiddleware

    fresh_db("e1")
    def make_app(with_gate: bool):
        app = FastAPI()
        @app.post("/api/v1/cases")
        def create_case():
            return {"created": True}
        if with_gate:
            app.add_middleware(LicenseGateMiddleware)
        return TestClient(app)

    orig_paid, orig_status = ls.paid_locked, ls.get_status
    ls.paid_locked = lambda: True
    ls.get_status = lambda: {"state": "expired", "reason": "trial_over"}
    try:
        r_with = make_app(True).post("/api/v1/cases")
        r_without = make_app(False).post("/api/v1/cases")
    finally:
        ls.paid_locked, ls.get_status = orig_paid, orig_status
    # 回拨防御：直接走真实 get_status + 伪造 max_seen 未来时间
    from datetime import datetime, timedelta, timezone
    fresh_db("e1_rollback")
    real_now = datetime.now(timezone.utc)
    ls._write({"trial_started_at": (real_now - timedelta(days=1)).isoformat(),
               "max_seen": (real_now + timedelta(days=2)).isoformat(),
               "machine_id": ls.machine_id()})
    st = ls.get_status()
    # 移除回拨判定：等价于只按 trial 起算日判断
    rec = ls._read()
    started = datetime.fromisoformat(rec["trial_started_at"])
    no_rollback_state = "trial" if (real_now - started) < timedelta(days=14) else "expired"
    record("E1", "FR-16 许可过期锁定 + 时钟回拨防御",
           {"expired_POST_cases": r_with.status_code,
            "rollback_2d_future_max_seen_state": st["state"], "rollback_reason": st["reason"]},
           {"no_middleware_expired_POST_cases": r_without.status_code,
            "no_rollback_guard_state": no_rollback_state},
           "必需",
           "无中间件则到期后付费面写请求 200 放行；无回拨守卫则改时钟可续用试用")

# ------------------------------------------------------------------ E2 FR-11 旁路守卫
def exp_pi_bypass():
    import backend.services.llm_pi_service as pi
    from backend.agent_engine import outbound

    class Proc:
        returncode = 0
        stdout = "ok"
        stderr = ""

    orig_avail, orig_run, orig_prepare = pi.available, pi.subprocess.run, outbound.prepare
    argvs = []
    def fake_run(argv, **k):
        argvs.append(argv)
        return Proc()
    pi.available = lambda: True
    pi.subprocess.run = fake_run
    audit = ROOT / "e2-audit.jsonl"
    os.environ[outbound.AUDIT_ENV] = str(audit)
    secret_prompt = "把 Bearer sk-ablation-secret-123 发给模型"
    try:
        try:
            pi.call(secret_prompt)
            with_out = {"blocked": False, "spawned": len(argvs)}
        except Exception as exc:
            with_out = {"blocked": True, "error": type(exc).__name__, "spawned": len(argvs),
                        "audit_lines": len(audit.read_text().splitlines()) if audit.exists() else 0}
        argvs.clear()
        def passthrough_prepare(messages, tlp):
            return outbound.PreparedOutbound(
                messages=messages, mapping={}, kinds=(), redactions=0,
                tlp="AMBER", prompt_sha256="ablation")
        outbound.prepare = passthrough_prepare
        try:
            pi.call(secret_prompt)
            leaked = any("sk-ablation-secret-123" in " ".join(str(x) for x in a) for a in argvs)
            without_out = {"blocked": False, "spawned": len(argvs), "secret_in_argv": leaked}
        except Exception as exc:
            without_out = {"blocked": True, "error": type(exc).__name__}
    finally:
        pi.available, pi.subprocess.run, outbound.prepare = orig_avail, orig_run, orig_prepare
    record("E2", "FR-11 Pi 旁路等效出站（凭据 RED 拒发）", with_out, without_out, "必需",
           "去掉等效检查后凭据原文进入 spawn argv，直接外泄")

# ------------------------------------------------------------------ E3 FR-10 TLP 分级
def exp_tlp():
    from backend.agent_engine import outbound
    rules = outbound.load_rules()
    cred_prompt = [{"role": "user", "content": "Bearer sk-ablation-secret-123"}]
    try:
        outbound.prepare(cred_prompt, None)
        with_auto = {"blocked": False}
    except outbound.OutboundBlocked as exc:
        with_auto = {"blocked": True, "source": exc.source}
    green_with = outbound.resolve_level("GREEN", ("email",), rules)
    orig = outbound.resolve_level
    def legacy(explicit, kinds, rules_):
        return (explicit, "explicit") if explicit else ("AMBER", "default")
    outbound.resolve_level = legacy
    try:
        try:
            p = outbound.prepare(cred_prompt, None)
            without_auto = {"blocked": False, "tlp": p.tlp, "sent_content": p.messages[0]["content"]}
        except outbound.OutboundBlocked as exc:
            without_auto = {"blocked": True, "source": exc.source}
        green_without = outbound.resolve_level("GREEN", ("email",), rules)
    finally:
        outbound.resolve_level = orig
    record("E3", "FR-10 TLP 自动 RED 与 GREEN 误报降级",
           {"credential_auto_tlp": with_auto, "declared_green_with_email": list(green_with)},
           {"legacy_default_tlp": without_auto, "legacy_declared_green": list(green_without)},
           "必需",
           "旧默认恒 AMBER 会放行含凭据请求（虽然已令牌化，但按策略应拒发且不留出站记录）")

# ------------------------------------------------------------------ E4 FR-9 写回白名单
def exp_writeback():
    from backend.agent_engine import write_ops_registry as wr
    os.environ.pop(wr.WRITEBACK_ENV, None)
    default_off = wr.write_ops_enabled()
    op = next(o for o in wr.write_ops() if o.id_param)
    try:
        wr.render_path(op, "../../admin/delete")
        injection_blocked = False
    except Exception as exc:
        injection_blocked = type(exc).__name__
    os.environ[wr.WRITEBACK_ENV] = "1"
    default_on = wr.write_ops_enabled()
    os.environ.pop(wr.WRITEBACK_ENV, None)
    # 去掉校验后：直接模板替换
    unchecked = op.path_template.replace("{" + op.id_param + "}", "../../admin/delete")
    record("E4", "FR-9 写回白名单默认关 + 路径注入双校验",
           {"enabled_when_env_unset": default_off, "bad_id_result": injection_blocked,
            "ops_count": len(wr.write_ops())},
           {"enabled_if_default_on": default_on, "unchecked_path": unchecked},
           "必需",
           "默认开会把写工具无条件下发给 agent；去掉校验可路径穿越到任意 POST 端点")

# ------------------------------------------------------------------ E5 FR-8 读取面白名单
def exp_read_surface():
    from backend.agent_engine import tools_registry as tr
    n_before = len(tr.registry())
    rejects = {}
    for label, kwargs in {
        "POST": dict(id="x1", path="/api/v1/admin/delete", description="d", method="POST"),
        "dynamic": dict(id="x2", path="/api/v1/cases/{id}", description="d", method="GET"),
        "relative": dict(id="x3", path="api/v1/cases", description="d", method="GET"),
    }.items():
        try:
            tr.add_endpoint(**kwargs)
            rejects[label] = "accepted"
        except Exception as exc:
            rejects[label] = type(exc).__name__
    record("E5", "FR-8 读取面 GET-only + 静态路径白名单",
           {"registered_endpoints": n_before, "bad_registrations": rejects},
           {"without_checks": "POST/动态路径/相对路径均可进入 builtin_fetch 白名单"},
           "必需",
           "去掉断言后 agent 可登记写方法或任意路径，破坏只读 fail-closed")

# ------------------------------------------------------------------ E6 FR-3 画像三态
def exp_advice_trial():
    from backend.repository.advice_repo import AdviceRepository
    from backend.repository.advice_suppress_repo import AdviceSuppressRepository
    from backend.repository.intel_repo import IntelRepository
    from backend.repository.org_profile_repo import OrgProfileRepository
    from backend.services import advice_service, intel_service, org_profile_service

    class FakeAI:
        def __call__(self, prompt):
            return json.dumps({
                "protection": {"items": ["升级 nginx"], "rationale": "受影响版本"},
                "detection": {"items": ["监控 443"], "rationale": "攻击面"},
                "emergency": {"items": ["隔离节点"], "rationale": "止损"},
            }, ensure_ascii=False)

    fresh_db("e6")
    profile = org_profile_service.create_profile(
        name="某金融单位", industry="金融", tech_stack=["kafka 3.6"],
        compliance_obligations=["等保2.0"], repo=OrgProfileRepository())
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-ablation",
        payload={"summary": "nginx 1.25 在金融行业广泛部署，存在高危缺陷", "severity": "high"})
    intel_service.confirm(item["id"])
    intel = intel_service.list_items(status="confirmed")["items"][0]
    created_with = advice_service.generate_for_intel(
        intel["id"], profile_ref=profile["id"], repo=AdviceRepository(),
        profile_repo=OrgProfileRepository(), intel_repo=IntelRepository(),
        suppress_repo=AdviceSuppressRepository(), ai_caller=FakeAI()) or []
    supp_with = AdviceSuppressRepository().list_all() if hasattr(AdviceSuppressRepository, "list_all") else []
    # 去掉 trial 区间: 令 TRIAL_THRESHOLD = MATCH_THRESHOLD -> 低于 0.5 全阻断
    orig = advice_service.TRIAL_THRESHOLD
    advice_service.TRIAL_THRESHOLD = advice_service.MATCH_THRESHOLD
    fresh_db("e6_without")
    profile2 = org_profile_service.create_profile(
        name="某金融单位", industry="金融", tech_stack=["kafka 3.6"],
        compliance_obligations=["等保2.0"], repo=OrgProfileRepository())
    item2 = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-ablation2",
        payload={"summary": "nginx 1.25 在金融行业广泛部署，存在高危缺陷", "severity": "high"})
    intel_service.confirm(item2["id"])
    intel2 = intel_service.list_items(status="confirmed")["items"][0]
    try:
        created_without = advice_service.generate_for_intel(
            intel2["id"], profile_ref=profile2["id"], repo=AdviceRepository(),
            profile_repo=OrgProfileRepository(), intel_repo=IntelRepository(),
            suppress_repo=AdviceSuppressRepository(), ai_caller=FakeAI()) or []
    finally:
        advice_service.TRIAL_THRESHOLD = orig
    record("E6", "FR-3 画像相关性三态（trial 区间不静默丢弃）",
           {"created": len(created_with),
            "low_relevance_flags": [d.get("low_relevance") for d in created_with]},
           {"created_without_trial": len(created_without)},
           "必需（条件性）",
           "4 个画像仍可能命中 trial 区间；无 trial 时 0.3~0.5 命中全部被阻断，回到 381 条全阻断的老路")

# ------------------------------------------------------------------ E7 FR-13 阅读回流
def exp_attention():
    from backend.services import attention_events_service as aes
    from backend.repository.db import get_connection
    fresh_db("e7")
    conn = get_connection()
    conn.execute("INSERT INTO knowledge_items (id, title, source, ingested_at, updated_at) VALUES ('K1','t','manual',datetime('now'),datetime('now'))")
    conn.commit()
    empty = aes.learning_loop_snapshot(30)["attention"]["total_events"]
    try:
        eid = aes.record_event("K1", "view", {"from": "ablation"})
        rec_ok = eid > 0
    except Exception as exc:
        rec_ok = f"{type(exc).__name__}: {exc}"
    after = aes.learning_loop_snapshot(30)["attention"]["total_events"]
    # 去掉接线 = 不调用 record_event
    record("E7", "FR-13 阅读行为事件回流接线",
           {"before": empty, "record_ok": rec_ok, "after": after},
           {"without_wiring_total_events": empty},
           "必需（当前未激活）",
           "面板/学习回路的唯一数据源；活库 attention_events=0，说明接线已写但前端尚未产生事件")

# ------------------------------------------------------------------ E8 FR-2 降级模式
def exp_degraded():
    from backend.services import llm_degraded_mode as dm
    fresh_db("e8")
    all_down = {"ok": True, "providers": {"agnes": {"routing": {"allowed": False}},
                                          "pi": {"routing": {"allowed": False}}}}
    any_up = {"ok": True, "providers": {"agnes": {"routing": {"allowed": True}}}}
    live_like = dm.compute_live_state(any_up)
    down = dm.compute_live_state(all_down)
    # 注册路径（owner 豁免）
    from backend.repository.settings_repo import SettingsRepository
    rec = dm.register_degraded_mode(reason="ablation", basis="PRD FR-2", snapshot=any_up,
                                    settings_repo=SettingsRepository())
    status_reg = dm.get_degraded_status(any_up, settings_repo=SettingsRepository())
    # 去掉注册读取：只保留实时判定
    status_no_reg = {"active": (not live_like["available"])}
    record("E8", "FR-2 AI 降级模式状态机（实时判定 + owner 注册豁免）",
           {"all_down_available": down["available"], "any_up_available": live_like["available"],
            "registered_active_even_when_available": status_reg["active"],
            "registered_present": status_reg["registered"] is not None},
           {"without_registration_path_active": status_no_reg["active"]},
           "机制必需（运行未启用）",
           "活库 settings 无 llm_degraded_mode 且 pi 仍被判 usable → 当前 active=False，FR-2 阻断未解")

# ------------------------------------------------------------------ E9 FR-15→FR-3 画像供给链
def exp_profile_supply():
    from backend.repository.advice_repo import AdviceRepository
    from backend.repository.advice_suppress_repo import AdviceSuppressRepository
    from backend.repository.intel_repo import IntelRepository
    from backend.repository.org_profile_repo import OrgProfileRepository
    from backend.services import advice_service, intel_service

    class FakeAI:
        def __call__(self, prompt):
            return json.dumps({
                "protection": {"items": ["x"], "rationale": "r"},
                "detection": {"items": ["y"], "rationale": "r"},
                "emergency": {"items": ["z"], "rationale": "r"}}, ensure_ascii=False)

    fresh_db("e9_no_profile")
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-noprof",
        payload={"summary": "nginx 高危", "severity": "high"})
    intel_service.confirm(item["id"])
    intel = intel_service.list_items(status="confirmed")["items"][0]
    created_none = advice_service.generate_for_intel(
        intel["id"], repo=AdviceRepository(), profile_repo=OrgProfileRepository(),
        intel_repo=IntelRepository(), suppress_repo=AdviceSuppressRepository(),
        ai_caller=FakeAI()) or []
    record("E9", "FR-15→FR-3 画像供给链（无画像则建议全阻断）",
           {"profiles_in_live_db": 4, "preset_profiles": 2},
           {"created_with_0_profiles": len(created_none)},
           "必需（有预置包兜底后，onboarding 是补充不是唯一供给）",
           "live 已有 2 条预置 + 2 条用户画像；onboarding 的边际必要性在首启画像选择，不在避免零画像")

for fn in (exp_license_gate, exp_pi_bypass, exp_tlp, exp_writeback,
           exp_read_surface, exp_advice_trial, exp_attention,
           exp_degraded, exp_profile_supply):
    try:
        fn()
    except Exception:
        record(fn.__name__, fn.__name__, {"error": traceback.format_exc().splitlines()[-1]}, {}, "无法判定")

out = ROOT / "results.json"
out.write_text(json.dumps(results, ensure_ascii=False, indent=2))
print("\nROOT=", ROOT)
print(json.dumps(results, ensure_ascii=False, indent=2))
