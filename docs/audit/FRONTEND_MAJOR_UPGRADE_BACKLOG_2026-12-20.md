# FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20 — 前端大版本升级立项（React 19 / Vite 8 / Vitest 5 / jsdom 31）

> 状态：**立项（未执行）**。本文件只定义范围、判据、顺序与验收，**不在本批升级任何大版本**。
> 关联：`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` §2.2（排除项「React 19 / Vite 8 等前端框架大版本 → 单独立项」）· `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1（三维风险判据）与决定 3（门禁阻断/告警）· `docs/SECURITY_AUDIT.md` §3.6/§3.7
> 证据口径：仓库内数字来自本机 `frontend/` 实跑（2026-12-20）；外部事实全部实查官方文档/PyPI/npm registry，URL 见 §8。

---

## 1. 为什么现在需要这份文档

DEV-0576（2026-12-18）把**生产依赖**清零后，把 `npm audit --omit=dev` 升为阻断门。但**开发链（devDependencies）**仍有两类问题，此前只有一条 `::warning::` 信号、没有处置归属：

1. **可在不跨大版本内修掉的**：5 条 high + 2 条其它 → 已由本批（DEV-0586）用非破坏性 `npm audit fix` 清零，见 §2。
2. **只能跨大版本修的**：剩余 10 条（4 critical / 6 moderate），`fixAvailable` 全部标记 `isSemVerMajor: true` —— 即必须动 Vite 8 / Vitest 5 才能修，见 §3。

本文档是第 2 类的**唯一处置入口**：给出判据、依赖顺序、确定性破坏点、验收清单与回滚方式。第 1 类不再进入本 backlog。

---

## 2. 已收口：非破坏性 dev 链修复（DEV-0586，2026-12-21）

### 2.1 做法与边界

只跑 `npm audit fix`（**非** `--force`），只改 `package-lock.json`，**`package.json` 逐字未变**。

### 2.2 实测（本机 `frontend/`，2026-12-20）

| 口径 | 修复前 | 修复后 |
|---|---|---|
| `npm audit`（全树） | 17（7 moderate / 5 high / 5 critical） | **10（6 moderate / 0 high / 4 critical）** |
| `--omit=dev`（生产依赖，CI 阻断口径） | 0 | **0** |

被修掉的包（8 个，均为补丁/次版本内）：`cross-spawn` 7.0.6→7.1.2、`glob` 10.4.5→10.5.0、`nanoid` 3.3.15→3.3.20、`postcss` 8.5.16→8.5.35、`postcss-selector-parser` 6.1.4→6.1.6、`semver` 6.3.1→6.3.2、`source-map-js` 1.2.1→1.3.0、`ws` 8.21.1→8.23.4；另移除无引用包 `cssesc`。

**副作用披露**：其中 3 个包的 `resolved` 从 `registry.npmmirror.com` 改为 `registry.npmjs.org`（mirror 镜像缺该版本所致），属预期；lock 内 mirror 引用 174→171、官方源 185→187，无其它 registry 重写。

### 2.3 回归（全部本机实跑）

| 命令 | 结果 |
|---|---|
| `npx tsc --noEmit` | 0 错 |
| `npx vitest run` | **131 files / 945 tests 全绿**（13.35s） |
| `npx vite build --logLevel error` | rc=0 |
| `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | found 0 vulnerabilities |

回滚：`git revert` 该 commit（仅 `package-lock.json`）+ `npm ci`。

---

## 3. 剩余风险面：10 条，已实测确认「Vite 7 + Vitest 5」即可清零

> **本节结论先于过程**：Vite 8 **不是**清零的必要条件。在隔离副本中从零解析 `vite@7.3.8 + vitest@5.1.2 + @vitest/coverage-v8@5.1.2 + @vitejs/plugin-react@5.2.0`（jsdom 保持 25）→ `npm audit` **found 0 vulnerabilities**。Vite 8 的收益是构建性能（Rolldown），不是安全。

### 3.1 逐条（`npm audit --json` 实测，2026-12-20）

