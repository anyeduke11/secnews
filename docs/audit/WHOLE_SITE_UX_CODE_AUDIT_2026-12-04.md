# 整站用户访问模拟与代码评审报告（2026-12-04）

> 证据纪律：本报告结论仅来自当前工作区源码、真实浏览器操作、HTTP/CLI 实测与测试输出；不以 PRD、历史审计或注释中的“已完成”作为事实。审计期间未修改业务代码、未提交、未执行破坏性写操作。仓库原有未提交改动保持原样。
>
> 基线：分支 `feat/v0.9.0-agent-native`，HEAD `1733976`；开始审计时 `git status --short` 已有 63 项改动。后端 `127.0.0.1:8000` 为既有进程，前端 `127.0.0.1:8898` 为既有 Vite 进程。

## 摘要

1. **主路径可用，导航与响应式基础扎实**：35 个页面/深链全部可加载，15 个旧路径重定向全部正确；工作台、知识库、设置、搜索、报告、管线等核心点击链路可用，390px 移动端六个主页面无横向溢出。
2. **“页面能打开”不等于“功能正确”**：确认清样深读因旧目录根持续 404；日报把 316 条真实数据截断为 200 条仍称“今日共收录”；复习队列存在源条目已删除的不可学习卡片；设置深链在同页导航时不更新。
3. **下一步不是继续堆功能，而是收敛数据语义与证据链**：优先修复 Wiki 根漂移、FTS5 间歇性损坏、统计口径与孤儿数据，再清理重复 IA/死代码，最后把 K1/K2/K3 变成可观测、可验收的产品指标。

## 1. 实测范围与方法

### 1.1 页面遍历

- 真实 Chromium 访问 35 个页面/深链，覆盖：首页、工作台、行动三子路由、通稿审核、知识库主页及八个子路由、图谱、资料库前厅、编目室、复习、标签、抽取、搜索、历史、报告、维护、校对室、SecNews 六视图、设置、AI 深读、清样深读、案件详情。
- 额外验证 15 个旧路径/未知路径重定向。
- 点击验证：首页筛选/时间窗/关键词/收藏撤销、工作台双 Tab、知识库四视图、设置九区段、统一搜索、标签预览、日报/周报/月报、管线介质筛选与刷新、维护刷新。
- 移动端：390×844 下访问 `/`、`/work`、`/knowledge`、`/settings`、`/action`、`/knowledge/graph`，并打开侧栏抽屉。

### 1.2 代码与自动化

- 前端：`npx tsc --noEmit` 通过；`npx vitest run` **114 文件 / 803 测试全部通过**。
- 后端定向回归：Wiki、维护、复习、健康相关 **49 测试通过**。
- 架构数字门：`python scripts/generate_meta.py --check` 通过（56 jobs / 19 collectors / 93 routers / 144 services / 73 core routers）。
- 运行态 OpenAPI：**369 paths / 427 operations**（GET 221、POST 154、PUT 20、DELETE 18、PATCH 14）。
- 源码规模：前端 `frontend/src` 364 个 TS/TSX、约 50,297 行；后端 901 个 Python、约 193,314 行（含测试）。

### 1.3 功能矩阵

| 区域 | 路由/操作 | 结果 | 备注 |
|---|---|---|---|
| 资讯雷达 | `/`、筛选、3D、关键词、收藏撤销 | 通过 | 搜索与列表刷新正常 |
| 工作台 | `/work` 双 Tab | 通过 | 本周行动展示 8 项 SLA |
| 行动 | `/action`、`/overview`、`/console`、`/events` | 通过 | 未执行立项/审批/驳回等写操作 |
| 知识库 | 四视图、import/process/compile/compound/imported/v1/heatmap | 通过 | 视图切换正常；部分旧子页信息架构重复 |
| 知识工具 | graph/khub/library/tags/extract/search | 通过 | 搜索与预览提取有真实响应 |
| 复习 | `/knowledge/review` | **部分失败** | 2 张到期卡均为“源条目已删除” |
| 报告 | 日报/周报/月报 | **部分失败** | 切换正常，但日报总数被 200 上限截断 |
| 设置 | 九区段逐一点击 | 通过 | 同页 `?cat=` 变化不同步 |
| 维护 | `/maint`、刷新 | **不稳定** | 作者 6 次 full integrity 中 1 次报 FTS5 损坏；独立复核另一轮 6 次中 5 次报错 |
| 清样深读 | `/reader/:id` | **失败** | 文件实际存在，API 仍读旧根返回 404 |
| SecNews | 六视图 | 通过 | 观测页有重复 key 控制台警告 |
| 兼容路由 | 15 条旧路径/未知路径 | 通过 | 均落到预期页面 |
| 移动端 | 六个主页面 + 抽屉 | 通过 | 无横向溢出 |

