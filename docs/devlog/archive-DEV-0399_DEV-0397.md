# DEV_LOG 归档：DEV-0399 ~ DEV-0397

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-11-29 09:38 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0399] refactor(fe): 前端重构 V1 B5.6 — 剩余 7 个超限文件拆分 + R3 契约冲突裁决（§2.1 硬规则 3 vs §2.3 保留物）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B5.6（owner 指令「先处理那 7 个超限文件和契约冲突的裁决」）= 7 文件拆分 + R3 口径落地
- **性质声明**: 拆分部分同 §9/§10 = **结构性拆分**，非视觉重做、非数据层重写；DOM/class/`data-testid`/aria/内联 style 值逐字保留，取数原样搬运，**未接 `hooks/useQuery`**
- **改动面（28 新建 + 7 容器改写）**:
  - `skills/SkillBuilder.tsx` 552 → **176**（`skills/` 8 件，步进/草稿/提交/dry-run 全留容器）
  - `reader/DeepReaderPage.tsx` 495 → **202**（`reader/` 5 件，含 deepReaderModel 161 / DeepReaderMarkdown 113）
  - `events/EventsReviewPage.tsx` 341 → **216**（EventsReviewBlocks 223 / eventsReviewModel 37）
  - `dashboard/Dashboard.tsx` 341 → **110**（dashboardModel 83 / SkillMatrix 76 / HealthCard 59 / TriggerTimeline 55）
  - `report/WeeklyReport.tsx` 369 → **146**（WeeklyReportBlocks 212 / WeeklyReportHighlights 91 / sharedBlocks 90 周月共用）
  - `report/MonthlyReport.tsx` 368 → **138**（MonthlyReportBlocks 222 / MonthlyReportHighlights 93）
  - `shared/NoteEditor.tsx` 334 → **155**（noteEditorModel 148 内联 style 常量 / NoteEditorList 101 / NoteEditorComposer 44）
  - 28 个新建非测试文件最大 **223** 行、7 容器最大 **216** 行，全部 ≤300；导出名与文件路径全部不变（`WeeklyReportContent` / `MonthlyReport` / `DeepReaderPage` / `NoteEditor` / `SkillBuilder` / `Dashboard` / `EventsReviewPage`）
- **`NoteEditor` 归属裁决**: 消费方 `components/ReviewPage.tsx` L16 import / L136 使用（路由 `/reviews`）→ 归**知识域**（此前 §10.4 记「归属待确认」）。物理位置仍在 `components/shared/`，迁移需改 import，本批不做
- **守卫保持（本批最高风险项）**: `nav4_shell.test.tsx` 三条断言涉及本批文件，守卫文件**未改**，实测：① 「5 视图文件存在且带 colocated test」→ `EventsReviewPage.tsx` / `DeepReaderPage.tsx` **原地保留为同名容器**，两个 `.test.tsx` 原位原名未动 ② 「5 视图不得自嵌 SentinelShell」→ 两容器 grep 计数 **0** ③ 「TODO 闭环」→ `DeepReaderPage.tsx` 的 `backend not implemented` grep 计数 **0**。既有测试（`EventsReviewPage` / `DeepReaderPage` / `ReviewPage` / `SkillBuilder` / `Dashboard`）**一行未改**并通过
- **R3 裁决（契约冲突关闭）**: §2.1 硬规则 3「单个非测试文件 ≤300 行」与 §2.3「保留物（不重写）」在契约层直接冲突。**实测事实**（非印象）：`types/index.ts` 907 行含 **569 行纯类型声明**（81 interface / 仅 7 导出函数）· `types/codegarden.ts` 453 含 338 行类型 · `contexts/I18nContext.tsx` 957 为词条表 · `api/*` 每个文件含 35–82 个「1 函数 = 1 端点」的薄封装。→ **长度来自声明式契约而非逻辑密度**，硬拆会切碎类型定义、破坏 §2.3 与 §2.1 硬规则 2（跨域 import 出口）。裁决口径 = **按文件类别分层豁免，非全站豁免**：① 契约层（`types/` `api/` `contexts/` `lib/` `hooks/realtime.ts`）豁免，改为**按文件职责拆分** ② **组件层零豁免**（`components/` `pages/` `primitives/` `shell/` 一律 ≤300），当前组件层剩余 **17 件全部归 B6**，不得以「历史遗留」留存 ③ 豁免清单逐条可查（契约 §0 R3 行 + §2.1 硬规则 3 脚注），不静默绕过
  - **例外**：`api/settings.ts` 847 虽在豁免目录，但它是 B3 新建且已登记缺口 **G5** → G5 仍有效，B6 按子域拆分，**不因 R3 豁免而关闭**
