# FRONTEND_INTERACTION_ABLATION_ANALYSIS_2026-12-31（item 41）

> 任务：前端交互重复性分析（消融实验 + 第一性原理，只读）
> 范围：`frontend/src/components/**/*.tsx`、`frontend/src/shell/*.tsx`、`frontend/src/routes/lazy-imports.ts`
> 证据：TypeScript AST 扫描 `/tmp/interaction_points.json`（本机证据，不入仓）+ `npx vitest list` / `npx vitest run --reporter=dot --no-coverage`
> 基线：132 个测试文件 / 946 个用例全部通过（2026-12-31 11:35:59，时长 14.22s）
> 只读承诺：不改任何 `frontend/src`、不改测试、不装依赖、不重启进程；本报告是**唯一落仓文件**

---

## 0. 口径与结论先行

- 交互点总数：**436**（scope 内 246 个源码文件；`onClick` 407、`href` 37、`Link/NavLink` 13、`type=submit` 1、`onSubmit` 1、`role=button` 6、`cursor-pointer` 19）。
- 原生形态：`<button>` 368、`<a>` 37、`<Link>/<NavLink>` 13、自定义 onClick 18。
- 重复聚类：**15 个**（12 个已建第一性判定，3 个标记「留」）。
- 消融结论（是否丢信息/可达性）：2 个建议删、5 个建议合并、3 个保留、2 个风险看板。
- Top 10 建议见 §6。

## 1. 交互点总数与分布

### 1.1 总表（按域）

| 域 | 交互点数 | 主要文件（点数） |
|---|---:|---|
| `components/sentinel` | 118 | `advice/AdviceQueuePanel` 8、`feed/FeedControls` 8、`WorkbenchPage` 5、`work/WorkBriefTab` 6、`work/WorkActionTab` 5 |
| `components/settings` | 80 | `SettingsDashboard` 6、`OrgProfileCard` 5、`DatabaseMaintenanceDangerZone` 5、`ExportActionsCard` 3 |
| `components/knowledge` | 55 | `home/KnowledgeHomePage` 8、`home/CardsView` 5、`home/TaxonomyView` 5、`home/WikiView` 4、`KnowledgeLibraryPage` 4 |
| `components/_root` | 52 | `ContentCalendar` 6、`CompileTrigger` 4、`ContentDraftList` 4 |
| `components/v1` | 41 | `panels/IntelQueuePanel` 12、`V1PrototypeKnowledgeCard` 8、`panels/ExecOverviewPanel` 3、`panels/CaseQueuePanel` 3 |
| `components/report` | 22 | `MonthlyReportBlocks` 5、`WeeklyReportBlocks` 5、`ReportPage` 4 |
| `components/secnews` | 20 | `pipeline/SourceMatrixCard` 4、`analytics/SecNewsAnalytics` 3 |
| `components/action` | 10 | `ApprovalDraftCard` 7、`ApprovalInbox` 2 |
| `components/shared` | 10 | `shared/editorial/InfiniteCanvas` 3 |
| `shell` | 8 | `MenuNav` 7 |
| 其他（`events/search/security/tags/layout/quality`） | 20 | — |

### 1.2 文件热点（top 15）

| 文件 | 交互点 |
|---|---:|
| `components/v1/panels/IntelQueuePanel.tsx` | 12 |
| `components/knowledge/home/KnowledgeHomePage.tsx` | 8 |
| `components/sentinel/advice/AdviceQueuePanel.tsx` | 8 |
| `components/sentinel/feed/FeedControls.tsx` | 8 |
| `components/v1/V1PrototypeKnowledgeCard.tsx` | 8 |
| `components/action/ApprovalDraftCard.tsx` | 7 |
| `components/sentinel/action/RunActionRow.tsx` | 7 |
| `components/v1/caseDetail/ActionsSection.tsx` | 7 |
| `shell/MenuNav.tsx` | 7 |
| `components/ContentCalendar.tsx` | 6 |
| `components/events/EventsReviewBlocks.tsx` | 6 |
| `components/sentinel/action/PlanPanel.tsx` | 6 |
| `components/sentinel/action/ReviewStackPanel.tsx` | 6 |
| `components/sentinel/work/WorkBriefTab.tsx` | 6 |
| `components/settings/SettingsDashboard.tsx` | 6 |

