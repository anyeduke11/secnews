# FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20 — 前端大版本升级立项（React 19 / Vite 8 / Vitest 5 / jsdom 31）

> 状态：**第一部分已执行（2026-12-24，DEV-0594）：测试/构建链 Vite 5→7.3.8 + Vitest 2→4.1.12 + jsdom 25→31.3.0，npm audit 全树 12→0，覆盖率门禁已按新口径重定基线**。**Vite 8 / React 19 仍未执行**，见 §5。
> 关联：`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` §2.2（排除项「React 19 / Vite 8 等前端框架大版本 → 单独立项」）· `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1（三维风险判据）与决定 3（门禁阻断/告警）· `docs/SECURITY_AUDIT.md` §3.6/§3.7
> 证据口径：§3.3 之前的数字来自隔离副本（2026-12-20/21）；§3.5 之后的根因与 §3.7 执行结果来自本机 `frontend/` 真仓库实跑（2026-12-24）；外部事实全部实查官方文档/npm registry，URL 见 §8。

---

## 1. 为什么现在需要这份文档

DEV-0576（2026-12-18）把**生产依赖**清零后，把 `npm audit --omit=dev` 升为阻断门。但**开发链（devDependencies）**仍有两类问题，此前只有一条 `::warning::` 信号、没有处置归属：

1. **可在不跨大版本内修掉的**：5 条 high + 2 条其它 → 已由本批（DEV-0586）用非破坏性 `npm audit fix` 清零，见 §2。
2. **只能跨大版本修的**：2026-12-20 为 10 条（4 critical / 6 moderate）；2026-12-24 复查已增至 **12 条（4 critical / 2 high / 6 moderate）**——新增 `jsdom`/`parse5` 两条 high（`jsdom 20.0.0–27.0.0` 经 `parse5` 传入，修复版 `31.3.0`），说明「只等大版本」期间敞口还在扩大。**已按 §5 执行测试/构建链升级并清零**，见 §3.7。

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

## 3. 风险面与清零路径（12 条 → 已清零；Vite 8 不是必要条件）

> **本节结论先于过程**：Vite 8 **不是**清零的必要条件。2026-12-24 实跑 `vite@7.3.8 + vitest@4.1.12 + @vitest/coverage-v8@4.1.12 + @vitejs/plugin-react@5.2.0 + jsdom@31.3.0` → `npm audit` **found 0 vulnerabilities**，并已落真仓库（§3.7）。Vite 8 的收益是构建性能（Rolldown），不是安全。
> 2026-12-20 的「vitest 5 才够」结论已被 2026-12-24 复核修正：`vitest 4.1.11+` 已修复 `<=4.1.10` 的 critical，故**最小清零集合停在 Vitest 4**。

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

### 3.3 清零所需的最小版本集合（隔离副本实测，2026-12-20 / 21）

在 `/tmp` 副本中删除 lock 后从零解析，结果：

| 包 | 当前 | 最小清零版本 | 说明 |
|---|---|---|---|
| `vite` | 5.4.21 | **7.3.8** | `<=6.4.5` 受影响；7.x 已修 |
| `vitest` | 2.1.9 | **4.1.12**（或 5.1.2） | `<=4.1.10` 受影响；**4.1.11/4.1.12 已修复**，无需强制到 5 |
| `@vitest/coverage-v8` | 2.1.9 | **4.1.12**（或 5.1.2） | 需与 vitest 同版本 |
| `@vitejs/plugin-react` | 4.7.0 | **5.2.0** | 4.x peer 不含 vite 7 |
| `jsdom` | 25.0.1 | **不变（25）** | 与漏洞无关，本步不动 |
| `@testing-library/jest-dom` | 6.6.3 | **6.9.1** | 6.6.3 的 matcher 类型不认 Vitest 5 的 `Assertion` |

解析结果：`vite 7.3.8 / vitest 5.1.2 / coverage 5.1.2 / plugin-react 5.2.0 / jsdom 25`，`npm audit` = **0**。
另一组实测：`vite 7.3.8 / vitest 4.1.12 / coverage 4.1.12 / plugin-react 5.2.0` 同样 `npm audit` = **0**，且跨越版本更少。

### 3.4 组合矩阵（2026-12-20/21 隔离副本；2026-12-24 复核修订）

> ⚠️ **2026-12-24 修订**：下表 2026-12-20 版的「vite 7 + vitest 4 漏洞 = 0」已**过期**——当时 `jsdom 25` 尚未进入公告库；
> 2026-12-24 复查 `jsdom 20.0.0–27.0.0` 经 `parse5` 有 2 条 high，故**只升 vite/vitest 不可能清零，必须同时升 jsdom 31**。
> 「覆盖率门禁」一列的失败，已在 §3.5 查明是**度量口径换代**而非覆盖率下降，并在 §3.7 用重定基线解决。

| 组合 | 漏洞 | tsc | 测试 | 覆盖率门禁（旧阈值） | 构建 |
|---|---|---|---|---|---|
| 现状（12-20）vite 5.4.21 / vitest 2.1.9 | 10 | 0 错 | 945 passed | 通过（lines 74.12 / branches 80.32） | rc=0 |
| vite 7.3.8 / vitest **3.2.7** / plugin-react 5.2.0 | 7（2 critical） | 0 错 | 945 passed | 通过（lines 75.09 / branches 80.69） | rc=0 |
| vite 7.3.8 / vitest **4.1.12** / plugin-react 5.2.0 / jsdom 25 | 0* | 7 错 → 修正后 0 | 945 passed | 失败（branches 60.68 < 76.39） | rc=0 |
| vite 7.3.8 / vitest **5.1.2** / plugin-react 5.2.0 / jsdom 25 | 0* | 0 错（修正后） | 945 passed | 失败（branches 60.58） | rc=0 |
| vite **8.4.4** / vitest 5.1.2 / plugin-react **6.3.1** | 0* | 1036 错 | 945 passed | 失败（branches 60.58） | **失败**（`manualChunks` 对象形式报错） |

\* 该「0」不含 2026-12-24 新披露的 `jsdom`/`parse5` 两条 high；把 jsdom 升到 31.3.0 后才是真 0（§3.7 实测）。

### 3.5 覆盖率「塌缩」的根因：不是覆盖率下降，是度量口径换代（2026-12-24 定位）

**结论先说**：Vitest 4/5 起 `@vitest/coverage-v8` 改用 `ast-v8-to-istanbul`（AST remap，与 Istanbul 语义对齐）。
旧 v8 统计的是 **Vite 转换后的生成行**，新 v8 统计的是**源码语句**。两套分母不可比，**不是覆盖率掉了 20pp**。

**决定性对照**（同一份源码、同一台机器，只换度量器）：

| 度量器 | 统计总行数 | lines | branches（covered/total） | functions（covered/total） |
|---|---|---|---|---|
| vitest 2 + 旧 v8（历史口径） | 30,977 | 74.12% | 80.29%（5,368/6,685） | 66.31%（1,018/1,535） |
| **vitest 2 + istanbul** | **8,650** | **69.08%** | **60.03%（5,415/9,020）** | **61.87%（2,058/3,326）** |
| vitest 4.1.12 + 新 v8 | 8,648 | 69.11% | 60.62%（5,468/9,020） | 62.05%（2,064/3,326） |
| vitest 5.1.2 + 新 v8 | 8,647 | 69.11% | 60.58%（5,465/9,020） | 61.87%（2,058/3,326） |

⇒ **旧 vitest 2 上的 istanbul 就已经是 8,650 行 / 9,020 分支**，与新 v8 几乎逐项一致。所以变化来自
「v8 从生成行口径切到源码语句口径」，**与 Vitest 4/5 无关，也与 Vite 7 无关**（§3.4 里 vite 7 + vitest 3 仍走旧口径，所以「看起来正常」）。

**为什么 `App.tsx` 从 13 行变 1 行**：新口径按**语句**记行，`App.tsx` 整个组件体是一个 `return (<Provider>…)` 语句，
其范围跨 15–395 行也只记 1 条语句；同理 `messages.en-US.ts`（一个巨大对象字面量）从 360 行变 1 行。
这是新口径的**粒度局限**（大字面量/单语句组件会被压缩成 1 行），不是丢覆盖。反证（**同源码换度量器**，见上表）：旧源码 istanbul 已覆盖 branches **5,415** / functions **2,058**，新 v8 为 **5,465 / 2,063**（total 同为 9,016–9,020 / 3,326），被覆盖点位**上升**。注意：旧 v8 的 5,367/1,017 与 istanbul 计数规则不同，不可跨度量器直接相减。

**已排除的因素**（逐项实跑）：Vite 版本、`@vitejs/plugin-react` 版本、`defineConfig` 导入来源、coverage provider（v8 与 istanbul 同结论）、pool（threads/forks 同结论）、Node 版本（Node 22.24 与 Node 26.4 同结论，差 0.06pp）。

**因此阈值处理**：B0 基线（57.05/76.39…）是旧口径的值，**不能直接套用到新口径**。按 `FRONTEND_REWRITE_V1_PLAN.md` §7.2「基线 = 当前实测、只升不降」的**原意**，正确做法是用新口径**重测一次基线**并据此设阈值（§3.7），而不是把覆盖率真降 20pp。

### 3.6 升级必须同批做的测试修正（3 类，已实测；已落到真仓库）

1. **类型收紧（Vitest 4+）**
   - `@testing-library/jest-dom` `6.6.3 → 6.9.1`，`src/test/setup.ts` 首行改 `import '@testing-library/jest-dom/vitest';`（否则 matcher 类型不认 Vitest 的 `Assertion`）。
   - `src/shell/DegradedBanner.test.tsx`：`mockHealth()` 的返回类型改为 `as unknown as typeof fetch`（**改工厂 1 处**，替代原先逐个赋值点加 6 处断言）。
   - `src/components/settings/AutoIntakeCard.test.tsx`：`stubFetch(patchSpy: ReturnType<typeof vi.fn>)` → `(payload?: unknown) => void`。
2. **jsdom 31 行为变化（与 Vitest 无关，单独一类）**
   - `src/components/shared/editorial/InfiniteCanvas.test.tsx`：jsdom 31 的 cssstyle 会**省略零值并规范空格**（`translate(0px,0px)` → `translate(0px)`）。
     原断言字符串包含匹配会误判。改为**解析数值后断言** `expectTranslate(x, y)`，与序列化文本解耦。
   - `src/components/search/UnifiedSearchPage.test.tsx`：jsdom 31 的 cssstyle **不再解析 inline style 里的 `var()`**，`toHaveStyle({color:'var(--accent)'})` 恒失败。
     改为断言内联声明文本本身（`style` 属性含 `var(--accent)`）——断言的仍是「该 chip 被选中后用了 accent 色」这一业务意图。
3. **兼容性验证**：上述 5 处修正在**旧栈（vitest 2 + jsdom 25）与新栈（vitest 4 + jsdom 31）上均全绿**，因此可以先落测试修正、再落版本升级，两步各自可回滚。

### 3.7 执行结果（2026-12-24，真仓库 `frontend/`，DEV-0594）

**版本落点**（`package.json` 仅 6 行变动）：`vite 5.0.8→^7.3.8`、`vitest 2.1.8→^4.1.12`、`@vitest/coverage-v8 2.1.9→^4.1.12`、`@vitejs/plugin-react 4.2.1→^5.2.0`、`jsdom 25.0.1→^31.3.0`、`@testing-library/jest-dom 6.6.3→^6.9.1`。
**为何停在 Vite 7 / Vitest 4 而不是 8 / 5**：清零不需要它们（Vite 8 是 Rolldown 构建器变更，破坏 `manualChunks` 对象形式；Vitest 5 无额外安全收益）。少跨两个 major = 少两类迁移风险。

| 验收项 | 命令 | 实测结果 |
|---|---|---|
| 生产依赖审计（CI 阻断门） | `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | **found 0 vulnerabilities** |
| 全树审计 | `npm audit --registry=https://registry.npmjs.org` | **found 0 vulnerabilities**（升级前 12：4 critical / 2 high / 6 moderate） |
| 类型 | `npx tsc --noEmit` | **0 错** |
| 单测 + 覆盖率门禁 | `npx vitest run --coverage` | **131 files / 945 tests 全绿**（提交态；主工作树当时为 132/946，多出的 1 个是并行批次未提交的 `advice.flow.contract.test.ts`，CI 亦为 131/945）；lines 69.09–69.14 / statements 66.47–66.60 / functions 61.85–62.23 / branches 60.58–60.68（阈值 68.9/66.3/61.7/60.4，全过） |
| 构建 | `npx vite build --logLevel error` | **rc=0**；`vendor-echarts` 625,333 B（升级前 625,932）、`vendor-react` 181,539 B（升级前 181,595），**未增大** |
| e2e 冒烟 | Playwright `--grep @smoke`（隔离端口 8899/8124，临时库） | **9/9 passed**（四菜单直达、移动抽屉、对比度 AA） |
| 干净安装（CI 口径 Node 22.24.0） | `npm ci` → `tsc` → `vitest --coverage` → `vite build` | 240 包安装成功；**945/945 全绿**；audit 0/0；build rc=0 |

