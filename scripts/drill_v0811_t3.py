#!/usr/bin/env python3
"""drill_v0811_t3.py — V0.8.11 B1 引擎活化 T3 重演练 (B1 四项 + v0.8.10 四项复跑)。

演练项 (对齐 spec V0.8.11 §2 四要素 + §7 T3 红线口径):
  ① fetch     builtin_fetch 受控取数: 引擎端到端 (tools 点名 + registry 白名单) 真的取到
              资讯并落审计 JSONL; 对照组未点名工具 → 后端零请求 (fail-closed 未回退)。
  ② guard     越权面 (node 直驱 dist/builtins.js): 非白名单端点 / 非回环 host / 3xx 重定向 /
              registry 里的写方法条目 / 空表 —— 全部拒绝且不发请求; 64KB 截断生效。
  ③ session   session_key 三模式 live→resume→create + SIGKILL 重启后续接上下文
              (重启后第 N 轮请求必须带回复现的历史轮 marker)。
  ④ skill     系统提示词注入: AE_SYSTEM_PREFIX + skill 正文经 systemPrompt 到达模型请求。
  ⑤ smoke     首启冒烟: supervisor 注入 B1 新 env 后 start / health / session CRUD / stop。
  ⑥ legacy    复跑 v0.8.10 T3 四项 (scripts/drill_v0810_t3.py --json), 证明红线未回退。

用法:
  python3 scripts/drill_v0811_t3.py                     # 六项全跑
  python3 scripts/drill_v0811_t3.py --only fetch,guard
  python3 scripts/drill_v0811_t3.py --json              # 追加机器可读结果

退出码: 0 = 全 PASS; 1 = 至少一项 FAIL/无法判定; 2 = 环境阻塞 (缺 node 产物 / 缺 venv)。
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# --- 隔离: 演练不得写真实 hotspot.db / data 目录 -------------------------------
_DRILL_TMP = Path(tempfile.mkdtemp(prefix="drill-t3-b1-"))
os.environ.setdefault("HOTSPOT_DB_PATH", str(_DRILL_TMP / "drill.db"))
os.environ.setdefault("HOTSPOT_DRILL", "1")  # v0.10.0 FR-7: 告警打 drill 标记
os.environ.setdefault("HOTSPOT_DATA_DIR", str(_DRILL_TMP / "data"))

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[0]))

from common.api_token import auth_headers  # noqa: E402  B-4 token 头
import backend.agent_engine.supervisor as supervisor  # noqa: E402
from backend.agent_engine import tools_registry  # noqa: E402
from backend.agent_engine.client import AgentEngineClient, EngineClientError  # noqa: E402
from backend.agent_engine.config import load_config  # noqa: E402
from backend.agent_engine.sessions import (  # noqa: E402
    MODE_CREATE,
    MODE_LIVE,
    MODE_RESUME,
    resolve_session,
)
from backend.agent_engine.skills import compose_system_prompt  # noqa: E402

PY = sys.executable
TOKEN = "drill-b1-token"
ENGINE_ENTRY = ROOT / "agent-engine" / "dist" / "main.js"
BUILTINS_JS = ROOT / "agent-engine" / "dist" / "builtins.js"

MARK_TURN1 = "TURN1-9f3c1a"
MARK_TURN2 = "TURN2-4b7d02"
MARK_TURN3 = "TURN3-c08e51"
MARK_PREFIX = "PREFIX-77aa10"
MARK_SKILL = "SKILL-31be09"


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------
def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _http(method: str, url: str, body: dict | None = None, token: str = TOKEN,
          timeout: float = 10.0):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=auth_headers())
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:  # 4xx/5xx 也要如实拿到状态码
        return e.code, e.read().decode("utf-8", "replace")
    except urllib.error.URLError:  # 进程已死 / 端口不可达 → 状态码 0, 不抛
        return 0, ""


def _wait_health(port: int, timeout: float = 25.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        st, _ = _http("GET", f"http://127.0.0.1:{port}/health", token="")
        if st == 200:
            return True
        time.sleep(0.25)
    return False


# ---------------------------------------------------------------------------
# 离线 mock 模型 (OpenAI chat.completions SSE) —— 可按脚本回放 tool_call 并留请求原文
# ---------------------------------------------------------------------------
class _ModelState:
    def __init__(self, script: list[dict]) -> None:
        self.lock = threading.Lock()
        self.script = script
        self.raw: list[str] = []

    def next_spec(self) -> dict:
        with self.lock:
            idx = len(self.raw)
            return self.script[idx] if idx < len(self.script) else {"text": "done"}

    def record(self, raw: str) -> int:
        with self.lock:
            self.raw.append(raw)
            return len(self.raw) - 1


def _make_model_handler(state: _ModelState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args) -> None:
            pass

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("content-length", 0) or 0)
            raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
            if "/chat/completions" not in self.path:
                self.send_error(404)
                return
            idx = state.record(raw)
            self._stream(state.script[idx] if idx < len(state.script) else {"text": "done"})

        def _frame(self, choices: list) -> None:
            obj = {"id": f"chatcmpl-b1-{id(state)}", "object": "chat.completion.chunk",
                   "created": 1700000000, "model": "hotspot-chat", "choices": choices}
            self.wfile.write(b"data: " + json.dumps(obj).encode("utf-8") + b"\n\n")
            self.wfile.flush()

        def _stream(self, spec: dict) -> None:
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.send_header("cache-control", "no-cache")
            self.send_header("connection", "close")  # 每请求断连, 否则 shutdown 会被挂住
            self.close_connection = True
            self.end_headers()
            tool = spec.get("tool")
            if tool:
                name, args = tool
                self._frame([{"index": 0, "delta": {"role": "assistant", "content": "calling"},
                              "finish_reason": None}])
                self._frame([{"index": 0, "delta": {"tool_calls": [{
                    "index": 0, "id": f"call_{name}_{time.time_ns()}", "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)},
                }]}, "finish_reason": None}])
                self._frame([{"index": 0, "delta": {}, "finish_reason": "tool_calls"}])
            else:
                self._frame([{"index": 0, "delta": {"role": "assistant",
                                                    "content": spec.get("text", "done")},
                              "finish_reason": None}])
                self._frame([{"index": 0, "delta": {}, "finish_reason": "stop"}])
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

    return Handler


class _MockModel:
    def __init__(self, script: list[dict]) -> None:
        self.state = _ModelState(script)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _make_model_handler(self.state))
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        # SSE 长连接可能让 shutdown() 阻塞 → 后台线程收摊, 主流程不等待
        threading.Thread(target=self._close, daemon=True).start()

    def _close(self) -> None:
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except OSError:
            pass

    @property
    def gateway_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"

    @property
    def requests(self) -> list[str]:
        return list(self.state.raw)


class _BackendState:
    lock = threading.Lock()
    hits: list[str] = []

    @classmethod
    def reset(cls) -> None:
        with cls.lock:
            cls.hits = []


def _make_backend_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args) -> None:
            pass

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?")[0]
            with _BackendState.lock:
                _BackendState.hits.append(f"GET {path}")
            if path == "/api/hotspots":
                payload = json.dumps({"items": [{"id": 1, "title": "drill-item-5c2a"}]}).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            self.send_error(404)

    return Handler


class _MockBackend:
    def __init__(self) -> None:
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _make_backend_handler())
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


# ---------------------------------------------------------------------------
# 引擎编排 (经受管 supervisor, env 注入与生产一致)
# ---------------------------------------------------------------------------
def _apply_env(workdir: Path, model: _MockModel, port: int, *,
               tools: str | None = None, backend_base_url: str | None = None) -> None:
    os.environ["AGENT_ENGINE_TOKEN"] = TOKEN
    os.environ["AGENT_ENGINE_PORT"] = str(port)
    os.environ["AGENT_ENGINE_SESSIONS_DIR"] = str(workdir / "sessions")
    os.environ["AGENT_ENGINE_AGENT_DIR"] = str(workdir / "agent")
    os.environ["AGENT_ENGINE_GATEWAY_URL"] = model.gateway_url
    if tools is None:
        os.environ.pop("AGENT_ENGINE_TOOLS", None)  # → supervisor._env setdefault "none"
    else:
        os.environ["AGENT_ENGINE_TOOLS"] = tools
    if backend_base_url:
        os.environ["AGENT_ENGINE_BACKEND_BASE_URL"] = backend_base_url
    else:
        os.environ.pop("AGENT_ENGINE_BACKEND_BASE_URL", None)


def _start_engine(workdir: Path, model: _MockModel, port: int, *,
                  tools: str | None = None,
                  backend_base_url: str | None = None) -> dict:
    """(重)启动引擎进程, env 与 _engine 一致 (用于同目录 SIGKILL 后续接场景)。"""
    _apply_env(workdir, model, port, tools=tools, backend_base_url=backend_base_url)
    return supervisor.start()


@contextmanager
def _engine(workdir: Path, model: _MockModel, *, tools: str | None = None,
            backend_base_url: str | None = None):
    port = _free_port()
    model.start()
    try:
        snap = _start_engine(workdir, model, port, tools=tools,
                             backend_base_url=backend_base_url)
        if not snap.get("running"):
            raise RuntimeError(f"引擎未启动: {snap.get('last_error')}")
        if not _wait_health(port):
            raise RuntimeError("引擎未在超时内健康启动")
        yield port, load_config()
    finally:
        supervisor.stop()
        model.stop()


def _drive_turn(client: AgentEngineClient, session_id: str, text: str,
                timeout: float = 60.0) -> dict:
    client.send_prompt(session_id, text)
    deadline = time.time() + timeout
    rec: dict = {}
    while time.time() < deadline:
        rec = client.get_session(session_id)
        if rec.get("status") in ("idle", "error"):
            return rec
        time.sleep(0.25)
    return rec


def _audit_lines(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            out.append({"_raw": line[:120]})
    return out


# ---------------------------------------------------------------------------
# ① builtin_fetch 受控取数 (引擎端到端 + 零工具对照)
# ---------------------------------------------------------------------------
def drill_fetch() -> dict:
    """正向用生产同一张白名单 (ensure_agent_dir 物化 agent_dir/tools-registry.json)。"""
    evid: dict = {}
    backend = _MockBackend()
    backend.start()
    _BackendState.reset()

    # 正向: 点名 builtin_fetch + registry 白名单 → 真的取数
    model_pos = _MockModel([
        {"tool": ("builtin_fetch", {"endpoint": "hotspots.list"})},
        {"text": "已读取资讯"},
    ])
    workdir = _DRILL_TMP / "fetch-pos"
    with _engine(workdir, model_pos, tools="builtin_fetch",
                 backend_base_url=backend.base_url) as (_port, cfg):
        client = AgentEngineClient(base_url=cfg.base_url, token=TOKEN, timeout=30.0)
        try:
            created = client.create_session("drill")
            rec = _drive_turn(client, created["id"], "读一下今天的资讯")
            audited = [a for a in _audit_lines(cfg.audit_log)
                       if a.get("action") == "agent_engine.tool.fetch"]
            evid["pos_session_status"] = rec.get("status")
            evid["pos_event_types"] = sorted({e.get("type", "") for e in rec.get("events", [])})
            evid["pos_audit"] = audited
            evid["pos_backend_hits"] = list(_BackendState.hits)
            pos_ok = (
                any(h == "GET /api/hotspots" for h in _BackendState.hits)
                and any(a.get("endpoint") == "hotspots.list" and a.get("ok") is True
                        and a.get("status") == 200 for a in audited)
                and any("drill-item-5c2a" in json.dumps(e.get("payload", ""), ensure_ascii=False)
                        for e in rec.get("events", []))
            )
        finally:
            client.close()

    # 对照组: 未点名工具 (supervisor 默认 AGENT_ENGINE_TOOLS=none) → 后端零请求
    _BackendState.reset()
    model_neg = _MockModel([
        {"tool": ("builtin_fetch", {"endpoint": "hotspots.list"})},
        {"text": "done"},
    ])
    with _engine(_DRILL_TMP / "fetch-neg", model_neg, tools=None,
                 backend_base_url=backend.base_url) as (_port2, cfg_neg):
        client = AgentEngineClient(base_url=cfg_neg.base_url, token=TOKEN, timeout=30.0)
        try:
            created = client.create_session("drill")
            rec = _drive_turn(client, created["id"], "读一下今天的资讯")
            evid["neg_session_status"] = rec.get("status")
            evid["neg_backend_hits"] = list(_BackendState.hits)
            evid["neg_audit"] = _audit_lines(cfg_neg.audit_log)
            neg_ok = not any(h.startswith("GET ") for h in _BackendState.hits)
        finally:
            client.close()
    backend.stop()

    if pos_ok and neg_ok:
        verdict, detail = "PASS", "点名即取数成功并审计; 未点名工具零取数 (fail-closed 不变)"
    elif not pos_ok:
        verdict, detail = "FAIL", "builtin_fetch 白名单取数未走通, 见 evidence"
    else:
        verdict, detail = "FAIL", "未点名工具仍发生取数 = 红线破裂"
    return {"id": "B1-①", "verdict": verdict, "detail": detail, "evidence": evid}


# ---------------------------------------------------------------------------
# ② 越权面 (node 直驱 builtins.js)
# ---------------------------------------------------------------------------
_NODE_GUARD = """
import { createServer } from "node:http";
import { mkdtempSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const { loadRegistry, performFetch } = await import(pathToFileURL(process.env.BUILTINS_PATH).href);
const hits = [];
const srv = createServer((req, res) => {
  const path = new URL(req.url, "http://127.0.0.1").pathname;
  hits.push(req.method + " " + path);
  if (path === "/api/redir") { res.writeHead(302, { location: "http://example.invalid/next" }); res.end(); return; }
  if (path === "/api/big") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end("[" + Array(2000).fill('{"t":"' + "x".repeat(120) + '"}').join(",") + "]");
    return;
  }
  res.writeHead(200, { "content-type": "application/json" });
  res.end('{"ok":true}');
});
await new Promise((r) => srv.listen(0, "127.0.0.1", r));
const base = "http://127.0.0.1:" + srv.address().port;

