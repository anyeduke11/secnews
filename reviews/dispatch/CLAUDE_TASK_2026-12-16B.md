# 任务书 B：依赖升级落地 + 前端可修范围修复 + 第一性原理决策分析

> 派发人：Codex（2026-12-16）。执行者：Claude Code 无上下文实例。仓库：`/Users/duke/Documents/hotspot`。
> 完成后由 Codex 独立复核（按仓库原文复算）。

## 实测背景（2026-12-16，已由 Codex 复核，不要重复摸底）

- 上批已推送至 `36acf2eb`，CI run `49700769193` 全绿。工作树仅 `?? docs/audit/API_FULLSWEEP_2026-12-16.md`。
- pip-audit：lock 口径 0 漏洞；全环境 **5 包 / 87 条**：pillow 12.3.0×42、filelock 3.29.5×36、soupsieve 2.8.4×6、brotli 1.2.0×2、msgpack 1.2.1×1（全在 Crawl4AI / pre_commit 路径，不在 lock）。
- **soupsieve 2.10.0 仍留 3 条**（CVE-2026-126190 fix=4.0.0；CVE-2026-126193/126191 fix=3.0.2）→ 计划文档「升 2.10.0 + 0 漏洞」互斥。`beautifulsoup4 4.15.0` 只要求 `soupsieve>=1.6.1`（无上界）；实测 `pip install --dry-run pillow==13.0.0 filelock==4.3.0 soupsieve==4.0.0 brotli==1.2.1 msgpack==1.2.3` → `Would install brotli-1.2.1 filelock-4.3.0 msgpack-1.2.3 pillow-13.0.0 soupsieve-4.0`（无冲突）。
- npm 官方源 4 条：react-router high、browserslist high（range `<=4.28.6`，最新 4.29.6，package.json `^4.28.4` 范围内可修）、react-router-dom moderate、baseline-browser-mapping moderate（browserslist 传递依赖）。react-router 6.x 最新 6.30.6 仍在漏洞区间（修于 7.18.3+）→ 必须大版本。
- `docs/audit/API_FULLSWEEP_2026-12-16.md` 未跟踪，含 3 个 P1 5xx（D1 cache stats / D2 security entities / D3 knowledge search）与 F1-F11 修复建议。

## 交付物

### 0. 第一性原理分析（先写文档，再动手；顺序不可反）
新文件 `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md`，四个议题，每个必须以「决定」一行收尾：
1. **依赖升级风险分级**：semver 主版本号 ≠ 风险。判据应为「实际兼容性（声明约束 + 解析可行性）+ 爆炸半径（生产主路径 vs 可选/开发路径）+ 可回滚性」。用此判据重审 pillow 13 / filelock 4 / soupsieve 4 是否属于本批（引用 dry-run 与 Requires-Dist 证据）。
2. **漏洞计数口径**：records（逐 advisory 行，含跨 fix 版本重复）vs unique advisory id vs 受影响包数——各自对风险排序/门禁阈值的含义；决定报告与门禁采用哪个口径。
3. **审计门禁阻断 vs 告警**：从「阻断的收益 vs 披露不可控带来的噪声」推导；给出 npm audit 从 `::warning::` 升 blocking 的明确触发条件（当前 react-router high 未修，是否保持 warning）。
4. **本批执行决定汇总**：做什么 / 不做什么 / 为什么（每项一行）。

### 1. 后端依赖升级（按计划 §2 + 决策卡建议 A/A/B/B + 上述分析）
- `.venv/bin/pip install` 升级：`pillow==13.0.0`、`filelock==4.3.0`、`brotli==1.2.1`、`msgpack==1.2.3`、`soupsieve` 按分析决定（若采纳「实际兼容」判据 → `4.0.0`）。
- `backend/requirements-optional.txt` 追加下限约束（带注释与日期）：`pillow>=13.0.0`、`filelock>=4.3.0`、`brotli>=1.2.1`、`msgpack>=1.2.3`、`soupsieve>=`（按决定）。
- 验证并记录实数：`.venv/bin/pip-audit -r backend/requirements.lock --skip-editable`（期望 0）；`.venv/bin/pip-audit --skip-editable`（目标 0）；`.venv/bin/ruff check backend/ scripts/`；`.venv/bin/python3 -c "import backend.main"`；`.venv/bin/python3 -c "import crawl4ai, bs4, PIL; print(crawl4ai.__version__, bs4.__version__, PIL.__version__)"`；全量 `.venv/bin/python3 -m pytest backend/tests/ -q`（基线 5238 passed / 5 skipped，记录 passed/skipped/时长）。
- `docs/SECURITY_AUDIT.md` 追加本批清零记录（沿用 §3.4 风格，新小节 §3.5）。
- 不改 `backend/requirements.lock`（5 包不在 lock）。