**净效果**：dev 链漏洞 **12 → 0**；覆盖率门禁从「旧口径 57.05/76.39」迁移到「新口径 68.9/60.4」，
**同源码换度量器对照下，被覆盖的分支/函数绝对数上升**（istanbul 5,415/2,058 → 新 v8 5,465/2,063），说明门禁没有放水，只是换了把尺子。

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
- **已核实（2026-12-24）**：Electron 壳 `desktop/package.json` 锁 `electron 45.6.0`，二进制内实测 `Chrome/156.0.8078.114` —— 远高于 Vite 8 默认基线 Chrome 111，**不构成阻塞**。

### 4.3 Vitest 2 → 5：Node 与 Vite 双重门槛

- `vitest@5.1.2`：`engines.node = ^22.12.0 || ^24 || >=26`；`peerDependencies.vite = ^6.4 || ^7 || ^8`。
- 意味着 **vitest 5 不能与 vite 5 共存**，必须先升 vite（≥6.4）。这是**顺序约束**，不是可选项。
- 本仓测试面：131 个测试文件、`vi.mock/vi.spyOn/vi.useFakeTimers` 等调用点合计 230 处 —— 升级需全量回归，不能只看抽样。

### 4.4 jsdom 25 → 31：engines 门槛 + 2 处断言口径变化【已执行】

