> **阅读顺序提示（2027-01-01）**：本文件第一部分为 2026-12-31 首轮历史复核原文（当时原生 Safari 因未开启远程自动化，该项为「无法判定」；此后增量首审指出的脚本稳定性与文档快照问题亦已在二次复核前全部修复）。**最新有效结论见文末附录的二次独立复核：12 项全部「成立」，原生 Safari 27.3.1 自动化与系统更名均已验证通过。**

# 独立复核报告 — UI 重设计浅色演示批（2026-12-31）

- **复核者角色**：无上下文独立只读 reviewer（未参与本批设计讨论，仅依据仓库原文、`git diff` 与本人实跑命令复核）。
- **复核时间**：2026-12-31（本地复核时段约 21:02–21:12，仓库路径 `/Users/duke/Documents/hotspot`）。
- **只读声明**：全程未修改任何源码、测试、配置或文档文件。仅执行只读检索、`git diff`/`git status`、Vitest/Playwright 测试、Vite 构建（产物写入 gitignore 忽略的 `frontend/dist-design-demo/`，测试报告写入 `frontend/test-results/`）、`split_devlog.py --dry-run`（预演未写文件）以及临时端口 `safaridriver` 会话探测（探测后已终止进程并清理临时日志，未开启系统远程自动化开关）。复核期间主流程并发完成了 `DEV_LOG.md`/`DEV_LOG_INDEX.md` 写入与 DEV_LOG 拆分，下文文件计数已按并发后最新状态重新实测并单独说明。

## 分项复核清单

1. **成立** — 生产类型与 NAV4/AppShell 基线未漂移
   - 命令：`cd /Users/duke/Documents/hotspot/frontend && npx tsc --noEmit`；`find src -name 'nav4_shell.test.tsx' -o -name 'AppShell.test.tsx'` 定位到 `src/routes/__tests__/nav4_shell.test.tsx` 与 `src/shell/AppShell.test.tsx` 后执行 `npx vitest run src/routes/__tests__/nav4_shell.test.tsx src/shell/AppShell.test.tsx`。
   - 实测输出：`npx tsc --noEmit` → `EXIT_SRC_TSC=0`；Vitest → `✓ src/routes/__tests__/nav4_shell.test.tsx (86 tests)`、`Test Files 2 passed (2)`、`Tests 106 passed (106)`、`EXIT_VITEST=0`（AppShell 即 20 例；stderr 有存量 React `act(...)` 警告，无失败）。

2. **成立** — 演示类型检查与静态守卫测试通过
   - 命令：`npx tsc -p tsconfig.design-demo.json --noEmit`；`npm run design:demo:guards`（对应 `vitest run --config vitest.design-demo.config.ts`）。
   - 实测输出：`EXIT_DEMO_TSC=0`；守卫测试 `✓ design-demo/tests/guards.test.ts (14 tests)`、`Test Files 1 passed (1)`、`Tests 14 passed (14)`、`EXIT_GUARDS=0`，耗时约 290ms。

3. **成立** — 演示构建成功、独立打包且无 chunk 体积警告
   - 命令：`npm run design:demo:build`（读取 `vite.design-demo.config.ts`）。
   - 实测输出：`✓ 79 modules transformed.`、`✓ built in 493ms`、`EXIT_BUILD=0`；输出目录 `../dist-design-demo/`（解析为 `frontend/dist-design-demo`，配置 `root: design-demo`、端口 `8906`、未配置 `/api` 代理）；最大 JS chunk 为 `index-*.js 345.69 kB │ gzip: 113.34 kB`，CSS `116.42 kB`，低于 `chunkSizeWarningLimit: 650`，完整构建日志无任何 chunk size warning 或错误。

4. **成立** — 根 AGENTS.md / CLAUDE.md 单一源门禁通过
   - 命令：`cd /Users/duke/Documents/hotspot && python3 scripts/generate_agent_docs.py --check`（在 `frontend` 下以 `python3 ../scripts/generate_agent_docs.py --check` 亦实测一次）。
   - 实测输出：`OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`，`EXIT_AGENT_DOCS=0`。

5. **成立** — 生产代码与后端零改动，`package.json` / PRD / `.gitignore` 变更严格收敛
   - 命令：`git diff --name-only -- frontend/src backend`；`git diff -- frontend/package.json .gitignore docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`。
   - 实测输出：生产与后端 diff 输出为空字符串（`''`）。`frontend/package.json` 仅新增 5 条 scripts（`design:demo`、`design:demo:build`、`design:demo:typecheck`、`design:demo:guards`、`design:demo:e2e`），`dev`、`build`、`dependencies` 均未变；`.gitignore` 仅 +1 行 `frontend/dist-design-demo/`；PRD 仅新增 §5.4（diff 统计 +17 行），包含范围边界、浅色唯一主题、NAV4 与 26/23 映射口径、验收线及原生 Safari 诚实标注要求。

6. **成立** — 生产 53 个 `<Route>` 与演示 26 页面 / 23 具名重定向 100% 对齐，通配 `*` 差异显式声明
   - 命令：用 Python 剥离注释后正则提取 `frontend/src/routes/index.tsx` 全部 `<Route ...>` 开标签并核对 `path`/`index`/重定向属性，与 `design-demo/app/routeManifest.ts` 对比；另核对 `guards.test.ts` 中引号/大括号深度感知解析器（其路由比对用例已通过）。
   - 实测输出与人工归一：`<Route>` 开标签总数 **53**。其中 2 个为无 `path` 的布局容器路由（`SentinelLayout`、`PageLayout`），1 个为 `<Route index ...>`（位于 `/action` 下，解析为 `/action`，与父级页面 URL 重合，不计新增 URL），余下为 **26 个唯一业务页面 URL**（含相对子路径 `overview`/`console`/`imported`/`v1`/`deep-read/:id` 与 `:legacyStep` 重定向归位）+ **23 个唯一具名重定向 URL** + **1 个 `*`**。`PAGE_ROUTE_PATHS.length === 26` 且集合与生产 26 页面完全一致；`REDIRECT_SPECS.length === 23` 且 path 集合与 23 个具名重定向完全一致（含动态 `/knowledge/:legacyStep`、`/category/:cat`、`/reader/:id`）。
   - 通配差异：生产为 `<Route path="*" element={<Navigate to="/" replace />} />`（跳首页）；演示 `DemoApp.tsx` 明确声明 `<Route path="*" element={<NotFoundPage />} />`，`routeManifest.ts` 导出 `DEMO_WILDCARD_BEHAVIOR = 'designed-404'`，PRD §5.4 第 2 条亦显式声明该差异及二级条由生产 14 项扩展为演示 20 项（实测 `SUBNAV_DEFS` 分组计数 5+5+7+3=20，一级仍 4 项）。另有非一级菜单的 `/__design` 标本入口。

