"""test_agent_engine.py — v0.8.10 P0-b B2 引擎基座测试 (config / supervisor / client / API / 网关)。

原则: 零触网、零 spawn —— client 走 ``httpx.MockTransport``, supervisor 用 fake ``_proc``,
API 用 stub client, 网关 monkeypatch ``llm_service.chat``。
"""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.agent_engine import client as client_mod
from backend.agent_engine import supervisor
from backend.agent_engine.client import AgentEngineClient, EngineClientError
from backend.agent_engine.config import DEFAULT_PORT, load_config

TOKEN_ENV = "AGENT_ENGINE_TOKEN"


# ---------------------------------------------------------------------- config
class TestConfig:
    def test_defaults(self, monkeypatch):
        monkeypatch.delenv(TOKEN_ENV, raising=False)
        cfg = load_config()
        assert cfg.port == DEFAULT_PORT
        assert cfg.token_configured is False
        assert cfg.base_url == f"http://127.0.0.1:{DEFAULT_PORT}"
        assert cfg.sessions_dir.name == "agent-sessions"

    def test_invalid_port_rejected(self):
        with pytest.raises(ValueError):
            load_config({"AGENT_ENGINE_PORT": "abc"})

    def test_sessions_dir_env_honored(self):
        """N1: 自定义 sessions 目录必须被读取 (env → cfg), 否则重定向形同虚设。"""
        cfg = load_config({"AGENT_ENGINE_SESSIONS_DIR": "/tmp/b3-custom-sessions"})
        assert str(cfg.sessions_dir) == "/tmp/b3-custom-sessions"

    def test_agent_dir_and_gateway_defaults(self):
        """B4 GW-1: 默认 agentDir 与网关地址必须指向本机出站网关 (D1=a)。"""
        from backend.agent_engine.config import DEFAULT_GATEWAY_URL

        cfg = load_config({})
        assert cfg.agent_dir.parts[-2:] == ("agent-engine", "agent")
        assert cfg.gateway_url == DEFAULT_GATEWAY_URL
        assert cfg.gateway_url.endswith("/api/agent-engine/v1")

    def test_agent_dir_env_honored(self):
        cfg = load_config({"AGENT_ENGINE_AGENT_DIR": "/tmp/b4-agent",
                           "AGENT_ENGINE_GATEWAY_URL": "http://127.0.0.1:9000/gw"})
        assert str(cfg.agent_dir) == "/tmp/b4-agent"
        assert cfg.gateway_url == "http://127.0.0.1:9000/gw"

    def test_supervisor_env_injects_sessions_dir_to_child(self, tmp_path, monkeypatch):
        """env → cfg → supervisor._env 注入子进程, 三级链路必须一致 (N1 端到端前提)。"""
        from backend.agent_engine import supervisor as sup

        custom = str(tmp_path / "sessions")
        monkeypatch.setenv("AGENT_ENGINE_SESSIONS_DIR", custom)
        cfg = load_config()
        assert str(cfg.sessions_dir) == custom
        env = sup._env(cfg)
        assert env["AGENT_ENGINE_SESSIONS_DIR"] == custom


