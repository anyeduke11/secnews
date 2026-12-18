# SecNews（hotspot）· 现状架构文档

> 📜 **状态标注 (2026-11-30)**: hotspot 活跃开发中 — 当前代码 **v0.8.10**（tag `v0.8.10` @ 39ad159，AI Native 引擎版收口：Pi 引擎嵌入 + 情报→知识→建议→工作流跟踪；远端推送待 owner）。
> **版本演进**见 [`docs/CHANGELOG.md`](CHANGELOG.md) 与 `git log`；历史 spec / 一次性审计见 `docs/archived/`。
> 本文档描述 **当前代码** 的真实架构，供新开发者快速理解系统。
> **定位**：现状导览（≤ 200 行）；下方「模块地图」指向 `docs/code-wiki/`（**注意：该目录为 v0.7.4 基线快照，非现行架构**）。
> 数字口径：迁移 169 文件（编号至 160，缺号 066-069；046 有 up/down 双文件；147 = dead tables DROP，149 = feedback 域退役，153 = command_log 退役，158-160 = v0.11.0 B1/B2 迁移）/ routers 86 / jobs 58 / collectors 19 / services 158 / core_routers 76 / MCP 21 / pytest 4,928+5skip / vitest 见 `docs/CHANGELOG.md`（2026-12-06 v0.9.0 R2 收口全量实测 4,928 passed / 5 skipped / 0 failed（899.51s，含 coverage TOTAL 89%；上一基线 2026-12-02 v0.9.0 V1 收口 4,945 — C-5 退役批删路由测试净减；5 skip 逐项原因见 `DEV_LOG.md` DEV-0461）; 上一基线 2026-12-01 v0.8.12 B4 收口实测; v0.9.0 V1（DEV-0461）+1 job `intel_backlog_sweep`，零 migration / 零 router / 零 service 新增； v0.8.10 收口 4,827+5skip / vitest 701；P0-a dsh 退役 −3 routers / −2 MCP; P0-b B2 引擎基座 +2 routers / +1 gate; P1 +1 job / +1 service / +1 迁移; P2 +1 job / +1 router / +1 service / +1 迁移; P3 +1 router / +1 service / +1 core_router / +1 迁移; P4 +2 router / +2 service / +2 core_router / +1 迁移; P5 workflow SLA/日报 +1 job / +1 迁移; v0.8.12 B4.1 工作台 KPI +1 router / +1 service / +1 core_router）。迁移/routers/jobs/collectors/services/core_routers/MCP 七量受 `scripts/generate_meta.py --check` 门禁管辖（D-4 / v0.9.0 R3 扩围：本行口径槽位与「模块地图」图内槽位双源同钉，AST 反推值由 `--fix` 写回，禁止手改；沿革 DEV-0458 → DEV-0513）；pytest/vitest 非 AST 反推口径，行内叙述保持人工维护。

---

## 一、系统总览

面向 **AI + 安全从业者** 的单机本地工作站：一个人 · 一台电脑 · 零外部服务。
全部能力共享同一个 FastAPI 进程与 SQLite 数据库，由 **SentinelShell NAV3 三菜单** 唯一壳承载
（`/` 资讯 → `/work` 工作台 → `/settings` 设置；2026-12-01 R4 由四菜单收口，下表 `/knowledge`
`/action` 路由树保留**直达**、仅菜单归属层并入三菜单）：

| # | 子系统 | 说明 | 入口 |
|---|--------|------|------|
| 01 | **SecNews 热点聚合** | 19 采集器 · 14 质量门禁 · 趋势/搜索/导出 · 信号面板 | `/` |
| 02 | **Knowledge LLM-Wiki** | `llm-wiki-2.0/` md 真源 · kl_pipeline 五阶段 · FTS5 · 案件队列 | `/knowledge` |
| 03 | **Action 行动闭环** | 案件队列 · 执行总览 · 事件审核 · 周报/月报 | `/action` |
| 04 | **Settings 设置** | 6 分区: 总览 / 通用 / 模型 / 采集 / 网络 / 运维 · pi agent | `/settings` |
| 05 | **Security Graph** | MITRE ATT&CK · NVD CVE · 等保/关基/数安法 | `/knowledge/process` |
| 06 | **Pi 引擎 (v0.8.10 / v0.8.11 B1)** | `backend/agent_engine/` 受管子进程 + 出站网关 (TLP 拦截 / 脱敏往返 / 工具白名单 **fail-closed**) · gate `agent_engine` **v0.8.11 R1 起默认开** (TOKEN 缺失仍拒 spawn / TOOLS 默认 none 零工具) | `/api/agent-engine/*` |