7. **成立** — 一级菜单恒为 4、心跳五项齐全、浅色唯一主题且无浏览器存储持久化
   - 命令：阅读 `design-demo/app/navigation.ts`、`layouts/DemoShell.tsx`；执行 `grep -rnE "prefers-color-scheme|data-theme|localStorage|sessionStorage|theme" design-demo --exclude-dir=tests`。
   - 实测输出：`PRIMARY_MENUS` 恰为 4 项（资讯雷达 `/`、工作台 `/work`、知识库 `/knowledge`、设置 `/settings`），Playwright 在 `/` 实测 `.primary-nav__item` `toHaveCount(4)` 并通过；`heartbeat-rows` 五项标签依次为「管道状态、源在线、今日收录、管线漏斗、队列」，Playwright `allTextContents()` 精确断言相等并通过。顶栏只有「切换演示状态场景」下拉，无主题切换控件。
   - grep 仅命中 `index.html` 的 `<meta name="theme-color" content="#F3F6F3" />`（浅色）和 `DemoContext.tsx` 中「不读写 localStorage」的说明注释；`tokens.css` 仅含 `:root { color-scheme: light; ... }`，源码中无 `data-theme`、`prefers-color-scheme`、`darkMode`、`ThemeProvider` 或 `localStorage` 读写逻辑，守卫测试对此逐文件断言为 false 并通过。

8. **成立** — 非 Token CSS 零硬编码色值、CSS 变量引用可解析，Token 对比度达标
   - 命令：`grep -rnE "#[0-9a-fA-F]{3,8}\b|rgba?\(" design-demo/design-system/*.css | grep -v "tokens.css"`（实测退出码 1、输出为空）；Python 解析 `tokens.css` 十六进制变量并按 WCAG 2.1 相对亮度公式独立计算对比度。
   - 变量核验：CSS 文件中所有 `var(--...)` 引用均在 `tokens.css` 中定义，或属于守卫显式登记的局部运行时变量（`--stack-gap`、`--cluster-gap`、`--drawer-x`、`--heat-cols`、`--progress-ratio`、`--skeleton-width`，由组件 inline style 注入）；独立 Python 跨 TSX 扫描额外捕获到的 `--space-`、`--shadow-` 片段来自模板字符串动态拼接而非未定义静态 CSS 引用。
   - 独立计算对比度（关键实测值）：常规非禁用文本配色的最低值为 `--ink-muted` on `--surface-muted` = **4.87:1**（其他实测：`--ink-muted` on `--canvas` 5.11、`--surface-subtle` 5.25、`--surface` 5.56、`--accent-soft` 4.88；`--ink` on `--surface` 12.56；`--ink-secondary` on `--surface` 7.57；`--ink-on-accent` on `--accent` 6.41；`--accent` on `--surface` 6.41；critical/high/warning/info/success 文本配各自 soft 底色分别为 6.59 / 6.92 / 6.93 / 6.74 / 5.63）。11 组 `CONTRAST_CHECKS` 全部达标。非文本边界 `--border-strong` on `--surface` = **3.69:1**、on `--canvas` = **3.39:1**（均 ≥3:1）；普通分隔线 `--border` 为 1.39:1，不承担表单主边界职责（PRD 指定 strong 承担表单边界）。另注：`--ink-disabled` on `--surface` = 3.67:1，属 WCAG 豁免的禁用态文本（Playwright 计算对比度断言同样跳过 `disabled` / `aria-disabled` 节点）。四个浏览器上 Playwright「无障碍焦点、减动效与计算对比度」用例（遍历主区域可见文本节点实测计算色）全部通过。

9. **成立** — Mock 数据源实际拦截 `allowed_actions` 与情报 `allowed` 门禁，未连接执行器时不伪造闭环
   - 命令：阅读 `services/mockDataSource.ts`、`tests/guards.test.ts`，并运行 `npm run design:demo:guards` 验证相关断言。
   - 实测证据与代码事实：
     - `transitionCase`（第 116 行）、`transitionAction`（139 行）、`transitionRun`（163 行）、`transitionArtifact`（187 行）均先判断 `!(target.allowed_actions ?? []).includes(action)` 并直接拒绝/返回 `null`（`transitionRun` 返回 `{ ok: false, code: 'ACTION_NOT_ALLOWED' }`）。
     - `confirmIntelCandidate`（300–305 行）对 `gate_status !== 'allowed'` 一律返回 `{ ok: false, code: 'INTEL_GATE_NOT_ALLOWED' }`；守卫测试遍历四种 `gate_status`（`allowed`/`pending`/`error`/`rejected`）验证通过。驳回空原因返回 `REASON_REQUIRED`。
     - `transitionRun(..., 'start')`（166–168 行）在启动子进程语义前直接返回 `{ ok: false, code: 'EXECUTOR_UNCONNECTED' }`，不附带伪造的 `run` 对象、不改变 Run 状态、不生成产物；`advanceAdviceFlow`（214–218 行）推进到 `run` 步骤即停住并返回 `advanced: false`，`run_id` 始终为 `null`。对应 4 项防伪造守卫测试全绿。
     - 附带说明（非阻断）：`transitionAction` 的 `start` 分支（148–150 行）仅更新会话内审批对象 Action 自身的 `status='running'` 与 `allowed_actions`，不创建 Run 或执行回执，与 Run 执行闸分离。