- **实测门禁（全绿）**:
  - `npx tsc --noEmit` exit 0（全仓，非局部快照）
  - `npx vitest run --coverage` **110 文件 / 783 tests 全通过，0 失败**；覆盖率 Stmts 58.64 / Branch 77.50 / Funcs 59.97 / Lines 58.64（B5 续拆批 58.61/77.58/59.59/58.61、B0 基线 57.05/76.39/57.42/57.05，阈值未下调）
  - `npx vite build --logLevel error` exit 0；`python scripts/generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7，纯前端改动架构数字未变）
- **体积**: 首屏 JS gzip **92,770 B**（index 27,697 + vendor-react 53,816 + SentinelHomePage 11,257）—— 较 B5 续拆批 92,776 **−6 B**（本批回落），较 D7 收口 92,758 累计 **+12 B / +0.013%**（D8 未扩大）。全量 JS 559,813 B / 75 chunk（+1,289 B，chunk 数持平）
- **残留**: ① 组件层 17 件超限归 B6（已写入契约 §6 B6 行 + §11.3 清单）② `api/settings.ts` G5 仍有效 ③ LCP 仍未复测 ④ `NoteEditor` 物理位置未迁（迁移需改 `ReviewPage.tsx` import）
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §11（§11.1 改动面 / §11.2 守卫 / §11.3 R3 裁决 / §11.4 门禁 / §11.5 残留）+ §1 批次表 + §10.4 加关闭指向；契约 §0 R3 行 + §2.1 硬规则 3 脚注 + §6 批次表 B5.6/B6 行 + 批次进度表；CHANGELOG B5.6 小节
## [DEV-0398] refactor(fe): 前端重构 V1 B5 续拆 — 知识域 + 行动域剩余 9 个超限文件拆分达标
- **时间**: 2026-11-18
- **类型**: 绞杀者 B5 续拆（owner 裁决「续拆 B5 剩余 9 个」，承接 DEV-0397 §范围偏差）；退出条件同 B5（首屏区块全保留 / 单文件 ≤300 行 / 包体积不增）
- **性质声明**: **结构性拆分**（容器 + 纯展示区块），非视觉重做、非数据层重写；DOM/class/`data-testid`/aria 逐字保留，取数逻辑原样搬运，**未接 `hooks/useQuery`**、未改任何请求 URL/顺序/次数
- **改动面（9 容器改写 + 38 新建，均在 `frontend/src/components/`）**:
  - `v1/CaseDetail.tsx` 784 → **226**；拆出 `v1/caseDetail/` 10 件：ActionsSection 206 / `useCaseDetailMutations.ts` 205 / KnowledgeSection 94 / JudgmentsSection 92 / CaseDetailHeader 69 / RecallKnowledgeSection 56 / EvidenceSection 42 / caseDetailModel 35 / WalkthroughPathsCard 29 / CaseBadge 22
  - `knowledge/ReviewMode.tsx` 658 → **190**；拆出 `knowledge/review/` 5 件：ReviewFlipCard 234 / ReviewStates 100 / ReviewComplete 85 / reviewModel 58 / ReviewHeader 29
  - `knowledge/KnowledgeImport.tsx` 538 → **234**；拆出 `knowledge/import/` 5 件：SourceCards 156 / CuboxImportCard 111 / ImportStatusBar 77 / ImportHero 45 / importModel 40
  - `sentinel/review/ReviewOverlay.tsx` 584 → **91**；拆出 ReviewSessionView 175 / ReviewManageView 165 / reviewModel 102 / ReviewDataView 90
  - `action/ApprovalInbox.tsx` 449 → **149**；拆出 ApprovalDraftCard 231 / ApprovalFailedList 57 / approvalModel 46 / ApprovalBadge 18
  - `knowledge/KnowledgeCompoundingDashboard.tsx` 534 → **110**；拆出 CompoundingCards 246 / compoundingDashboardModel 234 / CompoundingStates 80
  - `knowledge/DeepReadMode.tsx` 503 → **196**；拆出 DeepReadArticle 178 / DeepReadSidebar 126 / DeepReadHeader 52 / deepReadModeModel 33
  - `knowledge/KnowledgePlanningPanel.tsx` 388 → **173**；拆出 PlanningActionCard 183 / planningModel 69
  - `knowledge/AttentionHeatmap.tsx` 358 → **153**；拆出 AttentionHeatmapGrid 178 / attentionModel 91
  - 38 个新建非测试文件最大 **246** 行、9 个容器最大 **234** 行，全部 ≤300；导出名与文件路径全部不变（`ReviewOverlay` 以 `export type { RvView }` 再导出、`CaseDetail` 以 `export { Badge }` 再导出，消费方 `SentinelActionPage` / `ReviewStackPanel` / `V1Prototype` 的 import 路径未改）
- **实现方式**: 5 路并行子任务（行动域两件 / CaseDetail / 知识域复习+导入 / 看板+深读 / 规划+热力）。**所有门禁数字由主会话在合并态统一复测**，子任务自验仅作局部快照（实现与验证分离）
- **契约保持点（本批最高风险项 = R19.1）**: `CaseDetail` 拆分**不得让子区块各自取数**（否则退化为 1+N）。实测：`getCaseAggregate` 仅容器一处调用，`getCase/listJudgments/listActions/listRuns/listArtifacts` 零调用；`v1/__tests__/c11_aggregate_and_sse.test.tsx`（R19.1 + c10 R14.5 mount 期 aggregate 恰 2 次）**一行未改**且通过。另：新增区块文件**零新增 echarts import**（仍经 `shared/EChart` 单一入口，契约 §2.1 硬规则 4 未破）
- **实测门禁（全绿）**:
  - `npx tsc --noEmit` exit 0（全仓，非局部快照）
  - `npx vitest run --coverage` **110 文件 / 783 tests 全通过，0 失败**；覆盖率 Stmts 58.61 / Branch 77.58 / Funcs 59.59 / Lines 58.61（B5 首批 58.38/77.48/58.82/58.38、B4 态 58.16/77.36/58.39/58.16、B0 基线 57.05/76.39/57.42/57.05，阈值未下调）；**DEV-0397 披露的 `OpsRunsPanel` flaky 本轮未复现**（既有抖动登记保留，治理仍留 B6）
  - `npx vite build --logLevel error` exit 0；`python scripts/generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7，纯前端改动架构数字未变）
  - 组件层直调 grep（`getJSON|postJSON|apiFetch` → `lib/api`）保持 0
