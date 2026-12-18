"""LLM 通道只读探针 — 判定「真出文」而非「进程 rc=0」。

背景 (2026-12-18 P0-4/P0-5): pi 在上游失败时仍返回 rc=0, assistant 消息里
``stopReason=error`` 且 ``content=[]``。只看退出码或 ``agent_settled`` 会把
不可用通道判成成功。本脚本同时输出 rc / stopReason / 耗时 / 字符数。

用法::

    .venv/bin/python scripts/probe_llm_channels.py --pi-models \
        qwen-token-plan/qwen3.8-flash nvidia/z-ai/glm-5.3-flash
    .venv/bin/python scripts/probe_llm_channels.py --bypass
    .venv/bin/python scripts/probe_llm_channels.py --all

安全: 默认把 DB / 审计日志重定向到临时目录 (不写活库); 不打印任何凭据值,
只输出状态码与耗时。``--allow-live-db`` 才允许写生产库 (一般不需要)。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROMPT = "Reply with exactly one word: OK"


def _isolate_env(allow_live_db: bool) -> Path:
    """把写路径重定向到临时目录; 返回临时目录 (无隔离时返回空路径)。"""
    if allow_live_db:
        return Path("")
    tmp = Path(tempfile.mkdtemp(prefix="llm-probe-"))
    os.environ.setdefault("HOTSPOT_DB_PATH", str(tmp / "probe.db"))
    os.environ.setdefault("HOTSPOT_DATA_DIR", str(tmp / "data"))
    os.environ.setdefault("AGENT_ENGINE_AUDIT_LOG", str(tmp / "probe-audit.jsonl"))
    os.environ.setdefault("HOTSPOT_LOG_DIR", str(tmp / "logs"))
    return tmp


def _parse_pi_events(stdout: str) -> tuple[str | None, str, int]:
    """NDJSON → (正文 | None, stopReason, 正文长度)。"""
    final: str | None = None
    stop_reason = ""
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") != "message_end":
            continue
        message = event.get("message", {})
        if message.get("role") == "user":
            continue
        stop_reason = str(message.get("stopReason") or stop_reason)
        texts = [
            seg.get("text", "")
            for seg in message.get("content", [])
            if isinstance(seg, dict) and seg.get("type") == "text"
        ]
        joined = "\n".join(t for t in texts if t)
        if joined:
            final = joined
    return final, stop_reason, len(final or "")


def probe_pi_model(model: str, prompt: str, timeout: float) -> dict:
    bin_ = os.environ.get("HOTSPOT_PI_BIN", "pi")
    argv = [bin_, "-p", "--mode", "json", "--no-tools"]
    if model:
        argv += ["--model", model]
    started = time.monotonic()
    try:
        proc = subprocess.run(
            argv, input=prompt, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"model": model or "(pi 默认)", "rc": "-", "stopReason": "timeout",
                "chars": 0, "elapsed": round(time.monotonic() - started, 2),
                "preview": "", "ok": False}
    elapsed = round(time.monotonic() - started, 2)
    text, stop_reason, chars = _parse_pi_events(proc.stdout or "")
    ok = proc.returncode == 0 and stop_reason != "error" and chars > 0
    return {
        "model": model or "(pi 默认)",
        "rc": proc.returncode,
        "stopReason": stop_reason or "-",
        "chars": chars,
        "elapsed": elapsed,
        "preview": (text or "").strip().replace("\n", " ")[:40],
        "ok": ok,
    }


def _print_row(r: dict) -> None:
    status = "OK" if r["ok"] else "FAIL"
    print(f"[{status:4}] {r['model']:<44} rc={r['rc']!s:<3} "
          f"stop={r['stopReason']:<8} chars={r['chars']:<4} "
          f"{r['elapsed']:>6.2f}s  {r['preview']}")


def probe_bypass(prompt: str, timeout: float) -> dict:
    """走 backend.services.llm_pi_service.call (score 旁路通道)。"""
    sys.path.insert(0, str(REPO_ROOT))
    import backend.services.llm_pi_service as svc

    started = time.monotonic()
    try:
        out = svc.call(prompt, timeout=timeout)
        return {"model": svc._resolve_model() or "(pi 默认)", "rc": 0,
                "stopReason": "stop", "chars": len(out),
                "elapsed": round(time.monotonic() - started, 2),
                "preview": out.strip().replace("\n", " ")[:40], "ok": bool(out.strip())}
    except Exception as exc:  # noqa: BLE001 — 探针只报告, 不区分异常类型
        return {"model": svc._resolve_model() or "(pi 默认)", "rc": "-",
                "stopReason": "error", "chars": 0,
                "elapsed": round(time.monotonic() - started, 2),
                "preview": str(exc)[:80], "ok": False}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pi-models", nargs="+", metavar="MODEL",
                    help="逐个探测 pi 模型 (全限定名)")
    ap.add_argument("--bypass", action="store_true",
                    help="探测 llm_pi_service 旁路通道 (读 config/llm.yaml)")
    ap.add_argument("--all", action="store_true",
                    help="pi 默认 + 配置模型 + 旁路通道")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--allow-live-db", action="store_true",
                    help="允许写生产库/审计日志 (默认隔离到临时目录)")
    args = ap.parse_args()

    tmp = _isolate_env(args.allow_live_db)
    if tmp:
        print(f"# 隔离写入: {tmp}")

    models: list[str] = []
    if args.all:
        models.append("")
        sys.path.insert(0, str(REPO_ROOT))
        from backend.config.llm_schema import load_llm_config

        cfg = load_llm_config()
        if cfg is not None and "pi" in cfg.providers:
            declared = cfg.providers["pi"].models.score
            if declared and declared not in models:
                models.append(declared)
    if args.pi_models:
        models.extend(m for m in args.pi_models if m not in models)

    rows = [probe_pi_model(m, args.prompt, args.timeout) for m in models]
    if args.bypass or args.all:
        rows.append(probe_bypass(args.prompt, args.timeout))

    if not rows:
        ap.error("至少指定 --pi-models / --bypass / --all 之一")

    print(f"# 判定: rc==0 且 stopReason!=error 且 chars>0 才算 OK "
          f"(prompt={args.prompt!r})")
    for r in rows:
        _print_row(r)
    ok = sum(1 for r in rows if r["ok"])
    print(f"# 汇总: {ok}/{len(rows)} 可用")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