10. **成立** — Playwright 四引擎自动化矩阵 24/24 全绿且运行时零后端请求
    - 命令：`cd /Users/duke/Documents/hotspot/frontend && npx playwright test --config playwright.design-demo.config.ts`（配置 `reuseExistingServer: !process.env.CI`，直接复用主流程在 `127.0.0.1:8906` 的常驻服务，未杀服务）。
    - 实测输出：`Running 24 tests using 4 workers` → `24 passed (38.4s)`，`EXIT_PLAYWRIGHT=0`，0 失败、0 跳过。`chrome`、`chromium`、`firefox`、`webkit` 四项目各 6 项全部通过，覆盖：核心交互/场景切换/零 `/api/` 请求（`monitorPage` 监听 `request` 中 `/api` 或 `/api/` 前缀断言 `toEqual([])` 且 `pageerror`/console error 为空）、业务链与人工闸、360/768/1200（及页面内 1440）响应式与触控边界、26 个业务路由全部可达、23 个具名重定向与 query 透传、焦点围栏/减动效/计算对比度。

11. **成立** — 复用生产纯类型契约，页面统一经 `useDataSource()` 取数且不直接 `fetch`
    - 命令：阅读 `services/contracts.ts`、`useDataSource.ts`、`DataSourceContext.tsx`；`grep -rnE "/api/|fetch\(" design-demo/pages design-demo/components design-demo/layouts design-demo/services design-demo/app`。
    - 实测证据：`contracts.ts` 顶部以 `import type` 复用 `../../src/types`（`HotspotItem`、`KnowledgeItem`）、`../../src/domain/v1_0`（`Case`、`Judgment`）、`../../src/api/v1`（`Action`、`Artifact`、`Run`、`CaseAggregate`）、`../../src/api/advice`（`AdviceDraft`、`FlowState` 等）、`../../src/api/workflow` 类型。`DataSourceProvider` 默认注入 `MockWorkbenchDataSource`，`useDataSource()` 从 Context 返回实例。
    - 剥离注释后 `fetch\s*\(` 扫描由守卫测试断言为 0 并通过；grep 命中的 `/api/...` 文本均为页面静态说明文案、API 映射表元数据或标本代码示例字符串，未发现网络请求调用。

12. **无法判定** — 原生 Safari App 内自动化验证受系统开关限制（与 Playwright WebKit 引擎验证严格区分）
    - 品牌 Chrome、Playwright Chromium、Playwright Firefox、Playwright WebKit 四引擎已在本批自动化中实测通过；Playwright WebKit 版本为 `26.5`，**不能冒充原生 Safari App**（本机原生 Safari `CFBundleShortVersionString` 实测为 `27.3.1`）。
    - 复核者亲自运行的可复现探测命令与实际输出：
      - `defaults read /Applications/Safari.app/Contents/Info.plist CFBundleShortVersionString` → `27.3.1`。
      - 临时启动 `safaridriver -p 18765` 后执行 `curl -s -m 15 -w "\nHTTP_STATUS=%{http_code}\n" -X POST http://127.0.0.1:18765/session -H 'Content-Type: application/json' -d '{"capabilities":{"alwaysMatch":{"browserName":"safari"}}}'`（完成后已 kill 该临时 safaridriver 进程）→
        ```json
        {"value":{"error":"session not created","message":"Could not create a session: You must enable 'Allow remote automation' in the Developer section of Safari Settings to control Safari via WebDriver.","stacktrace":""}}
        HTTP_STATUS=500
        ```
      - 只读参考 `/tmp/hotspot-safari-check.json` 亦记录：`"appleScript": null`，`"error": "TimeoutExpired: Command '['osascript', '-e', 'tell application \"Safari\" to return (name of front document) & \" | \" & (URL of front document)']' timed out after 8 seconds"`。因此原生 Safari App 内渲染与交互的自动化断言受系统权限阻断，判为「无法判定」，不作通过或失败推断。
    - 用户侧一键开启与复跑建议：在 Safari 菜单「设置/偏好设置 → 高级」勾选「在菜单栏中显示‘开发’菜单」（若开发者菜单未显示），随后在「设置 → 开发者」中勾选「允许远程自动化」，并在终端执行一次 `safaridriver --enable` 完成授权；之后即可用 WebDriver（或指向 Safari 的 WebDriver 脚本）打开 `http://127.0.0.1:8906` 重跑原生 Safari 用例（必要时在 Safari 提示中确认允许远程控制会话）。在此之前原生 Safari App 自动化结论应保持「无法判定」，「引擎级 WebKit 已验证」结论独立成立。