# -------------------------------------------------------------------- agentDir
class TestAgentDir:
    def _cfg(self, tmp_path: Path):
        return dataclasses.replace(load_config({TOKEN_ENV: "t"}), agent_dir=tmp_path / "agent")

    def test_models_json_points_to_gateway(self, tmp_path):
        """models.json 必须把 provider 指到出站网关, 而不是任何真实 provider。"""
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = self._cfg(tmp_path)
        ensure_agent_dir(cfg)
        data = json.loads((cfg.agent_dir / "models.json").read_text(encoding="utf-8"))
        provider = data["providers"]["hotspot"]
        assert provider["baseUrl"] == cfg.gateway_url
        assert provider["api"] == "openai-completions"
        assert [m["id"] for m in provider["models"]] == ["hotspot-chat"]

    def test_settings_locks_default_model(self, tmp_path):
        """pi 的模型解析: settings 命中优先, 否则回退首个可用模型 —— 必须锁定。"""
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = self._cfg(tmp_path)
        ensure_agent_dir(cfg)
        settings = json.loads((cfg.agent_dir / "settings.json").read_text(encoding="utf-8"))
        assert settings == {"defaultProvider": "hotspot", "defaultModel": "hotspot-chat"}

    def test_no_secret_persisted(self, tmp_path):
        """token 只经 env 传给引擎, 不得出现在 agentDir 产物里。"""
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = dataclasses.replace(
            load_config({TOKEN_ENV: "super-secret-token"}), agent_dir=tmp_path / "agent"
        )
        ensure_agent_dir(cfg)
        for p in cfg.agent_dir.iterdir():
            assert "super-secret-token" not in p.read_text(encoding="utf-8")

    def test_idempotent(self, tmp_path):
        """重复启动不应重写文件 (mtime churn)。"""
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = self._cfg(tmp_path)
        ensure_agent_dir(cfg)
        target = cfg.agent_dir / "models.json"
        before = target.stat().st_mtime_ns
        ensure_agent_dir(cfg)
        assert target.stat().st_mtime_ns == before


# ------------------------------------------------------------------ supervisor
class _FakeProc:
    """替代 ProcessSupervisor: 记录调用, 不 spawn。"""

    def __init__(self):
        self.started: list[tuple[str, list[str]]] = []
        self.snap = {
            "name": "agent_engine", "running": True, "pid": 4242, "uptime_s": 1.0,
            "restarts": 0, "stop_requested": False, "last_error": None,
            "command": [], "started_at": 0.0, "log_tail": "",
        }

    def status(self, name):
        return dict(self.snap)

    def poll(self, name, *, command, cwd, env):
        return dict(self.snap)

    def start(self, name, command, *, cwd=None, env=None):
        self.started.append((name, list(command)))
        return dict(self.snap)

    def stop(self, name, *, timeout=10.0):
        return {**self.snap, "running": False}


@pytest.fixture
def fake_proc(monkeypatch):
    proc = _FakeProc()
    monkeypatch.setattr(supervisor, "_proc", proc)
    return proc


def _cfg(tmp_path: Path, token: str = "t") -> object:
    return dataclasses.replace(
        load_config({TOKEN_ENV: token}),
        entry=tmp_path / "main.js",
        agent_dir=tmp_path / "agent",
    )


