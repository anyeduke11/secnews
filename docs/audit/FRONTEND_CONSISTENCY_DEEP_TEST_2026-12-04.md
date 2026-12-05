# 前端深度测试与一致性审计报告（2026-12-04）

> 证据纪律：本报告只采用当前工作区源码、真实 Chromium 操作、HTTP/CLI 实测与测试输出；不把 PRD、历史审计或注释中的“已完成”当作事实。审计期间未修改业务代码、未提交、未执行破坏性写操作；仓库原有未提交改动保持原样。
>
> 基线：分支 `feat/v0.9.0-agent-native`，HEAD `1733976`。开始审计时工作树已有大量前端/资产改动；本报告将其作为待测现状，不归因于本次审计。
>
> 临时证据目录：`/tmp/hotspot-frontend-audit/`（含 `results.json` 与桌面/移动端截图）；测试日志：`/tmp/hotspot-frontend-{tsc,vitest,vitest-rerun,build,e2e}.log`。

## 摘要

1. **NAV4 壳与路由一致性通过**：36 条桌面页面路由、15 条旧链接/重定向、8 条移动端路由共 59 次巡检，均为 1 个 `.sn-shell`、1 个侧栏激活项、二级导航激活项 ≤1；桌面壳层实测 232px 侧栏 / 60px topbar，未发现页面级横向溢出。
2. **主路径可用，但“能打开”不等于“状态正确”**：工作台/知识库/设置 tab、搜索、筛选、主题四态、无效深链兜底均可用；但清样深读持续 404、深读注意力写入 500、设置同页 query 不同步、工作台第 4 步计数读取错误字段。
3. **一致性缺口集中在可访问性与设计系统收敛**：亮色移动底部导航激活态对比度 1.21:1；移动抽屉不支持 Esc/焦点约束；16/36 页面无有效 h1；触控目标尺寸不成体系；14 处字面非 token 圆角（10 文件）、240 处 `text-[10px]`（63 文件）绕过全局字号阶。
4. **测试基础扎实但仍有稳定性缺口**：`tsc`、build、19 条 E2E 通过；Vitest 首轮 802/803，聚焦 9/9，复跑 803/803。首轮失败为异步渲染竞态，测试本身需改为等待 mutation 按钮出现。

## 1. 实测范围与方法

### 1.1 自动化门禁

| 检查 | 命令 | 实际结果 |
|---|---|---|
| 类型检查 | `cd frontend && npx tsc --noEmit` | exit 0 |
| 生产构建 | `cd frontend && npx vite build --logLevel error` | exit 0；仅 Browserslist 数据 6 个月过期警告 |
| 单元/组件测试首轮 | `cd frontend && npx vitest run` | 114 文件，802 通过 / 1 失败 |
| 失败聚焦 | `cd frontend && npx vitest run src/components/v1/__tests__/c10_mutation_wiring.test.tsx` | 9/9 通过 |
| 全量复跑 | `cd frontend && npx vitest run` | 114 文件 / 803 测试全部通过 |
| 浏览器 E2E | `cd frontend && npx playwright test` | 19/19 通过 |
| 全路由巡检 | `node /tmp/hotspot-route-audit.mjs` | 59 条记录：36 桌面页面 + 15 重定向 + 8 移动页面 |

### 1.2 浏览器与交互覆盖

- 桌面视口 1440×1000，移动视口 390×844，Chromium。
- 逐路由检查：壳数量、侧栏/二级导航激活唯一性、页面溢出、h1、重复 ID、无名控件、小触控目标、console/pageerror/HTTP 4xx-5xx。
- 点击检查：主题 light → dark → paper → light；工作台双 tab；知识库四视图；设置九区段；首页搜索/筛选；统一搜索；无效深读；移动抽屉。
- 旧链接检查：`/workbench` `/intel` `/judge` `/cases` `/garden` `/todos` `/secnews` `/secnews/image` `/secnews/settings` `/quality/rejection` `/knowledge/canvas` `/sentinel/settings` `/reviews` `/judge/graph` 与未知路径。