13. **成立** — 本批文件范围计数符合 ≤58 预算（最终预计恰好 58 个，已无余量）
    - 命令：`git status --porcelain --untracked-files=all`（剔除根目录原有未跟踪文件 `reviews/item43_review_2026-12-31.md`）；`ls docs/devlog`；`python3 ~/.ai-usage/scripts/split_devlog.py --project . --keep 14 --dry-run --verbose`（只读预演）；阅读 `split_devlog.py` 归档命名逻辑（每次运行只生成 1 个 `archive-<start>_<end>.md` 范围文件，非 force 模式不删除旧归档）。
    - 复核期间主流程并发执行了 DEV_LOG 拆分：我先后观测到本批文件数从 54（未拆分时）变为当前实测 **56 个**。当前 56 个的确切构成：46 个 `frontend/design-demo/` 新文件 + 4 个根 `frontend/*.design-demo.*` 配置文件（vite/tsconfig/vitest/playwright）+ 5 个已修改跟踪文件（`.gitignore`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`frontend/package.json`）+ 1 个新归档文件 `docs/devlog/archive-DEV-0603_DEV-0600.md`。
    - 拆分预演/实测一致性：拆分前 `DEV_LOG.md` 18 条（约 86.46 KiB），按规则保留 14 条并切出 4 条至 `archive-DEV-0603_DEV-0600.md`，索引同步更新至 `DEV_LOG_INDEX.md`；当前 `DEV_LOG.md` 实测已保留 14 条。
    - 最终预计：当前 56 个 + 主流程计划新增且目前尚未出现在工作区的 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-31.md`（1 个）+ `reviews/` 下保存本报告的 1 份复核文件（1 个）= **58 个**（用 Python 集合求并集实测为 58），满足 `≤58` 但已无余量。若主流程另存第二份 review、额外审计附件或其他未计入文件，将超出 58。另附一处非阻断文字尾差：`DEV_LOG.md` DEV-0617 写「114 个自定义变量」，本人用 `re.findall(r'(--[\w-]+)\s*:', :root块)` 实测 `tokens.css` 为 **115 个**，不影响任何守卫结论。

## 独立复算的关键数字

| 项目 | 本人独立实测值 |
| --- | --- |
| 生产 `<Route>` 开标签声明数 | **53**（含 2 个无 path 布局壳、1 个 `index`、1 个 `*`；`index` 归一为 `/action`） |
| 生产归一业务页面 URL 数 / 具名重定向数 / 通配符数 | **26 / 23 / 1** |
| 演示 `PAGE_ROUTE_PATHS` / `REDIRECT_SPECS` 数量与集合比对 | **26 / 23**，分别与生产 26 页面集、23 具名重定向集完全相等（`toSet` 相等） |
| 演示通配 `*` 行为 | `NotFoundPage` 友好 404（`DEMO_WILDCARD_BEHAVIOR='designed-404'`），不同于生产跳 `/`，已在 PRD §5.4 与代码显式声明 |
| 一级菜单数 / 二级条项数 / 心跳指标数 | **4 / 20 / 5** |
| 演示静态守卫测试 | **14 passed / 0 failed**（`guards.test.ts` 1 文件，约 25ms 测试耗时） |
| 生产 Vitest 基线 | **2 files passed / 106 tests passed**（`nav4_shell` 86 + `AppShell` 20）；`npx tsc --noEmit` exit 0 |
| 演示类型检查 / 构建 | `tsc -p tsconfig.design-demo.json` exit 0；Vite build exit 0（493ms，最大 JS chunk 345.69 kB，0 chunk 警告） |
| Playwright 跨浏览器测试 | **24 passed / 0 failed**，总耗时 **38.4s**（4 项目 × 6 用例） |
| Token 最低文本对比度 | 非禁用常规文本对最低 **4.87:1**（`--ink-muted` / `--surface-muted`）；`CONTRAST_CHECKS` 文本项最低同为 **4.87:1**（均 ≥4.5）；非文本控件边界 `--border-strong`/`--surface` 为 **3.69:1**（≥3.0）；禁用态 `--ink-disabled`/`--surface` 为 3.67:1（WCAG 豁免） |
| 本批触碰文件数 | 当前工作区实测 **56**（排除既有 `reviews/item43_review_2026-12-31.md`）；加计划中的 1 份审计文档与 1 份本复核报告后预计最终 **58（≤58）** |
| 品牌 Google Chrome | `version = 158.0.8127.110`；UA = `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/158.0.0.0 Safari/537.36` |
| Playwright Chromium | `version = 151.0.7922.34`；UA = `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/151.0.7922.34 Safari/537.36` |
| Playwright Firefox | `version = 153.0`；UA = `Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:153.0) Gecko/20100101 Firefox/153.0` |
| Playwright WebKit | `version = 26.5`；UA = `Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.5 Safari/605.1.15` |
| 本机原生 Safari App（未纳入自动化通过口径） | `CFBundleShortVersionString = 27.3.1`；WebDriver 会话创建 HTTP 500，原生 App 自动化状态为「无法判定」 |

注：浏览器版本与 UA 由本人用 `frontend/node_modules` 的 Playwright 分别启动 `channel:'chrome'`、`chromium`、内置 `firefox`、内置 `webkit` 实测打印，与 `/tmp/hotspot-browser-versions.json` 记录完全一致。

## 结论

整体结论按分项汇总：**13 项复核中 12 项判为「成立」，1 项（第 12 项「原生 Safari App 内自动化验证」）因本机 Safari 未开启「允许远程自动化」（`safaridriver` 实测返回 HTTP 500）而判为「无法判定」；本批无「不成立」项。**

具体口径必须保持两层分离：品牌 Chrome 158.0.8127.110、Chromium 151.0.7922.34、Playwright Firefox 153.0、Playwright WebKit 26.5 四引擎的自动化矩阵 **24/24 全绿（成立）**，即「引擎级 WebKit 验证」成立；但 Playwright WebKit 26.5 不等于本机原生 Safari App 27.3.1，原生 Safari 应用内自动化在系统授权开启前维持「无法判定」（用户开启「允许远程自动化」并执行 `safaridriver --enable` 后可复跑闭合）。

其余生产隔离、类型/守卫/构建门禁、53/26/23 路由映射及 404 差异声明、NAV4 与浅色 Token、Mock 权限与执行器 fail-closed 门禁均独立实测通过。最后提醒主流程：当前本批已占 56 个文件，加入本复核报告与 1 份审计文档后恰好 **58/58** 顶格达到预算上限，落盘时请勿再新增其他未计入文件。

---

## 附录：2027-01-01 二次独立复核报告（更名与原生 Safari 闭合，原文逐字节追加）

<details open>
<summary>点击折叠/展开二次独立复核原文</summary>

# 2027-01-01 二次独立复核报告 — SecNews工作台 更名与原生 Safari 闭合
复核时间：2027-01-01 08:17–08:22 CST；身份：无上下文独立只读 reviewer（仅凭仓库文件、git 状态与本人亲自执行的命令复核）；只读声明：全程未修改、未新建任何仓库源码、测试、配置或文档文件，仅执行只读命令及允许范围内的构建/测试（仅写 `.gitignore` 忽略的 `frontend/dist-design-demo/`、`frontend/test-results/` 与系统临时目录），8906 常驻服务全程保持原进程（PID 95152）运行未杀未重启。

1. 成立：`activate_window()` 与 `click_until` 状态驱动点击逻辑核实无误（`scripts/check_design_demo_safari.py`）。
   - `activate_window()` 定义于第 224–227 行：`GET /window/handles` 取句柄后 `POST /window`（`{"handle": handles[0]}`）切换窗口。
   - 会话启动时调用：第 323–324 行 `wd.start()` 后立即 `wd.activate_window()`；每次点击前调用：`click_until` 第 233 行在每一轮尝试开头调用 `self.activate_window()`（另在第 351、493 行延迟与性能测试前亦显式调用）。
   - `click_until`（第 229–252 行）：默认 `attempts: int = 3`、`per_try_timeout: float = 4.0`，`for attempt in range(1, attempts + 1)` 最多 3 次尝试，每次点击后执行 `self.wait_js(ready_js, timeout=per_try_timeout)`，仅目标状态达成才 `return attempt`，全失败抛 `AssertionError`（非盲目固定重发）。`check_focus_trap` 第 409、421 行将返回值写入结果字段 `clickAttemptsUsed`。本人 3 次连跑实测 `clickAttemptsUsed` 均为 `1`。

2. 成立：预热相反 Tab、MutationObserver `aria-selected` 20 样本断言与 ruff 全部核实通过。
   - 预热点击：第 355–360 行 `tabB` 匹配 `待读队列`、`tabA` 匹配 `今日必读`，预热执行 `tabA.click()` 后等待两个 rAF 帧。首页 `/` 初始 `tab` 为 `'must'`（`RadarPages.tsx` 第 210 行 `useState<'must' | 'queue' | 'read'>('must')`），预热将选中态归一到 `tabA`；循环第 363 行 `target = i % 2 === 0 ? tabB : tabA` 首击 `tabB`（与当前选中态相反的 Tab），随后 `tabB/tabA` 交替共 20 次（`for (let i = 0; i < 20; i += 1)`），每次点击都真实改变 `aria-selected`，无「点击已选中 Tab」空操作。实测 4 轮（固定快照 + 本人 3 轮）`domMaxMs` 分别为 3 / 9 / 4 / 5ms，无 500ms 兜底假超时。
   - DOM 延迟测量：第 365–377 行用 `MutationObserver`（`attributeFilter: ['aria-selected']`）监听目标 `target.getAttribute('aria-selected') === 'true'` 提交并结算 `performance.now() - s0`（500ms 仅为异常兜底），`allDomUnder100ms = d.every(v => v < 100)`（第 388 行）；第 395 行断言 `lat.get("allDomUnder100ms") and lat.get("domMaxMs", 999) < 100 and lat.get("paintMedianMs", 999) < 100`。
   - ruff：`/Users/duke/Documents/hotspot/.venv/bin/ruff check scripts/check_design_demo_safari.py` 输出 `All checks passed!`，exit 0。

3. 成立：时间戳独立结果文件与 `finally` 资源清理逻辑及运行时行为均符合要求。
   - 独立结果文件：第 516–521 行 `stamp = time.strftime("%Y%m%d-%H%M%S")`，写 `safari-native-results-{stamp}.json`，第 524 行打印 `RESULT_RUN_FILE=<绝对路径>`；`latestFile`（`safari-native-latest.json`）仅作便捷副本同步更新，不覆盖任何历史带时间戳快照文件。默认输出目录第 537 行为 `os.path.join(tempfile.gettempdir(), "hotspot-safari-native")`。
   - `finally` 清理：第 526–531 行先 `wd.close()`（发送 WebDriver `DELETE` 关闭自身会话），再 `os.killpg(driver_proc.pid, signal.SIGTERM)` 终止以 `start_new_session=True` 启动的 `safaridriver` 进程组（异常时回退 `driver_proc.terminate()`）。
   - 实测验证：本人连跑 3 次结束后 `pgrep -fl safaridriver` 输出 `NO_SAFARIDRIVER_LEFTOVER`（无残留进程）；带时间戳 JSON 由跑前 8 个增至跑后 11 个，历史文件无一被覆盖。

4. 成立：固定引用快照基线记录完整，本人亲自连续运行 3 次脚本均 exit 0、9/9 通过。
   - 文档（审计 §8.1 与 `DEV_LOG.md` `DEV-0618`）共同引用的固定快照绝对路径：
     `/private/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native/safari-native-results-20270101-081542.json`
   - 跑前基线：`generatedAt=2027-01-01T08:15:42+0800`；SHA-256 = `6e4e29b8690475a05f46e4b15a426bea906ad75f37e2ee8fee5d487f39132e9c`（大小 3,329 B）；`checksPassed=9/9`、`allPassed=true`；关键指标 `domMaxMs=3ms`、`clickMaxMs=31ms`、`approxFps=58.4`、`slowFrameOver25Ratio=2.67`（单位 %）。
   - 本人执行方式：工作目录 `/Users/duke/Documents/hotspot`，通过子进程依次串行执行 3 次 `python3 scripts/check_design_demo_safari.py`（无 `--out-dir` 参数覆盖），跑前已确认 `http://127.0.0.1:8906/` 返回 HTTP 200（监听进程 `node` PID 95152），全程未杀未动该服务，跑后复查 8906 仍为 HTTP 200（同一 PID 95152）。
   - 3 次连跑实测结果：
     - 第 1 次：exit 0，耗时 24.10s 级（wall 27.10s 含进程开销），`SUMMARY: 9/9 检查项通过 · Safari 27.3.1 · allPassed=True`，0 项 FAIL。
     - 第 2 次：exit 0，wall 24.41s，`SUMMARY: 9/9 检查项通过 · Safari 27.3.1 · allPassed=True`，0 项 FAIL。
     - 第 3 次：exit 0，wall 24.15s，`SUMMARY: 9/9 检查项通过 · Safari 27.3.1 · allPassed=True`，0 项 FAIL。