class TestSupervisor:
    def test_start_refuses_without_token(self, monkeypatch, fake_proc):
        monkeypatch.delenv(TOKEN_ENV, raising=False)
        snap = supervisor.start()
        assert snap["running"] is False and snap["ok"] is False
        assert "AGENT_ENGINE_TOKEN" in snap["last_error"]
        assert fake_proc.started == []  # 未 spawn

    def test_start_refuses_when_entry_missing(self, monkeypatch, tmp_path, fake_proc):
        monkeypatch.setattr(supervisor, "load_config", lambda: _cfg(tmp_path))
        snap = supervisor.start()
        assert snap["running"] is False
        assert "引擎产物缺失" in snap["last_error"]

    def test_start_spawns_node_when_preconditions_met(self, monkeypatch, tmp_path, fake_proc):
        entry = tmp_path / "main.js"
        entry.write_text("// stub", encoding="utf-8")
        monkeypatch.setattr(supervisor, "load_config", lambda: _cfg(tmp_path))
        snap = supervisor.start()
        assert snap["running"] is True and snap["ok"] is True
        assert fake_proc.started == [("agent_engine", ["node", str(entry)])]

    def test_start_materializes_agent_dir_and_injects_env(self, monkeypatch, tmp_path, fake_proc):
        """B4 GW-1: spawn 前必须物化 agentDir, 否则引擎会回落到 ~/.pi/agent 直连 provider。"""
        entry = tmp_path / "main.js"
        entry.write_text("// stub", encoding="utf-8")
        cfg = _cfg(tmp_path)
        monkeypatch.setattr(supervisor, "load_config", lambda: cfg)
        supervisor.start()
        assert (tmp_path / "agent" / "models.json").is_file()
        assert (tmp_path / "agent" / "settings.json").is_file()
        env = supervisor._env(cfg)
        assert env["AGENT_ENGINE_AGENT_DIR"] == str(tmp_path / "agent")

    def test_start_refuses_when_agent_dir_unwritable(self, monkeypatch, tmp_path, fake_proc):
        entry = tmp_path / "main.js"
        entry.write_text("// stub", encoding="utf-8")
        blocked = tmp_path / "blocked"
        blocked.write_text("not a dir", encoding="utf-8")  # 文件占位 → mkdir 失败
        cfg = dataclasses.replace(_cfg(tmp_path), agent_dir=blocked / "agent")
        monkeypatch.setattr(supervisor, "load_config", lambda: cfg)
        snap = supervisor.start()
        assert snap["running"] is False
        assert "agentDir 物化失败" in snap["last_error"]
        assert fake_proc.started == []

    def test_start_refuses_when_argv_not_allowlisted(self, monkeypatch, tmp_path, fake_proc):
        from backend.services.command_guard import CommandNotAllowedError

        entry = tmp_path / "main.js"
        entry.write_text("// stub", encoding="utf-8")
        monkeypatch.setattr(supervisor, "load_config", lambda: _cfg(tmp_path))

        def _deny(argv):
            raise CommandNotAllowedError("命令不在白名单")

        monkeypatch.setattr(supervisor, "validate_command_argv", _deny)
        snap = supervisor.start()
        assert snap["running"] is False
        assert "白名单" in snap["last_error"]
        assert fake_proc.started == []

    def test_autostart_noop_when_gate_off(self, monkeypatch):
        monkeypatch.setattr(supervisor, "is_extension_enabled", lambda name: False)
        assert supervisor.autostart_if_enabled() is None


# ---------------------------------------------------------------------- client
def _client_with(handler) -> AgentEngineClient:
    c = AgentEngineClient(base_url="http://engine.test", token="tok")
    c._http = httpx.Client(base_url="http://engine.test", transport=httpx.MockTransport(handler))
    return c


class TestEngineClient:
    def test_health_ok(self):
        c = _client_with(lambda req: httpx.Response(200, json={"status": "ok"}))
        assert c.health_check()["status"] == "ok"
        c.close()

    def test_error_detail_passthrough(self):
        c = _client_with(
            lambda req: httpx.Response(409, json={"detail": {"message": "会话运行中"}})
        )
        with pytest.raises(EngineClientError) as exc:
            c.delete_session("s1")
        assert exc.value.status_code == 409
        assert "会话运行中" in str(exc.value)
        c.close()

    def test_delete_204_returns_none(self):
        c = _client_with(lambda req: httpx.Response(204))
        assert c.delete_session("s1") is None
        c.close()

    def test_network_error_has_no_status_code(self):
        def _boom(req):
            raise httpx.ConnectError("refused")

        c = _client_with(_boom)
        with pytest.raises(EngineClientError) as exc:
            c.health_check()
        assert exc.value.status_code is None
        assert "引擎不可达" in str(exc.value)
        c.close()


# ------------------------------------------------------------------------- api
_ENGINE_SNAP = {
    "name": "agent_engine", "running": True, "pid": 11, "ok": True,
    "token_configured": True, "base_url": "http://127.0.0.1:3211",
    "entry_exists": True, "last_error": None,
}


class _StubClient:
    """替代 AgentEngineClient: 记录调用并按需返回/抛错。"""

    def __init__(self, *, result=None, error: EngineClientError | None = None):
        self.result = result
        self.error = error
        self.calls: list[tuple] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def _respond(self, name, *args):
        self.calls.append((name, *args))
        if self.error:
            raise self.error
        return self.result

    def health_check(self):
        return self._respond("health_check")

    def list_sessions(self):
        return self._respond("list_sessions")

    def create_session(self, role):
        return self._respond("create_session", role)

    def get_session(self, sid):
        return self._respond("get_session", sid)

    def send_prompt(self, sid, text):
        return self._respond("send_prompt", sid, text)

    def delete_session(self, sid):
        return self._respond("delete_session", sid)