| 包 | 严重度 | 受影响范围 | 直接依赖 | 修复路径 |
|---|---|---|---|---|
| `vite` | **critical** | `<=6.4.5` | 是（devDeps） | `vite@8.4.4` |
| `vitest` | **critical** | `<=4.1.10` | 是 | `vitest@5.1.2` |
| `@vitest/coverage-v8` | **critical** | `<=3.2.7` | 是 | `@vitest/coverage-v8@5.1.2` |
| `tinypool` | **critical** | `<=2.1.1` | 否（← vitest） | 随 vitest 5 |
| `@vitest/mocker` | moderate | `<=4.1.11` | 否 | 随 vitest 5 |
| `vite-node` | moderate | `<=2.2.0-beta.2` | 否 | 随 vitest 5 |
| `esbuild` | moderate | `<=0.24.2` | 否（← vite） | 随 vite 8 |
| `glob` / `minimatch` / `test-exclude` | moderate | 见审计 | 否（← coverage） | 随 coverage 5 |

### 3.2 第一性原理：这 10 条到底意味着什么风险

按 DEV-0572 决定 1 的三维判据（实际兼容性 / 爆炸半径 / 可回滚性）：

| 维度 | 事实 | 推论 |
|---|---|---|
| **暴露面** | 全部在 devDependencies：不进生产 bundle，终端用户拿不到 | 不是「用户可被攻击」，是「开发者机器与 CI 可被执行依赖代码」 |
| **触发条件** | 高危项需**主动运行受影响工具**（如 `vitest --ui` 监听、`vite dev` 被诱导访问特制路径、coverage 解析不可信 mock） | 本仓 CI 不启 `vitest --ui`；dev server 只绑 `127.0.0.1`（`vite.config.ts:44`） |
| **可回滚性** | 大版本 → 需同步改配置/测试写法，回滚不是一条 `pip install` | 必须分批、可独立回滚 |

**结论**：这 10 条不构成「必须今天修」的线上风险，但构成**供应链执行面**的持续敞口；且它们挡住 `npm audit` 全树口径转阻断（决定 3 第 1 条要求「剩余 high+ = 0」，当前 high=0 但 critical=4 仍未满足「全绿」）。因此**立项推进、不与功能批次混做**。

### 3.3 清零所需的最小版本集合（隔离副本实测，2026-12-20）

在 `/tmp` 副本中删除 lock 后从零解析，结果：

| 包 | 当前 | 最小清零版本 | 说明 |
|---|---|---|---|
| `vite` | 5.4.21 | **7.3.8** | `<=6.4.5` 受影响；7.x 已修 |
| `vitest` | 2.1.9 | **5.1.2** | `<=4.1.10` 受影响，故 3.x/4.x 都不够 |
| `@vitest/coverage-v8` | 2.1.9 | **5.1.2** | 需与 vitest 同版本 |
| `@vitejs/plugin-react` | 4.7.0 | **5.2.0** | 4.x peer 不含 vite 7 |
| `jsdom` | 25.0.1 | **不变（25）** | 与漏洞无关，本步不动 |
| `@testing-library/jest-dom` | 6.6.3 | **6.9.1** | 6.6.3 的 matcher 类型不认 Vitest 5 的 `Assertion` |

解析结果：`vite 7.3.8 / vitest 5.1.2 / coverage 5.1.2 / plugin-react 5.2.0 / jsdom 25`，`npm audit` = **0**。

---

## 4. 确定性破坏点（已逐条核实，不是推测）

### 4.1 Vite 5 → 8：`manualChunks` 对象形式被移除【已确认，必修】

- 官方迁移指南原文：「**The object form `output.manualChunks` option is not supported anymore.** The function form `output.manualChunks` is deprecated. Rolldown has the more flexible `codeSplitting` option.」（来源见 §8-3）
- 本仓现状：`frontend/vite.config.ts:100-112` 正是**对象形式**：
  ```ts
  build: { rollupOptions: { output: { manualChunks: {
    'vendor-react': ['react', 'react-dom', 'react-router-dom'],
    'vendor-echarts': ['echarts/core', ...],
  } } } }
  ```