5. 成立：3 次连跑及全部回归跑完后，固定快照 SHA-256 完全未变、数值仍与文档一致，3 个新时间戳 JSON 均独立存在。
   - 全部 Safari 连跑、前端构建、Vitest、Playwright 跑完后复算固定快照 SHA-256 仍为 `6e4e29b8690475a05f46e4b15a426bea906ad75f37e2ee8fee5d487f39132e9c`（`SHA_UNCHANGED: True`），未被覆盖。
   - 用脚本逐项比对 JSON 与审计 §8.1、`DEV-0618` 文本：`generatedAt`、完整路径、`domMedianMs=2` / `domMaxMs=3` / `allDomUnder100ms=true` / `paintMedianMs=17` / `paintP95Ms=17`、`clickMedianMs=17` / `clickMaxMs=31` / `frameMedianMs=17` / `approxFps=58.4` / `slowFrameOver25Ratio=2.67`、`clickAttemptsUsed=1`、14 Tab 0 逃逸与 Escape 焦点归还 `BUTTON`「导入 URL」、26 业务页 / 23 重定向 / 5 legacy / 550 文本节点 0 违规 / 最小 `innerWidth=360` / 8 tabs 全部一致（12 组程序化断言全 True）。
   - 本轮新生成的 3 个独立时间戳 JSON 均真实存在且路径互不相同：
     - `.../safari-native-results-20270101-081849.json`（`generatedAt=2027-01-01T08:18:49+0800`，9/9，`domMaxMs=9`、`clickMaxMs=31`、`approxFps=60`、`slowFrameOver25Ratio=0`）
     - `.../safari-native-results-20270101-081914.json`（`generatedAt=2027-01-01T08:19:14+0800`，9/9，`domMaxMs=4`、`clickMaxMs=33`、`approxFps=60.8`、`slowFrameOver25Ratio=1.33`）
     - `.../safari-native-results-20270101-081938.json`（`generatedAt=2027-01-01T08:19:38+0800`，9/9，`domMaxMs=5`、`clickMaxMs=34`、`approxFps=59.2`、`slowFrameOver25Ratio=2.63`）
   - 3 轮 `domMaxMs`（4–9ms）均 <100ms，后续轮次性能瞬时值确实围绕快照波动而不改动快照本身，直接证明上一轮 reviewer 第 2 项「不成立」已根因闭合。

