# DEV_LOG 归档：DEV-0406 ~ DEV-0400

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-11-29 23:39 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0406] refactor(fe): 前端重构 V1 B8 — 缺口收口批（G3 / G4 / G5 补做）
- **时间**: 2026-11-19
- **类型**: 缺口收口批（承接 B7 独立复核 §18 的发现：G3 / G4 / G5 三项缺口承诺关闭时点为 B6，B6 已关闭而三项实测仍在 → 2026-11-19 复核时改判「未按期关闭」，owner 指令「继续任务」后按推荐路径**补做**而非豁免）
- **批次性质**: 机械搬移 + import 改指，零行为变更；DOM / class / data-testid / aria / 端点 URL / method / body 逐字保留
- **a（G4 关闭）— SentinelShell 兼容桥物理删除**:
  - `components/sentinel/SentinelShell.tsx`（9 行 re-export 兼容桥）**物理删除**
  - 6 处生产 import 全量改指：`PageLayout` / `v1/CaseDetailPage` / `sentinel/SentinelActionPage` / `SentinelGraphPage` / `SentinelHomePage` → `../shell/AppShell`（或 `../../shell/AppShell`）；`usePipeReloadOnSse`（两页）与 `usePipe`（`SentinelHomeAux`）拆独立 import 指向 `shell/pipe`
  - 测试迁移：`components/sentinel/SentinelShell.test.tsx` → **`shell/AppShell.test.tsx`**（git mv，import 路径随深度调整，10 个用例逐字未改）
  - 注释同步：`hooks/realtime.ts` 的 SSE 消费者清单（`src/shell/pipe.tsx`）、`nav4_shell.test.tsx` 头注释与 menuOf 段注释
  - **守卫零变动**：`nav4_shell` 的 `SHELL_FILES` 本就指向 `src/shell/*` 六文件，桥删除不触及任何断言；页面级 `toContain("<SentinelShell")` 三处因组件名未变而原样通过
- **b（G3 关闭）— 四件原语迁入 L1 `primitives/`**:
  - `EmptyState`（109 行）/ `Toast`（237）/ `ErrorBoundary`（112）/ `Icon`（35）+ 各自 colocated test 共 8 文件迁移
  - **86 处 import 说明符在 81 个文件改指**，用脚本按各文件所在目录深度精确计算相对路径（`./primitives/*` / `../primitives/*` / `../../primitives/*` / `../../../primitives/*`），**非文本替换**，避免深浅目录混改
  - 分层纪律核验：迁入件内部依赖仅 `react` + 同目录 `./Icon`（`Toast` / `ErrorBoundary` 引用 Icon，迁后同目录相对路径不变）→ 满足 B1「每原子 ≥1 测试；无业务依赖」
- **c（G5 关闭）— 设置域 API 单体按子域拆分**:
  - `src/api/settings.ts` **847 行 → 22 行薄 barrel + 11 个子模块**（`overview` 89 / `sync` 117 / `proxy` 83 / `prefs` 134 / `mcp` 48 / `models` 92 / `secrets` 126 / `intake` 40 / `ops` 118 / `knowledge` 33 / `skillRegistry` 59），按**原文件自身的章节注释边界**切分，函数体逐字未改
  - **零丢失校验（机械比对）**：导出函数 82 → 82，函数名全集 `diff` 一致；导出 `interface` / `type` 全集 `diff` 一致
  - barrel 用 `export *` 转发 → **126 处 `from '../api/settings'` 的消费方 import 路径全部不变**（含 `type FeatureGate` / `type MCPTool` / `type AutoIntakeConfig` / `type SecretsStatusPayload` / `PoolPlatform` / `PoolRouting` / `PoolSnapshot`）
  - **守卫改造（条目与强度不变）**：`nav4_shell` 的「MaintPage 走 `/api/maintenance/*` 真实端点」用例原直读 `api/settings.ts` 找端点 URL，拆分后端点正文在 `settings/ops.ts` → 改为对「域模块集合」（barrel + 11 子模块）拼接后断言，5 条断言逐条保留（同 B6-d CSS 拼接先例）
