# DEV_LOG 归档：DEV-0471 ~ DEV-0469

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-05 10:43 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0471] V9-B3 前端重构：资讯雷达页（采集轮询 + 雷达带四块）+ B2 悬空 token 回归修复

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 3/7：V9-B3）+ 上一批缺陷修复；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决（NAV4 / 分批增量 / V9 暖纸+lime / 改写亮色 `:root` / V9 左侧栏壳 / **自冲突以 demo 为准**），把 `/`（data 层，资讯雷达）页面按 demo `page-intel` 落地。
- **交付内容（真实 API 接线，无 localStorage mock）**:
  1. **采集源异常提示条** `FeedSourceAlert()`（新文件 `frontend/src/components/sentinel/feed/FeedRadar.tsx`）— 消费 `usePipe()` 快照的 `dead`/`stale` 源数，异常时才渲染；右侧 ghost 按钮只调 `reload()`（重拉 `/api/pipeline/status`），**不触发采集**。
  2. **雷达带双卡** `FeedRadarOverview()` — 左「核心信号」暗墨卡（`--sn-inv` + LIVE 心跳 + 头条标题 + `.sn-primary-btn` 跳 `/deep/hotspot/:id` + `trackInterest(id,'view')`）；右「今日收录」lime 卡（eyebrow `TODAY'S INTAKE` / 单一 `.sn-radar-num` / `今日新增情报，N 条待判断` / 7 日柱条 / 圆钮跳知识库）。数据源 `/api/secnews/stats` + `/api/digests?limit=100`（`api/knowledge.ts` 新增 `listDigests`）。
  3. **今日闭环进度** `.sn-daily-progress` — 五步 chip（raw / refine / link / structure / publish），计数取 `pipe.funnel`（**数组**，按 `stage` 定位 `kl:*`），缺数据时降级为源/队列派生值。
  4. **监管雷达** `FeedRegRadar()` — `listHotspots({intel_domain:'compliance_regulatory', time_range:'7d', limit:3})` 三卡；点击卡内按钮切 `intelDomain` 筛选并滚到 feed。空态用 `.sn-reg-empty` 虚线卡，不渲染假数据。
  5. **资讯页轮询**（owner 前序裁决「资讯页做轮询」）— `setInterval(ms = max(collectMinutes,1) × 60_000)`，回调只读三件事：`refetch()` + `invalidate('feed:')` + `reloadPipe()`；用 `readRefreshRef` 持最新闭包，effect 仅随 `collectMinutes` 重建，避免每渲染重置定时器。**严格遵守 DEV-0167 自激禁令**：轮询路径绝不出现 `triggerRefresh` / `POST /api/refresh`，采集只在用户显式点「立即采集」时发生。
  6. **渲染门** — 雷达带仅在 `mode !== 'scan'` 渲染：精选模式主列数据源是 `/api/hotspots/picked`，而雷达带取自 24h 语料 feed，混排会让「核心信号」与精选列表自相矛盾。