## 2. F1 批判性审查：问题、根因与影响

| # | 优先级 | 现象 | 根因 | 影响 | 证据 |
|---|---|---|---|---|---|
| F1-1 | P1 | 亮色移动底部导航当前项几乎不可读 | `shell.css:354` 激活文字用 `--sn-accent`，亮色解析为 lime `#c5f04b`；背景为 22% lime 叠在卡纸 `#fdfcf8` | 当前一级入口对比度仅 1.21:1，远低于 AA 4.5:1 | Chromium computed style：文字 `rgb(197,240,75)`，有效背景约 `rgb(241,249,210)`；`frontend/src/shell/shell.css:354` |
| F1-2 | P1 | 移动抽屉不支持 Esc 关闭，也无焦点约束 | `MenuNav` 仅有路由变化关闭与 scrim 点击；无 keydown/focus trap/focus restore | 键盘用户难以退出抽屉，焦点可离开抽屉；不符合 V9 PRD §8.1 | 390px 实测：打开后 `transform:none`，按 Esc 仍 `open:true`；`frontend/src/shell/MenuNav.tsx:61-69,86-118`；`docs/SENTINEL_V9_产品设计PRD_实现版.md:328` |
| F1-3 | P1 | 清样深读 `/reader/:id` 持续 404 | `wiki_tools.KNOWLEDGE_DIR` 仍指向仓库根 `knowledge/`，真实文件在 `llm-wiki-2.0/items/` | 清样阅读/批注入口不可用，前端显示“清样取阅失败” | 磁盘 `llm-wiki-2.0/items/b970a61d68d6.md` 存在；`GET /api/wiki/read?path=items%2Fb970a61d68d6.md` HTTP 404；`backend/api/wiki_tools.py:26-30,83-88` |
| F1-4 | P1 | 深读注意力写入 500 且被前端静默吞掉 | `attention_events` 位于 main，FK 指向 main 空表 `knowledge_items`；真实条目在附加库 warm | 阅读埋点无法落库，学习回路与热力图数据失真；控制台持续 500 | 直测 POST `/api/attention/events` 返回 `FOREIGN KEY constraint failed`；main `knowledge_items` 0 行，warm 5047 行；`backend/repository/migrations/054_v1.7_chunks.sql:43-45`、`backend/services/attention_events_service.py:38-45`、`frontend/src/components/knowledge/DeepReadMode.tsx:60-64` |
| F1-5 | P2 | 观测页重复 React key | `RejectionReplay` key 仅 `item_id-checked_at`，真实数据存在重复 | React 可能复用错误节点，后续更新串行/错位 | `/secnews/observability` console：`Encountered two children with the same key, ossinsight:trend:37-...`；`frontend/src/components/secnews/observability/RejectionReplay.tsx:137` |
| F1-6 | P2 | 16/36 桌面页面无有效 h1 | 旧工具页/详情页沿用 h2、h3 或 div；部分页面完全无标题语义 | 屏幕阅读器与页面大纲缺少主题，跨路由结构不一致 | 浏览器测量无 h1：`/knowledge/import` `/process` `/compile` `/compound` `/heatmap` `/review` `/graph` `/action/overview` `/cases/:id` `/report` `/history` `/reader/:id` `/deep/:type/:id` `/secnews/analyze` `/analytics` `/observability` |
| F1-7 | P2 | 设置同页 query 不同步 | `activeSection` 只在 `useState` 初始化读取 `locationSearch`，后续 `useLocation()` 变化不更新 state | 同页深链切换 URL 已变但内容仍停留旧区段，破坏 URL 真源 | 浏览器 `history.pushState('/settings?cat=ai')` + `popstate` 后 active 仍“总览”；`frontend/src/components/settings/SettingsPage.tsx:42-49` |
| F1-8 | P2 | 工作台第 4 步计数恒缺 | `WorkBriefTab` 读取 `adviceCounts?.draft`，后端 counts 是 `draft:detection` 等复合键 | “行动建议”步骤无计数且恒被判为 pending，工作流状态失真 | API 实测 counts=`draft:detection:3,draft:emergency:3,draft:protection:3`，无 `draft` 键；`frontend/src/components/sentinel/work/WorkBriefTab.tsx:55` |
| F1-9 | P2 | 小触控目标成体系存在 | 多页使用 10px 文本 + `px-1 py-0.5` 或 23px 圆形按钮；移动端未统一目标尺寸 | 触控误点风险与跨页密度不一致；部分目标低于 24px WCAG floor | `/knowledge/compound` 删除按钮 14.6×16.5px；`/knowledge/library` 深读链接 22×14px；首页赞/踩/收藏 23×23px；`frontend/src/components/ContentDraftList.tsx:165-172`、`frontend/src/components/sentinel/ReactionButtons.tsx:34-61` |
| F1-10 | P2 | 设计 token 收敛不彻底 | 少量组件仍使用 2/3px 任意圆角与 inline 字面圆角；240 处 `text-[10px]` 绕过全局 11/13/15 字号阶。bare `rounded` 已由 Tailwind 映射到 `--radius-sm`，不计入缺陷 | 同语义组件跨页圆角/字号漂移，改 token 无法全站生效 | 非测试 TSX：14 处字面非 token 圆角 / 10 文件（7 个 Tailwind 任意值 + 7 个 inline 字面值）；240 处 `text-[10px]` / 63 文件；`frontend/tailwind.config.js:101-110`、`frontend/src/tokens/tokens.css:7-14` |
| F1-11 | P2 | 表单 label 与可访问名称不一致 | 多处输入仅 placeholder，无 label/aria-label；浏览器虽可从 placeholder 生成名称，但违反项目设计契约 | 输入后提示丢失，语音/放大镜体验差；跨页表单语法不统一 | `/extract` 5 个控件、`/search` 1 个、`/secnews/analyze` 2 个仅 placeholder；`design/UI_UX_CONTRACT.md:225-229,349-357`；`frontend/src/components/extract/ExtractPage.tsx:96-101` |
| F1-12 | P2 | CaseDetail mutation 测试存在竞态 | 只等待 aggregate 被调用，就立即抓取全部 button；action 区块可能尚未渲染 | 全量测试偶发红，削弱回归门可信度 | 首轮 `c10_mutation_wiring.test.tsx:206` 失败；聚焦与全量复跑通过；`frontend/src/components/v1/__tests__/c10_mutation_wiring.test.tsx:198-206` |

