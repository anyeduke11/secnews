# B-FRONTEND-DEPS-2026-12-24 独立复核（fd281a3e）

复核者：无上下文只读复核。所有数字均来自本人实跑，未采信提交信息/文档自述。
环境：Node v22.24.0（`/tmp/node-v22.24.0-darwin-arm64/bin`），隔离 checkout `/tmp/hs-verify`（= `fd281a3e`，node_modules 已装）；对照组 `/tmp/hs-old`（= 父提交 `6cdaf612`，本人 `npm ci` 全新安装）。

| # | 断言 | 结论 | 复现命令 | 关键输出 |
|---|---|---|---|---|
| 1 | 提交只含 14 文件、无无关改动，ci.yml 仅 3 行注释变化 | **成立** | `git show --stat fd281a3e` | 14 个文件（`git show --name-only \| grep -c '\|'` = 14）；ci.yml diff 仅 `@@ -252,7 +252,8 @@` 三行注释（旧 1 行阈值注释 → 新 2 行口径说明），无逻辑改动 |
| 2 | package.json 6 处版本变更一致；lock 一致、`npm ls` 无 invalid | **成立** | `npm ls vite vitest jsdom @vitejs/plugin-react @vitest/coverage-v8 @testing-library/jest-dom` | vite@7.3.8 / vitest@4.1.12 / coverage-v8@4.1.12 / plugin-react@5.2.0 / jsdom@31.3.0 / jest-dom@6.9.1，全部 deduped，无 invalid。package.json 6 处 diff（jest-dom/plugin-react/coverage-v8/jsdom/vite/vitest）与提交信息逐项吻合 |
| 3a | 升级后 audit 全清 0 | **成立** | `npm audit --omit=dev --audit-level=high --registry=…` / `npm audit --registry=…` | 两者均 `found 0 vulnerabilities` |
| 3b | 升级前为 12（4C/2H/6M） | **成立** | `/tmp/hs-old`（父提交）`npm ci` 后 `npm audit` | `12 vulnerabilities (6 moderate, 2 high, 4 critical)` |
| 4 | 覆盖率阈值重定非「放水」，是换度量口径 | **成立（关键项）** | 见下方专项 | 旧 v8 分母 30,968 生成行 vs 新 v8 分母 8,645 源码行；**branches covered 5,367→5,465、functions covered 1,017→2,063（绝对数上升）**；同源码 istanbul 复测 69.06/60.02/61.84 ≈ 新 v8 69.09/60.61/62.02，证明是度量器换代而非覆盖损失 |
| 5 | 5 处测试改动未削弱断言 | **成立** | 逐条读 diff + 读组件源码 | 见下方专项，4 处为类型/序列化适配，1 处（UnifiedSearchPage）断言改口径但业务守卫能力保留 |
| 6 | 构建未破坏、vendor chunk 仍在且未增大 | **成立** | `npx vite build --logLevel error` | rc=0；`vendor-echarts` 625,333 B（旧 625,932）、`vendor-react` 181,539 B（旧 181,595），均略降；业务 chunk 全部与旧版持平或略降（如 SettingsPage 136,777→134,156） |
| 7a | 文档 §3.5/§3.7 数字与实测一致（±0.1pp） | **基本成立，1 处口径差异** | 实跑对照 | §3.5 旧 v8「74.12/80.29/66.31」本人实测 74.11/80.33/66.16，§3.7 新 v8「69.14/66.60/62.23/60.68」本人实测 69.09/66.50/62.02/60.61，均在 ±0.1pp 内（Node 版本差）。**但「132 files / 946 tests」本人实测为 131 files / 945 tests**（详见复核限制） |
| 7b | SECURITY_AUDIT §3.8 命令与结论与现状相符 | **成立** | 读 §3.8 + 逐条实跑其列出的命令 | 命令均有效、结论均复现（audit 0/0、tsc 待他批、vitest 全绿、build rc=0）。§3.8 同样写「132 files / 946 tests」，同 7a 的口径差异 |
| 8 | 可回滚（diff 自包含，无迁移/不可逆配置） | **成立** | `git show --name-only fd281a3e \| grep -iE 'migration\|\.sql\|\.env\|feature_gates'` | `NONE`；改动仅 package.json / lock / vite.config.ts / 5 测试 / 文档 / ci 注释。`git revert fd281a3e && npm ci` 可回到升级前（lock 完整回退，无 DB 迁移、无环境依赖） |

## 专项：断言 4（阈值是否放水）

**旧栈（父提交 6cdaf612，旧 v8）**——历史口径基线：
```
lines 74.11 (22,951/30,968)  branches 80.33 (5,367/6,681)  functions 66.16 (1,017/1,537)
```