### 1.3 测试覆盖（消融证据）

- 173 个含交互点的源码文件中，仅 **62** 个有 colocated `*.test.tsx`；**111** 个无测试文件。
- 62 个有测试的组件中，**19** 个测试未直接 `fireEvent.click/userEvent.click`（覆盖但不点按钮）。
- 交互最密的三个文件里，`IntelQueuePanel` 与 `AdviceQueuePanel` 有同域 colocated 测试；`KnowledgeHomePage` 测试主要断言导航渲染而非逐按钮点击。

## 2. 重复识别方法与证据口径

- 同一目标路径在 ≥2 个源文件可点：见 §3「同一目标多处入口」。
- 同一对象在同屏出现两个等价动作：如 `FeedMustRead` 头条同屏出现 `DeepReadChip` 与 `readmore`。
- 同一动作的不同名称：「运行分析」「生成日报」都走 `POST /api/v1/workflow/briefs/generate`。
- 同一对象的不同入口形态：「发布」既出现在 `KnowledgeIntakeBlock`（批量沉淀→发布队列）又出现在 `V1PrototypeKnowledgeCard`（生命周期按钮）。
- 测试存活证据：`vitest run` 证明 UI 交互点仍可渲染与点击；但 111/173 交互文件无 colocated 测试，说明“存在”不等于“被守卫”。

## 3. 重复聚类清单

每条格式：`[名称 / 位置（文件:行号）/ 重复形态 / 消融建议 / 第一性原理判定]`

### 3.1 `/action` 六入口（P3/P2）

- **名称**：行动队列入口
- **位置**：
  - `components/sentinel/work/WorkActionTab.tsx:83`（`处理`）
  - `components/sentinel/work/WorkActionTab.tsx:120`（`去行动队列`）
  - `components/sentinel/work/WorkActionTab.tsx:156`（建议卡 `去处理`）
  - `components/sentinel/work/WorkBriefTab.tsx:191`（行动清单 `去处理`）
  - `components/sentinel/ai-push/AdviceDigestCard.tsx:67`（`去行动队列 →`）
  - `components/v1/panels/IntelQueuePanel.tsx:96`（链路徽标 `建议`）
  - `components/v1/panels/IntelQueuePanel.tsx:191`（确认后 `去生成建议 →`）
  - `components/knowledge/KnowledgeLibraryPage.tsx:148`（知识对象 `→ 行动`）
- **重复形态**：同一目标在 4 个源文件、6+ 处可点；同页内 `WorkActionTab` 有 3 处。
- **消融建议**：合并。第一性保留点 = `WorkbenchPage.tsx` 的统一 `goAction()` 入口；对象级入口（AdviceDigestCard、KnowledgeLibraryPage、IntelQueuePanel confirmed-next）保留为**对象带上下文直达**。
- **第一性判定**：P3 要求“每路由至少一持久入口”，但不要求同页 3 个；P2 要求同一概念一个名字，当前同页存在 `处理`/`去处理`/`去行动队列`/`建议` 四种说法。

### 3.2 `/knowledge/library` 三入口（P3/P2）

- **名称**：编目挑选/深度阅读入口
- **位置**：
  - `components/knowledge/home/CardsView.tsx:86`（`去编目挑选`）
  - `components/knowledge/home/KnowledgeHomePage.tsx:241`（`深度阅读` → `/knowledge/library`）
  - `components/knowledge/home/TaxonomyView.tsx:35`（`去编目`）
- **重复形态**：同一目标在 3 个源文件可点。
- **消融建议**：合并。保留 `KnowledgeHomePage.tsx:241`（主路径卡），其余两处保留为“上下文中的补充入口”但统一文案。
- **第一性判定**：P2 一个概念一个名字；当前同一目标出现 `深度阅读`/`去编目挑选`/`去编目` 三个名字。

### 3.3 `/report` 三入口（P3）

