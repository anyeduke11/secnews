# PRD 对齐审计 — SecNews工作台 浅色重设计独立设计演示

> **2027-01-01 修订说明**：系统原名代号「澄光研判」按用户要求统一更名为 **SecNews工作台**（现行名称见 PRD §5.4 与本文件正文）；用户同日开启 Safari「允许远程自动化」，原生 Safari `27.3.1` WebDriver 验收已全部通过（§8、§11）。第 10 节保留 2026-12-31 首轮独立复核的历史结论，新增 §11 记录本次增量复测。

> **日期**：2026-12-31
> **批次**：前端浅色唯一主题设计演示（不改生产路由/组件、不接后端、不替换现有壳）
> **主设计技能**：`redesign-existing-projects`（依 `frontend/src/AGENTS.md` 既有改造唯一主技能规则选择）；辅助 `ui-ux-pro-max`（可访问性、触控目标、动效与性能准则）。
> **唯一权威 PRD 变更位置**：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §5.4（实现前先写入，含先定义的验收线）。

## 1. 用户 8 条要求 → PRD §5.4 契约对照

| # | 用户要求 | 落地位置 | 验证方式与实测结论 |
|---|---|---|---|
| 1 | 主流趋势设计体系、完整 Token 化 | `design-system/tokens.css`（仅 `:root`）+ `tokens.ts` 元数据 | 115 个唯一 CSS 自定义变量；色彩/字阶/间距/圆角/阴影/动效/Z 轴/断点分层；21 个色彩元数据项与 CSS 变量逐一相等（守卫断言） |
| 2 | 浅色唯一默认、零暗色代码/变量/适配逻辑、WCAG 2.1 | 演示包 `frontend/design-demo/` 全量源码（`tests/` 内的断言字符串除外） | 源码守卫断言无 `data-theme`、无主题媒体查询、无主题切换器；非 Token CSS 零 hex/rgb 色值；11 组对比度文本 ≥4.5、边界 ≥3.0；浏览器五页计算样式审计 0 违规 |
| 3 | 优先交付可运行、可实时 HMR 预览的完整 demo | `npm run design:demo` → `http://127.0.0.1:8906` | 独立 Vite `server.hmr` 默认开启；实测改 `tokens.css` 的 `--accent` 后浏览器计算值 **91.9ms** 内变化，页面加载标记不变（未整页刷新），测试后文件 SHA-256 字节级恢复 |
| 4 | 全链路一致、60fps、360/768/1200 响应式、反馈 <100ms | 全局 `button` 归一化、CSS 变量间距/圆角、GPU `transform`/`opacity` 动效、响应式断点 | 隔离串行基准：四引擎 GPU 近似帧率 60.0–60.1fps、>25ms 慢帧占比 0%；点击到下一绘制帧最大 18.0–27.0ms；360/768/1200 横向溢出断言 ≤1px、按钮类目标高度 ≥43.5px |
| 5 | 只交演示、不做生产落地与后端对接、静态模拟数据 | `services/mockDataSource.ts` + `DataSourceContext` | 源码剥离注释后无 `fetch(`、无浏览器存储读写；浏览器监听确认全程零 `/api/` 请求；固定标注「设计演示 · 示例数据 · 未连接后端」 |
| 6 | 覆盖全仓库功能模块与后端能力、组件 API 兼容 | `contracts.ts`、`routeManifest.ts`、26 页路由映射 | 26 业务页面 URL + 23 具名重定向与生产 53 个 `<Route>` 声明对齐；复用生产 DTO 纯类型与 `allowed_actions`；组件 props 受控并透传原生属性 |
| 7 | 分层解耦、注释、CSS Variables / CSS-in-JS | `design-system/` → `components/`（ui/charts/patterns）→ `layouts/` → `pages/` → `services/` → `mocks/` | 色值只定义于 `tokens.css`；TS 非测试 37 文件与工程全量 tsc 0 错误；模块职责注释与组件接口 JSDoc 齐备 |
| 8 | Chrome、Firefox、Safari 最新版兼容验证 | Playwright 独立配置四项目 + 原生 Safari 环境边界披露 | 品牌 Chrome `158.0.8127.110`（含 headed）、Chromium `151.0.7922.34`、Firefox `153.0`、WebKit `26.5` 全部 24/24 通过；原生 Safari App `27.3.1` 已开启远程自动化并经 WebDriver 实测 9/9 检查项全通过（详见 §8、§11） |

## 2. 范围、生产隔离与文件预算核验

- **未改生产运行代码**：本批未改 `frontend/src/` 与 `backend/` 任何源码。对 `frontend/package.json` 的修改**仅为在 `scripts` 中新增 5 个演示脚本**（`design:demo`、`design:demo:build`、`design:demo:typecheck`、`design:demo:guards`、`design:demo:e2e`），既有 `dev`、`dev:demo`、`build` 与 `dependencies`/`devDependencies` 一行未改（`git diff frontend/package.json` 可证）。
- **隔离启动方式**：旧 `dev:demo` 名不副实（它实际启动 8898 生产代理服务），新脚本统一命名为 `design:demo*`。`vite.design-demo.config.ts` 不 import 生产 `vite.config.ts`、不读写 `backend/data/api_token`、不配置 `/api` proxy，`strictPort: true` 锁定 `8906`；`dist-design-demo/` 已加入 `.gitignore` 且构建输出与生产 `frontend/dist/` 分离。
- **为何不放进 `src/`**：`src/AGENTS.md` 的适用域限定为 `frontend/src/`（硬规则 0 要求 232px 暗色侧栏、暖纸 lime 与「禁止 mock 顶替 `/api/*`」，且主规则禁 mock）。放在 `src/` 还会触发 `tsconfig.include`、vitest 覆盖率阈值稀释、`asyncStateAllowlist.test.ts` 扫描与 NAV4 壳守卫冲突。放在 `frontend/design-demo/` 后，两批约束各自合规。
- **文件预算实测闭环（2026-12-31 单批快照）**：2026-12-31 批次开工同步上限为「最多改/新增 58 个文件」（2027-01-01 增量复核报告落盘后的最终工作区累计数见 §11.3 实测）。终态统计 `git status --porcelain --untracked-files=all`（剔除用户原有的未跟踪文件 `reviews/item43_review_2026-12-31.md`）正好 **58** 个：46 个 `frontend/design-demo/` 文件 + 4 个根级独立配置文件 + `.gitignore` + `package.json` + PRD + `DEV_LOG.md` + `DEV_LOG_INDEX.md` + 1 个拆分归档文件 + 1 份本审计 + 1 份独立复核报告 = 58。精确分组以命令复跑为准（复跑命令见 §7）。