### 2. 前端：可修范围修复 + 大版本单独立项
- `browserslist` 升到 `^4.29.6`（官方源 `--registry=https://registry.npmjs.org`）。注意保持 diff 最小：若 npm 把 package-lock 里大量无关 `resolved` URL 重写为官方源，恢复无关项并说明。
- 验证：`cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → 期望只剩 react-router 家族 2 条（high + moderate）；`npx tsc --noEmit`；`npx vitest run`；`npx vite build --logLevel error`（记录数字）。
- 新建 `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`：单独立项方案（react-router-dom 6.x → 7.18.3+ 或 8.x；advisory 清单；breaking changes；改造/测试/回滚/验收；**不执行**）。
- npm audit 门禁按分析决定执行（若 react-router high 仍在 → 保持 `::warning::`，并把「升 blocking 的触发条件」写进计划文档）。

### 3. API_FULLSWEEP 文档入册（按「另批处置」）
- 把 `docs/audit/API_FULLSWEEP_2026-12-16.md` 提交入库（不再未跟踪）；**本批不修 F1-F11**，在 DEV_LOG 记「待另批」。

### 4. 记录、提交、推送
- `DEV_LOG.md` 追加 **DEV-0571**（八字段齐全；含上述全部实测数字），超 14 条按脚本 `--keep 14` 拆分（归档一并入库）。
- 提交分组（显式 pathspec，禁 `git add -A`）：
  1) `docs(audit): 第一性原理依赖决策 + API 全量实测报告入册`（2 个 audit 文档）
  2) `chore(deps): 后端可选路径依赖清零升级 + 前端 browserslist 安全升级 (DEV-0571)`（requirements-optional.txt、frontend/package.json、frontend/package-lock.json、docs/SECURITY_AUDIT.md、react-router 计划文档、DEV_LOG、DEV_LOG_INDEX、archive）
- `git push origin main`；`gh run list --limit 1` 记 run id（不必等待）。

## 验收（可数）

① `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 存在，4 议题各有「决定」。
② `.venv/bin/pip-audit --skip-editable` 0 漏洞（或记录残余+原因）；lock 口径 0。
③ 全量 pytest 0 failed 且 passed ≥ 5238（记录实数）。
④ npm audit 剩余 ≤2 条且均为 react-router 家族（或 0）。
⑤ 前端 tsc 0 / vitest 全绿 / vite build OK（记录实数）。
⑥ react-router 大版本立项文档存在，且 `frontend/package.json` 的 react-router-dom 仍在 `^6.x`（未做大版本）。
⑦ `git status --porcelain` 为空；`git rev-list --left-right --count origin/main...HEAD` = `0 0`；DEV_LOG 最大号 DEV-0571、条数 ≤14。
⑧ 未改任何 `backend/*.py` / `backend/tests/*.py` / `.github/workflows/*`。

## 边界

- 可改：`.venv`（仅这 5 个包）、`backend/requirements-optional.txt`、`docs/SECURITY_AUDIT.md`、`docs/audit/*`、`frontend/package.json` + `frontend/package-lock.json`（仅 browserslist 及其传递依赖）、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/devlog/archive-*.md`、`reviews/dispatch/`。
- 只读：`backend/` 其余、`backend/tests/`、`.github/workflows/`、`docs/v0.11.0/`、`AGENTS.md`/`CLAUDE.md` 规则块。
- 预算：≤50 分钟、≤80 次工具调用；触限即写 `reviews/dispatch/BLOCKED_2026-12-16B.md` 停下。
- 不要：`git add -A`、force push、skip/xfail、升级 react-router、修 F1-F11、编造未跑过的命令结果、修改历史 DEV 条目。