def _app(monkeypatch) -> FastAPI:
    import backend.extensions as ext

    ext.reset_gates()
    monkeypatch.setattr(ext, "_load_gates", lambda: {"agent_engine": True})
    app = FastAPI()
    from backend.api import register_routers
    register_routers(app)
    return app


@pytest.fixture
def engine_app(monkeypatch, tmp_path):
    monkeypatch.setenv(TOKEN_ENV, "test-token")
    # GW-4: 审计落点必须隔离到 tmp_path, 否则测试会污染真实 data/agent-engine/
    monkeypatch.setenv("AGENT_ENGINE_AUDIT_LOG", str(tmp_path / "gateway-audit.jsonl"))
    import backend.api.agent_engine_api as api_mod
    monkeypatch.setattr(api_mod, "_audit", lambda action, snap: None)
    return _app(monkeypatch)


class TestEngineApi:
    def test_status_returns_supervisor_snapshot(self, engine_app, monkeypatch):
        monkeypatch.setattr(supervisor, "status", lambda: dict(_ENGINE_SNAP))
        with TestClient(engine_app) as c:
            body = c.get("/api/agent-engine/status").json()
        assert body["running"] is True and body["token_configured"] is True

    def test_start_conflict_when_refused(self, engine_app, monkeypatch):
        refused = {**_ENGINE_SNAP, "running": False, "ok": False, "last_error": "token 未配置"}
        monkeypatch.setattr(supervisor, "start", lambda: dict(refused))
        with TestClient(engine_app) as c:
            r = c.post("/api/agent-engine/start")
        assert r.status_code == 409
        assert "token 未配置" in r.json()["detail"]["message"]

    def test_start_ok(self, engine_app, monkeypatch):
        monkeypatch.setattr(supervisor, "start", lambda: dict(_ENGINE_SNAP))
        with TestClient(engine_app) as c:
            assert c.post("/api/agent-engine/start").status_code == 200

    def test_stop_calls_supervisor(self, engine_app, monkeypatch):
        calls = {}

        def _stop(timeout=5.0):
            calls["t"] = timeout
            return {**_ENGINE_SNAP, "running": False}

        monkeypatch.setattr(supervisor, "stop", _stop)
        with TestClient(engine_app) as c:
            assert c.post("/api/agent-engine/stop").status_code == 200
        assert calls["t"] == 5.0

    def test_sessions_requires_token(self, engine_app, monkeypatch):
        monkeypatch.delenv(TOKEN_ENV, raising=False)
        with TestClient(engine_app) as c:
            r = c.get("/api/agent-engine/sessions")
        assert r.status_code == 503
        assert "AGENT_ENGINE_TOKEN" in r.json()["detail"]["message"]

    def test_create_session_passthrough(self, engine_app, monkeypatch):
        # B3: 引擎响应新增 sessionFile (flush 后透传), API 层原样透传不裁剪
        stub = _StubClient(result={
            "id": "s1", "role": "sec", "status": "idle",
            "sessionFile": "/repo/data/agent-sessions/s1.jsonl",
        })
        monkeypatch.setattr(client_mod, "client_from_config", lambda cfg=None: stub)
        with TestClient(engine_app) as c:
            r = c.post("/api/agent-engine/sessions", json={"role": "sec"})
        assert r.status_code == 201
        assert r.json()["id"] == "s1"
        assert r.json()["sessionFile"] == "/repo/data/agent-sessions/s1.jsonl"
        assert stub.calls == [("create_session", "sec")]

    def test_delete_running_conflict_409(self, engine_app, monkeypatch):
        stub = _StubClient(error=EngineClientError("会话运行中", status_code=409))
        monkeypatch.setattr(client_mod, "client_from_config", lambda cfg=None: stub)
        with TestClient(engine_app) as c:
            r = c.delete("/api/agent-engine/sessions/s1")
        assert r.status_code == 409

    def test_network_error_maps_502(self, engine_app, monkeypatch):
        stub = _StubClient(error=EngineClientError("引擎不可达"))
        monkeypatch.setattr(client_mod, "client_from_config", lambda cfg=None: stub)
        with TestClient(engine_app) as c:
            assert c.get("/api/agent-engine/sessions").status_code == 502

    def test_delete_204(self, engine_app, monkeypatch):
        stub = _StubClient(result=None)
        monkeypatch.setattr(client_mod, "client_from_config", lambda cfg=None: stub)
        with TestClient(engine_app) as c:
            assert c.delete("/api/agent-engine/sessions/s1").status_code == 204

    def test_prompt_202(self, engine_app, monkeypatch):
        stub = _StubClient(result={"status": "running"})
        monkeypatch.setattr(client_mod, "client_from_config", lambda cfg=None: stub)
        with TestClient(engine_app) as c:
            r = c.post("/api/agent-engine/sessions/s1/prompt", json={"text": "hi"})
        assert r.status_code == 202
        assert stub.calls == [("send_prompt", "s1", "hi")]


