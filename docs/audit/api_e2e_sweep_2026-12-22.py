#!/usr/bin/env python3
"""全量 HTTP 接口 E2E 扫描（2026-12-22 审计用，只写临时目录）。

口径
----
- 接口全集 = 实际启动后的 ``GET /openapi.json`` 中每个 method+path operation。
- 真实 uvicorn 进程 + 真实 HTTP 请求（不是 TestClient 替换装配）。
- 活库只读：先 ``sqlite3.backup`` 到临时目录；wiki/data/workspace 同样复制。
- 隔离环境：关闭调度器 / 启动追抓 / 许可锁 / 知识 watcher，provider key 置空，
  API token 置空（仅临时实例），所有写操作落在临时副本。
- 每个 operation 生成一条记录：状态码、耗时、超时/异常、响应片段。
- 4xx 是合法语义；5xx 与超时单独统计并人工复核。
- SSE 用短连接读取响应头后关闭，不算超时。

用法::

    PYTHONPATH=. .venv/bin/python3 docs/audit/api_e2e_sweep_2026-12-22.py \
        --out docs/audit/api_e2e_results_2026-12-22.json

注意：该脚本会触发写接口（在临时库上），不要在真实库上运行。
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _copy_sqlite(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        return
    src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def _copy_dir(src: Path, dst: Path) -> None:
    if src.exists():
        shutil.copytree(src, dst, symlinks=True)


def _prepare_workspace(tmp: Path) -> dict[str, Any]:
    """复制所有可写根；返回临时路径。"""
    _copy_sqlite(ROOT / "backend" / "hotspot.db", tmp / "hotspot.db")
    _copy_sqlite(ROOT / "backend" / "hotspot-warm.db", tmp / "hotspot-warm.db")
    cold = ROOT / "backend" / "hotspot-cold.db"
    if cold.exists():
        _copy_sqlite(cold, tmp / "hotspot-cold.db")
    _copy_dir(ROOT / "llm-wiki-2.0", tmp / "llm-wiki-2.0")
    _copy_dir(ROOT / "backend" / "data", tmp / "data")
    _copy_dir(ROOT / "workspace", tmp / "workspace")
    return {
        "db": tmp / "hotspot.db",
        "warm": tmp / "hotspot-warm.db",
        "cold": tmp / "hotspot-cold.db",
        "wiki": tmp / "llm-wiki-2.0",
        "data": tmp / "data",
        "logs": tmp / "logs",
        "workspace": tmp / "workspace",
    }


def _server_env(tmp: Path, paths: dict[str, Any]) -> dict[str, str]:
    env = os.environ.copy()
    for k in list(env):
        if k.startswith("HOTSPOT_") or k.startswith("AGENT_ENGINE_"):
            env.pop(k, None)
    # provider keys 明确置空，避免任何真实出站调用
    for k in ("AGNES_API_KEY", "SENSENOVA_API_KEY", "QINIU_API_KEY",
              "OPENAI_API_KEY", "QWEN_API_KEY", "DEEPSEEK_API_KEY"):
        env[k] = ""
    env.update({
        "HOTSPOT_DB_PATH": str(paths["db"]),
        "HOTSPOT_WARM_DB_PATH": str(paths["warm"]),
        "HOTSPOT_COLD_DB_PATH": str(paths["cold"]),
        "HOTSPOT_DATA_DIR": str(paths["data"]),
        "HOTSPOT_LOG_DIR": str(paths["logs"]),
        "HOTSPOT_LLM_WIKI_V2_PATH": str(paths["wiki"]),
        "HOTSPOT_WIKI_ROOT": str(paths["wiki"]),
        "HOTSPOT_AI_FAILURE_ARCHIVE_DIR": str(tmp / "ai-failures"),
        "HOTSPOT_DISABLE_SCHEDULER": "1",
        "HOTSPOT_CATCHUP_ON_STARTUP": "false",
        "HOTSPOT_KNOWLEDGE_WATCHDOG_ENABLED": "false",
        "HOTSPOT_LICENSE_ENFORCE": "0",
        "HOTSPOT_API_TOKEN": "",
        "HOTSPOT_PI_EXECUTOR_ENABLED": "false",
        "HOTSPOT_PROXY_MODE": "off",
        "AGENT_ENGINE_TOKEN": "",
        "AGENT_ENGINE_TOOLS": "none",
        "AGENT_ENGINE_ALLOWED_PATHS": "",
        "AGENT_ENGINE_AUDIT_LOG": str(tmp / "gateway-audit.jsonl"),
        "HTTP_PROXY": "http://127.0.0.1:9",
        "HTTPS_PROXY": "http://127.0.0.1:9",
        "ALL_PROXY": "http://127.0.0.1:9",
        "NO_PROXY": "127.0.0.1,localhost,::1",
        "PYTHONPATH": str(ROOT) + os.pathsep + env.get("PYTHONPATH", ""),
    })
    return env


def _wait_health(port: int, proc: subprocess.Popen, log_path: Path, timeout: float = 180) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        if proc.poll() is not None:
            tail = log_path.read_text(encoding="utf-8", errors="ignore")[-4000:]
            raise RuntimeError(f"server exited rc={proc.returncode}\n{tail}")
        try:
            with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
                if r.status == 200:
                    return
                last = f"status={r.status}"
        except Exception as exc:  # noqa: BLE001
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(1.0)
    tail = log_path.read_text(encoding="utf-8", errors="ignore")[-4000:]
    raise RuntimeError(f"server health timeout ({last})\n{tail}")


def _http_json(method: str, url: str, body: Any, timeout: float) -> tuple[int | None, float, str, str]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    start = time.perf_counter()
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = r.read(4000)
            ms = (time.perf_counter() - start) * 1000
            return r.status, ms, raw.decode("utf-8", "replace"), ""
    except urllib.error.HTTPError as exc:
        raw = exc.read(4000)
        ms = (time.perf_counter() - start) * 1000
        return exc.code, ms, raw.decode("utf-8", "replace"), ""
    except Exception as exc:  # noqa: BLE001
        ms = (time.perf_counter() - start) * 1000
        return None, ms, "", f"{type(exc).__name__}: {exc}"


def _sse_probe(port: int, path: str, timeout: float) -> tuple[int | None, float, str, str]:
    """读取 SSE 响应头后立即关闭；200 且 content-type=text/event-stream 视为通。"""
    start = time.perf_counter()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        ms = (time.perf_counter() - start) * 1000
        ct = resp.getheader("content-type", "")
        return resp.status, ms, f"content-type={ct}", ""
    except Exception as exc:  # noqa: BLE001
        return None, (time.perf_counter() - start) * 1000, "", f"{type(exc).__name__}: {exc}"
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 样本值（从临时副本读取，不写库）
# ---------------------------------------------------------------------------
def _first(conn: sqlite3.Connection, sql: str, fallback: Any = None) -> Any:
    try:
        row = conn.execute(sql).fetchone()
        return row[0] if row and row[0] not in (None, "") else fallback
    except Exception:  # noqa: BLE001
        return fallback


def _build_samples(conn: sqlite3.Connection) -> dict[str, Any]:
    wiki_dir = ROOT / "llm-wiki-2.0" / "items"
    wiki_stem = next((p.stem for p in sorted(wiki_dir.glob("*.md")) if p.is_file()), "audit")
    wiki_rel = f"items/{wiki_stem}.md"
    now = datetime.now(timezone.utc)
    year, week, _ = now.isocalendar()
    return {
        "hotspot_id": _first(conn, "select id from hotspots order by rowid desc limit 1", "audit-hotspot"),
        "intel_id": _first(conn, "select id from intel_items order by rowid desc limit 1", "audit-intel"),
        "case_id": _first(conn, "select id from v1_cases order by rowid desc limit 1", "audit-case"),
        "action_id": _first(conn, "select id from v1_actions order by rowid desc limit 1", "audit-action"),
        "run_id": _first(conn, "select id from v1_runs order by rowid desc limit 1", "run_audit"),
        "judgment_id": _first(conn, "select id from v1_judgments order by rowid desc limit 1", "audit-judgment"),
        "knowledge_id": _first(conn, "select id from v1_knowledge where id <> '0' order by rowid desc limit 1", "audit-knowledge"),
        "advice_id": _first(conn, "select id from advice_drafts order by rowid desc limit 1", "audit-advice"),
        "profile_id": _first(conn, "select id from org_profiles order by rowid desc limit 1", "audit-profile"),
        "artifact_id": _first(conn, "select id from v1_artifacts order by rowid desc limit 1", "audit-artifact"),
        "suppress_id": _first(conn, "select id from advice_suppressions order by rowid desc limit 1", 1),
        "rule_id_info": _first(conn, "select id from info_filter_rules order by rowid desc limit 1", 1),
        "rule_id_quality": _first(conn, "select id from quality_custom_rules order by rowid desc limit 1", 1),
        "tag_id": _first(conn, "select id from tags order by rowid desc limit 1", "ai-security"),
        "annotation_id": _first(conn, "select id from annotations order by rowid desc limit 1", "audit-annotation"),
        "candidate_id": _first(conn, "select id from event_technique_candidates order by rowid desc limit 1", "audit-candidate"),
        "event_type_id": _first(conn, "select id from event_types order by rowid desc limit 1", "audit-event-type"),
        "technique_id": _first(conn, "select id from attack_techniques order by rowid desc limit 1", "T0001"),
        "concept_slug": _first(conn, "select slug from knowledge_concepts order by rowid desc limit 1", "agent-guide"),
        "security_entity": _first(conn, "select id from security_entities order by rowid desc limit 1", "CVE-2024-0001"),
        "deep_read_type": _first(conn, "select entity_type from deep_reads order by rowid desc limit 1", "hotspot"),
        "deep_read_id": _first(conn, "select entity_id from deep_reads order by rowid desc limit 1", None),
        "review_type": _first(conn, "select entity_type from sm2_reviews order by rowid desc limit 1", "hotspot"),
        "review_id": _first(conn, "select entity_id from sm2_reviews order by rowid desc limit 1", None),
        "category": _first(conn, "select category from hotspots order by rowid desc limit 1", "ai"),
        "source": _first(conn, "select source from hotspots order by rowid desc limit 1", "HackerNews"),
        "source_name": _first(conn, "select source_name from source_stats order by rowid desc limit 1", "HackerNews"),
        "source_category": _first(conn, "select category from source_stats order by rowid desc limit 1", "ai"),
        "crawler_source_id": _first(conn, "select id from crawler_sources order by rowid desc limit 1", "ai:HackerNews"),
        "custom_source_id": _first(conn, "select id from custom_sources order by rowid desc limit 1", 1),
        "mcp_tool": _first(conn, "select name from mcp_tool_registry order by rowid desc limit 1", "search_hotspots"),
        "alert_id": _first(conn, "select id from observability_alerts order by rowid desc limit 1", 1),
        "trace_id": _first(conn, "select trace_id from api_events where trace_id is not null order by rowid desc limit 1", "audit-trace"),
        "proposal_id": _first(conn, "select id from v1_proposals order by rowid desc limit 1", "audit-proposal"),
        "brief_id": _first(conn, "select id from workflow_briefs order by rowid desc limit 1", "audit-brief"),
        "wiki_stem": wiki_stem,
        "wiki_rel": wiki_rel,
        "week": f"{year}-W{week:02d}",
        "gate_name": "agent_engine",
        "metric_id": "hotspots_total",
        "provider": "agnes",
        "model": "agnes-3.0-flash",
        "platform": "agnes",
        "iso_now": now.isoformat(),
    }


# ---------------------------------------------------------------------------
# OpenAPI → 请求参数
# ---------------------------------------------------------------------------
def _schema_resolve(spec: dict[str, Any], schema: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return {}
    if "$ref" in schema:
        ref = schema["$ref"]
        node: Any = spec
        for part in ref.lstrip("#/").split("/"):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        return _schema_resolve(spec, node)
    return schema


def _pick_enum(schema: dict[str, Any]) -> Any:
    if "const" in schema:
        return schema["const"]
    for key in ("enum", "anyOf", "oneOf", "allOf"):
        val = schema.get(key)
        if key == "enum" and val:
            return val[0]
        if key in ("anyOf", "oneOf") and val:
            for sub in val:
                if isinstance(sub, dict) and sub.get("type") != "null":
                    return _pick_enum(sub)
        if key == "allOf" and val:
            for sub in val:
                got = _pick_enum(sub)
                if got is not None:
                    return got
    return None


def _sample_by_name(name: str, ctx: dict[str, Any], spec: dict[str, Any], schema: dict[str, Any], path: str) -> Any:
    enum = _pick_enum(schema)
    if enum is not None:
        return enum
    if "default" in schema:
        return schema["default"]
    typ = schema.get("type")
    if name in ("id", "item_id", "hotspot_id", "intel_id"):
        if path.startswith("/api/hotspots/") or path.startswith("/api/favorites/") or path.startswith("/api/tags/by-hotspot/") or path.startswith("/api/interest/reactions/"):
            return ctx["hotspot_id"]
        if path.startswith("/api/intel/"):
            return ctx["intel_id"]
        if path.startswith("/api/v1/knowledge") and not path.startswith("/api/knowledge/"):
            return ctx["knowledge_id"]
        if path.startswith("/api/kl/"):
            return ctx["wiki_stem"]
        if path.startswith("/api/knowledge/"):
            return ctx["wiki_stem"]
        if path.startswith("/api/extract/knowledge/"):
            return ctx["wiki_stem"]
        return ctx["hotspot_id"]
    if name == "case_id":
        return ctx["case_id"]
    if name == "action_id":
        if path.startswith("/api/kl/planning-actions/"):
            return 1
        return ctx["action_id"]
    if name == "run_id":
        return ctx["run_id"]
    if name == "judgment_id":
        return ctx["judgment_id"]
    if name == "knowledge_id":
        return ctx["knowledge_id"]
    if name == "advice_id":
        return ctx["advice_id"]
    if name == "profile_id":
        return ctx["profile_id"]
    if name == "artifact_id":
        return ctx["artifact_id"]
    if name == "suppress_id":
        return ctx["suppress_id"]
    if name == "candidate_id":
        return ctx["candidate_id"]
    if name == "event_type_id" or name == "event_type":
        return ctx["event_type_id"]
    if name == "technique_id":
        return ctx["technique_id"]
    if name in ("slug", "concept_slug", "concept"):
        return ctx["concept_slug"]
    if name == "security_entity":
        return ctx["security_entity"]
    if name == "entity_type":
        if path.startswith("/api/deep-read/"):
            return ctx["deep_read_type"]
        if path.startswith("/api/reviews/"):
            return ctx["review_type"]
        return "hotspot"
    if name == "entity_id":
        if path.startswith("/api/security/entities/"):
            return ctx["security_entity"]
        if path.startswith("/api/deep-read/") and ctx["deep_read_type"] == "hotspot":
            return ctx["deep_read_id"] or ctx["hotspot_id"]
        if path.startswith("/api/reviews/"):
            return ctx["review_id"] or ctx["hotspot_id"]
        return ctx["hotspot_id"]
    if name == "hotspot_id":
        return ctx["hotspot_id"]
    if name == "rule_id":
        return ctx["rule_id_info"] if path.startswith("/api/info-filter/") else ctx["rule_id_quality"]
    if name == "tag_id":
        return ctx["tag_id"]
    if name == "annotation_id":
        return ctx["annotation_id"]
    if name == "digest_id":
        return "latest"
    if name == "brief_id":
        return ctx["brief_id"]
    if name == "proposal_id":
        return ctx["proposal_id"]
    if name == "alert_id":
        return ctx["alert_id"]
    if name == "trace_id":
        return ctx["trace_id"]
    if name == "provider":
        return ctx["provider"]
    if name == "source_id":
        return ctx["crawler_source_id"]
    if name == "sid":
        if "/custom/" in path:
            return ctx["custom_source_id"]
        return ctx["crawler_source_id"]
    if name == "source":
        return ctx["source_name"]
    if name == "source_name":
        return ctx["source_name"]
    if name == "category":
        return ctx["source_category"] if path.startswith("/api/sources/health/") else ctx["category"]
    if name == "name":
        return ctx["gate_name"]
    if name == "tool_name":
        return ctx["mcp_tool"]
    if name == "week":
        return ctx["week"]
    if name == "batch_no":
        return 1
    if name == "task_id" or name == "entry_id" or name == "draft_id":
        return 1
    if name == "session_id":
        return "audit-no-session"
    if name == "metric_id":
        return ctx["metric_id"]
    if name == "platform":
        return ctx["platform"]
    if name == "path":
        return ctx["wiki_rel"]
    if name == "q" or name == "keyword" or name == "query":
        return "安全"
    if name == "title" or name == "text" or name == "term":
        return "安全审计样本"
    if name in ("days", "limit", "window_days"):
        return 5
    if name in ("offset", "page"):
        return 0
    if name == "page_size":
        return 5
    if name == "dry_run":
        return True
    if name == "force":
        return False
    if name == "week_start":
        return "2026-12-14"
    if name == "ref":
        return f"hotspot:{ctx['hotspot_id']}"
    if name == "ref_type":
        return "hotspot"
    if name == "intel_domain":
        return "vulnerability"
    if name == "status":
        return None
    if typ == "integer":
        return 1
    if typ == "number":
        return 0.5
    if typ == "boolean":
        return False
    if typ == "array":
        return []
    return "audit"


def _gen_value(name: str, schema: dict[str, Any], spec: dict[str, Any], ctx: dict[str, Any], path: str, depth: int = 0) -> Any:
    schema = _schema_resolve(spec, schema)
    if not schema:
        return "audit"
    for key in ("anyOf", "oneOf"):
        subs = [s for s in schema.get(key, []) if isinstance(s, dict) and s.get("type") != "null"]
        if subs:
            return _gen_value(name, subs[0], spec, ctx, path, depth)
    if "allOf" in schema:
        merged: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
        for sub in schema["allOf"]:
            r = _schema_resolve(spec, sub)
            merged["properties"].update(r.get("properties", {}))
            merged["required"] += r.get("required", [])
        return _gen_value(name, merged, spec, ctx, path, depth)
    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    if "default" in schema:
        return schema["default"]
    typ = schema.get("type")
    if typ == "object" or "properties" in schema:
        out: dict[str, Any] = {}
        props = schema.get("properties", {})
        required = schema.get("required", [])
        for prop in required:
            out[prop] = _gen_value(prop, props.get(prop, {}), spec, ctx, path, depth + 1)
        return out
    if typ == "array":
        items = schema.get("items", {})
        if schema.get("minItems", 0) > 0:
            return [_gen_value(name, items, spec, ctx, path, depth + 1)]
        return []
    if typ == "integer":
        if name in ("expected_revision", "revision"):
            return 1
        if name in ("grade",):
            return 4
        if name in ("confidence",):
            return 0.5
        if name in ("minutes",):
            return 30
        return 1
    if typ == "number":
        return 0.5
    if typ == "boolean":
        return False
    if typ == "string":
        fmt = schema.get("format")
        if fmt == "date-time":
            return ctx["iso_now"]
        if fmt == "date":
            return "2026-12-22"
        return _sample_by_name(name, ctx, spec, schema, path)
    return _sample_by_name(name, ctx, spec, schema, path)


# 少量 inline dict body 的可执行样本（仍保留自动生成作为兜底）。
SPECIAL_BODIES: dict[tuple[str, str], Any] = {
    ("POST", "/api/intel/items"): {
        "intel_domain": "vulnerability", "item_type": "vulnerability",
        "anchor_hotspot_id": None,
        "payload": {"title": "E2E 审计样本", "summary": "仅临时库使用"},
    },
    ("POST", "/api/intel/items/batch"): {"action": "confirm", "ids": []},
    ("PATCH", "/api/intel/items/{item_id}"): {"payload": {"summary": "E2E 审计样本"}},
    ("POST", "/api/intel/items/{item_id}/reject"): {"reason": "E2E 审计"},
    ("POST", "/api/v1/advice/generate"): {"intel_id": None, "force": False},
    ("POST", "/api/v1/advice/generate-batch"): {"limit": 1},
    ("POST", "/api/v1/advice/{advice_id}/flow/advance"): {"step": "adopt"},
    ("POST", "/api/v1/knowledge/intake/generate"): {"intel_id": None},
    ("POST", "/api/v1/knowledge/intake/generate-batch"): {"limit": 1},
    ("POST", "/api/v1/workflow/briefs/backfill"): {"periods": 1},
    ("POST", "/api/v1/workflow/briefs/generate"): {"period_no": 1},
    ("POST", "/api/v1/nav/events"): {"events": [{"event": "card_click", "path": "/work"}]},
    ("POST", "/api/attention/events"): {
        "item_id": None, "event_type": "view", "detail_json": "{}",
    },
    ("POST", "/api/content/calendar"): {},
    ("PATCH", "/api/content/calendar/{entry_id}"): {},
    ("POST", "/api/content/drafts"): {},
    ("PATCH", "/api/content/drafts/{draft_id}"): {},
    ("POST", "/api/knowledge/compile"): {"item_ids": []},
    ("POST", "/api/knowledge/import-from-history"): {"item_ids": []},
    ("PATCH", "/api/knowledge/items/{item_id}"): {"title": "E2E 审计样本"},
    ("POST", "/api/knowledge/plans"): {"week": "2026-W51", "items": []},
    ("POST", "/api/knowledge/plans/generate"): {"week": "2026-W51"},
    ("PATCH", "/api/knowledge/plans/{week}"): {"items": []},
    ("PATCH", "/api/knowledge/progress/{concept_slug}"): {"mastery": 1},
    ("POST", "/api/knowledge/summaries/weekly"): {},
    ("POST", "/api/knowledge/tasks"): {"title": "E2E 审计样本"},
    ("POST", "/api/org-profiles"): {"name": "E2E 审计画像", "industry": "audit"},
    ("PATCH", "/api/org-profiles/{profile_id}"): {"name": "E2E 审计画像"},
    ("POST", "/api/security/enrich"): {},
    ("POST", "/api/intel-gate/run"): {},
    ("POST", "/api/knowledge/bookmarks/import"): {"html": "<html></html>"},
    ("POST", "/api/knowledge/sync"): {"source": "all"},
    ("POST", "/api/kl/import/bookmarks"): {"html": "<html></html>"},
    ("POST", "/api/kl/import/url"): {"url": "https://example.invalid/audit"},
    ("POST", "/api/kl/pipeline/advance"): {"item_id": None},
    ("POST", "/api/kl/pipeline/retry"): {},
    ("PUT", "/api/kl/items/{item_id}"): {"fm": {}, "body": "E2E"},
    ("POST", "/api/llm/evaluate"): {"content": "安全审计样本"},
    ("POST", "/api/llm/pool/detect"): {"platform": "agnes"},
    ("POST", "/api/llm/pool/route"): {
        "override_key": "t1_score", "provider": "agnes", "model": "agnes-3.0-flash",
    },
    ("PUT", "/api/observability/channels"): {"channels": []},
    ("POST", "/api/observability/channels/test"): {"channel": "audit"},
    ("PUT", "/api/observability/sampling"): {"rate": 0.01},
    ("PUT", "/api/observability/thresholds"): {"thresholds": {}},
    ("PUT", "/api/proxy/settings"): {"mode": "off"},
    ("POST", "/api/sources/custom"): {"url": "https://example.invalid/audit", "name": "audit"},
    ("PATCH", "/api/sources/system/{sid}"): {"enabled": True},
    ("POST", "/api/tags"): {"id": "audit-tag", "label": "E2E", "type": "topic"},
    ("PUT", "/api/quality/rules"): {"rules": []},
    ("POST", "/api/quality/custom-rules/dry-run"): {"limit": 1},
    ("POST", "/api/settings/llm-provider"): {"provider": "agnes"},
    ("POST", "/api/settings/scenario-model"): {"scenario": "t1_score", "model": "agnes-3.0-flash"},
    ("POST", "/api/settings/refresh-interval"): {"minutes": 30},
    ("PUT", "/api/settings/mcp/enabled"): {"enabled": True},
    ("PUT", "/api/settings/mcp/tools/{tool_name}/enabled"): {"enabled": True},
    ("PUT", "/api/settings/feature-gates/{name}"): {"enabled": True},
    ("PATCH", "/api/settings/interests"): {"domains": []},
    ("PATCH", "/api/settings/content-preferences"): {"categories": [], "sources": []},
    ("PATCH", "/api/settings/auto-intake"): {"enabled": False},
    ("POST", "/api/reviews/{entity_type}/{entity_id}/grade"): {"grade": 4},
    ("PATCH", "/api/reviews/{entity_type}/{entity_id}"): {"suspended": False},
    ("POST", "/api/v1/runs/{run_id}/plan"): {"plan": {}, "submitted_by": "audit"},
    ("POST", "/api/v1/runs/{run_id}/plan/generate"): {"action_id": None, "submitted_by": "audit"},
    ("POST", "/api/v1/runs/{run_id}/finish"): {"outcome": "failed", "error": "audit"},
    ("POST", "/api/v1/actions/{action_id}/finish"): {"expected_revision": 1, "succeeded": False, "reason": "audit"},
    ("POST", "/api/v1/actions/{action_id}/start"): {
        "expected_revision": 1, "idempotency_key": "audit-e2e", "protocol": "argv",
        "trigger_source": "user",
    },
    ("POST", "/api/v1/artifacts"): {
        "run_id": None, "kind": "report", "title": "E2E 审计产物", "content": "audit",
    },
    ("POST", "/api/wiki/search"): {"q": "安全", "limit": 5},
    ("POST", "/api/wiki/write"): {"item_id": "audit-e2e", "title": "E2E 审计", "content": "audit"},
    ("POST", "/api/agent-engine/sessions"): {"role": "analyst"},
    ("POST", "/api/agent-engine/sessions/{session_id}/prompt"): {"text": "ping"},
    ("POST", "/api/agent-engine/v1/chat/completions"): {
        "model": "hotspot-chat", "messages": [{"role": "user", "content": "ping"}],
    },
    ("POST", "/api/agents/run"): {"task_type": "audit", "input": "ping"},
    ("POST", "/api/extract/preview"): {"text": "安全审计样本", "title": "E2E"},
    ("POST", "/api/favorites"): {
        "hotspot_id": None, "category": "ai", "title": "E2E", "source": "audit",
        "url": "https://example.invalid/audit",
    },
    ("POST", "/api/history/archive"): {"item_ids": []},
    ("POST", "/api/info-filter/preview"): {"category": "ai", "source_name": "audit"},
    ("POST", "/api/info-filter/rules"): {
        "rule_type": "keyword", "match_kind": "contains", "match_value": "audit-e2e", "enabled": False,
    },
    ("POST", "/api/interest/reset"): {"actor": "audit"},
    ("POST", "/api/interest/signals"): {"item_id": None, "signal_type": "view"},
    ("POST", "/api/knowledge/cubox/import-cards"): {"cards": []},
    ("POST", "/api/knowledge/cubox/import-dir"): {"path": "audit-nonexistent"},
    ("POST", "/api/proposals/copilot-draft"): {"kind": "judgment"},
    ("POST", "/api/proposals/draft-judgment"): {"case_id": None},
    ("POST", "/api/proposals/failed"): {"source": "agent", "kind": "judgment_draft", "error": "audit"},
    ("POST", "/api/license/activate"): {"license": "audit-invalid"},
    ("POST", "/api/event-technique/candidates"): {
        "event_type_id": None, "technique_id": None, "stage": "pre",
        "confidence": 0.5, "evidence_quote": "audit", "source_report_id": "audit",
    },
    ("POST", "/api/kl/planning-actions/{action_id}/status"): {"status": "done"},
    ("POST", "/api/v1/advice/{advice_id}/dismiss"): {"reason": "audit"},
    ("POST", "/api/v1/knowledge/{knowledge_id}/adopt"): {
        "case_id": None, "decision": "adopted", "decided_by": "audit",
    },
    ("POST", "/api/v1/knowledge/{knowledge_id}/outcome"): {
        "case_id": None, "outcome": "success", "outcome_note": "audit",
    },
    ("POST", "/api/v1/knowledge/{knowledge_id}/deprecate"): {
        "expected_revision": 1, "reason": "audit",
    },
    ("POST", "/api/v1/knowledge/{knowledge_id}/retract"): {
        "expected_revision": 1, "reason": "audit",
    },
}


def _build_request(method: str, path: str, op: dict[str, Any], spec: dict[str, Any], ctx: dict[str, Any]) -> tuple[str, Any, Any]:
    path_params = [p for p in op.get("parameters", []) if p.get("in") == "path"]
    query_params = [p for p in op.get("parameters", []) if p.get("in") == "query"]
    filled_path = path
    for p in path_params:
        name = p["name"]
        val = _sample_by_name(name, ctx, spec, p.get("schema", {}), path)
        if val is None:
            val = "audit"
        filled_path = filled_path.replace("{" + name + "}", urllib.parse.quote(str(val), safe=""))
    qs: list[tuple[str, str]] = []
    for p in query_params:
        if not p.get("required"):
            continue
        name = p["name"]
        val = _sample_by_name(name, ctx, spec, p.get("schema", {}), path)
        if val is None:
            continue
        if isinstance(val, list):
            for v in val:
                qs.append((name, str(v).lower() if isinstance(v, bool) else str(v)))
        else:
            qs.append((name, str(val).lower() if isinstance(val, bool) else str(val)))
    url = filled_path + ("?" + urllib.parse.urlencode(qs) if qs else "")

    body: Any = None
    rb = op.get("requestBody", {}).get("content", {})
    if rb:
        ctype, c = next(iter(rb.items()))
        schema = c.get("schema", {})
        if (method, path) in SPECIAL_BODIES:
            body = SPECIAL_BODIES[(method, path)]
        elif schema.get("type") == "object" and "properties" in schema:
            body = _gen_value("body", schema, spec, ctx, path)
        elif "$ref" in schema:
            body = _gen_value("body", schema, spec, ctx, path)
        elif schema.get("type") == "object":
            body = {}
        else:
            body = _gen_value("body", schema, spec, ctx, path)
        # 关键外键的占位替换
        if isinstance(body, dict):
            for key in ("case_id", "run_id", "action_id", "judgment_id", "knowledge_id",
                        "hotspot_id", "intel_id", "profile_id", "advice_id", "event_type_id",
                        "technique_id", "anchor_hotspot_id"):
                if key in body and body[key] is None:
                    body[key] = _sample_by_name(key, ctx, spec, {}, path)
        if ctype and "form" in ctype and isinstance(body, dict):
            return filled_path, body, "form"
    return url, body, "json"


def _summarize_response(text: str, limit: int = 240) -> str:
    s = " ".join(text.split())
    if len(s) > limit:
        s = s[:limit] + "…"
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs/audit/api_e2e_results_2026-12-22.json"))
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--keep-temp", action="store_true")
    ap.add_argument("--max-ops", type=int, default=0, help="0=all；调试可设小值")
    args = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="hotspot-e2e-20261222-"))
    print(f"[tmp] {tmp}", flush=True)
    # 两个写接口会直接落仓库配置（不是 temp）：feature-gates -> TOML，proxy -> JSON。
    # 审计结束后恢复原字节，保证复跑不污染工作树。
    config_snapshots: dict[Path, bytes | None] = {}
    for cfg_path in (
        ROOT / "backend" / "config" / "feature_gates.toml",
        ROOT / "backend" / "config" / "feature_gates.toml.bak",
        ROOT / "backend" / "proxy_config.json",
    ):
        config_snapshots[cfg_path] = cfg_path.read_bytes() if cfg_path.exists() else None
    proc: subprocess.Popen | None = None
    try:
        paths = _prepare_workspace(tmp)
        port = _free_port()
        log_path = tmp / "server.log"
        env = _server_env(tmp, paths)
        print(f"[start] port={port} db={paths['db']}", flush=True)
        with log_path.open("w", encoding="utf-8") as logf:
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
                 "--port", str(port), "--log-level", "warning"],
                cwd=str(tmp), env=env, stdout=logf, stderr=subprocess.STDOUT,
            )
        _wait_health(port, proc, log_path)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/openapi.json", timeout=10) as r:
            spec = json.loads(r.read().decode("utf-8"))
        ops: list[tuple[str, str, dict[str, Any]]] = []
        for path, item in sorted(spec["paths"].items()):
            for method, op in item.items():
                if method.lower() in ("get", "post", "put", "patch", "delete"):
                    ops.append((method.upper(), path, op))
        if args.max_ops:
            ops = ops[: args.max_ops]
        # GET 先跑，避免写接口先改变读取面的状态；同 method 内按 path 排序。
        order = {"GET": 0, "POST": 1, "PUT": 2, "PATCH": 3, "DELETE": 4}
        ops.sort(key=lambda x: (order.get(x[0], 9), x[1]))
        conn = sqlite3.connect(str(paths["db"]))
        try:
            ctx = _build_samples(conn)
        finally:
            conn.close()
        results: list[dict[str, Any]] = []
        for idx, (method, path, op) in enumerate(ops, 1):
            url_path, body, kind = _build_request(method, path, op, spec, ctx)
            if path == "/api/events":
                status, ms, snippet, err = _sse_probe(port, url_path, args.timeout)
                kind = "sse"
            else:
                status, ms, raw, err = _http_json(
                    method, f"http://127.0.0.1:{port}{url_path}", body, args.timeout
                )
                snippet = _summarize_response(raw)
            rec = {
                "index": idx, "method": method, "path": path,
                "request_path": url_path,
                "kind": kind,
                "status": status, "elapsed_ms": round(ms, 1),
                "error": err, "response": snippet,
            }
            results.append(rec)
            print(f"[{idx:03d}/{len(ops)}] {method:6} {path:64} -> {status} {ms:.0f}ms"
                  + (f" ERR={err[:60]}" if err else ""), flush=True)
            if proc.poll() is not None:
                print("[warn] server exited during sweep", flush=True)
                break
        summary: dict[str, Any] = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "base_url": f"http://127.0.0.1:{port}",
            "temp_dir": str(tmp),
            "openapi_paths": len(spec["paths"]),
            "openapi_operations": len(ops),
            "executed": len(results),
            "by_status": {},
            "by_method": {},
            "errors": [],
            "five_xx": [],
            "timeouts": [],
        }
        for r in results:
            key = str(r["status"]) if r["status"] is not None else "timeout"
            summary["by_status"][key] = summary["by_status"].get(key, 0) + 1
            summary["by_method"][r["method"]] = summary["by_method"].get(r["method"], 0) + 1
            if r["status"] is not None and r["status"] >= 500:
                summary["five_xx"].append(r)
            if r["status"] is None:
                summary["timeouts"].append(r)
            if r["error"]:
                summary["errors"].append(r)
        out = {"summary": summary, "results": results}
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n[summary]")
        print(json.dumps(summary, ensure_ascii=False, indent=2)[:8000])
        print(f"[out] {out_path}")
        return 0
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        if not args.keep_temp:
            shutil.rmtree(tmp, ignore_errors=True)
        for cfg_path, original in config_snapshots.items():
            if original is None:
                if cfg_path.exists():
                    cfg_path.unlink()
            else:
                cfg_path.write_bytes(original)


if __name__ == "__main__":
    raise SystemExit(main())
