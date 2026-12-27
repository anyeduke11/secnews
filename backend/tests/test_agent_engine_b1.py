"""V0.8.11 B1 引擎活化 — 后端侧四要素回归 (session 持久化 / skill 注入 / builtin_fetch 白名单)。

锁定三条纪律 (spec V0.8.11 §2 要素①-④ + §10 一致性门):
1. **registry 只读**: 写方法 / 动态路径从登记源头就被拒, 且每条端点必须是 app 里已注册的 GET 路由;
   registry 清空即封工具 (引擎装载空表 → 拒绝一切取数)。
2. **默认 fail-closed 不变**: supervisor 仍 ``AGENT_ENGINE_TOOLS=none``, 点名工具是 operator 显式动作。
3. **路径随 agent_dir 派生**: 测试/部署替换 agent_dir 时 registry·审计·索引不得回落生产目录。
"""
from __future__ import annotations

import dataclasses
import json
import os
import stat

import pytest
from fastapi import FastAPI

from backend.agent_engine import skills as skills_mod
from backend.agent_engine import supervisor
from backend.agent_engine import tools_registry as tr
from backend.agent_engine.client import AgentEngineClient, EngineClientError
from backend.agent_engine.config import (
    AUDIT_LOG_ENV,
    SESSION_INDEX_ENV,
    TOOL_REGISTRY_ENV,
    load_config,
)
from backend.agent_engine.sessions import (
    MODE_CREATE,
    MODE_LIVE,
    MODE_RESUME,
    SessionEntry,
    SessionKeyIndex,
    drop_session,
    resolve_session,
)

ALL_GATES_ON = {
    "mcp": True, "tech_stack": True, "security_graph": True, "secnews": True,
    "info_filter": True, "interest_engine": True, "semantic_filter": True,
    "ai_classify": True, "pipeline_ner": True, "agent_engine": True,
}


@pytest.fixture
def clean_registry():
    """可改动全局白名单的用例: 进出各还原一次, 避免污染其它测试。"""
    saved = tr.registry()
    tr.reset()
    yield tr
    tr.reset()
    for ep in saved:
        tr.add_endpoint(id=ep.id, path=ep.path, description=ep.description, params=ep.params)


# --------------------------------------------------------------------- registry
class TestToolsRegistry:
    def test_builtin_endpoints_are_get_only(self):
        # v0.11.0 FR-8 端点清单守卫 (PRD 验收「实现 3→10」+ action.list 链闭环=11;
        # 增删必须同步改此清单并给每个端点一个 handler 存在性用例, 防止白名单指向不存在的路径)
        eps = tr.registry()
        assert {e.id for e in eps} == {
            "hotspots.list", "knowledge.items", "interest.weights",          # B1 原 3
            "intel.items", "intel.detail", "case.list", "action.list",
            "run.list", "run.receipt", "alert.list", "advice.drafts",        # FR-8 扩 8
        }
        assert all(e.method == "GET" for e in eps), "白名单里出现非 GET 即违背只读取数红线"
        assert all("{" not in e.path and "}" not in e.path for e in eps), "禁路径模板"

    def test_write_method_rejected_at_registration(self, clean_registry):
        with pytest.raises(tr.RegistryError):
            clean_registry.add_endpoint(id="x.delete", path="/api/hotspots", description="删资讯",
                                        method="POST")
        assert clean_registry.endpoint_ids() == ()  # 抛错即不入表, 不是装载时才过滤

    def test_dynamic_path_rejected(self, clean_registry):
        # /api/hotspots/{item_id} 这类模板会让引擎用 id 拼路径绕过白名单
        with pytest.raises(tr.RegistryError):
            clean_registry.add_endpoint(id="hotspots.one", path="/api/hotspots/{item_id}",
                                        description="单条资讯")
        assert clean_registry.endpoint_ids() == ()

    def test_relative_path_and_empty_id_rejected(self, clean_registry):
        with pytest.raises(tr.RegistryError):
            tr.add_endpoint(id="rel", path="api/hotspots", description="相对路径")
        with pytest.raises(tr.RegistryError):
            tr.add_endpoint(id="  ", path="/api/hotspots", description="空 id")
        assert clean_registry.endpoint_ids() == ()

    def test_registry_paths_are_registered_get_routes(self):
        """一致性门 (spec §10): 白名单端点必须真的是 app 里存在的 GET 路由。"""
        import backend.extensions as ext

        ext.reset_gates()
        try:
            app = FastAPI()
            from backend.api import register_routers
            register_routers(app)
            # 路由是惰性 _IncludedRouter + 聚合层相对路径, 逐条走 app.routes 拿不到最终 URL,
            # 因此用 openapi 的已解析路径表做一致性门。
            paths = app.openapi()["paths"]
        finally:
            ext.reset_gates()
        for ep in tr.registry():
            assert "get" in paths.get(ep.path, {}), \
                f"白名单端点 {ep.id} 指向不存在的 GET 路由 {ep.path}"

    def test_empty_registry_materializes_empty(self, tmp_path, clean_registry):
        """封工具 = 清空 registry: 物化出空表, 引擎装载后拒绝一切取数。"""
        target = tmp_path / "tools-registry.json"
        tr.write_registry(target)
        assert json.loads(target.read_text(encoding="utf-8"))["endpoints"] == []
        assert tr.read_registry(target) == []

    def test_write_is_atomic_and_private(self, tmp_path):
        target = tmp_path / "nested" / "tools-registry.json"
        tr.write_registry(target)
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
        assert not [p for p in target.parent.iterdir() if p.name.endswith(".tmp")]
        ids = [e["id"] for e in tr.read_registry(target)]
        assert ids == sorted(ids) and len(ids) == len(tr.registry())

    def test_read_drops_non_get_and_corrupt(self, tmp_path):
        target = tmp_path / "tools-registry.json"
        target.write_text(json.dumps({"endpoints": [
            {"id": "ok", "method": "GET", "path": "/api/hotspots"},
            {"id": "bad", "method": "DELETE", "path": "/api/hotspots"},
        ]}), encoding="utf-8")
        assert [e["id"] for e in tr.read_registry(target)] == ["ok"]  # 引擎侧二次过滤
        assert tr.read_registry(tmp_path / "missing.json") == []      # 缺失 → fail-closed
        target.write_text("{not json", encoding="utf-8")
        assert tr.read_registry(target) == []