## 3. 设计方向与技能工具建议冲突的裁决

`ui-ux-pro-max` 的 `--design-system` 自动检索对本查询返回了「FAQ/Documentation Landing」结构、「Cyberpunk UI」（其数据明确标注 Light ✗、Dark only）、粉紫强调色与 Lora/Raleway 字体。该建议同时违背用户「浅色唯一主题」与产品「安全研判可信度工作台」定位，因此**只采纳该技能的规则层资产**（正文对比 ≥4.5:1、非文本边界 ≥3:1、触控目标 ≥44px、间距 ≥8px、动效尊重减动效、GPU transform/opacity、useDeferredValue 搜索防抖），**明确否决 Cyberpunk 视觉与深色模式**。

最终方向：系统名 **SecNews工作台**，视觉风格为「Editorial Signal」：
- **色彩**：偏杉灰矿物底 `#F3F6F3` + 白色纸面 `#FFFFFF` + 深杉绿唯一强调 `#176B56`（白底对比 6.41:1，饱和度低于 70%）；状态色只承载语义，全部配文字标签与浅底配对。
- **字体**：`New York` / `Songti SC` 衬线仅用于品牌字标与核心大标题点睛；正文与控件用系统无衬线（SF/PingFang 优先）；数值与标识用等宽字体与 `tabular-nums`。最小正文元信息 12px，移动端输入框 16px 防止 iOS 聚焦缩放。
- **语义层级**：以「事实证据 / AI 推断 / 人工裁决」三种标签对应 EvidenceLayerBadge，贯穿简报、证据卡、判断卡、深读与标本页。

## 4. 与仓库现行规则的冲突、兼容与已知口径差异

1. **NAV4 四菜单与心跳指标保留**：一级入口仍为 `/`（资讯雷达）、`/work`（工作台）、`/knowledge`（知识库）、`/settings`（设置），未新增第 5 个一级入口。`/__design` 标本页与「全部模块目录」弹层作为工具入口存在。侧栏底部保留心跳 5 项（管道状态/源在线/今日收录/管线漏斗/队列），且「今日收录」标签节点的相邻兄弟值节点为 `214`（E2E 断言通过）。
2. **生产主题现状未改**：PRD §2.1 与 §6.2 记录的生产 3 主题（light / dark / paper）继续如实有效，本次仅对 §5.4 演示包声明浅色唯一。
3. **Feature Gate 实况校准（未改根 AGENTS）**：只读核查 `backend/config/feature_gates.toml` 当前 **9 键均为 `true`**，根 `AGENTS.md` 所述「默认关 1（mcp）」与 TOML 现状不一致；且 `mcp` 已被列为兼容键并入 core 路由，`MCP Server` 本体另由 `is_mcp_enabled()` 控制。演示按 9 个 gate 建模，并在设置页将「兼容键 mcp」与「MCP Server 服务开关」分开展示，同时提示「router 注册是启动期快照，修改路由开关需重启后端；调度任务按当前 gate 过滤」。超出本批范围的后端/AGENTS 口径问题仅登记，不顺手改动。
4. **spec 指针文本差异（仅登记）**：根 `AGENTS.md` 第 1 条仍写 `V0.8.5_PLAN.md` 为唯一权威 spec，而权威 PRD 文件头第 6 行将其列入取代名单。本批涉及 UI 视觉演示，未改该历史条款指针。

## 5. 路由、重定向与后端能力覆盖清单

实测解析 `frontend/src/routes/index.tsx`（引号与大括号深度感知扫描，排除被 JSX 属性内 `<X />` 截断的假匹配）：**53 个 `<Route>` 声明** = 2 个无路径布局 + `/action` 嵌套布局 + `<Route index>` 与其他声明，归一去重后为 **26 个业务页面 URL、23 个具名重定向与 1 个通配兜底**。演示 26 个页面与 23 个具名重定向 **100% 映射**。

与生产的唯二显式设计差异：
1. 未匹配的 `*`：生产 `<Navigate to="/" replace />` 静默回首页，演示渲染带返回路径、常见入口与搜索引导的友好 404 页，避免未知深链被误认为有效（PRD §5.4 已显式声明）。
2. 持久入口补齐：二级导航由生产 14 项扩展为 20 项（补齐 `/secnews/analytics`、`/quality`、`/action/overview`、`/action/console`、`/knowledge/pipeline`、`/knowledge/library` 等持久入口），另有非一级菜单的「全部模块目录」弹层；二级 chip 采用最长匹配，未命中子路径回退当前一级域首项，保证最多 1 个 `.is-current`（E2E 26 路由逐一验证一级 `aria-current` 恒为 1）。

### 5.1 26 个业务页面 URL 与生产组件 / API 映射

