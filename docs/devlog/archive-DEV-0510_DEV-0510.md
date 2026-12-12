# DEV_LOG 归档：DEV-0510 ~ DEV-0510

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 15:43 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0510] v0.9.0 R3 · D-1 CI 门补齐（timeout/concurrency/gitleaks/coverage/agent-engine job/e2e 密闭化）

- **时间**: 2026-12-06
- **类型**: CI 基建（`.github/workflows/ci.yml` + `frontend/playwright.config.ts` + `.gitleaks.toml` + e2e 标签）
- **触发**: 计划 §3 R3 批次 D-1；审计口径 FULLSITE_AUDIT L355「coverage 阈值（按实测重定）、e2e 密闭化冒烟子集、agent-engine 测试+typecheck、gitleaks、timeout-minutes、并发取消」。R3 计划标「单独审批」，owner goal 指令视为放行，本条如实登记该口径。
- **内容**:
  - **concurrency + timeout**：顶层 `concurrency`（workflow+ref，cancel-in-progress）；6 job 全带 `timeout-minutes`（backend 30 / core-only 15 / frontend 20 / weekly 30 / agent-engine 15 / e2e-smoke 30）。
  - **gitleaks**：backend job 首步 Secret scan（v8.30.1 linux_x64，口径 = `detect --no-git` 扫 HEAD 树非全历史 — 历史 5 命中为已删测试夹具，HEAD 树实测仅 2 处误报，`.gitleaks.toml` 按「路径+内容双约束」豁免：content_pref_advisor `max_tokens=_MAX_TOKENS` / test_alert_channels 钉钉签名夹具假值（`secret` 赋值形态，字面量见 `.gitleaks.toml` allowlist #2））。
  - **coverage 入门禁**：后端 pytest 步 `--cov=backend --cov-report=term --cov-fail-under=88`（全量实测 TOTAL 89% = 84344 stmts/9646 miss，下限留 1 点余量）；前端 vitest 步 `--coverage`（阈值在 vite.config.ts：lines/statements 57.05 / functions 57.42 / branches 76.39）。
  - **agent-engine job**：pnpm 12 + node 22 + `pnpm install --frozen-lockfile` + typecheck + test（配套修复 `agent-engine/tests/persistence.test.ts` L61 AssistantMessage 必填字段 → 本地 typecheck 0 错 / 78 passed）。
  - **e2e 密闭化**：新增 e2e-smoke job（装 requirements.lock + playwright chromium + `--grep @smoke`）；`playwright.config.ts` webServer CI 分支起**自闭环双进程** — 后端 8123（非 8000）+ 临时 DB（`HOTSPOT_DB_PATH=$(tmpdir)/hotspot-e2e-ci.db`）+ 禁调度器，vite 经 `HOTSPOT_BACKEND_URL` 指向；本地分支维持复用开发者 8898/8000。冒烟子集 = `@smoke` 9 用例（smoke.spec 7 + p1-repair 日报/复习 2），深读 2 用例标 `@local` CI 不实跑（CR-2 出口）。
- **验证**: YAML 解析 6 jobs 全带 timeout；gitleaks 对 `git archive HEAD` 干净导出复跑 → no leaks found exit 0；`tsc --noEmit` 0 错；`--grep @smoke --list` = 9 用例/2 文件；**CI 仿真实跑**（本地注入 CI=true + .venv PATH）：首跑 9 败定性 = 本地 chromium 二进制缺失（`chromium_headless_shell-1234` 未装）；镜像安装后二跑 8 败定性 = vite `504 Outdated Optimize Dep`（本地 `node_modules/.vite` 陈旧缓存，CI 干净 checkout 不存在此缓存）；清缓存三跑 **9 passed (8.0s)** — e2e 不依赖 8000 端口验收成立。**缺口声明**：GitHub Actions 无法本地实跑，「CI 5 job 全绿」以本地等价复算为证，首跑结果待 push 后回填。
- **关联文件**: `.github/workflows/ci.yml`、`.gitleaks.toml`、`frontend/playwright.config.ts`、`frontend/e2e/smoke.spec.ts`、`frontend/e2e/p1-repair.spec.ts`、`agent-engine/tests/persistence.test.ts`