- **名称**：报告页入口
- **位置**：
  - `components/sentinel/WorkbenchPage.tsx:146`（`成长报告`）
  - `components/sentinel/work/WorkActionTab.tsx:97`（`查看报告`）
  - `components/settings/ExportActionsCard.tsx:17`（`日报 / 周报 (报告页) →`）
- **重复形态**：同一目标在 3 个源文件可点。
- **消融建议**：合并文案。保留 `WorkbenchPage.tsx`（页面头部主入口）与 `ExportActionsCard.tsx`（导出语境），`WorkActionTab.tsx:97` 可改为同一名称或删除。
- **第一性判定**：P2；同一目标三个名字（`成长报告`/`查看报告`/`日报 / 周报`）违反“一个概念一个名字”。

### 3.4 `/deep/hotspot/:id` 头条同屏双入口（P3/P2）

- **名称**：今日必读头条“进入深度阅读”
- **位置**：
  - `components/sentinel/feed/FeedMustRead.tsx:36`（`DeepReadChip`，`label=进入深度阅读`）
  - `components/sentinel/feed/FeedMustRead.tsx:54`（`readmore` 按钮，同样 `进入深度阅读`）
  - `components/sentinel/feed/FeedRadar.tsx:151`（`查看 AI 解读`，同目标）
- **重复形态**：同一对象同屏两个等价按钮；另一个视图再叫“查看 AI 解读”。
- **消融建议**：删 `FeedMustRead.tsx:36` 或 `:54` 之一；保留 `FeedMustRead.tsx:54`（更明显的 CTA），`FeedRadar.tsx:151` 统一为同一文案。
- **第一性判定**：P2；同一动作同一对象出现两种文案，且同屏双入口是典型冗余。

### 3.5 `/knowledge/pipeline?step=compile` 与旧 `/knowledge/compile`（P2/P3）

- **名称**：AI 体系化/编译入口
- **位置**：
  - `components/knowledge/home/KnowledgeHomePage.tsx:138`（`AI 体系化` → `/knowledge/pipeline?step=compile`）
  - `components/knowledge/home/WikiView.tsx:35`（`AI 体系化` → `/knowledge/pipeline?step=compile`）
  - `components/sentinel/graph/GraphSide.tsx:147`（旧式入口 → `/knowledge/compile`，经 `routes/index.tsx:63-68` 重定向）
- **重复形态**：同一概念三个入口，两个名字（`AI 体系化` 与旧路径）。
- **消融建议**：保留 `KnowledgeHomePage.tsx:138`；`WikiView.tsx:35` 保留但统一文案；`GraphSide.tsx:147` 改成 canonical `/knowledge/pipeline?step=compile` 或删除。
- **第一性判定**：P2（一个概念一个名字一个口径）+ P3（对象导航入口应唯一）。

### 3.6 `/knowledge/pipeline?step=import` 双入口（P2/P3）

- **名称**：新建知识库/导入入口
- **位置**：
  - `components/knowledge/home/KnowledgeHomePage.tsx:140`（`新建知识库` → `/knowledge/pipeline?step=import`）
  - `components/knowledge/DeepReadMode.tsx:244`（`去知识流水线` → `/knowledge/pipeline?step=import`）
- **重复形态**：同一目标两个名字。
- **消融建议**：保留 `KnowledgeHomePage.tsx:140` 作为主入口；`DeepReadMode.tsx:245` 是 stub 阻断后的恢复入口，应保留但统一为同一术语。
- **第一性判定**：P2/P5；深读页已有 stub 阻断，不应再出现另一个“导入”概念入口。

### 3.7 “运行分析” vs “生成日报”（P2/P4）

- **名称**：生成工作流简报
- **位置**：
  - `components/sentinel/WorkbenchPage.tsx:147`（`运行分析` → `generateWorkflowBrief`）
  - `components/sentinel/workflow/WorkflowOverviewPanel.tsx:242-250`（`生成日报` → 同一 `generateWorkflowBrief`）
  - `components/sentinel/work/WorkBriefTab.tsx:150`（空态文案再次指向“运行分析”）
