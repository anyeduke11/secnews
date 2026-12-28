#!/usr/bin/env python3
"""关键横切控制 E2E：鉴权 / 许可过期锁定 / TLP 拒发 / action-generate 500 复现。

真实 uvicorn + 临时库副本；不改仓库业务代码。输出：
docs/audit/controls_e2e_results_2026-12-28.json
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _free_port() -> int:
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _copy_db(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    a = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    b = sqlite3.connect(str(dst))
    try:
        a.backup(b)
    finally:
        b.close()
        a.close()


def _request(port: int, method: str, path: str, body=None, headers=None, timeout=10):
    data = None
    hdrs = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=hdrs, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    start = time.perf_counter()
    try:
        with opener.open(req, timeout=timeout) as r:
            return {"status": r.status, "ms": round((time.perf_counter() - start) * 1000, 1),
                    "body": r.read(1200).decode("utf-8", "replace")}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "ms": round((time.perf_counter() - start) * 1000, 1),
                "body": e.read(1200).decode("utf-8", "replace")}
    except Exception as e:  # noqa: BLE001
        return {"status": None, "ms": round((time.perf_counter() - start) * 1000, 1),
                "body": f"{type(e).__name__}: {e}"}


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="hotspot-controls-20261228-"))
    proc = None
    try:
        _copy_db(ROOT / "backend" / "hotspot.db", tmp / "hotspot.db")
        _copy_db(ROOT / "backend" / "hotspot-warm.db", tmp / "hotspot-warm.db")
        shutil.copytree(ROOT / "llm-wiki-2.0", tmp / "llm-wiki-2.0", symlinks=True)
        shutil.copytree(ROOT / "backend" / "data", tmp / "data", symlinks=True)
        shutil.copytree(ROOT / "workspace", tmp / "workspace", symlinks=True)
        # 先写 expired 许可态（trial_started_at 远早于 14 天）
        conn = sqlite3.connect(str(tmp / "hotspot.db"))
        rec = {"trial_started_at": "2026-01-01T00:00:00+00:00",
               "max_seen": "2026-01-01T00:00:00+00:00", "machine_id": "m-audit-e2e"}
        conn.execute(
            "INSERT INTO settings(key,value,updated_at) VALUES('license.v1',?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (json.dumps(rec), datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        conn.close()

        env = os.environ.copy()
        for k in list(env):
            if k.startswith("HOTSPOT_") or k.startswith("AGENT_ENGINE_"):
                env.pop(k, None)
        for k in ("AGNES_API_KEY", "SENSENOVA_API_KEY", "QINIU_API_KEY", "OPENAI_API_KEY", "QWEN_API_KEY"):
            env[k] = ""
        env.update({
            "HOTSPOT_DB_PATH": str(tmp / "hotspot.db"),
            "HOTSPOT_WARM_DB_PATH": str(tmp / "hotspot-warm.db"),
            "HOTSPOT_COLD_DB_PATH": str(tmp / "hotspot-cold.db"),
            "HOTSPOT_DATA_DIR": str(tmp / "data"),
            "HOTSPOT_LOG_DIR": str(tmp / "logs"),
            "HOTSPOT_LLM_WIKI_V2_PATH": str(tmp / "llm-wiki-2.0"),
            "HOTSPOT_WIKI_ROOT": str(tmp / "llm-wiki-2.0"),
            "HOTSPOT_DISABLE_SCHEDULER": "1",
            "HOTSPOT_CATCHUP_ON_STARTUP": "false",
            "HOTSPOT_KNOWLEDGE_WATCHDOG_ENABLED": "false",
            "HOTSPOT_LICENSE_ENFORCE": "1",
            "HOTSPOT_API_TOKEN": "audit-secret-token",
            "HOTSPOT_PI_EXECUTOR_ENABLED": "false",
            "AGENT_ENGINE_TOKEN": "",
            "AGENT_ENGINE_TOOLS": "none",
            "AGENT_ENGINE_AUDIT_LOG": str(tmp / "gateway-audit.jsonl"),
            "NO_PROXY": "127.0.0.1,localhost,::1",
            "PYTHONPATH": str(ROOT) + os.pathsep + env.get("PYTHONPATH", ""),
        })
        port = _free_port()
        log_path = tmp / "server.log"
        with log_path.open("w", encoding="utf-8") as logf:
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
                 "--port", str(port), "--log-level", "warning"],
                cwd=str(tmp), env=env, stdout=logf, stderr=subprocess.STDOUT,
            )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.time() + 120
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(log_path.read_text(encoding="utf-8", errors="ignore")[-3000:])
            try:
                with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        else:
            raise RuntimeError("server health timeout")

        auth = {"X-Hotspot-Token": "audit-secret-token"}
        cases = []
        def rec(name, resp, expect):
            cases.append({"name": name, "expect": expect, **resp})

        rec("health_without_token", _request(port, "GET", "/api/health"), 200)
        rec("stats_without_token", _request(port, "GET", "/api/stats"), 401)
        rec("stats_with_token", _request(port, "GET", "/api/stats", headers=auth), 200)
        rec("license_expired_status", _request(port, "GET", "/api/license", headers=auth), 200)
        rec("expired_post_cases_locked",
            _request(port, "POST", "/api/v1/cases", body={}, headers=auth), 402)
        rec("expired_get_cases_free", _request(port, "GET", "/api/v1/cases", headers=auth), 200)
        rec("expired_free_domain_intel_write",
            _request(port, "POST", "/api/intel/items", body={}, headers=auth), 400)
        rec("expired_alert_ack_locked",
            _request(port, "POST", "/api/observability/alerts/1/ack", headers=auth), 402)
        rec("expired_agent_engine_locked",
            _request(port, "POST", "/api/agent-engine/v1/chat/completions",
                     body={"messages": [{"role": "user", "content": "ping"}]}, headers=auth), 402)
        # 许可墙遗漏：/api/v1/advice 未在 _LOCKED_PREFIXES 中；adopt 会内部
        # confirm + escalate 创建 Case，等价于被锁的 POST /api/v1/cases。
        conn = sqlite3.connect(str(tmp / "hotspot.db"))
        rows = conn.execute(
            "SELECT id FROM advice_drafts WHERE status='confirmed' AND "
            "(case_id IS NULL OR case_id='') ORDER BY rowid DESC LIMIT 2"
        ).fetchall()
        conn.close()
        advice_adopt_id = rows[0][0] if rows else "audit-no-advice"
        advice_flow_id = rows[1][0] if len(rows) > 1 else "audit-no-advice"
        rec("expired_advice_adopt_bypass",
            _request(port, "POST", f"/api/v1/advice/{advice_adopt_id}/adopt",
                     headers=auth), 200)
        rec("expired_flow_advance_step_adopt_bypass",
            _request(port, "POST", f"/api/v1/advice/{advice_flow_id}/flow/advance",
                     body={"step": "adopt"}, headers=auth), 200)
        # 恢复 trial（改临时库；服务端每请求读取）
        conn = sqlite3.connect(str(tmp / "hotspot.db"))
        rec2 = {"trial_started_at": datetime.now(timezone.utc).isoformat(),
                "max_seen": datetime.now(timezone.utc).isoformat(), "machine_id": "m-audit-e2e"}
        conn.execute("UPDATE settings SET value=? WHERE key='license.v1'", (json.dumps(rec2),))
        conn.commit()
        conn.close()
        rec("license_trial_after_restore", _request(port, "GET", "/api/license", headers=auth), 200)
        rec("tlp_red_http_403",
            _request(port, "POST", "/api/agent-engine/v1/chat/completions",
                     body={"messages": [{"role": "user", "content": "ping"}], "tlp": "RED"},
                     headers=auth), 403)
        rec("tlp_unknown_422",
            _request(port, "POST", "/api/agent-engine/v1/chat/completions",
                     body={"messages": [{"role": "user", "content": "ping"}], "tlp": "PURPLE"},
                     headers=auth), 422)
        rec("tlp_credential_auto_red_403",
            _request(port, "POST", "/api/agent-engine/v1/chat/completions",
                     body={"messages": [{"role": "user", "content": "Bearer sk-audit-secret-123"}]},
                     headers=auth), 403)
        # 有效 schema 的 actions/generate：代码读取 req.submitted_by 而模型无此字段 → 必 500
        rec("actions_generate_valid_body_500",
            _request(port, "POST", "/api/v1/actions/generate",
                     body={"case_id": "A" * 26, "judgment_id": "B" * 26,
                           "title": "audit", "subject_name": "audit",
                           "cve_id": "CVE-2024-0001", "scope": "audit",
                           "evidence_materials": []}, headers=auth), 500)
        out = {"generated_at": datetime.now(timezone.utc).isoformat(),
               "temp_dir": str(tmp), "cases": cases}
        dest = ROOT / "docs" / "audit" / "controls_e2e_results_2026-12-28.json"
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        for c in cases:
            print(f"{c['name']:36} {c['status']} (expect {c['expect']}) :: {c['body'][:100]}")
        print("out", dest)
        return 0
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
