#!/usr/bin/env python3
"""边界/接口必要性消融（2026-12-28 复跑；仅改输出路径，逻辑同 2026-12-22 版）。

覆盖：
- E11 旧 /api/agents/run 在 agent_engine gate 关 + token 缺失时是否仍 spawn
- E12 outbound 对 tool_calls 参数的脱敏
- E13 Agent Engine 子进程 env 是否继承 provider key / 后端 token
- E14 默认 gates 下 MCP 21 tools 可解析数
- E10 许可 locked_rule 对 advice adopt/flow 入口的覆盖（纯函数 + 读 controls 证据）

所有写库都在 tempfile.mkdtemp()；不实际 spawn 外部进程（mock subprocess）。
输出：docs/audit/boundary_ablation_2026-12-28.json
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys

sys.path.insert(0, str(ROOT))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="hotspot-boundary-20261222-"))
    os.environ.update({
        "HOTSPOT_DB_PATH": str(tmp / "hotspot.db"),
        "HOTSPOT_WARM_DB_PATH": str(tmp / "hotspot-warm.db"),
        "HOTSPOT_COLD_DB_PATH": str(tmp / "hotspot-cold.db"),
        "HOTSPOT_DATA_DIR": str(tmp / "data"),
        "HOTSPOT_LOG_DIR": str(tmp / "logs"),
        "HOTSPOT_WIKI_ROOT": str(tmp / "wiki"),
        "HOTSPOT_LLM_WIKI_V2_PATH": str(tmp / "wiki"),
        "HOTSPOT_FEATURE_GATES": json.dumps({"extensions": {"agent_engine": False}}),
        "AGENT_ENGINE_AUDIT_LOG": str(tmp / "gateway-audit.jsonl"),
    })
    os.environ.pop("AGENT_ENGINE_TOKEN", None)
    os.environ.pop("AGENT_ENGINE_TOOLS", None)

    out: dict[str, object] = {}

    # E11 ------------------------------------------------------------------
    from backend.repository.db import init_db

    init_db()
    from backend.services import agent_bridge

    agent_bridge.detect_available_agents = lambda cfg: ["pi"]  # type: ignore[assignment]
    captured: dict[str, object] = {}

    class _Proc:
        returncode = 0
        stdout = '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"ok"}]}}\n'
        stderr = ""

    def _fake_run(argv, **kw):
        captured["argv"] = list(argv)
        captured["kw_keys"] = sorted(kw)
        return _Proc()

    agent_bridge.subprocess.run = _fake_run  # type: ignore[assignment]
    result = agent_bridge.run_agent_task("execute", "audit prompt", preferred_agent="pi")
    out["E11_agents_run_gate_off"] = {
        "gate_agent_engine": False,
        "token_set": False,
        "result": result,
        "spawned_argv": captured.get("argv"),
        "subprocess_kwargs": captured.get("kw_keys"),
    }

    # E12 ------------------------------------------------------------------
    from backend.agent_engine import outbound

    msg = [{
        "role": "assistant", "content": "",
        "tool_calls": [{
            "id": "1", "type": "function",
            "function": {"name": "fetch", "arguments": json.dumps({
                "email": "alice@example.com", "token": "Bearer sk-test-123",
            })},
        }],
    }]
    p = outbound.prepare(msg, None)
    out["E12_outbound_tool_calls"] = {
        "tlp": p.tlp, "tlp_source": p.tlp_source,
        "kinds": list(p.kinds), "redactions": p.redactions,
        "arguments_after": p.messages[0]["tool_calls"][0]["function"]["arguments"],
    }

    # E13 ------------------------------------------------------------------
    os.environ["SENSENOVA_API_KEY"] = "audit-sentinel-key"
    os.environ["AGENT_ENGINE_TOKEN"] = "audit-engine-token"
    from backend.agent_engine import supervisor
    from backend.agent_engine.config import load_config

    env = supervisor._env(load_config())
    out["E13_engine_env"] = {
        "provider_key_present": "SENSENOVA_API_KEY" in env,
        "provider_key_value_matches": env.get("SENSENOVA_API_KEY") == "audit-sentinel-key",
        "backend_token_present": "HOTSPOT_API_TOKEN" in env,
        "backend_token_nonempty": bool(env.get("HOTSPOT_API_TOKEN")),
    }

    # E14 ------------------------------------------------------------------
    from backend.main import app
    from backend.api.mcp_types import MCP_TOOLS

    paths = {
        (m.upper(), path)
        for path, item in app.openapi()["paths"].items()
        for m in item
        if m.lower() in ("get", "post", "put", "patch", "delete")
    }
    missing = [
        (t["name"], t["method"], t["fastapi_path"])
        for t in MCP_TOOLS
        if (t["method"].upper(), t["fastapi_path"]) not in paths
    ]
    out["E14_mcp_default_resolvable"] = {
        "declared": len(MCP_TOOLS),
        "resolvable": len(MCP_TOOLS) - len(missing),
        "missing": missing,
    }

    # E10 ------------------------------------------------------------------
    from backend.license.gate import locked_rule

    out["E10_license_lock_coverage"] = {
        "POST /api/v1/cases": locked_rule("/api/v1/cases", "POST"),
        "POST /api/v1/advice/x/adopt": locked_rule("/api/v1/advice/x/adopt", "POST"),
        "POST /api/v1/advice/x/flow/advance": locked_rule("/api/v1/advice/x/flow/advance", "POST"),
        "note": "None = 未被许可墙锁定；controls_e2e_results 已实测 expired 下 adopt/flow 返回 200",
    }

    dest = ROOT / "docs" / "audit" / "boundary_ablation_2026-12-28.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"out={dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
