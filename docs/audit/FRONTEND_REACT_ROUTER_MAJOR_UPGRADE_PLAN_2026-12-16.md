# FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16 — react-router 家族大版本升级立项

> 状态：**已执行（2026-12-18，DEV-0576）**——按本文件 §2 选项 A 升 `react-router-dom@7.18.7`，
> 实测 `npm audit` 生产依赖 0 漏洞、tsc 0 错、vitest 130 files / 935 tests 全绿、`vite build` rc=0，
> CI npm audit 同批由 `::warning::` 转阻断。执行记录见 `docs/SECURITY_AUDIT.md` §3.6。
> 下文 §1–§8 保留为立项时的分析与计划原文（历史依据，不改写）。
> 关联：`docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 议题 3（审计门禁决定 3）· `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`（同批立项）· `docs/SECURITY_AUDIT.md` §3.5
> 证据口径：全部数字来自本机 `frontend/` 实跑（2026-12-16），命令见文末。

---

## 1. 现状与问题

`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`（browserslist 已升 `^4.29.6` 后）：

```
react-router  6.0.0 - 7.18.2
Severity: high
  GHSA-wrjc-x8rr-h8h6  Open redirect via backslash in <Link> and useNavigate（CVE-2025-68470 绕过）
  GHSA-337j-9hxr-rhxg  Arbitrary Constructor Injection via deserializeErrors()（SSR Hydration）
  GHSA-7m2v-44vx-v55w  Open redirect via tab character in redirect() paths
  GHSA-x8j4-g9rr-8j87  Polynomial-time ReDoS in matchPath / matchRoutes 尾斜杠处理
react-router-dom  6.0.0-alpha.0 - 7.17.0  （依赖 react-router 的受影响版本）
→ 2 vulnerabilities (1 moderate, 1 high)
```

**关键事实**：6.x 线最新 `6.30.6` 仍落在受影响区间 `6.0.0 - 7.18.2`；修复版本从 `7.18.3` 起。⇒ **同 major 内无法清零**，只能跨大版本。

**我方实际暴露面**（本机实跑统计）：

| 项 | 实数 |
|---|---|
| 直接依赖 | `react-router-dom` `^6.23.0`（`frontend/package.json:25`） |
| 引用 `react-router-dom` 的文件 | 97 个 |
| `from 'react-router-dom'` 语句 | 96 条 |
| `<Route>` / `<Routes>` | 221 / 28 |
| `<MemoryRouter>`（测试用） | 151 |
| `<Navigate>` / `<Outlet>` / `<Link>` / `<NavLink>` | 34 / 13 / 13 / 3 |
| `<BrowserRouter>` | 1（`App.tsx`） |
| Hook：`useNavigate` / `useLocation` / `useParams` / `useSearchParams` | 42 / 13 / 7 / 6 |
| `useHistory` / `useRouteMatch` | 0（已无 v5 遗留 API） |

**暴露判定**：单机本地应用、无 SSR（`deserializeErrors()` 条目不适用）、路由路径来自代码常量而非用户输入（open-redirect 条目实际触发面极小）、`matchPath` 输入受控（ReDoS 条目风险低）。⇒ **当前风险可控，不构成紧急**，但审计条目持续在册，属「已知但不修」状态，必须在门禁文档中有明确处置。

---

## 2. 目标版本选择

| 选项 | 版本 | 判断 |
|---|---|---|
| **A：`react-router-dom@7.18.7`** | 7.x 最新（官方源实查） | ✅ **推荐**。`react-router-dom` 无 8.x（`npm view react-router-dom@8` → 404）；7.18.7 落在修复区间外 |
| B：`react-router@8.5.4` 直用 | 8.x 最新 | ❌ 8.x 无对应 `react-router-dom`；需先完成 7.x 的 API 迁移（7.x 已把 `react-router-dom` 收敛为 `react-router` 的再导出层），一步跨两级风险叠加 |

**建议路径**：先 `react-router-dom@7.18.7`（v6→v7 官方声明「非破坏性」的平滑升级 + future flags 提前 opt-in），落地稳定后再单独评估是否迁到 `react-router@8`（届时可去 `-dom` 包）。

---

## 3. Breaking changes（v6 → v7）

依据 React Router 官方 v7 升级说明（本机未联网核实细节，落地前须按 §7 实查）：

1. **包结构**：`react-router-dom` 变为 `react-router` 的再导出壳；官方推荐改从 `react-router` 导入。7.x 内 `react-router-dom` 仍可用，故本仓 96 条 import **不强制改**（降低本次 diff 规模）。
2. **Future flags 转正**：v6 中的 `v7_startTransition`、`v7_relativeSplatPath`、`v7_fetcherPersist`、`v7_normalizeFormMethod`、`v7_partialHydration`、`v7_skipActionErrorRevalidation` 在 v7 成为默认行为。本仓 vitest 输出已可见前两条 Future Flag Warning（`ExportActionsCard.test.tsx`），说明当前行为与 v7 默认有差异，需逐条回归。
3. **Node / TS 基线**：v7 要求 Node ≥ 20、TypeScript ≥ 5.x（本仓 TS 版本落地前须实查）。
4. **`json()` / `defer()` 工具**：v7 中标记为 deprecated（指向 `Response.json()` / 原生 Promise），本仓若未用则无影响（落地前 grep 核实）。
5. **`RouterProvider` / data router**：本仓当前用 `<BrowserRouter> + <Routes>` 声明式路由，**未用 data router**，故 loader/action 相关破坏性变更不适用。

**本仓受影响面预估**：主要是第 2 条（future flags 行为差异）+ 第 3 条（基线）；第 1、4、5 条预计零改动。这是「97 文件引用但改动面可能很小」的原因——引用面广 ≠ 改动面广。

---

## 4. 改造与测试计划

| 阶段 | 动作 | 验收 |
|---|---|---|
| P0 基线固化 | 记录当前 `npx vitest run` 的 files/tests 实数与 `npx tsc --noEmit` 0 错；记录 `npm ls react-router-dom` 树 | 基线数字入 `reviews/` |
| P1 预演 | 在分支上仅开全部 v7 future flags（`<BrowserRouter future={{...}}>`），不改版本，跑全量测试 | 若 future flags 下全绿 ⇒ 升级风险≈0；若有红 ⇒ 红点即 v7 行为差异清单 |
| P2 升级 | `npm i react-router-dom@7.18.7 --registry=https://registry.npmjs.org` | lock 仅 react-router 家族及其传递依赖变动 |
| P3 回归 | `npx tsc --noEmit` / `npx vitest run` / `npx vite build` / 手工冒烟 4 菜单路由（`/` `/work` `/knowledge` `/settings`）+ `/action` 直达 | 与 P0 基线同数，0 failed |
| P4 门禁 | `npm audit --omit=dev --audit-level=high` 清零后，CI 的 npm audit 由 `::warning::` 升 `blocking` | 见 §5 |