## 3. 值得保持的优点

- **唯一壳执行到位**：36 条桌面页面与 8 条移动页面均只有 1 个 `.sn-shell` / `.sn-sidebar` / `.sn-topbar`；未发现图谱页壳套壳回归。
- **NAV4 导航状态稳定**：所有页面侧栏激活项恰为 1；二级导航激活项 ≤1；15 条旧链接全部落到预期路由。
- **桌面尺寸契约准确**：1440px 下侧栏 232px、topbar 60px；内容列与 demo 的 1240px max-width 口径一致。
- **主题令牌主体可用**：light/dark/paper 均能切换；主文字、次文字、muted 在 light/dark 均 ≥4.5:1，paper muted 4.57:1。
- **路由与代码分割合理**：`routes/index.tsx` 集中声明，`routes/lazy-imports.ts` 统一懒加载；主路径不会一次性加载全部工具页。
- **错误兜底基础存在**：无效深读显示“条目未找到”；全局 ErrorBoundary、AsyncState、Toast Provider 已具备。

## 4. 技术审计评分与覆盖面

模式：**Operate**（安全从业者任务型工作台）。

| # | 维度 | 评分 | 证据 | 关键发现 |
|---|---|---:|---|---|
| 1 | Task and flow | 3 | 核心 tab/搜索/筛选/无效深链实测 | 主路径可完成；清样深读与注意力写入破坏完整闭环 |
| 2 | Information architecture and navigation | 3 | 59 次路由巡检、15 条重定向 | 唯一壳与 NAV4 稳定；旧页面标题/入口语义仍不齐 |
| 3 | Interaction and states | 2 | 主题/tab/抽屉/query/控制台实测 | 抽屉 Esc、设置 query、工作流计数、错误与空态混淆 |
| 4 | Content and language | 3 | 页面文案与表单检查 | 多数术语一致；placeholder-as-label 与旧文案残留 |
| 5 | Visual system and craft | 2 | token 扫描、computed style、截图 | 色板主体统一；圆角/字号/触控尺寸漂移 |
| 6 | Accessibility and resilience | 2 | 对比度、h1、目标尺寸、console | 移动激活态 1.21:1；16 页无 h1；异步 500 静默 |
| **Total** | | **15/24** | 仅趋势，不作跨模式比较 | |

