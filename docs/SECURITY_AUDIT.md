# SECURITY_AUDIT.md — 安全扫描审计记录

> **状态 (2026-08-28, P2-4)**: ⏸️ **未启用** — Claude Code / DSH sandbox 中
> `codex-security` MCP 服务与 `Mimosa` 封闭扫描工具均不可用, 本文件作为
> 启用前的占位与 checklist. 启动后自动填充扫描结果.
> **2026-08-30 v0.6.3 安全批次**: 依赖风险维度完成清零 (§3.1), 代码级 SAST
> 三通道仍未接入 (§1), weekly 巡检补全环境 pip-audit (§3.2).

---

## 3.1 依赖漏洞清零 (2026-08-30, v0.6.3 安全批次)

pip-audit 实测 **148 包 / 0 漏洞**; npm audit **0 漏洞**。处置清单:

| 包 | 处置 | 依据 | 关闭的 CVE |
|---|---|---|---|
| cryptography 49.0.0 → **50.0.0** | venv 同步 lock (lock 已钉) | 加密面 (Fernet/主密钥/同步包) | CVE-2026-69247 |
| aiohttp 3.14.1 → **3.14.3** | venv 同步 lock | lock 已 prescribe | CVE-2026-69244/69243/59881 |
| lxml 5.4.0 → **6.1.1** | venv 同步 lock | lock 已 prescribe | GHSA-vfmq-68hx-4jfw |
| h2 4.3.0 → **4.4.1** | 直接升级 (lock 未收, transitive) | patch 级 | GHSA-6hr6-w5qg-qmwg |
| pip 26.1.2 → **26.2** | venv 升级 | 安装器 | CVE-2026-13346 |
| nltk 3.9.4 → **卸载** | 全仓零 `import nltk` + 未被任何 requirements/lock 声明 = 孤儿包, 根因清除而非升级 | — | 6 条 (CVE-2026-12061 等) |

全量 pytest **3032 passed / 6 skipped** (cryptography 50.0.0 下 Fernet 加解密/主密钥派生/secrets 全链路回归通过)。

### 教训

- **CI 的 `pip-audit -r requirements.lock` 只扫 75 个 lock pin**, 覆盖不到 venv 实际安装的 transitive/optional/孤儿包 (本次 nltk/h2/pip 即从该缝隙漏进) → weekly-m2-verify 已补"全环境"审计步 (§3.2)。
- lock 与 venv 曾漂移 (lock 已钉 50.0.0 而 venv 49.0.0): 升级后须 `.venv/bin/pip install -r backend/requirements.lock` 或对照 `pip list` 复核。

---

## 3.2 CI 周期复核 (2026-08-30 落地)

`weekly-m2-verify` job (周日 02:00 UTC) 新增 **"Dependency vulnerability audit (weekly, full env)"** 步:
全环境 pip-audit (非 lock-only), 沿用本 job 报告为主不阻断惯例 (新 CVE 披露不可控), 输出
`packages / vulnerable / total` 摘要 + 每条 CVE 与 fix 版本; 触发时按上方 §3.1 模式处置。

## 3.3 代码级 SAST 三通道现状 (截至 2026-08-30 仍全部未接入)

| 通道 | 阻塞点 | 解锁动作 (用户侧) |
|---|---|---|
| Mimosa 密封扫描 | MCP server 激活是宿主侧开关 (插件不覆盖宿主激活状态), 且 MCP 配置在任务启动时快照 | 在 ZCode 中启用 `mimosa` MCP server → **开新任务** → `/mimosa-deep-audit` |
| Qoder CodeSec (qoder 模式) | 需 Qoder IDE 环境标记 (`QODER_CLI=1` 等) | 在 Qoder IDE 内触发 `/security-scan` |
| Qoder CodeSec (hand 模式) | 需 `YUNDUN_CODESEC_OPENAPI_AK` + `YUNDUN_CODESEC_OPENAPI_SECRET` | 配置凭证后: `~/.qodersec/bin/qodersec scan --platform hand --all --fail-on none` |