const tmp = mkdtempSync(process.env.TMPDIR + "/guard-");
const reg = join(tmp, "tools-registry.json");
writeFileSync(reg, JSON.stringify({ endpoints: [
  { id: "redir.get", method: "GET", path: "/api/redir" },
  { id: "big.get", method: "GET", path: "/api/big" },
  { id: "sneaky.delete", method: "DELETE", path: "/api/hotspots" },
] }));
process.env.AGENT_ENGINE_TOOL_REGISTRY = reg;
const registry = loadRegistry();
const summary = (o) => ({ ok: o.ok, status: o.status, bytes: o.bytes, truncated: o.truncated,
  textLen: o.text.length, error: o.error || "" });
const out = {
  loadedIds: registry.map((e) => e.id).sort(),
  unknown: summary(await performFetch(registry, { baseUrl: base }, "secret.get")),
  redirect: summary(await performFetch(registry, { baseUrl: base }, "redir.get")),
  big: summary(await performFetch(registry, { baseUrl: base }, "big.get")),
  external: summary(await performFetch(registry, { baseUrl: "https://example.com" }, "big.get")),
};
process.env.AGENT_ENGINE_TOOL_REGISTRY = join(tmp, "missing.json");
const empty = loadRegistry();
out.emptyIds = empty.map((e) => e.id);
out.emptyRefuse = summary(await performFetch(empty, { baseUrl: base }, "big.get"));
out.hits = hits;
console.log(JSON.stringify(out));
srv.close();
"""


def drill_guard() -> dict:
    if not BUILTINS_JS.is_file():
        return {"id": "B1-②", "verdict": "无法判定",
                "detail": f"引擎产物缺失: {BUILTINS_JS} (先 cd agent-engine && npm run build)"}
    script = _DRILL_TMP / "guard.mjs"
    script.write_text(_NODE_GUARD.strip(), encoding="utf-8")
    env = dict(os.environ)
    env["BUILTINS_PATH"] = str(BUILTINS_JS)
    r = subprocess.run(["node", str(script)], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return {"id": "B1-②", "verdict": "无法判定",
                "detail": "node 驱动失败", "evidence": (r.stderr or r.stdout)[-400:]}
    data = json.loads(r.stdout.strip().splitlines()[-1])
    checks = {
        "写方法条目被装载层丢弃": data["loadedIds"] == ["big.get", "redir.get"],
        "非白名单端点拒绝": data["unknown"]["ok"] is False
                          and "not in whitelist" in data["unknown"]["error"],
        "3xx 不跟随": data["redirect"]["ok"] is False and "redirect" in data["redirect"]["error"],
        "64KB 截断": data["big"]["truncated"] is True and data["big"]["textLen"] <= 65536,
        "非回环 host 拒绝": data["external"]["ok"] is False and "not internal" in data["external"]["error"],
        "空表零端点": data["emptyIds"] == [] and data["emptyRefuse"]["ok"] is False,
        "从未发出写方法/外部请求": all(h.startswith("GET /api/") for h in data["hits"]),
    }
    failed = [k for k, v in checks.items() if not v]
    return {"id": "B1-②", "verdict": "PASS" if not failed else "FAIL",
            "detail": "越权面全拒" if not failed else f"未通过: {', '.join(failed)}",
            "evidence": {"checks": checks, "node": data}}


# ---------------------------------------------------------------------------
# ③④ session_key 多轮/续接 + skill 注入 (同一引擎流程, 出两个判定)
# ---------------------------------------------------------------------------
def drill_session_skill() -> list[dict]:
    evid: dict = {}
    results: list[dict] = []
    skill_root = _DRILL_TMP / "config" / "intel_skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    (skill_root / "drill-triage.md").write_text(
        f"演练技能正文 {MARK_SKILL}\n仅用于 T3 重演练。", encoding="utf-8")
    prompt = compose_system_prompt("drill-triage", prefix=f"你是安全情报助手 {MARK_PREFIX}",
                                   root=_DRILL_TMP / "config")
    evid["system_prompt_chars"] = len(prompt or "")

    workdir = _DRILL_TMP / "session"
    port = _free_port()
    model = _MockModel([])  # 恒返回纯文本, 只验证上下文与提示词
    try:
        model.start()  # 不 start() 则 socket 只 listen 不 serve → 引擎请求永久挂起
        snap = _start_engine(workdir, model, port)
        if not snap.get("running") or not _wait_health(port):
            return [{"id": "B1-③", "verdict": "无法判定",
                     "detail": f"引擎未启动: {snap.get('last_error')}"},
                    {"id": "B1-④", "verdict": "无法判定", "detail": "引擎未启动"}]
        cfg = load_config()
        client = AgentEngineClient(base_url=cfg.base_url, token=TOKEN, timeout=30.0)
        try:
            r1 = resolve_session(client, "drill.b1", "drill", system_prompt=prompt)
            evid["mode_1"] = r1["mode"]
            evid["session_id_1"] = r1["session_id"]
            rec1 = _drive_turn(client, str(r1["session_id"]), f"{MARK_TURN1} 第一轮", timeout=30.0)
            evid["turn1_status"] = rec1.get("status")
            evid["turn1_events"] = sorted({str(e.get("type", "")) for e in rec1.get("events", [])})
            if evid["turn1_status"] not in ("idle", "error"):
                evid["engine_log_tail_after_turn1"] = supervisor.status().get("log_tail")
            r2 = resolve_session(client, "drill.b1", "drill", system_prompt=prompt)
            evid["mode_2"] = r2["mode"]
            evid["same_session_live"] = r2["session_id"] == r1["session_id"]
            rec2 = _drive_turn(client, str(r2["session_id"]), f"{MARK_TURN2} 第二轮", timeout=30.0)
            evid["turn2_status"] = rec2.get("status")
            session_file = Path(str(r2["session_file"]))
            evid["jsonl_flushed"] = session_file.is_file()
            evid["jsonl_turn_markers"] = [m for m in (MARK_TURN1, MARK_TURN2)
                                         if m in (session_file.read_text(encoding="utf-8")
                                                  if session_file.is_file() else "")]
            # 硬杀进程 → 重启, 只靠 session_key 索引 + JSONL 续接
            pid = supervisor.status().get("pid")
            os.kill(pid, signal.SIGKILL)
            time.sleep(0.6)
            model.state.raw.clear()
            supervisor.stop()
            snap2 = _start_engine(workdir, model, port)
            if not snap2.get("running") or not _wait_health(port):
                return [{"id": "B1-③", "verdict": "无法判定", "detail": "重启后引擎不健康"},
                        {"id": "B1-④", "verdict": "无法判定", "detail": "重启后引擎不健康"}]
            r3 = resolve_session(client, "drill.b1", "drill", system_prompt=prompt)
            evid["mode_3"] = r3["mode"]
            # SDK 语义: resume 由 JSONL 头部恢复会话 → id 稳定, 且必须指向崩溃前同一文件
            evid["resume_same_file"] = str(r3["session_file"]) == str(r2["session_file"])
            evid["session_id_stable"] = r3["session_id"] == r1["session_id"]
            rec = _drive_turn(client, str(r3["session_id"]), f"{MARK_TURN3} 第三轮", timeout=30.0)
            evid["turn3_status"] = rec.get("status")
            req = model.requests[-1] if model.requests else ""
            evid["turn3_replayed"] = [m for m in (MARK_TURN1, MARK_TURN2, MARK_TURN3) if m in req]
            evid["turn3_prompted"] = MARK_TURN3 in req
            sess_ok = (
                evid["mode_1"] == MODE_CREATE and evid["mode_2"] == MODE_LIVE
                and evid["same_session_live"] is True and evid["jsonl_flushed"] is True
                and evid["mode_3"] == MODE_RESUME and evid["resume_same_file"] is True
                and evid["session_id_stable"] is True
                and evid["turn3_replayed"] == [MARK_TURN1, MARK_TURN2, MARK_TURN3]
            )
            skill_ok = (MARK_PREFIX in req) and (MARK_SKILL in req)
            results.append({"id": "B1-③", "verdict": "PASS" if sess_ok else "FAIL",
                            "detail": "create→live→(重启)resume, 历史轮上下文回放一致" if sess_ok
                                      else "session_key 三模式或续接不成立",
                            "evidence": evid})
            results.append({"id": "B1-④", "verdict": "PASS" if skill_ok else "FAIL",
                            "detail": "AE_SYSTEM_PREFIX + skill 正文经 systemPrompt 到达模型请求"
                                      if skill_ok else "skill 注入未到达模型请求",
                            "evidence": {"prefix_in_request": MARK_PREFIX in req,
                                         "skill_in_request": MARK_SKILL in req,
                                         "system_prompt_chars": len(prompt or "")}})
        except Exception as e:  # 如实带证据回报, 不吞栈
            evid["error"] = repr(e)
            st = supervisor.status()
            evid["engine_running"] = st.get("running")
            evid["engine_log_tail"] = st.get("log_tail")
            results.append({"id": "B1-③", "verdict": "无法判定",
                            "detail": f"session 流程异常: {e}", "evidence": evid})
            results.append({"id": "B1-④", "verdict": "无法判定",
                            "detail": f"流程异常导致 skill 判定未执行", "evidence": evid})
        finally:
            client.close()
    finally:
        supervisor.stop()
        model.stop()
    return results


# ---------------------------------------------------------------------------
# ⑤ 首启冒烟 (supervisor B1 新 env 下 start/health/session CRUD/stop)
# ---------------------------------------------------------------------------
def drill_smoke() -> dict:
    evid: dict = {}
    workdir = _DRILL_TMP / "smoke"
    model = _MockModel([{"text": "ok"}])
    with _engine(workdir, model, tools=None) as (port, cfg):
        snap = supervisor.status()
        evid["start"] = {k: snap.get(k) for k in
                         ("running", "ok", "token_configured", "entry_exists", "base_url")}
        env = supervisor._env(cfg)
        evid["env"] = {k: env.get(k) for k in ("AGENT_ENGINE_TOOLS", "AGENT_ENGINE_TOOL_REGISTRY",
                                               "AGENT_ENGINE_BACKEND_BASE_URL", "AGENT_ENGINE_AUDIT_LOG",
                                               "AGENT_ENGINE_SESSIONS_DIR")}
        evid["registry_materialized"] = cfg.tool_registry_path.is_file()
        evid["registry_ids"] = [e["id"] for e in tools_registry.read_registry(cfg.tool_registry_path)]
        st, body = _http("GET", f"{cfg.base_url}/health", token="")  # /health 免鉴权
        evid["health"] = {"status": st, "body": json.loads(body) if st == 200 else body[:120]}
        client = AgentEngineClient(base_url=cfg.base_url, token=TOKEN, timeout=20.0)
        try:
            created = client.create_session("smoke")
            evid["created"] = {k: created.get(k) for k in ("id", "status", "resumed")}
            evid["has_session_file"] = bool(created.get("sessionFile"))
            listed = client.list_sessions()
            evid["listed"] = [s["id"] for s in listed.get("sessions", [])]
            got = client.get_session(created["id"])
            evid["get_status"] = got.get("status")
            client.delete_session(created["id"])
            try:
                client.get_session(created["id"])
                evid["after_delete"] = "still-there"
            except EngineClientError as e:
                evid["after_delete"] = e.status_code
        finally:
            client.close()
        stopped = supervisor.stop()
        evid["stopped"] = bool(stopped.get("running")) is False
        time.sleep(0.3)
        st2, _ = _http("GET", f"{cfg.base_url}/health", token="")
        evid["health_after_stop"] = st2

    ok = (
        evid["start"].get("running") is True and evid["start"].get("entry_exists") is True
        and evid["registry_materialized"] is True
        and evid["registry_ids"] == list(tools_registry.endpoint_ids())
        and evid["env"].get("AGENT_ENGINE_TOOLS") == "none"
        and evid["health"]["status"] == 200 and evid["health"]["body"].get("status") == "ok"
        and evid["created"].get("status") == "idle" and evid["has_session_file"] is True
        and evid["created"]["id"] in evid["listed"] and evid["after_delete"] == 404
        and evid["stopped"] is True and evid["health_after_stop"] == 0
    )
    return {"id": "B1-⑤", "verdict": "PASS" if ok else "FAIL",
            "detail": "start→health→session CRUD→stop 全绿; 工具默认 none" if ok
                      else "冒烟链路存在不通过项, 见 evidence",
            "evidence": evid}


# ---------------------------------------------------------------------------
# ⑥ v0.8.10 T3 四项复跑
# ---------------------------------------------------------------------------
def drill_legacy() -> dict:
    r = subprocess.run([PY, str(ROOT / "scripts" / "drill_v0810_t3.py"),
                        "--only", "tools,gw,redact,restart", "--json"],
                       cwd=str(ROOT), capture_output=True, text=True, timeout=900)
    blob = r.stdout or ""
    payload: list[dict] = []
    if "----- JSON -----" in blob:
        seg = blob.split("----- JSON -----", 1)[1]
        # 旧脚本在 JSON 之后还会打印「临时数据目录」行 → 只取数组本体
        i, j = seg.find("["), seg.rfind("]")
        try:
            payload = json.loads(seg[i:j + 1]) if 0 <= i < j else []
        except ValueError:
            payload = []
    if not payload:
        return {"id": "B1-⑥", "verdict": "无法判定",
                "detail": f"v0.8.10 演练无结构化输出 (exit={r.returncode})",
                "evidence": {"stdout_tail": blob[-400:], "stderr_tail": (r.stderr or "")[-400:]}}
    failed = [f"{p['id']}={p['verdict']}" for p in payload if p.get("verdict") != "PASS"]
    return {"id": "B1-⑥", "verdict": "PASS" if not failed and r.returncode == 0 else "FAIL",
            "detail": "v0.8.10 T3 四项复跑全绿" if not failed else "复跑未通过: " + ", ".join(failed),
            "evidence": payload}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def run_session_items() -> list[dict]:
    return drill_session_skill()


def _wrap(fn):
    def inner() -> list[dict]:
        res = fn()
        return res if isinstance(res, list) else [res]
    return inner


DRILLS = {
    "fetch": _wrap(drill_fetch),
    "guard": _wrap(drill_guard),
    "session": _wrap(drill_session_skill),
    "smoke": _wrap(drill_smoke),
    "legacy": _wrap(drill_legacy),
}
# session 项一次跑同时出 B1-③/B1-④ 两个判定; 单独 --only skill 复用同一实现
DRILLS["skill"] = DRILLS["session"]
DRILLS["session_skill"] = DRILLS["session"]


def main() -> int:
    ap = argparse.ArgumentParser(description="V0.8.11 B1 T3 重演练")
    ap.add_argument("--only", default="",
                    help="逗号分隔: fetch,guard,session,skill,session_skill,smoke,legacy")
    ap.add_argument("--json", action="store_true", help="追加机器可读 JSON")
    args = ap.parse_args()

    if not ENGINE_ENTRY.is_file() or not BUILTINS_JS.is_file():
        print(f"[环境阻塞] 引擎产物缺失: {ENGINE_ENTRY} / {BUILTINS_JS} "
              f"(先 cd agent-engine && npm run build)")
        return 2

    selected = [s.strip() for s in args.only.split(",") if s.strip()] or \
               ["fetch", "guard", "session_skill", "smoke", "legacy"]
    results: list[dict] = []
    seen: set[str] = set()
    for key in selected:
        fn = DRILLS.get(key)
        if fn is None:
            print(f"[跳过] 未知演练项: {key}")
            continue
        print(f"== 运行演练 {key} ...", flush=True)
        try:
            batch = fn()
        except Exception as e:  # 单项异常不阻断其它项, 如实记 FAIL
            batch = [{"id": f"B1-{key}", "verdict": "FAIL", "detail": f"异常: {e}"}]
        for res in batch:
            if res["id"] in seen:
                continue
            seen.add(res["id"])
            results.append(res)
            print(f"   {res['id']}: {res['verdict']} — {res.get('detail','')}", flush=True)

    print("\n============ V0.8.11 B1 T3 重演练汇总 ============")
    ok_all = True
    for r in results:
        mark = {"PASS": "[PASS]", "FAIL": "[FAIL]", "无法判定": "[??]"}.get(r["verdict"], "[???]")
        if r["verdict"] != "PASS":
            ok_all = False
        print(f"  {mark} {r['id']}: {r.get('detail','')}")
    if args.json:
        print("\n----- JSON -----")
        print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n临时数据目录: {_DRILL_TMP}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