**Works：Conditional**。主路径可用，但存在 P1 可访问性与数据链问题，必须带修复清单发布。  
**Sings：Not judged**。技术审计不判断产品是否具有独特审美。

### 技术摘要

| Area | Findings | 最高严重度 | Rubric |
|---|---|---:|---|
| Accessibility | 移动激活态对比度、抽屉键盘、h1、label、触控目标 | P1 | 6 |
| Performance | 未做帧级/内存压测；构建仅 Browserslist 过期警告 | 未判定 | 6 |
| Theming | 三主题主体通过；圆角/字号 token 漂移 | P2 | 5 |
| Responsive | 桌面/390px 无页面级溢出；横滚组件可操作 | P2 | 6 |
| Implementation Integrity | 重复 key、query 状态、错误字段、静默 500 | P1 | 2/3/5 |

## 5. F2 第一性原理：最小内核与可删除项

### 5.1 核心内核

1. **可信信息**：每条资讯/知识可追溯，状态与错误可区分，计数口径一致。
2. **可执行工作**：用户能在同一壳层完成发现、研判、行动、复核，URL 是状态真源。
3. **可复用知识**：阅读、复习、沉淀形成可观测回路，写入失败必须显式反馈。

### 5.2 承重件 / 装饰件

- **不可删**：唯一 NAV4 壳、证据链、真实 API、错误边界、主题 token、路由兼容层。
- **可删或合并**：重复的旧页面标题实现、bare radius/任意字号、无路由消费者的 Mock 工作台、同义 SecNews/Sentinel 视图的重复交互。
- **假想约束**：为了兼容历史保留所有旧页面，不等于必须永久保留旧组件的视觉与状态实现；URL 可重定向，实现应逐步收敛。

### 5.3 若从零做，结论会变吗

产品方向不会变；实现会变。会统一“页面标题 + 页面状态 + 表单标签 + 触控尺寸”四类基础原语，并把所有统计/错误状态收敛到同一数据契约，而不是继续在 60+ 文件里各自补样式。

## 6. F3 消融与对照实验

| 机制 | 实验 | 实际结果 | 判定 |
|---|---|---|---|
| NAV4 唯一壳 | 遍历 36 桌面页面 + 8 移动页面 | 59/59 记录 shell=1、侧栏激活=1、二级激活≤1 | **必需** |
| 旧路由兼容层 | 访问 15 条旧链接/未知路径 | 15/15 正确重定向 | **必需** |
| 主题 token | 循环 light → dark → paper → light | 背景/墨色/侧栏按主题切换，无 IACVT 证据 | **必需** |
| 移动横滚雷达 | 390px 检查 `.sn-reg-strip` 并设置 `scrollLeft=300` | `scrollLeft` 0 → 307，内部横滚有效 | **必需**；不是页面溢出 |
| 设置 URL 真源 | 同页 pushState 到 `?cat=ai` 并 dispatch popstate | URL 改变，active 仍“总览” | **缺陷**：状态未跟随 URL |
| 深读注意力写入 | 直接 POST 合法知识条目 view 事件 | HTTP 500，`FOREIGN KEY constraint failed` | **有害**：静默失败破坏学习数据 |
| 清样读取 | 磁盘文件存在 vs `/api/wiki/read` | 磁盘存在，API 404 | **有害**：读取根漂移 |
| 设计 token 全站生效 | 统计字面非 token 圆角/字号 | 14 处字面圆角（10 文件）、240 处 10px 字号绕过令牌；bare `rounded` 已映射 token | **缺陷**：改 token 无法覆盖字面值与任意字号 |