6. 成立：结果目录路径文本与性能口径说明准确，不再把结果目录写为字面 `/tmp/hotspot-safari-native/`。
   - 审计 §8 明确写「默认输出目录为 `Path(tempfile.gettempdir()) / "hotspot-safari-native"`（macOS 下解析为 `$TMPDIR` 下目录，本轮实际绝对目录 `/private/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native/`）」；`DEV-0618` 写明「输出 `tempfile.gettempdir()` 下的真实绝对路径」并给出 `/private/var/folders/...` 完整路径。审计 §8、§8.1 与 `DEV-0618` 均无字面 `/tmp/hotspot-safari-native/` 声称（`/tmp/hotspot-safari-native` 在本机亦不存在，`ls` 报 `No such file or directory`）。
   - `ls -ld` 实测验证：`/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native` 与文档所写 `/private/var/folders/m5/vtf5zzms4d74m83g6_8shx9h0000gn/T/hotspot-safari-native` 均真实存在（`drwxr-xr-x@`），系 macOS `/var` → `/private/var` 符号链接指向的同一目录。补充说明：审计 §8.2 第 202 行另提及 `5 轮对应 JSON 路径记录于 /tmp/safari-5x-stability.json`，经 `ls -la` 核实该辅助索引文件确实存在（1,002 B），它不是结果输出目录声明，不影响本项结论。
   - 性能口径：§8.1 明确写「性能项均为该次运行快照值，后续复跑数值会波动，以各自新生成的时间戳文件为准」及「性能指标口径说明」（区分 DOM 属性提交延迟与 rAF 绘制/动画均值受负载波动影响）；§11.2 表头标 `实测结果（固定快照口径）`；`DEV-0618` 标 `测试验证（本轮实测，固定快照）` 并在潜在风险中写明 rAF 均值随瞬时负载波动。DOM 反馈阈值明确为 `<100ms`（§8.1 断言标准「DOM 提交反馈全部 <100ms」、`DEV-0618`「20/20 <100ms」），且固定快照 `domMaxMs=3`、本人 3 轮 `domMaxMs=9/4/5` 均满足。

7. 成立：构建与最大 JS chunk 数字核对通过，`346.08` 错误写法零残留，当前值与实测精确一致。
   - 命令 `cd /Users/duke/Documents/hotspot/frontend && npm run design:demo:build`：exit 0；stdout `✓ 80 modules transformed.`、`✓ built in 540ms`；stderr 仅 npm notice，无 Vite chunk 警告（0 chunk 警告）。
   - 产物清单：12 个 `.js` chunk + 1 个 `.css`（+ `index.html`），与文档「80 modules，12 个 JS chunk + 1 个 CSS」一致；CSS `index-BG7mKZLr.css` Vite 打印 `116.42 kB │ gzip: 18.05 kB`（实测 `st_size=116415` B）与文档一致。
   - 最大 JS 文件：`assets/index-DAtxOxN8.js`（文件名 hash 与文档所写完全一致），Python `stat().st_size` 实测精确 **346068 B**（= **346.068 kB**），Vite 打印 **`346.07 kB │ gzip: 113.51 kB`**。
   - 审计 §7（第 137 行）与 §11.2（第 237 行）写 `346,068 B = 346.068 kB`、Vite `346.07 kB │ gzip: 113.51 kB`；`DEV-0618`（第 28 行）写 `346068 B = 346.068 kB`、Vite `346.07 kB`，gzip 113.51 kB——全部与实测精确一致。grep `346\.08` 在审计全文与 `DEV_LOG.md` 中均为 **0 命中**。
   - 耗时快照口径：审计 §7 构建行标「固定产物实测」、Playwright 行标「快照来源 `frontend/test-results/design-demo-report.json`；单次耗时随系统负载浮动」，§11.2 表头标「实测结果（固定快照口径）」，`DEV-0618` 测试验证块标「本轮实测，固定快照」。文档中的 616ms / 49.8s 为快照值，本人本轮实测构建 540ms、Playwright 55.4s 属正常负载波动，产物字节与 hash 完全复现。

