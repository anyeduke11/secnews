"""Core 管道路由器白名单 — 永远注册，不受扩展开关影响。

模块名对应 ``backend.api`` 下的 router 模块（含 annotations/alert_api
别名，不含 mcp_config/mcp_types/middleware 等非 router 模块）。

v0.8.6 P0-8 (审计 E11, 2026-10-02) 白名单语义重组:
- ``CORE_ROUTERS``      = ``_registry.py`` 中**无条件** include_router 的模块
  (此前 45 项中 8 项实为 ``config.feature_*`` 条件注册 — 白名单在撒谎;
  另有 23 个无条件注册模块漏登记 — 完整性从无断言)。
- ``CONDITIONAL_ROUTERS`` = core 域但按 ``config.feature_*`` flag 条件注册
  的模块 (v1.8 flag 接线: flag=False 时不注册)。
- ``backend/extensions.EXTENSION_ROUTERS`` = 按 ``is_extension_enabled``
  (feature_gates.toml) 条件注册的扩展域模块 (不在本文件)。

D-6 (DEV-0516) 配置单轨: 原 CONDITIONAL_ROUTERS 8 项 (tags/extract/reviews/
reviews_manage/annotations/search/recommend/digests) 已移入 CORE_ROUTERS
无条件注册 — 字段开关全部删除, CONDITIONAL_ROUTERS 置空保留占位。

完整性由 ``backend/tests/test_core_routers_completeness.py`` AST 静态核对:
_registry.py 实际注册面必须与三张表逐一对上, 新增 router 漏登记即 CI 红。
"""
from __future__ import annotations

from backend.extensions import EXTENSION_ROUTERS