# ----------------------------------------------------------------------- config
class TestConfigDerivation:
    def test_derived_paths_follow_agent_dir(self, tmp_path):
        """registry / 审计 / 索引按 agent_dir 派生, replace(agent_dir) 不残留生产路径。"""
        cfg = dataclasses.replace(load_config({}), agent_dir=tmp_path / "agent")
        assert cfg.tool_registry_path == tmp_path / "agent" / "tools-registry.json"
        assert cfg.audit_log == tmp_path / "gateway-audit.jsonl"
        assert cfg.session_index_path == tmp_path / "session-keys.json"

    def test_env_overrides_win(self, tmp_path):
        cfg = load_config({
            TOOL_REGISTRY_ENV: str(tmp_path / "custom-reg.json"),
            AUDIT_LOG_ENV: str(tmp_path / "custom-audit.jsonl"),
            SESSION_INDEX_ENV: str(tmp_path / "custom-keys.json"),
        })
        assert cfg.tool_registry_path == tmp_path / "custom-reg.json"
        assert cfg.audit_log == tmp_path / "custom-audit.jsonl"
        assert cfg.session_index_path == tmp_path / "custom-keys.json"

    def test_backend_base_url_defaults_to_loopback(self):
        cfg = load_config({})
        assert cfg.backend_base_url.startswith("http://127.0.0.1") or \
            cfg.backend_base_url.startswith("http://localhost")

    def test_agent_dir_materializes_registry(self, tmp_path):
        from backend.agent_engine.agentdir import ensure_agent_dir

        cfg = dataclasses.replace(load_config({}), agent_dir=tmp_path / "agent")
        ensure_agent_dir(cfg)
        payload = json.loads((tmp_path / "agent" / "tools-registry.json").read_text(encoding="utf-8"))
        assert payload["tool"] == tr.TOOL_NAME
        assert [e["id"] for e in payload["endpoints"]] == list(tr.endpoint_ids())
        assert stat.S_IMODE((tmp_path / "agent" / "tools-registry.json").stat().st_mode) == 0o600


# ----------------------------------------------------------------------- skills
class TestSkills:
    def test_repo_skill_dirs_are_discoverable(self):
        found = skills_mod.list_skills()
        assert found, "backend/config/*_skills/*.md 必须可枚举 (skill 注入的料源)"
        assert all(p.suffix == ".md" for p in found.values())

    def test_resolve_rejects_path_traversal(self, tmp_path):
        for name in ("../advice_skills/x", "sub/dir", "a\\b", "..", ""):
            assert skills_mod.resolve_skill(name) is None

    def test_load_skill_fail_soft(self):
        assert skills_mod.load_skill("no-such-skill-xyz") is None

    def test_compose_prompt_order_and_truncation(self, tmp_path):
        d = tmp_path / "intel_skills"
        d.mkdir()
        (d / "intel-triage.md").write_text("  判定情报优先级  " + "x" * 13_000, encoding="utf-8")
        prompt = skills_mod.compose_system_prompt(
            "intel-triage", prefix="你是安全情报助手", root=tmp_path, extra="输出 JSON",
        )
        assert prompt.startswith("你是安全情报助手\n\n## 技能: intel-triage")
        assert "判定情报优先级" in prompt and prompt.endswith("输出 JSON")
        assert "x" * (skills_mod.MAX_SKILL_CHARS + 1) not in prompt  # 超长截断

    def test_missing_skill_does_not_break_prompt(self, tmp_path):
        assert skills_mod.compose_system_prompt("ghost", prefix="前缀", root=tmp_path) == "前缀"

    def test_all_empty_returns_none(self):
        assert skills_mod.compose_system_prompt(None, prefix="", env={}) is None
        assert skills_mod.compose_system_prompt("ghost", env={}) is None

    def test_prefix_reads_env(self):
        assert skills_mod.system_prefix({"AE_SYSTEM_PREFIX": "  角色前缀  "}) == "角色前缀"
        assert skills_mod.system_prefix({}) == ""


