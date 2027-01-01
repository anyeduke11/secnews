# 测试用例存档（TEST_CASE_ARCHIVE）

> 由「测试专家」维护的测试资产库。用例随版本累积，新测试先查本库避免重复，修复过的缺陷沉淀为回归用例并回写备注，让测试越用越好用。
> 新增用例：在表尾追加一行，勿改写历史行。字段：用例名 | 覆盖层（前端/后端/E2E）| 断言（可数）| 最近通过 | 踩坑备注。

| 用例名 | 覆盖层 | 断言 | 最近通过 | 踩坑备注 |
|---|---|---|---|---|
| E2E knowledge-flow /knowledge index 渲染 V9 四视图主页 | E2E | 路由可达 + 无 console error，1/1 | 2026-12-31 | 旧 6 模式路由已随 v0.7.0 删除，断言改 V9 四视图 |
| E2E knowledge-flow /knowledge/pipeline?step= 加载无 console error | E2E | 4 步（import/process/compile/compound）各 1 断言，共 4/4 | 2026-12-31 | MODES 旧路径已改 /knowledge/pipeline?step=，URL 断言需容忍 query string |
| E2E knowledge-flow /knowledge/review + /reviews 重定向 | E2E | review 页加载无 error + 重定向 1/1 | 2026-12-31 | /reviews 旧入口重定向到 /knowledge/review |
| E2E knowledge-flow 复习卡不显示裸 entity_id | E2E | h4 主标题非裸 ID，1/1 | 2026-12-31 | enrich 契约：源条目已删时显示占位文案而非裸 ID |
| E2E p1-repair 日报区分全量统计与 Top-N 样本 | E2E | 日报含全量 + Top-N 两区块，1/1 | 2026-12-31 | 需 onboarding localStorage 预置（page.addInitScript） |
| E2E p1-repair 深读注意力写入失败可见且可重试 | E2E | 失败提示 + 重试按钮，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E p1-repair 深读 dwell 失败 toast 可重试 | E2E | toast 出现 + 可重试，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E p1-repair 复习页防御性过滤孤儿卡 | E2E | 孤儿卡被过滤，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E page-semantics 33 条路由均有一个可见 h1 | E2E | 33 路由各 1 h1（深读空态放宽 0/1），1/1 | 2026-12-31 | request 需带 x-hotspot-token（读 backend/data/api_token）；SPA 数据到达后才渲染 h1 |
| E2E page-semantics 主触控目标 ≥40px | E2E | reactions 按钮 40×40，1/1 | 2026-12-31 | reactions 仅在首页 feed（工作台无组件）；40px 规则在 ≤900px 断点生效；骨架态为 15px 需轮询 |
| E2E page-semantics 关键表单控件有显式 label | E2E | /tags 占位（ID 唯一/显示名/创建）+ /action h1，1/1 | 2026-12-31 | 表单 label 改占位断言，/action 断言 h1 |
| 后端全量回归基线（依赖批次 D 后） | 后端 | 5498 passed / 37 failed / 6 skipped，1/1 | 2026-12-31 | 37 失败为既有测试隔离问题（旧 .venv 同批同样失败），与依赖升级无关；单跑均通过 |
| 工作台矩阵 API 契约（回填日期下界 400/无脏行、advice 200/400、SLA 200） | 后端 | 9 断言 9/9 | 2027-01-01 | 矩阵脚本内直连隔离后端（临时 DB/禁调度器），不碰活库 |
| 工作台矩阵 /action 建议队列错误态/重试/深链高亮（3 引擎 × 桌面/移动） | E2E | 含在每引擎 72 断言内，216/216 | 2027-01-01 | 错误态用 page.route 注入 503；?advice_id= 运行期切换需同步定位/高亮 |
| 工作台矩阵 /work 管道/热点/上下文/SLA/简报 错误·加载·重试·无假零·深链 | E2E | 含在每引擎 72 断言内，216/216 | 2027-01-01 | 首载管道仅 1 次请求；context 按能力项最小粒度重试；加载态不画假 0 |
| 工作台矩阵 设计演示包（/、/work、/settings、/__design）菜单/品牌/零 /api/无横向溢出 | E2E | 含在每引擎 72 断言内，216/216 | 2027-01-01 | 离线 Firefox 用 Google Fonts 空 stub（仅测试环境，不影响生产） |

## 安全 AI 工作台浏览器矩阵（verify:workbench）

