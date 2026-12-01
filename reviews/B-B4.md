# 独立复核：v0.8.11 B3/B4 前端改动（NAV3 三菜单收口）

- reviewer: 无上下文独立只读 reviewer（F5 门禁）
- 日期: 2026-12-01
- 方法: 只凭仓库文件原文 + 自跑门禁（tsc / vitest / vite build）+ 守卫正则与实现文本互指复算；未修改任何仓库文件（本报告除外），未执行 git 写操作。
- 结论速览: **7 项主张全部判定「成立」**；附 2 条非阻断文档漂移观察。

---

## 1. NAV3 三菜单定义 — **成立**

证据（`frontend/src/shell/menuOf.ts`）：

- L20-24 `LAYER_DEFS` 恰 3 项：`data/资讯→/`、`work/工作台→/work`、`settings/设置→/settings`；无 knowledge/action 层。
- L27-31 `normalizeLayer()`：`knowledge|action|work → 'work'`，`settings → 'settings'`，其余（含旧 `data`、遗留 `judge`）→ `'data'`，兼容别名归一存在。
- L88-108 `menuOf()`：`/work` `/knowledge` `/cases` `/deep` `/reviews` `/reader` `/action` `/report` `/tags` `/extract` `/search` 均 `return 'work'`；secnews 子视图 knowledge/analyze→work、observability→settings、其余→data。
- 路由树未破坏（`frontend/src/routes/index.tsx`）：L87 `/work` 新落地页；L89-93 `/action` 父路由 + index/overview/console 三子路由（SentinelLayout 组）；L124-145 `/knowledge` 组直达保留；L158 `/action/events` 独立直达保留；L77-78 `/judge→/`、`/cases→/action` QueryRedirect 透传保留。
- 无未登记新一级入口：`/work` 已登记 ROUTE_REGISTRY（见主张 7）。

## 2. bandnav ≤10 chip — **成立**

复算命令：对 `menuOf.ts` 以 `{ label:` 检索 → 恰 10 条：
- data 3（情报流/采集管道/历史）+ work 5（知识库/图谱/检索/行动/报告）+ settings 2（全局配置/维护诊断）= **10 ≤ 10**。
- 10 个 chip 的 `to` 全部命中 routes/index.tsx 真实路由声明（`/` `/secnews/pipeline` `/history` `/knowledge` `/knowledge/graph` `/search` `/action` `/report` `/settings` `/maint`），满足「chip 出口必须命中真实路由」。
- 守卫同口径锁定：`nav4_shell.test.tsx` L392-398 断言 chip 数 ∈ [8, 10]。

## 3. 守卫有效且非空转 — **成立**

- **NAV3 口径断言存在**（`frontend/src/routes/__tests__/nav4_shell.test.tsx`，70 tests 全绿）：
  - L73-87 LAYER_DEFS 三 tab 指向 `/ /work /settings` + 反向断言 `not.toMatch(/layer: 'knowledge'/)`、`not.toMatch(/layer: 'action'/)`（四 tab 复活即红）；
  - L392-398 chip ≤10；L429-442 khub/library/events 退出 bandnav 且 `/work` 落地页承接 `to: '/action/events' '/quality' '/secnews/analytics'`；
  - L491-549 `/action` 三子路由嵌套、Outlet 布局壳、trackNav 四类埋点接线、navTrack 仅写 `/api/v1/nav/events`、normalizeLayer 存在。
- **断言真能失败（互指抽查 2 条）**：
  - 正则 `/layer: 'work',[^\n]*to: '\/work'/` ↔ 实现 L22 `{ layer: 'work', label: '工作台', …, to: '/work' }` 逐字命中；把 `to` 改掉即红。
  - 正则 `/startsWith\('\/cases'\)\)\s*return\s*'work'/` ↔ 实现 L95 `…|| pathname.startsWith('/cases')) return 'work';` 命中（grep 复算 1 处）；改归属即红。
  - 说明：reviewer 禁止改文件，未做变异实验；判定依据为文本级锚定互指 + 反向断言，断言非 `toBeTruthy()` 式空转。
- **运行时断言存在**（`frontend/src/shell/AppShell.test.tsx`）：render + fireEvent 级断言——layer=null 时 menuOf 自动高亮、`layer="action"` 兼容别名高亮工作台 tab、Logo→`/work`（R12）、资讯菜单渲染 3 chip、/report 归 work「报告」chip current、chip 点击走路由、收起持久化等。
- 弱项备注（不构成不成立）：L89 「menuOf() 必须覆盖 27 条路由归属」标题强于实际（仅断言 4 个 startsWith 前缀），属既有用例口径。

## 4. 首屏推手轨 — **成立**