# --------------------------------------------------------------------- gateway
class TestGateway:
    def test_success_shape_and_model_echo(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return "分析完成"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"model": "sonnet", "messages": [{"role": "user", "content": "hi"}]},
            )
        assert r.status_code == 200
        body = r.json()
        assert body["model"] == "sonnet"
        assert body["object"] == "chat.completion"
        assert body["choices"][0]["message"]["content"] == "分析完成"

    def test_default_model_when_absent(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service
        from backend.version import APP_VERSION

        async def _chat(messages, **kwargs):
            return "ok"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            body = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            ).json()
        assert body["model"] == f"hotspot-{APP_VERSION}"

    def test_timeout_maps_504(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return json.dumps({"status_code": "timeout", "error": "请求超时"})

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            )
        assert r.status_code == 504

    def test_error_maps_503(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return json.dumps({"status_code": "error", "error": "网关失败"})

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            )
        assert r.status_code == 503

    def test_empty_text_fails_closed(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return ""

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            assert c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            ).status_code == 503

    def test_json_answer_passthrough(self, engine_app, monkeypatch):
        """普通回答恰为 JSON 对象 (无 status_code/error) 时不得误判为失败。"""
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return '{"summary": "正常回答"}'

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            )
        assert r.status_code == 200
        assert r.json()["choices"][0]["message"]["content"] == '{"summary": "正常回答"}'

    def test_empty_messages_422(self, engine_app):
        with TestClient(engine_app) as c:
            assert c.post(
                "/api/agent-engine/v1/chat/completions", json={"messages": []}
            ).status_code == 422

    def test_temperature_out_of_range_422(self, engine_app):
        with TestClient(engine_app) as c:
            assert c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "temperature": 3},
            ).status_code == 422

    def test_stream_returns_openai_chunks(self, engine_app, monkeypatch):
        """GW-1: pi-ai 强制 stream=true, 缺 SSE 则引擎接线必然失败。"""
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return "分析完成"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "hi"}],
                    "stream": True,
                    "stream_options": {"include_usage": True},
                },
            )
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        lines = [ln for ln in r.text.split("\n") if ln.startswith("data: ")]
        assert lines[-1] == "data: [DONE]"
        chunks = [json.loads(ln[6:]) for ln in lines[:-1]]
        assert [c["object"] for c in chunks] == ["chat.completion.chunk"] * 3
        assert len({c["id"] for c in chunks}) == 1  # 同一 completion id
        assert chunks[0]["choices"][0]["delta"]["role"] == "assistant"
        assert chunks[1]["choices"][0]["delta"]["content"] == "分析完成"
        # pi-ai 的流解析器在缺 finish_reason 时直接抛错
        assert chunks[2]["choices"][0]["finish_reason"] == "stop"

    def test_stream_failure_still_fails_closed(self, engine_app, monkeypatch):
        """stream=true 也要在开流前抛 503, 不能回退成"合法空答复"。"""
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return json.dumps({"status_code": "error", "error": "网关失败"})

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "stream": True},
            )
        assert r.status_code == 503

    def test_max_completion_tokens_forwarded(self, engine_app, monkeypatch):
        """pi 发的是 max_completion_tokens; 不映射就等于丢掉模型侧预算。"""
        from backend.services.ai_hub import llm_service

        seen: dict = {}

        async def _chat(messages, **kwargs):
            seen.update(kwargs)
            return "ok"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            c.post(
                "/api/agent-engine/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "hi"}],
                    "max_completion_tokens": 64,
                },
            )
        assert seen["max_tokens"] == 64