```
┌──────────────────────────────────────────────────────────────┐
│  Browser (React SPA, :8898) — SentinelShell NAV3 + sentinel + knowledge/
└───────────────┬──────────────────────────────────────────────┘
                │ HTTP / JSON / SSE
┌───────────────▼──────────────────────────────────────────────┐
│  FastAPI 单进程 (uvicorn, :8000) — 86 router / 158 services   │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐   │
│  │ collectors/  │→│ quality/     │→│ scheduler/ 58 jobs │   │
│  │ 19 BaseColl.  │  │ 14 gates     │  │ APScheduler         │   │
│  └──────┬───────┘  └──────┬───────┘  └─────────┬─────────┘   │
│         │                │                    │             │
│  ┌──────▼───────┐  ┌──────▼────────┐  ┌────────▼────────┐  │
│  │ api/ 86 router│  │ services/ 158 │  │ repository/ 53  │  │
│  │ (lazy 注册)   │  │ (业务编排)     │  │ (SQLite DAO)    │  │
│  └──────────────┘  └──────┬────────┘  └─────────────────┘  │
└─────────────────────────┬──────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────────┐
        ▼                 ▼                     ▼
  ┌──────────┐     ┌───────────────┐     ┌──────────────┐
  │ SQLite   │     │ llm-wiki-2.0/ │     │ cold_db_     │
  │ WAL+ATTACH│     │ (md 真源 + FTS) │     │ crypto.py    │
  │ HOT/WARM │     │ + watchdog    │     │ (COLD 密文备份)│
  │ /COLD    │     │ (P0-3 即时同步) │     └──────────────┘
  └──────────┘     └───────────────┘
```

**显式不引入**：Redis / PostgreSQL / Celery / Elasticsearch / Docker / Prometheus ——
单机本地场景下进程内缓存 + SQLite FTS5 + APScheduler 足够。

**深入文档指针表**（导览→细节）：

| 主题 | 详见 |
|---|---|
| ⚠️ **以下为 v0.7.4 历史快照**（`docs/code-wiki/`，非现行架构；仅作演进参考） | ↓ |
| 后端分层与数据流 | [docs/code-wiki/02-backend.md](code-wiki/02-backend.md) (397 行) |
| 前端架构 | [docs/code-wiki/03-frontend.md](code-wiki/03-frontend.md) (179 行) |
| 子系统详解 | [docs/code-wiki/04-subsystems.md](code-wiki/04-subsystems.md) (141 行) |
| 知识库体系 | [docs/code-wiki/04-subsystems.md](code-wiki/04-subsystems.md) §2 |
| 加密与备份 | [docs/code-wiki/02-backend.md](code-wiki/02-backend.md) §3 + §4 |
| 运维与部署 | [docs/code-wiki/05-running.md](code-wiki/05-running.md) (158 行) |
| 仓库整体布局 | [docs/code-wiki/01-architecture.md](code-wiki/01-architecture.md) (225 行) |
| Wiki 索引 | [docs/code-wiki/CODE_WIKI.md](code-wiki/CODE_WIKI.md) |
| 历史决策 | [docs/v0.5_refactor_plan/README.md](archived/2026-09-09-sweep/v0.5_refactor_plan/README.md) |
| 代码审计 | [docs/CODE_AUDIT_2026-08-28.md](archived/2026-09-09-sweep/CODE_AUDIT_2026-08-28.md) |

---

## 二、全站数据视图（Hot / Warm / Cold / Frozen · v0.5）

> 单机工位机按"温度层"分层, 让热/温/冷/冻各自的 I/O、备份、加密策略独立。
> 详见 `docs/v0.5_storage_design.md` (691 行)。

| 温度层 | 文件 | 大小目标 | 加密 | 备份策略 |
|--------|------|----------|------|----------|
| **HOT** (主库) | `backend/hotspot.db` | <80 MB | 否 | 每日 WAL 增量 + 周日 full |
| **WARM** (业务流水) | `backend/hotspot-warm.db` | <80 MB | 否 | 周增量 |
| **COLD** (审计/历史) | `backend/hotspot-cold.db` | <500 MB | **Fernet envelope** | 周 full (密文) |
| **FROZEN** (资产/真源) | `llm-wiki-2.0/*.md` + `workspace/` | ~20 MB | 否 | git + 增量 zip |