| 页面路径 | 演示路由标题 | 生产组件 | 未来对接 API 前缀 |
|---|---|---|---|
| `/` | 资讯雷达首页 | `SentinelHomePage` | `/api/hotspots / /api/digests / /api/intel / /api/sources/health / /api/metrics/today_intake` |
| `/work` | 今日工作台 | `WorkbenchPage` | `/api/v1/workflow/briefs / /api/v1/workbench/kpi / /api/v1/advice / /api/v1/workflow/slas / /api/v1/advice/{id}/flow` |
| `/action` | 今日行动队列 | `ActionQueueView` | `/api/v1/cases / /api/v1/advice / /api/proposals / /api/v1/actions` |
| `/action/overview` | 行动执行总览 | `ActionOverviewView` | `/api/v1/workflow/funnel / /api/v1/workflow/backlog / /api/v1/workflow/projection / /api/v1/run-receipts` |
| `/action/console` | 行动执行指挥台 | `ActionConsoleView` | `/api/v1/actions / /api/v1/runs / /api/v1/artifacts / /api/v1/run-receipts` |
| `/cases/:caseId` | 案件研判详情 | `CaseDetailPage` | `/api/v1/cases/{id}/aggregate / /api/v1/judgments / /api/v1/actions / /api/v1/runs / /api/v1/artifacts` |
| `/knowledge/graph` | 实体关系图谱 | `SentinelGraphPage` | `/api/knowledge/graph / /api/security/graph / /api/knowledge/concepts` |
| `/history` | 采集与浏览历史 | `HistoryPage` | `/api/history/batches / /api/favorites` |
| `/settings` | 全局设置（九分区） | `SettingsPage` | `/api/settings / /api/llm/pool / /api/org-profiles / /api/agent-engine/status / /api/license / /api/sources / /api/ops/runs` |
| `/report` | 研判报告中心 | `ReportPage` | `/api/reports/daily/overview / /api/reports/weekly/overview / /api/reports/monthly/overview` |
| `/maint` | 维护与数据库诊断 | `MaintPage` | `/api/maintenance / /api/health` |
| `/knowledge` | 知识库总览 | `KnowledgeHomePage` | `/api/knowledge/hub-stats / /api/reviews/due / /api/v1/knowledge / /api/knowledge/concepts` |
| `/knowledge/imported` | 收藏与导入夹 | `KnowledgeFavoritesView` | `/api/knowledge/imported / /api/favorites` |
| `/knowledge/v1` | V1 知识与复用目录 | `KnowledgeV1Page` | `/api/v1/knowledge / /api/v1/knowledge/reuse-receipts` |
| `/knowledge/deep-read/:id` | 知识双栏深读 | `DeepReadMode` | `/api/knowledge/items/{id} / /api/knowledge/chunks / /api/deep-read` |
| `/knowledge/pipeline` | 知识加工流水线 | `KnowledgePipeline` | `/api/knowledge/tasks / /api/cubox / /api/knowledge/health / /api/content` |
| `/knowledge/library` | 资料编目室 | `KnowledgeLibraryPage` | `/api/knowledge/items / /api/knowledge/topics` |
| `/knowledge/review` | SM-2 间隔复习 | `ReviewMode` | `/api/reviews/due / /api/reviews/{id}/grade / /api/reviews/forecast` |
| `/deep/:type/:id` | 跨实体 AI 判读深读 | `DeepReadPage` | `/api/deep-read/{type}/{id} / /api/deep-read/recent` |
| `/quality` | 质量校对室 | `QualityDashboardPage` | `/api/quality/summary / /api/info-filter/rules / /api/quality/rejection-log` |
| `/action/events` | 通稿与事件审核 | `EventsReviewPage` | `/api/event-technique/event-types / /api/event-technique/candidates / /api/event-technique/{id}/batch-approve` |
| `/secnews/pipeline` | 采集与 KL 管道 | `SecNewsPipeline` | `/api/kl/pipeline/stats / /api/kl/quarantine/list / /api/kl/liveness/sweep / /api/secnews/pipeline` |
| `/secnews/analytics` | 安全态势分析 | `SecNewsAnalytics` | `/api/cve/heatmap / /api/cve/attack-mapping / /api/compliance/matrix` |
| `/secnews/observability` | 系统观测 | `SecNewsObservability` | `/api/observability/thresholds / /api/observability/channels / /api/observability/audit / /api/alerts/v2` |
| `/tags` | 标签与实体抽取 | `TagsPage` | `/api/tags / /api/extract` |
| `/search` | 统一检索 | `UnifiedSearchPage` | `/api/search / /api/knowledge/federation` |

### 5.2 23 个具名重定向逐条对照

| 源路径模式 | 目标 / 动态规则 | 参数策略 |
|---|---|---|
| `/sentinel/settings` | `/settings?cat=general` | 不追加原 query |
| `/judge` | `/` | 透传原 query（目标已有键不覆盖） |
| `/cases` | `/action` | 透传原 query（目标已有键不覆盖） |
| `/judge/graph` | `/knowledge/graph` | 不追加原 query |
| `/garden` | `/action` | 透传原 query（目标已有键不覆盖） |
| `/workbench` | `/` | 透传原 query（目标已有键不覆盖） |
| `/intel` | `/` | 透传原 query（目标已有键不覆盖） |
| `/category/:cat` | `/`（忽略 `:cat` 与 query，同生产 `CategoryRedirect`） | 固定跳 `/` |
| `/todos` | `/action` | 透传原 query（目标已有键不覆盖） |
| `/knowledge/:legacyStep` | `/knowledge/import` → `/knowledge/pipeline?step=import`；process/compile/compound 同理；其他单段值 → `/knowledge` | 按生产规则生成 `?step=` |
| `/knowledge/canvas` | `/knowledge/graph` | 透传原 query（目标已有键不覆盖） |
| `/knowledge/heatmap` | `/knowledge` | 不追加原 query |
| `/knowledge/khub` | `/knowledge` | 不追加原 query |
| `/reviews` | `/knowledge/review` | 透传原 query（目标已有键不覆盖） |
| `/reader/:id` | `/reader/:id` → `/knowledge/deep-read/:id` | 透传 `:id`，不追加原 query（同生产） |
| `/quality/rejection` | `/settings?cat=ops` | 不追加原 query |
| `/secnews` | `/` | 不追加原 query |
| `/secnews/feed` | `/` | 不追加原 query |
| `/secnews/knowledge` | `/knowledge` | 透传原 query（目标已有键不覆盖） |
| `/secnews/analyze` | `/action` | 透传原 query（目标已有键不覆盖） |
| `/secnews/image` | `/settings?cat=models` | 不追加原 query |
| `/secnews/settings` | `/settings?cat=collection` | 不追加原 query |
| `/extract` | `/tags` | 透传原 query（目标已有键不覆盖） |