- `jsdom@31.3.0`：`engines.node = ^22.22.2 || ^24.15 || >=26`。Node 22 线最新为 **v22.24.0**（nodejs.org/dist 实测）；CI `actions/setup-node` 的 `"22"` 解析到最新补丁，**实测通过**（§3.7 干净安装列）。
- 行为差异**只有 2 处，且都是测试断言口径**，不是产品行为：① cssstyle 序列化省略零值/规范空格；② 不再解析 inline style 的 `var()`。修法见 §3.6-2，已落库。
- 其余（`Storage` 语义、`matchMedia` 兜底）全量 945 测试未见回归。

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

## 5. 执行顺序（S1/S1b 已完成；S2–S4 待排期）

> 原则：**先清「只能靠大版本修」的 critical（已完成），再动框架大版本（未做）**；每步以「全量测试 + 覆盖率门禁 + 构建 + e2e 冒烟」为出口。

| 步 | 内容 | 状态 / 出口验收 | 回滚 |
|---|---|---|---|
| **S1** | 测试修正与版本升级**同批**：Vitest 2→4.1.12 + Vite 5→7.3.8 + plugin-react 5.2.0 + jsdom 31.3.0 + jest-dom 6.9.1 + 覆盖率阈值按新口径重定（§3.5/§3.7） | ✅ **已完成 (DEV-0594)**：131 files / 945 tests 全绿（提交态 = CI）；coverage 69.09–69.14 / 60.58–60.68；build rc=0；e2e 9/9；audit 0 | `git revert` + `npm ci` |
| **S1b** | （原 S2/S5 合并）jsdom 25→31 的 2 处断言修正 | ✅ 已随 S1 一并完成（§3.6-2） | 同上 |
| **S2** | Vite 8.4.x：`manualChunks` 对象形式 → `build.rolldownOptions.output.codeSplitting`；`@vitejs/plugin-react@6` | ⏳ **待做**。收益是构建性能（Rolldown），**不是安全**；无漏洞压力。出口：build rc=0、vendor chunk 拆分与体积不退化、e2e 四菜单 | 同上 |
| **S3** | React 18→19 + `@types/react*` 19 | ⏳ **待做**。低破坏面：源码仅 `Stamp.tsx:28` 用 `React.FC`（可保留）+ `ErrorBoundary.test.tsx:7` 用全局 `JSX.Element`（需改 `React.JSX.Element`）；`ReactDOM.render`/`findDOMNode`/`string refs`/`createFactory` 零命中。出口：tsc 0 错 + 全量 945 + e2e 四菜单 | 同上 |
| **S4** | （可选）Vitest 4→5 | ⏳ 无必要。4.1.12 已清零，5.x 仅多跨一个 major；做与不做以 S2/S3 之后是否另有收益为准 | 同上 |