# 无条件注册 (register_all 顶层 include_router) — 启动即注册, 不受任何开关影响
CORE_ROUTERS: frozenset[str] = frozenset({
    # 采集管道
    # R-01: "trends" 已随趋势端点退役移除 (trend_repo/表保留, 仅 router 退场)
    # R-02: "categories" 已随分类元数据端点退役移除 (count_by_category 保留)
    "hotspots", "sources", "health",
    "health_stats",  # Batch 2: /api/stats 自 health.py 拆出 (P0-8 补登记)
    "export", "proxy", "quality", "refresh",
    # C-5 (v0.9.0 R2): "catchup" HTTP 面退役 (服务层 catchup_service 保留供 watchdog/job)
    # 知识库
    "knowledge", "knowledge_chunks_api", "knowledge_imported",
    "mode",
    # 深读/图谱/合规 (v0.6 Phase 4; P0-8 补登记)
    "deep_read", "cve_analytics", "compliance",
    # 行动层
    # DEV-0178: "bid_alert" 已随标讯剔除移除 (core 白名单同步)
    # R-13: "todos" 已随待办域退役移除 (repo/表保留, 仅 router 退场)
    "content",
    "reports", "maintenance",
    # 复利引擎 (kl_* core 域)
    # C-5 第二批 (v0.9.0): kl_metrics_api / kl_rollback_api 随零消费退役移出
    "kl_compounding_api", "kl_planning_api",
    "attention_events_api",
    # 系统
    "settings", "cache", "events", "favorites", "history", "security",
    "content_preferences_api",  # DEV-0315: 内容偏好 (自 settings.py 拆出, R3 行数守卫)
    "alert_api",  # Phase 12 告警 v2 (无条件; v1 已随 C-5 退役)
    "llm_status",
    "llm_pool_api",  # DEV-0244: LLM 模型池 (P0-8 补登记)
    # C-5 第二批 (v0.9.0): "image" 随零消费退役移出白名单
    # 存量 bug 清扫 C4: 以下模块在 _registry.py 无条件注册 (事实 core),
    # 但此前未登记白名单 → 防漂移覆盖不完整
    "wiki_tools", "observability_router",
    # v0.8.6 P0-5: 统一 run record 查询 (基础设施, 无条件注册)
    "ops_runs_api",
    # v0.11.0 P1-6 (F-11/FR-18): MCP 调试/适配/kl 工具路由 unconditional（21/21）
    "mcp", "mcp_adapters", "mcp_agent_tools", "mcp_phase5_tools",
    # C-5 第二批 (v0.9.0): "kpi_api" 随零消费退役移出白名单
    # ungated 基础设施 (gate 管理面自身不受 gate 限制; P0-8 补登记)
    "mcp_settings_api", "settings_flags_api",
    # v1.0 端到端 API (T08-T18/C13/MP-2 等, 无 gate 限制; P0-8 补登记)
    "case_api", "judgment_api", "action_api", "action_ops_api", "run_api", "artifact_api",
    "run_ledger_api",  # v0.8.6 P1-1: proposal 审批 + Run 账本
    "run_plan_api",  # v0.8.9 C3-4: ExecutionPlan 审批 (默认拒绝, 无 gate 限制)
    "run_receipt_api",  # v0.11.0 FR-8: run 回执静态读面 (builtin_fetch 白名单)
    "license_api",  # v0.11.0 FR-16: 许可三态 + 离线激活 (D11=a)
    # DEV-0494: "command_bar_api" 随 /api/commands 退役移出白名单
    "quality_api",  # v0.8.6 P1-5: 拒收回放
    "quality_rules_api",  # v0.8.6 P2: 两层质量规则管理面
    "quality_rejection_api",  # DEV-0287 D5: 拒绝统计/信源信誉查询 (quality.py 拆出)
    "quality_rules_dry_run_api",  # DEV-0287 D5: dry-run 预览 (quality_rules_api 拆出)
    "knowledge_api",
    # C-5 第二批 (v0.9.0): "knowledge_classify_api" 随零消费退役移出白名单
    "observability_audit_api",
    # C-5 (v0.9.0 R2): legacy_migrate_api / legacy_items_migrate_api /
    # legacy_migrate_v1_api 随死接口退役移出白名单 (410 垫片统一语义)
    "v1_signals_api",
    "intel_api",  # v0.8.10 P2: 情报链 (无条件注册, 引擎关闭时人工路径可用)
    "intel_gate_api",  # DEV-0532: 准入闸门 / 分阶段加工 (无条件注册)
    "v1_knowledge_intake_api",  # v0.8.10 P3: 情报 → 知识沉淀 (无条件注册)
    "org_profile_api",  # v0.8.10 P4: 组织画像 CRUD (无条件注册)
    "advice_api",  # v0.8.10 P4: 场景化建议 (无条件注册)
    "advice_qa_api",  # v0.11.0 B5 FR-12: advice 角色质检 (挂 advice 前缀, 无条件注册)
    "approval_flow_api",  # v0.11.0 B2 FR-5: 审批一屏六步流 (挂 advice 前缀, 无条件注册)
    "workflow_api",  # v0.8.10 P5: 跟踪与理解 (投影/漏斗/积压/SLA/日报, 无条件注册)
    "nav_api",  # v0.8.11 B3: 导航效率埋点 (接收 + 统计, 无条件注册)
    "workbench_kpi_api",  # v0.8.12 B4.1: 工作台 KPI 面板 K1~K5 日粒度 (无条件注册)
    "event_technique_api", "event_types_api",
    "cubox_import_api", "auto_intake_api",
    # v0.11.0 P0-3 (F-03 / D-01=①): agents_api 已退役并从注册面移除
    # (410 垫片见 backend/main.py::_RETIRED_PREFIXES)
    # D-6 (DEV-0516): 原 CONDITIONAL_ROUTERS 8 项转无条件注册 (config.feature_*
    # 字段开关整体删除, 见 _registry_flags.py)
    "tags", "extract", "reviews", "reviews_manage", "annotations",
    "search", "recommend", "digests",
})

# core 域按 config.feature_* flag 条件注册的模块 (v1.8 接线)。
# D-6 (DEV-0516) 置空保留占位: 原 8 项已移入 CORE_ROUTERS — 若 _registry
# 再出现 config.feature_* 分支必须登记于此, 否则完整性守卫
# (test_core_routers_completeness 双向核对) CI 红。
CONDITIONAL_ROUTERS: frozenset[str] = frozenset()

# 防漂移断言 (P0-8 扩为三向): core / conditional / extension 三表互不重叠,
# 程序员错误时 import 即炸。完整性 (漏登记) 由
# backend/tests/test_core_routers_completeness.py AST 核对。
_EXT_MODULES = {m for mods in EXTENSION_ROUTERS.values() for m in mods}
_overlap = (CORE_ROUTERS | CONDITIONAL_ROUTERS) & _EXT_MODULES
if _overlap:
    raise AssertionError(
        f"core/conditional/extension router overlap: {sorted(_overlap)}"
    )
_inner_overlap = CORE_ROUTERS & CONDITIONAL_ROUTERS
if _inner_overlap:
    raise AssertionError(
        f"core/conditional router overlap: {sorted(_inner_overlap)}"
    )

__all__ = ["CONDITIONAL_ROUTERS", "CORE_ROUTERS"]