8. 成立：设计演示 typecheck、guards 与 Playwright 回归全绿，`expected/unexpected` 精确为 24/0。
   - `cd frontend && npm run design:demo:typecheck`：exit 0（`tsc -p tsconfig.design-demo.json --noEmit`），0 error。
   - `npm run design:demo:guards`：exit 0，`Test Files 1 passed (1)`、`Tests 15 passed (15)`（1 个测试文件 `guards.test.ts`，含 SecNews工作台 命名与旧代号零残留守卫）。
   - `npx playwright test --config playwright.design-demo.config.ts`：exit 0，`Running 24 tests using 4 workers` → `24 passed (55.4s)`。读取本轮写出的 `frontend/test-results/design-demo-report.json`（已确认被 `.gitignore` 忽略）：`expected=24`、`unexpected=0`、`flaky=0`、`skipped=0`、`duration=55363.341ms`（即本轮实际耗时 **55.4s**）。chrome / chromium / firefox / webkit 四项目各 6 项全过。不要求与历史快照 49.8s 相同，通过数与 `expected/unexpected` 24/0 完全吻合。

9. 成立：生产代码零改动，生产 `tsc` 与 NAV4/AppShell 测试未漂移。
   - `git diff --name-only -- frontend/src backend`：空输出（零行）。仅 `frontend/package.json` 为已修改跟踪文件（审计 §2 声明仅增 5 个 `design:demo*` script），不在 `frontend/src` 内。
   - `cd frontend && npx tsc --noEmit`（生产 tsconfig）：exit 0，0 error。
   - `npx vitest run src/routes/__tests__/nav4_shell.test.tsx src/shell/AppShell.test.tsx`：exit 0，`Test Files 2 passed (2)`，`Tests 106 passed (106)`（`nav4_shell` 86 + `AppShell` 20，仅有既有 React `act(...)` stderr 提示，无失败）。

10. 成立：根级配置文件头注释、`澄光` 旧代号扫描及两个仓库一致性门禁全部通过。
    - `frontend/vite.design-demo.config.ts` 头注释为 `「SecNews工作台」独立设计演示配置`；`frontend/playwright.design-demo.config.ts` 头注释为 `SecNews工作台演示专用 Playwright 配置`；两文件内 grep `澄光` 均无命中（exit 1）。
    - `grep -rn "澄光" frontend/design-demo --exclude-dir=tests`：无输出，grep exit 1（空命中），非测试源码零旧代号残留。
    - 仓库根 `python3 scripts/generate_meta.py --check`：exit 0（`OK: ARCHITECTURE.md matches code`、`OK: AGENTS.md 数字一致性校验通过 (7/7 文档)`、版本一致性通过）。
    - 仓库根 `python3 scripts/generate_agent_docs.py --check`：exit 0（`OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`）。