- **重复形态**：同一端点两个按钮两个名字。
- **消融建议**：合并为一个名字。第一性保留点 = `WorkbenchPage.tsx:147`（主操作），`WorkflowOverviewPanel.tsx:250` 可保留但改名为同一术语。
- **第一性判定**：P2；P4 要求人工闸可见可数，两个名字会让审计面割裂。

### 3.8 “发布”双轨（P2/P4）

- **名称**：知识发布
- **位置**：
  - `components/v1/KnowledgeIntakeBlock.tsx:168-175`（批量沉淀队列里的 `发布`）
  - `components/v1/V1PrototypeKnowledgeCard.tsx:116-123`（生命周期按钮 `发布`）
- **重复形态**：同一动作在同一页面/视图出现两次，语义略有差异（intake 队列发布 vs 单条生命周期发布）。
- **消融建议**：合并入口或明确分层。保留 `KnowledgeIntakeBlock.tsx:175`（待发布队列的唯一出口），`V1PrototypeKnowledgeCard.tsx:123` 仅在卡片详情保留。
- **第一性判定**：P2（同一概念一个名字）+ P4（发布是人工闸，入口应可审计）。

### 3.9 “采纳/采用”三入口（P2/P4）

- **名称**：知识采用
- **位置**：
  - `components/sentinel/advice/AdviceQueuePanel.tsx:403-405`（`采纳并立项`）
  - `components/sentinel/advice/AdviceQueuePanel.tsx:411-414`（`立项`，同一 `adopt` 组合）
  - `components/v1/V1PrototypeKnowledgeCard.tsx:204-209`（`采用此经验` → `确认采用`）
- **重复形态**：同一概念三个名字，且 `AdviceQueuePanel` 内同一动作两个按钮。
- **消融建议**：统一术语为 `采纳`；`AdviceQueuePanel.tsx:414` 与 `:405` 保留一个，`V1PrototypeKnowledgeCard.tsx:209` 可改为同一词。
- **第一性判定**：P2（一个概念一个名字）+ P4（人工闸不应有同义多入口）。

### 3.10 “批准”双轨（P2/P4）

- **名称**：AI 提案批准
- **位置**：
  - `components/action/ApprovalDraftCard.tsx:189`（`批准` → `armed` → `确认批准`）
  - `components/sentinel/work/ApprovalStepper.tsx:110-118`（`执行本步`）
- **重复形态**：同一“批准/确认”动作在两个页面两种文案。
- **消融建议**：保留 `ApprovalDraftCard.tsx`（双确认闸），`ApprovalStepper.tsx` 统一为 `批准` 语义，不引入第三个名字。
- **第一性判定**：P2/P4；人工闸必须可审计，术语分裂会让回执难以对齐。

### 3.11 `/knowledge/deep-read/:id` 双入口（P3/P2）

- **名称**：知识深读
- **位置**：
  - `components/knowledge/KnowledgeLibraryPage.tsx:140`（`深读`）
  - `components/v1/V1PrototypeKnowledgeCard.tsx:60`（`深读`）
- **重复形态**：同一对象在库页与 v1 卡片各一个入口。
- **消融建议**：保留 `KnowledgeLibraryPage.tsx:140`；`V1PrototypeKnowledgeCard.tsx:60` 可保留为上下文入口，但应统一为同一名称。
- **第一性判定**：P3（对象导航）+ P2（同一对象一个入口名字）。

### 3.12 `/knowledge` 三入口（P3/P2）

- **名称**：知识库总入口
- **位置**：
  - `components/sentinel/ai-push/AiPulseCard.tsx:51`（`AI 抽取` → `/knowledge`）
  - `components/sentinel/graph/GraphSide.tsx:74`（`在知识库中查看`）
  - `components/v1/panels/IntelQueuePanel.tsx:93`（链路徽标 `知识`）
- **重复形态**：同一目标三个名字。
- **消融建议**：保留 `AiPulseCard.tsx`（首屏轻量条）与 `IntelQueuePanel.tsx`（链路徽标），`GraphSide.tsx:74` 统一为同一名称。
- **第一性判定**：P2；同一概念三个名字会造成“知识库/知识/在知识库中查看”混用。