# -------------------------------------------------------------------- sessionkey
class TestSessionKeyIndex:
    def test_put_get_keys_remove(self, tmp_path):
        idx = SessionKeyIndex(tmp_path / "session-keys.json")
        assert idx.get("k1") is None and idx.keys() == []
        idx.put(SessionEntry(key="k2", role="analyst", session_id="s2",
                             session_file="/tmp/s2.jsonl", updated_at=1.0))
        idx.put(SessionEntry(key="k1", role="intel", session_id="s1",
                             session_file="/tmp/s1.jsonl", updated_at=2.0))
        assert idx.keys() == ["k1", "k2"]
        got = idx.get("k1")
        assert (got.role, got.session_id) == ("intel", "s1")
        assert idx.remove("k2") is True and idx.remove("k2") is False
        assert idx.keys() == ["k1"]

    def test_file_is_private_and_tmp_free(self, tmp_path):
        path = tmp_path / "session-keys.json"
        SessionKeyIndex(path).put(SessionEntry("k", "r", "s", "/tmp/s.jsonl", 1.0))
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]

    def test_corrupt_entry_ignored(self, tmp_path):
        path = tmp_path / "session-keys.json"
        path.write_text(json.dumps({"k": {"role": "r"}}), encoding="utf-8")
        assert SessionKeyIndex(path).get("k") is None
        path.write_text("{oops", encoding="utf-8")
        assert SessionKeyIndex(path).keys() == []


class _StubClient:
    """记录 create/delete 调用, 按需返回 live 命中。"""

    def __init__(self, live_id=None, create_file="/tmp/s.jsonl", delete_status=None):
        self.live_id = live_id
        self.create_file = create_file
        self.delete_status = delete_status
        self.created: list[tuple] = []
        self.deleted: list[str] = []

    def get_session(self, sid):
        if sid == self.live_id:
            return {"id": sid}
        raise EngineClientError("not found", status_code=404)

    def create_session(self, role, *, session_file=None, system_prompt=None, tools=None):
        self.created.append((role, session_file, system_prompt, tools))
        return {"id": "new-1", "sessionFile": self.create_file}

    def delete_session(self, sid):
        if self.delete_status:
            raise EngineClientError("busy", status_code=self.delete_status)
        self.deleted.append(sid)
        return {"ok": True}


@pytest.fixture
def index(tmp_path):
    return SessionKeyIndex(tmp_path / "session-keys.json")


class TestResolveSession:
    def test_first_call_creates_and_indexes(self, index):
        client = _StubClient()
        out = resolve_session(client, "case-1", "analyst", index=index, system_prompt="P")
        assert out["mode"] == MODE_CREATE and out["session_id"] == "new-1"
        assert client.created == [("analyst", None, "P", None)]  # 无历史 → 不带 session 文件
        assert index.get("case-1").session_file == "/tmp/s.jsonl"

    def test_tools_narrowing_forwarded_to_create_and_resume(self, tmp_path, index):
        """按会话工具装配 (v0.11.0 卡 A): tools=[] 原样下发到引擎 (新建与续接皆然)。"""
        client = _StubClient()
        resolve_session(client, "intel:1", "intel", index=index, tools=[])
        assert client.created == [("intel", None, None, [])]

        f = tmp_path / "old.jsonl"
        f.write_text('{"type":"session"}\n', encoding="utf-8")
        index.put(SessionEntry("intel:2", "intel", "s-dead", str(f), 1.0))
        client2 = _StubClient(create_file=str(f))
        out = resolve_session(client2, "intel:2", "intel", index=index, tools=[])
        assert out["mode"] == MODE_RESUME
        assert client2.created == [("intel", str(f), None, [])]

    def test_live_hit_skips_creation(self, index):
        index.put(SessionEntry("case-1", "analyst", "s-live", "/tmp/s.jsonl", 1.0))
        client = _StubClient(live_id="s-live")
        out = resolve_session(client, "case-1", "analyst", index=index)
        assert out["mode"] == MODE_LIVE and out["session_id"] == "s-live"
        assert client.created == []

    def test_resumes_from_persisted_jsonl(self, tmp_path, index):
        f = tmp_path / "s.jsonl"
        f.write_text('{"type":"session"}\n', encoding="utf-8")
        index.put(SessionEntry("case-1", "analyst", "s-dead", str(f), 1.0))
        client = _StubClient(create_file=str(f))
        out = resolve_session(client, "case-1", "analyst", index=index)
        assert out["mode"] == MODE_RESUME
        assert client.created[0][1] == str(f)  # 续接靠既有 JSONL, 上下文不清零

    def test_indexed_file_not_flushed_falls_back_to_create(self, index):
        # SDK 缓冲语义: 从未 prompt 的会话有路径无文件 → 按新建, 不得报 resume
        index.put(SessionEntry("case-1", "analyst", "s-x", "/tmp/definitely-missing.jsonl", 1.0))
        client = _StubClient()
        out = resolve_session(client, "case-1", "analyst", index=index)
        assert out["mode"] == MODE_CREATE and client.created[0][1] is None

    def test_empty_key_rejected(self, index):
        with pytest.raises(ValueError):
            resolve_session(_StubClient(), "   ", "analyst", index=index)

    def test_drop_removes_index_when_engine_busy(self, index):
        index.put(SessionEntry("case-1", "analyst", "s1", "/tmp/s.jsonl", 1.0))
        assert drop_session(_StubClient(delete_status=409), "case-1", index=index) is True
        assert index.get("case-1") is None
        assert drop_session(_StubClient(), "case-1", index=index) is False