> 为什么 S1 合成一步而不是原来拆 S1/S2/S3：实测「vite 7 + vitest 3」仍余 2 critical，拆步只会让中间态长期带洞；且 Vitest 4 不要求 Vite 8（peer 接受 `^6 || ^7 || ^8`），故**一次到位到 vite 7 + vitest 4** 是跨版本最少且漏洞清零的路径。

---

## 6. 验收清单（升级批次必须全过）

```bash
cd frontend
npx tsc --noEmit                                            # 0 错
npx vitest run --coverage                                   # 131 files / 945 tests 全绿 + 覆盖率门禁
npx vite build --logLevel error                             # rc=0
npm audit --omit=dev --audit-level=high \
  --registry=https://registry.npmjs.org                     # found 0 vulnerabilities（CI 阻断门）
npm audit --registry=https://registry.npmjs.org             # found 0 vulnerabilities（全树）
```

另需（CI 侧已有 job 覆盖）：`e2e-smoke` 四菜单直达路由通过。

> 覆盖率阈值现为 **lines 68.9 / statements 66.3 / functions 61.7 / branches 60.4**（新口径，§3.7；= 实测下界 − 约 0.2pp 余量）。
> 若后续再升 Node major 或 coverage 实现，须先在同一源码上重测基线，**不得直接沿用或下调**。