**未复活已删除/退役能力**：演示中不出现 CodeGarden / skills / secrets / sync、dsh、CRM、`/api/commands` CommandBar、`/api/agents/*`、tech_stack、标讯等 410 退役入口；`/api/org-profiles`、`/api/content` 等核心后端能力作为画像/创作卡收在对应设置或知识流水线分区内。

## 6. 后端契约与未来无缝对接架构

| 层 | 设计 | 后端兼容点 |
|---|---|---|
| 纯类型契约 | `services/contracts.ts` 以 `import type` 复用生产类型并直接 re-export | `HotspotItem` / `KnowledgeItem` 来自 `src/types/index.ts`；`Case` / `Judgment` 来自 `src/domain/v1_0.ts`；响应必填态 `Action` / `Run` / `Artifact` 与 `CaseAggregate` 来自 `src/api/v1.ts`；`AdviceDraft` / `FlowState` 来自 `src/api/advice.ts`；`SlaRow` / `WorkflowBrief` / `WorkflowFunnel` 来自 `src/api/workflow.ts`。类型导入在编译后全部擦除，运行时零耦合生产模块 |
| 页面数据入口 | 页面只经 `useDataSource(): WorkbenchDataSource` 访问数据，不直接 `fetch` 或修改全局业务表 | `WorkbenchDataSource` 方法按 `HotspotListEnvelope`、`ListEnvelope<T>`、`CaseAggregate`、`AdviceListResponse` 信封建模；未来提供 `HttpWorkbenchDataSource`（内部复用生产 `src/lib/api.ts` 的 `apiFetch` / `getJSON` / `postJSON`）替换 `DataSourceProvider` 的实例即可，页面组件零改动 |
| 权限与人工闸 | 实体动作按钮读取 `allowed_actions`；`MockWorkbenchDataSource` 服务端边界模拟器也二次校验 | 与生产后端 `allowed_actions` 动态裁剪一致；情报确认接口强制 `gate_status === 'allowed'`，返回机器可读码 `INTEL_GATE_NOT_ALLOWED` |
| 鉴权与 SSE（未来生产批） | 本演示不接后端；生产方案保留相对路径 `/api` 与 Vite 代理注入 `X-Hotspot-Token` 约定 | 不在演示前端代码里保存任何 token；SSE 重连、`EventSource('/api/events')` 可在生产适配器实现 |
| 文件与导出 | 演示中的下载使用浏览器 Blob 真实生成 CSV / Markdown / JSON；书签导入在浏览器 File API 本地解析语法 | 明确文案：演示本地只生成 CSV/Markdown，不伪造 xlsx；书签预检只报「解析链接数」，服务端 URL 去重明确标「未执行」 |

**诚实与反伪造闭环**：
- 正常 / 加载骨架 / 空态 / 错误（HTTP 503 样式 + 重试反馈）/ 降级（原因 + 影响说明 + 恢复按钮）五场景由壳顶栏全局切换，`ScenarioBoundary` 隔离，错误绝不伪装为空列表。
- 简报 `summary_mode` 使用真实枚举 `llm / llm_failed / llm_unavailable / no_input / null`；K3 学习回路显式演示 `null`（未评估）、`0`（已采集零采用）与 `>0` 三态。
- 未连接执行器时，`transitionRun('start')` 返回 `EXECUTOR_UNCONNECTED` 且不改变 Run 为成功；六步流推进到 `run` 步骤时返回 `advanced=false`，`run_id` 恒为 `null` 且该步不标 `done`（守卫测试验证）。
- URL 导入只把未抓取链接挂载到本地列表并标 `url_check_status='pending'`；Artifact「核验/验收」提示未读取或重算 workspace 文件；Provider 表单只收**环境变量名**（正则 `^[A-Z][A-Z0-9_]{2,}$`），拒收密钥明文。

## 7. 验证与性能实测结果（最终代码版本）

| 验证项 | 命令 / 方法 | 实测结果 |
|---|---|---|
| 演示类型检查 | `cd frontend && npx tsc -p tsconfig.design-demo.json --noEmit` | exit 0，0 error（含 demo 源码与测试） |
| 静态守卫 | `npm run design:demo:guards` | **15 passed / 0 failed**（含系统名单一源与旧代号零残留守卫） |
| 分包构建 | `npm run design:demo:build` | exit 0，616ms（80 modules，12 个 JS chunk + 1 个 CSS），零 chunk 警告；CSS 116.42 kB（gzip 18.05 kB）；最大 JS `index-DAtxOxN8.js` 为 **346,068 B = 346.068 kB**，Vite 输出 `346.07 kB │ gzip: 113.51 kB`（固定产物实测） |
| 跨浏览器自动化（WebKit 等四引擎） | `npx playwright test`（使用 `playwright.design-demo.config.ts`，4 项目共 24 用例） | **24 passed / 0 failed**（flaky=0，skipped=0），本轮 `24 passed (49.8s)`，`duration=49777.426ms`（快照来源 `frontend/test-results/design-demo-report.json`；单次耗时随系统负载浮动） |
| 生产隔离回归 | `npx tsc --noEmit` + `npx vitest run` NAV4 与 AppShell 测试 | `tsc` 0 错误；**2 文件 / 106 passed**；`git diff -- frontend/src backend` 为空 |
| 门禁与一致性 | `python3 scripts/generate_agent_docs.py --check`、`python3 scripts/harness_analyze.py --check` | 前者 `OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`；后者 `errors: 0`（5 个 baseline 豁免 warning 为既有状态） |
| 文件预算复跑 | `git status --porcelain --untracked-files=all` 过滤本批路径 | 12-31 单批收尾快照为 **58** 个；2027-01-01 更名与 Safari 增量后的最终工作区累计数见 §11.3 实测 |

