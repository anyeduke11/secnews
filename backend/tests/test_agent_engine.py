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

    def test_supervisor_env_denies_tools_by_default(self, monkeypatch):
        """T3 ① fail-closed: 后端未显式授权时, 子进程必须收到 AGENT_ENGINE_TOOLS=none (无工具)。"""
        from backend.agent_engine import supervisor as sup

        monkeypatch.delenv("AGENT_ENGINE_TOOLS", raising=False)
        assert sup._env(load_config())["AGENT_ENGINE_TOOLS"] == "none"

    def test_supervisor_env_passes_explicit_tools_through(self, monkeypatch):
        """显式白名单是唯一放行路径, 不被默认值覆盖。"""
        from backend.agent_engine import supervisor as sup

        monkeypatch.setenv("AGENT_ENGINE_TOOLS", "read,grep")
        assert sup._env(load_config())["AGENT_ENGINE_TOOLS"] == "read,grep"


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

    def test_models_json_mode_is_0600(self, tmp_path):
        """models.json 含回环 apiKey — 物化文件必须 0600 (同 tools-registry 纪律)。"""
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = self._cfg(tmp_path)
        ensure_agent_dir(cfg)
        target = cfg.agent_dir / "models.json"
        assert (target.stat().st_mode & 0o777) == 0o600

    def test_stale_wide_mode_is_corrected_without_rewrite(self, tmp_path):
        """旧盘 0644 的 models.json 同内容也要纠回 0600 (幂等短路不放过权限)。"""
        import os

        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = self._cfg(tmp_path)
        ensure_agent_dir(cfg)
        target = cfg.agent_dir / "models.json"
        os.chmod(target, 0o644)
        before = target.stat().st_mtime_ns
        ensure_agent_dir(cfg)
        assert (target.stat().st_mode & 0o777) == 0o600
        assert target.stat().st_mtime_ns == before  # 内容未变, 不重写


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
        # C-7: macOS 下 spawn argv 外层套 sandbox-exec, 逻辑命令仍是 node <entry>
        argv = fake_proc.started[0][1]
        assert argv[-2:] == ["node", str(entry)]
        assert snap["sandbox"] in {"sandbox-exec", "unavailable", "disabled"}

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

    @staticmethod
    def _fake_stream(*deltas):
        async def _gen(messages, **kwargs):
            for d in deltas:
                yield {"type": "content", "text": d}

        return _gen

    def _post_stream(self, app, **extra):
        with TestClient(app) as c:
            return c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "hi"}], "stream": True, **extra},
            )

    @staticmethod
    def _frames(resp):
        lines = [ln for ln in resp.text.split("\n") if ln.startswith("data: ")]
        assert lines[-1] == "data: [DONE]"
        return [json.loads(ln[6:]) for ln in lines[:-1]]

    def test_stream_returns_openai_chunks(self, engine_app, monkeypatch):
        """GW-1: pi-ai 强制 stream=true, 缺 SSE 则引擎接线必然失败。"""
        from backend.services.ai_hub import llm_service

        monkeypatch.setattr(llm_service, "chat_stream_events", self._fake_stream("分析完成"))
        r = self._post_stream(engine_app, stream_options={"include_usage": True})
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        chunks = self._frames(r)
        assert [c["object"] for c in chunks] == ["chat.completion.chunk"] * 3
        assert len({c["id"] for c in chunks}) == 1  # 同一 completion id
        assert chunks[0]["choices"][0]["delta"]["role"] == "assistant"
        assert chunks[1]["choices"][0]["delta"]["content"] == "分析完成"
        # pi-ai 的流解析器在缺 finish_reason 时直接抛错
        assert chunks[2]["choices"][0]["finish_reason"] == "stop"

    def test_stream_true_token_deltas_in_order(self, engine_app, monkeypatch):
        """C5 真逐 token: 每个上游增量一帧, 拼接后与原答复一致。"""
        from backend.services.ai_hub import llm_service

        monkeypatch.setattr(llm_service, "chat_stream_events", self._fake_stream("分析", "完", "成"))
        chunks = self._frames(self._post_stream(engine_app))
        contents = [c["choices"][0]["delta"].get("content") for c in chunks[1:-1]]
        assert contents == ["分析", "完", "成"]

    def test_stream_failure_still_fails_closed(self, engine_app, monkeypatch):
        """stream=true 也要在开流前抛 503, 不能回退成"合法空答复"。"""
        from backend.services.ai_hub import llm_service

        def _boom(messages, **kwargs):
            async def _gen():
                raise RuntimeError("provider down")
                yield {"type": "content", "text": ""}  # pragma: no cover

            return _gen()

        monkeypatch.setattr(llm_service, "chat_stream_events", _boom)
        r = self._post_stream(engine_app)
        assert r.status_code == 503
        assert "provider down" in r.json()["detail"]["message"]

    def test_stream_timeout_maps_504(self, engine_app, monkeypatch):
        """开流前超时 → 504 (与非流式语义一致), 不降级成 503。"""
        from backend.services.ai_hub import llm_service

        def _slow(messages, **kwargs):
            async def _gen():
                raise httpx.ReadTimeout("upstream timeout")
                yield {"type": "content", "text": ""}  # pragma: no cover

            return _gen()

        monkeypatch.setattr(llm_service, "chat_stream_events", _slow)
        assert self._post_stream(engine_app).status_code == 504

    def test_stream_empty_fails_closed(self, engine_app, monkeypatch):
        """上游一个增量都没有 → 503 (empty), 不返回只有 role/finish 的空答复。"""
        from backend.services.ai_hub import llm_service

        monkeypatch.setattr(llm_service, "chat_stream_events", self._fake_stream())
        r = self._post_stream(engine_app)
        assert r.status_code == 503
        assert r.json()["detail"]["status_code"] == "empty"

    def test_stream_tool_calls_frames(self, engine_app, monkeypatch):
        """C6: tool_calls 增量 → OpenAI 兼容帧, finish_reason=tool_calls。"""
        from backend.services.ai_hub import llm_service

        seen: dict = {}

        def _gen_factory(messages, **kwargs):
            seen.update(kwargs)

            async def _gen():
                yield {"type": "content", "text": "我先查"}
                yield {"type": "tool_call", "tool_call": {
                    "index": 0, "id": "c1", "type": "function",
                    "function": {"name": "search", "arguments": '{"q":"x"}'},
                }}

            return _gen()

        monkeypatch.setattr(llm_service, "chat_stream_events", _gen_factory)
        tools = [{"type": "function", "function": {"name": "search", "parameters": {}}}]
        r = self._post_stream(engine_app, tools=tools, tool_choice="auto")
        assert r.status_code == 200
        assert seen["tools"] == tools and seen["tool_choice"] == "auto"  # 透传到 ai_hub
        chunks = self._frames(r)
        deltas = [c["choices"][0]["delta"] for c in chunks]
        assert deltas[0]["role"] == "assistant"
        assert deltas[1]["content"] == "我先查"
        assert deltas[2]["tool_calls"][0]["id"] == "c1"
        assert chunks[-1]["choices"][0]["finish_reason"] == "tool_calls"

    def test_non_stream_with_tools_rejected(self, engine_app):
        """非流式 tools 无实现 → 422 fail loud, 不静默丢弃 tool_calls。"""
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "hi"}],
                    "tools": [{"type": "function", "function": {"name": "f"}}],
                },
            )
        assert r.status_code == 422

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