---

## 7. 需 owner 拍板的决策卡（S1 完成后更新）

### 决策卡 A：Vite 8 是否现在做

- **选项 A1：暂不做**。收益：当前 audit 已 0，Vite 7 稳定运行；不碰 `manualChunks` 与 Rolldown 兼容层。代价：构建性能收益（Rolldown 更快）延后。风险：低。依据：§3.7 已清零，Vite 8 无安全收益。
- **选项 A2：现在做**。收益：构建提速 + 提前暴露 Rolldown 兼容问题。代价：`manualChunks` → `codeSplitting` 重写 + chunk 体积重验 + e2e。风险：中（§4.1 确定性破坏点）。
- **建议：A1**（按需再做）。理由：本次任务目标是「漏洞清零 + 覆盖率门禁不破」，已达成；构建器换代属性能优化，宜与功能批次解耦。

### 决策卡 B：Vite 8 若做，vendor 拆分怎么改

- **选项 B1：改 `codeSplitting`（Rolldown 原生）**。收益：官方推荐路径。代价：重写 `vite.config.ts:100-112` 并对比 chunk。风险：中。
- **选项 B2：函数形式 `manualChunks`（已 deprecated）**。收益：改动最小。代价：确定的技术债。风险：低但需再迁一次。
- **建议：B1**；B2 仅作退路。