- 影响：若直接升级，vendor 拆包**失效**（退回单一大 chunk 或全量分裂），主 chunk 体积验收（<300KB）会破。**必须改写为 `build.rolldownOptions.output.codeSplitting`（或函数形式过渡）。**
- 当前基线（`dist/assets` 实测）：`vendor-echarts` 625,932 B / `vendor-react` 181,595 B / 最大业务 chunk 136,777 B。

### 4.2 Vite 5 → 8：构建器换 Rolldown + 默认浏览器目标抬升

- Vite 8 以 **Rolldown** 为唯一打包器（官方公告），并称有兼容层自动转换 `esbuild`/`rollupOptions` 配置；但 §4.1 的 `manualChunks` 属**明确除外**。
- 迁移指南：`build.target` / `baseline-widely-available` 默认值抬到 Chrome/Edge 111、Firefox 114、Safari 16.4（对应 Baseline 2026-01-01）。本仓 `tsconfig target: ES2020`，需确认产物语法下限与桌面 Electron 壳（`desktop/main.js`）内嵌 Chromium 版本是否 ≥ 该基线。
- **未证实项**：Electron 壳内 Chromium 具体版本未在本轮实查（属 `desktop/` 面），升级前必须实查。

### 4.3 Vitest 2 → 5：Node 与 Vite 双重门槛

- `vitest@5.1.2`：`engines.node = ^22.12.0 || ^24 || >=26`；`peerDependencies.vite = ^6.4 || ^7 || ^8`。
- 意味着 **vitest 5 不能与 vite 5 共存**，必须先升 vite（≥6.4）。这是**顺序约束**，不是可选项。
- 本仓测试面：131 个测试文件、`vi.mock/vi.spyOn/vi.useFakeTimers` 等调用点合计 230 处 —— 升级需全量回归，不能只看抽样。

### 4.4 jsdom 25 → 31：Node 补丁级门槛 + 移除的旧 API

- `jsdom@31.3.0`：`engines.node = ^22.22.2 || ^24.15 || >=26`。Node 22 线最新为 **v22.24.0**（nodejs.org/dist 实测），满足；但若 CI 使用 `actions/setup-node` 的 `22` 且 runner 缓存了旧补丁，可能出现 engines 警告/失败 → 建议显式 `22.24.0` 或 `24`。
- 本仓 `src/test/setup.ts` 已对 `localStorage`/`matchMedia` 做防御式兜底，属**有利条件**；但仍需跑全量确认 jsdom 31 的行为差异（如 `Storage` 语义、`URL.createObjectURL`）。

### 4.5 React 18 → 19：源码面扫描结果（低风险，但不是零）

| 检查项 | 实测 | 结论 |
|---|---|---|
| `ReactDOM.render` / `hydrate` / `unmountComponentAtNode` | 0 命中 | 已用 `createRoot`（`src/main.tsx:8`），无需 codemod |
| `findDOMNode` / `string refs` / `createFactory` / `react-test-renderer/shallow` | 0 命中 | 不受影响 |
| `propTypes` / 函数组件 `defaultProps` | 0 命中（源码） | 不受影响 |
| `react-dom/test-utils` 的 `act` | 0 命中（已用 `@testing-library/react`） | 不受影响 |
| 全局 `JSX.Element`（React 19 起类型移到 `React.JSX`） | **1 处**：`src/primitives/ErrorBoundary.test.tsx:7` | 需改 `React.JSX.Element` |
| `React.FC` | **1 处**：`src/components/shared/editorial/Stamp.tsx:28` | 可保留（未移除），但建议顺手去 |
| `@types/react` / `@types/react-dom` | 18.3.x → 19.3.4 | 随 react 同步 |
| `echarts-for-react@3.1.0` peer | `react: ^15 || >=16` | 兼容 19 |
| `react-router-dom@7.18.7` peer | `react: >=18` / `react-dom: >=18` | 兼容 19 |
| `@testing-library/react@16.3.2` peer | `react: ^18 || ^19` | 兼容 19 |