11. 成立：本批文件集合可用明确公式复算为 61 个，外部非本批文件已正确区分。
    - 命令 `git status --porcelain --untracked-files=all`（复核收尾时执行，与本报告期间多次观测一致）原始行数 = **62 行**（5 行 ` M` 跟踪修改 + 57 行 `??` 未跟踪）。
    - 非本批外部文件识别：
      - `reviews/item43_review_2026-12-31.md`：在 porcelain 中出现 1 行（`??`，第 61 行），属用户原有未跟踪文件，非本批产物。
      - `reviews/v0.11.0-observation/*` JSON：外部定时任务生成的 Day-07 JSON（`day-07-2027-01-01.json`，08:01 生成）**已被 08:08 的观察窗提交 `42f5cb66` 提交进 git**（`git ls-files` 确认全部已跟踪，`git status` 对 `reviews/v0.11.0-observation/` 无任何未提交/未跟踪输出），因此**当前 porcelain 中 observation 相关行数为 0**。为防外部 cron 在复核间隙再写未提交 JSON，采用稳健公式将其显式归入非本批外部集合。
    - 明确公式：设 `P` 为上述命令原始路径集合（`|P| = 62`），非本批外部路径集合 `E = {reviews/item43_review_2026-12-31.md} ∪ {p ∈ P : p 位于 reviews/v0.11.0-observation/ 且为未提交外部产物}`，则 **本批文件集合 `B = P \ E`**。当前 `E ∩ P = {reviews/item43_review_2026-12-31.md}`（`|E ∩ P| = 1`），故 `|B| = 62 − 1 = 61`。即使外部 cron 后续新增 `k` 条 observation 未提交行，`raw` 变为 `62 + k`、`E` 也同步增加 `k` 条，`|B| = (62 + k) − (1 + k) = 61` 保持不变。
    - 本批 61 个文件分组核对：`frontend/design-demo/` 47 个（较 12-31 增 `app/brand.ts`）+ 根级 `*design-demo*` 配置 4 个 + 已修改跟踪文件 5 个（`.gitignore`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`frontend/package.json`）+ `docs/devlog/archive-*.md` 2 个（`archive-DEV-0603_DEV-0600.md` 与本轮拆分新增的 `archive-DEV-0604_DEV-0604.md`）+ 审计 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-31.md` 1 个 + 脚本 `scripts/check_design_demo_safari.py` 1 个 + 复核文件 `reviews/B-UI-REDESIGN-DEMO-2026-12-31.md` 1 个 = **47+4+5+2+1+1+1 = 61**（与 12-31 的 58 相比恰好 +3：`brand.ts`、Safari 脚本、第 2 个 DEV_LOG 拆分归档）。
    - 附带非阻断观察（不影响上述实测计数）：审计 §2（第 28 行）与 §7（第 141 行）两处写「最终工作区累计数见 §11.3 实测」，但当前审计文件共 240 行，止于 §11.2 表格，**尚无 §11.3 小节**；建议主流程追加复核记录时顺手补实 §11.3 或修正交叉引用。

12. 成立：确认报告只追加到已有 `reviews/B-UI-REDESIGN-DEMO-2026-12-31.md`（不新建文件）时本批文件数保持不变。
    - 实测 `reviews/B-UI-REDESIGN-DEMO-2026-12-31.md` 已存在（20,290 B，内容为 2026-12-31 首轮 13 项复核报告），且已作为 `?? reviews/B-UI-REDESIGN-DEMO-2026-12-31.md` 出现在当前 62 行 porcelain 中，已计入本批 61 个文件集合 `B`。
    - 集合论验证：因为该路径 `p_report` 已满足 `p_report ∈ B` 且 `p_report ∈ P`，仅向该文件末尾追加文本而不新建任何文件时，`git status --porcelain --untracked-files=all` 的路径集合不变——原始行数仍为 `62`，非本批外部集合不变，本批文件集合大小仍为 `|B ∪ {p_report}| = |B| = 61`。工作区也不会因 `frontend/test-results/` 或 `frontend/dist-design-demo/` 新增未忽略文件（二者已分别经 `git check-ignore` 验证命中 `.gitignore` 第 158、106 行）。
    - 本人严格遵守只读 reviewer 约束，**未亲自向该文件写入或追加任何内容**，亦未在 `reviews/` 新建本二次复核文件；上述追加动作留待主流程执行，按现有工作区状态执行后本批文件数确定保持 **61** 不变。

## 独立复算关键数字汇总

| 核对项 | 本人独立实测值 | 文档/要求值 | 是否一致 |
|---|---|---|---|
| Safari 固定快照路径 / `generatedAt` | `.../hotspot-safari-native/safari-native-results-20270101-081542.json` / `2027-01-01T08:15:42+0800` | 同左 | 一致 |
| 固定快照跑前 / 跑后 SHA-256 | `6e4e29b8690475a05f46e4b15a426bea906ad75f37e2ee8fee5d487f39132e9c`（前后相同） | 不被覆盖、保持一致 | 一致 |
| 快照核心指标（`domMaxMs` / `clickMaxMs` / `approxFps` / `slowFrameOver25Ratio`） | `3ms` / `31ms` / `58.4` / `2.67%`（另 `domMedianMs=2ms`） | 与 §8.1、`DEV-0618` 完全相同 | 一致 |
| 本人连跑 3 次 Safari 脚本（exit / 通过组数 / `domMaxMs`） | 3 次均 exit 0；3 次均 9/9；`domMaxMs` = 9 / 4 / 5ms | 3 次 exit 0 且 9/9，`domMaxMs < 100` | 一致 |
| 3 次新时间戳 JSON | `20270101-081849` / `081914` / `081938` 各自独立存在；`safaridriver` 无残留 | 不覆盖历史、进程会话清理 | 一致 |
| 结果目录与 ruff | `tempfile.gettempdir()` → `/var/folders/.../T/hotspot-safari-native`（`realpath` = `/private/var/...`）；ruff `All checks passed!`（exit 0） | 非字面 `/tmp`，ruff 通过 | 一致 |
| 演示构建与最大 JS chunk | exit 0，540ms（快照 616ms），80 modules，12 JS + 1 CSS，0 chunk 警告；`index-DAtxOxN8.js` `st_size=346068` B = 346.068 kB，Vite `346.07 kB │ gzip: 113.51 kB`；`346.08` 零残留 | 与 §7、`DEV-0618` 精确一致 | 一致 |
| 演示 typecheck / guards | typecheck exit 0；guards 15 passed / 0 failed | exit 0；15 passed | 一致 |
| Playwright（4 项目） | 24 passed（本轮 **55.4s**，JSON `duration=55363.341ms`），`expected/unexpected` = **24/0**（flaky 0、skipped 0） | 24 passed，`expected/unexpected` 24/0 | 一致 |
| 生产隔离基线 | `git diff --name-only -- frontend/src backend` 为空；生产 `tsc --noEmit` exit 0；NAV4+AppShell 2 files / 106 passed | 零 diff、tsc 0 错、106 passed | 一致 |
| 配置注释 / 旧代号 / 仓库门 | 两配置头注释均为 `SecNews工作台`；`澄光` grep 空（exit 1）；`generate_meta.py --check` 与 `generate_agent_docs.py --check` 均 exit 0 | 全部通过 | 一致 |
| 本批文件数 | porcelain 原始 **62** 行 − 非本批 `reviews/item43_review_2026-12-31.md` **1** 行（observation 当前未提交行 **0**）= 本批 **61** 个；只追加既有报告后仍为 **61** | 明确公式且追加不增数 | 一致 |

## 总结论

本轮 12 项分项复核中：**12 项成立，0 项不成立，0 项无法判定**。

上一轮增量 reviewer 提出的 3 项「不成立」均已由本人独立验证根因闭合：
1. **Safari 脚本连跑 flaky 已消除**：`activate_window()` 会话启动及每次点击前调用、`click_until` 最多 3 次按目标状态达成驱动点击并记录 `clickAttemptsUsed`、预热点击 `tabA` 使 20 次交替循环首击即选相反 Tab 消除 DOM 空操作，叠加 MutationObserver 测 `aria-selected` 并断言 `allDomUnder100ms` 与 `domMaxMs < 100`；本人连续 3 次运行全部 exit 0、9/9 通过（`clickAttemptsUsed` 均为 1，`domMaxMs` 4–9ms），且跑后无 `safaridriver` 进程残留。
2. **快照覆盖与 `$TMPDIR` 路径问题已闭合**：每次生成独立 `safari-native-results-<YYYYMMDD-HHMMSS>.json` 不覆盖历史时间戳文件；本人连跑 3 次及全部回归后，文档引用的固定快照 SHA-256（`6e4e29b8…132e9c`）分毫未变、指标与审计 §8.1 和 `DEV-0618` 逐项一致；§8、§8.1 与 `DEV-0618` 均正确写明 `tempfile.gettempdir()` / `$TMPDIR` 及经 `ls -ld` 验证存在的真实绝对目录，并明确性能为快照瞬时值、后续波动、DOM 阈值 <100ms。
3. **chunk 数字与耗时口径已修正**：最大 JS `index-DAtxOxN8.js` 实测精确 `346,068` B（346.068 kB）、Vite `346.07 kB`，审计 §7 与 `DEV-0618` 已无 `346.08` 残留；构建与 Playwright 耗时在 §7、§11.2 及 `DEV-0618` 均已标明快照口径，本人复跑字节、hash、模块与 chunk 数完全复现。

非阻断提醒（不影响上述 12 项结论）：审计 §2 与 §7 引用的「§11.3 实测」小节目前尚未写入文件，主流程将本报告追加到已有 `reviews/B-UI-REDESIGN-DEMO-2026-12-31.md` 时可顺带补齐或修正该交叉引用（按只追加既有文件、不新建文件方式落盘后，本批文件数保持 **61** 不变；若为该补充修改已计入本批的审计文档本身，文件数同样不变）。

</details>