# ------------------------------------------------- C5 流式占位符跨 chunk 还原
class TestStreamHold:
    def test_hold_len_incomplete_placeholder(self):
        from backend.agent_engine.streaming import hold_len

        # 未闭合 → 整段留
        assert hold_len("前缀 __PII_EMAIL_1") == len("__PII_EMAIL_1")
        # 完整占位符 → 不留
        assert hold_len("前缀 __PII_EMAIL_1__") == 0
        # 前缀残片 → 只留残片
        assert hold_len("前缀 __PI") == len("__PI")
        assert hold_len("前缀 _") == 1
        assert hold_len("普通文本") == 0

    @pytest.mark.asyncio
    async def test_rehydrated_events_splits_placeholder(self):
        from backend.agent_engine.streaming import rehydrated_events

        mapping = {"__PII_EMAIL_1__": "user@corp.local"}

        async def _events():
            for text in ["联系人 __PII_EM", "AIL_1__ 已确认", ""]:
                yield {"type": "content", "text": text}

        out = [e["text"] async for e in rehydrated_events(_events(), mapping)]
        assert "".join(out) == "联系人 user@corp.local 已确认"
        # 任何单个增量都不得包含半个占位符
        assert all("__PII" not in p for p in out)

    @pytest.mark.asyncio
    async def test_rehydrated_events_flush_before_tool_call(self):
        """内容缓冲里的完整文本必须在 tool_call 帧之前吐出, 保持语义顺序。"""
        from backend.agent_engine.streaming import rehydrated_events

        async def _events():
            yield {"type": "content", "text": "先查"}
            yield {"type": "tool_call", "tool_call": {
                "index": 0, "id": "c1", "type": "function",
                "function": {"name": "search", "arguments": "{}"},
            }}

        evs = [e async for e in rehydrated_events(_events(), {})]
        assert [e["type"] for e in evs] == ["content", "tool_call"]
        assert evs[0]["text"] == "先查"

    def test_gateway_stream_rehydrates_across_chunks(self, engine_app, monkeypatch):
        """上游把占位符拆到两个增量里, 网关回显仍需还原为原文。"""
        from backend.services.ai_hub import llm_service

        seen: dict = {}

        def _gen_factory(messages, **kwargs):
            seen["messages"] = messages

            async def _gen():
                yield {"type": "content", "text": "__PII_EM"}
                yield {"type": "content", "text": "AIL_1__ 已确认"}

            return _gen()

        monkeypatch.setattr(llm_service, "chat_stream_events", _gen_factory)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "hi user@corp.local"}],
                    "stream": True,
                },
            )
        # 入站已脱敏 (原文不出站)
        assert "user@corp.local" not in json.dumps(seen["messages"])
        contents = "".join(
            f["choices"][0]["delta"].get("content") or "" for f in self._frames_of(r)
        )
        assert contents == "user@corp.local 已确认"

    @staticmethod
    def _frames_of(resp):
        lines = [ln for ln in resp.text.split("\n") if ln.startswith("data: ")]
        assert lines[-1] == "data: [DONE]"
        return [json.loads(ln[6:]) for ln in lines[:-1]]


