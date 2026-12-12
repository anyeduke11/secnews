"""_registry_extensions.py — 路由注册表 extension/v1 半区 (DEV-0287 D5 拆分)。

R3 行数守卫: _registry.py 291>271, 按域分组拆两半 — 本文件承载 SecNews /
info_filter / v1 端到端 (case/judgment/action/run/
artifact/run-ledger/command-bar/quality/knowledge/legacy/signals/events);
core + feature-flag 区见 ``_registry_core.py``。调用顺序 = 原文件顺序。
"""
from __future__ import annotations

from fastapi import FastAPI


def register_extensions(app: FastAPI) -> None:
    """extension + v1 端到端区 (原 _registry.py L197-L289 逐字搬移)。"""
    from backend.extensions import is_extension_enabled

    # SecNews 整合 Phase 0: KL 管线 + 安全看板 (按 feature_gates 注册)
    if is_extension_enabled("secnews"):
        from backend.api import kl_pipeline_api, secnews_dashboard_api
        app.include_router(kl_pipeline_api.router, tags=["kl-pipeline"])
        app.include_router(secnews_dashboard_api.router, tags=["secnews"])
    # dsh 桥接层已整体退役 (v0.8.10 P0-a, 2026-11-21 A5);
    # agents_api 功能上属 pi/agent_bridge 面 — 改无条件注册
    from backend.api import agents_api
    app.include_router(agents_api.router, tags=["agents"])
    # v0.8 P1 info_filter: 独立资讯筛选门禁
    if is_extension_enabled("info_filter"):
        from backend.api import info_filter_api
        app.include_router(info_filter_api.router, tags=["info-filter"])
    # DEV-0182 Workbench Focus: 兴趣引擎 (行为信号 + 域权重 + reset)
    if is_extension_enabled("interest_engine"):
        from backend.api import interest_api
        app.include_router(interest_api.router, tags=["interest"])
    # v0.8.10 P0-b B2: 引擎基座 — 控制面 + 出站网关 (gate 默认关)
    if is_extension_enabled("agent_engine"):
        from backend.api import agent_engine_api, agent_engine_gateway_api
        app.include_router(agent_engine_api.router, tags=["agent-engine"])
        app.include_router(agent_engine_gateway_api.router, tags=["agent-engine-gateway"])

    # v1.0 T08: Case 端到端 (服务+API+UI) — 无 gate 限制
    from backend.api import case_api
    app.include_router(case_api.router, tags=["v1-cases"])
    # v1.0 T11: Judgment 端到端 (SK-02 cve-impact-brief) — 4 端点 (generate/list/get/publish)
    from backend.api import judgment_api
    app.include_router(judgment_api.router, tags=["v1-judgments"])
    # v1.0 T12: Action / Run / Artifact 端到端 (SK-03 inspection-materials + 验收)
    from backend.api import action_api
    app.include_router(action_api.router, tags=["v1-actions"])
    # v0.8.9 P1: generate/finish 端点拆分至 action_ops_api (FastAPI 0.139 嵌套惰性聚合
    # 不可用 — 两层 _IncludedRouter 嵌套实测 404), 注册面直挂; routers 97→98
    from backend.api import action_ops_api
    app.include_router(action_ops_api.router, tags=["v1-actions"])
    from backend.api import artifact_api, run_api
    app.include_router(run_api.router, tags=["v1-runs"])
    app.include_router(artifact_api.router, tags=["v1-artifacts"])
    # v0.8.9 P3 C3-4: ExecutionPlan 审批端点 (L1 计划层) — routers 98→99
    from backend.api import run_plan_api
    app.include_router(run_plan_api.router, tags=["v1-runs"])
    # v0.11.0 FR-8: run 回执静态读面 (builtin_fetch 白名单, 前缀独立避顺序契约)
    from backend.api import run_receipt_api
    app.include_router(run_receipt_api.router, tags=["v1-runs"])
    # v0.11.0 FR-16: 许可状态与离线激活 (D11=a, /settings 许可卡消费)
    from backend.api import license_api
    app.include_router(license_api.router, tags=["license"])
    # v0.8.6 P1-1 / M1: 提案审批循环 + Run 账本 (无条件 core)
    from backend.api import run_ledger_api
    app.include_router(run_ledger_api.router, tags=["run-ledger"])
    # v0.8.6 P1-4 / M4: 对话式命令栏 — DEV-0494 退役 (前端 CommandBar 随
    # DEV-0485 删除, /api/commands 零消费者; CommandBarService 本体暂留)
    # v0.8.6 P1-5: 质量门禁拒收回放 (无条件 core)
    from backend.api import quality_api
    app.include_router(quality_api.router, tags=["quality"])
    # v0.8.6 P2: 两层质量规则管理面 (无条件 core)
    from backend.api import quality_rules_api
    app.include_router(quality_rules_api.router, tags=["quality"])
    # v1.0 T13: Knowledge 端到端 (SK-04/05/06 知识发布/复用/复查)
    from backend.api import knowledge_api
    app.include_router(knowledge_api.router, tags=["v1-knowledge"])
    # v1.0 T16 收口: audit_log 查询 + LegacyMigrate API 暴露
    from backend.api import observability_audit_api
    app.include_router(observability_audit_api.router, tags=["observability-audit"])
    # C-5 (v0.9.0 R2): legacy_migrate_api / legacy_items_migrate_api /
    # legacy_migrate_v1_api 三路由 (8 端点, /api/dsh/legacy/*) 整体退役 —
    # 迁移能力保留在 service 层 (LegacyMigrateService(V1) / LegacyItemsMigrateService)
    # 与 job/CLI; HTTP 面由 main.register_retired_endpoint_shims 统一回 410 带迁移说明。
    # v1.0 T15: Signal API (Intel 入口真实化, 复用 T05 v1_signals)
    from backend.api import v1_signals_api
    app.include_router(v1_signals_api.router, tags=["v1-signals"])
    # v0.8.10 P2: 情报链 API (无条件 core — 引擎关闭时人工路径仍可用)
    from backend.api import intel_api
    app.include_router(intel_api.router, tags=["intel"])
    # 2026-12-08 DEV-0532: 资讯准入闸门 / 分阶段加工 (无条件 core —
    # 这是资讯链路的勤劳件, 不应随扩展 gate 关闭而消失)
    from backend.api import intel_gate_api
    app.include_router(intel_gate_api.router, tags=["intel-gate"])
    # v0.8.10 P3: 知识沉淀链 API (confirmed 情报 → knowledge draft, 无条件 core)
    from backend.api import v1_knowledge_intake_api
    app.include_router(v1_knowledge_intake_api.router, tags=["v1-knowledge"])
    # v0.8.10 P4: 画像与场景化建议 (人工 CRUD + 建议队列, 无条件 core)
    from backend.api import advice_api, advice_qa_api, org_profile_api
    app.include_router(org_profile_api.router, tags=["org-profile"])
    app.include_router(advice_api.router, tags=["advice"])
    # v0.11.0 B5 FR-12: advice 角色质检端点 (自 advice_api 拆出, 同前缀)
    app.include_router(advice_qa_api.router, tags=["advice"])
    # v0.11.0 B2 FR-5: 审批一屏六步流 (资源挂 advice 前缀, 同批退役 escalate)
    from backend.api import approval_flow_api
    app.include_router(approval_flow_api.router, tags=["approval-flow"])
    # v0.8.10 P5: 跟踪与理解 (投影/漏斗/积压/SLA/日报, 无条件 core)
    from backend.api import workflow_api
    app.include_router(workflow_api.router, tags=["workflow"])
    # v0.8.11 B3: 导航效率埋点 (接收 + 统计, 无条件 core)
    from backend.api import nav_api
    app.include_router(nav_api.router, tags=["nav"])
    # v0.8.12 B4.1: 工作台 KPI 面板 K1~K5 日粒度 (FR-P1-02 / AC-15, 无条件 core)
    from backend.api import workbench_kpi_api
    app.include_router(workbench_kpi_api.router, tags=["workbench-kpi"])
    # MP-2 (DEV-0218): 事件类型实例化 — 候选 2 文件拆分 (≤150 行守卫)
    from backend.api import event_technique_api, event_types_api
    app.include_router(event_technique_api.router, tags=["event-technique"])
    app.include_router(event_types_api.router, tags=["event-technique"])
    from backend.api import cubox_import_api  # UI 收尾批 C2 (DEV-0195): cubox 导入兜底
    app.include_router(cubox_import_api.router, tags=["knowledge"])
    from backend.api import auto_intake_api  # 2026-09-26: 自动入管配置 (settings 子路径)
    app.include_router(auto_intake_api.router, tags=["settings"])


__all__ = ["register_extensions"]