**结论**：React 19 对本仓是**低破坏面**升级（1 处类型 + 1 处风格），主要工作量在**全量回归**而非改代码。

### 4.6 其它需要一并确认的

- `@vitejs/plugin-react@6` 只声明 `vite: ^8.0.0`，且 peer 引入 `oxc-transform-react` / `@rolldown/plugin-babel` / `babel-plugin-react-compiler`；若走 Vite 8，插件需同步升 6 并处理新 peer。折中路径：`@vitejs/plugin-react@5` 同时支持 `^4.2 || ^5 || ^6 || ^7 || ^8`，可作为过渡。
- Tailwind 3.4 + PostCSS 8.5：Vite 8 的 CSS 处理链变化可能影响 `autoprefixer`/`postcss` 行为，需用构建产物对比（`dist/assets/*.css` 体积与 hash）。

---

## 5. 建议的执行顺序（每步独立可回滚）

> 原则：**先去掉「只能靠大版本修」的 critical，再动框架大版本**；每一步都以「全量测试 + 构建 + e2e 冒烟」为出口。

| 步 | 内容 | 出口验收 | 回滚 |
|---|---|---|---|
| **S1** | Vitest 2 → 3（同 vite 5 兼容线内的最后一个 major），清 `@vitest/coverage-v8` 旧链 | `vitest run` 131 files 全绿；`npm audit` 的 vitest 家族 critical 下降 | `git revert` + `npm ci` |
| **S2** | Vite 5 → 7.3.8（**不直接到 8**）+ `@vitejs/plugin-react@5` | `vite build` rc=0；`manualChunks` 对象形式在 7 仍可用；chunk 体积对比不退化 | 同上 |
| **S3** | Vitest 3 → 5 + `@vitest/coverage-v8@5.1.2`（此时 peer vite 已 ≥6.4） | 131 files 全绿；覆盖率阈值不下降（lines 57.05 等） | 同上 |
| **S4** | Vite 7 → 8.4.4：`manualChunks` → `build.rolldownOptions.output.codeSplitting`；`@vitejs/plugin-react@6` | `vite build` rc=0；vendor chunk 拆分与体积验收（<300KB 主 chunk）达标；e2e 冒烟四菜单 | 同上 |
| **S5** | jsdom 25 → 31（Node 显式 22.24+/24） | `vitest run` 全绿；`src/test/setup.ts` 兜底仍生效 | 同上 |
| **S6** | React 18 → 19 + `@types/react*` 19：改 `ErrorBoundary.test.tsx` 的 `JSX.Element` | `tsc` 0 错；全量 945 测试；e2e 四菜单 | 同上 |

> 为什么 S1/S3 分两次而不是一次到 5：Vitest major 间的 mock/环境语义变化较多，一次跨 3 个 major 出问题难定位；分两步可把「测试框架语义」与「构建器语义」问题分开。

---

## 6. 验收清单（升级批次必须全过）

```bash
cd frontend
npx tsc --noEmit                                            # 0 错
npx vitest run                                              # 131 files / ≥945 tests 全绿
npx vite build --logLevel error                             # rc=0
npm audit --omit=dev --audit-level=high \
  --registry=https://registry.npmjs.org                     # found 0 vulnerabilities（保持）
npm audit --registry=https://registry.npmjs.org             # 目标：0 条（全树口径）
```

另需（CI 侧，已有 job 覆盖）：`e2e-smoke` 四菜单直达路由通过；`frontend` job 的 `npm audit --omit=dev` 仍为阻断。

---

## 7. 需 owner 拍板的决策卡

### 决策卡 A：是否现在启动 S1–S3（测试链，不动构建器）

