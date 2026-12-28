"""死接口退役统一 410 垫片 — 数据表 + 注册函数 (v0.8.8 R-13 / v0.9.0 C-5 / v0.11.0 R1).

从 ``backend/main.py`` 抽出 (v0.11.0 R1 剃刀批次), 让 main.py 不再承载 20+ 条
退役前缀的字典字面量 (原样搬移, 语义零变更; main.py 仍 re-export 兼容既有
``from backend.main import _RETIRED_PREFIXES / register_retired_endpoint_shims``)。
落 ``backend/`` 顶层而非 ``backend/api/`` (后者有 ≤150 行硬规则, 本表约 300 行)。

口径: 「已退役」必须可与「从未存在」区分 (410 ≠ 404), 响应体恒定五键:
detail / code / deprecated_since / replacement / sunset_date。不经
``include_router``, 故 generate_meta 的 router 计数不受影响。匹配顺序:
真实路由先于垫片 (register_routers 在 main 中先调用) — 存活端点
(如 /api/alerts/v2/unread-count) 不会被前缀垫片吞掉。

v0.11.0 P2 (2026-12-28) 405 修正: 活端点**方法错** (如 POST
/api/reports/daily/overview) 原本会被前缀垫片接成 410 — 语义错 (端点还活着,
只是方法不允许; 应 405 + Allow)。注册时快照 app.openapi() 活端点表; 垫片
命中时若该路径有活路由 → 返 405 + Allow (列出允许方法), 否则 410。
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

# v0.8.8 R-13 (PRD §4.13 P1-18) + C-5 (v0.9.0 R2) + v0.11.0 R1 (决策卡 1=A / 卡 3 前半)
# 前缀 → 五键信封。v0.11.0 R1 新增 13 条 (旧 KL legacy 9 + reports 2 + secnews 2)
# + /api/v1/signals, replacement 按 docs/audit/zero_consumption_disposition_2026-12-22.md §1。
# 前缀选最具体值, 靠「真实路由先于垫片」注册序保证不吞存活面
# (reports/daily|monthly/overview、secnews/stats、kl/pipeline/stats 等仍活)。
_METHOD_KEYS = ("get", "post", "put", "patch", "delete", "head", "options")


_RETIRED_PREFIXES: tuple[tuple[str, dict], ...] = (
    (
        "/api/todos",
        {
            "detail": "todos 域已于 v0.8.8 退役",
            "code": "E_GONE",
            "deprecated_since": "0.8.8",
            "replacement": "/action",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/commands",
        {
            "detail": "对话式命令栏 (M4) 已于 v0.9.0 退役",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/alerts",
        {
            "detail": "告警规则/实例 API (v1) 已于 v0.9.0 退役; 告警评估由调度器自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/api/alerts/v2/unread-count",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/catchup",
        {
            "detail": "追抓手动 API 已于 v0.9.0 退役; 自动追抓由调度器 watchdog 执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "scheduler: catchup watchdog",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/dsh/legacy",
        {
            "detail": "legacy 数据迁移 API 已于 v0.9.0 退役; 迁移能力保留在 service 层与 job",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": None,
            "sunset_date": "0.9.0",
        },
    ),
    # C-5 第二批 (v0.9.0): 零消费 15 端点 / 6 路由退役, 7 条前缀按共享前缀
    # 冲突裁剪 — /api/kl/metrics 吞 counters/stage-counts 子路径;
    # /api/kl/health 与 /api/kl/rollback 分列 (互不吞并, 亦不吞 kl_* 存活路由);
    # /api/ops/kpi 不可写 /api/ops (ops_runs_api /api/ops/runs 存活);
    # /api/knowledge/classify 不吞 /api/knowledge 存活面。
    (
        "/api/tech-stack",
        {
            "detail": "技术栈管理 API 已于 v0.9.0 退役 (零消费 + tech_stack 扩展域整体退役)",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": None,
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/image",
        {
            "detail": "图片生成/图理解 HTTP 端点已于 v0.9.0 退役 (零消费); 能力保留在 ai_hub 服务层供内部链路调用",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/ai_hub.image_service",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/metrics",
        {
            "detail": "KL 触发器指标 HTTP 端点已于 v0.9.0 退役 (零消费); 指标仍由进程内单例采集",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: backend/metrics/kl_metrics",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/health",
        {
            "detail": "KL 管线健康检查端点已于 v0.9.0 退役 (零消费); 健康检查统一走 /api/health",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/api/health",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/rollback",
        {
            "detail": "KL 回滚 HTTP 端点已于 v0.9.0 退役 (零消费); 回滚能力保留在 T5Trigger 服务层",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/triggers.T5Trigger.rollback",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/knowledge/classify",
        {
            "detail": "知识分类 HTTP 端点已于 v0.9.0 退役 (零消费); 分类由管线 job 自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "job: knowledge_classify_job",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/ops/kpi",
        {
            "detail": "新口径 KPI HTTP 端点已于 v0.9.0 退役 (零消费); KPI 计算保留在 kpi_service 供内部消费",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/kpi_service",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/agents",
        {
            "detail": (
                "旧 pi agent 旁路 API 已于 v0.11.0 退役 (F-03 / D-01=①); "
                "旧接口绕过 agent_engine 网关/gate/token, 执行统一走受管引擎"
            ),
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/agent-engine/sessions",
            "sunset_date": "0.11.0",
        },
    ),
    # v0.11.0 R1 剃刀批次 (决策卡 1=A / 卡 3 前半): 旧 KL legacy 13 + /api/v1/signals
    # 从 include_in_schema=False 隐藏升级为 410 五键信封, 并删 handler 实现。
    (
        "/api/kl/concepts",
        {
            "detail": "旧概念列表 API 已于 v0.11.0 退役 (零消费); 概念面走 /api/knowledge/concepts",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/knowledge/concepts",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/graph",
        {
            "detail": "旧 graph.json 直读 API 已于 v0.11.0 退役 (零消费); 知识图谱走 /api/knowledge/*",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/knowledge",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/import/bookmarks",
        {
            "detail": "旧书签导入 API 已于 v0.11.0 退役 (零消费); 导入走 /api/knowledge/bookmarks/import",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/knowledge/bookmarks/import",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/items",
        {
            "detail": "旧 wiki items 直读/直写 API 已于 v0.11.0 退役 (零消费); 读写走 /api/knowledge/items/{item_id}",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/knowledge/items/{item_id}",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/liveness",
        {
            "detail": "旧书签存活三态 API 已于 v0.11.0 退役 (零消费); 存活信息含于 /api/kl/pipeline/stats",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/kl/pipeline/stats",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/pipeline/advance",
        {
            "detail": "旧手动推进 API 已于 v0.11.0 退役 (零消费); 推进由 kl_pipeline_heartbeat job 自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "job: kl_pipeline_heartbeat",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/pipeline/drain",
        {
            "detail": "旧手动消费 API 已于 v0.11.0 退役 (零消费); 消费由 kl_pipeline_heartbeat job 自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "job: kl_pipeline_heartbeat",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/kl/pipeline/retry",
        {
            "detail": "旧手动重试 API 已于 v0.11.0 退役 (零消费); 重试由 kl_pipeline_heartbeat job 自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "job: kl_pipeline_heartbeat",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/reports/daily",
        {
            "detail": "旧日报直读 API 已于 v0.11.0 退役 (零消费); 日报走 /api/reports/daily/overview",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/reports/daily/overview",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/reports/monthly",
        {
            "detail": "旧月报直读 API 已于 v0.11.0 退役 (零消费); 月报走 /api/reports/monthly/overview",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/reports/monthly/overview",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/secnews/feed",
        {
            "detail": "旧看板聚合 feed API 已于 v0.11.0 退役 (零消费); feed 走 /api/hotspots",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/hotspots",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/secnews/knowledge",
        {
            "detail": "旧看板知识库统计 API 已于 v0.11.0 退役 (零消费); 知识库走 /api/knowledge/items",
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/knowledge/items",
            "sunset_date": "0.11.0",
        },
    ),
    (
        "/api/v1/signals",
        {
            "detail": (
                "v1 受管信号读面已于 v0.11.0 退役 (v1_signals 停写 24 天+, 零消费); "
                "信号走 /api/hotspots"
            ),
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/hotspots",
            "sunset_date": "0.11.0",
        },
    ),
)


def _live_endpoint_table(app: FastAPI) -> list[tuple[list[str], tuple[str, ...]]]:
    """活端点快照: [(路径段列表, 允许方法元组)] — 来自 app.openapi()。

    ``app.openapi()`` 不含 410 垫片自身 (include_in_schema=False) ⇒ 恰为真路由。
    快照失败退空表 ⇒ 垫片退化纯 410 (不因快照失败打断启动)。
    """
    out: list[tuple[list[str], tuple[str, ...]]] = []
    try:
        paths = (app.openapi() or {}).get("paths") or {}
    except Exception:
        return out
    for tpl, ops in paths.items():
        if not isinstance(ops, dict):
            continue
        methods = tuple(sorted(
            str(m).upper() for m in ops if str(m).lower() in _METHOD_KEYS
        ))
        segs = [s for s in str(tpl).strip("/").split("/") if s]
        if methods and segs:
            out.append((segs, methods))
    return out


def _live_methods_for_path(path: str, table: list[tuple[list[str], tuple[str, ...]]]) -> tuple[str, ...]:
    """请求路径命中活端点模板 → 该端点允许的方法; 无命中 → ()。"""
    segs = [s for s in path.strip("/").split("/") if s]
    if not segs:
        return ()
    for tpl_segs, methods in table:
        if len(tpl_segs) != len(segs):
            continue
        if all(
            (t.startswith("{") and t.endswith("}")) or t == s
            for t, s in zip(tpl_segs, segs, strict=True)
        ):
            return methods
    return ()


def register_retired_endpoint_shims(app: FastAPI) -> None:
    """注册已退役端点的 410 Gone 垫片 (统一五键迁移说明)。"""
    methods = ["GET", "POST", "PUT", "PATCH", "DELETE"]
    live = _live_endpoint_table(app)

    for prefix, body in _RETIRED_PREFIXES:
        def _make(prefix: str, body: dict, live: list):
            # 用工厂闭包而非默认参数: 避免 FastAPI 把 _body 解析成请求体参数
            # (否则 POST 时响应体被请求 JSON 覆盖, 丢失五键迁移说明)
            def _retired(rest: str = ""):
                path = f"{prefix}/{rest.lstrip('/')}" if rest else prefix
                allowed = _live_methods_for_path(path, live)
                if allowed:
                    # 活端点方法错 → 405 + Allow (不把「还活着的端点」说成 410)
                    return JSONResponse(
                        status_code=405,
                        headers={"Allow": ", ".join(allowed)},
                        content={
                            "detail": "Method Not Allowed",
                            "allow": list(allowed),
                        },
                    )
                return JSONResponse(status_code=410, content=body)

            return _retired

        handler = _make(prefix, body, live)
        app.api_route(prefix, methods=methods, include_in_schema=False)(handler)
        app.api_route(
            f"{prefix}/{{rest:path}}", methods=methods, include_in_schema=False
        )(handler)
