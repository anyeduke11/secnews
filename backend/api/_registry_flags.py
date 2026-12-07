"""_registry_flags.py — 历史 flag 接线区 (DEV-0287 D5 二次拆分)。

R3 行数守卫: _registry_core.py 190>150 — core 无条件注册区与历史 flag
接线区再分半。D-6 (DEV-0516) 配置单轨: 原 8 个 ``config.feature_*`` 路由
开关 (tag/auto_extract/review/annotation/tech_stack/unified_search/recommend/
digest) 已全部转无条件注册 — 均为 core 白名单路由且默认恒真, 字段开关与
「core 永不消失」矛盾; 现存活闸仅剩 extensions gate (mcp) 与
``feature_mcp`` (MCP server 本体双开关)。
调用顺序 = 原 _registry.py 顺序 (告警 v2/v1 注册序契约已随 C-5 解除)。
C-5 第二批 (v0.9.0): tech_stack 扩展域整体退役 (gate 键/路由/job 映射同删),
kl_metrics/kl_rollback/image/knowledge_classify 零消费路由退场, 垫片见
main._RETIRED_PREFIXES。
"""
from __future__ import annotations

from fastapi import FastAPI


def register_flags(app: FastAPI) -> None:
    """feature flag 接线区 (原 _registry_core.py L117-L196 逐字搬移)。"""
    import backend.api.annotations as annotations_api  # v1.7 Phase 2: 笔记空间
    import backend.api.kl_compounding_api as kl_compounding_api  # Phase 13: 复利仪表盘
    import backend.api.kl_planning_api as kl_planning_api  # Phase 13: 规划动作 API
    from backend.api import (
        alert_api as alert_api_v2,  # Phase 12: 告警系统 v2
    )
    from backend.api import (
        digests,  # v1.7 Phase 4: 简报
        extract,  # v1.7 Phase 1: 标签自动提取
        knowledge_imported,  # v1.8 Phase 8: 资讯收藏聚合视图
        mcp,  # v1.7 Phase 7: MCP 调试端点 (/api/mcp/*)
        mcp_adapters,  # v1.7 Phase 7: MCP 适配端点
        mcp_agent_tools,  # v1.8: 4 个 Agent 侧写 tool
        recommend,  # v1.7 Phase 4: 上下文推荐
        reviews,  # v1.7 Phase 2: SM-2 间隔复习 + migration 120 管理面
        reviews_manage,
        search,  # v1.7 Phase 3: 统一跨层搜索
        tags,  # v1.7 Phase 1: 标签管理
    )
    from backend.extensions import is_extension_enabled

    # D-6 (DEV-0516): 原 config.feature_tag/auto_extract/review/annotation 开关
    # 转无条件 (core 路由不挂字段开关)
    app.include_router(tags.router, tags=["tags"])
    app.include_router(extract.router, tags=["extract"])
    app.include_router(reviews.router, tags=["review"])
    # migration 120: 管理面端点 (forecast/undo/PATCH/DELETE/history/cards)
    app.include_router(reviews_manage.router, tags=["review"])
    app.include_router(annotations_api.router, tags=["annotation"])
    # C-5 第二批 (v0.9.0): tech_stack 路由 + extensions gate 整体退役,
    # 垫片见 main._RETIRED_PREFIXES
    # Phase 12: 告警系统 v2 (不依赖 feature flag，随 app 启动)
    # C-5 (v0.9.0 R2): v1 告警规则/实例路由已整体退役 (11 端点) —
    # /api/alerts/v2/unread-count 成为唯一 alerts 路由, 历史「v2 先于 v1 注册
    # 否则被 GET /api/alerts/{alert_id} 捕获」契约随之解除; 退役前缀由
    # main.register_retired_endpoint_shims 统一回 410 带迁移说明。
    app.include_router(alert_api_v2.router, tags=["alerts-v2"])
    # D-6 (DEV-0516): 原 feature_unified_search/recommendation/digest 开关转无条件
    app.include_router(search.router, tags=["search"])
    app.include_router(recommend.router, tags=["recommend"])
    app.include_router(digests.router, tags=["digest"])
    # v1.8 Phase 8: 追抓资讯 — C-5 (v0.9.0 R2) HTTP 面退役 (零消费 5 端点);
    # watchdog/collect job 直接调 catchup_service.enqueue_catchup, 不受影响
    # v1.8 Phase 8: 资讯收藏聚合视图
    app.include_router(knowledge_imported.router, tags=["knowledge-imported"])
    # v1.7 Phase 7: MCP server routers (v0.4.3: 由 feature_gates 控制)
    if is_extension_enabled("mcp"):
        app.include_router(mcp.router, tags=["mcp"])
        app.include_router(mcp_adapters.router, tags=["mcp-adapters"])
        # v1.8 Phase 8: 4 个新 MCP tool (副作用模式)
        app.include_router(mcp_agent_tools.router, tags=["mcp-agent-tools"])
        # v0.6 Phase 5 commit 3: MCP tool 扩展 (kl_*; dsh_* 随 2026-11-21 A5 退役)
        from backend.api import mcp_phase5_tools
        app.include_router(mcp_phase5_tools.kl_router, tags=["mcp-kl-tools"])
    # C-5 第二批 (v0.9.0): kl_metrics_api / kl_rollback_api 退役 (零消费)
    # Phase 13: 复利仪表盘 API
    app.include_router(kl_compounding_api.router, tags=["kl-compounding"])
    # Phase 13: 规划动作 API
    app.include_router(kl_planning_api.router, tags=["kl-planning"])
    # v0.5 §18.4: wiki_* MCP 工具族 (llm-wiki-2.0 消费面)
    from backend.api import wiki_tools
    app.include_router(wiki_tools.router, tags=["wiki-tools"])
    # Phase 16: Hybrid AI — LLM 状态 API
    from backend.api import llm_status
    app.include_router(llm_status.router, tags=["llm"])
    # DEV-0244: LLM 模型池 (内置平台目录 + /models 探测; pi Agent 单列不在此)
    from backend.api import llm_pool_api
    app.include_router(llm_pool_api.router, tags=["llm-pool"])
    # C-5 第二批 (v0.9.0): image API 退役 (零消费; ai_hub 服务层保留)
    # v0.7 Batch ③: 观测面 query API (无条件注册, 是基础设施)
    from backend.api import observability_router
    app.include_router(observability_router.router, tags=["observability"])
    # v0.8.6 P0-5 (M5 最小版): 统一 run record 查询 — job 失败/错过 UI 可查
    from backend.api import ops_runs_api
    app.include_router(ops_runs_api.router, tags=["ops"])
    # DEV-0287 (D5): 拆分半区聚合挂载 (URL 零变更)
    # C-5 第二批 (v0.9.0): knowledge_classify_api 退役 (零消费)
    from backend.api import quality_rules_dry_run_api  # quality_rules dry-run 拆出
    app.include_router(quality_rules_dry_run_api.router, tags=["quality"])


__all__ = ["register_flags"]
