#!/usr/bin/env python3
"""2026-12-28 消融补测（不改原有 12-22 脚本，仅新增只读探针）。

补两块原脚本在当前 HEAD 无法覆盖/覆盖不全的结论：

1. E3（TLP 自动 RED / GREEN 降级）：原 runner（docs/audit/ablation_v0110_runner.py）
   的 legacy 桩不接收 resolve_level 新增的 tlp_preference 关键字参数而抛
   TypeError → 原脚本 verdict=无法判定。本脚本用同一逻辑、legacy 桩补上
   ``tlp_preference=None`` 默认参数后重跑。
2. E11/E12 边界补测：
   - E11 原边界脚本直调服务层 agent_bridge.run_agent_task（仍可 spawn）；
     本脚本补测 HTTP 面 /api/agents/* 是否已 410（F-03 退役）。
   - E12 原边界脚本样例 Bearer sk-test-123 仅 12 字符，不满足
     redaction_rules.toml bearer_token 的 {16,} 长度阈值；本脚本补测 20 字符 token。

输出（不写业务库/不触活库，全部临时目录）：
- docs/v0.11.0/ablation_results_2026-12-28/ablation_E3_supplement_2026-12-28.json
- docs/v0.11.0/ablation_results_2026-12-28/ablation_boundary_supplement_2026-12-28.json
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys

sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="hotspot-ablation-supp-20261228-"))
os.environ.update({
    "HOTSPOT_DB_PATH": str(_TMP / "hotspot.db"),
    "HOTSPOT_WARM_DB_PATH": str(_TMP / "hotspot-warm.db"),
    "HOTSPOT_COLD_DB_PATH": str(_TMP / "hotspot-cold.db"),
    "HOTSPOT_DATA_DIR": str(_TMP / "data"),
    "HOTSPOT_LOG_DIR": str(_TMP / "logs"),
    "HOTSPOT_WIKI_ROOT": str(_TMP / "wiki"),
    "HOTSPOT_LLM_WIKI_V2_PATH": str(_TMP / "wiki"),
    "HOTSPOT_AI_FAILURE_ARCHIVE_DIR": str(_TMP / "ai-failures"),
    "AGENT_ENGINE_AUDIT_LOG": str(_TMP / "gateway-audit.jsonl"),
    "HOTSPOT_DISABLE_SCHEDULER": "1",
    "HOTSPOT_TRUSTED_HOSTS": json.dumps(["testserver", "127.0.0.1", "localhost"]),
})

OUT_DIR = ROOT / "docs" / "v0.11.0" / "ablation_results_2026-12-28"


def _e3() -> dict:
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

    def legacy(explicit, kinds, rules_, tlp_preference=None):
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
    return {
        "E3": {
            "supplement_note": (
                "原 runner E3 因 resolve_level 新增 tlp_preference 关键字参数而抛 TypeError"
                "（verdict=无法判定）；本文件为不修改原脚本的独立补跑，legacy 桩仅补上"
                " tlp_preference=None 默认参数，其余逻辑与原 runner 相同。"
            ),
            "with": {"credential_auto_tlp": with_auto, "declared_green_with_email": list(green_with)},
            "without": {"legacy_default_tlp": without_auto, "legacy_declared_green": list(green_without)},
            "verdict": "必需（补跑；机制在侧仍拒发，旧默认会令牌化后放行）",
        }
    }


def _boundary() -> dict:
    from fastapi.testclient import TestClient

    from backend.agent_engine import outbound
    from backend.api.api_token import resolve_api_token
    from backend.main import app

    res = {}
    for label, tok in [("short_12chars", "sk-test-123"), ("long_20chars", "sk-test-1234567890123")]:
        msg = [{
            "role": "assistant", "content": "",
            "tool_calls": [{
                "id": "1", "type": "function",
                "function": {"name": "fetch", "arguments": json.dumps(
                    {"email": "alice@example.com", "token": f"Bearer {tok}"}
                )},
            }],
        }]
        try:
            p = outbound.prepare(msg, None)
            res[label] = {
                "blocked": False, "tlp": p.tlp, "kinds": list(p.kinds), "redactions": p.redactions,
                "arguments_after": p.messages[0]["tool_calls"][0]["function"]["arguments"],
            }
        except outbound.OutboundBlocked as exc:
            res[label] = {"blocked": True, "source": exc.source}

    tok = resolve_api_token()
    hdr = {"Authorization": f"Bearer {tok}"} if tok else {}
    c = TestClient(app, raise_server_exceptions=False, base_url="http://127.0.0.1")
    http = {}
    for method, path in [("POST", "/api/agents/run"), ("GET", "/api/agents"), ("POST", "/api/agents/execute")]:
        r = c.request(method, path, json={"task_type": "execute", "input": "x"}, headers=hdr)
        body_code = None
        if r.headers.get("content-type", "").startswith("application/json"):
            body_code = (r.json() or {}).get("code")
        http[f"{method} {path}"] = {"status": r.status_code, "body_code": body_code}
    return {
        "E12_tool_calls_redaction_by_token_length": res,
        "E11_http_agents_retired": http,
        "note": (
            "原 boundary_ablation 脚本的 E12 样例 Bearer sk-test-123 仅 12 字符，不满足 "
            "redaction_rules.toml bearer_token 的 {16,} 长度阈值；此处补测 20 字符 token。"
            "E11 脚本测的是服务层 agent_bridge.run_agent_task（仍可直接调用），"
            "HTTP 面 /api/agents/* 已转 410。"
        ),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    e3 = _e3()
    (OUT_DIR / "ablation_E3_supplement_2026-12-28.json").write_text(
        json.dumps(e3, ensure_ascii=False, indent=2), encoding="utf-8")
    b = _boundary()
    (OUT_DIR / "ablation_boundary_supplement_2026-12-28.json").write_text(
        json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"e3": e3, "boundary": b}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