**新栈（fd281a3e，新 v8 = AST remap）**：
```
lines 69.09 (5,973/8,645)  statements 66.50 (6,698/10,071)
branches 60.61 (5,465/9,016)  functions 62.02 (2,063/3,326)
```

**决定性反证（本人独立复现，非采信文档）**：在同一份**旧源码**上把 coverage provider 换成 istanbul（标准 AST 度量器，与 vitest 4 新 v8 同口径）：
```
npx vitest run --coverage --coverage.provider=istanbul   （在 /tmp/hs-old，@vitest/coverage-istanbul@2.1.9）
→ All files: Stmts 66.44 / Branch 60.02 / Funcs 61.84 / Lines 69.06
```
istanbul 在旧源码上就已是 69.06/60.02/61.84，与新 v8 的 69.09/60.61/62.02 逐项吻合。**结论：覆盖率变化源于 v8 从「生成行」口径切到「源码语句」口径（分母 30,968→8,645），不是覆盖率下降，也不是 vitest 4/vite 7 引入的回归。**

**绝对覆盖数核查（门禁是否以牺牲真实覆盖为代价）**：
- branches covered：5,367 → **5,465（+98，上升）**
- functions covered：1,017 → **2,063（+1,046，上升）**
- lines/statements：口径不同不可直接比，但被覆盖点位（分支/函数）上升，说明新口径**多识别**了可覆盖点，非少覆盖。

**阈值余量核查**（阈值均**低于**实测且留余量，非恰好等于）：
```
lines      实测 69.09  阈值 69.0   余量 0.09pp
statements 实测 66.50  阈值 66.4   余量 0.10pp
functions  实测 62.02  阈值 61.7   余量 0.32pp
branches   实测 60.61  阈值 60.5   余量 0.11pp
```
余量 0.09–0.32pp 与提交说明「留 0.1–0.5pp 吸收 V8 跨 Node 计数差」一致（lines 余量 0.09pp 略低于声称的 0.1pp 下限，但在本机 Node 22 实测下仍过门禁，属可接受）。

**判定**：接受「换尺重定基线」。我未找到可复现的反证——istanbul 同源码复测已排除「真降 20pp」的可能。

## 专项：断言 5（测试改动是否削弱断言）

| 文件 | 改动 | 判定 |
|---|---|---|
| `src/test/setup.ts` | `import '@testing-library/jest-dom'` → `'/vitest'` | **不削弱**。jest-dom 官方 vitest 入口，使 matcher 注册到 Vitest 的 `Assertion` 类型；纯入口适配 |
| `DegradedBanner.test.tsx` | mock 返回类型 `as ReturnType<typeof vi.fn>` → `as unknown as typeof fetch` | **不削弱**。仅类型断言变化，mock 行为体（fetch 分支逻辑）未动 |
| `AutoIntakeCard.test.tsx` | `stubFetch(patchSpy: ReturnType<typeof vi.fn>)` → `(payload?: unknown) => void` | **不削弱**。仅参数类型放宽以适配 Vitest 4 的 vi.fn 类型，mock 行为未动 |
| `InfiniteCanvas.test.tsx` | `toContain('translate(60px,40px)')` → 解析数值 `expectTranslate(60,40)` | **不削弱，反而更严**。jsdom 31 会省略零值（`translate(0px,0px)`→`translate(0px)`），旧字符串包含匹配会误判；新正则解析 x/y 数值后 `toEqual([x,y])`，与序列化文本解耦，仍能因平移逻辑回归而失败（如拖动量算错、重置失效均会数值不符） |
| `UnifiedSearchPage.test.tsx` | `toHaveStyle({color:'var(--accent)'})` → `getAttribute('style').toContain('var(--accent)')` | **不削弱（业务守卫保留）**。读组件源码 `UnifiedSearchPage.tsx:157-158`：chip 选中态 `color: active ? 'var(--accent)' : 'var(--text-secondary)'`。旧断言因 jsdom 31 不再解析 inline `var()` 恒失败，新断言检查内联声明文本含 `var(--accent)`——**仍能因「选中逻辑失效/颜色改回 secondary」而失败**。唯一风险：若未来把该 chip 改为走 className/主题变量（而非 inline var），此断言会失效，但当前实现是 inline style，断言与实现一致，未削弱当前守卫能力 |

**综合判断**：5 处改动均未使断言「永远通过」。4 处纯类型/入口适配；1 处（InfiniteCanvas）更严；1 处（UnifiedSearchPage）口径适配但保留业务失败能力。