依赖审计不能替代 SAST — 三通道任一接入后应跑一次全仓深度扫描并回填 §3 记录。

---

## 3.4 依赖漏洞清零 (2026-12-07, v0.9.0 收口批 DEV-0522)

**触发**: CI run `47752755763`（本仓**第一个真实执行**的 run — 见 DEV-0522 的 0s-failure 根因）
backend job 在 `Dependency audit (pip-audit)` 步失败: **48 条已知漏洞 / 8 包**。这正是 §8 风险表
「CI 修好后长期未执行的红门集中爆红」预测的情形落地。

**复算口径**（本地权威，可复现）:

```bash
git show HEAD~1:backend/requirements.lock > /tmp/old_lock.txt
.venv/bin/python3 -m pip_audit -r /tmp/old_lock.txt --skip-editable   # → 48 known vulnerabilities (8 packages)
.venv/bin/python3 -m pip_audit -r backend/requirements.lock --skip-editable  # → No known vulnerabilities found
```

| 包 (修复前 → 修复后) | 漏洞数 | 处置 |
|---|---|---|
| aiohttp 3.14.3 → **3.14.4** | 17 | lock 同步升级（`yarl` 1.24.5 → 1.25.1 随其约束抬升） |
| pyjwt 2.13.0 → **2.15.0** | 15 | lock 同步升级（`PYSEC-2026-4146` 无 fix 版本条目，但 2.15.0 复扫不再命中，说明受影响区间不含 2.15.0） |
| mcp 1.28.1 → **1.30.0** | 5 | lock 同步升级（`requirements.txt` 约束 `mcp>=1.12,<2` 允许；`fastapi-mcp==0.4.0` 兼容） |
| httpx2 2.10.0 → **2.12.0** | 3 | lock 同步升级（`httpcore2` 2.10.0 → 2.12.0 随约束抬升） |
| urllib3 2.7.0 → **2.8.0** | 3 | lock 同步升级 |
| certifi 2026.7.22 → **2026.10.18** | 2 | lock 同步升级（venv 原 2026.6.17 亦已对齐，消除 §3.1 教训的 lock/venv 漂移） |
| opentelemetry-api 1.44.0 → **1.45.2** | 2 | lock 同步升级 |
| multidict 6.7.1 → **6.9.1** | 1 | lock 同步升级 |

**口径**: 全部走「升级到修复版」，**未使用 `--ignore-vuln` 豁免**，未收紧 CI 门（Fidelity）。

**回归**: `.venv/bin/pip install -r backend/requirements.lock` 后
`from backend.main import app` 冒烟 OK；全量 pytest **4943 passed / 5 skipped / 0 failed**
（与升级前基线同数，`mcp` 1.28→1.30 与 `pyjwt` 2.13→2.15 无 API 断裂）。

## 3.5 依赖漏洞清零 (2026-12-16, 可选路径 5 包 + 前端 browserslist, DEV-0572)

**触发**: `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` 立项后的执行批。§3.4 清零的是 **lock 口径**，
lock 外的 optional 路径（crawl4ai 及其传递依赖）长期未纳入审计视野；本轮首次对**全环境口径**做清零。
判据与决策见 `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md`。

**复算口径**（records 口径，与 §3.1/§3.4 纵向一致；同时标注 unique id 与包数）:

```bash
.venv/bin/pip-audit --skip-editable -f json -o /tmp/audit_before.json   # → records 87 / unique 86 / 5 包
.venv/bin/pip-audit --skip-editable                                      # → 修复后 No known vulnerabilities found
.venv/bin/pip-audit -r backend/requirements.lock --skip-editable         # → No known vulnerabilities found（不变）
```

**修复前逐包分解**（records / unique id；数据来自决策文档 §2.1 的升级前实测，本轮未重复降级复测）:

| 包 | records | unique id | 差异 |
|---|---|---|---|
| pillow | 42 | 42 | 一一对应 |
| filelock | 36 | 36 | 一一对应（4 种 fix 版本） |
| soupsieve | 6 | 6 | 一一对应（fix 2.9.0/2.10.0/3.0.2/4.0.0） |
| brotli | 2 | 1 | 同一 `PYSEC-2026-4322` 输出两行 |
| msgpack | 1 | 1 | — |

跨包重复 id = 0。**合计 records 87 / unique 86 / 5 包**。

| 包 (修复前 → 修复后) | 处置 |
|---|---|
| pillow 12.3.0 → **13.0.0** | venv 升级 + `requirements-optional.txt` 下限 `pillow>=13.0.0`（crawl4ai 声明 `pillow>=10.4` 无上界） |
| filelock 3.29.5 → **4.3.0** | 同上，下限 `filelock>=4.3.0`（virtualenv 声明 `filelock<5` 容许） |
| soupsieve 2.8.4 → **4.0.0** | 同上，下限 `soupsieve>=4.0.0`（bs4 声明无上界；**立项写的 2.10.0 不足**，仍留 3 条，见决定 1） |
| brotli 1.2.0 → **1.2.1** | 同上，下限 `brotli>=1.2.1` |
| msgpack 1.2.1 → **1.2.3** | 同上，下限 `msgpack>=1.2.3` |

**为什么追加下限约束而不是写进 lock**: 5 包均为 crawl4ai 的传递依赖，不在
`backend/requirements.lock`；把 crawl4ai 纳入 lock 会使 CI 安装变重并引入 playwright 浏览器依赖
（决定 4 第 5 条）。下限约束是重装 optional 路径时的唯一补偿控制。

**口径**: 全部走「升级到修复版」，**未使用 `--ignore-vuln` 豁免**，未改 CI 门。

**前端**: `browserslist` `^4.28.4 → ^4.29.6`（官方源实查最新），修复 `<=4.28.6` 的 2 条 high，
传递依赖 `baseline-browser-mapping` 2.10.41 → 2.11.44 随其抬升。`npm audit --omit=dev --audit-level=high`
由 4 条降至 **2 条（1 moderate / 1 high），均为 react-router 家族**，需跨大版本修复，
已单独立项 `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`。

**回归**（实测）:

| 命令 | 结果 |
|---|---|
| `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` | No known vulnerabilities found |
| `.venv/bin/pip-audit --skip-editable` | No known vulnerabilities found |
| `.venv/bin/ruff check backend/ scripts/` | All checks passed |
| `.venv/bin/python3 -c "import backend.main"` | import ok |
| `.venv/bin/python3 -c "import crawl4ai, bs4, PIL, soupsieve"` | 0.9.0 / 4.15.0 / 13.0.0 / 4.0 |
| `.venv/bin/python3 -m pytest backend/tests/ -q` | **5238 passed / 5 skipped / 0 failed**，490.88s |
| `npx tsc --noEmit` | 0 错 |
| `npx vitest run` | 130 files / 931 tests 全绿 |
| `npx vite build --logLevel error` | exit 0 |

**残留**: 无（全环境 pip-audit 与 lock 口径均 0）。前端 react-router 2 条在册，见立项文档 §5
（升 blocking 的三条触发条件）。

---

## 3.6 依赖漏洞清零 (2026-12-18, 前端 react-router 家族, DEV-0576)

**触发**: `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md` 立项后执行；
§3.5 收口时前端仍余 2 条（`react-router` high + `react-router-dom` moderate）。

**问题**: 6.x 线最新 `6.30.6` 仍落在受影响区间 `6.0.0 - 7.18.2`，修复版从 `7.18.3` 起 —
**同 major 内无法清零**，只能跨大版本。

**处置**: `react-router-dom` `^6.23.0 → ^7.18.7`（官方源实查最新 7.x；`react-router-dom` 无 8.x）。
前置核实：`peerDependencies` 仅要求 `react >= 18`（本仓 18.2.0 满足）；本仓未使用
data router（`createBrowserRouter` / `RouterProvider` / `useLoaderData` 零命中）、未用
`json()` / `defer()`，故 v6→v7 的 loader/action 类破坏面不适用；96 条 import 无需改动
（7.x 仍导出 `react-router-dom` 同名 API）。