# ----------------------------------------------------------------------- client
class TestClientPayload:
    def client(self):
        c = AgentEngineClient(base_url="http://127.0.0.1:1", token="t")
        calls: list = []
        c._request = lambda method, path, body=None: calls.append((method, path, body)) or {"id": "s"}
        return c, calls

    def test_legacy_create_session_body_unchanged(self):
        c, calls = self.client()
        c.create_session("analyst")
        assert calls[0][2] == {"role": "analyst"}  # 旧调用不多塞字段

    def test_session_and_system_prompt_passthrough(self):
        c, calls = self.client()
        c.create_session("analyst", session_file="/tmp/s.jsonl", system_prompt="P")
        assert calls[0][2] == {"role": "analyst", "session": "/tmp/s.jsonl", "systemPrompt": "P"}

    def test_use_session_delegates_to_resolve(self, monkeypatch, tmp_path):
        c, _ = self.client()
        idx = SessionKeyIndex(tmp_path / "k.json")
        monkeypatch.setattr("backend.agent_engine.sessions.index_for", lambda cfg=None: idx)
        out = c.use_session("case-9", "analyst", system_prompt="P")
        assert out["key"] == "case-9" and out["mode"] == MODE_CREATE
        assert idx.get("case-9").role == "analyst"

    def test_create_session_tools_passthrough(self):
        """tools=[] 原样进请求体 (空列表不是缺省 — 必须显式下发才零工具)。"""
        c, calls = self.client()
        c.create_session("intel", tools=[])
        assert calls[0][2] == {"role": "intel", "tools": []}

    def test_use_session_forwards_tools(self, monkeypatch, tmp_path):
        """use_session(tools=[]) → resolve_session → POST /v1/sessions 带 tools: []。"""
        c, calls = self.client()
        idx = SessionKeyIndex(tmp_path / "k.json")
        monkeypatch.setattr("backend.agent_engine.sessions.index_for", lambda cfg=None: idx)
        c.use_session("intel:h1", "intel", tools=[])
        assert calls[0][2] == {"role": "intel", "tools": []}


# -------------------------------------------------------------------- supervisor
class TestSupervisorEnv:
    def test_engine_tool_wiring_envs(self, tmp_path):
        cfg = dataclasses.replace(load_config({}), agent_dir=tmp_path / "agent")
        env = supervisor._env(cfg)
        assert env["AGENT_ENGINE_TOOL_REGISTRY"] == str(tmp_path / "agent" / "tools-registry.json")
        assert env["AGENT_ENGINE_AUDIT_LOG"] == str(tmp_path / "gateway-audit.jsonl")
        assert env["AGENT_ENGINE_BACKEND_BASE_URL"] == cfg.backend_base_url

    def test_tools_stay_fail_closed_despite_registry(self, tmp_path, monkeypatch):
        """白名单在册 ≠ 工具放行: T3 ① 红线, 未显式点名 AGENT_ENGINE_TOOLS 就是 none。"""
        monkeypatch.delenv("AGENT_ENGINE_TOOLS", raising=False)
        env = supervisor._env(dataclasses.replace(load_config({}), agent_dir=tmp_path / "agent"))
        assert env["AGENT_ENGINE_TOOLS"] == "none"
        assert os.environ.get("AGENT_ENGINE_TOOL_REGISTRY") != str(tmp_path)