### 7.1 浏览器版本矩阵

| Playwright 项目 | 浏览器版本 | UA / 说明 | 测试结果 |
|---|---|---|---|
| `chrome` | Google Chrome `158.0.8127.110` | `HeadlessChrome/158.0.0.0 Safari/537.36`（另做 `headless: false` 有界面 4 路由复核，均 0 溢出且 React 标题更新正确） | 6/6 通过（含在 24 项内） |
| `chromium` | Chromium `151.0.7922.34` | `Chrome/151.0.7922.34 Safari/537.36` | 6/6 通过 |
| `firefox` | Firefox `153.0` | `rv:153.0 ... Firefox/153.0` | 6/6 通过 |
| `webkit` | Playwright WebKit `26.5` | `Version/26.5 Safari/605.1.15`（Safari 同源渲染引擎） | 6/6 通过 |

### 7.2 HMR、60fps 与 <100ms 反馈（串行独占实测）

| 引擎 | 点击到下一绘制帧中位数 / 最大值 | 全部 <100ms | GPU 动画帧间隔中位数 | 近似 FPS | >25ms 慢帧占比 |
|---|---|---|---|---|---|
| Chrome 158 | 16.65ms / **18.1ms** | 是（20/20） | 16.7ms | 60.0 | 0% |
| Chromium 151 | 16.7ms / **19.2ms** | 是（20/20） | 16.7ms | 60.0 | 0% |
| Firefox 153 | 17.0ms / **18.0ms** | 是（20/20） | 16.66ms | 60.0 | 0% |
| WebKit 26.5 | 17.0ms / **27.0ms** | 是（20/20） | 17.0ms | 60.1 | 0% |

注：React 18 对连续离散事件做批处理，`element.click()` 同一同步调用栈末尾立刻读 DOM 属性可能尚未刷新（本批测试改为 `requestAnimationFrame` 测量真实绘制前状态更新，4 引擎用户感知绘制延迟均 18–27ms，远低于 100ms）。HMR 在 `tokens.css` 探针修改后 **91.9ms** 内反映到 `getComputedStyle`，页面加载标记保持不变，`tokens.css` SHA-256 恢复一致。

## 8. 原生 Safari（27.3.1）自动化验收 — 已闭合（含脚本稳定性复测）

- **环境与版本实测**：用户已开启 Safari「允许远程自动化」。`safaridriver` 会话 `capabilities` 返回 `browserName="Safari"`、`browserVersion="27.3.1"`、`platformName="macOS"`，UA 为 `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.3.1 Safari/605.1.15`（非 Playwright WebKit 26.5）。
- **可复跑命令**（演示服务在 `8906` 运行且 Safari 已开启远程自动化时运行）：

  ```bash
  python3 scripts/check_design_demo_safari.py
  ```

  脚本只用 Python 标准库驱动 W3C WebDriver，自动拉起并清理独立 `safaridriver` 进程与自身会话；默认输出目录为 `Path(tempfile.gettempdir()) / "hotspot-safari-native"`（macOS 下解析为 `$TMPDIR` 下目录，**本轮实际绝对目录** `/private/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native/`），每次运行生成**带时间戳且不覆盖历史轮次**的 `safari-native-results-<YYYYMMDD-HHMMSS>.json`，并同步写 `safari-native-latest.json`。全部通过退出码 `0`，任一失败退出码 `1`。

### 8.1 固定引用快照（来自单个具体运行文件，不随后续复跑覆盖而变化）

- **引用文件**：`/private/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native/safari-native-results-20270101-081542.json`
- **`generatedAt`**：`2027-01-01T08:15:42+0800`；整体结果 **`checksPassed=9/9`，`allPassed=true`**。性能项均为该次运行快照值，后续复跑数值会波动，以各自新生成的时间戳文件为准。

| 检查组 | 该引用文件的实测值 | 断言标准 | 结论 |
|---|---|---|---|
| `session_identity` | `browserVersion=27.3.1`、UA 含 `Version/27.3.1 Safari`、首页 React 渲染后 `document.title` = `资讯雷达 · SecNews工作台` | 原生 Safari 身份一致、品牌名正确 | 成立 |
| `home_light_brand_heartbeat` | 品牌 `SecNews工作台`、一级菜单 4、`colorScheme=light`、心跳 5 项标签与相邻值 `214` 匹配、`oldBrandInDom=false`；原生 Retina 截图保存 | 与品牌、主题、导航契约一致 | 成立 |
| `native_safari_click_latency_and_scenarios` | 20 次交替切换样本：`domMedianMs=2ms`、`domMaxMs=3ms`、`allDomUnder100ms=true`；点击到下一帧 `paintMedianMs=17ms`、`paintP95Ms=17ms`；4 种异常/降级场景全部切换并恢复 | DOM 提交反馈全部 <100ms 且绘制帧中位数 <100ms | 成立 |
| `native_w3c_keyboard_focus_trap_and_return` | W3C 原生 Tab 14 次（0 逃逸）、打开弹窗点击尝试次数 `clickAttemptsUsed=1`、Escape 后 `afterEscape={tag:"BUTTON", text:"导入 URL", overflow:""}` | 焦点不逃逸且精确归还 `BUTTON`「导入 URL」 | 成立 |
| `all_26_business_pages` | `pagesVerified=26`、`failures=[]` | 26 页全部 h1 可见、一级高亮 1、二级 ≤1、溢出 ≤1px、无旧名 | 成立 |
| `all_23_redirects_and_404` | `namedRedirectsVerified=23`、`legacyStepsVerified=5`、`wildcard404=true` | 23 重定向与 legacy/404 全中 | 成立 |
| `responsive_windows_and_design_tabs` | 9 组样本全部通过、`minObservedInnerWidth=360`px、`designTabCount=8` | 1200/768/360 断点无横向溢出、菜单显隐正确、标本 8 tabs | 成立 |
| `native_wcag_computed_contrast` | 5 页共 `sampledTextNodesAcross5Pages=550` 个可见文本节点、`violations=0` | WCAG 对比度违规 = 0 | 成立 |
| `native_60fps_and_under_100ms` | `clickMedianMs=17ms`、`clickMaxMs=31ms`、`allClicksUnder100ms=true`、`frameMedianMs=17ms`、`approxFps=58.4`、`slowFrameOver25Ratio=2.67%` | 点击 <100ms、帧间隔中位接近 16.7ms（≤20.5ms）、均值近似 FPS ≥50（60fps 目标，如实记录均值与慢帧） | 成立 |