- **偏差 D8 延续（负向）**: 首屏 JS gzip **92,776 B**（index 27,702 + vendor-react 53,816 + SentinelHomePage 11,258）—— 较 B5 首批 92,772 **+4 B**，较 D7 收口 92,758 **累计 +18 B / +0.019%**。「包体积不增」仍严格未达成，但归因不变：两域均为 lazy 路由，38 个新模块只改变各自路由 chunk 的图序与 import 样板，**未新增首屏关键路径代码**。入口 CSS 15,470 B；全量 JS 558,524 B / 75 chunk（较首批 +1,679 B、较 D7 累计 +3,183 B，chunk 数持平）
- **残留（不隐藏）**: ① 两域内**仍有 7 个超限文件未拆** —— 行动域 `events/EventsReviewPage.tsx` 341 / `report/WeeklyReport.tsx` 369 / `report/MonthlyReport.tsx` 368；知识域 `skills/SkillBuilder.tsx` 552 / `reader/DeepReaderPage.tsx` 495（**被源码文本守卫直读，拆前须先处理守卫**）/ `dashboard/Dashboard.tsx` 341；`shared/NoteEditor.tsx` 334 域归属待确认 → 建议并入 B6 或另开 B5.6，**不由实现侧自行扩批** ② **契约内在冲突需 owner 裁决**：§2.1 硬规则 3「单文件 ≤300 行」与 §2.3「保留物（不重写）」在类型/API 契约层直接冲突 —— `contexts/I18nContext.tsx` 957 / `types/index.ts` 907 / `api/settings.ts` 847（= 缺口 G5）/ `api/v1.ts` 762 / `api/knowledge.ts` 572 / `types/codegarden.ts` 453 / `api/secnews.ts` 420 / `api/codegarden.ts` 375 / `hooks/realtime.ts` 315 全部 >300，须明确豁免口径而非静默绕过 ③ LCP 仍未复测（B5.5 瘦身批 + B6 收口时统一用 `perf/lcp_probe.mjs` 同脚本同夹具复测）
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §10（§10.1 改动面 / §10.2 契约保持点 / §10.3 门禁实测 / §10.4 B5 残留）+ §1 批次表 B5 更新为 ◐；§9.5 范围偏差条目改为「已由 owner 裁决为 12 文件」；CHANGELOG B5 续拆小节
## [DEV-0397] refactor(fe): 前端重构 V1 B5 — 知识域图谱 + 行动域拆分（三超限文件达标）+ R1 补挂 CaseQueuePanel
- **时间**: 2026-11-18
- **类型**: 绞杀者 B5（退出条件 = 首屏区块全保留 / 单文件 ≤300 行 / 包体积不增；第 3 项严格未达成 → 偏差 D8）+ owner 裁决 R1 落地
- **性质声明**: 本批为**结构性拆分**（容器 + 纯展示区块），非视觉重做、非数据层重写；DOM/class/`data-testid`/aria 逐字保留，取数逻辑原样搬运，**未接 `hooks/useQuery`**（接线风险留给 owner 另批裁决）
- **改动面（12 新建 + 3 容器改写，全在 `frontend/src/components/sentinel/`）**:
  - `SentinelGraphPage.tsx` 766 → **288**；拆出 `graph/graphModel.ts` 250 / `graph/GraphSide.tsx` 157 / `graph/GraphCanvas.tsx` 108 / `graph/GraphSvg.tsx` 107 / `graph/GraphFilters.tsx` 59
  - `SentinelActionPage.tsx` 576 → **284**；新增 `action/ReviewStackPanel.tsx` 160 / `action/JudgingQueuePanel.tsx` 123 / `action/actionModel.ts` 119 / `action/ActionFloorHeader.tsx` 32
  - `action/RunStage.tsx` 333 → **109**；拆出 `action/RunActionRow.tsx` 191 / `action/RunFinishForm.tsx` 78 / `action/runStageModel.ts` 70（导出名与 props 签名逐字不变，消费方 `ActionCommandConsole.tsx` 与 `stages.test.tsx` 零改动）
