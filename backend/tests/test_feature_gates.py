"""test_feature_gates.py — 扩展门控组合测试 (v0.4.3, ~30 用例)。

覆盖 3 种配置矩阵:
- 全关 (core-only): core 路由全可达, 扩展路由全 404
- 全开 (all-on): 扩展路由可达
- 逐扩展开关: 每个扩展独立验证

实现方式: monkeypatch ``backend.extensions._load_gates`` + 重建 FastAPI app
并重新调用 ``register_routers`` (路由注册是 import 期行为, 不能复用模块级 app)。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers

ALL_OFF = {
    "mcp": False,
    # C-5 第二批 (v0.9.0): tech_stack 扩展域整体退役, 不再列入矩阵
    "security_graph": False,
    "secnews": False,
    "info_filter": False, "interest_engine": False,
    "semantic_filter": False, "ai_classify": False, "pipeline_ner": False,
    "agent_engine": False,
}
ALL_ON = dict.fromkeys(ALL_OFF, True)

# 代表性子路径 (从 ALL_OFF 构建中实测存在)
CORE_PATHS = [
    "/api/health",
    # /api/agents 已于 v0.11.0 P0-3 退役 (410 垫片, 见 test_agents_legacy_retired.py)
    "/api/knowledge/items",
    "/api/search",
    "/api/hotspots",
    "/api/favorites",
    "/api/content/calendar",
    "/api/export",
    "/api/refresh",
    "/api/cache/clear",
    "/api/events",
    "/api/attention/events",
    # C-5 第二批 (v0.9.0): /api/kl/metrics 随零消费退役 (410 垫片, 见
    # test_retired_endpoints_410.py)
    "/api/kl/compounding",
    "/api/settings/features",
    "/api/tags",
    "/api/annotations",
    "/api/digests/latest",
    # /api/catchup 与 /api/alerts v1 已于 v0.9.0 C-5 整体退役 (410 垫片,
    # 见 backend/main.py::register_retired_endpoint_shims + tests/test_retired_endpoints_410.py)
    "/api/llm/status",
]

EXTENSION_PATHS = {
    # v0.11.0 P1-6 (F-11/FR-18): MCP 调试/适配/工具路由改为无条件 core，
    # 21/21 tool 始终可解析；server 本体仍由 config.feature_mcp 控制。
    "mcp": [],
    # tech_stack 域已随 C-5 第二批 (v0.9.0) 整体退役 (路由删除 + gate 键移除)
    "secnews": [
        "/api/kl/pipeline/stats",
    ],
    # feedback_api 已于 v0.9.0 V4-4 随死表回收删除 (feedback_events 前端零调用)
    # codegarden / codegarden_phase2b / sync 域已随四域清理整体删除 (2026-11-19)
    # crm 域已随 migration 116 整体删除, 不再列入扩展矩阵
    "agent_engine": [
        "/api/agent-engine/status",
        "/api/agent-engine/v1/chat/completions",
    ],
}

# P1-1 (v0.6.2): job→扩展 派生自 backend.extensions.EXTENSION_JOBS (单一来源),
# 不再硬编码 3 处副本 (extensions.py / scheduler.py / 测试).
JOB_EXT_MAP: dict[str, str] = {
    job: ext
    for ext, jobs in __import__(
        "backend.extensions", fromlist=["EXTENSION_JOBS"]
    ).EXTENSION_JOBS.items()
    for job in jobs
}


def _route_paths(app: FastAPI) -> set[str]:
    """递归收集全部注册路径 (含 _IncludedRouter 嵌套)。"""
    paths: set[str] = set()
    stack = list(app.routes)
    while stack:
        r = stack.pop()
        path = getattr(r, "path", None)
        if path:
            paths.add(path)
            continue
        router = getattr(r, "original_router", None) or getattr(r, "router", None)
        if router is not None:
            stack.extend(router.routes)
    return paths


def build_app(monkeypatch: pytest.MonkeyPatch, gates: dict) -> FastAPI:
    """按给定 gates 重建 app — patch 贯穿 app 生命周期 (端点请求时仍生效)。"""
    import backend.extensions as extensions

    extensions.reset_gates()
    monkeypatch.setattr(
        extensions, "_load_gates", lambda: {**ALL_OFF, **gates}
    )
    app = FastAPI()
    register_routers(app)
    return app


@pytest.fixture(autouse=True)
def _reset_gates():
    """每个用例后清空缓存, 防止状态泄漏。"""
    yield
    from backend.extensions import reset_gates
    reset_gates()


class TestCoreRoutes:
    """core 路由在任意配置下都注册。"""

    def test_core_superset_under_all_on(self, monkeypatch):
        """全开配置下 core 路径全集仍是子集 (core 永不消失)。"""
        core = _route_paths(build_app(monkeypatch, ALL_OFF))
        all_on = _route_paths(build_app(monkeypatch, ALL_ON))
        missing = core - all_on
        assert not missing, f"core paths missing under ALL_ON: {sorted(missing)[:5]}"

    @pytest.mark.parametrize("path", CORE_PATHS)
    def test_core_always_registered(self, path, monkeypatch):
        app = build_app(monkeypatch, ALL_OFF)
        assert path in _route_paths(app), f"{path} should be registered (core)"

    def test_core_endpoints_not_404(self, monkeypatch, temp_db):
        """全关时核心端点实际可访问 (非 404, 且非 5xx)。

        只断言 ``!= 404`` 会让 500 通过 —— API_FULLSWEEP_2026-12-16 的 D1/D2
        两个 5xx 就是靠这个漏洞逃过全量测试的。核心读接口在空库下必须
        给出 2xx 或 4xx，不能崩。
        """
        app = build_app(monkeypatch, ALL_OFF)
        with TestClient(app) as client:
            for path in ["/api/health", "/api/settings/features", "/api/hotspots"]:
                resp = client.get(path)
                assert resp.status_code < 500, (
                    f"{path} 返回 {resp.status_code}: {resp.text[:200]}"
                )
                assert resp.status_code != 404, f"{path} should not be 404"


class TestExtensionGating:
    """扩展路由按 flag 注册/隐藏。"""

    @pytest.mark.parametrize("ext", list(EXTENSION_PATHS))
    def test_disabled_extension_404(self, ext, monkeypatch):
        app = build_app(monkeypatch, ALL_OFF)
        paths = _route_paths(app)
        for p in EXTENSION_PATHS[ext]:
            assert p not in paths, f"{p} should be hidden (extension {ext} off)"

    @pytest.mark.parametrize("ext", list(EXTENSION_PATHS))
    def test_enabled_extension_registered(self, ext, monkeypatch):
        gates = {**ALL_OFF, ext: True}
        app = build_app(monkeypatch, gates)
        paths = _route_paths(app)
        for p in EXTENSION_PATHS[ext]:
            assert p in paths, f"{p} should be registered (extension {ext} on)"

    def test_all_on_registers_all_extensions(self, monkeypatch):
        app = build_app(monkeypatch, ALL_ON)
        paths = _route_paths(app)
        for ext, ps in EXTENSION_PATHS.items():
            for p in ps:
                assert p in paths, f"{p} should be registered when all extensions on"


class TestJobGating:
    """scheduler job 按扩展归属过滤。"""

    @pytest.mark.parametrize("job_id,ext", list(JOB_EXT_MAP.items()))
    def test_job_disabled_when_extension_off(self, job_id, ext, monkeypatch):
        monkeypatch.setattr("backend.extensions._load_gates", lambda: ALL_OFF)
        from backend.scheduler.scheduler import _is_job_enabled
        assert not _is_job_enabled(job_id), f"{job_id} should be disabled (ext {ext} off)"

    @pytest.mark.parametrize("job_id", list(JOB_EXT_MAP))
    def test_job_enabled_when_extension_on(self, job_id, monkeypatch):
        gates = {**ALL_OFF, JOB_EXT_MAP[job_id]: True}
        monkeypatch.setattr("backend.extensions._load_gates", lambda: gates)
        from backend.scheduler.scheduler import _is_job_enabled
        assert _is_job_enabled(job_id), f"{job_id} should be enabled (ext on)"

    def test_core_jobs_never_gated(self, monkeypatch):
        monkeypatch.setattr("backend.extensions._load_gates", lambda: ALL_OFF)
        from backend.scheduler.scheduler import _is_job_enabled
        # workflow_sla_tick: 确定性 DB 计算 (sync+evaluate), 挂 agent_engine gate 会让
        # 默认配置下 SLA 临期/逾期提醒全静默 (2026-11-30 DEV-0439 移出 gate) — 必须恒调度
        # intel_extraction / advice_auto_tick: 推手链路「资讯→情报→建议」两段 (B2 DEV-0446),
        # gate 关时服务层走 ai_hub 可见降级 (R2), 故不随 agent_engine 停摆 — 必须恒调度
        for core_id in ["collect_all", "trend_rebuild", "stats_daily", "digest_generator",
                        "workflow_sla_tick", "advice_auto_tick", "intel_extraction",
                        "intel_backlog_sweep", "knowledge_intake"]:
            assert _is_job_enabled(core_id), f"core job {core_id} must always run"

    def test_registered_job_count_matches_scheduler(self):
        """调度注册中 add_job 数 = 58。

        演进: v0.8.8 C2.2 后为 56; 2026-11-19 四域清理退役 codegarden 4 job
        (cg_upstream_sync / cg_service_scan / cg_event_process / cg_drift_assess)
        + sync job + worker_queue_pump + secrets_rotation_check → 56-7=49;
        2026-11-24 dsh 退役 -1 → 48; v0.8.10 P1 新增 intel_domain_backfill → 49;
        v0.8.10 P2 新增 intel_extraction (agent_engine gate) → 50;
        v0.8.10 P5 新增 workflow_sla_tick + workflow_watchdog (均 core; sla_tick
        于 2026-11-30 DEV-0439 移出 agent_engine gate) → 52;
        v0.8.11 B2 (DEV-0446) 新增 advice_auto_tick → 53 (intel_extraction 移入
        core 无条件注册, add_job 数不变);
        v0.9.0 V1-4 (DEV-0461) 新增 intel_backlog_sweep (core 无条件, K3 draft
        积压清理) → 54;
        v0.9.0 V2 新增 run_auto_execute_tick (挂 agent_engine gate, K2 自动执行
        已审批 plan) → 55;
        v0.9.0 V3-1 新增 knowledge_intake (core 无条件, intel→knowledge→wiki
        主线, K1 转化率) → 56;
        DEV-0532 新增 intel_gate (core 无条件, 准入闸门 + 分阶段加工), 同时
        ``_register_*`` 七个方法搬到 ``job_registration.py`` (方法体逐字未改,
        add_job 总数只 +1) → 57; v0.11.0 FR-9 (DEV-0552) 新增 alert_ack_sla
        (critical 24h 未 ack 升级提醒, core 无条件) → 58。"""
        import ast
        from pathlib import Path
        # 拆分后 add_job 分布在两个文件, 必须合计, 否则守卫会因拆分而假绿
        files = [
            "backend/scheduler/scheduler.py",
            "backend/scheduler/job_registration.py",
        ]
        n = 0
        for rel in files:
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            n += sum(
                1 for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_job"
            )
        assert n == 58


class TestFeaturesEndpoint:
    """/api/settings/features 返回与 gates 一致。"""

    def test_all_off(self, monkeypatch):
        app = build_app(monkeypatch, ALL_OFF)
        with TestClient(app) as client:
            data = client.get("/api/settings/features").json()
        assert data["mcp"] is False
        assert data["security_graph"] is False

    def test_all_on(self, monkeypatch):
        app = build_app(monkeypatch, ALL_ON)
        with TestClient(app) as client:
            data = client.get("/api/settings/features").json()
        assert data["mcp"] is True
        # dsh 键已随 v0.8.10 P0-a (A5) 退役, 不再出现在 enabled_extensions
        # agent_engine 为 v0.8.10 P0-b B2 新增 (EXTENSION_ROUTERS 键序末位)
        # tech_stack 已随 C-5 第二批 (v0.9.0) 整体退役, EXTENSION_ROUTERS 现 5 键
        assert data["enabled_extensions"] == [
            "mcp", "secnews", "info_filter",
            "interest_engine", "agent_engine",
        ]


class TestExtensionsModule:
    """extensions 模块自检。"""

    def test_is_extension_enabled_reads_toml(self, monkeypatch):
        from backend.extensions import is_extension_enabled, reset_gates
        # 绕过 conftest 的全开 env, 读真实 feature_gates.toml 默认值
        monkeypatch.delenv("HOTSPOT_FEATURE_GATES", raising=False)
        reset_gates()
        try:
            # D5 Batch ⑧: security_graph 扩展开闸 (tech_stack 已随
            # C-5 第二批 v0.9.0 整体退役)
            assert is_extension_enabled("security_graph") is True
            assert is_extension_enabled("secnews") is True
            # v0.11.0 P1-6 (D-05=①): mcp gate 默认开，MCP 21/21 可解析。
            assert is_extension_enabled("mcp") is True
        finally:
            reset_gates()

    def test_core_extension_no_overlap(self):
        from backend.core.routers import CORE_ROUTERS
        from backend.extensions import EXTENSION_ROUTERS
        ext = {m for mods in EXTENSION_ROUTERS.values() for m in mods}
        assert not (CORE_ROUTERS & ext)

    def test_env_override(self, monkeypatch):
        import backend.extensions as extensions
        monkeypatch.setenv(
            "HOTSPOT_FEATURE_GATES",
            '{"extensions": {"mcp": true}}',
        )
        extensions.reset_gates()
        try:
            assert extensions.is_extension_enabled("mcp") is True  # env 覆盖 TOML false
            assert extensions.is_extension_enabled("security_graph") is True  # TOML 值保留
        finally:
            extensions.reset_gates()


class TestSetTomlGate:
    """set_toml_gate 键行未命中时的插入位置 — 必须落 [extensions] 节内。"""

    def test_appends_inside_extensions_section_not_file_tail(self, tmp_path, monkeypatch):
        """多节 TOML ([extensions] + [jobs]): 新键落 [extensions] 节尾, 而非文件尾
        (文件尾属于 [jobs] 节 — 盲目 append 曾把 gate 键写进别的节, TOML 语义错位)。"""
        import backend.extensions as ext

        toml_path = tmp_path / "feature_gates.toml"
        toml_path.write_text(
            "[extensions]\nsecnews = true\n\n[jobs]\nfoo = 1\n", encoding="utf-8"
        )
        monkeypatch.setattr(ext, "_GATES_PATH", toml_path)
        ext.set_toml_gate("mcp", True)
        text = toml_path.read_text(encoding="utf-8")
        jobs_idx = text.index("[jobs]")
        assert "mcp = true" in text[:jobs_idx], f"gate key leaked past [jobs]:\n{text}"
        assert "foo = 1" in text[jobs_idx:]  # [jobs] 节原样保留
        # 写回内容是合法 TOML 且读数生效 (清 conftest 全开 env, 隔离出 TOML 通路)
        monkeypatch.delenv("HOTSPOT_FEATURE_GATES", raising=False)
        ext.reset_gates()
        assert ext.is_extension_enabled("mcp") is True

    def test_creates_extensions_section_when_missing(self, tmp_path, monkeypatch):
        """文件无 [extensions] 节时追加节头再插键 (不盲插文件尾)。"""
        import backend.extensions as ext

        toml_path = tmp_path / "feature_gates.toml"
        toml_path.write_text("# empty config\n", encoding="utf-8")
        monkeypatch.setattr(ext, "_GATES_PATH", toml_path)
        # C-5 第二批 (v0.9.0): 键名换 mcp — tech_stack 已退役, set_toml_gate
        # 对非 _DEFAULT_GATES 键抛 ValueError
        ext.set_toml_gate("mcp", False)
        text = toml_path.read_text(encoding="utf-8")
        assert "[extensions]" in text
        assert "mcp = false" in text

    def test_appends_to_file_tail_when_extensions_is_last_section(self, tmp_path, monkeypatch):
        """[extensions] 为最后一节时仍插文件尾 (行为不变, 显式锚定)。"""
        import backend.extensions as ext

        toml_path = tmp_path / "feature_gates.toml"
        toml_path.write_text("[extensions]\nmcp = false\n", encoding="utf-8")
        monkeypatch.setattr(ext, "_GATES_PATH", toml_path)
        ext.set_toml_gate("info_filter", True)
        text = toml_path.read_text(encoding="utf-8")
        assert "mcp = false" in text
        assert "info_filter = true" in text