- **门禁**: `tsc --noEmit` exit 0 · 全量 **110 文件 / 784 tests 全通过**（三子批均为搬移，用例零增删）· `vite build` exit 0 · `generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7）
- **覆盖率**: **58.67 / 77.42 / 60.43 / 58.67**（Stmts/Branch/Funcs/Lines）—— B7 原未登记覆盖率数字，本次用**独立 worktree 复现 235d9bf 构建**补测得基线 58.70 / 77.51 / 60.30 / 58.70，Δ −0.03 / −0.09 / +0.13 / −0.03 pp，四项仍全部高于 `vite.config.ts` 阈值（57.05 / 76.39 / 57.42），阈值未下调
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,346 → 88,413 B（+67 B，累计 −4,585 B / −4.93%）**，首屏 CSS 12,754 B 零增长；全量 564,612 → **565,046 B / 77 → 81 chunk**
  - **chunk 变化归因**（产物 diff + 独立 worktree 复现 B7 构建对照）：新增 5 个共享 chunk（`ops` 436 / `overview` 307 / `secrets` 465 / `skillRegistry` 266 / `sync` 383 = 1,857 B，settings 子模块被多路由共享 → Rollup 按共享边界拆出）− 消失 1 个（`settings` 1,848 B，原单体模块）；SettingsPage chunk +362（子模块正文内联至此）；入口 +67（barrel 的 `export *` 语句）。**代码总量仅 +434 B gzip（+0.08%）**，chunk 数非契约门禁项（§7.1 门禁 = LCP 单指标 + 首屏 JS 观测项）
- **LCP 复测（R4 唯一判定指标）**: `node perf/lcp_ab.mjs --runs=3` × 2 会话（生产 `dist` + `vite preview` 1440×900 冷缓存 + `perf/lcp-api-fixture.json` 固定回放）—— with_fonts 中位 **140 / 152** ms、no_fonts 中位 **124 / 160** ms，LCP 元素均 `h1.headline`；基线 252 ms、目标 ≤ 201.6 ms → **全部达标**（较基线降 36%–51%）
- **缺口表收口**: 验证报告 §4 的 G3 / G4 / G5 三行同步改判为「✅ 已关闭 2026-11-19（B8-x）」，各附证据节号，不留悬空承诺
- **未做（显式声明）**: ① 拆成 11 个子模块后 chunk 数 +4，若后续关注请求数可合并为 4–5 个子模块（行数仍 ≤300），本批按「1 章节 = 1 子模块」的最可核对口径执行；② 未做人工视觉截图回归（仓库无视觉基线），本批为纯搬移，DOM 逐字未变
- **留痕**: 契约 §6 批次表 + 进度表 B8 行；验证报告 §19.1–§19.7（及 §4 缺口表 / §1 批次总览同步更新）；CHANGELOG B8 小节
## [DEV-0405] refactor(fe): redesign-v1 落地 B7（R-1 token 对齐 + R-2 组件词汇表种子）
- **时间**: 2026-11-19
- **类型**: 蓝本接入（`design/redesign-v1/DESIGN.md` §5 落地路线 R-1 / R-2）；承接 B6 关闭后 owner 指令「检查 UI 重构情况，参考 redesign-v1，直接完成改造」
- **勘察结论（先查后改）**: L0 token 与 demo 约 95% 同源；**L1 primitives 8 件已建但全仓 `primitives/` 引用数 = 0（孤儿原语，从未被页面消费）**；L2 壳（报头 / 版面条 / 印务条 / 命令栏）已与 demo 同构，R-4 实质已完成；L3 `domains/` 不存在；L4 21 个页面手写 `<h1>`，但其中 6 个已用 `shared/editorial/pages.css` 的 `.ed-*` 编辑部词汇（ed-head / ed-h1 / ed-sechead / ed-card / ed-table / ed-btn / ed-tabs）
- **返工记录（Rule 7 / DESIGN.md §5「禁止平行新增」）**: 首版按 demo 类名新建了 `.pg-head` / `.sec-title` / `.card` / `.stamp` / `.empty4`（137 行），随后 grep 发现 `.ed-*` 已是仓库成熟词汇（ed-head ≈ pg-head、ed-sechead ≈ sec-title、ed-card ≈ card），且 `.empty-panel` 已在 shell.css、`Stamp.tsx` 已在 shared/editorial —— **判定为平行双轨，全部撤回**，`primitives.css` 缩减为 26 行、只留 `.ed-*` 真缺的状态徽章一族
- **R-1 改动（`tokens/tokens.css`，纯别名不加新色值）**: 新增 `--shell-w:1580px` / `--dur-fast|normal|slow`（→ `--duration-*`）/ `--info`（→ `--color-info`）/ `--accent-weak|mint-weak|amber-weak|red-weak|info-weak`（→ 既有 `*-soft` / `*-dim`，随 `var()` 三态自动跟随）；`--line-strong` 对齐 demo：light `0.26→0.28`、dark `0.26→0.30`、paper `#d6cfc2→#cfc6b4`。**未引入 `--cat-*`**：生产已用 `--color-*` 三态分类色板，另建一套色相不同 = 双轨冲突（Rule 7 取一边）
- **R-2 改动（新增 `primitives/primitives.css`，26 行；由 `StatusBadge.tsx` 自带 import，与 6 个既有页面引入 pages.css 同款仓内约定）**: 仅补 `.sentinel .badge` + `.b-ok|b-part|b-none|b-disc|b-red` 五档语义徽章（`.ed-*` 家族唯一缺口）；长写 border 属性、零阴影、色值 100% 取自 tokens
- **R-2 消费**: ①`PageHeader.tsx` 改为**直接复用 `.ed-head / .ed-h1 / .ed-sub`** 并自带 `import '../components/shared/editorial/pages.css'`，原子 API、`h1`、面包屑 `nav[aria-label=面包屑]`、无描述不渲染 `<p>` 四条断言全保留；补 `kicker`（`.ed-kicker` 眉标）与 `footer`（描述下尾注，承载数据源印章）两个可选 prop，使「手写 `.ed-head` 四行」的页面可原样收敛进原子；②`StatusBadge.tsx` 改吃 `.badge + .b-*`（`data-tone` 与文字标签纪律保留，tone 映射 ok→b-ok / info→b-part / warn→b-none / risk→b-red / neutral→b-disc）；③实页接入 **6 处**：`/dashboard`（去自有 `p-6` 双重边距、保留 `dashboard-title`/`dashboard-back` testid）、`/maint`（原 `text-2xl font-semibold` + subtitle 手写头）、`/quality`（PROOFROOM 校对室）、`/knowledge/library`（CATALOG ROOM 编目室）、`/knowledge`（KNOWLEDGE HUB 资料库前厅）、`/events`（WIRE DESK 通稿审核）——后四者原为手写 `<header class="ed-head">` + kicker + h1 + sub + 印章，收敛后 DOM 顺序与类名逐字不变（kicker→h1→sub→印章）
- **测试**: `PageHeader.test.tsx` 由 4 → 5 tests，新增「kicker 渲染 `.ed-kicker` / footer 渲染 / kicker→h1 顺序」断言
- **明确不改（Rule 7 两种页头体例并存，不强行统一）**: `/tags` `/search` `/extract` 采用紧凑工具页头（`text-sm` + 2px 下边线 + 返回按钮，`TAG-` / `FIND-` / `EXT-` 前缀），属高密度工具语义，换成 24–32px 衬线大标题是**视觉倒退**；`/action`（`ac-h1`）与 `/settings`（`st-title`）已有各自设计好的域内版式，同理不动
- **返工二（孤儿原语，收尾审计抓出并修复）**: 首版 `StatusBadge.tsx` 全仓**零生产消费者**（仅自带 test 引用），Vite tree-shake 后整模块连同 `primitives.css` 被丢弃 —— 静态核验构建产物 6 个 CSS chunk 全部 `badge.b-ok:false`，即 R-2 徽章词汇「声明了但没发布」。修复：①`components/sync/SyncStatusBadge.tsx` 改为 `primitives/StatusBadge` 薄封装（success→ok / error→risk / skipped→warn / unknown→neutral，文案与导出面不变，`SyncStatusPanel` / `SyncHistory` 零改动），使徽章进入真实构建图；②化解类名冲突：`components/TodoItem.tsx` 的分类 chip 由裸 `className="badge"` 改为 `tag`（demo §3 分类标签语义，`/action` 视觉零变化）
- **门禁**: `tsc --noEmit` exit 0 · 全量 **110 文件 / 784 tests 全通过** · `vite build` exit 0 · 构建产物复验 `.badge.b-ok` 出现于 `index-Cm1W9lCe.css`（306 B gzip，仅 `/sync` 动态加载）
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,294 → 88,346 B**（+52 B；index 23,257 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,652 B（−5.00%）**；全量 JS 564,612 B / 77 chunk；首屏 CSS **12,754 B 不变**（`pages.css` 独立 chunk 1,361 B、徽章 chunk 306 B 均按需加载）
- **未做（显式声明）**: ① LCP 未复测 —— 本轮无新增首屏 JS 依赖、首屏 CSS 零增长；② 其余手写 `<h1>` 未接入：`ReviewPage` 内联 topBar 体例（返回 / 标题 / 刷新三分布局）、skills 三页 `text-lg` 工具头、knowledge 两处紧凑头、`FeedMustRead` 头条、`/action` `ac-h1`、`/settings` `st-title`（见「明确不改」）；③ R-3 印章组件化 —— `shared/editorial/Stamp.tsx` 已存在且 token 引用（`--ok/--warn/--err/--ff-mono`）实测有效，R-3 实质已完成；④ R-4 未动 —— 壳层已同构，无改动价值
- **留痕**: 契约 §6 批次进度表 B7 行（批次关闭）；验证报告 §17（17.1 先查后改 / 17.2 R-2 返工 / 17.3 改动清单 / 17.4 R-3·R-4 / 17.5 门禁 / 17.6 体积 / 17.7 未做 / 17.8 孤儿原语返工）；CHANGELOG B7 小节
## [DEV-0404] refactor(fe): 前端重构 V1 B6-c — 工具页容器统一（去双重 padding，B6 四子批收口）
- **时间**: 2026-11-19
- **类型**: 绞杀者 B6 子批 c（B6 最后一个子批；owner 裁定口径 A「最小」）
- **病灶**: `PageLayout` 已提供 `max-w-[1580px] mx-auto px-4 sm:px-6 pt-4 pb-16` 容器，但 3 个 skills 工具页各自再套 `p-4 md:p-6` → 双重内边距（桌面 24+24 / 移动 16+16），留白口径不一致
- **改动（3 文件，手术式）**: `skills/SkillStore.tsx` L115 / `skills/SkillDetail.tsx` L80 / `skills/SkillBuilder.tsx` L89 各删 `p-4 md:p-6` 一处，保留自身内容列宽（1400 / 900 / 800）与 `mx-auto w-full`；其余工具页实测无自有 padding / max-w（全仓 `p-4 md:p-6` 仅这 3 处），零改动
- **口径说明**: 内容列宽（阅读型窄列）属业务语义，由各页保留；页边距统一由 PageLayout 提供 —— 与 owner 口径 A 一致，不引入新抽象（口径 B `primitives/ToolPage` / 口径 C PageLayout 独占宽度未采纳）
- **门禁**: `tsc` exit 0 · skills 域 40 tests · 全量 **110 文件 / 783 tests 全通过** · `vite build` exit 0 · `generate_meta.py --check` OK
- **体积（观测项）**: 首屏 JS gzip **88,314 → 88,294 B**（−20 B；index 23,205 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,704 B**；全量 JS 563,689 B / 76 chunk（−25 B）；首屏 CSS 12,759 → 12,754（−5 B）
- **LCP（R4 唯一判定指标）**: 同脚本同夹具复测，with_fonts 中位 156 / 136 ms（两次测量），no_fonts 中位 124 / 128 ms —— 均 ≤ 201.6 ms，**达标**
- **未做（显式声明）**: 无人工视觉截图比对（改动为纯删除重复 padding；如需可补 `preview` 逐页截图）
- **留痕**: 验证报告 §16；契约 §6 批次进度表 B6 行（四子批全部交付）；CHANGELOG B6-c 小节
## [DEV-0403] refactor(fe): 前端重构 V1 B6-d — 壳层 / 资讯域 CSS 拆分（打破壳层硬性）
- **时间**: 2026-11-19
- **类型**: 绞杀者 B6 子批 d（承接 B6-a；旧三份 CSS 按 owner 口径「按业务流和逻辑重构，打破壳层硬性」处置）
- **病灶与解法**: `sentinel.css` 607 行被 `shell/AppShell.tsx` 全局 import → 设置域 / 工具页被迫加载全部资讯域样式。拆为两份：**新建 `shell/shell.css` 275 行**（壳层 + 全站共享原子：`--sn-*` 别名层 / 元素重置 / masthead / cmdbar / bandnav / pressbar / 空态骨架 / 心跳漏斗 / 壳层响应式），**`sentinel.css` 358 行**（仅资讯域：controlbar / headline / rail / flash / news-alert / data-mode 四态 / 资讯响应式）；`AppShell.tsx` 改 import `./shell.css`
- **行数对账**: 607 → 275 + 358 = 633（+26 = 文件头 16 + 两条 1080px 联合规则 `@media` 各留一份 7 + 分节注释 3）。剥注释 / 空行后逐行多重集比对，唯一差异是 `.pressbar,.bandnav` 与 `.controlbar` 的联合规则按归属拆成两条
- **归属零交叉（grep 实测）**: shell.css 含 `.masthead{` / `.bandnav{` / `.pressbar{` 共 7 处、**不含** `.controlbar` / `.headline` / `.rail{` / `.news-alert-list`；sentinel.css 反之
- **守卫改造（强度不变）**: `nav4_shell.test.tsx` 原直读单份 CSS 源码 → 改读 `SHELL_CSS + SENTINEL_CSS_FILE` 拼接后断言，断言条目与强度一字未减；`nav4_shell` 61 tests 全绿
- **代码分割证据**: 构建产物 `index-*.css` 60,951 B 含 `masthead` 不含 `headline`；`sentinel-*.css` 16,306 B 反之；`SettingsPage-*.css` 17,645 B **两者皆无** —— 设置域已不再加载资讯域样式（「壳层硬性」实测拆除）
- **门禁**: `tsc` exit 0 · nav4 守卫 61/61 · 全量 **110 文件 / 783 tests 全通过** · `vite build` exit 0 · `generate_meta.py --check` OK
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,272 → 88,314 B**（+42 B / +0.05%；index 23,225 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,684 B**；全量 JS 563,714 B / 76 chunk（+143 B）；CSS 由单份资讯域样式拆为按域 3 份（index 12,759 / sentinel 3,306 / SettingsPage 3,142 gzip）
- **未做（显式声明）**: ① `--sn-*` 别名层**保留不删** —— 它是 `.sentinel` 作用域内的语义转发层，与壳层硬性无关；删除需机械改写 1000+ 处 `var(--sn-*)` 且零功能收益，违反 Rule 2（简单优先）/ Rule 3（手术式改动）。契约 §8 风险表「B6 才删除」条目据此按 Rule 7 改判并登记；② 全站 `st-*` 原子去前缀**不做**（同属纯改名、零功能收益）；③ `sentinel-action.css`(453) / `sentinel-graph.css`(219) **不搬目录** —— 二者本就是页级 scoped（仅被行动页 / 图谱页 import），无壳层硬性，搬动属零收益 churn
- **留痕**: 验证报告 §15（15.1 拆分归属 / 15.2 守卫改造 / 15.3 门禁 / 15.4 构建产物分流 / 15.5 未做与残留）；契约 §6 批次进度表 B6 行 + §8 风险表；CHANGELOG B6-d 小节
## [DEV-0402] refactor(fe): 前端重构 V1 B6-a — 组件层剩余 8 件超限文件拆分（全站组件层超限清零）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B6 子批 a（承接 B6-b；8 件清单源自验证报告 §13.6 ③）
- **结果**: 组件层（`components/` `routes/` `shell/`）非测试超限文件 **8 → 0**，新增 23 文件，主文件最大 261 行 / 新文件最大 223 行，全部 ≤300
- **拆分明细（原 → 现）**: `MaintPage` 522→189（+5）/ `ItemDetailDialog` 453→249（+4）/ `DeepReadPage` 428→138（+3）/ `v1/V1Prototype` 411→47（+3）/ `HistoryPage` 407→261（+4）/ `layout/LayerCard` 385→139（+2）/ `TodoItem` 376→253（+1）/ `secrets/SecretsPage` 320→246（+1）
- **口径**: 纯搬迁 —— DOM / className / data-testid / i18n key / hooks 顺序逐字保留；导出面零变更（`LayerCard` 8 个导出经 `export { … } from './LayerCardParts'` 原样转发）；调用方零改动
- **剩余超限 10 件全部为 R3 契约层**: `types/index.ts` 907 · `api/settings.ts` 847 · `api/v1.ts` 762 · `api/knowledge.ts` 572 · `types/codegarden.ts` 453 · `lib/i18n/messages.zh-CN.ts` 428 · `messages.en-US.ts` 428 · `api/secnews.ts` 420 · `api/codegarden.ts` 375 · `hooks/realtime.ts` 315 —— 按职责拆分、不按行数，不入本批
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.69 / 77.45 / 60.30 / 58.69**（四项仍高于阈值 57.05/76.39/57.42；较 B6-b 回落 −0.23/−0.16/−0.31/−0.23 pp，归因拆分后 V8 按文件重置分母且 `LayerCard`/`TodoItem` 两族无测试，未触阈值）· `vite build` exit 0 · `generate_meta.py --check` OK
- **专项测试未改动**: `MaintPage.test` 11/11 · `DeepReadPage.test` 10/10 · `secrets` 域 11/11 · `v1_url_builder.test` 7/7（静态读 `V1Prototype.tsx` 断言无 `MOCK_`，47 行主文件仍满足）
- **体积**: 首屏 JS 口径 A 88,292 → **88,272 B**（−20 B，属 gzip 分块边界抖动，非优化收益；较 B0 累计 −4,726 B）；全量 JS 563,571 B / 76 chunk（+1,116，来自新增 import/export 包装）
- **未做（显式声明）**: ① `LayerCard` 与 `TodoItem` 在 `src/` 内已无实际 import（实测 grep 零引用），导出面按约束完整保留，**未删除** —— 删代码属独立决策，超出「拆到 ≤300 行」范围，待 owner 定夺；② `V1Prototype.tsx` 文件名与导出名 `KnowledgeV1Page` 不一致属既有约定，未改名
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §14（14.1 拆分表 / 14.2 全站扫描 / 14.3 门禁 / 14.4 体积 / 14.5 未做与残留）；契约 §6 批次进度表 B6 行；CHANGELOG B6-a 小节
## [DEV-0401] refactor(fe): 前端重构 V1 B6-b — 设置域 /settings 按业务流重排 IA + 9 件超限文件拆分（settings 域超限清零）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B6 子批 b（B6 拆 a 组件层超限 / b 设置域 / c 工具页容器 / d 旧 CSS 收尾，owner 裁决**从 b 起**）
- **IA 重排（owner 口径「按业务流和逻辑重构」）**: `settings/sections.tsx` 107 → 114 行，5 组（含无名 overview + c8 遗留两组）重划为 **3 个业务流组 + 无名总览** —— `ingest` 数据接入（`collection`/`network`）/ `intelligence` AI 与偏好（`models`/`general`）/ `system` 系统与运维（`connectivity`/`ops`）；`SECTIONS` 声明顺序同步为 总览→采集→网络→模型→通用→集成→运维。**cat 键不变** → `?cat=` 深链天然兼容、`SettingsPage` 零改动。顺带纠正两处归属错位：`general` 原挂「管道与门控」→ AI 与偏好；`connectivity` 原挂「数据源」→ 系统与运维
- **超限拆分 9 件（全部 ≤300；settings 域超限 17 → 0）**: `DatabaseMaintenance` 470→216（+5 文件）/ `quality/SecretsPanel` 427→282（+4）/ `secnews/settings/InfoFilterCard` 375→217（+4）/ `quality/CustomRulesPanel` 348→233（+3）/ `ModelPoolPanel` 341→239（+1）/ `ContentPreferencesCard` 335→274（+1）/ `ProxySettings` 328→181（+1）/ `SettingsDashboard` 311→231（+2）/ `secnews/settings/DshControlCard` 303→223（+3）；共 20 个新文件，最大 282 行。导出签名（named + default）全保持，调用方零改动
- **测试口径变更（显式登记）**: `settings/sections.test.ts` 原断言「5 组标签 + 旧组键归属」，IA 重排后实测 2 例红。处理 = **更新测试到新契约**（业务流三组标题 / 每段必有归属且 overview 例外 / 关键能力归属映射），不是回滚 IA —— 该测试编码的是导航分组这一产品契约，owner 已改判
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.92 / 77.61 / 60.61 / 58.92**（Stmts/Branch/Funcs/Lines，四项均高于 `vite.config.ts` 阈值 57.05/76.39/57.42；Branch 较 B5.5 的 77.67 **−0.06pp**，归因拆分新增提前返回/空态分支，非门槛回退）· `vite build` exit 0 · `generate_meta.py --check` OK
- **体积**: 首屏 JS 口径 A 88,279 → **88,292 B**（+13 B / +0.015%，较 B0 基线 92,998 累计 **−4,706 B**）；全量 JS 562,455 B / 76 chunk（+1,255，`SettingsPage` 为路由级懒加载 chunk，不进首屏）
- **未做（显式声明）**: ① `settings-shell.css` **未去 `.settings-shell` 前缀、未删 `--sn-*` 别名** —— 它是设置域自身样式而非壳层样式，`st-*` 实测无跨域碰撞（域外唯一使用者 `shared/editorial/Stamp.tsx` 的 `st-*` 系与 settings 原子零重叠），去前缀属全站原子统一，留 B6-d；② `SettingsDashboard.QUICK_JUMPS` 硬编码顺序与新侧边栏不完全一致，本批要求零 DOM 变更未动
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §13（§13.1 IA / §13.2 拆分 / §13.3 测试口径 / §13.4 门禁 / §13.5 体积 / §13.6 未做与残留）；契约 §6 批次进度表 B6-b 行；CHANGELOG B6-b 小节
## [DEV-0400] perf(fe): 前端重构 V1 B5.5 — 首屏瘦身专项（归因工具入仓 + 字体非阻塞 LCP 128ms 达标 + i18n 按 locale 动态加载 + R4 口径降级）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B5.5（owner 裁决「开始 B5.5 首屏瘦身专项」）= 性能专项，非视觉重做、非结构拆分
- **方法（归因先行）**: 先建三个可复用工具再动手 —— `frontend/perf/chunk_attrib.mjs`（sourcemap VLQ + **genCol 区间**归因；产物 minify 后仅 1–3 行，行级归因会把整 chunk 记给首个 source，首跑即复现该错）、`lcp_ab.mjs`（LCP A/B）、`lcp_diag.mjs`（字体是否阻塞 load）。**归因结论**：入口 chunk 中 `I18nContext.tsx` 占 **43.8%**（33,937 raw），两份词条表 gzip 合计 13,770 B（zh 7,329 + en 6,441）≈ 入口 chunk 的一半；`vendor-react` 中 `react-dom` 占 **79.1%**（不可压缩）
- **改动一 · Google Fonts 非阻塞（LCP 主抓手）**: `frontend/index.html` 字体 `<link rel="stylesheet">` 是渲染阻塞资源且指向外部 CDN。A/B 实测留字体中位 **448 ms**、区间 [0, **7,556**]（方差 7.5 s）；拦字体中位 **120 ms**、区间 [100,124]。改为 `media="print"` + `onload="this.media='all'"` + `<noscript>` 回退 → 5 轮 `[124,136,148,128,108]` **中位 128 ms**（基线 252 ms，目标 ≤201.6 ms，**达标**），方差收敛到 40 ms。附带修掉一个生产级单点故障：字体 CDN 慢时首屏不再挂起数秒
- **改动二 · i18n 词条按 locale 动态加载**: `contexts/I18nContext.tsx` **957 → 131 行**，词条外移为 `lib/i18n/messages.zh-CN.ts`（426 行 / 390 keys，静态常驻 = 默认语种 + 跨语种 fallback 源）+ `messages.en-US.ts`（426 行 / 389 keys，动态 `import()`）+ `index.ts`（18 行）。en-US 成独立 chunk `messages.en-US-*.js` = **5,926 B gzip**，仅 locale=en-US 时请求。**等价性校验**：779 个 key 的 key + value 逐条比对**全等 PASS**（en 表本就少 1 条 key，未"修正"）
- **测试改动（语义不变）**: **9 例**（`I18nContext.test.tsx` 5 + `dashboard/Dashboard.test.tsx` 4）全部为「加 `async` + `waitFor`」，断言目标文案逐字未改；根因是 jsdom `navigator.language='en-US'` 而 en 表改为异步到达，已由 owner 裁决「接受异步 + 改 await」
- **R4 裁决（口径降级，写入契约 §0 + §7.1）**: 口径 A 目标 74,398 B 中 `vendor-react` 独占 53,816 B（72.3%），应用代码预算仅 20,582 B 而 B4 完成态 38,942 B（需再砍 47%）→ **JS 侧 20% 架构上结构性不可达**（与 R2 前置结论一致，经本批实测确认）。裁定 **LCP ≤ 基线 80% 为唯一判定指标**；首屏 JS 体积**降为观测项**但每批须登记且不得高于基线；并记录原 LCP 基线 252 ms 采于字体 CDN 恰好快响应的偶然条件，B6 复测须带/不带字体各测一组
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.75 / 77.67 / 59.95 / 58.75**（复测 58.73 / 77.64 / 60.00 / 58.73，差异 ≤0.05 为异步用例时序抖动；均 ≥ B5.6 与 B0 基线，阈值未降）· `vite build` exit 0 · `generate_meta.py --check` OK
- **体积**: 首屏 JS 口径 A **92,770 → 88,279 B**（**−4,491 B / −4.8%**；index 27,697→23,208 / vendor-react 53,816 不变 / SentinelHomePage 11,255）—— 较 B0 基线 92,998 **累计 −4,719 B，首次低于基线**；全量 JS 561,200 B / **76 chunk**（+1,387 B = en-US 独立 chunk 5,926 − 入口内词条 4,489）
- **行为变更登记**: 英文用户**首帧**短暂显示 zh-CN 词条（约 1 帧），en-US chunk 到达后切换 —— owner 已裁决接受
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §12（§12.1 归因工具 / §12.2 字体 A/B / §12.3 i18n / §12.4 门禁 / §12.5 体积 / §12.6 残留）；契约 §0 R4 行 + §7.1 口径 + §6 批次表与进度表 B5.5 行；CHANGELOG B5.5 小节