## 2. F1 批判性审查：问题、根因与影响

| # | 优先级 | 现象 | 根因 | 影响 | 证据 |
|---|---|---|---|---|---|
| F1-1 | P0 | 主库 FTS5 间歇性报损坏 | 全量 integrity 在运行库上偶发读到 `hotspots_fts` blob 错误；具体写入竞态/索引物理原因尚未定位 | 搜索与数据完整性可信度下降；不能用一次 `ok` 掩盖 | 作者连续 6 次探测中 1 次报错；独立复核另一轮 6 次中 5 次报错，错误均为 `fts5: corruption found reading blob ... from table "hotspots_fts"`，详见 `reviews/B-WHOLE-SITE-2026-12-04.md` |
| F1-2 | P1 | 清样深读持续 404 | `wiki_tools.KNOWLEDGE_DIR` 硬编码仓库根 `knowledge/`，未跟随 `llm-wiki-2.0/` 真源 | 所有清样阅读/批注入口不可用，MCP `wiki_read` 同受影响 | `backend/api/wiki_tools.py:26-30,83-88`；实测 `llm-wiki-2.0/items/00096d6e284f.md` 存在，但 `/api/wiki/read?path=items/00096d6e284f.md` 返回 404 |
| F1-3 | P1 | 日报“今日共收录 200”与实际 316 不符 | SQL 固定 `LIMIT 200`，随后用返回行数作为全量总数 | 报告统计、分类占比、阅读时长均低估，误导复盘 | `backend/services/daily_report_overview_service.py:61-75,280-287`；只读 SQL 实测当日 316 条，页面显示 200 |
| F1-4 | P1 | 复习卡不可学习 | `sm2_reviews` 未随源数据清理/失效，enrich 未命中时仍进入到期队列 | 用户被迫对空卡评分，污染 SM-2 学习数据 | `backend/services/review_enrich.py:73-97`；`/api/reviews/due?enrich=1` 与页面均显示 2 张孤儿卡 |
| F1-5 | P2 | 设置深链同页失效 | `activeSection` 仅在 `useState` 初始化时读取 `locationSearch`，后续 query 变化不同步 | 从其他页面跳转 `?cat=ai` 时可能仍停留在旧区段 | `frontend/src/components/settings/SettingsPage.tsx:42-49`；浏览器 `history.pushState('/settings?cat=ai')` 后 URL 改变但 active 仍为“总览” |
| F1-6 | P2 | 请求失败被显示成“无数据” | 多处 catch 后 `setBriefs([])` / `setCards([])`，未区分 empty 与 error | 工作台/知识库可能在接口故障时给出虚假的健康空态 | `frontend/src/components/sentinel/WorkbenchPage.tsx:53-61`；`frontend/src/components/knowledge/home/KnowledgeHomePage.tsx:60-65,74-84` |
| F1-7 | P2 | 观测页重复 React key | 列表 key 未包含唯一维度，运行时出现 `ossinsight:trend:37-202` 重复 | React 可能复用错误节点，后续更新出现串行/错位 | `/secnews/observability` 控制台警告：`Encountered two children with the same key` |
| F1-8 | P2 | 15/35 页面没有有效 `h1` | 旧工具页/详情页沿用 `h2`、 div 或空标题，路由重构未补语义 | 屏幕阅读器与 SEO 缺少页面主题，自动化可访问性检查难通过 | 浏览器遍历结果：`/action/overview`、四个知识子页、图谱、复习、历史、报告、analyze、analytics、observability、案件详情等 15 页 `h1` 为空 |
| F1-9 | P3 | 产品文案与现状漂移 | 标讯域已删除，报告仍写“资讯与标讯”；路由注释仍保留 NAV3 历史口径 | 用户对产品边界产生误解，维护者读注释误判现状 | `frontend/src/components/report/ReportPage.tsx:62`；`frontend/src/routes/index.tsx:31-36` |
| F1-10 | P3 | 未使用的高体量 Mock 工作台仍留在源码 | `PersonalAgentWorkbench` 仅自引用，内含 3 条硬编码情报/知识/行动 | 增加包体与认知负担，容易被误接为真实产品能力 | `frontend/src/components/sentinel/PersonalAgentWorkbench.tsx:48-154,297-627`；全仓搜索仅命中自身 |