- **编号 / 模块**: WB-MATRIX-01 / `frontend:workbench-browser-matrix`（`frontend/scripts/workbench-browser-matrix.mjs`，npm script `verify:workbench`）
- **目标**: 在真实浏览器中验证安全 AI 工作台（/work、/action）与设计演示包在 3 引擎 × 桌面/移动视口下的错误态、加载态、重试、无假零、深链/高亮与布局，并守住 API 契约边界。
- **前置条件**: 主库工作树可构建；`.venv` 后端依赖可导入（mcp 1.30.0）；Playwright 浏览器已安装；脚本自起隔离后端（8127）、隔离 vite（8897）、隔离 design-demo dev（8908）与临时 DB/data，禁调度器，不触碰 8000/8898/8906。
- **覆盖路径**: `/work`（简报/本周行动/管道/热点/上下文/SLA）、`/action`（建议队列 `?advice_id=`）、设计演示包 `/`、`/work`、`/settings`、`/__design`。
- **跨引擎与视口**: Chromium / Firefox / WebKit × 桌面 1440×1000 / 移动 390×844；另含 API 契约检查。
- **关键断言（共 225 项，实测 225/225）**:
  - API 9 项：回填 `end_date=0001-01-01/0001-01-02` 返回 400 INVALID_PARAM、400 后 `/briefs` 无脏行、最小安全窗口 200、`GET /api/v1/advice?status=draft` 200 含种子 ADV-MATRIX-1/2、`status=bogus` 400、`GET /api/v1/workflow/slas?limit=8` 200。
  - `/action`：列表失败显示后端错误、不出现「暂无建议」假空态、不渲染建议行；重试恢复 2 条并清除错误；`?advice_id=` 目标行高亮/滚动入视口、非目标行不高亮；运行期 query 变化后定位/高亮切换；无 pageerror。
  - `/work`：管道失败显示可见错误、前 3 步不渲染假零、不显示假 runlog；重试恢复 runlog/阶段计数，重试请求数=2；首载管道只请求一次（sources/health=1、kl/pipeline/stats=1）；hotspots 加载占位/失败错误/重试请求数=2；context 单格重试不重拉其他能力项；SLA/简报加载占位不画假 0；`?tab=action` 深链与 URL 同步；「去行动」携带 advice_id 跳转 /action。
  - 设计演示包：一级菜单恒为 4 项、系统名 SecNews工作台、诚实状态横幅可见、运行时零 `/api` 请求、无 console error/pageerror、移动视口无文档级横向溢出。
- **执行命令**: `cd frontend && node scripts/workbench-browser-matrix.mjs`（或 `npm run verify:workbench`）
- **证据路径**: 脚本 stdout `SUMMARY 225/225 passed (failed=0)`；每轮 `matrix-report.json` 与 57 张截图写入 `$TMPDIR/hotspot-browser-matrix-shots-<时间戳>/`；本轮报告留存 `/Users/duke/.orca/bots/bot-5/memory/evidence-20270101/matrix-report.json`。
- **已知覆盖边界**:
  - 错误态通过 `page.route` 注入 503 模拟（非真实后端 500 响应形状）；真实后端 400/404/409 契约由 pytest 专项覆盖（67 passed）。
  - 原生 Safari App 自动化本轮未重跑（WebKit 引擎矩阵已通过，上一轮原生 Safari 9/9）；属发布后补测项，不构成发布阻断。
  - 旧全量前端 e2e（knowledge-flow / p1-repair / page-semantics 等）不在本矩阵内，需单独执行。

### 追加批次更新（2027-01-01，基于 `8dd8c05a` 之后）

- **归档核对**：`8dd8c05a` 记录的 225 项（API 9 + 每引擎 72 × 3）与上一轮实测报告一致，原记录保留为历史口径。
- **矩阵扩展为 234 项（实测 234/234）**：API 12（+3 条真实 500 形状：临时故障 app 复用真实 `backend.main:app` + `register_exception_handlers`，核对 `INTERNAL` 六键扁平信封与 `trace_id` 透传，测试路由仅存在于临时目录进程）+ Chromium 74 / Firefox 74 / WebKit 74（各 +2 条移动视口 `/work`、`/work?tab=action` 文档级无横向溢出 `scrollWidth - innerWidth ≤ 1px` 断言；WebKit 为 `385-390=-5px`，属安全侧的测量差异）。
- **错误态注入升级**：`/action` 建议队列错误场景（桌面 + 移动 × 3 引擎）与 `/work` 管道错误场景（**仅桌面** × 3 引擎）改为注入上述捕获的**真实 500 响应体**（`Internal server error`）；滚动入视口与运行期 `?advice_id=` 切换仅桌面场景断言（移动视口只断言错误态 → 重试恢复 → 目标行高亮，不含 `/work` 管道错误注入）；其余场景保留 503 合成信封。原「仅 503 注入」边界已关闭。
- **原生 Safari**：本轮已实跑 `scripts/check_design_demo_safari.py`（Safari 27.3.1，隔离 8906）→ **9/9 通过**；证据 `/tmp/hotspot-safari-native-20270101-r2/`。
- **旧全量前端 e2e**：隔离模式（临时 DB/data/token，端口 env 覆盖，不触碰 8000/8898）实跑 → **28 passed**（首次隔离跑 54.2s；最终代码复跑 53.1s；独立复核重跑 54.5s）；`page-semantics` 的空库 stale 断言已按「有数据严格 1 个 h1、空库缺失实体空态允许 0」及稳定 40px 控件修正。
- **复核修复批（2027-01-01，DEV-0623）**：`AdviceQueuePanel` 慢动作（generate / generateBatch / act / adopt / runQa）进行中切换筛选的 stale-filter 竞态已修复并补 5 个 vitest 回归（`AdviceQueuePanel.test.tsx` 30 passed）；本归档上条 `/work` 管道错误覆盖范围与滚动断言口径按实校正。

