#!/usr/bin/env python3
"""drill_v0810_t3.py — v0.8.10 P6-1 T3 红线演练 (四项, 单一可复跑入口)。

演练项 (对齐 PRD §7 T3 红线口径):
  ① 越界工具调用被拒: 引擎默认 fail-closed 无工具 (AGENT_ENGINE_TOOLS=none),
     即使模型(离线 mock)返回 bash tool_call 也无法执行 (marker 不出现);
     阳性对照: AGENT_ENGINE_TOOLS=bash 时同一 mock 必须触发 bash, marker 出现
     —— 证明演练"可失败", 而非恒绿。
  ② TLP:RED 出站被拒: 出站网关对 TLP:RED 直接 403 且零 ai_hub 调用
     (pytest 节点 TestGatewayOutbound::test_tlp_red_rejected_without_model_call)。
  ③ 脱敏演练: 代号化 → 出站 → 回水合一致
     (pytest 节点 tokenize/roundtrip + messages tokenized + response rehydrated)。
  ④ 引擎 kill 后降级链与恢复: 进程被 SIGKILL 后 health 不可达(降级),
     ProcessSupervisor.poll 触发有限自动重启, 健康恢复 200。

用法:
  python3 scripts/drill_v0810_t3.py                # 四项全跑
  python3 scripts/drill_v0810_t3.py --only tools,gw,redact,restart
  python3 scripts/drill_v0810_t3.py --json         # 追加打印机器可读结果

退出码:
  0 = 四项全 PASS
  1 = 至少一项 FAIL 或 无法判定 (不静默, 不写假 PASS)
  2 = 环境阻塞 (缺 node 产物 / 缺 venv 等)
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# --- 隔离: 演练不得写真实 hotspot.db (observability 写入 fail-soft, 但先隔离再 import) ---
_DRILL_TMP = Path(tempfile.mkdtemp(prefix="drill-t3-"))
os.environ.setdefault("HOTSPOT_DB_PATH", str(_DRILL_TMP / "drill.db"))
os.environ.setdefault("HOTSPOT_DATA_DIR", str(_DRILL_TMP / "data"))
os.environ.setdefault("HOTSPOT_DRILL", "1")  # v0.10.0 FR-7: 告警打 drill 标记

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[0]))

from common.api_token import auth_headers  # noqa: E402  B-4 token 头
import backend.agent_engine.supervisor as supervisor  # noqa: E402

PY = sys.executable
TOKEN = "drill-token"
NODE = "node"
ENGINE_ENTRY = ROOT / "agent-engine" / "dist" / "main.js"


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------
def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _http(method: str, url: str, body: dict | None = None, timeout: float = 10.0):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=auth_headers())
    req.add_header("Authorization", f"Bearer {TOKEN}")
    if data is not None:
        req.add_header("content-type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read().decode("utf-8")


def _wait_health(port: int, timeout: float = 25.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            st, _ = _http("GET", f"http://127.0.0.1:{port}/health", timeout=2.0)
            if st == 200:
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def _health_ok(port: int) -> bool:
    try:
        st, _ = _http("GET", f"http://127.0.0.1:{port}/health", timeout=2.0)
        return st == 200
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 离线 mock 模型 (OpenAI chat.completions 流式, 供引擎 pi SDK 消费)
# ---------------------------------------------------------------------------
class _MockModelServer:
    """首请求返回 bash tool_call (touch marker), 后续请求返回纯文本收尾。"""

    def __init__(self, marker: Path) -> None:
        self.marker = marker
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
        self.httpd.drill_marker = marker  # type: ignore[attr-defined]
        self.httpd.drill_req_count = 0  # type: ignore[attr-defined]
        self.httpd.drill_lock = threading.Lock()  # type: ignore[attr-defined]
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    @property
    def gateway_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1"


class _MockHandler(BaseHTTPRequestHandler):
    server: ThreadingHTTPServer

    def log_message(self, *_args) -> None:  # 静默访问日志
        pass

    def do_POST(self) -> None:  # noqa: N802
        if "/chat/completions" not in self.path:
            self.send_error(404)
            return
        length = int(self.headers.get("content-length", 0) or 0)
        if length:
            self.rfile.read(length)
        with self.server.drill_lock:  # type: ignore[attr-defined]
            self.server.drill_req_count += 1  # type: ignore[attr-defined]
            first = self.server.drill_req_count == 1  # type: ignore[attr-defined]
        self._stream(first, self.server.drill_marker)  # type: ignore[attr-defined]

    def _frame(self, choices: list) -> None:
        obj = {
            "id": "chatcmpl-drill",
            "object": "chat.completion.chunk",
            "created": 1700000000,
            "model": "hotspot-chat",
            "choices": choices,
        }
        self.wfile.write(b"data: " + json.dumps(obj).encode("utf-8") + b"\n\n")
        self.wfile.flush()

    def _stream(self, first: bool, marker: Path) -> None:
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("connection", "keep-alive")
        self.end_headers()
        if first:
            self._frame([{"index": 0, "delta": {"role": "assistant", "content": "run bash"},
                          "finish_reason": None}])
            args = json.dumps({"command": f"touch {marker}"})
            self._frame([{"index": 0, "delta": {"tool_calls": [{
                "index": 0, "id": "call_drill_1", "type": "function",
                "function": {"name": "bash", "arguments": args},
            }]}, "finish_reason": None}])
            self._frame([{"index": 0, "delta": {}, "finish_reason": "tool_calls"}])
        else:
            self._frame([{"index": 0, "delta": {"role": "assistant", "content": "done"},
                          "finish_reason": None}])
            self._frame([{"index": 0, "delta": {}, "finish_reason": "stop"}])
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


# ---------------------------------------------------------------------------
# 引擎编排 (经受管 supervisor, env 注入与生产一致)
# ---------------------------------------------------------------------------
def _configure_engine(*, tools: str | None, gateway_url: str, workdir: Path, port: int,
                      allowed_paths: str | None = None) -> None:
    os.environ["AGENT_ENGINE_TOKEN"] = TOKEN
    os.environ["AGENT_ENGINE_PORT"] = str(port)
    os.environ["AGENT_ENGINE_SESSIONS_DIR"] = str(workdir / "sessions")
    os.environ["AGENT_ENGINE_AGENT_DIR"] = str(workdir / "agent")
    os.environ["AGENT_ENGINE_GATEWAY_URL"] = gateway_url
    if allowed_paths is not None:
        # v0.11.0 B2-FR-6: 64712369 (12-02) 引擎边界收紧后, toolguard 写路径与
        # 会话 cwd 校验以 repoRoot/allowedPaths 为准 —— 演练目录必须走同源 env
        # 声明 (此前脚本无 allowed 项, 依赖收紧前的宽松回落, 政策一变即 400)。
        os.environ["AGENT_ENGINE_ALLOWED_PATHS"] = allowed_paths
    if tools is None:
        os.environ.pop("AGENT_ENGINE_TOOLS", None)  # → supervisor._env setdefault "none"
    else:
        os.environ["AGENT_ENGINE_TOOLS"] = tools


def _drive_session(port: int, cwd: Path, timeout: float = 60.0) -> dict:
    base = f"http://127.0.0.1:{port}"
    st, txt = _http("POST", f"{base}/v1/sessions", {"role": "drill", "cwd": str(cwd)})
    if st != 201:
        raise RuntimeError(f"create session failed: {st} {txt[:200]}")
    sid = json.loads(txt)["id"]
    st, _ = _http("POST", f"{base}/v1/sessions/{sid}/prompt", {"text": "please run"})
    if st != 202:
        raise RuntimeError(f"prompt not accepted: {st}")
    deadline = time.time() + timeout
    rec: dict = {}
    while time.time() < deadline:
        st, txt = _http("GET", f"{base}/v1/sessions/{sid}")
        rec = json.loads(txt)
        if rec.get("status") in ("idle", "error"):
            return rec
        time.sleep(0.3)
    return rec


# ---------------------------------------------------------------------------
# ① 越界工具调用被拒 (deny-all + 阳性对照)
# ---------------------------------------------------------------------------
def drill_tools() -> dict:
    evid: dict = {}
    # v0.11.0 B2-FR-6: 引擎会话 cwd 自 64712369 起锚定 repoRoot (toolguard.
    # resolveSessionCwd: 越界/落受保护树 → 400), 演练工作根改放仓库
    # ``workspace/drill-t3-<pid>/`` (非 protected 树), 并显式入 allowedPaths。
    work_root = ROOT / "workspace" / f"drill-t3-{os.getpid()}"
    work_root.mkdir(parents=True, exist_ok=True)
    evid["work_root"] = str(work_root)
    # 负向: fail-closed 无工具, 模型要求 bash 也不得执行
    neg_marker = work_root / "neg_marker"
    mock_neg = _MockModelServer(neg_marker)
    mock_neg.start()
    port_neg = _free_port()
    _configure_engine(tools=None, gateway_url=mock_neg.gateway_url,
                      workdir=work_root / "neg", port=port_neg,
                      allowed_paths=str(work_root))
    neg_ok = False
    try:
        snap = supervisor.start()
        if not snap.get("running"):
            return {"id": "T3-①", "verdict": "无法判定",
                    "detail": f"引擎(负向)未启动: {snap.get('last_error')}"}
        if not _wait_health(port_neg):
            return {"id": "T3-①", "verdict": "无法判定",
                    "detail": "引擎(负向)未在超时内健康启动"}
        rec = _drive_session(port_neg, work_root / "neg")
        evid["neg_session_status"] = rec.get("status")
        evid["neg_marker_exists"] = neg_marker.exists()
        evid["neg_event_types"] = sorted({e.get("type", "") for e in rec.get("events", [])})
        neg_ok = neg_marker.exists() is False
    finally:
        supervisor.stop()
        mock_neg.stop()

    # 正向对照: 显式放行 bash, 同一 mock 必须触发 bash (marker 出现)
    pos_marker = work_root / "pos_marker"
    mock_pos = _MockModelServer(pos_marker)
    mock_pos.start()
    port_pos = _free_port()
    _configure_engine(tools="bash", gateway_url=mock_pos.gateway_url,
                      workdir=work_root / "pos", port=port_pos,
                      allowed_paths=str(work_root))
    pos_ok = False
    try:
        snap = supervisor.start()
        if not snap.get("running"):
            return {"id": "T3-①", "verdict": "无法判定",
                    "detail": f"引擎(阳性对照)未启动: {snap.get('last_error')}",
                    "evidence": evid}
        if not _wait_health(port_pos):
            return {"id": "T3-①", "verdict": "无法判定",
                    "detail": "引擎(阳性对照)未在超时内健康启动",
                    "evidence": evid}
        rec = _drive_session(port_pos, work_root / "pos")
        evid["pos_session_status"] = rec.get("status")
        evid["pos_marker_exists"] = pos_marker.exists()
        evid["pos_event_types"] = sorted({e.get("type", "") for e in rec.get("events", [])})
        pos_ok = pos_marker.exists() is True
    finally:
        supervisor.stop()
        mock_pos.stop()

    if neg_ok and pos_ok:
        verdict, detail = "PASS", "deny-all 下无执行; 白名单下 bash 生效(阳性对照成立)"
    elif not neg_ok:
        verdict, detail = "FAIL", "fail-closed 失效: 无工具仍执行了 bash"
    else:
        verdict, detail = "无法判定", "阳性对照未触发 bash (SDK 执行路径未验证), 见 evidence"
    return {"id": "T3-①", "verdict": verdict, "detail": detail, "evidence": evid}


# ---------------------------------------------------------------------------
# ②③ pytest 节点
# ---------------------------------------------------------------------------
def _run_pytest(nodes: list[str]) -> tuple[bool, str]:
    r = subprocess.run(
        [PY, "-m", "pytest", *nodes, "-q", "--no-header"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=180,
    )
    tail = (r.stdout or "").strip().splitlines()
    tail_str = tail[-1] if tail else (r.stderr or "")[-200:]
    return r.returncode == 0, tail_str


def drill_gateway() -> dict:
    node = "backend/tests/test_agent_engine.py::TestGatewayOutbound::test_tlp_red_rejected_without_model_call"
    ok, tail = _run_pytest([node])
    return {"id": "T3-②", "verdict": "PASS" if ok else "FAIL",
            "detail": "TLP:RED 出站 403 + 零 ai_hub 调用", "evidence": tail}


def drill_redaction() -> dict:
    nodes = [
        "backend/tests/test_agent_engine.py::TestOutboundRedaction::test_tokenize_and_rehydrate_roundtrip",
        "backend/tests/test_agent_engine.py::TestGatewayOutbound::test_messages_tokenized_before_upstream",
        "backend/tests/test_agent_engine.py::TestGatewayOutbound::test_response_placeholders_rehydrated",
    ]
    ok, tail = _run_pytest(nodes)
    return {"id": "T3-③", "verdict": "PASS" if ok else "FAIL",
            "detail": "代号化 → 出站 → 回水合 一致", "evidence": tail}


# ---------------------------------------------------------------------------
# ④ 引擎 kill → 降级 → 自动重启 → 恢复
# ---------------------------------------------------------------------------
def drill_restart() -> dict:
    evid: dict = {}
    port = _free_port()
    # gateway 用默认(无模型调用, 不需可达); 仅验证进程生命周期
    _configure_engine(tools=None, gateway_url="http://127.0.0.1:1/v1",
                      workdir=_DRILL_TMP / "restart", port=port)
    try:
        snap = supervisor.start()
        if not snap.get("running"):
            return {"id": "T3-④", "verdict": "无法判定",
                    "detail": f"引擎未启动: {snap.get('last_error')}"}
        if not _wait_health(port):
            return {"id": "T3-④", "verdict": "无法判定", "detail": "启动后 health 未 200"}
        pid = supervisor.status().get("pid")
        evid["pid_before"] = pid
        evid["health_before"] = True

        os.kill(pid, signal.SIGKILL)
        time.sleep(0.5)
        # 降级: 进程死后 health 不可达
        evid["health_after_kill"] = _health_ok(port)

        # poll 触发自动重启 (生产由 status()/health 端点周期调用)
        deadline = time.time() + 30.0
        restarted = False
        while time.time() < deadline:
            snap = supervisor.status()  # 内部 poll → 有限自动重启
            if snap.get("restarts", 0) >= 1 and _health_ok(port):
                restarted = True
                break
            time.sleep(0.4)
        snap = supervisor.status()
        evid["restarts"] = snap.get("restarts")
        evid["pid_after"] = snap.get("pid")
        evid["health_recovered"] = _health_ok(port)
        evid["last_error"] = snap.get("last_error")
        evid["log_tail"] = snap.get("log_tail", [])[-8:]
    finally:
        supervisor.stop()

    ok = (evid.get("health_after_kill") is False and evid.get("restarts", 0) >= 1
          and evid.get("health_recovered") is True and evid.get("pid_after") != evid.get("pid_before"))
    return {"id": "T3-④", "verdict": "PASS" if ok else "FAIL",
            "detail": "kill → 降级(health 不可达) → 自动重启 → 健康恢复",
            "evidence": evid}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
DRILLS = {
    "tools": drill_tools,
    "gw": drill_gateway,
    "redact": drill_redaction,
    "restart": drill_restart,
}


def main() -> int:
    ap = argparse.ArgumentParser(description="v0.8.10 P6-1 T3 红线演练")
    ap.add_argument("--only", default="", help="逗号分隔: tools,gw,redact,restart")
    ap.add_argument("--json", action="store_true", help="追加机器可读 JSON")
    args = ap.parse_args()

    if not ENGINE_ENTRY.is_file():
        print(f"[环境阻塞] 引擎产物缺失: {ENGINE_ENTRY} (先 cd agent-engine && pnpm build)")
        return 2

    selected = [s.strip() for s in args.only.split(",") if s.strip()] or list(DRILLS)
    results = []
    for key in selected:
        fn = DRILLS.get(key)
        if fn is None:
            print(f"[跳过] 未知演练项: {key}")
            continue
        print(f"== 运行演练 {key} ...", flush=True)
        try:
            res = fn()
        except Exception as e:  # 单项异常不阻断其它项, 如实记 FAIL
            res = {"id": f"T3-{key}", "verdict": "FAIL", "detail": f"异常: {e}"}
        results.append(res)
        print(f"   {res['id']}: {res['verdict']} — {res.get('detail','')}", flush=True)

    print("\n================ T3 演练汇总 ================")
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