## 3. 值得保留的优点

### 3.1 前端

- **唯一壳与四菜单口径清晰**：`shell/AppShell.tsx`、`shell/MenuNav.tsx`、`shell/menuOf.ts` 把一级导航、路径归属、二级导航分开；旧路径保留直达，移动端有抽屉与底部导航。
- **路由与代码分割合理**：`routes/index.tsx` 集中声明，`routes/lazy-imports.ts` 统一懒加载；主路径不会一次性加载全部工具页。
- **数据层已有统一基础**：`lib/api.ts` 统一错误信封与 `ApiError`；`hooks/useQuery.ts` 提供缓存、请求去重、SSE 失效与容量上限，比早期裸 `useEffect + fetch` 明显进步。
- **失败可视化有基础**：全局 `ErrorBoundary`、`AsyncState`、Toast Provider 已存在；维护页对监控失败采用 fail-loud，而非恒显“—”。
- **真实浏览器基础好**：桌面与 390px 移动端均无横向溢出，侧栏抽屉、主题切换、Tab、筛选、搜索等交互链路稳定。

### 3.2 后端

- **分层与注册边界明确**：API → service → repository/collectors 方向清晰；core/conditional/extension 三张路由表有防重叠断言，架构数字由 AST 自动反推。
- **LLM 单出口与出站边界集中**：`ai_hub` 统一 provider 路由、缓存、用量与失败语义；agent-engine 通过网关回灌 ai_hub，避免前端/业务直接绑定 provider SDK。
- **安全默认值偏保守**：服务默认回环绑定；非回环需显式放行；agent-engine 有 gate、token、工具白名单多重 fail-closed；命令黑名单与审计快照有独立边界。
- **可观测性不是补丁式 console.log**：TraceID、API duration、`api_events`、job_runs、SSE outbox、维护索引检查已形成基础闭环。
- **测试基础扎实**：本次前端 803 测试全绿、后端定向 49 测试全绿、架构门通过；说明主要重构具备回归保护。

## 4. F2 第一性原理：最小内核与可删除项

### 4.1 核心内核（只保留三条）

1. **可信信号**：资讯必须可追溯、去重、分类、评分，并能解释为什么被收录或拒绝。
2. **可执行行动**：从信号到案件、判断、行动、运行、产物，每一步都有人工回执与审计证据。
3. **可复用知识**：行动产物与情报能沉淀为 Wiki/知识卡，并通过复习与检索重新进入工作。

### 4.2 承重件 / 装饰件

- **不可删**：证据链表与状态机、人工审批/回执、ai_hub 单出口、Wiki 真源、feature gate、审计日志、备份/恢复能力。
- **可删或合并**：未使用的 Mock 工作台、重复的 SecNews/Sentinel 同义页面、旧注释中的历史导航口径、报告中的“标讯”残留、仅用于展示的内部实现印章（如 `/API/...`）。
- **假想约束**：为了兼容历史而永久保留所有旧页，不等于必须保留所有旧交互；应保留 URL 重定向，逐步删除重复实现。

### 4.3 若从零做，会改变什么

- 不会改变“本地优先 + 证据链 + 人工负责”的方向；会改变**入口数量**：一个信号 inbox、一个行动工作台、一个知识库、一个设置中心即可，SecNews 六视图应成为工作台内的视图，而不是另一套产品。
- 会把“统计”与“样本”分开：报告总数来自 count 查询，正文来自 top-N 样本，页面明确标注“统计全量 / 展示 Top 200”。