# ------------------------------------------------------- GW-2/3/4 出站边界
class TestOutboundRedaction:
    def test_defaults_when_rules_file_missing(self, tmp_path):
        from backend.agent_engine import outbound

        rules = outbound.load_rules(tmp_path / "absent.toml")
        assert [r.name for r in rules] == ["email", "private_ip", "internal_host", "bearer_token"]

    def test_tokenize_and_rehydrate_roundtrip(self):
        """敏感性片段必须替换后出站; 可还原类别回显还原, 凭据类永不还原。

        v0.11.0 FR-10 行为演进: 含凭据的 messages 不再"脱敏后出站"而是自动判
        RED 拒发 (PRODUCT_DESIGN §4.3 含凭据=RED) —— 本例只留可还原类别,
        凭据拒发见 test_credential_hit_auto_red。"""
        from backend.agent_engine import outbound

        msgs = [{"role": "user", "content": "联系 bob@corp.internal 或 10.1.2.3"}]
        prepared = outbound.prepare(msgs, None)
        text = prepared.messages[0]["content"]
        assert "bob@" not in text and "10.1.2.3" not in text
        assert prepared.tlp == "AMBER"  # 未标注无凭据 = AMBER 默认
        assert "bob@corp.internal" in prepared.mapping.values()
        assert "10.1.2.3" in prepared.mapping.values()
        email_token = next(t for t, v in prepared.mapping.items() if v == "bob@corp.internal")
        assert outbound.rehydrate(email_token, prepared.mapping) == "bob@corp.internal"

    def test_credential_hit_auto_red(self):
        """FR-10 分级来源实接: 无显式标签但内容命中凭据类 (rehydrate=false)
        → 自动 RED 拒发, 占位符也不出站。"""
        from backend.agent_engine import outbound

        with pytest.raises(outbound.OutboundBlocked) as ei:
            outbound.prepare(
                [{"role": "user", "content": "头 Bearer abcdefghijklmnop1234 发到模型"}],
                None,
            )
        assert "凭据" in str(ei.value)

    def test_declared_green_corrected(self):
        """FR-10: 显式 GREEN 声明无内部命中 → 放行; 命中内部类别 → 降 AMBER
        不拒 (防错报), source 区分可查。"""
        from backend.agent_engine import outbound

        ok = outbound.prepare([{"role": "user", "content": "公开 CVE-2026-0001 简报"}], "green")
        assert ok.tlp == "GREEN" and ok.tlp_source == "declared_green_verified"
        down = outbound.prepare([{"role": "user", "content": "green 但含 a@b.com"}], "green")
        assert down.tlp == "AMBER" and down.tlp_source == "declared_green_downgraded"

    def test_resolve_level_pinning(self):
        from backend.agent_engine import outbound

        rules = outbound.load_rules()
        assert outbound.resolve_level(None, ("email",), rules) == ("AMBER", "default")
        assert outbound.resolve_level(None, ("bearer_token",), rules) == (
            "RED", "auto_red_credentials")
        assert outbound.resolve_level("RED", (), rules) == ("RED", "explicit")
        assert outbound.resolve_level("AMBER", (), rules) == ("AMBER", "explicit")

    def test_custom_credential_rule_drives_auto_red(self, tmp_path, monkeypatch):
        """FR-10 判定源=规则派生: 自定义 rehydrate=false 规则命中同样自动 RED。"""
        from backend.agent_engine import outbound

        rules = tmp_path / "rules.toml"
        rules.write_text(
            '[[rules]]\nname = "apikey"\npattern = \'AKIA[0-9A-Z]{16}\'\nrehydrate = false\n',
            encoding="utf-8",
        )
        monkeypatch.setenv(outbound.RULES_ENV, str(rules))
        with pytest.raises(outbound.OutboundBlocked):
            outbound.prepare([{"role": "user", "content": "key AKIA1234567890ABCDEF"}], None)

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
        """GW-4: 审计只有哈希/类别/路由/用量, 不得出现 prompt 原文; 文件权限 0600。

        FR-10 后材料不含内部类别命中 (含 email 的 GREEN 声明会被校正降 AMBER,
        该路径由 test_declared_green_corrected 钉), 审计行新增 tlp_source 可查。"""
        from backend.agent_engine import outbound

        target = tmp_path / "audit.jsonl"
        monkeypatch.setenv(outbound.AUDIT_ENV, str(target))
        prepared = outbound.prepare([{"role": "user", "content": "CVE-2026-0001 公告"}], "GREEN")
        outbound.record_call(prepared, model="m", stream=False, max_tokens=10, ok=True)
        raw = target.read_text(encoding="utf-8")
        record = json.loads(raw.strip())
        assert "CVE-2026-0001" not in raw  # 原文不落审计
        assert record["prompt_sha256"] == prepared.prompt_sha256
        assert record["redaction_kinds"] == [] and record["redactions"] == 0
        assert record["tlp"] == "GREEN" and record["route"] == "ai_hub.chat"
        assert record["tlp_source"] == "declared_green_verified"  # FR-10 分级来源可查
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

    def test_blocked_audited(self, engine_app, monkeypatch, tmp_path):
        """FR-10: 被拒请求必须落审计行 (ok=False, tlp=RED, source 可查) ——
        拒发不留痕 = 越界尝试不可见, 审计覆盖率不满 100%。"""
        import json as _json

        from backend.agent_engine import outbound

        target = tmp_path / "audit.jsonl"
        monkeypatch.setenv(outbound.AUDIT_ENV, str(target))
        with TestClient(engine_app) as c:
            r1 = c.post("/api/agent-engine/v1/chat/completions",
                        json={"messages": [{"role": "user", "content": "hi"}], "tlp": "RED"})
            r2 = c.post("/api/agent-engine/v1/chat/completions",
                        json={"messages": [{"role": "user",
                                            "content": "头 Bearer abcdefghijklmnop1234"}]})
        assert r1.status_code == 403 and r2.status_code == 403
        lines = [_json.loads(x) for x in target.read_text(encoding="utf-8").splitlines()]
        assert len(lines) == 2
        by_src = {ln["tlp_source"]: ln for ln in lines}
        assert set(by_src) == {"explicit", "auto_red_credentials"}
        for ln in lines:
            assert ln["ok"] is False and ln["tlp"] == "RED" and ln["error"] == "blocked"
            assert ln["prompt_sha256"]  # 拒发请求也要有内容指纹 (可关联不可还原)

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

    def test_credential_request_blocked_at_gateway(self, engine_app, monkeypatch):
        """FR-10 行为演进: 含凭据的请求在 prepare 即判 RED 拒发 (403), 不再
        "脱敏后出站" —— 凭据原文与占位符都不出机, llm_service 零调用。"""
        from backend.services.ai_hub import llm_service

        calls: list = []

        async def _chat(messages, **kwargs):
            calls.append(messages)
            return "ok"

        monkeypatch.setattr(llm_service, "chat", _chat)
        with TestClient(engine_app) as c:
            r = c.post(
                "/api/agent-engine/v1/chat/completions",
                json={"messages": [{"role": "user", "content": "头 Bearer abcdefghijklmnop1234"}]},
            )
        assert r.status_code == 403 and r.json()["detail"]["tlp"] == "RED"
        assert calls == []  # fail-closed: 不调 ai_hub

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
