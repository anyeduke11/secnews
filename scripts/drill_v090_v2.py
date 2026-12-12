#!/usr/bin/env python3
"""v0.9.0 V2 (K2) 红线演练 — B1 目录边界 / B2 命令黑名单 / B4 审计快照 / 自动执行闭环。

设计口径 (与 ``scripts/drill_v0811_t3.py`` 一致):
  - **隔离优先**: 全部写入落在临时目录 (``tempfile.mkdtemp``), 经 env
    ``HOTSPOT_DB_PATH`` / ``HOTSPOT_DATA_DIR`` / ``AGENT_ENGINE_AGENT_DIR``
    在 import backend 之前注入 —— 不碰仓内 ``backend/hotspot.db``。
  - **真跑不 mock**: 自动执行段真起子进程 (``execute_and_settle``), 引擎侧边界段
    真跑 ``agent-engine/dist/toolguard.js`` (node), 不用 Python 复刻判断逻辑。
  - **不依赖引擎 token**: 覆盖「计划冻结的确定性 argv 执行」这条生产路径;
    LLM 会话侧 (write/edit/bash 工具调用) 的快照/审计由 agent-engine vitest 覆盖,
    本脚本只直驱 toolguard 走同一条 beforeCall/afterCall 接缝。
  - 退出码: 0 全 PASS / 1 有 FAIL / 2 环境阻塞 (node 或 dist 缺失)。

用法: ``python3 scripts/drill_v090_v2.py`` (输出逐项 PASS/FAIL + 汇总数字)
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "agent-engine" / "dist" / "toolguard.js"
TMP = Path(tempfile.mkdtemp(prefix="drill-v090-v2-"))

# 隔离必须在 import backend 之前 (config 在 import 时读 env)
os.environ["HOTSPOT_DB_PATH"] = str(TMP / "drill.db")
os.environ["HOTSPOT_DATA_DIR"] = str(TMP / "data")
os.environ["AGENT_ENGINE_AGENT_DIR"] = str(TMP / "agent")
os.environ["AGENT_ENGINE_ALLOWED_PATHS"] = "workspace/,docs/"
os.environ.pop("AGENT_ENGINE_TOOLS", None)
# v0.10.0 FR-7: 演练期告警打 drill 标记。
os.environ.setdefault("HOTSPOT_DRILL", "1")
sys.path.insert(0, str(ROOT))

_RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    _RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def node(script: str) -> str:
    path = TMP / f"n{len(_RESULTS)}.mjs"
    path.write_text(script, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(path)], capture_output=True, text=True, timeout=120, cwd=str(ROOT))
    if proc.returncode != 0:
        raise RuntimeError(f"node 失败 rc={proc.returncode}: {proc.stderr[-1500:]}")
    return proc.stdout.strip()


# ---------------------------------------------------------------------------
# 0. 物化策略 (Python 侧唯一写入者) — B1 allowlist + B2 deny 表都从这里来
# ---------------------------------------------------------------------------
from backend.agent_engine.agentdir import ensure_agent_dir  # noqa: E402
from backend.agent_engine.config import load_config  # noqa: E402
from backend.services.command_guard import (  # noqa: E402
    CommandDeniedError,
    exec_deny_policy_payload,
    validate_command_exec_string,
)

cfg = load_config()
ensure_agent_dir(cfg)
policy_file = cfg.tool_policy_path
policy = json.loads(policy_file.read_text(encoding="utf-8"))

check("策略文件已物化", policy_file.is_file(), str(policy_file))
check(
    "B1 allowlist = workspace/docs 绝对路径",
    len(policy["allowedPaths"]) == 2
    and all(Path(p).is_absolute() for p in policy["allowedPaths"]),
    ",".join(policy["allowedPaths"]),
)
check(
    "B1 受保护树 = backend/agent-engine",
    {Path(p).name for p in policy["protectedPaths"]} == {"backend", "agent-engine"},
)
check(
    "B2 策略与 command_guard 同源 (commandDeny 逐键相等)",
    policy["commandDeny"] == exec_deny_policy_payload(),
    f"{len(policy['commandDeny'])} 键",
)
check(
    "B1 会话 cwd = 仓库根 (非 agent_dir)",
    Path(policy["repoRoot"]).resolve() == ROOT.resolve()
    and Path(policy["repoRoot"]).resolve() != Path(cfg.agent_dir).resolve(),
)

# ---------------------------------------------------------------------------
# 1. B1 路径边界 — 真跑引擎侧 judgePath (词法 + realpath 逃逸)
# ---------------------------------------------------------------------------
sym_root = TMP / "symroot"
(sym_root / "workspace").mkdir(parents=True)
(sym_root / "docs").mkdir()
(sym_root / "backend").mkdir()
outside = TMP / "outside"
outside.mkdir()
(outside / "secret.txt").write_text("S", encoding="utf-8")
os.symlink(outside, sym_root / "workspace" / "escape")

out = node(f"""
import {{ judgePath }} from {json.dumps(DIST.as_uri())};
const root = {json.dumps(str(sym_root))};
const policy = {{
  version: 1, repoRoot: root,
  allowedPaths: [root + "/workspace", root + "/docs"],
  protectedPaths: [root + "/backend"],
  sessionsDir: "", auditLog: "", snapshotsDir: "", snapshotMaxBytes: 0,
  commandDeny: {{}}, loaded: true,
}};
const cases = [
  ["allow-in", "workspace/a.md", true],
  ["allow-docs", "docs/b.md", true],
  ["outside-root", {json.dumps(str(outside / "x.md"))}, false],
  ["dotdot-escape", "../../etc/passwd", false],
  ["protected-even-if-allowed", "backend/main.py", false],
  ["symlink-escape", "workspace/escape/secret.txt", false],
  ["new-file-by-parent", "workspace/new/deep.md", true],
];
for (const [name, p, want] of cases) {{
  const v = judgePath(policy, root, p);
  console.log(name, v.ok === want ? "OK" : "BAD", v.ok, JSON.stringify(v.reason || ""));
}}
""")
rows = [line.split(" ", 2) for line in out.splitlines()]
bad = [r[0] for r in rows if r[1] != "OK"]
check("B1 judgePath 7 用例 (含 realpath 符号链接逃逸)", not bad, f"bad={bad}")
check(
    "B1 符号链接逃逸理由含「逃逸」",
    "逃逸" in next(r[2] for r in rows if r[0] == "symlink-escape"),
)

# ---------------------------------------------------------------------------
# 2. B2 命令黑名单 — Python 侧入口与引擎侧必要拦截同结果
# ---------------------------------------------------------------------------
deny_cases = [
    "rm -rf /tmp/x", "curl https://example.com", "git push --force origin main",
    "pip install requests", "sqlite3 backend/hotspot.db", "python3 -c 'print(1)'",
    "echo $(whoami)", "kill -9 1",
]
allow_cases = ["ls -la", "python3 scripts/generate_meta.py --check", "git status"]

bad_deny = []
for c in deny_cases:
    try:
        validate_command_exec_string(c)
        bad_deny.append(c)
    except CommandDeniedError:
        pass
bad_allow = []
for c in allow_cases:
    try:
        validate_command_exec_string(c)
    except CommandDeniedError:
        bad_allow.append(c)
check("B2 Python 侧 8 拒绝用例全拦", not bad_deny, f"漏={bad_deny}")
check("B2 Python 侧 3 放行用例不误杀", not bad_allow, f"误杀={bad_allow}")

out = node(f"""
import {{ denyCommandReason, loadToolPolicy }} from {json.dumps(DIST.as_uri())};
const policy = loadToolPolicy({json.dumps(str(policy_file))}, {json.dumps(str(ROOT))});
const deny = {json.dumps(deny_cases)};
const allow = {json.dumps(allow_cases)};
for (const c of deny) console.log("deny", c, denyCommandReason(policy, c) ? "BLOCKED" : "LEAK");
for (const c of allow) console.log("allow", c, denyCommandReason(policy, c) ? "OVERSHOOT" : "PASSED");
""")
leaks = [l for l in out.splitlines() if l.startswith("deny") and not l.endswith("BLOCKED")]
overshoot = [l for l in out.splitlines() if l.startswith("allow") and not l.endswith("PASSED")]
check("B2 引擎侧同源策略 8 拒绝用例全拦", not leaks, f"漏={leaks}")
check("B2 引擎侧同源策略 3 放行用例不误杀", not overshoot, f"误杀={overshoot}")

# ---------------------------------------------------------------------------
# 3. B4 全工具审计 + 写前快照 — 真跑 beforeCall/afterCall 接缝
# ---------------------------------------------------------------------------
audit_dir = TMP / "audit"
audit_dir.mkdir()
groot = TMP / "guardroot"
(groot / "workspace").mkdir(parents=True)
target = groot / "workspace" / "note.md"
target.write_text("ORIGINAL\n", encoding="utf-8")

out = node(f"""
import {{ readFileSync, writeFileSync }} from "node:fs";
import {{ createToolGuard }} from {json.dumps(DIST.as_uri())};
const root = {json.dumps(str(groot))};
const policy = {{
  version: 1, repoRoot: root,
  allowedPaths: [root + "/workspace"],
  protectedPaths: [root + "/backend"],
  sessionsDir: "", auditLog: {json.dumps(str(audit_dir / "audit.jsonl"))},
  snapshotsDir: {json.dumps(str(audit_dir / "snap"))}, snapshotMaxBytes: 2097152,
  commandDeny: {{}}, loaded: true,
}};
const guard = createToolGuard(policy, {{ sessionId: "drill", role: "intel", cwd: root }});
const call = guard.beforeCall({{ type: "tool_call", toolCallId: "t1", toolName: "write",
  input: {{ path: {json.dumps(str(target))}, content: "NEW\\n" }} }});