### 3.13 `/secnews/pipeline` 双入口（P3）

- **名称**：采集/管道入口
- **位置**：
  - `components/sentinel/feed/FeedControls.tsx:154`
  - `components/v1/panels/IntelQueuePanel.tsx:90`
- **重复形态**：同一目标两个入口，语义一致（采集管道）。
- **消融建议**：留。两者处于不同上下文（Feed 控制条 vs 情报链路徽标），删任意一个会损失可达性。
- **第一性判定**：P3 允许“以对象做导航”的多个上下文入口，但应统一文案。

### 3.14 `/cases/:id` 双入口（P3）

- **名称**：案件详情
- **位置**：
  - `components/v1/panels/CaseQueuePanel.tsx:68`
  - `components/v1/panels/ExecOverviewPanel.tsx:97`
- **重复形态**：同一对象在两个面板各一个入口。
- **消融建议**：留。`CaseQueuePanel` 是队列视图，`ExecOverviewPanel` 是执行总览；两者是不同视图的对象导航。
- **第一性判定**：P3；同一对象多个入口可接受，但应在视觉上区分“队列”与“执行”。

### 3.15 `/` 五入口（P3）

- **名称**：资讯雷达首页入口
- **位置**：
  - `components/knowledge/home/KnowledgeHomePage.tsx:180`（`去采集资讯`）
  - `components/sentinel/WorkbenchPage.tsx:145`（`返回资讯`）
  - `components/sentinel/action/ReviewStackPanel.tsx:132`
  - `components/sentinel/graph/GraphCanvas.tsx:48`
  - `components/sentinel/graph/GraphFilters.tsx:56`
- **重复形态**：同一目标五个入口，四个名字。
- **消融建议**：保留 `WorkbenchPage.tsx:145` 与 `KnowledgeHomePage.tsx:180`；`ReviewStackPanel.tsx:132`、`GraphCanvas.tsx:48`、`GraphFilters.tsx:56` 统一为同一术语。
- **第一性判定**：P2；同一首页五个入口名字分裂，违反“一个概念一个名字”。

## 4. 消融实验视角（砍后损失评估）

| 聚类 | 砍掉建议 | 损失信息/可达性 | 判定 |
|---|---|---|---|
| 3.1 `/action` 六入口 | 合并同页 `WorkActionTab` 三个入口 | 低；保留对象级直达 | 合并 |
| 3.2 `/knowledge/library` 三入口 | 统一文案 | 低 | 合并 |
| 3.3 `/report` 三入口 | 统一文案 | 低 | 合并 |
| 3.4 `/deep/hotspot/:id` 头条双入口 | 删一个 | 中；删错会丢 CTA | 删（保 `readmore`） |
| 3.5 `/knowledge/pipeline?step=compile` | 旧路径改 canonical | 低 | 合并 |
| 3.6 `/knowledge/pipeline?step=import` | 统一 stub 阻断恢复入口 | 低 | 合并 |
| 3.7 “运行分析” vs “生成日报” | 统一名字 | 低 | 合并 |
| 3.8 “发布”双轨 | 保留队列发布，卡片保留详情发布 | 中 | 留（分层） |
| 3.9 “采纳/采用”三入口 | 统一为 `采纳` | 低 | 合并 |
| 3.10 “批准”双轨 | 统一术语 | 低 | 合并 |
| 3.11 `/knowledge/deep-read/:id` 双入口 | 保留库页入口 | 低 | 留 |
| 3.12 `/knowledge` 三入口 | 统一文案 | 低 | 合并 |
| 3.13 `/secnews/pipeline` 双入口 | 留 | 中 | 留 |
| 3.14 `/cases/:id` 双入口 | 留 | 中 | 留 |
| 3.15 `/` 五入口 | 统一文案 | 低 | 合并 |

## 5. 第一性原理判据声明

以下五条为 `frontend/src/AGENTS.md` §6.2 原文引用（判据来源）：

