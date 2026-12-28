"""扩展注册表 — feature_gates.toml 单一开关源。

扩展层设计原则:
- 代码完整保留（物理不搬），运行时按 ``feature_gates.toml`` 控制可见性
- false = 路由不注册 + job 不调度 + 前端 tab 隐藏
- ``_load_gates()`` 读取失败时保守回退为"全部开启"（不伤害核心管道）
- CI/测试可通过环境变量 ``HOTSPOT_FEATURE_GATES`` (JSON) 覆盖开关
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import tomllib
from pathlib import Path

_logger = logging.getLogger(__name__)

_GATES_PATH = Path(__file__).resolve().parent.parent / "config" / "feature_gates.toml"

# v0.8.2 Y-A2: gate 读数热重载 — 5s TTL + mtime 变更检测 (info_filter 5s TTL 模式)。
# 语义边界 (诚实声明): 热重载只影响**运行时动态读数** (is_extension_enabled 的
# per-request 判定, 如 info_filter hook); 路由注册与
# job 调度是**启动期快照**, 增删 router/job 仍需重启生效。
_GATES_TTL = 5.0

# 全部扩展域名称（含无 router 的 security_graph —— 只占 job）
_EXTENSION_NAMES = (
    "mcp",
    # C-5 第二批 (v0.9.0): tech_stack 扩展域整体退役 (路由零消费 + gate 键删除)
    "security_graph", "secnews",
    # crm 域已整体删除 (migration 116), 不再登记
    # dsh 域已整体退役 (v0.8.10 P0-a, 2026-11-21 owner A5 裁决), 不再登记
    # v0.8 P1 info_filter: 独立资讯筛选门禁 (源级 allow/deny 名单, 实时启停)
    "info_filter",
    # DEV-0182 Workbench Focus: 兴趣引擎 (行为信号 + 域权重 + Feed 排序乘子)。
    # 内容门禁 L3, 与质量门禁 (info_filter) 分离; owner 裁决新建独立 gate。
    "interest_engine",
    # 2026-09-18 方案 B: 管线 LLM 三能力 — 语义门禁 / 分类增援 / NER 实体抽取。
    # 全部默认关; 消费点: info_filter_gate.filter_items / auto_classifier /
    # t1_raw_to_refine (spec: docs/superpowers/specs/2026-09-18-*.md)
    "semantic_filter",
    "ai_classify",
    "pipeline_ner",
    # v0.8.10 P0-b B2: 引擎基座 (agent-engine 受管子进程控制面 + 出站网关)。
    # 默认关; 消费点: agent_engine_api / agent_engine_gateway_api + main.py 启停钩子
    "agent_engine",
)

# 扩展→router 映射（每个 router 是 backend.api 中的模块名）
# 与 backend/api/_registry.py 的 gate 分支保持一致。
# 2026-11-19: codegarden / sync / skill_registry / user_skills / trigger_gate
# 域已整体删除 (owner 裁决真·全删), 对应 gate/router/job 登记同步移除。
EXTENSION_ROUTERS: dict[str, list[str]] = {
    "mcp": [
        # v0.11.0 P1-6 (F-11/FR-18): MCP 调试/适配/工具路由改为无条件 core；
        # mcp gate 仅保留为兼容键（勿删，历史 TOML/env 引用需可解析）。
    ],
    "secnews": [                  # 安全看板 (KL 管线 + Feed + Dashboard)
        "kl_pipeline_api",
        "secnews_dashboard_api",
        # feedback_api 已于 v0.9.0 V4-4 删除 (feedback_events 前端零调用, 死接口回收)
    ],
    # crm 块已随 CRM 域整体删除 (migration 116); dsh 块随 A5 退役
    # (agents_api 已于 v0.11.0 P0-3 退役 — D-01=①, 410 垫片)
    "info_filter": [              # v0.8 P1 独立资讯筛选门禁
        "info_filter_api",        #   /api/info-filter/* (CRUD + preview + gate)
    ],
    "interest_engine": [          # DEV-0182 Workbench Focus: 兴趣引擎
        "interest_api",           #   /api/interest/* (信号 + 权重 + reset)
    ],
    "agent_engine": [             # v0.8.10 P0-b B2: 引擎基座 (默认关)
        "agent_engine_api",       #   控制面 /api/agent-engine/status|start|stop|sessions
        "agent_engine_gateway_api",  # 出站网关 /api/agent-engine/v1/chat/completions (D1=a)
    ],
    # security_graph 不占 router (security / kl_* 属 core 核心安全数据),
    # 只控制 mitre_sync / cve_sync_to_security 两个 job
}

# P1-1 (v0.6.2): 扩展→job 归属表 (与 EXTENSION_ROUTERS 并列, 单一来源).
# 此前 _JOB_EXT_MAP 散落在 backend/scheduler/scheduler.py + 测试三处重复;
# 现统一在此声明, scheduler.py 与测试反向派生.
EXTENSION_JOBS: dict[str, list[str]] = {
    # C-5 第二批 (v0.9.0): tech_stack 块删除 — cg_drift_assess 系工坊四域
    # 清理后的陈旧条目 (scheduler 无此 job 实现, 见 test_feature_gates.py
    # test_registered_job_count 注释), 路由删除后扩展零消费
    "security_graph": [
        "mitre_sync",                       # MITRE ATT&CK 同步 (Sun 04:00)
        "cve_sync_to_security",             # CVE 同步到 security 实体 (1800s)
        "mp2_extract",                      # MP-2 事件类型实例化 (daily 03:30)
    ],
    "secnews": [
        "kl_pipeline_heartbeat",            # KL 管线心跳消费 (60s) — SECNEWS Phase 1
        "secnews_liveness_sweep",           # 书签存活三态批扫 (Sun 02:00 UTC) — S1-3
    ],
    "agent_engine": [
        # intel_extraction 已移出 (2026-12-01 B2 / DEV-0446): 推手链路须无条件跑,
        #   gate 关时服务层走 ai_hub 可见降级 (R2), 故 job 不再随 gate 停摆, 归 core。
        # workflow_sla_tick 已移出 (2026-11-30 DEV-0439): 确定性 DB 计算无引擎依赖, 归 core 无条件
        # v0.9.0 V2 (K2): 自动执行已审批 plan —— 真起引擎子进程, 必须随 gate 停摆
        "run_auto_execute_tick",
    ],
}

# 反向派生: job→扩展. 替代 scheduler.py 中重复的 _JOB_EXT_MAP.
JOB_TO_EXTENSION: dict[str, str] = {
    job: ext
    for ext, jobs in EXTENSION_JOBS.items()
    for job in jobs
}

# 默认关闭 (fail-closed): 新增扩展若漏登记 feature_gates.toml, 应当不注册、
# 不调度, 而不是在"全 API 无认证"的工作站上意外开放。
# 实测爆炸半径 0: 当前 9 个扩展名全部在 TOML 中显式声明。
_DEFAULT_GATES: dict[str, bool] = dict.fromkeys(_EXTENSION_NAMES, False)

# 纯兼容键 (v0.11.0 P1-6 后 P2 收口): 已被升 core 无条件注册的扩展
# (MCP 4 router), 仅因历史 TOML/env 仍需解析而保留; 不是真实可控开关
# — 不在 /api/settings/feature-gates 列表展示 (空转开关误导用户)。
_COMPAT_GATE_NAMES: frozenset[str] = frozenset({"mcp"})

_GATES_CACHE: dict[str, bool] | None = None
_GATES_MTIME_NS: int | None = None
_GATES_CHECKED_AT: float = 0.0


def _toml_mtime_ns() -> int | None:
    try:
        return _GATES_PATH.stat().st_mtime_ns
    except OSError:
        return None


def _load_gates() -> dict[str, bool]:
    """读取 feature_gates.toml；失败则保持 fail-closed 默认 (全关)；env 可覆盖。

    v0.8.2 Y-A2: TTL 窗口内直返缓存; 到期 stat 一次 mtime, 未变续期, 变了重读。
    重读失败 (语法错/文件暂缺) 时**保留旧缓存**并告警 — 运行中配置损坏
    不至于让全部扩展瞬间消失 (fail-closed 仅限"从未成功读过"的冷启动)。
    """
    global _GATES_CACHE, _GATES_MTIME_NS, _GATES_CHECKED_AT
    if _GATES_CACHE is not None:
        now = time.monotonic()
        if now - _GATES_CHECKED_AT < _GATES_TTL:
            return _GATES_CACHE
        mtime = _toml_mtime_ns()
        if mtime is not None and mtime == _GATES_MTIME_NS:
            _GATES_CHECKED_AT = now
            return _GATES_CACHE
        _logger.info("feature_gates.toml 变更, 热重载 gate 动态读数 (路由/job 注册仍以启动期快照为准)")

    gates = dict(_DEFAULT_GATES)

    try:
        with open(_GATES_PATH, "rb") as f:
            raw = tomllib.load(f).get("extensions", {})
        gates.update({k: bool(v) for k, v in raw.items() if k in _DEFAULT_GATES})
    except Exception as e:
        if _GATES_CACHE is not None:
            # 热重载路径: 配置损坏时保住旧读数, 不让扩展集体消失
            _logger.error(
                "feature_gates 热重载失败 (%s: %s); 沿用上次成功读数 (%d gate)",
                _GATES_PATH, e, len(_GATES_CACHE),
            )
            _GATES_CHECKED_AT = time.monotonic()
            return _GATES_CACHE
        # 冷启动: 不静默, 默认全关, 让"扩展集体消失"可被诊断而非猜测
        _logger.error(
            "feature_gates 读取失败 (%s: %s); 全部扩展按默认关闭处理",
            _GATES_PATH, e,
        )
    else:
        _GATES_MTIME_NS = _toml_mtime_ns()

    # CI/测试覆盖: HOTSPOT_FEATURE_GATES='{"extensions": {"dsh": false, ...}}'
    # 优先级: 默认 < TOML < env
    env_json = os.environ.get("HOTSPOT_FEATURE_GATES")
    if env_json:
        try:
            data = json.loads(env_json)
            override = data.get("extensions", data)
            gates.update({k: bool(v) for k, v in override.items() if k in _DEFAULT_GATES})
        except json.JSONDecodeError:
            pass

    _GATES_CACHE = gates
    _GATES_CHECKED_AT = time.monotonic()
    return _GATES_CACHE


def is_extension_enabled(name: str) -> bool:
    """扩展是否启用。未知名称按**关闭**处理 (fail-closed, 防漏登记即开放)。"""
    return bool(_load_gates().get(name, False))


def get_enabled_extensions() -> list[str]:
    """当前启用的扩展列表（按 EXTENSION_ROUTERS 顺序）。"""
    gates = _load_gates()
    return [name for name in EXTENSION_ROUTERS if gates.get(name, False)]


def get_extension_routers(name: str) -> list[str]:
    """扩展对应的 backend.api 模块名列表。"""
    return EXTENSION_ROUTERS.get(name, [])


def get_extension_jobs(name: str) -> list[str]:
    """P1-1: 扩展对应的 scheduler job 列表。"""
    return EXTENSION_JOBS.get(name, [])


def extension_names() -> list[str]:
    """全部扩展域名称 (含无 router 的 security_graph — 只占 job)。"""
    return list(_EXTENSION_NAMES)


def visible_extension_names() -> list[str]:
    """展示面 gate 名 (排除纯兼容键 — 它们不再是真实开关)。"""
    return [name for name in _EXTENSION_NAMES if name not in _COMPAT_GATE_NAMES]


def toml_explicit_keys() -> set[str]:
    """feature_gates.toml 中显式声明过的扩展键集合 (source=toml 判定用)。"""
    try:
        with open(_GATES_PATH, "rb") as f:
            raw = tomllib.load(f).get("extensions", {})
    except Exception:
        return set()
    return {k for k in raw if k in _DEFAULT_GATES}


def env_overrides() -> dict:
    """解析 HOTSPOT_FEATURE_GATES env (JSON)。非法/缺失返回 {} (不走 TTL 缓存)。"""
    env_json = os.environ.get("HOTSPOT_FEATURE_GATES")
    if not env_json:
        return {}
    try:
        data = json.loads(env_json)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def set_toml_gate(name: str, enabled: bool) -> None:
    """把某 gate 写回 feature_gates.toml — 文本级替换目标键行, 保留其余键与注释。

    写前 ``.bak`` 备份一次; 成功后 reset_gates() 使热重载缓存立即失效。
    未知 gate 抛 ValueError (调用方应先用 extension_names() 校验)。
    """
    if name not in _DEFAULT_GATES:
        raise ValueError(f"unknown gate: {name}")
    try:
        text = _GATES_PATH.read_text(encoding="utf-8")
    except OSError:
        text = "[extensions]\n"
    try:
        _GATES_PATH.with_suffix(_GATES_PATH.suffix + ".bak").write_text(text, encoding="utf-8")
    except OSError:  # pragma: no cover
        _logger.warning("feature_gates.toml 备份失败, 继续写入")
    new_line = f"{name} = {str(enabled).lower()}"
    # 目标键行 (容忍缩进与行内注释) — 命中则原位替换, 未命中追加到 [extensions] 节尾
    pattern = re.compile(
        rf"^(\s*){re.escape(name)}\s*=\s*(?:true|false)(\s*#.*)?$", re.MULTILINE
    )
    if pattern.search(text):
        new_text = pattern.sub(lambda m: f"{m.group(1)}{new_line}{m.group(2) or ''}", text)
    else:
        # 键行未命中 — 必须落进 [extensions] 节内, 而非盲目 append 文件尾
        # (多节 TOML 时文件尾属于最后一个节, 如 [jobs], 键会写错节)。
        lines = text.splitlines()
        ext_idx = None       # 最后一次出现的 [extensions] 节头行号
        next_section = None  # 该节之后第一个节头行号 (None = [extensions] 是最后一节)
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped == "[extensions]":
                ext_idx = i
                next_section = None
            elif ext_idx is not None and stripped.startswith("[") and stripped.endswith("]"):
                next_section = i
                break
        if ext_idx is None:
            # 无 [extensions] 节 — 追加节头再插键
            new_text = text.rstrip("\n") + "\n\n[extensions]\n" + new_line + "\n"
        elif next_section is not None:
            lines.insert(next_section, new_line)
            new_text = "\n".join(lines) + "\n"
        else:
            new_text = text.rstrip("\n") + "\n" + new_line + "\n"
    _GATES_PATH.write_text(new_text, encoding="utf-8")
    reset_gates()


def reset_gates() -> None:
    """清空缓存强制重读（测试用; Y-A2 起同时复位 TTL/mtime 状态）。"""
    global _GATES_CACHE, _GATES_MTIME_NS, _GATES_CHECKED_AT
    _GATES_CACHE = None
    _GATES_MTIME_NS = None
    _GATES_CHECKED_AT = 0.0


__all__ = [
    "EXTENSION_JOBS",
    "EXTENSION_ROUTERS",
    "JOB_TO_EXTENSION",
    "_COMPAT_GATE_NAMES",
    "env_overrides",
    "extension_names",
    "get_enabled_extensions",
    "get_extension_jobs",
    "get_extension_routers",
    "is_extension_enabled",
    "reset_gates",
    "set_toml_gate",
    "toml_explicit_keys",
    "visible_extension_names",
]