## 5. F3 消融与对照实验

| 机制 | 实验 | 实际结果 | 判定 |
|---|---|---|---|
| Wiki 根单一源 | 同一文件分别检查磁盘与 `/api/wiki/read` | 磁盘存在，API 404 | **有害**：旧根硬编码使读取链失效 |
| 报告总数 | 比较只读 SQL count 与日报 API/页面 | DB 316，页面 200 | **有害**：样本上限被当成全量总数 |
| 复习 enrich | 查看到期卡与源表命中 | 2/2 源条目缺失，仍进入队列 | **有害**：空卡污染学习回路 |
| 设置 query 同步 | 同页 pushState 到 `?cat=ai` | URL 改变，active 仍“总览” | **缺陷**：状态未跟随唯一 URL 真源 |
| FTS full integrity | 作者与独立复核各连续 6 次只读探测 | 作者 1/6 报错；复核 5/6 报错，均含 `hotspots_fts` | **不稳定**：需定位写入竞态或索引损坏，不可宣称健康 |
| 导航兼容层 | 访问 15 个旧路径 | 15/15 正确重定向 | **必需**：保留 URL 兼容，但可删除背后的重复页面实现 |

## 6. F4 奥卡姆剃刀：复杂度与收敛方向

- **当前复杂度**：93 routers / 144 services / 369 API paths / 427 operations，对单人本地工作台而言偏高；前端同时存在 Sentinel 与 SecNews 两套同义视图，知识库有主页四视图 + 旧四领域 + 资料库前厅 + 编目室 + 图谱多个入口。
- **最小方案**：保留四个一级菜单；资讯域收敛为“收件箱 + 质量 + 管道”，工作域收敛为“今日 + 行动 + 报告”，知识域收敛为“图谱/列表 + 阅读 + 复习”，设置维持九区段。
- **保留理由**：API 数量高本身不是问题，证据链、审计、维护、MCP、执行边界需要这些能力；问题在于**同一用户结果有多个入口与多套状态**。
- **删除顺序**：先删未使用 Mock 与死导出，再合并同义页面，最后退役旧 URL 背后的重复实现（重定向永久保留）。

## 7. F5 SMART：把方向变成可验收需求

| 方向 | 当前问题 | 建议改写 |
|---|---|---|
| K1 知识转化率 | “提升知识转化”不可测 | 7 天内 confirmed intel → published knowledge 转化率 ≥ 目标值；每条产物必须带 `source_intel_id` 与 evidence_refs |
| K2 有回执的行动 | “行动闭环”容易只统计状态 | 自动执行 run 的 receipt 覆盖率 100%；queued > 24h 为 0；每条完成行动有人工回执或明确自动策略 |
| K3 可观测学习回路 | “持续学习”缺少质量约束 | 到期卡源命中率 100%；孤儿卡自动隔离；复习后 7/30 天复测命中率可查询 |
| 报告可信度 | “自动聚合报告”未区分统计与样本 | 总数来自全量 count；正文标注 Top-N；报告页显示数据截止时间、缺失源与截断说明 |
| 稳定性 | “系统良好”掩盖间歇错误 | FTS/integrity 连续 7 天 0 异常；任何 probe 失败在总览置红并保留 trace_id |

### 需求空白

- 数据删除/归档后，复习、SLA、知识引用的级联策略。
- 报告样本截断、信源失效、AI 降级时的用户可见说明。
- 同一 URL 多入口导航的 canonical 与状态同步规则。
- 写操作（审批、执行、删除、导入）的幂等、防重复点击与审计回执规范。

## 8. 分阶段设计与开发方向

### P0：先修数据可信度（0–2 天）

1. 复现并修复 FTS5 间歇性损坏：先保留现场，检查 `hotspots_fts` 外部内容表/触发器/并发写路径；在临时副本上做 REINDEX 验证，再安排维护窗修复。
2. 将 `wiki_tools` 的读取根切换到 `wiki_fs.paths.wiki_root()`，删除旧 `knowledge/` 硬编码；补“v2 文件存在 → API 可读”集成测试。
3. 复习队列增加源命中过滤与 orphan 状态：孤儿卡不进入学习队列，进入可清理/恢复列表。
4. 报告总数改为全量 count，正文明确 Top-N；删除“标讯”残留文案。