1. **P1 诚实状态优先于更多功能**（错误 ≠ 空态，降级声明原因，`ok:true` 必有结果）
2. **P2 一个概念一个名字一个口径**（跨页数字走统计口径注册表，同屏不出现两个「今日」）
3. **P3 以对象做导航**（一级菜单挂情报/知识/行动/回执，每路由至少一持久入口）
4. **P4 自动化每一环留人工闸与审计面**（确认/发布/执行默认有闸，状态可见可数）
5. **P5 先全文、后摘要、再知识**（内容完整性分级是 AI 链路前置）

## 6. Top 10 合并/删除建议（按收益排序）

| # | 建议 | 证据位置 | 收益 | 风险 |
|---:|---|---|---|---|
| 1 | 合并 `/action` 同页三入口，统一为 `去行动` | `components/sentinel/work/WorkActionTab.tsx:83,120,156` + `components/sentinel/work/WorkBriefTab.tsx:191` | 高 | 低 |
| 2 | 统一「运行分析/生成日报」为同一名字 | `components/sentinel/WorkbenchPage.tsx:147`、`components/sentinel/workflow/WorkflowOverviewPanel.tsx:250` | 高 | 低 |
| 3 | 统一「采纳/采用/立项」为 `采纳` | `components/sentinel/advice/AdviceQueuePanel.tsx:403,411`、`components/v1/V1PrototypeKnowledgeCard.tsx:204` | 高 | 低 |
| 4 | 删除头条同屏双「进入深度阅读」之一 | `components/sentinel/feed/FeedMustRead.tsx:36,54` | 高 | 中 |
| 5 | 统一「批准/执行本步」术语 | `components/action/ApprovalDraftCard.tsx:189`、`components/sentinel/work/ApprovalStepper.tsx:118` | 中 | 低 |
| 6 | 统一「知识库/知识/在知识库中查看」入口名 | `components/sentinel/ai-push/AiPulseCard.tsx:51`、`components/sentinel/graph/GraphSide.tsx:74`、`components/v1/panels/IntelQueuePanel.tsx:93` | 中 | 低 |
| 7 | 统一「深度阅读/去编目挑选/去编目」入口名 | `components/knowledge/home/KnowledgeHomePage.tsx:241`、`components/knowledge/home/CardsView.tsx:86`、`components/knowledge/home/TaxonomyView.tsx:35` | 中 | 低 |
| 8 | 旧 `/knowledge/compile` 入口改 canonical `/knowledge/pipeline?step=compile` | `components/sentinel/graph/GraphSide.tsx:147` | 中 | 低 |
| 9 | 统一「发布」双轨入口名并明确分层 | `components/v1/KnowledgeIntakeBlock.tsx:168` + `components/v1/V1PrototypeKnowledgeCard.tsx:116` | 中 | 低 |
| 10 | 统一「成长报告/查看报告/日报·周报」入口名 | `components/sentinel/WorkbenchPage.tsx:146`、`components/sentinel/work/WorkActionTab.tsx:97`、`components/settings/ExportActionsCard.tsx:17` | 中 | 低 |

## 7. 观察项（不立即动）

- **测试覆盖缺口**：111/173 个含交互点组件无 colocated 测试；建议先把 Top 10 涉及组件补上点击级测试，再做合并/删除。
- **P4 审计面**：`ApprovalStepper` 与 `ApprovalDraftCard` 都是人工闸，但术语不一致；建议统一为 `批准` 并在审计日志里保留同一动作名。
- **P5 前置**：`KnowledgeLibraryPage` 已用 `content_tier` 挡 stub 深读（`:131-138`），这是正确的“先全文后摘要”守卫；后续合并入口时不要把 stub 重新放开。

## 8. 复现命令

```bash
# 1) 交互点 AST 扫描（只读，证据在 /tmp）
python3 /tmp/scan_interaction_points_ast.py
# 2) 测试收集与基线（只读，不改测试）
cd frontend
npx vitest list --reporter=verbose --no-coverage
npx vitest run --reporter=dot --no-coverage
```

## 9. 附注

- 本报告所有位置均为仓库内相对路径，可直接点击定位。
- 本报告未改任何 `frontend/src` 文件、未改测试、未安装依赖、未 push。
