# SecNews · AI + 安全 知识工作站

<p align="center">
  <img src="./assets/readme/hero.svg" width="100%" alt="SecNews v0.8.10 — 单人本地 AI Native 证据工作台: Sentinel 四菜单壳 (资讯/知识/行动/设置) + Pi 引擎受管子进程 + 21 MCP 工具">
</p>

> **SecNews**（开发代号 `hotspot`）是面向 **AI + 安全从业者** 的**单机 AI Native 证据工作台**。
> 全站收敛为 **NAV4 四菜单壳**：**资讯 → 知识 → 行动 → 设置**，
> 主干为 **资讯 → Signal → Case → Claim → Run → Artifact → Knowledge** 全链证据账本
> （Agent 产出提案 · 人负责审批 · 每个结论带证据回执 · 每次失败显式可归因）。
> 通过 **MCP 协议** 对外暴露 **21 个工具** (14 读 + 7 写)，
> Cursor / Claude Desktop / Trae / Claude Code 等外部 AI Agent 零改造接入。
>
> 一个人 · 一台电脑 · 零外部服务。

---

## 快速开始

```bash
git clone https://github.com/anyeduke11/secnews.git && cd secnews

# 后端（端口 8000）
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
python run.py                        # http://127.0.0.1:8000

# 前端（端口 8898，严格端口，占用即报错）
cd frontend && npm install && npm run dev   # http://localhost:8898
```

**代理配置（可选）**：`backend/proxy_config.json` 默认 `mode=off`。
需要时把 `127.0.0.1:7897` 改成你的代理端口；
`security_collector` 和 `github_collector` 走代理才能拿到数据，
前端 `/settings` 可运行时改，无需重启。

> **隐私保护**：`proxy_config.json` / `.env` / `*.db` / `node_modules` 全部已在 `.gitignore` 排除。
> 仓库仅包含 `proxy_config.example.json` / `.env.example` 模板，
> 你需要本地复制并填入自己的代理 / API key，**不会被推送到 GitHub**。

## 为什么选择 SecNews？

| 能力 | 说明 |
|------|------|
| **热点聚合** | 19 采集器 · 14 质量门禁 · 7 大领域覆盖 |
| **知识沉淀** | md 真源 · kl_pipeline 5 阶段 · FTS5 检索 · 注意力评分 |
| **安全图谱** | MITRE ATT&CK · NVD CVE · 等保 / 关基 / 数安法 |
| **证据账本** | Run 账本 · 提案通道 · 证据回执 · 失败显式可归因 |
| **AI 协作** | 21 MCP 工具 · 外部 AI Agent 零改造接入 |
| **单机部署** | SQLite + 单进程 · 零外部依赖 · git clone 即跑 |

## NAV4 — 四菜单壳（v0.8.5 起，v0.8.6 AI Native 主干）

`SentinelShell` 4-tab + 管道心跳条**全站常驻**，是唯一壳；v1.0 九领域对象以能力区块内嵌（SignalPanel / CaseQueuePanel / ExecOverviewPanel）：

| 菜单 | 路由 | 解决什么 |
|------|------|----------|
| **资讯** | `/` | 19 采集器 · 14 质量门禁 · Pipeline 流水线 · 趋势 / 搜索 / 导出 · 信号面板 |
| **知识** | `/knowledge` | LLM-Wiki 2.0 · md 真源 · kl_pipeline 5 阶段 · FTS5 · 案件队列 · 画布 |
| **行动** | `/action` | 执行总览 · 案件队列 · 事件审核 · 周报 / 月报 |
| **设置** | `/settings` | pi agent / 模型 / 采集与管线 / 网络 / 运维（6 分区） |

工具页经 `PageLayout` + `menuOf()` 自动归属四菜单：`/quality`（校对室）· `/history`（浏览历史）· `/maint`（维护诊断）等。

旧路由全部重定向兼容（透传 query）：`/secnews` `/judge` `/judge/graph` `/garden` → 对应四菜单；v1 四入口 `/workbench` `/intel` → `/`，`/cases` → `/action`。

主题支持 3 态：`light` / `dark` / `paper`（纸面版暖米黄纸底 + 衬线字体）。

## 架构

<p align="center">
  <img src="./assets/readme/architecture.svg" width="100%" alt="NAV4 四菜单壳 + 三层架构: 浏览器 / AI Agent 在最上, FastAPI 单进程在中间 (85 routers / 158 services / 58 jobs / 19 collectors / 21 MCP 工具), SQLite + llm-wiki-2.0 md 真源在底层">
</p>

## MCP Server — 21 个工具

> 14 读 + 7 写，外部 AI Agent 零改造接入（`/api/mcp` SSE 通道 + `python -m backend.mcp_stdio_main` stdio 通道双暴露）。

