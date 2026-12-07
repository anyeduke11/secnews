# Route Registry — 前端路由映射 (NAV4 四菜单 + V9 侧栏壳版)

> **路由真源**: [`frontend/src/routes/index.tsx`](index.tsx)（Stage 1 拆分时的约定: "路由声明 = 应用结构图"）。
> 本表为**速查视图**，与 index.tsx 漂移时以 index.tsx 为准并回改本表。
> 历史: P1-3 (2026-08-24) 曾建 49 路由详表; 2026-08-30 重写; v0.8.5 (2026-09-08) 第三次重写; NAV4 (2026-09-13) 第四次重写（四菜单壳）; **NAV3 (2026-12-01, v0.8.11 B4) 第五次修订**（owner 裁决 R4: 知识/行动导航并入工作台 `/work`, **只并导航层不动路由树**——`/knowledge` `/action` 等旧路径全部保留直达; 守卫测试 `nav4_shell.test.tsx` 内容已改 NAV3 口径, spec=`docs/v0.8.11/V0.8.11_PLAN.md` §4）; **V9-B2 (2026-12-02) 第六次修订**（owner 裁决反转 R4: **NAV4 四菜单** `/` 资讯雷达 · `/work` 工作台 · `/knowledge` 知识库 · `/settings` 设置; 壳改为 **V9 232px 暗色侧栏 + 60px topbar + 内容 1240px**, bandnav 独立条退役为 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（侧栏只放 4 个一级入口）; **仍只并导航层不动路由树**, 守卫测试同批改 NAV4 口径, 见 DEV-0470 + `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §5）。
> **P2 (2026-09-13 终稿)**: ①SentinelMoreMenu + UTILITY_GROUPS (17 项) 物理删除, 工具页"我在哪"由 `menuOf(pathname)` 自动归属四菜单; ②SecNewsShell 6 视图拆挂 PageLayout (feed/pipeline/knowledge/analyze/analytics/observability), 由子路由内容归属四菜单; ③主题模式扩 3 态 (light/dark/paper), 纸面版暖米黄纸底 + 衬线字体, 最小侵入仅覆写 6 核心 token; ④nav4_shell 守卫新增 9 用例 (32 总数, +P2 死代码 5 + 纸面 theme 4); ⑤与 `docs/v0.8.5/V0.8.5_PLAN.md §5` 修订注③一致。

> **2026-11-20 (四域删除后同步)**: `/skill-store` `/dashboard` `/secrets` `/sync` `/skills` `/codegarden` 六路由随工坊/技能库/密钥/跨端同步四域整体删除; 本表已回改。

## 一、前端路由（NAV4 四菜单壳: 资讯雷达 `/` · 工作台 `/work` · 知识库 `/knowledge` · 设置 `/settings`）

### 资讯 `/` (默认落地)

| 路径 | 组件 | 说明 |
|---|---|---|
| `/` | SentinelHomePage | **情报流**（受管信号面板已于 v0.9.0 B-6 下线；官方每日简报卡 C-1 起迁入首页） |
| `/judge` | → `/` (QueryRedirect 透传 query) | 判断层拆解：判读台主体归资讯「质量」区 |
| `/quality` | QualityDashboardPage | **校对室全貌**（门禁统计 + 信息过滤规则; Phase 4） |
| `/quality/rejection` | → `/settings?cat=ops` | 旧深链重定向（2026-10-01 拒收日志迁设置；V9-B6 起 `?cat=ops` 经 LEGACY_CAT_MAP 落「通知与输出」区） |
| `/deep/:type/:id` | DeepReadPage | 深读（跨实体, AI 判读流） |
| `/history` | HistoryPage | 浏览历史 |
| `/secnews/pipeline` `/secnews/analytics` | PipelineView / AnalyticsView | P1 拆挂 PageLayout（SecNewsShell 退役） |
| `/secnews` `/secnews/feed` | → `/` (Navigate) | C-1/D5 (v0.9.0 R2): 旧 feed 页并入资讯雷达, 简报卡已迁 `/` |

### 工作台 `/work`（v0.8.11 R4 新增; V9-B4 重构为双 tab; NAV4 四菜单之一）

| 路径 | 组件 | 说明 |
|---|---|---|
| `/work` | WorkbenchPage | **V9-B4 双 tab 工作台**：今日简报（`/api/v1/workflow/briefs` body_md + 四步工作流 + 行动清单 + 分析输入）/ 本周行动（SLA 队列 + 能力验证四格 + KPI 证据 + 行动建议卡 + 能力区块导航卡 + 已挡条目）；「运行分析」= `POST /api/v1/workflow/briefs/generate`（DEV-0472） |

### 知识库 `/knowledge`（V9-B2 起恢复一级入口; 域路由与重定向不变）

| 路径 | 组件 | 说明 |
|---|---|---|
| `/knowledge` (+ 5 子路由) | KnowledgePage 嵌套 | **V9-B5 知识库主页**：四视图 tab（知识图谱 / 知识体系 / LLM-Wiki / 知识卡片，全部真实 API）+ 工作区入口；index 不再重定向 import。子路由 = imported/v1/deep-read/:legacyStep 兜底（仍走 KnowledgeLayout，DEV-0473；C-2 后 4 加工页子路由收编） |
| `/knowledge/pipeline` | KnowledgePipeline | **C-2/D6 知识流水线**：4 个加工步骤（导入→处理→编译→复利）合并为 `?step=` 步骤条单页，单一头部替代原 4 卡片同构头部 |
| `/knowledge/import` `/knowledge/process` `/knowledge/compile` `/knowledge/compound` | → `/knowledge/pipeline?step=<key>` (兜底重定向) | C-2/D6: 4 深链保留重定向（单段动态兜底，不逐条声明） |
| `/knowledge/graph` | SentinelGraphPage | 知识图谱（自 `/judge/graph` 迁入; 内置画布模式开关） |
| `/knowledge/canvas` | → `/knowledge/graph` (redirect) | 画布 demo 页已退役 (DEV-0295: 静态 mock 与 graph 真实数据+画布模式重叠) |
| `/knowledge/khub` | → `/knowledge` (redirect) | C-1/D5 (v0.9.0 R2): 聚合前厅无入口, 页面组件已删 |
| `/knowledge/heatmap` | → `/knowledge` (redirect) | C-1/D5: 注意力热力图无入口且标题错字, 页面组件已删 |
| `/knowledge/library` | KnowledgeLibraryPage | 编目室（占位 + 链路自检; Phase 4, 清单端点未实现见 UNIMPLEMENTED.md） |
| `/reader/:id` | → `/knowledge/deep-read/:id` (redirect) | C-1/D5: 清样深读并入深读出口（CR-2 深读出口保留） |
| `/judge/graph` | → `/knowledge/graph` (301) | 旧路径保留 |
| `/tags` `/search` | TagsPage / UnifiedSearchPage | 加工工具 |
| `/extract` | → `/tags` (QueryRedirect) | C-1/D5: 抽取台并入标签页 |
| `/reviews` | ReviewPage | 间隔复习 |
| `/secnews/knowledge` | → `/knowledge` (QueryRedirect) | C-1/D5: 旧知识看板并入知识库 |

### 行动 `/action`（域路由保留直达; 导航归属工作台; v0.8.12 B4 拆三子路由, 2026-12-01）

| 路径 | 组件 | 说明 |
|---|---|---|
| `/action` | SentinelActionPage (布局壳) + `<Outlet />` | **行动域壳**: SentinelShell(layer=work) + 今日收录取数; 导航归属工作台 |
| `/action` (index) | ActionQueueView | **今日行动队列**：判读待办（两步链写操作）+ CaseQueuePanel（B5 补挂迁入）+ AdviceQueuePanel + ApprovalInbox |
| `/action/overview` | ActionOverviewView | **执行总览**：WorkflowOverviewPanel + ExecOverviewPanel |
| `/action/console` | ActionConsoleView | **指挥台**：ActionCommandConsole + CopilotCards + ReviewStackPanel + ReviewOverlay |
| `/action/events` | EventsReviewPage | 通稿审核（MP-2 候选人工审定, 全真实端点; Phase 4） |
| `/cases/:caseId` | CaseDetailPage | 案件详情（壳 layer=work, 工作台高亮） |
| `/cases` | → `/action` (QueryRedirect 透传 query) | 案件列表归行动 |
| `/todos` | → `/action` (QueryRedirect 透传 query) | 待办域已退役（R-13）, 仅保留重定向兼容 |
| `/report` | ReportPage | 周报/月报（产出物） |
| `/garden` | → `/action` (QueryRedirect 透传 query) | 泳道页已退役（R-14）, 仅保留重定向兼容 |
| `/secnews/analyze` | → `/action` (QueryRedirect) | C-1/D5: 安全研判页无入口且提交无反馈, 并入行动 |

### 设置 `/settings`

| 路径 | 组件 | 说明 |
|---|---|---|
| `/settings` | SettingsPage | **V9 八项 IA + 总览**（overview/profile/knowledge/sources/ai/polling/notify/tasks/data；旧 `?cat=general|collection|network|models|ops` 经 LEGACY_CAT_MAP 兼容，见 settings/sections.tsx） |
| `/sentinel/settings` | → `/settings?cat=general` | 兼容重定向（→ 个人画像） |
| `/secnews/observability` | ObservabilityTab | P1 拆挂 PageLayout（SecNewsShell 退役） |
| `/maint` | MaintPage | P3 维护诊断（复用 `/api/maintenance/*`） |

### 旧路径重定向汇总

| 路径 | 去向 | 说明 |
|---|---|---|
| `/workbench` `/intel` | → `/` | v0.8.5 旧 v1 入口，透传 query（注意与 V9 工作台 `/work` 无关, 不互转） |
| `/cases` | → `/action` | NAV4 案件列表归行动 |
| `/judge` | → `/` | NAV4 判断层拆解，透传 query |
| `/judge/graph` | → `/knowledge/graph` | NAV4 图谱迁知识菜单 |
| `/secnews` (index) | → `/` | 兼容（C-1/D5: 原 → /secnews/feed, feed 已并入资讯雷达） |
| `/secnews/image` | → `/settings?cat=models` | 模型配置并入设置「AI 分析引擎」区（V9-B6: `?cat=models` 经 LEGACY_CAT_MAP → ai） |
| `/secnews/settings` | → `/settings?cat=collection` | 采集配置并入设置「情报源管理」区（V9-B6: `?cat=collection` 经 LEGACY_CAT_MAP → sources） |
| `/category/:cat` | → `/` | 兼容 |
| `*`（未匹配） | → `/` (Navigate) | 兜底：任意未知路径回落资讯雷达 |
| `*` | → `/` | 兜底 |

## 二、后端 API 域 → 前端消费关系

> 后端 router 全量注册见 `backend/api/_registry.py`（真源）; v1 端点清单见 `docs/v0.8.5/V0.8.5_PLAN.md` §6（parity 门 74/74）。gate 语义: 关闭时对应路由不注册 (404)。

| 域 | 前缀 | 前端消费 | 备注 |
|---|---|---|---|
| main hotspot | `/api/hotspots` `/sources` `/quality` `/maintenance` `/settings` 等 | 有 (资讯资料层 + 设置) | core 永远注册 |
| knowledge-master | `/api/knowledge` `/api/wiki` `/api/tags` `/api/extract` `/api/reviews` `/api/search` 等 | 有 (知识菜单 + 行动复习) | |
| kl 管线 | `/api/kl/*` `/api/secnews/*` `/api/digests` | 有 (心跳条 + 资讯/知识/行动各视图) | `secnews` gate |
| ai_hub | `/api/llm/*` | 有 (深读 + 分析) | |
| pi agents | `/api/agents/*` | 无 (仅 API 可用, 前端零入口; B5 缺口登记于 `docs/v0.8.10/STATUS_REPORT_2026-11-29.md`) | dsh 已于 v0.8.10 P0-a 退役; 2 端点 core 无条件注册 |
| agent-engine | `/api/agent-engine/*` | 有 (设置 → 知识管理 → 运行态卡, V4-2; V9-B6 八项 IA 归位) | gate `agent_engine` 默认开 (v0.8.11 R1); token 缺失 fail-closed 拒 spawn 并在卡片红字; 工具 fail-closed |
| **v1 领域对象** | `/api/v1/signals` `/cases` `/judgments` `/actions` `/runs` `/artifacts` `/knowledge` | 有 (行动 CaseDetail + 知识 v1 目录; `/api/v1/signals` 前端自 v0.9.0 B-6 起零调用) | demo 零 gate |
| MCP 专用 | `/api/mcp/*` `/api/wiki/*` `/api/profile` 等 | 无 (外部 AI Agent 经 MCP 消费) | `mcp` gate; 21 tools 见 `backend/api/mcp_types.py` |

## 三、待办与迁移计划

> 来源: `docs/NAV4_IA_REDESIGN_2026-09-12.md`

| 期 | 内容 | 状态 |
|---|---|---|
| P0 | SentinelShell 4-tab 化 + `menuOf()` + 4 条 redirect + 守卫测试重写 | ✅ 完成 (2026-09-13) |
| P1 | 判读台主体迁入 / 质量区 | ✅ 完成 (2026-09-13) |
| P1 | ~~CaseQueue 迁入 /action~~ **原声明不实**：`CaseQueuePanel` 有组件有测试但从未挂载（`git log -S` 零挂载记录），`/action` 只挂 `ExecOverviewPanel`（不含 `blocked`）→ 完整队列不可达。R1 裁决（2026-11-18）判定漏挂，已于前端重构 B5 真实补挂 | ✅ 完成 (2026-11-18, B5) |
| P1 | SentinelGraphPage → knowledge + /knowledge/graph 路由 | ✅ 完成 (2026-09-13) |
| P1 | SecNewsShell 拆挂：6 视图直挂 PageLayout, /secnews 索引→feed | ✅ 完成 (2026-09-13) |
| P1 | 更多菜单保留过渡 → P2 评估删除 | ✅ 完成 (2026-09-13) |
| P2 | 死代码清理 (SecNewsShell 物理删除 + UTILITY_GROUPS) + 文档终稿 + 纸面风 theme | ✅ 完成 (2026-09-13) |
| P2 | spec 修订: V0.8.5_PLAN §5 修订注③ + AGENTS.md ×2 + PROJECT/PROGRESS | ✅ 完成 (2026-09-13) |

## 四、关键决策记录

| 决策 | 日期 | 说明 |
|---|---|---|
| **C-2 知识流水线合并 (v0.9.0 R2 / D6)** | 2026-12-06 | 4 个加工页（import/process/compile/compound）合并为 `/knowledge/pipeline?step=` 步骤条单页；4 深链经单段动态兜底重定向；去掉 KnowledgeLayout 四卡片同构头部；CR-3 路由计数 57→55 |
| **C-1 IA 收口 (v0.9.0 R2 / D5)** | 2026-12-06 | 删 5（`/secnews/feed` `/secnews/knowledge` `/secnews/analyze` `/knowledge/khub` `/knowledge/heatmap` → 重定向 + 组件删除）/ 并 2（`/extract`→`/tags`、`/reader/:id`→`/knowledge/deep-read/:id`）/ 挂 1（`/secnews/observability` 进设置二级导航「系统观测」）；简报卡迁 `/` 首页；CR-3 路由守卫基线不变（重定向仍占 `<Route>` 声明） |
| **NAV4 四菜单 + V9 侧栏壳 (V9-B2)** | 2026-12-02 | owner 裁决反转 R4：一级 = 资讯雷达 `/` · 工作台 `/work` · 知识库 `/knowledge` · 设置 `/settings`（恒为 4，第 5 个需再裁决）；壳改为 V9 232px 暗色左侧栏 + 60px sticky topbar + 内容 max-width 1240px；**bandnav 独立条退役**（二级项在 topbar 之下 `.sn-subtabs` 渲染，侧栏仅 4 个一级入口，`BANDNAV_DEFS` → `SUBNAV_DEFS` 3/3/5/2，偏好键 `bandnav-collapsed` 随功能删除）；管道心跳迁侧栏 `.sn-system-card`；仍只并导航层不动路由树（DEV-0470） |
| NAV3 三菜单壳 (R4) | 2026-12-01 | v0.8.11 B4：资讯/工作台/设置；`LAYER_DEFS` 收为 3 项，`knowledge`/`action` 降为兼容别名（`normalizeLayer`）；只并导航层不动路由树；`/action` 拆 3 子路由；bandnav 16→10 chip；Logo→`/work` (R12)；埋点经 `trackNav` 接 page_view/chip_click/tab_click/card_click（`/api/v1/nav/events`） |
| NAV4 四菜单壳 | 2026-09-13 | 资讯/知识/行动/设置；`SentinelShell` 唯一壳，`LAYER_DEFS` 扩展为 4 项（2026-12-01 R4 收口为 NAV3；2026-12-02 V9-B2 再反转为 NAV4，见首行） |
| 判断层拆解 | 2026-09-13 | 「判断是动词不是房间」：判读台→资讯质量区，CaseQueue→行动，graph→知识 |
| /cases 重定向 | 2026-09-13 | `/cases` → `/action`（案件列表归行动菜单） |
| /judge 重定向 | 2026-09-13 | `/judge` → `/`（透传 query；判读台主体组件拆出后挂资讯质量区） |
| 纸面风 theme | 2026-09-13 | 接入现有 `ThemeContext`，demo 的 `--marker`/`--serif` token 映射到现有 CSS 变量体系 |
| SecNewsShell 拆挂 | 2026-09-13 | 6 视图（feed/pipeline/knowledge/analyze/analytics/observability）从 SecNewsShell 子路由改为 PageLayout 直挂；SecNewsShell 退役过渡文件保留至 P2 物理删除；StatusBar 心跳条能力由 SentinelShell pipeline bar 接管 |