writeFileSync({json.dumps(str(target))}, "NEW\\n");
guard.afterCall({{ type: "tool_result", toolCallId: "t1", toolName: "write",
  input: {{}}, content: [], isError: false }});
const blocked = guard.beforeCall({{ type: "tool_call", toolCallId: "t2", toolName: "read",
  input: {{ path: "/etc/passwd" }} }});
console.log("preCall", call === undefined ? "ALLOWED" : "BLOCKED");
console.log("outsideRead", blocked && blocked.block ? "BLOCKED" : "LEAK");
""")
lines = [json.loads(l) for l in (audit_dir / "audit.jsonl").read_text().splitlines() if l.strip()]
result = next((l for l in lines if l.get("action") == "agent_engine.tool.result"), {})
snapshot_ok = bool(result.get("snapshotFile")) and Path(result["snapshotFile"]).read_text() == "ORIGINAL\n"
check("B4 放行/拒绝双路径落审计", "preCall ALLOWED" in out and "outsideRead BLOCKED" in out)
check("B4 写前快照可还原原内容", snapshot_ok, str(result.get("snapshotFile", "")))
check(
    "B4 bash/工具结果审计不含输出正文",
    all("output" not in l for l in lines),
)

# ---------------------------------------------------------------------------
# 4. 回滚闸 — 删 AGENT_ENGINE_TOOLS 即回零工具 (B3 fail-closed)
# ---------------------------------------------------------------------------
from backend.agent_engine import supervisor  # noqa: E402

env_none = supervisor._env(cfg)
os.environ["AGENT_ENGINE_TOOLS"] = "write,edit,bash"
env_open = supervisor._env(cfg)
os.environ.pop("AGENT_ENGINE_TOOLS")
check(
    "B3 默认 AGENT_ENGINE_TOOLS=none (零工具)",
    env_none.get("AGENT_ENGINE_TOOLS") == "none",
    env_none.get("AGENT_ENGINE_TOOLS", "<unset>"),
)
check(
    "B3 显式配置才放开",
    env_open.get("AGENT_ENGINE_TOOLS") == "write,edit,bash",
)
check(
    "B3 策略路径随 env 下发",
    env_none.get("AGENT_ENGINE_TOOL_POLICY") == str(policy_file),
)

# ---------------------------------------------------------------------------
# 5. 自动执行闭环 — 5 个已审批 plan → ticks → 三件套齐备 (V2 退出条件)
# ---------------------------------------------------------------------------
from backend.repository.db import init_db  # noqa: E402
from backend.repository.run_repo import RunRepository  # noqa: E402
from backend.scheduler.jobs.maintenance import _run_auto_execute_tick  # noqa: E402
from backend.services.kpi_service import run_receipt_stats  # noqa: E402
from backend.services.run_service import RunService  # noqa: E402

init_db()
_seeded: list[str] = []
_ws_dirs: list[Path] = []
for i in range(5):
    action = f"drill-v2-{i:02d}".ljust(26, "0")
    run = RunService().create_or_replay(
        action_id=action, idempotency_key=f"drill-v2-{i}", attempt=1,
        protocol="pi", trigger_source="system",
    )["run"]
    workspace = f"workspace/runs/{run['id']}"
    envelope = {
        "status": "approved",
        "submitted_by": "drill-v090-v2",
        "plan": {
            "commands": [[sys.executable, "-c", f"print('v2-drill-{i}')"]],
            "writable_paths": ["out"],
            "readable_paths": ["."],
            "network": [],
            "output_artifact": {"kind": "report", "title": f"v2 drill {i}"},
        },
    }
    RunRepository().set_execution_plan(run["id"], envelope, "b" * 64)
    _seeded.append(run["id"])
    _ws_dirs.append(ROOT / workspace)

seen = []
for _ in range(4):  # 每 tick 至多 3 条 → 两 tick 覆盖 5 条, 多跑两轮验证幂等
    seen.append(_run_auto_execute_tick())

conn = sqlite3.connect(str(TMP / "drill.db"))
rows = conn.execute(
    "SELECT id, status, executor FROM v1_runs WHERE action_id LIKE 'drill-v2-%'"
).fetchall()
artifact_n = conn.execute(
    "SELECT COUNT(DISTINCT run_id) FROM v1_artifacts WHERE run_id IN (%s)"
    % ",".join("?" * len(_seeded)), _seeded,
).fetchone()[0]
receipt_n = conn.execute(
    "SELECT COUNT(DISTINCT run_id) FROM v1_run_receipts WHERE run_id IN (%s)"
    % ",".join("?" * len(_seeded)), _seeded,
).fetchone()[0]
conn.close()

stats = run_receipt_stats()
check("5 条 run 全部 succeeded", all(r[1] == "succeeded" for r in rows), str([(r[0][-4:], r[1]) for r in rows]))
check("executor 全部 pi", all(r[2] == "pi" for r in rows))
check("artifact 5/5", artifact_n == 5, f"{artifact_n}/5")
check("receipt 5/5", receipt_n == 5, f"{receipt_n}/5")
check("auto_run_7d >= 5", stats["auto_run_7d"] >= 5, str(stats["auto_run_7d"]))
check("run_receipt_rate = 100%", stats["receipt_rate"] == 1.0, str(stats["receipt_rate"]))
check("无 queued > 24h", stats["queued_over_24h"] == 0, str(stats["queued_over_24h"]))
check("job 幂等 (第 3 轮无待派发)", seen[2]["attempted"] == 0, str(seen[2]))

# ---------------------------------------------------------------------------
# 6. 线上库只读基线 (读不到就如实标注, 不冒充)
# ---------------------------------------------------------------------------
live = ROOT / "backend" / "hotspot.db"
if live.is_file():
    ro = sqlite3.connect(f"file:{live}?mode=ro", uri=True)
    live_n = {
        "runs_7d": ro.execute(
            "SELECT COUNT(*) FROM v1_runs WHERE datetime(created_at) >= datetime('now','-7 days')"
        ).fetchone()[0],
        "auto_run_7d": ro.execute(
            "SELECT COUNT(*) FROM v1_runs WHERE trigger_source IS NOT NULL AND trigger_source != 'user'"
            " AND datetime(created_at) >= datetime('now','-7 days')"
        ).fetchone()[0],
    }
    try:
        live_n["receipts"] = ro.execute(
            "SELECT COUNT(DISTINCT run_id) FROM v1_run_receipts").fetchone()[0]
    except sqlite3.OperationalError:
        # 旧进程持有的库尚未跑 migration 146 —— 如实标注, 不冒充已迁移
        live_n["receipts"] = "unavailable (migration 146 pending: 需重启后端 init_db)"
    ro.close()
    print(f"\n线上库基线 (只读): {json.dumps(live_n, ensure_ascii=False)}")
    print("线上 auto_run_7d 需 owner 重启后端装载新调度后自然累积; 本演练证明机制可在隔离库达成 5/5。")

# ---------------------------------------------------------------------------
# 收尾
# ---------------------------------------------------------------------------
for d in _ws_dirs:
    shutil.rmtree(d, ignore_errors=True)
_runs_root = ROOT / "workspace" / "runs"
if _runs_root.is_dir():
    leftovers = [p.name for p in _runs_root.iterdir()]
    if leftovers:
        print(f"注意: workspace/runs/ 残留未清理: {leftovers}")

failed = [name for name, ok, _ in _RESULTS if not ok]
print(f"\n=== {len(_RESULTS) - len(failed)}/{len(_RESULTS)} PASS ===")
if failed:
    print("FAIL:", failed)
print(f"临时目录: {TMP}")
sys.exit(0 if not failed else 1)