| 读 (14) | 写 (7) |
|---------|--------|
| `search_hotspots` · `get_hotspot` · `list_favorites` · `search_knowledge` · `get_personal_profile` · `wiki_search` · `wiki_read` · `wiki_graph` · `db_trace` · `kl_status` · `list_proposals` · `list_runs` · `list_artifacts` · `list_cases` | `add_favorite` · `remove_favorite` · `add_annotation` · `update_knowledge_item` · `wiki_write` · `kl_enqueue` · `kl_retry` |

stdio 配置（粘到你的 AI Agent 配置）：

```json
{
  "mcpServers": {
    "hotspot": {
      "command": "python",
      "args": ["-m", "backend.mcp_stdio_main"],
      "cwd": "/绝对路径/secnews"
    }
  }
}
```

| AI Agent | 配置文件路径 |
|----------|-------------|
| Claude Desktop | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Trae | `~/.trae/mcp_config.json` |
| Cursor | `~/.cursor/mcp.json` |
| Claude Code | 项目根目录 `.mcp.json` |

启动 AI Agent 后直接说「给我列最近 24h 的安全热点」「把今天这几条喂给 kl_pipeline」即可。

## 技术选型

| 组件 | 选型 | 理由 |
|------|------|------|
| Web 框架 | FastAPI | async + OpenAPI 生态成熟 |
| 主存储 | **SQLite WAL** + `llm-wiki-2.0/` | 零部署 · FTS5 · git 友好 · LLM 可直读 · md 文件是 source of truth |
| 调度 | APScheduler · **58 jobs** | 单进程内调度，无外部 MQ；含 8 个扩展 job 按 gate 过滤 |
| 采集器 | **19 个** BaseCollector | 7 大领域覆盖，stdin/stdout 标准化 |
| 路由器 | **85 个** FastAPI include_router | core 白名单 + 扩展域按 feature_gates 条件注册（9 gate；MCP 4 路由已 core 化） |
| 业务服务 | **158 个** services 包 | 含 ai_hub / kl_pipeline / pi / wiki_fs / model_router / agent_bridge 等 |
| MCP | fastapi-mcp | OpenAPI → MCP 自动转换 · 21 个工具 |
| 前端 | React 18 + Vite 7 + TypeScript | 230+ 组件 · 类型安全 · 热重载 |
| 图表 | echarts + recharts | 看板风格 |
| 加密 | Fernet (PBKDF2 派生) | COLD 库 envelope 加密（`scripts/cold_db_crypto.py`） |

> 数字由 [`scripts/generate_meta.py`](./scripts/generate_meta.py) AST 反推维护，CI `generate_meta.py --check` 强约束，
> 改完注册代码必须同步 `docs/ARCHITECTURE.md`。

## 路线图

<p align="center">
  <img src="./assets/readme/roadmap.svg" width="100%" alt="SecNews 路线图: v0.4.3 软分层 → v0.5.0 LLM-Wiki → v0.6.0 统一工作台 → v0.7.0 Sentinel Terminal → v0.8.0 Skills → v0.8.5 NAV4 四菜单壳 → v0.8.6 AI Native 证据工作台 → v0.8.7 公开仓库交付收口 → v0.8.8 质量版重构收口 → v0.8.9 主干流量 + 四域删除 → v0.8.10 AI Native 引擎版 (Pi 嵌入 + 情报→知识→建议→跟踪), v1.0 规划中">
</p>

## 历史版本（GitHub Releases）

每个版本附带源码 zip（`git archive` 产物，不含依赖与个人数据）：