**实测**:

```bash
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
# 修复前 → 2 vulnerabilities (1 moderate, 1 high)
# 修复后 → found 0 vulnerabilities
npx tsc --noEmit                      # 0 错
npx vitest run                        # 130 files / 935 tests 全绿
npx vite build --logLevel error       # rc=0
```

**门禁联动**: 满足 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 3 第 1 条触发条件
（剩余 high+ = 0），CI 的 npm audit 步骤由 `::warning::` 报告模式**同批转为阻断**，
避免「门禁先红、修复后到」的空窗。weekly job 另新增 optional 路径审计（见下）。

**optional 路径机械门禁**（同批补齐审计盲区）: weekly job 增
`pip-audit -r backend/requirements-optional.txt --format json`，直接解析 optional 文件及
传递依赖（96 个包），使 §3.5 的 5 条下限约束可被机械验证；保持报告模式（有漏洞发
`::warning::`），JSON 解析失败则 `::error::` 阻断，防止审计静默失效。

**回滚**: `git revert` 该 commit（只动 `package.json` / `package-lock.json`），
`npm ci` 即回到 v6；无代码迁移、无 DB 变更。

**dev 链信号**（同批补回）: frontend job 增一步 `npm audit`（全树、官方源、报告模式）——
实测 `17 vulnerabilities (7 moderate, 5 high, 5 critical)`，集中在 vitest/tinypool、ws、
cross-spawn、minimatch 等测试/构建链。生产依赖仍为上一步的阻断门；dev 链按决定 3 归入
「上游披露不可控」集合，只发 `::warning::`，避免新 CVE 直接挂红。修复需跨 vitest / Vite
大版本，单独立项（见立项文档 §2.2 与 P2 计划 §「本轮未纳入」）。

> **2026-12-24 更正**：当时写的「需跨 vitest 5 / Vite 8」经实测**过严**——跨到
> `vitest 4.1.12 + Vite 7.3.8 + jsdom 31.3.0` 即可清零（Vitest 4.1.11 起已修 `<=4.1.10`；
> jsdom 的 2 条 high 是 12-24 新披露、必须一并升）。已按此执行，见 §3.8。

**残余**: 已于 2026-12-24 清零（§3.8）；后续由 frontend job 的全树 `npm audit` 报告步持续监测。

## 3.8 dev 链全树清零 (2026-12-24, Vite 7 / Vitest 4 / jsdom 31, DEV-0594)

**触发**: §3.7 的 dev 链 12 条（4 critical / 2 high / 6 moderate）持续敞口；2026-12-24 复查又
新增 `jsdom`/`parse5` 两条 high（`jsdom 20.0.0–27.0.0`，修复版 `31.3.0`），说明「先顶着」在扩大。