- 组件齐备（`frontend/src/components/sentinel/ai-push/`）：`AdviceDigestCard.tsx`、`AiPulseCard.tsx`、`AiPushTrack.tsx`；colocated 测试 `AdviceDigestCard.test.tsx`、`AiPulseCard.test.tsx` 在全量 vitest 中通过。
- 挂载且不扰主 feed（`SentinelHomePage.tsx`）：主 feed 在 `<main className="maincol">`（L237），`<AiPushTrack />` 挂 `<aside className="rail">` 右栏顶部（L282-284），AiPushTrack 头注自述「定位 = 推手而非主 feed：单 rail-mod 区块，样式克制可折叠」。
- 埋点接线：AdviceDigestCard L11/L70、AiPulseCard L11/L47 均 `import { trackNav } from '../../../lib/navTrack'` + `trackNav('card_click', …)`；守卫 L526-536 锁定该接线（含 IntelQueuePanel `intel-chain-badge`）。

## 5. B3 前端 navTrack / NavEfficiencyCard — **成立**

- `frontend/src/lib/navTrack.ts`（全文 130 行）：**零 react import**（纯 TS，符合 lib/ 规则）；`sendNavEvents()` 先 `trySendBeacon()`（navigator.sendBeacon + Blob，失败返回 false）→ 回落 `tryFetchKeepalive()`（POST keepalive，静默 catch）；测试环境 MODE=test 直接 no-op；唯一 API 常量 `NAV_ENDPOINT = '/api/v1/nav/events'`（守卫 L538-544 断言无其它写端点）。
- `NavEfficiencyCard` 接入 `/secnews/analytics` 页：`SecNewsAnalytics.tsx` L19 `type Tab = … | 'nav'`、L54 tab 项「导航效率」、L134 `{tab === 'nav' && <NavEfficiencyCard />}`；卡片消费 `GET /api/v1/nav/stats?days=N`（组件内 L12 常量化），含空态/错误态；colocated `NavEfficiencyCard.test.tsx` 通过。
- `/secnews/analytics` 直达路由存在（routes/index.tsx L173），NAV3 归属 data（menuOf L100-106）。

## 6. 全量门禁复跑 — **成立（本次实测全绿）**

复跑命令与结果（2026-12-01 02:17-02:18，cwd=`frontend`）：

```
npx tsc --noEmit            → exit 0，无诊断输出
npx vitest run              → Test Files 110 passed (110) / Tests 742 passed (742)，
                              其中 nav4_shell.test.tsx 70 tests ✓，0 失败 0 跳过
npx vite build --logLevel error → 成功，dist/ 已生成（仅 Browserslist caniuse-lite 6 个月旧的数据提示，非错误）
```

## 7. 文档一致性 — **成立**

- `frontend/src/AGENTS.md` 硬规则 0：已改为「v0.8.11 …NAV3 三菜单（/ 资讯 / /work 工作台 / /settings 设置）… 2026-12-01 owner 裁决 R4 收口为 NAV3」，含 R4 只并导航层、bandnav ≤10、守卫文件名保留历史名但口径 NAV3 的明示。
- `frontend/src/routes/ROUTE_REGISTRY.md`：L5 第五次修订记录 NAV3；L24-28 登记 `/work`（WorkbenchPage，唯一一级新入口）；L45-53 登记 `/action` index/overview/console 三子路由 + `/action/events`；L118 变更台账「NAV3 三菜单壳 (R4) 2026-12-01…bandnav 16→10」。
- PRD `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §2.1「壳层与导航」（L96 起）：L100 「NAV3 三菜单 ✅ 已落地 (B4, 2026-12-01)」行，含 R4/别名/子路由/10 chip/R12 全要素。
- `docs/v0.8.5/V0.8.5_PLAN.md` 顶部（L3）：「[2026-12-01 NAV3 口径注记]」superseded 注记存在，指向 `docs/v0.8.11/V0.8.11_PLAN.md` §4/§9（该文件在仓），且明确其余部分仍为有效基线（符合根 AGENTS.md「V0.8.5_PLAN 不在废止名单」的口径——用注记而非废止横幅是正确做法）。
- spec 联动：DEV-0444 / `docs/v0.8.11/` 目录存在。

### 附加观察（非本次主张清单，不构成不成立）

1. **根 `AGENTS.md`（L3）与 `CLAUDE.md`（3 处）当前状态段仍写「四菜单…唯一壳 / SentinelShell 4-tab」**，未同步 NAV3 三菜单口径——与 frontend/src/AGENTS.md 硬规则 0 直接冲突。建议下一文档批同 commit 修正（spec 漂移禁止条款）。
2. `lib/navTrack.ts` L18 注释残留「四菜单 home/knowledge/action/settings」字样；PRD 后部重复章节区（L536）残留「四菜单只提供导航」措辞。均为注释级漂移，不影响行为与守卫。

---

## 最终判定：**可收口**

7 项复核主张全部「成立」，证据以仓库原文与本次门禁实测为准（tsc 0 错 / vitest 742 全绿 / build 成功）。两条文档漂移观察（根 AGENTS.md/CLAUDE.md 四菜单字样、navTrack 注释）建议在收口后的文档批处理，不阻断 B3/B4 批次完成认定。