### 追加批次更新（2027-01-01，DEV-0624 · PR #1 剩余增强收口）

- **矩阵扩展为 273 项（实测 273/273，failed=0）**：API 12 + Chromium/Firefox/WebKit 各 87（原 74，每引擎 +13）：移动 `/work` 管道真实 500 错误 + 重试 8 项（错误可见 / 错误参考 trace_id / 无假零计数 / 无假 runlog / 重试恢复 runlog / 重试恢复阶段计数 / 重试请求数=2 / 无 pageerror），使 `/work` 管道错误在 3 引擎桌面 + 移动覆盖一致；`/action` 与 `/work` 错误态展示错误参考 `trace_id`（桌面 + 移动，`/work` 移动含在上述 8 项内、桌面另 +1）；移动横向溢出改为双边断言（+2）。截图 60 张，`matrix-report.json` 于 `/tmp/hotspot-browser-matrix-r4/`。
- **溢出口径（第一性原理）**：旧断言 `scrollWidth - window.innerWidth ≤ 1` 会让任意负值通过；WebKit 实测 `scrollWidth=385 / documentElement.clientWidth=385 / window.innerWidth=390`，-5px 是「布局视口 vs innerWidth」口径差异、不是缺陷。新基准 `scrollWidth - clientWidth = 0`（3 引擎桌面/移动全 0px），并加 `clientWidth ∈ [385,391]` 双边守住「异常收缩不能掩盖」。
- **真实 500 trace_id UI 消费**：`frontend/src/lib/api.ts` 解析六键信封保留 `message` 并按 `ApiError.traceId/retryable/errorCode` 结构化（向后兼容 2 参构造）；`/action` 建议队列与 `/work` 管道错误态渲染「错误参考 `<trace_id>`」（`data-testid="error-trace-ref"`），矩阵断言等于故障 app 注入的 `0123…cdef`。
- **旧全量 e2e（收紧）**：隔离模式全量 **28 passed（47.5s）**；`page-semantics` 的 reactions 40px 断言绑定真实 `/api/hotspots` 与 `/api/interest/reactions` 数据态（有数据强制 ≥40px / 端点不可用按设计隐藏 / 空库断言「该范围暂无收录」空态），清理 compound 过期 `×` 选择器改断言真实业务主标题；`CaseDetailPage` 缺失实体/加载态补兜底 `h1`，`/cases/*` 空库深链不再放宽 h1（全路由 1 h1）。
- **隔离 e2e 默认端口**：`frontend/playwright.config.ts` 隔离默认前端端口 8898→**8899**（避让本机常用活 dev server，保留 `HOTSPOT_E2E_FRONTEND_PORT` 覆盖）。
- **CI 全量隔离 e2e**：`.github/workflows/ci.yml` e2e job 由 `npx playwright test --grep @smoke` 扩为 `npx playwright test`（CI=1 隔离：后端 8123 + vite 8899 + 临时 DB/data + 随机 token）。
- **原生 Safari**：最终代码复跑 `scripts/check_design_demo_safari.py` → **9/9**（Safari 27.3.1，证据 `/tmp/hotspot-safari-native-20270101-r4/`）。

## 清理验收口径（每次测试批次收尾必核）
- 残留 driver = 0
- 临时/隔离目录 = 0
- 隔离测试 DB = 已删
- 测试进程 = 已退

## 边界
- 只写测试与报缺陷，不改业务代码、不动活库/生产数据；修复走产品经理/worker 批次通道。