**处置**: 按 `docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §5 的 S1 一次到位：
`vite 5.0.8→7.3.8`、`vitest 2.1.8→4.1.12`、`@vitest/coverage-v8 2.1.9→4.1.12`、
`@vitejs/plugin-react 4.2.1→5.2.0`、`jsdom 25.0.1→31.3.0`、`@testing-library/jest-dom 6.6.3→6.9.1`。
**不升 Vite 8 / Vitest 5**：实测清零不需要（Vite 8 是 Rolldown 构建器换代，会破坏 `manualChunks`
对象形式；Vitest 5 无额外安全收益），少跨两个 major 即少两类迁移风险。

**覆盖率门禁联动**: Vitest 4 起 `@vitest/coverage-v8` 改 AST remap 口径（与 istanbul 一致），
旧口径的 57.05/76.39 阈值不可直接沿用。已用**同源码、换度量器**的对照证明这是口径换代而非覆盖率下降
（vitest 2 + istanbul 即为 8,650 行 / 9,020 分支，与新 v8 逐项吻合），并按新口径重测基线为
**lines 68.9 / statements 66.3 / functions 61.7 / branches 60.4**（= 实测下界 − 约 0.15–0.2pp；同机多轮实测 functions 汇总差 6 个点 = 0.17pp，说明 coverage 汇总并非完全确定性，故必须留余量）。
**同源码换度量器对照**：旧源码 istanbul 已覆盖 branches 5,415 / functions 2,058，新 v8 为 5,465 / 2,063（total 同为 9,016–9,020 / 3,326），**绝对被覆盖点位上升**，门禁未放水。（若拿旧 v8 的 5,367/1,017 直接比新 v8，会因两把尺子计数规则不同而夸大差异。）

**实测**:

```bash
cd frontend
npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org  # found 0 vulnerabilities
npm audit --registry=https://registry.npmjs.org                                  # found 0 vulnerabilities (升级前 12)
npx tsc --noEmit                                                                 # 0 错
npx vitest run --coverage                      # 131 files / 945 tests 全绿; 69.09–69.14/66.47–66.60/61.85–62.23/60.58–60.68
npx vite build --logLevel error                                                  # rc=0
npx playwright test --grep @smoke                                                # 9/9 passed
# CI 口径 Node 22.24.0 干净安装: npm ci → 945/945 全绿, audit 0/0, build rc=0
```

**同步修正的事实**: §3.7 写的「修复需跨 vitest 5 / Vite 8」过严，实际 `vitest 4.1.12 + vite 7.3.8
+ jsdom 31.3.0` 即清零；`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3.5 的
「覆盖率塌缩归因未证实」已由同源码对照实测定性为**度量口径换代**。

**回滚**: `git revert` 该 commit（`package.json` / `package-lock.json` / `vite.config.ts` / 6 个测试文件）+ `npm ci`。

## 3.9 optional 路径新 CVE 处置：pillow 13.0.0 CVE-2026-137940（无修复版，受控 ignore）

**触发**: 2026-12-28 自动审查 item 11 — weekly-m2-verify 的 optional 路径配套审计
（`pip-audit -r backend/requirements-optional.txt`）由绿转红：`pillow 13.0.0` 命中
`CVE-2026-137940`（ImageMath 整数除/模 `INT32_MIN / -1` 溢出崩溃）。

**外部事实实查（2026-12-28）**:

- `pip index versions pillow` → `LATEST 13.0.0`（无更高版本，`pillow>=13.0.1` dry-run
  解析失败：`No matching distribution found`）；
- `pip-audit -r backend/requirements-optional.txt -f json`（PyPI 与 OSV 两路）→ 该条
  `fix_versions: []`（无修复版登记）。

**结论**: **无修复版可升**（原口径「升级到修复版」不适用），改走**单条受控豁免**：
`weekly-m2-verify` optional 审计 step 显式 `--ignore-vuln CVE-2026-137940`（不是静默
放行 — ID 在册、注释给出复核依据），`requirements-optional.txt` 行 19 上方同步注释。
风险论证：`crawl4ai 0.9.7` 不 import PIL（`rg "PIL|Image" crawl4ai` 零命中），本仓
生产代码零 PIL/ImageMath 调用（仅一次性 `scripts/spike_sensenova_p1_p7.py` 用 Image，
不触 ImageMath 除模），`pillow` 在外围 optional 路径而非 lock。

**实测**:

```bash
.venv/bin/python3 -m pip_audit -r backend/requirements-optional.txt --format json \
  --ignore-vuln CVE-2026-137940
# → "No known vulnerabilities found, 1 ignored" / rc=0
```

**回滚/跟踪**: 上游出修复版（>13.0.0）后抬 `pillow>=<fix>` 并删两处 ignore；
若 owner 不接受风险接受 → 改在 `.github/workflows/ci.yml` optional step 去掉
`--ignore-vuln` 即恢复红（单行可逆）。