- **选项 A1：现在启动**。收益：先清 vitest 家族 critical，风险面最小（不碰 Vite 构建）。代价：约 1 个批次工作量 + 全量回归。风险：低（不动 `vite.config.ts` 的 `manualChunks`）。依据：§3.1 的 4 条 critical 中 3 条属 vitest 家族。
- **选项 A2：等 Vite 8 一起做**。收益：只做一次全量回归。代价：critical 敞口延长；且 S4 的 `manualChunks` 改造与测试链问题会叠加，定位成本更高。风险：中。依据：§4.1/§4.3 的顺序约束。
- **建议：A1**。理由：把「确定性破坏点」（§4.1）留到最后单独一批，前面几批都只动依赖版本、不动配置。

### 决策卡 B：Vite 8 的 vendor 拆分改造方式

- **选项 B1：改 `codeSplitting`（Rolldown 原生）**。收益：官方推荐路径，长期正确。代价：需重写 §4.1 的 12 行配置并对比 chunk 体积。风险：中（新 API，需实测）。
- **选项 B2：临时用函数形式 `manualChunks`（已 deprecated）**。收益：改动最小、语义与现在一致。代价：官方已标 deprecated，未来仍要迁。风险：低但技术债确定。
- **建议：B1**，一次到位；B2 只作为 S4 卡住时的退路。

### 决策卡 C：CI 的 Node 版本固定

- **选项 C1：显式 `22.24.0`**。收益：满足 jsdom 31 / vite 8 的补丁级要求且可控。代价：需随 Node 安全补丁周期性抬版本。风险：低。
- **选项 C2：升 `24`**。收益：更高基线，减少补丁抬升频率。代价：与 Electron 壳/本机 26 的差异面变大。风险：中。
- **建议：C1**，与当前 `engines` 现实最接近；升 24 另开批次。

---

## 8. 外部事实来源（实查，2026-12-20）

1. React 19 升级指南（移除 `react-dom/test-utils` 的 `act`、`findDOMNode`、`string refs`、`createFactory`、`react-test-renderer/shallow`、函数组件 `propTypes`/`defaultProps`）：<https://react.dev/blog/2024/04/25/react-19-upgrade-guide>（HTTP 200 实取）
2. Vite 8 公告（Rolldown 为唯一打包器；"Vite 8 requires Node.js 20.19+, 22.12+"；兼容层自动转换 esbuild/rollupOptions）：<https://vite.dev/blog/announcing-vite8>（HTTP 200 实取）
3. Vite 迁移指南（"**The object form `output.manualChunks` option is not supported anymore**"；默认浏览器目标 Chrome/Edge 111、Firefox 114、Safari 16.4）：<https://vite.dev/guide/migration>（HTTP 200 实取）
4. Node 发行版索引（v22 最新 `v22.24.0`、v24 最新 `v24.24.0`、v26 最新 `v26.15.1`）：<https://nodejs.org/dist/index.json>（HTTP 200 实取）
5. npm registry 实查（`vite@8.4.4` engines `^20.19 || >=22.12`；`vitest@5.1.2` engines `^22.12 || ^24 || >=26` 且 peer `vite ^6.4 || ^7 || ^8`；`jsdom@31.3.0` engines `^22.22.2 || ^24.15 || >=26`；`@vitejs/plugin-react@6.3.1` peer `vite ^8`；`@vitejs/plugin-react@5` peer 含 `^7 || ^8`；`vite@7` 最新 `7.3.8`）：`npm view <pkg> version engines peerDependencies --registry=https://registry.npmjs.org`

> 未证实项：Electron 壳内嵌 Chromium 的具体版本（`desktop/` 面未在本轮实查）——S4 前必须实查并记录。

---

## 9. 与既有文档的关系

- `DEP_UPGRADE_BATCH_2026-12-16.md` §2.2 的「React 19 / Vite 8 单独立项」一行 → **由本文件承接**；后端小版本批次（DEV-0572）不因此改变。
- `FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md` 已执行完毕（DEV-0576），不在本 backlog 范围。
- 本文件新增的处置顺序与决策卡，需 owner 拍板后再落执行计划；拍板结果写回本文件 §7 并登记 DEV_LOG。