## 复核限制

1. **测试计数口径差**：本人实测 **131 files / 945 tests**（隔离 checkout = 提交态），提交信息与 §3.7/§3.8 写 **132 files / 946 tests**。经 diff 定位：主工作树多出 `src/api/advice.flow.contract.test.ts`（另一并行批次未提交改动，不在本提交内）。故「132/946」是**含他批改动**的实测值，纯本提交态为 131/945。差异仅 +1 文件 +1 测试，不影响本提交的正确性判定，但文档数字与提交态不完全一致，应记为「口径含并行批次」。
2. **tsc --noEmit 未实跑**：本次未单独执行 `npx tsc --noEmit`（§3.7 声称 0 错）。依据：`npx vite build`（含 tsc 链路的 vite 插件）rc=0、vitest 全绿，间接佐证类型无阻断，但未独立验证「0 错」这一断言。
3. **e2e @smoke 9/9 未复现**：未实跑 Playwright 冒烟（需起隔离端口与临时库），仅核对其在文档中出现。
4. **Node 26 对照未跑**：文档称 Node 26 与 Node 22 差 0.06pp，本人仅在 Node 22.24.0 上验证。
5. **istanbul 对照组**：在 `/tmp/hs-old` 用 `npm install --no-save @vitest/coverage-istanbul@2.1.9` 安装，未改其 lock（`--no-save`）；provider 经 CLI `--coverage.provider=istanbul` 覆盖，未改文件。
6. 工作树 `generate_meta --check` 可能因他批未完成而红，按要求未计入本提交判定。

---

## 附：执行方回改确认（非复核者撰写，追加于 2026-12-24 13:37）

> 本节由执行方在复核完成后追加，**不属于复核者的独立结论**；复核报告上文原文未改动。

复核的 2 项观察已在后续提交 `27527829` 中采纳：

1. **测试计数口径差（复核限制 1 / 断言 7a）**：文档与 `DEV_LOG` 的「132 files / 946 tests」已校准为提交态 **131 files / 945 tests**，并注明「主工作树当时多出并行批次未提交的 `advice.flow.contract.test.ts`」。涉及 `docs/SECURITY_AUDIT.md` §3.8、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3.7/§5/§6。
2. **阈值余量偏薄（专项「阈值余量核查」）**：`frontend/vite.config.ts` 阈值由 `69.0/66.4/61.7/60.5` 下调为 **`68.9/66.3/61.7/60.4`**（= 多轮实测下界 − 约 0.2pp），并改写注释说明余量依据。

回改后的实测（同一隔离 checkout，Node 22.24.0）：**131 files / 945 tests 全绿**，主区间 Statements 66.47–66.50 / Branches 60.58–60.61 / Functions 61.85–62.02 / Lines 69.09，全部高于新阈值；`tsc --noEmit` rc=0；`vite build` rc=0（`vendor-echarts` 625,333 B / `vendor-react` 181,539 B，与复核值一致）。CI run `51512615175`（含新阈值）全 job 绿。

**关于波动的如实说明**：连续 3 轮曾逐项完全一致（6,698 / 5,465 / 2,063 / 5,973），但本机另一次运行出现 **6,694 / 5,462 / 2,057**（statements 66.47%、branches 60.58%、functions 61.85%；lines 不变）。functions 差 6 个点（0.17pp），说明 coverage 汇总并非完全确定性 —— 这正是阈值需保留 ≥0.15pp 余量的实证依据；按新阈值 61.7 计，该低值仍有 0.15pp 余量通过。

**补充口径说明（执行方，2026-12-24 13:42）**：本报告「专项：断言 4」里「branches covered 5,367→5,465、functions covered 1,017→2,063（上升）」是**跨度量器**相减（5,367/1,017 来自旧 v8，其计数规则与 istanbul/新 v8 不同），会**夸大**增幅。按**同源码换度量器**的严格对照：旧源码 istanbul 已覆盖 branches **5,415** / functions **2,058**，新 v8 为 **5,465 / 2,063**（total 同为 9,016–9,020 / 3,326），绝对点位**仍为上升**，但幅度远小于跨度量器相减的结果（branches +50 而非 +98；functions +5 而非 +1,046）。这不改变「换尺而非放水」的结论，但引用绝对数时应以 istanbul 对照为准。

复核限制 2–4（tsc 未独立跑、e2e 未复现、Node 26 未跑）已由执行方在同 checkout 补跑 tsc（0 错）；e2e 9/9 由 CI `e2e-smoke` job 每次推送复跑通过；Node 26 对照仍仅有文档记录，未在本次补测。