**性能指标口径说明**：「点击到 DOM 属性提交延迟」（`MutationObserver` 测 `aria-selected` 变更）衡量应用反馈本身，不受合成器帧调度影响；「点击到下一绘制帧」与 rAF 动画帧率受窗口合成器调度和系统瞬时负载影响。60fps 目标按帧间隔中位数接近 16.7ms 与 FPS 均值如实记录，不隐藏本轮慢帧占比。

### 8.2 脚本稳定性缺陷定位与修复（针对首轮增量 reviewer 的不成立项 #9）

首轮独立 reviewer 连跑 3 次发现 2 次失败（首帧 rAF 延迟 4,067ms、单次原子点击未打开弹窗超时）。我们定位并修正了以下**脚本自身的确定性缺陷**，而非用放宽阈值掩盖：

1. **macOS 窗口「首次点击仅激活窗口」（click-through）**：原生 Safari 窗口未处于前台 key 状态时，WebDriver 第一次点击会被系统用于激活窗口而不派发按钮事件。修复：会话启动及每次点击前通过 W3C `POST /window` 切换到会话窗口句柄；点击封装改为 `click_until` **按目标状态达成判定**（最多 3 次尝试，每次等待条件超时 4s），只有窗口未开/条件未达时才重发点击，并把实际尝试次数 `clickAttemptsUsed` 记入结果。
2. **预热点击造成「空操作测量」假超时**：初版预热先把 `待读队列` 点成选中态，循环第一次又点同一已选中 Tab，React 不更新 DOM，MutationObserver 等到 500ms 兜底返回 501ms。修复：预热改点**相反 Tab**，保证循环内每次点击都真实切换选中态；样本改为 20 次交替点击，断言 `domMaxMs < 100`。
3. **单轮覆盖同一 JSON 与路径误写**：原脚本每次覆写 `safari-native-results.json` 且文档把 `$TMPDIR` 写成字面 `/tmp`，导致后一轮覆盖前一轮被引用数值。修复：每次生成带时间戳的独立 JSON 并打印绝对路径（上方引用固定快照文件），文档明确写 `tempfile.gettempdir()` 及实际绝对路径。
4. **连接探测单次即败的诱因**：一次探测报 `Remote end closed connection` 的原因是主流程刚编辑 `vite.design-demo.config.ts` 注释触发 Vite 自动重启（`vite` 日志证实）。修复：脚本健康检查改为在 5 秒窗口内最多 6 次重试并校验 HTML 含 `id="root"`，持续失败才退出 1。

**稳定性连跑验证**：修复后在相同机器上**连续运行 5 次**，结果为 **5/5 次 exit 0、5/5 次 `9/9` 全过**。5 轮实测范围：`approxFps` 在 **58.4–60** 之间，`native_60fps` 点击最大延迟在 **25–34ms** 之间（均 <100ms），DOM 提交反馈最大延迟在 **3–4ms** 之间（均 <100ms）。5 轮对应 JSON 路径记录于 `/tmp/safari-5x-stability.json`。

## 9. 后续生产落地边界（明确不在本批交付内）

1. 本批仅交付独立预览工程与 PRD §5.4 契约，未替换生产 `AppShell`、`routes/index.tsx` 或主题上下文。
2. 若要生产落地，建议单独立项拆批：先 `HttpWorkbenchDataSource` 对齐 `/api` 并补真实契约测试，再按四个一级菜单分批替换壳与页面，每批同步更新 `frontend/src/AGENTS.md` 的壳裁决与守卫测试，并把本演示中超长的页面聚合文件（如 `SettingsPages`、`DesignSystemPage`）拆成子面板目录以符合生产组件文件规模纪律。


## 10. 首轮独立只读复核结论（2026-12-31 历史快照，原生 Safari 项已于 2027-01-01 闭合，见 §8 与 §11）

- **复核报告落盘位置**：`reviews/B-UI-REDESIGN-DEMO-2026-12-31.md`（reviewer 只读原样输出，由主流程逐字节保存）。
- **分项结论**：13 项中 **12 项「成立」、0 项「不成立」、1 项「无法判定」**（唯一无法判定项为原生 Safari App 27.3.1 自动化，原因是系统未开启「允许远程自动化」，与 Playwright WebKit 26.5 引擎 6/6 通过严格分开陈述）。
- **reviewer 独立复跑关键实测**：生产基线 `tsc` 通过、`2 files / 106 tests passed`；演示 `tsc` exit 0；守卫 `14 passed`；构建 `493ms` 无 chunk 警告；Playwright **24 passed / 0 failed（38.4s）**。
- **独立对比度复算**：非禁用常规文本最低 `--ink-muted` on `--surface-muted` = **4.87:1**（≥4.5），非文本表单边界 `--border-strong` on `--surface` = **3.69:1**（≥3.0）；`--ink-disabled`（3.67:1）属于 WCAG 豁免禁用态。
- **非阻断尾差吸收**：reviewer 复核时段内观测到 DEV_LOG 写 114 变量而实际为 115，主流程已在落盘审计时同步改为 **115**，与本文件第 1 节一致；reviewer 对文件预算预测为加审计与本报告后 **58/58**。