| 版本 | 发布日期 | 关键里程碑 | 源码归档 |
|------|----------|------------|----------|
| **v0.8.10** | 2026-11-30 | AI Native 引擎版：Pi 引擎受管子进程嵌入（`backend/agent_engine/` + 出站网关，gate 默认关，工具 fail-closed）+ 四类资讯→情报→知识→场景化三类建议→工作流理解跟踪（P0~P6 收口；T3 红线演练四项全 PASS 归档）；dsh 认知大脑整体退役（2026-11-24） | tag `v0.8.10` @ 39ad159（本地；GitHub release 待远端推送后生成） |
| **v0.8.9** | 2026-11-17 | 主干流量专项：P1 人工回执闭环（首个 closed case）+ P2 观测口径修复 + P3 边界协议 + P4 pi 执行 + P5 L3 沙箱加固 + P6 Case 闭环与知识回流（演练①~⑥ 全 PASS）；四域整体删除（工坊 / 技能库 / 密钥 / 跨端同步） | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.9) |
| **v0.8.8** | 2026-11-14 | 质量版重构收口：P3 零消费链路退役 + P2.5 数据热冷分层（794→111MB）+ P4 七段埋点/幂等语义 + P4.5 四段指挥台与孤儿清理 | _(含于 v0.8.9 归档)_ |
| **v0.8.7** | 2026-10-14 | 公开仓库交付收口：PII 卫生清理（本机路径/个人标识中性化）+ 版本/文档/资产全链对齐（v0.8.6 主干零改动） | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.7) |
| **v0.8.6** | 2026-10-14 | AI Native 换主干：全链证据账本（资讯→Signal→Case→Claim→Run→Artifact→Knowledge）+ 提案通道 + 对话式命令栏 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.6) |
| **v0.8.5** | 2026-09-08 | 反向收敛：v0.8 三层 Sentinel 唯一壳恢复 + v1.0 九领域对象降级为能力区块 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.5) |
| **v0.8.2** | 2026-09-05 | 治理合批：全局并发单一真相源 + 配置热重载（gate 5s TTL） | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.2) |
| **v0.8.1** | 2026-09-05 | 七 gate 开闸 + 运行时弹性层 + graceful shutdown + deep 场景权重重排 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.1) |
| **v0.8.0** | 2026-09-04 | v0.8 Skills 四阶段收口：20 内置 skill + `/skill-store` + `/dashboard` | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.8.0) |
| **v0.7.4** | 2026-09-01 | 观测深化 + 扩展开闸 + i18n 全量 + secrets ACL + 历史债清偿 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.7.4) |
| **v0.7.0** | 2026-08-30 | Sentinel Terminal 三层工作流 (Data/Judge/Action) | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.7.0) |
| v0.6.0 | 2026-08-27 | 统一工作台 6 tab · dsh 受管子进程 · CRM 业绩座舱 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.6.0) |
| v0.5.1 | 2026-08-26 | Chunks / Attention · FTS5 检索 · 5 维注意力评分 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.5.1) |
| v0.5.0 | 2026-08-23 | LLM-Wiki 2.0 · kl_pipeline 5 阶段 · md 真源 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.5.0) |
| v0.4.3 | 2026-08-19 | 软分层 / Feature Gates · core/exec 边界 | [Source code (zip)](https://github.com/anyeduke11/secnews/releases/tag/v0.4.3) |

> **main 分支动态**：v0.8.10（AI Native 引擎版：Pi 引擎嵌入 + 情报→知识→建议→工作流跟踪全链）已收口，annotated tag `v0.8.10` @ 39ad159（2026-11-30；远端推送与 GitHub release 待 owner）。前代 v0.8.9 tag @ e544273。

## 测试

```bash
# 后端（4,827 passed / 5 skipped / 0 failed @ 2026-11-30, v0.8.10）
python -m pytest backend/tests/ --tb=short -q
python -m pytest backend/tests/ -k "pipeline"        # 单一域筛选
python -m py_compile backend/services/auto_classifier.py

# 前端（701 passed @ 2026-11-30）
cd frontend
npx vitest run
npx tsc --noEmit
npm run build
```

CI: `.github/workflows/ci.yml` — Python compile + pytest + tsc + vitest + vite build + `generate_meta.py --check` + `harness_analyze.py --check`。

## 常见问题

**Q: 为什么不内置 LLM 推理？**
A: 让用户在自己已配好的 AI Agent 环境（Cursor / Claude Desktop / Trae / Claude Code）中推理，
避免重复配置和 API key 管理。SecNews 只负责数据存储 + 21 工具暴露。

**Q: 能多用户吗？**
A: 当前是单用户本地工作站，无多用户 / 权限隔离。SQLite WAL 模式下 `WORKERS=1` 是约束条件。

**Q: 数据怎么备份？**
A: 3 选 1：
1. `backend/data/backup_*.db`（24h 滚动，APScheduler 自动）
2. COLD 库 Fernet envelope 密文备份（`scripts/cold_db_crypto.py`）
3. git 跟踪 `llm-wiki-2.0/` 目录

**Q: 端口冲突怎么办？**
A: 后端改 `PORT=8001` 启动；前端改 `vite --port 8899`。
**8898 是前端固定 dev 端口**，不要被其他进程占用。

**Q: 为什么不用 PostgreSQL / Redis / Celery？**
A: 违反「简单胜过复杂」原则 — 单机单用户场景下 SQLite WAL + APScheduler 已足够；
引入分布式组件会破坏「git clone 就能跑」的承诺。

**Q: pi agent 怎么调用？**
A: pi 执行 agent 走受管引擎 `/api/agent-engine/*`（v0.11.0 D-01=① 起旧 `/api/agents/*` 已 410 退役；
v0.8.10 P0-a 起 dsh 认知大脑整体退役，生成路径收敛为 ai_hub 直调）。

## 贡献

新源 → 继承 `BaseCollector` + 测试
新门禁 → 继承 `BaseGate` + 进 `pipeline.py`
新 MCP tool → `mcp_types.py` 加 Pydantic + `mcp_config.py` 加 operation_id（当前 21 个工具: 14 读 + 7 写）
新前端能力 → 只能以四菜单区块进入，禁止新一级入口 / 新壳

详细：[`AGENTS.md`](./AGENTS.md) · [`CLAUDE.md`](./CLAUDE.md) · [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) · [`docs/CHANGELOG.md`](./docs/CHANGELOG.md)

**禁止**：
- 提交 `.env` / 真实 proxy 配置 / 个人数据 / SQLite 数据库
- 引入 Redis / PostgreSQL / Celery（违反「简单胜过复杂」原则）
- 多 worker（SQLite WAL 锁限制）

## 许可证

[LICENSE](./LICENSE) — GNU GPL-3.0

---

## English

**SecNews** (codename `hotspot`) is a **single-user local workstation for AI + security practitioners**.
The whole app is unified into the **NAV4 4-tab shell**:
**Feed → Knowledge → Action → Settings**, with a persistent pipeline heartbeat bar.
It exposes **21 MCP tools** (14 read + 7 write) to external AI Agents — Cursor, Claude Desktop, Trae, Claude Code — with zero modifications.

> One person · one machine · zero external services.

### Quick start

```bash
git clone https://github.com/anyeduke11/secnews.git && cd secnews
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
python run.py                          # http://127.0.0.1:8000
cd frontend && npm install && npm run dev   # http://localhost:8898
```

Configure `backend/proxy_config.json` (set your proxy port, default `mode=off`).
Copy `proxy_config.example.json` → `proxy_config.json` first; the real file is gitignored.

### MCP stdio config

```json
{
  "mcpServers": {
    "hotspot": {
      "command": "python",
      "args": ["-m", "backend.mcp_stdio_main"],
      "cwd": "/absolute/path/to/secnews"
    }
  }
}
```

### Releases

| Version | Date | Milestone |
| ------- | ---- | --------- |
| v0.8.10 | 2026-11-30 | AI Native engine release: embedded Pi engine as managed subprocess (`backend/agent_engine/` + outbound gateway, gate off by default, tools fail-closed) + four-domain news → intelligence → knowledge → scenario advice → workflow tracking (P0~P6 closeout; T3 red-line drills 4/4 PASS); dsh cognitive brain fully retired (2026-11-24) |
| v0.8.7 | 2026-10-14 | Public-repo delivery closeout: PII hygiene sweep (machine-local paths / personal identifiers neutralized) + version/doc/asset alignment (v0.8.6 trunk unchanged) |
| v0.8.8 | 2026-11-14 | Quality release: zero-consumer chain retirement + hot/cold data tiering (794→111MB) + trunk tracing & idempotency semantics + four-stage action console & orphan cleanup |
| v0.8.9 | 2026-11-17 | Main-trunk traffic release: P1 manual receipt loop (first closed case) + P2 observability metric fix + P3 boundary protocol + P4 pi execution + P5 L3 sandbox hardening + P6 case closeout & knowledge feedback (drills ①~⑥ all PASS) |
| v0.8.6 | 2026-10-14 | AI Native main-trunk swap: end-to-end evidence ledger (Feed → Signal → Case → Claim → Run → Artifact → Knowledge) + proposal channel + command bar |
| v0.8.5 | 2026-09-08 | Reverse convergence: v0.8 three-layer Sentinel as the only shell + v1.0 domain objects demoted to embedded capability blocks |
| v0.8.2 | 2026-09-05 | Governance batch: global concurrency single source of truth + config hot-reload (gate 5s TTL) |
| v0.8.1 | 2026-09-05 | Seven gates opened + runtime elasticity + graceful shutdown + deep scenario reranking |
| v0.8.0 | 2026-09-04 | v0.8 Skills 4-stage closeout: 20 built-in skills + /skill-store + /dashboard |
| v0.7.4 | 2026-09-01 | Observability deepening + expansion gates + i18n + secrets ACL + historical debt |
| v0.7.0 | 2026-08-30 | Sentinel Terminal 3-layer workflow (Data / Judge / Action) |
| v0.6.0 | 2026-08-27 | Unified workbench (6 tab) · dsh as managed subprocess · CRM cockpit |
| v0.5.1 | 2026-08-26 | Chunks / Attention · FTS5 search · 5-dimensional attention scoring |
| v0.5.0 | 2026-08-23 | LLM-Wiki 2.0 · kl_pipeline 5-stage · md as source of truth |
| v0.4.3 | 2026-08-19 | Soft core/exec partitioning · Feature Gates (TOML) |

> **main branch**: v0.8.10 (AI Native engine release: embedded Pi engine + intelligence→knowledge→advice→workflow chain) closed out with annotated tag `v0.8.10` @ 39ad159 (2026-11-30; remote push & GitHub release pending owner). Previous: v0.8.9 @ e544273.

### License

[LICENSE](./LICENSE) — GNU GPL-3.0