## 7. F4 奥卡姆剃刀：复杂度与收敛方向

- 当前复杂度：36 条桌面页面路由、15 条兼容/兜底路由、4 个一级菜单、13 个二级入口；前端仍有 14 处字面非 token 圆角（10 文件）、63 文件使用 `text-[10px]`。
- 最小方案：保留四菜单与旧 URL 重定向；把页面标题、按钮、表单、徽章、卡片、空/错/加载态收敛到共享原语；删除无路由消费者的 Mock 与重复样式。
- 保留理由：证据链、审计、真实 API、兼容链接需要现有路由与壳层；问题不是数量本身，而是同一用户结果存在多套视觉/状态实现。
- 删除顺序：先修 P1 正确性与可访问性，再统一 token/原语，最后清理死代码与同义页面。

## 8. F5 SMART：把“一致性”变成可验收需求

| 需求 | 当前问题 | 建议改写 |
|---|---|---|
| 导航一致性 | “导航正常”不可测 | 36/36 页面 shell=1、侧栏激活=1、二级激活≤1；15/15 旧链接正确重定向 |
| 主题一致性 | “主题可用”不可测 | light/dark/paper 主路径截图 0 IACVT；普通文字对比度 ≥4.5:1；激活态 ≥4.5:1 |
| 响应式一致性 | “移动端可用”不可测 | 390px 主路径页面级横向溢出=0；内部横滚可操作；主触控目标 ≥40px |
| 页面语义 | “页面结构完整”不可测 | 36/36 页面恰有 1 个可见 h1；标题与导航/面包屑语义一致 |
| 状态一致性 | “错误处理好”不可测 | 所有异步请求明确区分 loading/empty/error/success；禁止 catch 后直接 `[]` |
| 数据一致性 | “统计准确”不可测 | 页面计数与同口径 API 一致；样本上限不得冒充全量总数；写入失败用户可见 |
| 设计系统 | “风格统一”不可测 | 非 token 圆角=0；`text-[10px]`=0 或集中登记为唯一 meta token |

### 需求空白

- 移动抽屉的 Esc、焦点循环、焦点恢复与背景 inert 规范。
- 同页 query 深链的 canonical/状态同步规则。
- 注意力、埋点、审计写入失败的用户可见与重试策略。
- 共享按钮/输入/卡片的最小触控尺寸与密度例外清单。

## 9. 行动清单（优先级 × 收益/成本）