## 11. 2027-01-01 变更与复测记录（系统更名 SecNews工作台 + 原生 Safari 闭合）

### 11.1 本次变更内容

1. **品牌与系统名单一源**：新增 `frontend/design-demo/app/brand.ts`（`APP_BRAND = 'SecNews工作台'`、`DESIGN_SYSTEM_NAME`、`appPageTitle()`）。`DemoShell` 品牌位、顶部根面包屑、页脚与 `document.title` 均引用该模块；`index.html` 的 `<title>` 与 `description`、Token 注释、设计标本页标题/元数据同步更新。侧栏品牌文字字体改用 `var(--font-display)` 保证中英混排清晰。
2. **防回流守卫**：`guards.test.ts` 新增「系统名称统一为 SecNews工作台 且无旧名称残留」测试（断言 `APP_BRAND` 精确相等、`index.html` 品牌正确且全部非测试源码不含旧代号），守卫总数从 14 增至 **15**。
3. **Safari 焦点可访问性修复**：`components/ui/Overlays.tsx` 的焦点生命周期按 §8.1 所述增强（兼容 Safari 点击不聚焦按钮与 WebDriver 原子事件路径）。
4. **可复跑原生 Safari 工具**：新增 `scripts/check_design_demo_safari.py`（`check_*` 只读检查类别，纯标准库，`ruff check` 通过；不接 CI 门，按需手动运行）。
5. **权威文档同步**：PRD §5.4 标题与定位改为 `SecNews工作台`，补入系统命名单一源与原生 Safari 验收线；`DEV_LOG.md` 新增 `DEV-0618` 并按仓库规则拆分到保留 14 条。

### 11.2 主流程复跑结果（复跑命令与实测值）

| 命令 | 实测结果（固定快照口径） |
|---|---|
| `cd frontend && npm run design:demo:typecheck` | exit 0，0 error |
| `cd frontend && npm run design:demo:guards` | **15 passed / 0 failed**（1 个测试文件 `guards.test.ts`） |
| `cd frontend && npx playwright test --config playwright.design-demo.config.ts` | **24 passed / 0 failed**（本轮 `24 passed (49.8s)`，`duration=49777.426ms`；JSON 见 `frontend/test-results/design-demo-report.json`） |
| `python3 scripts/check_design_demo_safari.py` | **9/9 检查项通过，allPassed=true**（Safari `27.3.1`；固定快照文件 `safari-native-results-20270101-081542.json`，指标见 §8.1） |
| 同一脚本连续稳定性连跑 5 次 | **5/5 次 exit 0、5/5 次 9/9**（`approxFps` 58.4–60、DOM 反馈最大 4ms，详见 §8.2） |
| `cd frontend && npm run design:demo:build` | exit 0，616ms（80 modules，12 个 JS chunk），零 chunk 警告；最大 JS **346,068 B**（Vite `346.07 kB │ gzip: 113.51 kB`） |
| `/Users/duke/Documents/hotspot/.venv/bin/ruff check scripts/check_design_demo_safari.py` | `All checks passed!`（exit 0） |
| `git diff --name-only -- frontend/src backend` | 空输出（生产代码与后端仍未改动；用户原有未跟踪文件 `reviews/item43_review_2026-12-31.md` 未触碰） |

### 11.3 二次独立复核结论与本批文件集合终值

- **二次复核落盘位置**：`reviews/B-UI-REDESIGN-DEMO-2026-12-31.md` 文末附录 `<details>` 内原文（追加到既有文件，**不新建复核文件**；文件顶部已加阅读顺序提示区分 12-31 历史快照与最新结论）。
- **二次复核总结论**：**12 项「成立」、0 项「不成立」、0 项「无法判定」**。上一轮增量复核提出的 3 项「不成立」（Safari 脚本连跑 flaky、复跑覆盖 JSON 导致文档瞬时值与最新文件不一致及 `/tmp` 路径误写、最大 JS chunk `346.08` 舍入错误与耗时口径未标快照）均被独立判定根因闭合。
- **二次 reviewer 独立复跑证据**：
  - 连跑 3 次 `python3 scripts/check_design_demo_safari.py`：3 次均 **exit 0、9/9 通过**，`domMaxMs` 分别为 9 / 4 / 5ms，`clickAttemptsUsed` 均为 1，跑后 `safaridriver` 零残留进程；加上主流程此前 5 次连跑与 1 次引用快照轮，累计连续 9 轮全过（跨 reviewer 各自独立串行统计为主流程 5 连跑全过 + reviewer 3 连跑全过）。
  - 固定引用快照（`safari-native-results-20270101-081542.json`）在 reviewer 连跑 3 次及构建/Playwright 全量回归后 SHA-256 保持 **`6e4e29b8690475a05f46e4b15a426bea906ad75f37e2ee8fee5d487f39132e9c`** 完全未变，12 组程序化文本比对与 §8.1、§11.2、`DEV-0618` 一致。
  - Reviewer 独立复跑：`npm run design:demo:build` exit 0（540ms，`index-DAtxOxN8.js` 精确 **346,068 B = 346.068 kB**，Vite `346.07 kB │ gzip: 113.51 kB`）；Playwright **24 passed / 0 failed**（本轮 55.4s，`duration=55363.341ms`）；生产 `tsc` 与 106 基线测试全绿；`generate_meta.py --check`、`generate_agent_docs.py --check`、`ruff check` 均 exit 0。