### 决策卡 C：CI 的 Node 版本

- **选项 C1：维持 `"22"` 浮动到最新补丁**。收益：零维护、自动拿安全补丁；jsdom 31 的 `^22.22.2` 门槛由最新补丁满足（Node 22.24.0 实测通过，§3.7）。代价：补丁版本不可复现（极小概率行为差异）。
- **选项 C2：显式钉 `22.24.0`**。收益：完全可复现。代价：需随安全补丁手工抬版本。
- **建议：C1**（保持现状）。理由：已在 Node 22.24.0 干净安装全绿；钉死补丁反而增加维护负担。

---

## 8. 外部事实来源（实查，2026-12-20）

1. React 19 升级指南（移除 `react-dom/test-utils` 的 `act`、`findDOMNode`、`string refs`、`createFactory`、`react-test-renderer/shallow`、函数组件 `propTypes`/`defaultProps`）：<https://react.dev/blog/2024/04/25/react-19-upgrade-guide>（HTTP 200 实取）
2. Vite 8 公告（Rolldown 为唯一打包器；"Vite 8 requires Node.js 20.19+, 22.12+"；兼容层自动转换 esbuild/rollupOptions）：<https://vite.dev/blog/announcing-vite8>（HTTP 200 实取）
3. Vite 迁移指南（"**The object form `output.manualChunks` option is not supported anymore**"；默认浏览器目标 Chrome/Edge 111、Firefox 114、Safari 16.4）：<https://vite.dev/guide/migration>（HTTP 200 实取）
4. Node 发行版索引（v22 最新 `v22.24.0`、v24 最新 `v24.24.0`、v26 最新 `v26.15.1`）：<https://nodejs.org/dist/index.json>（HTTP 200 实取）
5. npm registry 实查（`vite@8.4.4` engines `^20.19 || >=22.12`；`vitest@5.1.2` engines `^22.12 || ^24 || >=26` 且 peer `vite ^6.4 || ^7 || ^8`；`jsdom@31.3.0` engines `^22.22.2 || ^24.15 || >=26`；`@vitejs/plugin-react@6.3.1` peer `vite ^8`；`@vitejs/plugin-react@5` peer 含 `^7 || ^8`；`vite@7` 最新 `7.3.8`）：`npm view <pkg> version engines peerDependencies --registry=https://registry.npmjs.org`
6. **2026-12-24 追加实查**（S1 落地依据）：`vite@7.3.8` engines `^20.19 || >=22.12`（Node 22.24 满足）；`vitest@4.1.12` engines `^20 || ^22 || >=24`、peer `vite ^6 || ^7 || ^8`、`@vitest/coverage-v8` peer **精确 `4.1.12`**（须同版本）；`jsdom@31.3.0` engines `^22.22.2 || ^24.15 || >=26`。
7. Electron 壳 Chromium 版本：`desktop/node_modules/electron/dist` 二进制内实测 `Chrome/156.0.8078.114 Electron/45.6.0`（`strings` 直读，非文档推断）。

> 原「未证实项：Electron 内嵌 Chromium 版本」**已于 2026-12-24 实查关闭**（第 7 条）。

---

## 9. 与既有文档的关系

- `DEP_UPGRADE_BATCH_2026-12-16.md` §2.2 的「React 19 / Vite 8 单独立项」一行 → **由本文件承接**；后端小版本批次（DEV-0572）不因此改变。
- `FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md` 已执行完毕（DEV-0576），不在本 backlog 范围。
- 2026-12-24：S1（测试/构建链升级 + 漏洞清零 + 覆盖率重定基线）已执行并登记 `DEV-0594`，`docs/SECURITY_AUDIT.md` §3.8 同步留痕；S2–S4 的决策卡见 §7，拍板后写回本文件并登记 DEV_LOG。
- `docs/SECURITY_AUDIT.md` §3.7 的 dev 链「修复需跨 vitest 5 / Vite 8」表述已按实测更正为「跨 vitest 4 / Vite 7 即可」。
