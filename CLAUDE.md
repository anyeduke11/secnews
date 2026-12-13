# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

<!-- SHARED-RULES:START -->
## 现行核心规则

> 本块是根 `AGENTS.md` 的 master 副本；`CLAUDE.md` 的同名块由 `scripts/generate_agent_docs.py --fix` 生成，禁止手改。`--check` 保证两文件规则差异 = 0。

1. **唯一权威文档**：产品 = `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`；spec = `docs/v0.8.5/V0.8.5_PLAN.md`。设计 / 计划 / PRD 变更先改产品文档再改其他；实现与 spec 冲突须同 commit 修正，禁止静默漂移。
2. **实现与验证分离**：实现侧不得自评 PASS；批次收尾须派无上下文只读 reviewer 输出 `reviews/` 复核文件，结论只用「成立 / 不成立 / 无法判定」。
3. **架构数字门禁**：jobs / collectors / routers / services 由 `scripts/generate_meta.py` AST 反推；改动注册代码后跑 `python scripts/generate_meta.py --fix`，CI 跑 `--check`。禁止手改文档数字。
4. **指令文件单一源**：根 `AGENTS.md` 为 master，`CLAUDE.md` 同块由 `scripts/generate_agent_docs.py --fix` 生成；CI 跑 `--check`，差异即失败。
5. **壳与导航**：唯一壳 = SentinelShell **NAV4 四菜单 + V9 左侧栏**（`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置）。新能力只能以四菜单区块进入，禁止第 5 个一级入口 / 新壳（`frontend/src/AGENTS.md` 硬规则 0）。
6. **四域已删**：工坊 CodeGarden / 技能库 skills / 密钥 secrets / 跨端同步 sync 已于 2026-11-19 整体删除；dsh 已于 2026-11-24 整体退役，生成路径收敛 ai_hub 直调。新文档勿再写这些运行时。
7. **Pi 引擎 fail-closed**：`backend/agent_engine/` 受管子进程；gate `agent_engine` 默认开；`AGENT_ENGINE_TOKEN` 缺失拒 spawn；`AGENT_ENGINE_TOOLS` unset / `"none"` → 零工具暴露，仅显式配置放开。
8. **Core 路径边界**：`core.include` / `core.exclude` 定向识别 core vs non-core；core 变更跑完整架构门，non-core 可缩范围（`python scripts/generate_meta.py --classify`）。
9. **Feature gates**：开关源 `backend/config/feature_gates.toml`；扩展 router / job 按 gate 条件注册；env `HOTSPOT_FEATURE_GATES` 优先级更高。
10. **DEV_LOG**：变更登记 `DEV_LOG.md`（全量索引 `DEV_LOG_INDEX.md`，历史在 `docs/devlog/archive-*.md`）；新号取当前最大 +1，不得复用历史编号。
11. **审计留痕**：重大设计 / 计划变更写 `docs/audit/PRD_ALIGNMENT_AUDIT_YYYY-MM-DD.md`。
12. **守卫测试优先**：技术原则写成可执行守卫测试（`docs/audit/FULLSITE_AUDIT_2026-12-05.md` §6.2），不靠口头约定。
<!-- SHARED-RULES:END -->

## 产品定位

hotspot 是面向 **AI + 安全从业者** 的单机 AI Native 证据工作台（v0.8.10）。知识域以 `llm-wiki-2.0/` md 文件为唯一真相源（wiki-first 哲学），SQLite 仅做投影索引；AI 调用经 `backend/services/ai_hub/` 包单出口；SecNews 壳为 **SentinelShell NAV4 四菜单 + V9 左侧栏壳**（`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置，唯一壳：232px 暗色侧栏 + 60px sticky topbar + 内容 max-width 1240px（demo 桌面**层叠生效**值，非「最早出现的那组声明」），二级导航为 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（侧栏仅 4 个一级入口），工具页经 `PageLayout` 挂入；**2026-12-02 V9-B2 owner 裁决反转 2026-12-01 R4 的 NAV3 收口**，`/action` 等旧路由树保留直达仅并菜单层，见 `frontend/src/AGENTS.md` 硬规则 0 + DEV-0470 + `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md`）；**v0.8.10 Pi 执行引擎**经 `backend/agent_engine/`（受管子进程 + 出站网关，feature gate `agent_engine` **默认开**（v0.8.11 R1 覆盖 D5=a，一键回关即回 v0.8.10 行为；`AGENT_ENGINE_TOKEN` 缺失仍 fail-closed 拒 spawn）；**工具 fail-closed**：`AGENT_ENGINE_TOOLS` unset/`"none"` → 零工具暴露，仅显式配置放开——勿假设引擎默认带 read/bash/edit/write）；pi 执行 agent 经 `/api/agents/*`（dsh 认知大脑已于 2026-11-24 整体退役，生成路径收敛 ai_hub 直调）。架构数字由 `scripts/generate_meta.py` AST 反推维护（当前 58 jobs / 19 collectors / 86 routers / 156 services）。**工坊 CodeGarden / 技能库 skills / 密钥 secrets / 跨端同步 sync 四域已于 2026-11-19 整体删除**（含前端页面与路由、后端 router/service/repo、feature gate、数据库表、技能域内部运行时；ai_hub 密钥解析改 env-only，工作区根改 `workspace/`）。唯一权威 PRD 见 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`，详细机制见 `docs/ARCHITECTURE.md`，跑测试与生成迁移见 `backend/requirements*.txt` 与 `backend/repository/migrations/`。历史设计见 `docs/archived/`。

## Commands

```bash
# Backend
python run.py                          # 启动后端 (uvicorn, 默认 127.0.0.1:8000, resolve_bind_host 回环守卫)
cd backend && pip install -r requirements.txt  # 安装依赖

