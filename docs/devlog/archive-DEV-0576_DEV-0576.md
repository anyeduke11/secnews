# DEV_LOG 归档：DEV-0576 ~ DEV-0576

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-24 00:07 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0576] 2026-12-18 · react-router-dom 升 7.18.7 清零前端生产依赖高危 + npm audit 转阻断

- **时间**: 2026-12-18 16:00–16:20
- **类型**: 依赖升级 + 安全门禁变更（跨大版本；零业务代码改动）
- **关联文件**: `frontend/package.json`、`frontend/package-lock.json`、`.github/workflows/ci.yml`（frontend job 的 npm audit 步骤 + weekly job 的 optional 路径审计步骤）、`backend/requirements-optional.txt`（审计对象，未改动）、`docs/SECURITY_AUDIT.md`（新增 §3.6）、`docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`（状态改为已执行）、`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`（修正 soupsieve 目标矛盾）
- **问题描述**: §3.5（DEV-0572）升级 browserslist 后，前端 `npm audit --omit=dev --audit-level=high` 仍余 2 条：`react-router` high（4 条 advisory）+ `react-router-dom` moderate。实测 6.x 线最新 `6.30.6` 仍落在受影响区间 `6.0.0 - 7.18.2`，修复版从 `7.18.3` 起 —— **同 major 内无法清零**，属「已知但不修」状态，且使 npm audit 无法升阻断。
- **实现思路**: 按立项文档 §2 选项 A 执行受控升级。前置核实三项（避免盲升）：① `peerDependencies` 实查 `react >= 18`，本仓 18.2.0 满足；② 本仓未使用 data router（`createBrowserRouter`/`RouterProvider`/`useLoaderData` 零命中）与 `json()`/`defer()`，故 v6→v7 的 loader/action 类破坏面不适用；③ 7.x 仍导出 `react-router-dom` 同名 API，96 条 import 无需改动。升级前备份 `package.json`/`package-lock.json` 到 `/tmp`，保证一条命令可回滚。
- **核心变更**:
  - `react-router-dom` `^6.23.0 → ^7.18.7`（官方源 `--registry=https://registry.npmjs.org`；`react-router-dom` 无 8.x）
  - lock 变动仅 react-router 家族及传递依赖（78 行）；npmmirror 引用 177→174（减少的正是被替换的旧包），**无无关 registry 重写**
  - CI `.github/workflows/ci.yml` 的 npm audit 由「捕获 rc + `::warning::` 报告模式」改为直接 `npm audit ...` 阻断；注释写明触发依据（决定 3 第 1 条：剩余 high+ = 0）
  - frontend job 新增 `Dependency audit (npm, full tree, report-only)`：补回 devDependencies（vitest/tinypool、ws、cross-spawn 等测试/构建链）的漏洞信号。生产依赖保持上一步阻断，dev 链按决定 3 归入「上游披露不可控」集合用报告模式，避免新 CVE 直接挂红
  - weekly job 新增 `Optional path audit`：`pip-audit -r backend/requirements-optional.txt --format json` 直接解析 optional 文件及其传递依赖，把 DEV-0572 的 5 条下限约束从注释承诺变成机械可验证；保持报告模式（有漏洞发 `::warning::`），JSON 解析失败则 `::error::` 阻断（防止审计静默失效）
  - `docs/SECURITY_AUDIT.md` §3.6 插入位置修正：初版误插在 §3.5「前端 browserslist」段中间，割断了原文的回归表；已移到 §3.5 完整结束之后
  - 修正 `DEP_UPGRADE_BATCH_2026-12-16.md` 内部矛盾：§2.1 与 §2.3 仍写 soupsieve 目标 2.10.0/排除 4.0.0，与 §1.2 及实际执行（4.0.0）不一致
- **测试验证**（全部本机实跑）:
  - `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → 修复前 **2 vulnerabilities (1 moderate, 1 high)**；修复后 **found 0 vulnerabilities**
  - `npx tsc --noEmit` → **0 错**
  - `npx vitest run` → **130 files / 935 tests 全绿**（16.55s）
  - `npx vite build --logLevel error` → **rc=0**
  - CI run `50253711964`（push `de2edb9c`）→ **backend / backend-core-only / frontend / agent-engine / e2e-smoke 全 success**；其中 e2e-smoke 以真实浏览器验证四菜单直达路由，覆盖 v7 运行时
  - `Optional path audit` 本地按 CI 同款脚本实跑：**rc=0**、`optional packages: 96, vulnerable: 0, total: 0`（首次实现用 `2>&1` 致 JSON 被日志污染，已改为 stderr 落 `/tmp` 并加空输出保护）
  - `Dependency audit (npm, full tree)` 本地按 CI 同款脚本实跑：`17 vulnerabilities (7 moderate, 5 high, 5 critical)`、`rc=1` → 步骤仍 rc=0 并发 `::warning::`（生产依赖口径同时复跑为 `found 0 vulnerabilities`）
  - `.github/workflows/ci.yml` YAML 解析校验 → **ok**（6 jobs: backend / backend-core-only / frontend / weekly-m2-verify / agent-engine / e2e-smoke）
  - 回滚路径验证前置：`/tmp/pkg.bak.json` + `/tmp/pkg-lock.bak.json` 已备份
- **潜在风险**: ① v7 将 v6 的 future flags（`v7_startTransition` / `v7_relativeSplatPath` 等）转为默认行为，本仓未显式 opt-in 过；vitest + e2e 全绿说明当前路径无差异，但**未做手工四主题 × 移动端走查**；② v7 要求 Node ≥ 20，CI 用 22、本机 26，满足；③ `npm audit` 全量口径（含 devDependencies）另有构建链条目，不在 `--omit=dev` 阻断范围；④ 新增阻断意味着上游新披露高危会立即挂红 CI，处置 SLA 需跟上（原为报告模式）。