- **守卫零放宽（关键实现约束）**: `nav4_shell.test.tsx` 两条**源码文本守卫**直读 `SentinelGraphPage.tsx`（`const [canvasMode, setCanvasMode] = useState(false)` 字面写法 + `from '../shared/editorial/InfiniteCanvas'` + `画布模式` 文案）。本批选择**把三要素留在容器**满足守卫（实测 L36/L59 + L58/60/191），守卫文件**一字未改**，未走 B2 的聚合断言变通路径；`layer="action"`（守卫 L116）仍在容器 L223。`SentinelGraphPage.test.tsx`(389) / `stages.test.tsx`(236) / `ActionCommandConsole.test.tsx` / `PlanPanel.test.tsx` / `ApprovalInbox.test.tsx` / `CopilotCards.test.tsx` 零断言改动
- **R1 补挂（关闭验证报告 §7.2 遗留项 D3/ACT-17）**: `<CaseQueuePanel />` 挂入 `/action` 容器 L268（`ApprovalInbox` 之后、`ExecOverviewPanel` 之前；队列含 `blocked` 而总览只取 `open/in_progress`，二者互补）；`CaseQueuePanel.tsx`(103) 本体与其测试未改；`SentinelActionPage.test.tsx` **追加** 1 条挂载守卫并做负向验证（临时删该行 → `expected null not to be null` 失败；恢复后通过），用例数 782 → 783；同步更正 `routes/ROUTE_REGISTRY.md`：`/action` 行补记 CaseQueuePanel，P1 «CaseQueue 迁入 /action ✅ 完成 (2026-09-13)» 拆分并标注**原声明不实**（`git log -S` 零挂载记录）
- **实测门禁（全绿）**:
  - `npx tsc --noEmit` exit 0
  - `npx vitest run --coverage` **110 文件 / 783 tests 全通过**；覆盖率 Stmts 58.38 / Branch 77.48 / Funcs 58.82 / Lines 58.38（B4 态 58.16/77.36/58.39/58.16、B0 基线 57.05/76.39/57.42/57.05，阈值未下调）
  - `npx vite build --logLevel error` exit 0；`python scripts/generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7）
  - 组件层直调 grep（`getJSON|postJSON|apiFetch` → `lib/api`）**0 行**，B3 成果保持
  - ⚠️ **flaky 披露（同 DEV-0396 型）**: 全量并发首跑 1 例失败 `components/settings/OpsRunsPanel.test.tsx` L42（断言 `失败 1` 时停在「载入中…」）。三条判定证据：单跑该文件 5/5 通过、该文件自 `7f65f1a`（B0–B3）后零改动且本批未触碰设置域、全量复跑 110/783 全绿 → 判为负载敏感型既有抖动、非本批引入；设置域抖动治理并入 B6
- **偏差 D8（负向，需 owner 知情）**: 退出条件 3「包体积不增」严格未达成 —— 首屏 JS gzip **92,772 B**（index 27,697 + vendor-react 53,816 + SentinelHomePage 11,259）较 D7 收口 92,758 B **+14 B / +0.015%**。归因：新增 12 个模块导致入口 chunk 模块 id 与图序位移（entry +11 / 页 chunk +3），无新依赖、无新增首屏代码路径（`/action` 与 `/knowledge/graph` 均 lazy，CaseQueuePanel 落行动域 chunk）。量级在 gzip 噪声内，但按纪律登记、不声称达标。全量 JS 556,845 B / 75 chunk（+1,504 B，chunk 数持平）
- **范围偏差（不隐藏）**: 契约 §6 的 B5 = 「知识域 `/knowledge` + 行动域 `/action` 重写」，本轮按 owner **点名的三个超限文件**执行。两域内仍有超限未覆盖 —— 行动域 `review/ReviewOverlay.tsx` 584 / `action/ApprovalInbox.tsx` 449 / `v1/CaseDetail.tsx` 784；知识域 `knowledge/ReviewMode.tsx` 658 / `KnowledgeImport.tsx` 538 / `KnowledgeCompoundingDashboard.tsx` 534 / `DeepReadMode.tsx` 503 / `KnowledgePlanningPanel.tsx` 388 / `AttentionHeatmap.tsx` 358。故 §1 批次表 B5 记 **◐ 部分达标**
- **残留**: ① LCP 仍未复测（本批未改首屏渲染路径，但不得声称无影响）② 首屏 +14 B 与全量 +1,504 B 并入 B5.5 瘦身批（R2 裁决批次）一并处理 ③ `ROUTE_REGISTRY` 其余过渡项未动
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §9（§9.1 改动面 / §9.2 守卫 / §9.3 R1 / §9.4 门禁 / §9.5 体积与偏差）；CHANGELOG B5 小节；契约 §0 R1/R2 裁决行入仓