# Frontend
cd frontend && npm install && npm run dev  # 启动前端 (默认 http://localhost:8898)
cd frontend && npm run build                # 生产构建 (tsc + vite build)

# Tests (backend)
.venv/bin/python3 -m pytest backend/tests/test_kl_pipeline.py -v  # 单个文件
.venv/bin/python3 -m pytest backend/tests/ -k "pipeline"          # 按关键字筛选
.venv/bin/python3 -m pytest backend/tests/test_auto_classifier.py -v  # 新测试(无DB依赖)

# Tests (frontend)
cd frontend && npx vitest run             # 全部前端测试
cd frontend && npx vitest run --watch     # watch 模式
cd frontend && npx tsc --noEmit           # 类型检查

# Compile check (backend)
.venv/bin/python3 -m py_compile backend/services/auto_classifier.py

# Knowledge system
.venv/bin/python3 -c "from backend.services.auto_classifier import batch_classify; print('OK')"
```

## Architecture

### Five Subsystems (v0.8.10)

| # | Subsystem | 入口 | 说明 |
|---|-----------|------|------|
| 01 | **SecNews 热点聚合** | `/` | 19 采集器 · 14 质量门禁 · 趋势/搜索/导出 · 信号面板 |
| 02 | **Knowledge LLM-Wiki** | `/knowledge` | `llm-wiki-2.0/` md 真源 · kl_pipeline 五阶段 · FTS5 · 案件队列 |
| 03 | ~~CodeGarden~~ | — | **已退役** (2026-11-19 四域整体删除, 脚手架目录 `codegarden/` 由 `workspace/` 取代) |
| 04 | **Security Graph** | `/knowledge/process` | MITRE ATT&CK · NVD CVE · 等保 / 关基 / 数安法 |
| 05 | **SentinelShell NAV4 四菜单 + V9 侧栏壳** | `/` `/work` `/knowledge` `/settings` | 唯一壳 (232px 暗色侧栏 + 60px sticky topbar + 内容 max-width 1240px，demo 桌面层叠生效值); 二级导航为 topbar 下 `.sn-subtabs`（侧栏仅 4 个一级入口，bandnav 独立条已退役）; 管道心跳为侧栏 `.sn-system-card`; 工具页经 PageLayout+menuOf 挂入; v1 能力以 CaseQueuePanel/ExecOverviewPanel 嵌入 (SignalPanel 已于 v0.9.0 B-6 随 signals 下线); 2026-12-02 V9-B2 由 NAV3 反转为 NAV4, `/action` 等路由保留直达 |

> 表内子系统的编号保留历史 03 空位; 技能库 skills / 密钥 secrets / 跨端同步 sync 三域同批删除, 不再单列。

### Backend (FastAPI, no async DB)

```
backend/
├── api/            # REST routers (86 include_router, core 白名单 + 扩展按 feature_gates 条件注册)
│   ├── __init__.py # register_routers() aggregates all (lazy imports)
│   ├── knowledge_chunks_api.py  # v0.3.0 Phase 17: 知识库 chunk 级 API + FTS5
│   ├── attention_events_api.py  # v0.3.0 Phase 17: 注意力事件追踪
│   ├── events.py        # SSE 实时推送 (Phase 6)
│   ├── knowledge.py, maintenance.py, security.py  # Security Knowledge Graph
│   └── ...
├── collectors/     # 19 collectors extending BaseCollector + support modules
│   ├── base.py     # BaseCollector(ABC) — 已提取 parsing/keywords 模块
│   ├── parsing.py, keywords.py  # 从 base.py 提取的解析/关键词模块
│   ├── ai_security_collector.py  # AI 安全分类 (Phase 2)
│   ├── security_collector.py, github_collector.py, tech_collector.py, ai_collector.py, finance_collector.py, startup_collector.py, bid_collector.py
│   ├── hn_collector.py, reddit_collector.py, gdelt_collector.py, openbb_collector.py  # v0.3.0 Phase 11-12
│   ├── telegram_collector.py, ossinsight_collector.py  # v0.3.0 Phase 13 (延迟, 反爬时返回空)
│   └── sogou_search.py, bid_search.py, bid_status.py, aggregator.py  # support, not BaseCollector
├── parsers/        # 独立解析器 (Phase 1)
│   ├── __init__.py # parser 注册表 + get_parser()
│   ├── base_parser.py  # BaseSourceParser(ABC) + RawItem
│   ├── aihot_parser.py, jin10_parser.py, clsd_parser.py  # 具体解析器
├── domain/         # Pydantic models (HotspotItem, KnowledgeItem, etc.)
│   └── security_models.py  # SecurityEntity / SecurityEdge / SecurityTerm
├── quality/        # 14 quality gates (flat layout, pipeline architecture)
│   ├── base.py     # GateContext + BaseGate(ABC)
│   ├── pipeline.py # QualityGatePipeline
│   ├── scorer.py, config.py, jobs.py, publisher_registry.py, source_coverage.py
│   └── *_gate.py   # ai_quality, author_verification, category_match, content_quality, custom_rules, duplicate, final_url, noise_content, recency, schema, source_reputation, title_summary, url_content, url_validity
├── repository/     # SQLite DAO layer (50 *_repo.py 模块, one per table)
│   ├── db.py       # init_db, get_connection (thread-local, autocommit)
│   ├── migrations/ # 169 SQL 迁移文件 = 157 up + 12 down (001-161, 缺号 066-069; 046 有 up/down 双文件; 151-161 各补 *_down.sql 手工回滚脚本 — FR-14②, runner 排除 _down 自动执行; 137 = 四域 DROP, 138 = dsh settings DROP, 139-143 = v0.9.0 P1-P5, 144 = nav_events, 145 = advice_suppressions, 146 = v2_run_receipts, 147 = dead tables DROP, 148 = digests summary_mode, 149 = feedback 域退役, 150 = attention_events DROP FK, 151 = quality_logs 归档主表, 152 = hotspot_url_dedup, 153 = command_log 退役, 154 = hotspot gate enrich, 155-157 = wechat 通道退役链, 158 = advice trial tier, 159 = advice provider, 160 = intel status_source, 161 = collection_runs 自愈重立 (E2E D2))
│   ├── security_repo.py  # Security Knowledge Graph + Terminology
│   └── knowledge_repo.py
├── scheduler/      # APScheduler jobs (collection, trends, security)
├── security/       # Security Knowledge Graph (Phase 1-5)
│   ├── mitre_attack.py  # MITRE ATT&CK STIX 同步
│   ├── graph.py         # SecurityGraphEngine
│   ├── enricher.py      # CVE/ATT&CK/合规提取
│   └── compliance.py    # 合规种子数据
├── services/       # Business logic (156 services / 6 包, ai_hub/llm/pi/execution_plan/execution_runner/triggers)
│   ├── auto_classifier.py      # Tag→domain classification
│   ├── concept_linker.py       # Tag→concept mapping
│   ├── soul_service.py         # SOUL profile generation
│   ├── maintenance_service.py  # DB vacuum/cleanup
│   ├── terminology_service.py  # Security term normalization (Phase 4)
│   ├── security_graph_service.py  # Security graph orchestration (Phase 3)
│   ├── attention_scorer.py    # v0.3.0 Phase 17: 5 维度注意力评分
│   ├── planning_service.py    # v0.3.0 Phase 13: 规划动作
├── crypto.py       # Fernet encryption, master key derivation
├── config/         # Pydantic Settings 包 (env prefix HOTSPOT_; BASE_DIR=backend/)
└── main.py         # FastAPI app entry, CORS, middleware
```

Key patterns:
- **SQLite** thread-local connections via `repository/db.py` — one connection per thread, autocommit mode
- **No async DB** — all DB calls are synchronous, only HTTP calls are async
- **Lazy imports** in `api/__init__.py` to avoid circular dependency at module load
- **Singleton repos** — each repository module exports a singleton instance

### Frontend (React + Vite + TypeScript)

```
frontend/src/
├── components/     # 233 个 React tsx 组件 (另有 66 个 *.test.tsx; 17 组件域) — secnews/ + sentinel NAV4 四菜单区块 (CaseQueuePanel/ExecOverviewPanel)
│   ├── Icon.tsx    # Shared SVG icon component
│   ├── ReportPage.tsx  # v0.3.0: 日报/周报/月报 (AIHot 风格)
│   ├── RegionFilter.tsx  # 标讯地区筛选 (Phase 8)
│   ├── security/     # Security Knowledge Graph (Phase 5)
│   │   ├── SecurityGraph.tsx, SecurityTimeline.tsx
│   │   ├── SecurityEntityDetail.tsx, ComplianceMatrix.tsx
│   │   └── TermStandardizer.tsx
│   ├── knowledge/    # 知识库组件
│   │   ├── KnowledgeTabs.tsx, DeepReadMode.tsx, ReviewMode.tsx, AttentionHeatmap.tsx
│   │   ├── InboxScanner.tsx, WikiBrowser.tsx, WikiItemBrowser.tsx  # 知识库 tab
│   │   └── KnowledgeCompoundingDashboard.tsx, LifecycleProgress.tsx, KnowledgePlanningPanel.tsx  # v0.3.0
│   # codegarden/ · secrets/ · skills/ · sync/ 四目录已于 2026-11-19 整体删除 (/garden 仅保留重定向到 /action)
├── hooks/          # Custom hooks (useHotspotData, useSSE, useSecurityGraph, etc.)
├── types/          # Shared types, helpers, CATEGORIES table
│   ├── index.ts    # ~500 lines — types, constants, utility functions
│   └── index.test.ts
├── test/           # Vitest setup
└── App.tsx         # Router + layout
```

Key patterns:
- **No routing library** — uses `react-router-dom` v6 `Routes`/`Route`
- **Shared Icon** — `Icon.tsx` used across all components (was 11 duplicated definitions)
- **Dark/light theme** — via `ThemeContext` in `App.tsx`
- **Charts** — `echarts-for-react` + `recharts` for visualizations
- **Vitest + jsdom** — frontend testing

### Knowledge Base (wiki-first: llm-wiki-2.0/ md 真源, SQLite 投影索引)

```
llm-wiki-2.0/
├── items/          # L1: Individual knowledge entries (~4234 .md files)
├── concepts/       # L2: Extracted concepts (~165 .md files + graph.json)
├── digest/         # 每日简报归档
├── sources/        # 原文来源留存
├── schema/         # frontmatter schema
├── SOUL.md         # Role profile (auto-generated from stats)
├── _MAP.md         # Auto-generated index map
└── _SCHEMA.md      # Frontmatter schema reference
```

- 单根解析: `backend/wiki_fs/root.py::resolve_wiki_root()` (env `HOTSPOT_WIKI_ROOT` 可覆盖); 旧 `knowledge/` 根 v0.5 P1 起不再读写
- kl_pipeline 五阶段 (raw → refine → link → structure → publish) 读写 frontmatter; `lifecycle` 字段为契约 (历史 `kl_stage` 兼容读)
- `wiki_events` 表为 md 世界与 SQLite 世界唯一事件桥梁

### CodeGarden — 已退役（2026-11-19）

工坊域整体删除：前端 `components/codegarden/`、`/garden` 业务页（仅保留重定向到 `/action`）、`backend/api/codegarden*.py`、`backend/services/codegarden_*.py`、`backend/repository/codegarden_repo.py`、`cg_*` 9 表均已移除（表由 `137_drop_four_domains.sql` DROP）。历史脚手架根 `codegarden/` 由工作区根 `workspace/` 取代（agent_bridge / execution_plan/enforcer / 演练脚本）。历史设计见 `docs/CodeGarden_PRD_v1.7.md`（档案，不再作为设计入口）。

### Sync System — 已退役（2026-11-19）

跨端同步域整体删除：`sync_service.py` / `sync_merge.py` / `sync_bundle.py`、`backend/api` 同步路由、`sync_history` / `sync_states` / `sync_configs` 3 表均已移除，前端 `components/sync/` 与 `useSync` 同步清除。同一批删除的还有密钥域（`secrets_service.py` / `secrets_repo.py` / `encryption_keys_repo.py` + `secret_access_logs` / `llm_secrets` / `encryption_keys` 3 表），ai_hub 密钥解析改为 **env-only**（env 主名 > 别名 > 无，fail-soft 不抛），告警 SMTP 凭据改用 `HOTSPOT_ALERT_SMTP_PASSWORD`。

### Testing

- **Backend**: 4,827 passed / 5 skipped @ 2026-11-30 (v0.8.10; 5 环境性 skip), pytest with `tmp_path` + `monkeypatch` for DB isolation
- **Frontend**: Vitest + jsdom, tests colocated with components, 0 失败为新常态
- **New tests (no DB)**: `test_auto_classifier.py`, `test_knowledge_watcher.py`, `test_kl_pipeline.py`, `test_secnews_dashboard.py` — pure function tests, fastest to run
- **CI**: `.github/workflows/ci.yml` — Python compile + pytest + tsc + vitest + vite build + `generate_meta.py --check`（`harness_analyze.py --check` 已移出 CI，改由 pre-commit 的 `harness-analyze-check` 钩子执行）

### Key Design Decisions

- **Single-user**: no multi-user auth, no Redis/PostgreSQL/Celery/Docker
- **Pi engine (v0.8.10 → v0.8.11 B1)**: `backend/agent_engine/` 受管子进程控制面（supervisor + 出站网关 TLP/脱敏/白名单）；gate `agent_engine` 默认**开**（v0.8.11 R1 覆盖 D5=a）；工具 **fail-closed**（`AGENT_ENGINE_TOOLS` unset/"none" → `tools: []`）；B1 活化四件：session_key 命名会话（`sessions.py`）/ skill 注入（`skills.py` 组装 systemPrompt）/ `builtin_fetch` 受控只读取数（`tools_registry.py` 端点白名单，GET-only + 回环 + 64KB + 审计）；红线演练 `scripts/drill_v0810_t3.py`（基线）+ `scripts/drill_v0811_t3.py`（B1 重演练），证据 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md` / `docs/audit/V0811_T3_REDRILL_2026-12-01.md`
- **SQLite WAL mode**: single worker (WORKERS=1) to avoid lock contention
- **Proxy required**: `backend/proxy_config.json` (in `.gitignore`, must self-configure on first install) needed for security/github collectors — see README for the minimal config
- **Master key**: PBKDF2-derived Fernet key（密钥 vault 与 sync bundle 已于 2026-11-19 随四域删除退役，密钥来源改为 env-only）
- **Knowledge system**: file-first, SQLite is read cache; .md files are source of truth
- **Attention scoring**: 5-dimensional weighted (view_count/dwell_time/scroll_depth/is_favorited/annotation_count), 0-100 scale, aggregated via 1800s interval job with 30-day window + auto-cleanup
- **Chunk storage**: paragraph-level segmentation with FTS5 full-text search, char_start/end for原文跳转
- **Knowledge 域模式**: Review (SM-2 复习) + DeepRead (重分析 4 节报告, S4-2) 两条主路径; Briefing/Scan/Alert/Outbox 4 模式 v0.7.0 已删除 (简报能力在 `/` 资讯 feed 简报卡)

## Docs & Tooling Notes

- `docs/` holds the design corpus: `ARCHITECTURE.md` (current-state overview), `RUNBOOK.md`, `ADMIN_MANUAL.md`, `quality_gates.md`, `DESIGN_SYSTEM.md`, `DESIGN_GUIDE.md`, `V0.8_USER_GUIDE.md`, plus `v0.8.5/` (current authoritative spec + acceptance). Delivered plans and one-off audits live in `docs/archived/` (2026-09-09 sweep and earlier). Consult these for subsystem rationale before large changes. Phase 17 spec at `.trae/specs/phase17-chunks-attention/`.（`CodeGarden_PRD_v1.7.md` / `V0.8_SKILLS.md` 已随四域删除降为历史档案）
- `README.md` — quick start, data-source table, proxy config walkthrough.
- **Gortex (Cursor-only)**: `.cursor/rules/`, `.github/copilot-instructions.md`, `docs/AGENTS.md`, and `docs/CLAUDE.md` contain auto-generated Gortex code-intelligence blocks (the `/gortex-*` skill tables and "prefer graph tools" workflow). These are managed by the Gortex MCP server for Cursor — not hand-authored instructions. In Claude Code the Gortex MCP is not wired, so ignore those skill listings and use the standard search tools.
