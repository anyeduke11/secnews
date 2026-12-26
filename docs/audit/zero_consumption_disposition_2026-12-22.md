# 零消费接口处置登记（P2-2 · 2026-12-23）

> 输入：`docs/audit/zero_consumption_2026-12-22.json`（strict 口径 80 个零直接消费 operation）。
> 原则：零消费 ≠ 一律删除；先区分 **真消费者（模板拼接/MCP/Agent）**、**旧版同义**、**运维/内部**、**待证**、**可退役旧接口**。
> 结论：本次已把 7 个旧版同义接口（`/api/kl/*` 9 操作）与 2 个旧报告接口（`/api/reports/daily|monthly`）、2 个旧看板接口（`/api/secnews/feed|knowledge`）从 OpenAPI 面隐藏（`include_in_schema=False` + `deprecated=True`，实现保留兼容、不破坏旧客户端）；其余 66 个逐条给出 disposition（保留给运维/内部能力并登记，或列待证），并在 `backend/tests/test_zero_consumption_guard.py` 锁定。

## 1. 本次隐藏的 OpenAPI 面（13 ops）

| # | method + path | 处置 | 替代入口 | 依据 |
|---|---|---|---|---|
| 1 | GET `/api/kl/concepts` | 隐藏 + deprecated | `GET /api/knowledge/concepts` | 同义概念列表；前端/MCP/Agent 无消费 |
| 2 | GET `/api/kl/graph` | 隐藏 + deprecated | `/api/knowledge/*`（知识图谱面） | 旧 graph.json 直读；无消费 |
| 3 | POST `/api/kl/import/bookmarks` | 隐藏 + deprecated | `POST /api/knowledge/bookmarks/import` | 旧导入同义；无消费 |
| 4-5 | GET/PUT `/api/kl/items/{item_id}` | 隐藏 + deprecated | `GET/PATCH /api/knowledge/items/{item_id}` | 旧 wiki items 直写；安全回归保留 `test_kl_path_traversal.py` |
| 6 | GET `/api/kl/liveness` | 隐藏 + deprecated | `GET /api/kl/pipeline/stats`（`alive` 字段） | stats 已含存活信息；旧端点无消费 |
| 7 | POST `/api/kl/pipeline/advance` | 隐藏 + deprecated | `GET /api/kl/pipeline/stats` + 自动 `kl_pipeline_heartbeat` job | 手动推进旧入口无消费；自动心跳保留 |
| 8 | POST `/api/kl/pipeline/drain` | 隐藏 + deprecated | `GET /api/kl/pipeline/stats` + 自动 `kl_pipeline_heartbeat` job | 手动推进旧入口无消费；自动心跳保留 |
| 9 | POST `/api/kl/pipeline/retry` | 隐藏 + deprecated | `GET /api/kl/pipeline/stats` + 自动 `kl_pipeline_heartbeat` job | 手动推进旧入口无消费；自动心跳保留 |
| 10-11 | GET `/api/reports/daily`、`/api/reports/monthly` | 隐藏 + deprecated | `GET /api/reports/daily/overview`、`GET /api/reports/monthly/overview` | 旧版直接返 hotspots 列表；前端已用 overview |
| 12-13 | GET `/api/secnews/feed`、`/api/secnews/knowledge` | 隐藏 + deprecated | `/api/hotspots`、`/api/knowledge/items`、`/api/secnews/stats` | 旧看板聚合；前端走核心面 |

> 实现保留（仍可调用）以避免破坏外部旧客户端；只是在 OpenAPI（因此 MCP/Agent/文档消费面）不再暴露。

## 2. 真消费者（可从 zero 清单剔除，不在 disposition 表逐条）

| method + path | 消费方 |
|---|---|
| GET `/api/intel/detail`、GET `/api/v1/run-receipts` | Agent `builtin_fetch` 白名单（`backend/agent_engine/tools_registry.py`） |
| GET `/api/wiki/graph`、POST `/api/wiki/trace`、POST `/api/wiki/write` | MCP `MCP_TOOLS`（`wiki_*` 工具） |
| GET/POST/DELETE/PATCH `/api/sources/*`（custom/system/health/stats/trend/probe）、`/api/interest/reset`、`/api/recommend/...` 等 | 前端模板拼接/常量（`frontend/src/api/sources.ts`、`intelligence.ts`、`knowledge.ts`） |

## 3. 运维/内部保留清单（36 条，不删）

| 模块 | 端点 | 处置 |
|---|---|---|
| observability | `/api/observability/{channels,deliveries,llm-usage,sampling,timeseries,trace/{id},llm/health/{provider}/reset}` | 运维诊断面保留；建议后续转 CLI/RUNBOOK（P2 尾账） |
| attention | `/api/attention/orphans`、`POST /api/attention/orphans/cleanup` | 运维清理保留 |
| knowledge | watchdog start/status/stop、progress sync/{slug} GET/PATCH、projection/rebuild、summaries GET/weekly | 内部/运维保留（进度详情与周报生成待证） |
| quality | `/api/quality/logs`、`/api/quality/rejection-stats` | 观测面保留 |
| security | `/api/security/{enrich,mitre/cache,mitre/sync,terminology/*}` | 内部 job 直调 service；HTTP 保留兼容 |
| sources | `/api/sources/alerts`、`/api/sources/{sid}/probe` | 运维保留 |
| agent-engine | sessions CRUD+prompt、stop | 受管引擎控制面（受 token/gate 守卫） |
| 其他 | `/api/cache/stats`、`/api/export/rebuild`、`/api/history/archive`、`/api/maintenance/orphans`、`/api/content/templates`、`/api/cve/attack-data/load`、`GET /` | 诊断/运维/根页面保留 |

## 4. 待证（10 条）

`/api/agent-engine/sessions*`（外部 MCP/AI 客户端是否使用）、`/api/content/templates`、`/api/knowledge/progress/{slug}` GET/PATCH、`/api/knowledge/summaries` GET/POST weekly：当前无前端/脚本/MCP/Agent 调用证据，保留 1 个观察窗后再决定是否 410。

## 5. 验证守卫

`backend/tests/test_zero_consumption_guard.py`：
- 13 个废弃接口不得出现在 `backend.main.app.openapi()`（隐藏生效，防回退）；
- 旧路由仍可被 `kl_pipeline_api.router` 挂载（兼容面保留，非删除）；
- 登记文件存在且包含全部 13 个 path；
- `docs/audit/zero_consumption_2026-12-22.json` 的 80 项与当前面差异记录（无新增静默消失）。