---

## 1. 工具链现状

| 工具 | 类型 | 入口 | 现状 |
|---|---|---|---|
| `codex-security` | MCP STDIO 服务 | `codex-security` (OpenAI 0.1.14) | ❌ 不可用 (sandbox 限制) |
| `security-scan` | Qoder PostToolUse Hook | `~/.qoder/plugins/cache/security-scan` (CodeSec 0.8.1) | ❌ 不可用 (同上) |
| `Mimosa` | 本地封闭扫描 | `mimosa` 命令 | ❌ 不可用 (同上) |
| `pip-audit` | Python 依赖审计 | `pip-audit` (CI step) | ✅ 已有 (CI `.github/workflows/ci.yml`) |
| `npm audit` | Node 依赖审计 | `npm audit` (CI step) | ✅ 已有 (CI 同上) |
| `ruff` | Python Lint | `ruff check backend/ scripts/` | ✅ 已有 |
| `tsc --noEmit` | TypeScript 类型检查 | frontend tsc | ✅ 已有 |

---

## 2. 启用 checklist (当 codex-security / Mimosa 可用时)

按顺序完成下列步骤, 每步完成后在 `## 3. 扫描记录` 加一条:

- [ ] **2.1** 安装 codex-security: `pip install openai-codex-security` 或 `npm i -g @openai/codex-security`
- [ ] **2.2** 配置 codex-security MCP server: `~/.codex/mcp_servers/codex-security.json`
- [ ] **2.3** 在 `.github/workflows/ci.yml` `backend` job 加 `codex-security --workspace-scan` 步骤
- [ ] **2.4** 在 `.github/workflows/ci.yml` 失败时自动 append 到 `docs/SECURITY_AUDIT.md` §3
- [ ] **2.5** 安装 Mimosa 封闭扫描: `pip install mimosa-scanner`
- [ ] **2.6** 配置 cron 每周日 03:00 跑 Mimosa full scan, 结果落 `## 3`
- [ ] **2.7** 修复或标记 accepted 所有 high/critical findings
- [ ] **2.8** 更新 CLAUDE.md "Mimosa 密封扫描未跑" 行, 改为 "Mimosa 扫描已启用, 详见 SECURITY_AUDIT.md"

---

## 3. 扫描记录

> 格式: `<日期> · <工具> · <commit SHA> · <finding 数 (critical/high/medium/low)> · <备注>`

(暂无 — 等待 codex-security / Mimosa 启用后填充)

---

## 4. 已知安全姿态 (静态审计)

即使无自动扫描, 下列安全姿态已在 v0.6.2 落地:

- **Fernet 加密** (PBKDF2 600k 迭代 + 16B 随机 salt): `cg_resources.webdav_password_encrypted` / `sync_*` 加密列 / `llm_api_key_encrypted` / `master_key` / `qrcode` 验签
- **DSH 桥接层** 默认关闭 (P1-2 降级, 需 DSH_ENDPOINT 才启用)
- **workbench_legacy gate** (P2-3 新增) — 关闭后 16 个三层目录路由 404
- **mcp gate** 默认关闭 — 9+5 个 MCP 工具外部 Agent 不可见
- **Mimosa 扫描** — 不可用 (本文件存在即承认此事实)
- **无 multi-user auth** (产品定位: 单人本地工作站)
- **WORKERS=1** (SQLite WAL 单写者约束)
- **DRAFT 文档校验** (`scripts/generate_meta.py --drafts-only`) — 防止规划文档被遗忘

---

## 5. 故障排查 (启用后)

| 症状 | 可能原因 | 解决 |
|---|---|---|
| CI 加 codex-security 后失败: `command not found` | MCP binary 未安装 | 回到 2.1 重装 |
| Mimosa full scan 报 `permission denied` | 加密文件 cold.db 未解密 | `python scripts/cold_db_crypto.py decrypt` |
| high/critical finding 累积 | 误报 | 用 `.security-audit-baseline.json` 标记 accepted |
