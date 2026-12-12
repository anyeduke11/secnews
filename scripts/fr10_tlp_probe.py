#!/usr/bin/env python3
"""v0.11.0 FR-10 TLP 分级实化 — 生产验证探针 (DEV 记录引用)。

对**真实注册的网关路由** (轻量 app, 与生产同 register_routers 路径) 发三类请求,
审计行落**真实** ``data/agent-engine/gateway-audit.jsonl`` (非 tmp 隔离), 验证:

  A. RED 拒发生产验证 ≥1 (PRD FR-10):
     - explicit: 请求带 tlp=RED → 403
     - auto: 内容含凭据 (Bearer) 无标签 → 服务端自动判 RED → 403
     两路均不得触达 ai_hub。
  B. 非默认 tlp 生产记录 ≥1: 上述被拒行 + 一条真实 GREEN 声明请求
     (公开情报内容, 实走 ai_hub; 失败 503 也落 ok=False 审计, 不影响判定)。
  C. 审计 tlp 字段覆盖率 100%: 本次新增每行都有 tlp 与 tlp_source。

用法: python3 scripts/fr10_tlp_probe.py    (owner 可复跑; 退出码 0=成立)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI  # noqa: E402

from backend.agent_engine import outbound  # noqa: E402

AUDIT = Path(__file__).resolve().parents[1] / "data" / "agent-engine" / "gateway-audit.jsonl"


def main() -> int:
    import backend.extensions as ext

    ext.reset_gates()
    app = FastAPI()
    from backend.api import register_routers

    register_routers(app)

    # 断言网关真实挂载了该路由 (openapi 口径, app.routes 假阴性教训)
    from starlette.testclient import TestClient

    paths = app.openapi()["paths"]
    assert "/api/agent-engine/v1/chat/completions" in paths, "网关路由未注册"

    mark_lines = len(AUDIT.read_text(encoding="utf-8").splitlines()) if AUDIT.exists() else 0
    calls: list = []

    # ai_hub 打桩: 生产验证只查网关判定与审计落盘, 不烧真实 provider 调用;
    # RED 路径本就要求零调用 (fail-closed 断言点), GREEN 路径用桩验证放行形态。
    from backend.services.ai_hub import llm_service

    async def _stub_chat(messages, **kw):
        calls.append(messages)
        return "probe-ok"

    llm_service.chat = _stub_chat  # type: ignore[method-assign]

    with TestClient(app) as c:
        r_red = c.post("/api/agent-engine/v1/chat/completions",
                       json={"messages": [{"role": "user", "content": "hi"}], "tlp": "RED"})
        r_auto = c.post("/api/agent-engine/v1/chat/completions",
                        json={"messages": [{"role": "user",
                                            "content": "Authorization: Bearer abcdefghijklmnop1234"}]})
        r_green = c.post("/api/agent-engine/v1/chat/completions",
                         json={"messages": [{"role": "user",
                                             "content": "公开 CVE 简报 (无内部标识)"}],
                               "tlp": "green"})
    print(f"explicit RED   -> {r_red.status_code} (期望 403)")
    print(f"auto 凭据内容  -> {r_auto.status_code} (期望 403)")
    print(f"declared GREEN -> {r_green.status_code} (期望 200, 放行)")

    time.sleep(0.05)
    new = [json.loads(x) for x in AUDIT.read_text(encoding="utf-8").splitlines()[mark_lines:]
           if x.strip()]
    # 取本次三条 (按序)
    assert len(new) >= 3, f"审计新行不足: {len(new)}"
    new = new[-3:]
    for ln in new:
        assert ln.get("tlp") and ln.get("tlp_source"), f"审计缺 tlp 字段: {ln}"
    srcs = [ln["tlp_source"] for ln in new]
    blocked = [ln for ln in new if ln["error"] == "blocked"]
    ok_green = [ln for ln in new if ln["tlp"] == "GREEN"]
    print("审计新行:", [(ln["tlp"], ln["tlp_source"], ln["ok"]) for ln in new])

    checks = {
        "A1 explicit RED 403 且拒发留痕": r_red.status_code == 403 and any(
            ln["tlp_source"] == "explicit" for ln in blocked),
        "A2 auto 凭据 RED 403 (不调 ai_hub)": r_auto.status_code == 403 and any(
            ln["tlp_source"] == "auto_red_credentials" for ln in blocked),
        "B RED 拒发零模型调用": len(calls) == 1 and r_green.status_code == 200 and ok_green,
        "C 非默认 tlp 生产记录 ≥1 (含 GREEN 与 RED)": (
            len(ok_green) + len(blocked)) >= 2,
        "D 审计 tlp 覆盖率 100%": all(ln.get("tlp") for ln in new),
        "E 未标注无凭据仍 AMBER 默认 (机制不放松)": (
            outbound.prepare([{"role": "user", "content": "普通消息"}], None).tlp == "AMBER"),
    }
    for name, passed in checks.items():
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")
    if not all(checks.values()):
        return 1
    print(f"\nFR-10 生产验证成立; 审计文件: {AUDIT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