# ------------------------------------------------------- GW-2/3/4 出站边界
class TestOutboundRedaction:
    def test_defaults_when_rules_file_missing(self, tmp_path):
        from backend.agent_engine import outbound

        rules = outbound.load_rules(tmp_path / "absent.toml")
        assert [r.name for r in rules] == ["email", "private_ip", "internal_host", "bearer_token"]

    def test_tokenize_and_rehydrate_roundtrip(self):
        """敏感性片段必须替换后出站; 可还原类别回显还原, 凭据类永不还原。"""
        from backend.agent_engine import outbound

        msgs = [{"role": "user",
                 "content": "联系 bob@corp.internal 或 10.1.2.3, 头 Bearer abcdefghijklmnop1234"}]
        prepared = outbound.prepare(msgs, None)
        text = prepared.messages[0]["content"]
        assert "bob@" not in text and "10.1.2.3" not in text and "abcdefghijklmnop1234" not in text
        assert prepared.tlp == "AMBER"  # 未标注按 AMBER
        assert "bob@corp.internal" in prepared.mapping.values()
        assert "10.1.2.3" in prepared.mapping.values()
        assert not any("Bearer" in v for v in prepared.mapping.values())  # 凭据不建映射
        email_token = next(t for t, v in prepared.mapping.items() if v == "bob@corp.internal")
        assert outbound.rehydrate(email_token, prepared.mapping) == "bob@corp.internal"

    def test_list_content_parts_tokenized(self):
        from backend.agent_engine import outbound

        prepared = outbound.prepare(
            [{"role": "user", "content": [{"type": "text", "text": "mail a@b.com"}]}], None
        )
        part = prepared.messages[0]["content"][0]
        assert "a@b.com" not in part["text"] and "__PII_EMAIL_" in part["text"]

    def test_custom_rules_file_honored(self, tmp_path, monkeypatch):
        """GW-2 规则可配置: 替换规则文件后必须按新规则令牌化。"""
        from backend.agent_engine import outbound

        rules = tmp_path / "rules.toml"
        rules.write_text(
            '[[rules]]\nname = "badge"\npattern = \'\\bBADGE-\\d{3}\\b\'\nrehydrate = true\n',
            encoding="utf-8",
        )
        monkeypatch.setenv(outbound.RULES_ENV, str(rules))
        prepared = outbound.prepare([{"role": "user", "content": "代号 BADGE-042 的装备"}], None)
        assert "BADGE-042" not in prepared.messages[0]["content"]
        assert prepared.kinds == ("badge",)

    def test_invalid_regex_fails_closed(self, tmp_path):
        from backend.agent_engine import outbound

        bad = tmp_path / "bad.toml"
        bad.write_text('[[rules]]\nname = "x"\npattern = "("\n', encoding="utf-8")
        with pytest.raises(ValueError):
            outbound.load_rules(bad)

    def test_unknown_tlp_rejected(self):
        from backend.agent_engine import outbound

        assert outbound.normalize_tlp(None) == "AMBER"
        assert outbound.normalize_tlp(" red ") == "RED"
        with pytest.raises(ValueError):
            outbound.normalize_tlp("PURPLE")

    def test_tlp_red_blocks_outbound(self):
        from backend.agent_engine import outbound

        with pytest.raises(outbound.OutboundBlocked):
            outbound.prepare([{"role": "user", "content": "秘密"}], "red")

    def test_fingerprint_is_irreversible_hash(self):
        from backend.agent_engine import outbound

        fp = outbound.prompt_fingerprint([{"role": "user", "content": "s3cret"}])
        assert len(fp) == 64 and "s3cret" not in fp

    def test_audit_appends_redacted_line(self, tmp_path, monkeypatch):
        """GW-4: 审计只有哈希/类别/路由/用量, 不得出现 prompt 原文; 文件权限 0600。"""
        from backend.agent_engine import outbound

        target = tmp_path / "audit.jsonl"
        monkeypatch.setenv(outbound.AUDIT_ENV, str(target))
        prepared = outbound.prepare([{"role": "user", "content": "发到 bob@x.com"}], "GREEN")
        outbound.record_call(prepared, model="m", stream=False, max_tokens=10, ok=True)
        raw = target.read_text(encoding="utf-8")
        record = json.loads(raw.strip())
        assert "bob@x.com" not in raw
        assert record["prompt_sha256"] == prepared.prompt_sha256
        assert record["redaction_kinds"] == ["email"] and record["redactions"] == 1
        assert record["tlp"] == "GREEN" and record["route"] == "ai_hub.chat"
        assert record["tokens"] == {"in": None, "out": None}
        assert record["ok"] is True and record["error"] is None
        assert (target.stat().st_mode & 0o777) == 0o600


