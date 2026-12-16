# 任务书 C（任务书 B 续）：按第一性原理决定执行依赖升级 + 前端修复

> 派发人：Codex（2026-12-16）。仓库：`/Users/duke/Documents/hotspot`。完成后由 Codex 独立复核。

## 已完成（不要重做）

- `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 已由上一轮 Claude 写完（170 行，4 议题各有「决定」）——**直接作为执行依据，不要重写**，本批把它提交入库即可。
  其决定要点：pillow 13 / filelock 4 / **soupsieve 4.0.0**（由 2.10.0 修正）/ brotli 1.2.1 / msgpack 1.2.3 全部进本批；报告用 records 口径并同时标注 unique id 与包数；门禁阈值用「unique advisory id = 0 且受影响包 = 0」；npm audit 本批保持 `::warning::`，升 blocking 的触发条件写进 react-router 立项文档。
- `docs/audit/API_FULLSWEEP_2026-12-16.md` 与 `reviews/B-API-FULLSWEEP-RECHECK.md` 已提交入库（`41a8f7d5`），**本批不再处理**。
- `DEV-0571` 已被占用；本批新条目用 **DEV-0572**。`DEV_LOG.md` 当前 14 条，加 1 条后须 `--keep 14` 再拆。
- 已推送至 `41a8f7d5`（origin 同步）。

## 要做的（按序）

### 1. 后端依赖升级（按 FIRST_PRINCIPLES 决定 1）
- `.venv/bin/pip install pillow==13.0.0 filelock==4.3.0 soupsieve==4.0.0 brotli==1.2.1 msgpack==1.2.3`
- `backend/requirements-optional.txt` 追加下限约束（带注释与日期）：`pillow>=13.0.0`、`filelock>=4.3.0`、`soupsieve>=4.0.0`、`brotli>=1.2.1`、`msgpack>=1.2.3`。
- 验证并记录实数：
  - `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable`（期望 0）
  - `.venv/bin/pip-audit --skip-editable`（目标 0；若仍有残余，逐条记录 id/包/原因）
  - `.venv/bin/ruff check backend/ scripts/`
  - `.venv/bin/python3 -c "import backend.main; print('import ok')"`
  - `.venv/bin/python3 -c "import crawl4ai, bs4, PIL, soupsieve; print(crawl4ai.__version__, bs4.__version__, PIL.__version__, soupsieve.__version__)"`
  - `.venv/bin/python3 -m pytest backend/tests/ -q`（基线 5238 passed / 5 skipped，记录 passed/skipped/时长）
- `docs/SECURITY_AUDIT.md` 追加 §3.5「依赖漏洞清零（2026-12-16）」记录（沿用 §3.4 风格：问题、动作、实测数字、残留说明）。
- 不改 `backend/requirements.lock`（5 包不在 lock）。

### 2. 前端：browserslist 范围内修复 + react-router 大版本立项
- 把 `browserslist` 升到 `^4.29.6`（官方源 `--registry=https://registry.npmjs.org`）。检查 `git diff frontend/package-lock.json`：若 npm 把大量无关 `resolved` URL 从 npmmirror 重写成官方源，恢复无关项（只保留 browserslist 及其传递依赖的变化）。
- 验证：
  - `cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → 期望只剩 react-router 家族（high + moderate）
  - `npx tsc --noEmit`（0 错）
  - `npx vitest run`（记录 files/tests 数）
  - `npx vite build --logLevel error`（成功）
- 新建 `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`：单独立项方案——范围（react-router-dom 6.x → 7.18.3+ 或 8.x，advisory 清单）、breaking changes、改造与测试计划、回滚、验收、以及「npm audit 升 blocking 的触发条件」（来自 FIRST_PRINCIPLES 决定 3：react-router 清零 + 连续 N 次 CI 0 漏洞等，照决定原文写）。**不执行大版本升级**。

### 3. 记录、提交、推送
- `DEV_LOG.md` 追加 **DEV-0572**（八字段齐全，含所有实测数字）；`grep -c '^## \[DEV-'` 为 15 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 14`（归档一并入库）。
- 提交分组（显式 pathspec，禁 `git add -A`）：
  1) `docs(audit): 第一性原理依赖决策入册`（`docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` + 本任务书）
  2) `chore(deps): 后端可选路径依赖清零升级 + 前端 browserslist 安全升级 (DEV-0572)`（requirements-optional.txt、frontend/package.json、frontend/package-lock.json、docs/SECURITY_AUDIT.md、react-router 计划文档、DEV_LOG、DEV_LOG_INDEX、archive）
- `git push origin main`；`gh run list --limit 1` 记 run id（不必等待）。

## 验收（可数）

① `.venv/bin/pip-audit --skip-editable` 0 漏洞（或记录残余+原因）；lock 口径 0。
② 全量 pytest 0 failed 且 passed ≥ 5238（记录实数）。
③ npm audit 剩余 ≤2 条且均为 react-router 家族。
④ 前端 tsc 0 / vitest 全绿 / vite build OK（记录实数）。
⑤ react-router 大版本立项文档存在，`frontend/package.json` 的 react-router-dom 仍在 `^6.x`。
⑥ `git status --porcelain` 为空；`git rev-list --left-right --count origin/main...HEAD` = `0 0`；DEV_LOG 最大号 DEV-0572、条数 ≤14。
⑦ 未改任何 `backend/*.py`、`backend/tests/*.py`、`.github/workflows/*`。

## 边界

- 可改：`.venv`（仅这 5 个包）、`backend/requirements-optional.txt`、`docs/SECURITY_AUDIT.md`、`docs/audit/*`、`frontend/package.json` + `frontend/package-lock.json`（仅 browserslist 及其传递依赖）、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/devlog/archive-*.md`、`reviews/dispatch/`。
- 只读：`backend/` 其余、`backend/tests/`、`.github/workflows/`、`docs/v0.11.0/`、`AGENTS.md`/`CLAUDE.md` 规则块。
- 预算：≤45 分钟、≤70 次工具调用；触限写 `reviews/dispatch/BLOCKED_2026-12-16C.md` 停下。
- 不要：`git add -A`、force push、skip/xfail、升级 react-router、改 API_FULLSWEEP 或 F1-F11、编造未跑过的命令结果、修改历史 DEV 条目。