- **demo 保真修正 4 项**（对照 demo 原文回改）：按钮文案「查看 AI 解读 →」；radar 卡 eyebrow + 单一 `.sn-radar-num`（曾误做双数字）；监管卡 `.slice(0, 3)` 兜底；标题层级 `<h3 class="sn-signal-title">`（曾误用 h1）。
- **生产代码缺陷修正 1 项**：日界判定原用 UTC `toISOString()`，本地 00:00–08:00 会把「今日」算成昨日 → 改 `localDateKey()`（本地 Y-M-D），`test: 'feed:digests-today'` 用例锁定。
- **⚠ B2（commit `8fd5aba`）悬空 token 回归 — 本批最重发现**：
  - **成因**：CSS 自定义属性引用**未定义名** = guaranteed-invalid，消费处 `border:1px solid var(--sn-line)` 触发 invalid-at-computed-value-time → `border-color` 退化为 initial（`currentcolor`），`background` 退化为初值。**jsdom 不求值 CSS 变量**，故 tsc / vitest / vite build / generate_meta 四门全绿也照不出来 —— B2 的 4 道门是假阴性。
  - **取证**：本会话自建「无 fallback 的 `var()` 引用必须有定义」审计器（walk `.css`，收集 `--x:` 定义集 vs `var(--x)` 引用集，`var(--x, fallback)` 视为合法跳过）。首轮 `FILES: 11 / DEFINED: 251 / USED: 166 / **DANGLING: 23**`。
  - **修复范围（`frontend/src/shell/shell.css`）**：转发块 5 项目标名改回 tokens.css 既有令牌 —— `--sn-line→--line`、`--sn-line-strong→--line-strong`、`--sn-mint-dim→--mint-dim`、`--sn-mint-soft→--mint-dim`、`--sn-red-dim→--red-dim`；`--sn-cat-fin→--color-finance`、`--sn-cat-sec→--color-security`（B2 曾写成 `--cat-finance` / `--cat-security`，tokens.css 无此名）。
  - **删除 7 项空壳**（B2 引入且**零消费者**、L1 无对应色）：`--sn-blue-dim` / `--sn-cyan` / `--sn-gold` / `--sn-cat-trend` / `--sn-cat-gov` / `--sn-cat-vuln` / `--sn-cat-enterprise`。
  - **恢复 2 项被 B2 删掉的别名**（消费者仍在）：`--sn-cat-vc→--color-startup`、`--sn-cat-git→--color-github`（`sentinel-graph.css:75/76` 各 1 处消费）。
  - **整块 paper 主题覆盖此前全部 IACVT**：`--paper-accent` / `--paper-ink` / `--paper-accent-line` / `--paper-tag-bg` / `--paper-tag-line` 五个名字 tokens.css **从未定义**（`git show 8fd5aba~1` 对照：shell.css 与 index.css 均无）→ 改转发既有令牌：暖纸红 = paper 主题 `--red`(#BE3426)、反白文字 = `--text-on-color`、透明底/描边 = `color-mix(in srgb,var(--red) 12%|34%,transparent)`。
  - **修复后复跑**：`FILES: 11 / DEFINED: 246 / USED: 148 / **DANGLING: 2**` —— 剩余 2 项为 index.css 历史债（`--layer-color` L182、`--layer-accent` L197，非 B2/B3 引入、不在本批守卫范围，见挂账）。
  - **消费者体量（修复影响面，`.css` 内 `var(--NAME)` 计数）**：`--sn-line` 74 / `--sn-line-strong` 55 / `--sn-accent` 19 / `--sn-mint-dim` 15 / `--sn-red-dim` 5 / `--sn-cat-fin` 5 / `--sn-mint-soft` 3 / `--sn-cat-sec` 1 / `--sn-cat-vc` 1 / `--sn-cat-git` 1。即 B2 回归一次性影响 **>170 处**边框/底色/分类色消费。
- **机械化守卫（防同类漂移复发）**：新增 `frontend/src/shell/shell-tokens.test.ts`（2 用例）——① 检查域非空（路径规则失效时不得静默通过：`allCss > 5` 且 `checked >= 3`）；② 检查域（`shell/*.css` + `components/sentinel/*.css`）内「无 fallback 的 `var(--x)` 引用」必须全部有定义，`expect(dangling).toEqual([])`。定义域为 src 下全部 `.css`。
- **执行侧设计判断 / 偏离（Rule 12 fail loud，不与「以 demo 为准」折中）**：
  1. **`.sn-primary-btn` 白字偏离**：demo 全局 `button{color:inherit}` + `.signal-card{color:white}` → `.signal-bottom .btn` 层叠结果**只有 lime 底 + lime 描边，无 color 覆写** → 白字压 `#c5f04b` 对比度 ~1.6:1（不可读，且该块 `@media` 与后续 refinement 均未改色）。取 demo 同族 `.btn.lime{color:var(--ink)}` 的意图落 `--sn-lime-ink`(#17221d)，对比 ~12:1。**这是对 owner「以 demo 为准」裁决的一处可见性例外**，请 owner 复核。
  2. `.sn-primary-btn` 几何按 demo `.btn` 基础层（`padding 11px 16px` / `border-radius 9px` / `font-size 12px` / `font-weight 650` / `min-height 40px` / `gap 8px`）实现；改前为 `8px 13px / 8px / 11px / 600`。
  3. **demo 字面色 → 既有令牌近似映射**（遵守「V9 令牌为唯一 tokens 源」+ Rule 2/3 不自行扩令牌）：源告警 amber 族 `#fff2dc/#e8cf9f/#805f24` → `--sn-amber-dim` + `color-mix(--sn-amber 40%, --sn-line)`；完成态 green 族 `#edf4e5/#cdddbb/#8ea279` → `--sn-mint-dim` + `color-mix(--sn-mint 38%, --sn-line)`；灰系 `#6f7b66/#88917f/#93a197/#8d9b91` → `--sn-ink-2 / --sn-ink-3`。
  4. demo 暗墨卡/雷达卡的渐变 → **纯色**（`--sn-inv` / `--sn-lime`），装饰圆环用 `color-mix` 描边 + `box-shadow` 环复刻。
  5. demo 圆角为散值（4/5/7/8/9/10/11/12/16）无正典：主卡按 demo **字面 16px**（与 B1 `--radius-lg` 同值但走字面，避免任意值语义漂移），其余几何按 demo 字面值内联。
  6. demo 9px 小字 → 抬到 **10px 下限**（Stage1 可读性 `--text-min`），保留 meta 小字观感但不低于既有可读性门。
- **F5 双视角独立复核（`reviews/V9-B3-A.md` 层叠复算 / `reviews/V9-B3-B.md` 删除行与回归面）→ 4 项修复**：
  1. **`.sn-ghostbtn` / `.sn-primary-btn` 几何误判（A 视角 #6 + N-1，主会话复算证实）**：demo L82 DOM 实为 `<button class="btn small">查看 AI 解读</button>`，生效几何 = `.btn` 基础被 `.btn.small`(L10: `padding 8px 11px` / `font-size 11px`) 与 L55 顶层后置 `.btn.small{min-height:34px}` 覆写；首版误按基础 `.btn`（`11px 16px` / `12px` / `min-height 40px`）。已回改两条规则，注释同步写明 `btn small` 来源与「44 处 vs 25 处」DOM 计数依据。
  2. **白字偏离对比度数值更正**：注释原写「~1.6:1」→ 独立复算 **1.32:1**（`#17221d` = **12.42:1**），A 视角与主会话两次计算一致。
  3. **守卫只判全局定义、判不出跨作用域借用（B 视角 #B2）**：`--sn-bg-panel`（9 处）/ `--sn-sans`（3 处）只定义在 `.settings-shell` 块内，在 `.sentinel` 下依旧 IACVT。修法 = `shell.css` 转发块补齐 `--sn-bg-card`/`--sn-bg-panel`/`--sn-sans`（不动 12 处消费点），并给 `shell-tokens.test.ts` **新增第 3 用例**「`.sentinel` 作用域的 `--sn-*` 必须由 shell 层转发定义」——按来源文件收口，杜绝借名。
  4. **轮询 DEV-0167 红线无测试锁（B 视角 #B1，变异验证）**：`SentinelHomePage.test.tsx` 新增「满一个采集周期 → 只读重拉、0 次 POST /api/refresh，卸载后不再重拉」；**变异测试实证**：把轮询回调插入 `void refresh()` 后该用例唯一变红（1 failed / 32 passed），恢复后 33/33 绿。
  5. `.gitignore` 补 `/_v9shots/` + `workspace/tmp_*`（B 视角 #B3：3.7MB 截图与一次性脚本此前可被误入库）。
  - A 视角其余 9 条成立（壳层六值 232/60/1240/`28px 32px 48px`/14px/20px、无 560 壳层档、`.btn.lime{color:var(--ink)}`、`--signal-bottom .btn` 无 color 覆写 → 白字结论成立、三主题令牌齐备）；B 视角门禁复跑 116 files / 791 tests 与声称逐项一致，`.wb-cards` 未删 / `.sn-radar-num-sm` 全仓不存在（diff 伪影结论成立）。
  - 两份复核均指出的**诚实偏差**：`--sn-cat-fin` 消费者数为 5（DEV_LOG 前文写 1，采信派单序列误差）；审计器 USED 148 vs B 复算 146（差异 = 未跳注释行）。
- **四门证据（2026-12-03 复跑，含本批 shell.css / sentinel.css / 守卫 / 测试改动）**：`npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 116 passed (116) / Tests 793 passed (793)**，0 失败 0 跳过；`npx vite build --logLevel error` exit 0（仅 browserslist 数据 6 个月旧提示，非错误）；`python3 scripts/generate_meta.py --check` → OK（56 jobs / 19 collectors / 93 routers / 147 services / 73 core_routers，7/7 文档数字一致，版本一致）。
- **挂账（不阻塞本批）**：
  1. index.css `--layer-color`(L182) / `--layer-accent`(L197) 两个悬空引用（历史债，非 V9 批次引入）→ 待独立小批清理，或纳入守卫时一并修。
  2. 浏览器像素取证（≤900 侧栏抽屉开合、560 档 topbar 单行、三主题实际观感）仍受内置 browser guest 不可用（`Browser is not ready`）阻塞 → B3 无像素证据，仅有源码层叠复算证据。
  3. `.sn-progress-chip` 等次级几何由 A 视角按 demo 层叠值复核通过（`128px` 等未被判不成立）；`.sn-source-alert` 的 `#fff2dc/#e8cf9f/#805f24` 走令牌近似映射属已登记偏离（§执行侧设计判断 3）。
- **关联文件**: `frontend/src/components/sentinel/feed/FeedRadar.tsx`（新）· `FeedRadar.test.tsx`（新，13 用例）· `frontend/src/shell/shell-tokens.test.ts`（新守卫，3 用例）· `frontend/src/shell/shell.css`（转发块 + paper 覆盖块 + 作用域补转）· `frontend/src/components/sentinel/sentinel.css`（V9-B3 段 + `.sn-primary-btn` / `.sn-ghostbtn`）· `frontend/src/components/sentinel/SentinelHomePage.tsx` / `.test.tsx`（轮询红线锁）· `frontend/src/api/knowledge.ts` · `.gitignore`
## [DEV-0470] V9-B2 前端重构：NAV3 反转为 NAV4 四菜单 + V9 232px 暗色侧栏壳（bandnav 退役）

- **时间**: 2026-12-02
- **类型**: 前端壳层重构（批 2/7：V9-B2）+ 设计裁决落地；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「参考附件对整个前端进行重构」（附件 `docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip`）+ AskUserQuestion 两批六项裁决。
- **owner 六项裁决（不得折中，Rule 7）**:
  1. **NAV4 四菜单**：`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置 —— owner **主动否决**工程侧「保持 NAV3」推荐，反转 2026-12-01 R4（DEV-0445）；
  2. **分批增量改造现有 app**（复用现有组件 + 真实 API，每批过四门），不新建平行 app；
  3. **视觉基调 = V9 暖纸 + lime**，V9 令牌为前端唯一 tokens 源；
  4. **令牌落点 = 改写默认亮色 `:root`**（`paper` 保留编辑部暖红、`dark` 保留夜巡）；
  5. **壳形态 = 全量迁移 V9 232px 暗色左侧栏**（+ 60px sticky topbar + 内容 max-width 1240px = demo 桌面**层叠生效**档，见本条「V9-B2 二次更正」）—— 同时**推翻** 2026-09-10「左侧 AppNav 物理删除不得复活」条款；
  6. **PRD/demo 自冲突项以 demo 为准**（lime `#c5f04b`、壳层断点 1150/900/850/560、设置二级 8 项、保留 9–11px meta 小字）。
     **「以 demo 为准」的操作性定义（本条固化）**：= demo 在桌面视口（1440px）下**实际渲染出来的层叠结果**，**不是**文件里最早出现的那组声明。
- **执行侧 3 项设计判断（在已锁框架内，本条显式留痕）**:
  1. **bandnav 独立条退役 → 二级导航渲染在 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（原判断已被 demo 原文证伪并反转，Rule 12 fail loud）**：本条先前记录的「demo 显示二级项渲染在活动一级项下方侧栏内 `.sn-subnav`」**不成立** —— 重解包 `docs/sentinel-v9-linked-demo.zip` 实测 `index.html` L64-73，侧栏只有 4 个 `.navitem`（3 个 `.main-nav` + 设置），**无任何二级项**；demo 的二级导航是页内 `.work-tabs` / `.hub-tabs` / `.settings-nav`。按 owner 裁决 6「以 demo 为准」改判：**侧栏只承载一级 4 入口**，二级域导航进主列 topbar 之下 `.sn-subtabs`；`.bandnav` markup/样式删除，`BANDNAV_DEFS` 重命名 `SUBNAV_DEFS` 复用（四键 3/3/5/2 = 13 条）；连带**功能移除** `readBandnavCollapsed`/`writeBandnavCollapsed` 与用户偏好键 `bandnav-collapsed`（demo 无折叠；旧值不再读写、不做迁移 —— 属可感知行为删除）。
  2. **管道心跳换位置不丢内容**：原 `.pressbar` 通栏 → 侧栏底部 `.sn-system-card`；`PipeBar.tsx` 组件保留，5 项指标（管道状态/源在线/今日收录/管线漏斗/队列）全部不丢，「今日收录」标签→紧邻兄弟值节点的结构契约不变（`AppShell.test.tsx` 已锁）。
  3. **断点策略 additive**：`tailwind.config.js` 用 `screens.extend` 新增 `sn-lg/sn-md/sn-sm = 1150/900/560`，**不覆盖** Tailwind 默认断点 —— 避免存量 233 组件 `lg:`/`md:` 漂移。demo 壳层实测档位（层叠复算）：`1150` = 收窄档（L21 + L57）、`900` = 侧栏转 off-canvas 抽屉档（L57）、`850` = topbar 内边距/面包屑隐藏档（L22，**只在 shell.css 内部使用，不作为 JSX 实用类档位**）、`560` = 内容级紧凑档（demo 该档**无壳层尺寸规则**，仅隐藏 `.notification`）。
- **与既有守卫的硬冲突（同批改写，禁止静默漂移）**: `routes/__tests__/nav4_shell.test.tsx` 原为 NAV3 口径，NAV4 + 侧栏化会命中 5 组断言 —— ①`not.toMatch(/layer: 'knowledge',/)`；②`not.toMatch(/\n  knowledge: \[/)`（BANDNAV_DEFS 四键）；③chips ≤10（新口径 `SUBNAV_DEFS` 四键 3/3/5/2 = 13 条，改为「侧栏一级恒为 4」+「按层显式清单断言」）；④`className="masthead"`/`bandnav`/`pressbar` markup 断言；⑤`max-w-[1580px]` → `max-w-[var(--shell-w)]`（=1240px，单一来源）。全部与代码同批反转，理由记录于此。
- **本批不动**: 路由树（`/action` `/deep` `/report` `/cases` `/judge` 等直达保留）、`menuOf()` 的路径前缀覆盖（`/knowledge` 系列页归属由 work → knowledge）、真实 API 接线（禁止 localStorage mock 顶替）、四态主题轮换意图链。
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§壳形态与一级导航再裁决）· `frontend/src/AGENTS.md`（硬规则 0 重写）· `AGENTS.md` L3 · `CLAUDE.md` L7/L47/L116 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §V9-B2 · `frontend/src/shell/*` · `frontend/src/routes/__tests__/nav4_shell.test.tsx` · `frontend/src/shell/AppShell.test.tsx` · `frontend/tailwind.config.js`
- **验证（四门，二次更正回改后复跑 2026-12-02，命令原文 + 结果）**:
  1. `cd frontend && npx tsc --noEmit` → exit 0，0 错误；
  2. `cd frontend && npx vitest run` → **Test Files 114 passed (114) / Tests 776 passed (776)**，0 失败 0 跳过（基线 768 + 新增 8：`nav4_shell` V9 壳形态 describe、`AppShell` knowledge chips / 一级恒 4 / 窄屏抽屉 / chip 唯一化 / 嵌套 `/action/events` / 子路径回退）；
  3. `cd frontend && npx vite build --logLevel error` → 通过，`du -sh dist` = **1.8M**（与基线同体积）；
  4. `python3 scripts/generate_meta.py --check` → `OK: ARCHITECTURE.md matches code (56 jobs / 19 collectors / 93 routers / 147 services / 73 core_routers)` + AGENTS.md 数字 7/7 + 版本一致性（本批无后端改动，注册数不变）。
- **本批修掉的两个真实缺陷（非测试措辞问题）**:
  1. **壳网格选择器与 DOM 不匹配**：`shell.css` 写 `.sentinel .sn-shell{display:grid;grid-template-columns:…}`（后代），而 DOM 是同一元素 `<div className="sentinel sn-shell">` → 后代永不命中，**侧栏网格布局与 ≤850px off-canvas 降级全部静默失效**。改复合选择器 `.sentinel.sn-shell{}`（基线 / 1150px / 900px 三处），并在 `nav4_shell.test.tsx` 加正向断言锁死复合写法（`.sentinel.sn-shell{display:grid;grid-template-columns:232px`）。
  2. **二级导航父子双亮**：`chipIsCurrent()` 前缀匹配 + `MenuNav` 首个 `find()` 匹配，使 `/knowledge/graph` 同时点亮「知识总览」与「图谱」（`/action/events` 同病），面包屑停在父项。改为**最长（最具体）匹配唯一 current**，未落任何 chip 的子路径（`/knowledge/canvas`）回退点亮父项；新增 3 条行为用例锁定「`.current` 数量 = 1」。
- **守卫测试同步改写（与代码同批）**: `nav4_shell.test.tsx`（NAV4 四菜单/侧栏类名/断点/抽屉/SUBNAV_DEFS 按层 3/3/5/2 显式清单/断点反向锁（正向锁 1150/900/850/560 四档 + 反向锁死值 `236px`/`200px`/`--sn-topbar-h:62px` + `not.toMatch(/max-w-\[(1580|1500)px\]/)`）/埋点）、`AppShell.test.tsx`（sn-subtabs describe 重写，删 A7 折叠偏好用例与 `bandnav-collapsed` 断言）、`PageLayout.test.tsx`（`div.sentinel.sn-shell` + `aside.sn-sidebar` + `section.sn-system-card`，nav 恰 2 条）、`SentinelActionPage/WorkbenchPage.test.tsx`（`.nv.active` → `.navitem.active`）、`SentinelHomePage/SentinelGraphPage.test.tsx`（`PIPELINE LIVE` → `采集管道 / PIPELINE`、`.closest('.nv')` → `.closest('.navitem')`）、`frontend/src/AGENTS.md` 规则 0（修正历史留痕行 `/secnews/knowledge|analyze`→**knowledge** 的文档漂移，新增 chip 唯一化纪律）。
- **V9-B2 二次更正（2026-12-02，权威层叠复算）**: 本条曾有一段「V9-B2 收口更正」把壳数值改成 **236 / 72 / 1500**，理由是「demo 桌面基础档 L9/L10 = 236/72/1500，而 232/60/1240 是 @media(max-width:560px) 手机档」。**该更正方向错误**，本段为最终结论；首轮实现（232/60/1240）本来就正确。
  - **错误根因（取证方法缺陷，不是 reviewer 判断缺陷）**: 首轮 F5 reviewer 判「壳形态与 demo 桌面基础档一致」**不成立**（该结论本身与第二轮 reviewer 一致），但主会话当时用来自写的 python 解析器复核层叠时，**`@media` 花括号栈 pop 逻辑有缺陷** → 行级 media 上下文发生 stale 泄漏，使 demo **L24–L59 全部规则被误挂在 `@media(max-width:560px)` 下**，于是把 L55 当成手机档、把 L9/L10 当成生效值，方向改反。
  - **本轮修复的取证方法**: 重写解析器（递归花括号 + per-level media 栈 + 行内花括号自平衡校验），落盘 `/tmp/v9cascade.py`；复现命令
    `cd /tmp && rm -rf v9x && unzip -o -q /Users/duke/Documents/hotspot/docs/sentinel-v9-linked-demo.zip -d v9x`
    → 解析结果 `style content starts at line 6, length 62353` / `total rules parsed: 846`；按 **W=1440 过滤 media 条件 + 源顺序累加**取生效值，实证 demo L54–L57 均为**顶层（`media=[]`）或各自独立 media 包裹**的 refinement 块。
  - **demo @1440 层叠生效基线（回改目标，非「最早出现的那组声明」）**:

    | 项 | **生效值** | 被顶掉的死声明 |
    |---|---|---|
    | `.sidebar` width / `.app` grid | **232px** | L9/L22 的 `236px`、L21 的 `200px` |
    | `.sidebar` padding | `26px 18px 18px`（@1150 → 左右 12px） | — |
    | `.topbar` height | **60px** | L9 的 `72px`、L22 的 `62px` |
    | `.topbar` padding / gap | `0 38px` / `20px` | @1150 → `0 24px`；@850 → `0 18px` / `gap 12px` |
    | `.content` | **`max-width:1240px` + padding `28px 32px 48px`** | L10 的 `1500px` / `34px 38px 50px`；@1150 → `24px`；@900 → `22px 18px 80px` |
    | `.navitem` font-size | **14px** | L9 的 `13px` |
    | `.navitem.main-nav` | `margin-bottom:5px`（**顶层**，非 media） | — |
    | `.breadcrumb` | `display:flex` 默认可见 | 仅 @850 `display:none` |
    | `.searchbox` | 胶囊 `width:310px` + `background:var(--paper)` + `border-radius:9px` | @1150 → 230px；@850 → `width:auto;flex:1` |
    | 抽屉档 | **≤900px** off-canvas（L57） | L22 @850 同效但更窄 |
    | @560 壳层档 | **不存在**（仅 `.topbar .notification{display:none}`） | — |

  - **据此回改的代码（同批）**: `shell.css`（`--sn-topbar-h:60px`、壳网格 `232px`、`.navitem{font-size:14px}` + 新增顶层 `.navitem.main-nav`、`.sn-crumb` 由「默认隐藏 + ≥851 显示」反转为「默认可见 + @850 隐藏」、`.cmdbar` 胶囊化、响应式重写为 1150/900/850/560 四档并**删除** `@media(min-width:851px)` 块）、`tokens.css:75 --shell-w: 1240px`、`tailwind.config.js`（`sn-md` 850→900）、`sentinel.css:65/257`（硬编码 `1240px` → `var(--shell-w)`，收口单一来源）、`nav4_shell.test.tsx` 正向/反向锁整体重写。
  - **本轮新发现并修掉的测试缺陷**: `--shell-w` 用例的反向锁原写 `\.sentinel \.layout\{[\s\S]*?max-width:1240px` —— `[\s\S]*?` 会**跨规则**吞到文件末尾命中 `sentinel.css` 的 `@media (max-width:1240px)` 断点而误报。改为 `[^}]*` 把范围锁在规则块内。
  - **附带收益**: 新写的顶层 `.navitem.main-nav{margin-bottom:5px}` 修掉 reviewer 指出的「`main-nav` 类渲染但壳层无对应规则」瑕疵（该规则在 demo 属**顶层** refinement，非 @560 档）。
  - **教训固化**: ① `@media` 不提升特异度，同特异度按源顺序后者胜出 —— 「文件里最早出现的声明」不等于生效值；② 不接受 reviewer 数值结论而不复算自己的解析方法（首轮与第二轮 reviewer 都判「236/72/1500 不是生效值」，主会话的 stale-stack 解析器是唯一错源）。
- **V9-B2 三次更正（2026-12-02，F5 第三轮复核后）**: 第三轮无上下文只读 reviewer（视角限定「CSS 层叠数值正确性」）返回**部分成立** —— 第 1 步 demo 取证 **10/10** 与本条生效基线表一致（含 232/60/1240），但指出 2 项「已声明未落地」+ 1 条越界测试锁 + 4 处文档表述瑕疵。逐条自行复算结果如下。
  1. **`.topbar` gap `12px → 20px`（成立，已修）**：`shell.css` 顶层写 `gap:12px`，而自有解析器实证 demo @1440 `.topbar{gap:20px}`（L9 顶层声明，L54–L56 refinement 块**未覆盖** gap；`gap:12px` 只出现在 demo `@850`）→ 属照抄了 media 内的收窄值。修复后 @850 块内 `gap:12px` 由空操作恢复为有效覆盖。
  2. **`.content` padding `28px 32px 48px` 未落地（成立，已修）**：基线表已记录生效值，但代码零命中（`grep -rn "28px 32px 48px" frontend/src` 修复前 0 匹配）。demo `.content` 在本机壳无单一等价元素，padding 由**两个页级容器**承载：sentinel 域页 = `components/sentinel/sentinel.css` 的 `.sentinel .layout`（`24px 32px 64px` → `28px 32px 48px`）；工具页 = `components/PageLayout.tsx` 的 `.tool-main` Tailwind 类（`px-4 sm:px-6 pt-4 pb-16` → `px-4 sm:px-8 pt-7 pb-12` = 32/28/48px）。`.sn-body` 保持无 padding（对应 demo `.content` 外层）。
  3. **本批误删 `.sentinel .tool-main` 排版规则（自查发现，reviewer 未识别，已恢复）**：`git show HEAD:frontend/src/shell/shell.css | grep -n "tool-main"` → HEAD 存在 `46:.sentinel .tool-main{font-family:var(--font-mono);font-size:var(--body-fs,13px);line-height:var(--body-lh,1.65)}`，工作区 0 命中 ⇒ 二次更正重写壳时**误删**，造成工具页丢失等宽字体与 `--body-fs/--body-lh` 复位（可感知排版回归），并使 `tokens.css:497` 注释指向落空。已原样恢复，并在 `nav4_shell.test.tsx` 加正向锁。
  4. **越界断言 :403 改造（成立，已修 + 变异自证）**：`expect(SHELL_CSS).toMatch(/\.sentinel \.sn-sidebar\{[\s\S]*?width:232px;transform:translateX\(-100%\)/)` 中 `[\s\S]*?` 从规则起点起可跨档位吞到后续 `@media`。reviewer 内存变异实验：替换跨度为行 103–321，`900→850` 变异后旧锁**仍匹配 True**（即改档不红）。改为先按 `/@media\(max-width:900px\)\{([\s\S]*?)^\}/m` 切块、再在块内用 `[^}]*` 匹配四条（`.sn-shell{display:block}` / `.sn-sidebar{…width:232px;transform:translateX(-100%)}` / `.sn-sidebar.open{transform:none}` / `.mobile-menu{display:grid}`）+ @850 块内 `not.toMatch(/\.sn-sidebar\.open/)` 反向锁。复跑自证：变异后 @900 含 `.open` = **False**、变异后 @850 反向锁命中 = **True** ⇒ 新锁能捕获档位移动。
  5. **4 处文档「L54–L57 均为 media=[]」表述瑕疵（成立，已改）**：准确事实 = **L54–L56 是后置顶层 refinement 块（`media=[]`）、L57 是独立 `@media(max-width:900px)` 包裹**（抽屉档）。已同步 `frontend/src/shell/shell.css` 头注释、`frontend/src/AGENTS.md` 层叠纪律、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §壳形态、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §V9-B2 四处。
  6. **reviewer 应修 8「shell.css 注释里的 AppShell.tsx 行号应为 L60 而非 L71」不成立**：`grep "AppShell.tsx L" frontend/src` → **0 命中**，shell.css 内不存在该行号引用，属误报，未改动。
  7. **新增工程偏离 P-3（fail loud）**：demo `.content` 的 @1150 `padding:24px` / @900 `padding:22px 18px 80px` 阶梯**未复刻**，本批只落桌面生效档。理由：页级容器 padding 与各页内部栅格耦合，逐页收敛属 V9-B3~B6 范围，本批扩面会越界（Rule 3）。
  8. **仓根 `sentinel-v9.html` 为错源（不删除，仅标注）**：实测 `-rw-r--r-- 192663B / wc -l 2399`，且 `grep -o "236px" | wc -l` = **3**、`grep -o "232px" | wc -l` = **0**、`grep -c "grid-template-columns:236px"` = 1 —— 与 zip 内 demo（222630B / 404 换行、`232px` ×3）**不是同一文件**。该文件已在 `.gitignore:197` 忽略（不入库），但本机仍存在，后续按行取证一律以 `docs/sentinel-v9-linked-demo.zip` 解包结果为准，勿引用仓根该文件。
  9. **F5 P2 遗留两项复验**：① `.sn-subtabs` **确认非 sticky** —— 全仓检索「subtabs + 吸顶/sticky」仅命中「60px **sticky topbar** + 二级导航条 sn-subtabs」（描述 topbar）与「bandnav **吸顶**圆条退役」（历史叙述），无任何把 `.sn-subtabs` 说成吸顶的表述，无需改动；② `shell.css` 的 `.subbar` **确认为本批引入的死选择器并已删除** —— `git grep -n subbar HEAD -- frontend/src` → **0 命中**（HEAD 全仓不存在该类），工作区仅 `shell.css` 两处 paper 主题覆写（`.subbar{border-radius:0}`、`.subbar .mode-btn[aria-pressed]`）+ 一处注释，`frontend/` 全域（排除 node_modules/dist）无任何 `className="subbar"` 消费者；真实第二条吸顶检索条类名为 `controlbar controlbar-search`（[FeedControls.tsx:113](frontend/src/components/sentinel/feed/FeedControls.tsx#L113)），注释已改为该类名。
  10. **四门在 9 处修复后复跑**：`npx tsc --noEmit` exit 0；`npx vitest run` 全量通过（详见本条末「复核后复跑」）；`npx vite build --logLevel error` 通过；`python3 scripts/generate_meta.py --check` OK（本批无后端改动）。
  - **教训固化（新增）**: ③ reviewer 只看了注释悬空、没发现规则被物理删除 —— **文档一致性检查不能替代 diff 检查**，重写样式文件必须 `git diff` 逐条确认删除行；④ 断言「某档位内含/不含某声明」必须先切 `@media` 块再块内匹配，且新锁必须跑变异实验自证能变红。
- **复核后复跑（三次更正 9 处编辑后，命令原文 + 结果）**:
  1. `cd frontend && npx tsc --noEmit` → exit 0，0 错误；
  2. `cd frontend && npx vitest run src/routes/__tests__/nav4_shell.test.tsx src/shell/AppShell.test.tsx src/components/PageLayout.test.tsx` → **3 files / 94 tests passed**；随后全量 `npx vitest run` → **Test Files 114 passed (114) / Tests 776 passed (776)**，0 失败 0 跳过；
  3. `cd frontend && npx vite build --logLevel error >/tmp/v9build.log 2>&1; echo $?` → **BUILD_EXIT=0**，日志内 error/failed 0 行（首跑用 `${PIPESTATUS[0]}` 取值失败 —— zsh 数组 1-indexed 且变量名为 `$pipestatus`，打印为空，已改用无管道写法重取），`du -sh dist` = **1.8M**；
  4. `python3 scripts/generate_meta.py --check` → ARCHITECTURE.md 与 AGENTS.md 数字/版本一致性全 OK。
- **F5 独立复核（本批收口前置）**: 报告 = [`reviews/V9-B2.md`](reviews/V9-B2.md)。三轮复核全记录（第一轮 = 主会话 stale-stack 解析器，唯一错源；第二轮 = 外部 reviewer，带回 236/72/1500 方向；第三轮 = 无上下文只读 reviewer，视角限定「CSS 层叠数值正确性」，结论**部分成立** → 6 项修复 / 1 项登记不修 / 1 项驳斥）。含 demo @1440 层叠基线双解析器互验（`TOTAL RULES: 846` 一致，673/699 生效总数口径差异已显式记录）、`/tmp/v9lock_mut.py` 变异实验表（新锁对档位移动与规则删除两类回归均变红，旧松散锁均捕获不到）、以及 reviewer **漏判**的两项自查（`.tool-main` 物理误删、`.subbar` 死选择器）。复核纪律据此升级：后续批次必须双视角 —— ① 层叠数值第三方复算；② `git diff` 删除行审计。
- **Rule 12 fail loud（本批未做 / 缺口）**:
  0. **`sn-lg/sn-md/sn-sm` 三档 Tailwind screens 消费者为 0** —— 本轮用 Grep 工具（非 shell `grep --include`，后者在 zsh 下因 glob 未加引号而静默失败）确证 `frontend/src/` 内 `sn-(lg|md|sm):` **零匹配**；登记为 V9-B3~B6 预留，非本批生效配置。
  0b. ~~内容宽放宽的下游不一致~~ —— **已随二次更正收口**：`--shell-w` 回到 1240px 后，`sentinel.css:65 .layout` 与 `:257 .endnote` 的硬编码 `1240px` 改为 `var(--shell-w)`，壳宽与内层容器同源，不再各写各的。仍遗留 `pages.css:14 .ed-wrap` 硬编码 1240px —— **有意工程偏离**：编辑部域故意不与壳宽耦合（留待 V9-B5 判定）。
  0c. ~~@560 档 topbar 60px 未复刻~~ —— **已作废**：二次更正后 60px 即桌面生效值（demo 顶层 refinement，非手机档）。工程偏离改为 P-2：demo 靠隐藏 `.notification` 保住 60px 单行，本机壳改为 **@560 隐藏 `.clock` + `.cmdbar` 弹性收缩**，不复刻 demo 的换行行为。
  0d. **`.sidebar.open` 断点上移（P-1）**：demo 只在 `@850` 定义 `.sidebar.open{transform:translateX(0)}`，但抽屉 off-canvas 生效于 `≤900px` → demo 自身在 **851~900px 区间「关得上、开不了」**。本机壳把 `.sn-sidebar.open` 上移到 `@900` 块内，属**修 demo 缺陷**的有意偏离。
  1. **浏览器首屏视觉未验证** —— 内置 browser guest 不可用（`Browser guest is not ready.`），232px 侧栏、60px 单行 topbar、吸顶堆叠与暖纸+lime 观感目前只有 CSS 层叠复算与源码正则断言，**无像素级取证**；V9-B3 首屏开工时补做（需覆盖 ≤900 抽屉开合与 560px 单行表现）。
  2. demo `.userrow`（Sec Commander 身份卡）**不实现**：单机无身份体系、无对应数据源（附件覆盖但项目不适用的项）。
  3. demo `.mobile-bottom`（顶层 `display:none`，**@900 起** `display:flex` 的底部导航）**本批未做**，一级导航可达性改由 topbar 汉堡抽屉 + `.sn-scrim` 遮罩接管；若要底部 tab 形态需 owner 再裁决。
  4. Tailwind 颜色别名（`bg-lime` / `surface-inverse`）**暂缓注册**：grep 证实壳层 tsx 零消费者，按 Rule 2 不做投机配置，首个消费者出现再 additive 注册（`screens` 三项已注册）。
  5. 主题按钮 4 态 vs demo 3 图标：`tb-sun` 在 `light` 与 `system`（jsdom/解析态）下均显示，system 意图属纯装饰偏差，已在 `MenuNav.tsx` 注释说明；四态轮换与 aria-label 链不变。
  6. **可感知行为删除**：`bandnav-collapsed` 用户偏好不再读写、不迁移（旧值残留 localStorage 无副作用）。
  7. **未扩面的硬编码遗留**（留待 V9-B3~B6 按页收敛，本批不动以免越界）：`index.css:65` 孤立「报头 masthead」注释、`index.css:266-277`、`primitives.css:98`、`pages.css:88-108`、`types/index.ts:220-245 categoryColor()`、`index.html:26`、`settings-shell.css` 平行 `--sn-radius-*` 令牌源。
  8. **两附件按 owner 指示不随本批 commit**（`docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip` 保持 untracked）—— 后果显式记录：`frontend/src/AGENTS.md` 硬规则 0、本文 §设计源、`reviews/V9-B2.md` 的复现命令均引用该两路径，**他人 clone 后无法复跑 demo 层叠取证**（脚本在 `/tmp`，附件不在仓）。若要恢复可复现性，需 owner 放行附件入库或改挂 `docs/sentinel-v9/` 子目录。
## [DEV-0469] v0.9.0 工具面开放：AGENT_ENGINE_TOOLS 实名白名单生效（无代码改动）

- **时间**: 2026-12-02
- **类型**: 运行态配置（**无代码改动、无版本 bump**；`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「请开放 AGENT_ENGINE_TOOLS」。
- **配置（`.env`，gitignored，0600）**: 追加 `AGENT_ENGINE_TOOLS=read,write,edit,find,grep,ls,bash,builtin_fetch`。
  1. **实名依据**：pi SDK `pi-coding-agent/dist/core/tools/` 实测工具为 `bash/edit/find/grep/ls/powershell/read/write`；PI_SCOPE 早期示例写的 `glob` 在 SDK 中不存在，按实名改用 `find`/`ls`（Rule 7 显式记录，已在 PI_SCOPE §1 B3 更正）。
  2. `builtin_fetch` 另受第二道闸约束：`data/agent-engine/agent/tools-registry.json` 已物化 3 个只读端点（`hotspots.list` / `interest.weights` / `knowledge.items`）。
- **验证（复跑命令）**:
  1. 重启后端后 `curl -s http://127.0.0.1:8000/api/agent-engine/status` → `running=true, pid=15690, token_configured=true`；
  2. `log_tail` 引擎启动行实测：`[agent-engine] listening on http://127.0.0.1:3211 (version 0.1.0, …, tools read,write,edit,find,grep,ls,bash,builtin_fetch, fetch endpoints 3)`；
  3. `/api/health` → `status=ok`，调度器 56 jobs。
- **约束不变（B1~B4）**: 路径读写仍限 `AGENT_ENGINE_ALLOWED_PATHS=workspace/,llm-wiki-2.0/`（`backend/` / `agent-engine/` 由 protectedPaths 硬拒）；bash 仍过 `command_guard` 12 键 deny 规则；全工具入 `gateway-audit.jsonl`、写操作前快照入 `tool-snapshots/`；删除该 env 即回零工具。
- **Rule 12 fail loud**:
  1. **未做线上真实写操作取证**：写快照还原证据仍为隔离库演练 B4；首次真实写任务的审计/快照落盘待后续 run 复核。
  2. **未跑 LLM 端到端会话**：工具暴露以引擎自身启动行 + `/status` 为准，未以真实 prompt 触发工具调用（需 provider 联网）。
- **收口判定**: 配置已生效；`.env.example` / `docs/v0.9.0/V0.9.0_PI_SCOPE.md`（B3 + §3）/ 权威 PRD §4 V2 披露 / CHANGELOG 同步。
- **F5 复核（`reviews/B-v0.9.0-tools.md`）**: 无上下文只读 reviewer **5/5 成立**（运行态生效 / 工具实名 / 约束未放宽 / 文档同步 / 无代码与默认值改动），无不成立、无无法判定；真实 prompt 与线上写快照取证与 DEV-0469 自述缺口一致。