class TestGatewayOutbound:
    def test_tlp_red_rejected_without_model_call(self, engine_app, monkeypatch):
        """GW-3: RED 在网关层硬拒, 不得触达 ai_hub (fail-closed)。"""
        from backend.services.ai_hub import llm_service

        called = []

        async def _chat(messages, **kwargs):
            called.append(messages)
            return "不应发生"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "tlp": "RED"},
            )
        assert r.status_code == 403
        assert r.json()["detail"]["tlp"] == "RED"
        assert called == []

    def test_lowercase_tlp_accepted(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return "ok"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "tlp": "green"},
            )
        assert r.status_code == 200

    def test_unknown_tlp_422(self, engine_app):
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "tlp": "PURPLE"},
            )
        assert r.status_code == 422

    def test_messages_tokenized_before_upstream(self, engine_app, monkeypatch, tmp_path):
        """出站消息里不得含邮箱; 审计文件同样不得含原文。"""
        from backend.services.ai_hub import llm_service

        seen: dict = {}

        async def _chat(messages, **kwargs):
            seen["messages"] = messages
            return "ok"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "联系 bob@corp.internal"}]},
            )
        upstream = json.dumps(seen["messages"], ensure_ascii=False)
        assert "bob@corp.internal" not in upstream and "__PII_EMAIL_" in upstream
        audit_raw = (tmp_path / "gateway-audit.jsonl").read_text(encoding="utf-8")
        assert "bob@corp.internal" not in audit_raw
        assert json.loads(audit_raw.strip())["ok"] is True

    def test_response_placeholders_rehydrated(self, engine_app, monkeypatch):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            token = messages[0]["content"].split("mail ")[-1]
            return f"已记录 {token}"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            body = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "mail bob@corp.internal"}]},
            ).json()
        assert body["choices"][0]["message"]["content"] == "已记录 bob@corp.internal"

    def test_bearer_token_never_rehydrated(self, engine_app, monkeypatch):
        """凭据类占位符即使被模型回显也不得还原为原文。"""
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return messages[0]["content"]

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            body = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "头 Bearer abcdefghijklmnop1234"}]},
            ).json()
        content = body["choices"][0]["message"]["content"]
        assert "abcdefghijklmnop1234" not in content and "__PII_BEARER_TOKEN_" in content

    def test_failure_still_audited(self, engine_app, monkeypatch, tmp_path):
        from backend.services.ai_hub import llm_service

        async def _chat(messages, **kwargs):
            return json.dumps({"status_code": "error", "error": "网关失败"})

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            assert c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}]},
            ).status_code == 503
        record = json.loads((tmp_path / "gateway-audit.jsonl").read_text(encoding="utf-8").strip())
        assert record["ok"] is False and record["error"] == "error"