| 优先级 | 动作 | 收益 | 成本 | 验收标准 | 依赖 |
|---|---|---|---|---|---|
| P1 | 修复移动底部导航激活态对比度 | 当前入口可读 | 低 | 亮色激活态对比度 ≥4.5:1；三主题复测 | 无 |
| P1 | 补齐抽屉 Esc/焦点循环/恢复 | 键盘可用 | 中 | Esc 关闭；Tab 不离开抽屉；关闭后焦点回菜单键 | 无 |
| P1 | 修复 Wiki 读取根 | 清样深读恢复 | 低 | 磁盘存在文件 → API 200；补集成测试 | 后端 wiki 配置 |
| P1 | 修复 attention_events FK/库路由 | 学习数据可落库 | 中 | 合法知识条目 POST 201；main/warm 对账测试 | DB 迁移/服务 |
| P2 | 修复观测页重复 key | 列表更新稳定 | 低 | 控制台 0 duplicate key 警告 | 无 |
| P2 | 设置 activeSection 跟随 URL | 深链一致 | 低 | 同页 `?cat=` 切换内容同步；浏览器测试 | 无 |
| P2 | 工作台行动计数改复合键聚合 | 工作流状态正确 | 低 | 第 4 步显示 9；pending/done 与 counts 一致 | 无 |
| P2 | 统一页面 h1 与标题原语 | 语义一致 | 中 | 36/36 页面 1 个 h1；大纲合理 | 页面组件 |
| P2 | 收敛触控尺寸与 label | 可访问性一致 | 中 | 主目标 ≥40px；floor 例外登记；表单 label 100% | 设计系统 |
| P2 | 清理非 token 圆角/10px 字号 | 改 token 全站生效 | 中 | 非 token 圆角=0；10px 收敛到 meta token | 设计系统 |
| P2 | 修复 CaseDetail 测试竞态 | 回归门稳定 | 低 | 连续 10 次全量/聚焦无偶发失败 | 无 |
| P3 | 清理死 Mock/历史注释/旧文案 | 降认知负担 | 中 | 零路由消费者文件删除；文档口径同步 | 无 |

## 10. 独立复核结论

独立复核文件：`reviews/A-2026-12-04-前端一致性断言复核.md`。复核员未读取本报告，仅凭源码、临时原始结果与只读命令复现。

| 断言 | 结论 | 复核关键输出 |
|---|---|---|
| A1 59 条路由巡检的壳/激活/尺寸/溢出不变量 | 成立 | `total=59, desktop=36, redirects=15, mobile=8`；壳异常、激活异常、尺寸异常、页面溢出均为空 |
| A2 tsc/build/E2E/Vitest 结果与首轮竞态 | 成立 | tsc exit 0；Vite `write:false` 构建通过；Playwright 19 条；Vitest 首轮 802/803、复跑 803/803、聚焦 9/9 |
| A3 移动激活态 1.21:1 与 Esc 不关闭 | 成立 | 合成背景对比度 1.2079:1；Escape 后 `openAfterEscape=true` |
| A4 清样 404 与注意力 500/FK | 成立 | 文件存在但 API 404；main 0 行、warm 5047 行；已有响应为 `FOREIGN KEY constraint failed` |
| A5 h1/圆角/10px/重复 key 计数 | **部分不成立，已修正** | h1=16、10px=240/63、重复 key 成立；圆角原断言 217/66 误把已映射 token 的 bare `rounded` 计入，真实字面非 token 圆角为 14 处/10 文件 |

修正说明：本报告已将圆角结论从 217/66 改为 14/10，并明确 bare `rounded` 由 `frontend/tailwind.config.js:101-110` 映射到 `var(--radius-sm)`，不再作为缺陷。

## 11. 未证实项与边界

- 未执行审批、驳回、立案、Pi 执行、删除、导入、备份恢复等破坏性或高成本写操作；只验证页面与接口可达性，不宣称端到端业务正确。
- 未做完整后端 4,000+ 测试、安全渗透、供应链审计或外部 LLM 实时质量/限流/成本压力测试。
- 未做帧级性能、内存泄漏、长时间 SSE 稳定性与低端 Android 真机测试。
- 390px 为 Chromium 模拟视口，未覆盖 iPad、超宽屏、200% 文本缩放与所有触控设备。
- 首轮 Vitest 失败已复现为竞态，但未修改测试；连续 10 次稳定性 soak 未执行。
- 审计期间工作树出现并发新增报告/复核文件；本报告不将其内容作为证据，也未修改这些文件。
- 文档门禁 `python3 -m unittest tests.test_doc_sync -v` 无法执行：当前仓库不存在 `tests` 包，实际返回 `ModuleNotFoundError: No module named 'tests'`；全仓未找到 `test_doc_sync.py` 或对应测试函数。已改用文件存在性、索引命中与 `git diff --check` 验证本次文档交付。