- **本批文件集合终值（明确集合公式，排除外部并发干扰）**：
  - 定义 `P` = `git status --porcelain --untracked-files=all` 当前路径集合；`E` = 非本批外部路径集合（用户原有的 `reviews/item43_review_2026-12-31.md`，以及外部定时观察任务若有未提交输出的 `reviews/v0.11.0-observation/*`）。本批集合 `B = P \ E`。
  - 主流程写入本节并追加复核原文后的**当场实测**：`|P| = 62`，`|E ∩ P| = 1`（当前外部路径示例：reviews/item43_review_2026-12-31.md），故 **`|B| = 61`**。
  - 分组公式：`47（frontend/design-demo/，含新增 app/brand.ts）+ 4（根级独立配置）+ 5（已跟踪修改：.gitignore、package.json、PRD、DEV_LOG.md、DEV_LOG_INDEX.md）+ 2（DEV_LOG 拆分归档 archive-DEV-0603_DEV-0600.md 与 archive-DEV-0604_DEV-0604.md）+ 1（本审计文档）+ 1（scripts/check_design_demo_safari.py）+ 1（既有复核报告文件）= 61`。后续即使外部观察任务再写新未提交 JSON，`P` 与 `E` 同步增减，`|B|` 仍恒为 **61**。
- **外部并发说明**：本批未执行任何 `git commit` 或 `git push`；复核期间机器外部定时观察任务自行产生了 commit `42f5cb66`（将 `reviews/v0.11.0-observation/` 文件纳入跟踪），不属于本批操作，主流程未改动或回退它。`8906` 演示服务保持常驻运行供实时预览。

---

## 生产工作台追加批次（2027-01-01 owner 直接指令）

> **基线说明与合并留痕**：本节编写于分支 `anyeduke11/security-ai-workbench`（`1ca01278` + `a9210f9c`），当时基线不包含主库工作区未提交的设计演示批 §5.4 及本文件上方的设计演示审计正文。2027-01-01 该分支合入 `main` 后，主库 §5.4 与上方审计正文完整保留，本节作为独立追加节并存；两批边界互不覆盖，设计演示批仍按 §5.4 单独约束，本节仅记录生产工作台追加批次留痕。

- **授权口径**：owner 于 2027-01-01 直接指令「根据 PRD、PRD 对齐审计、UI 复核报告、DEV_LOG 与截图完成前后端开发」。本轮对生产工作台（`/work`、`/action` 建议队列及对应工作流/建议/SLA API）的前后端改动属于该指令授权的独立追加批次，**不是**设计演示包交付；原设计演示批 §5.4 仍只约束该设计演示批（`frontend/design-demo/`），本批不改 `frontend/design-demo/`、不替换生产壳与主题、不接演示 Mock 数据。
- **实际修改范围**：
  - **后端 API / 校验**：`POST /api/v1/workflow/briefs/generate`、`POST /api/v1/workflow/briefs/backfill`（严格 `YYYY-MM-DD` + 回填日期下界：合法格式但无法安全回推的窗口返回 400 `INVALID_PARAM` 且不落任何行；`days=1,end_date=0001-01-01` 与 `days=2,end_date=0001-01-02` 保持合法）；`POST /api/v1/advice/generate`、`POST /api/v1/advice/generate-batch`（`intel_ref`/`profile_ref`/`limit` 校验）；`GET /api/v1/advice`、`GET /api/v1/workflow/slas`（枚举过滤白名单）；不存在/未确认情报维持 404/409。
  - **前端错误态/加载态**：`/work` 的简报、行动建议、SLA、hotspots、context（今日情报/知识库/到期复习）、管道状态（`fetchPipeStrict`）分别维护 loading/error/retry，失败不伪装为空态、不显示假零计数（未知显示 `—`/加载占位）；`IntelPipelineCard` 加载占位 + 失败重试；`/action` 建议队列加载失败独占错误态 + 重试，不与「暂无建议」空态混显。
  - **深链与上下文**：`/work` 识别并同步 `?tab=action|actions`；「去行动」携带 `?advice_id=`，`/action` 在列表（含加载失败重试恢复后）定位并高亮目标建议，缺失时显式提示。
- **验收口径**：
  1. 上述接口非法入参均返回 400 `INVALID_PARAM` 且无脏行；合法边界路径 200。
  2. 前端每个失败分支显示后端错误信息与可点击重试，重试成功后错误清除、状态正确重置；加载/失败期间不出现「暂无建议 / 暂无资讯输入 / 0 项跟踪中 / 0% 完成 / 0 / 0 已确认 / 0 sources registered」等误导计数。
  3. `?tab=` 与 `?advice_id=` 深链往返可用。
- **验证与留痕**：自动化命令与实测数字见 `DEV_LOG.md` `DEV-0620`（复核修复）与 `DEV-0621`（合入 main 后全量基线、后端存量失败根治、设计演示包验证、浏览器矩阵与增强项）；同批 PRD 小节见 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §5.5。
- **合入后集成记录（2027-01-01）**：`anyeduke11/security-ai-workbench` 经 `--no-ff` 合入本地 `main`（`c11f372f`），主库未提交的 §5.4、本审计上方正文、DEV-0617/0618 与设计演示包已完整保留并随 `8dfde1f5` 落盘；合入后全量后端测试暴露的 37 failed + 4 errors 已定位并修复（thread-local SQLite 连接跨库失效 + `.venv` mcp 版本对齐 lock 1.30.0），最终全量后端 0 failed / 5568 passed / 5 skipped / 0 errors；设计演示包按 §5.4 独立验证通过（四引擎 Playwright 24/24），工作台浏览器矩阵与隔离 API 回归（Chromium / Firefox / WebKit × 桌面 / 移动 + api）225/225 断言通过。
