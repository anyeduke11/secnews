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

    def test_supervisor_env_injects_sessions_dir_to_child(self, tmp_path, monkeypatch):
        """env → cfg → supervisor._env 注入子进程, 三级链路必须一致 (N1 端到端前提)。"""
        from backend.agent_engine import supervisor as sup

        custom = str(tmp_path / "sessions")
        monkeypatch.setenv("AGENT_ENGINE_SESSIONS_DIR", custom)
        cfg = load_config()
        assert str(cfg.sessions_dir) == custom
        env = sup._env(cfg)
        assert env["AGENT_ENGINE_SESSIONS_DIR"] == custom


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
    return dataclasses.replace(load_config({TOKEN_ENV: token}), entry=tmp_path / "main.js")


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
def engine_app(monkeypatch):
    monkeypatch.setenv(TOKEN_ENV, "test-token")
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