启动期 `db.get_connection()` 自动 ATTACH `hotspot-warm.db AS warm` + `hotspot-cold.db AS cold`；
生产 repo 代码对 WARM 表写操作必须指 `warm.` alias（如 `INSERT INTO warm.crawler_runs`）。

COLD 加密: `scripts/cold_db_crypto.py encrypt|decrypt|verify`，格式 `<16-byte salt><Fernet token>` → `hotspot-cold.db.enc`。

---

## 三、关键技术债务与路线图

| # | 项 | 状态 |
|---|----|------|
| 1 | **data/judge/action 三层目录** | v0.7.0 已物理删除; 工作台统一为 /secnews (v0.6.3 workbench 并入) |
| 2 | **dsh 认知大脑** | v0.8.10 P0-a (2026-11-24) 已整体退役: 运行时/控制面/gate/MCP 工具/前端卡全删, 生成路径收敛 ai_hub 直调; pi 执行 agent 经 /api/agents/* |
| 3 | **6 cognitive modes** (Briefing/Scan/Alert/Outbox) | v0.7.0 已删除; Review + DeepRead 保留 |
| 4 | **crawler-v2 strangler** | `crawler_sources` / `source_scheduler` 已建，源级调度逐步接管 |
| 5 | **SecNEWS Phase 6 存量迁移** (S6-1..S6-4) | 已全部落地 (`309a83da`/`e53790cc`/`30146c41`) |
| 6 | **Mimosa 密封扫描** | 未启用 (P2-4, 见 [docs/SECURITY_AUDIT.md](SECURITY_AUDIT.md) §1; 工具不可用待 sandbox 释放) |
| 7 | **info_filter 资讯筛选门禁** | 已落地: `info_filter_service` (CRUD/校验/evaluate, deny>allow>neutral 三优先级) + `info_filter_gate` (5s TTL cache + 2 层: Layer 1 源级 allow/deny + Layer 2 item 落库前 drop) + 6 端点 API + 前端 InfoFilterCard (Settings 6 cat, sentinelized) + `feature_gates.toml` 默认开启. 受管门禁, 路由级条件注册, gate off → 采集器自动降级全放行 |
| 8 | **运行时弹性层** | 已落地: `utils/shutdown.py` graceful shutdown (drain + WAL checkpoint, 20× SIGTERM soak 零损坏); `utils/circuit_breaker.py` 薄状态机 + `ai_hub/provider_health.py` 唯一判定源 (5min 滑窗 + min_samples=4 防单发误熔断) + gateway/_call_provider 集中记账 + image 双直连点接入; `/api/observability/llm/health` + reset; breaker 迁移 audit_log; `quality/scenario_router.py` deep 权重重排 |

---

## 四、设计原则

1. **本地优先**（Local-First）：数据落本地 SQLite + 文件，进程崩溃/重启不丢。
2. **简单胜过复杂**：单进程、嵌入式存储、零外部服务。
3. **写入一次，查询多次**：写入路径重（门禁+去重+审计），读取路径轻（缓存+索引）。
4. **优雅退化**：单源失败不阻塞其他；DB/门禁不可用时兜底跳过。
5. **可观测但不重型**：结构化日志 + 轻量事件打点，无 Prometheus/Grafana。
6. **可扩展不预留**：通过 `BaseCollector` / `BaseGate` 抽象扩展。

---

## 五、规划文档登记（generate_meta draft 校验）

| 文档 | 状态 | 说明 |
|---|---|---|
| [`docs/HOTSPOT_SECNEWS_INTEGRATION.md`](archived/2026-09-09-sweep/HOTSPOT_SECNEWS_INTEGRATION.md) | draft | SecNews 集成总览 (Phase 0-6 映射) |
| [`docs/SECNEWS_INTEGRATION_TASKS.md`](archived/2026-09-09-sweep/SECNEWS_INTEGRATION_TASKS.md) | draft | SecNews 集成任务清单 |
| [`docs/archived/v0.6_workstation_plan.md`](archived/v0.6_workstation_plan.md) | archived | Workstation 5 视图重构方案 (v0.7.0 起归档; workbench v0.6.3 起并入 /secnews) |