### P1：收敛状态与错误语义（1–2 周）

1. 设置页 activeSection 改为 URL 派生状态，或监听 `locationSearch` 同步；所有深层导航只认 query 真源。
2. 统一 empty/loading/error 三态，禁止 catch 后直接 `[]`；工作台与知识库增加局部重试和错误横幅。
3. 为 15 个无 h1 页面补页面级标题；修复观测页重复 key。
4. 建立“统计口径注册表”：今日收录、24h、周到月报、知识条目、复习到期分别定义时间窗、排除项、数据截止时间。

### P2：收敛 IA 与代码（3–6 周）

1. SecNews 六视图降为资讯/工作台内的视图组件，保留旧路由重定向；停止维护第二套同义交互。
2. 删除 `PersonalAgentWorkbench` 等未使用 Mock；清理死导出、历史注释与重复类型。
3. 前端数据访问继续统一到 `api/* + useQuery + SSE`，禁止新页面直接裸 fetch。
4. 后端按领域拆分 1,570 行 maintenance job、1,540 行 hotspot repo、1,272 行 ai_hub gateway；先补契约测试再拆，不为拆而拆。

### P3：产品化与发布门（持续）

- 将 K1/K2/K3 做成工作台顶部三个可点击指标，每个数字可下钻到证据列表。
- 为写操作建立统一 mutation 层：pending/success/error、幂等键、审计回执、失败重试。
- 发布门加入：真实浏览器关键路径、全量 integrity、Wiki 读写对账、孤儿数据检查、报告口径校验。
- 桌面化前先明确认证与本地权限模型；当前“回环 + 无认证”只适合单人本机，不能直接外网暴露。

## 9. 独立复核结论

独立只读复核文件：`reviews/B-WHOLE-SITE-2026-12-04.md`。reviewer 未读取本报告或既有审计结论，仅凭源码、只读 SQL、HTTP GET 与真实浏览器独立复现。

| 断言 | 结论 | 独立复核关键输出 |
|---|---|---|
| A1 Wiki 读取旧根导致真实文件 404 | 成立 | `llm-wiki-2.0/items/b970a61d68d6.md` 存在且大小 490 bytes；旧根无同名文件；GET `/api/wiki/read` 返回 HTTP 404 |
| A2 日报把全量统计截断为 200 | 成立 | 只读 COUNT=316；`/api/reports/daily/overview` 返回 `total=200`、`stats.events=200` |
| A3 到期复习卡全部为孤儿卡 | 成立 | `/api/reviews/due?enrich=1&limit=50` 返回 count=2，两条 title/excerpt 均为 null；浏览器显示“源条目已删除” |
| A4 设置同页深链不同步 | 成立 | 同文档 marker 保留，URL 变为 `?cat=ai`，但 active 仍为“总览” |
| A5 FTS5 间歇性 integrity 异常 | 成立 | 另一轮 6 次 GET 中 5 次主库 `1 issues`，错误含 `hotspots_fts` / `fts5: corruption`，1 次 ok |

复核结论：**A1–A5 全部成立，无无法判定项。** FTS5 两轮复现频率不同（1/6 与 5/6），进一步说明该问题不稳定，不能用单次健康检查放行。

## 10. 未证实项与边界

- 未执行审批、驳回、立项、Pi 执行、删除、导入、备份恢复等破坏性或高成本写操作；这些链路只验证了页面与接口可达性，不宣称端到端业务正确。
- 未跑完整后端 4,000+ 测试，只跑与本报告直接相关的 49 测试；未做安全渗透或供应链审计。
- FTS5 损坏已复现为间歇性，但物理根因未定位；未执行 VACUUM/REINDEX，避免改变用户数据。
- 外部 LLM provider 的实时质量、限流与成本未做压力测试；页面能生成不代表输出可靠。
- 移动端验证视口为 390×844，未覆盖全部低端 Android、iPad 与超宽屏。