**测试补充**：现有 151 处 `<MemoryRouter>` 已覆盖路由级渲染，无需新增测试框架；仅需为 P3 的「4 菜单 + `/action` 直达」补 1 条守卫测试（断言 5 条路径均可渲染）。

---

## 5. npm audit 升 blocking 的触发条件

来自 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 3，**照原文**：

升 blocking 的三条触发条件（**满足其一即升**）：

1. `npm audit --omit=dev --audit-level=high` 剩余 high+ 条目 = **0**（即 react-router 大版本落地后），此时阻断才有意义；
2. 新增漏洞位于**同 major 的可修区间**（即 `npm audit fix` 能在不跨大版本的前提下清零）——此时不修属我方责任；
3. 漏洞位于**前端运行时且可被外部输入触发**（如 XSS / 任意代码执行），且无等价缓解——此时即使需大版本也应阻断并立即排期。

**补充约束**：升 blocking 必须与本文件的升级落地**同一批**完成，避免「门禁先红、修复后到」的空窗。

---

## 6. 回滚

- 代码回滚：`git revert` 单个 commit（升级只动 `package.json` / `package-lock.json`，无代码迁移则 revert 即回 v6）。
- 若 P1 预演证明需改代码：改动集中在 import 与 future flags，同样随 commit 一并 revert。
- 无 DB / 数据迁移，无运行时状态，回滚成本 = 一条 `npm ci`。

---

## 7. 落地前须实查（未证实项）

以下未在本轮核实的项，落地前必须用 `WebFetch` / `npm view` 实测并回填本节：

- [ ] react-router v7 官方升级指南原文（breaking changes 完整列表）URL
- [ ] `react-router-dom@7.18.7` 的 `peerDependencies`（React 版本下界）与本仓 React `^18.2.0` 是否相容
- [ ] `react-router-dom` 在 7.x 中作为再导出壳的 deprecation 时间表

已核实（本轮实跑）：

- [x] 本仓 TypeScript `^5.3.3`、React `^18.2.0`、Vite `^5.0.8`（`frontend/package.json`）
- [x] 本仓**未使用** `json()` / `defer()`（grep 零命中）
- [x] 本仓**未使用** data router（`createBrowserRouter` / `RouterProvider` / `useLoaderData` / `useFetcher` 零命中），故 loader/action 类破坏性变更不适用
- [x] 当前实际安装 `react-router-dom@6.30.4`（lock 实查），落在受影响区间 `6.0.0 - 7.18.2`

---

## 8. 验收（本立项的验收，非升级的验收）

| # | 断言 |
|---|---|
| 1 | 本文件存在且 `frontend/package.json` 的 `react-router-dom` 仍为 `^6.x`（未执行升级） |
| 2 | 现状数字（97 文件 / 96 import / 221 Route / 4 条 advisory）与本机实跑一致 |
| 3 | 目标版本明确（7.18.7，理由：`react-router-dom` 无 8.x） |
| 4 | 升 blocking 触发条件照抄决定 3 原文，未改写 |

---

## 附：本文件引用的实测命令

```bash
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org   # → 2 vulnerabilities (1 moderate, 1 high)
cd frontend && npm view react-router-dom@7 version --registry=https://registry.npmjs.org        # → 7.18.7
cd frontend && npm view react-router-dom@8 version --registry=https://registry.npmjs.org        # → 404（无 8.x）
cd frontend && npm view react-router versions --registry=https://registry.npmjs.org             # → 8.5.3 / 8.5.4
grep -rl "react-router-dom" frontend/src | wc -l                                               # → 97
grep -rhoE "from ['\"]react-router-dom['\"]" frontend/src | wc -l                              # → 96
grep -rhoE "<(Route|Routes|MemoryRouter|Navigate|Outlet|Link|NavLink|BrowserRouter)" frontend/src | sort | uniq -c
```
