# DEV_LOG 归档：DEV-0572 ~ DEV-0572

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-21 08:03 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0572] 2026-12-16 · 后端可选路径依赖清零（5 包）+ 前端 browserslist 安全升级 + react-router 大版本立项

- **时间**: 2026-12-16 11:27–11:50
- **类型**: 依赖升级 + 安全审计记录 + 立项文档（零生产代码改动，未改 `backend/*.py` / `backend/tests/*.py` / CI）
- **关联文件**: `backend/requirements-optional.txt`（追加 5 条下限约束）、`frontend/package.json` + `frontend/package-lock.json`（browserslist `^4.28.4 → ^4.29.6`）、`docs/SECURITY_AUDIT.md`（新增 §3.5）、`docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`（新，立项，不执行）、`docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md`（执行依据，本批入册）
- **问题描述**: §3.4（DEV-0522）只清零了 **lock 口径**；lock 外的 optional 路径（crawl4ai 及其传递依赖 pillow/filelock/soupsieve/brotli/msgpack）长期未纳入审计视野。全环境口径 `.venv/bin/pip-audit --skip-editable` 实测 **records 87 / unique id 86 / 5 包**（pillow 42 / filelock 36 / soupsieve 6 / brotli 2→unique 1 / msgpack 1，跨包重复 id = 0）。前端 `browserslist ^4.28.4` 命中 `<=4.28.6` 的 2 条 high。
- **实现思路**: 依 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1（三维判据：实际兼容性 + 爆炸半径 + 可回滚性，不以 semver 主版本号单独定级）。**soupsieve 目标版本由立项的 2.10.0 修正为 4.0.0**——实测 2.10.0 仍留 3 条（`CVE-2026-126190` fix=4.0.0；`126193`/`126191` fix=3.0.2），与清零目标互斥；bs4 声明 `soupsieve>=1.6.1` 无上界，4.0.0 兼容性由声明 + dry-run 无冲突共同保证。5 包均不在 lock，故以 `requirements-optional.txt` **下限约束**作为重装补偿控制（决定 4 第 5 条：不把 crawl4ai 纳入 lock，避免 CI 引入 playwright 浏览器依赖）。
- **核心变更**:
  - venv: pillow 13.0.0 / filelock 4.3.0 / soupsieve 4.0.0 / brotli 1.2.1 / msgpack 1.2.3（`pip install` 报 `Requirement already satisfied`——前一轮已装到位，本轮以实测审计确认生效）
  - `backend/requirements-optional.txt`: 追加 `pillow>=13.0.0` / `filelock>=4.3.0` / `soupsieve>=4.0.0` / `brotli>=1.2.1` / `msgpack>=1.2.3`，每条带漏洞数与上游声明理由
  - 前端: browserslist `^4.28.4 → ^4.29.6`（官方源实查最新），传递依赖 `baseline-browser-mapping` 2.10.41→2.11.44、`caniuse-lite` 1.0.30001800→1.0.30001834、`electron-to-chromium` 1.5.387→1.5.507、`node-releases` 2.0.50→2.0.69、`update-browserslist-db` 1.2.3→1.4.0。**lock 中 npm 顺带改写的 `version: 0.8.9 → 0.8.12`（与本次无关）已手工回退**；`git diff | grep -c npmmirror` = 0（无 registry URL 重写）
- **测试验证**（全部本机实跑）:
  - `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` → **No known vulnerabilities found**
  - `.venv/bin/pip-audit --skip-editable` → **No known vulnerabilities found**（残余 0）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
  - `import backend.main` → import ok；`import crawl4ai, bs4, PIL, soupsieve` → 0.9.0 / 4.15.0 / 13.0.0 / 4.0
  - `.venv/bin/python3 -m pytest backend/tests/ -q` → **5238 passed / 5 skipped / 0 failed**，490.88s（0:08:10），与任务书基线 5238 一致
  - `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **2 vulnerabilities (1 moderate, 1 high)**，均为 react-router 家族（4 条 advisory：`GHSA-wrjc-x8rr-h8h6` / `GHSA-337j-9hxr-rhxg` / `GHSA-7m2v-44vx-v55w` / `GHSA-x8j4-g9rr-8j87`；修复版 7.18.3+，6.x 最新 6.30.6 仍在区间）
  - `npx tsc --noEmit` → 0 错；`npx vitest run` → **130 files / 931 tests 全绿**，12.80s；`npx vite build --logLevel error` → exit 0
- **潜在风险**: ① react-router 2 条在册未修（需跨大版本），已立项并写入「升 blocking 三条触发条件」；② crawl4ai 参与采集主路径（`crawl_config.yaml` `enabled: true`），pillow 若 import 期不兼容会经 `try/except ImportError` 静默降级 aiohttp——本轮已用 import 冒烟 + 全量 pytest 覆盖，但未跑真实采集冒烟；③ 5 包仍不在 lock，下限约束是唯一补偿控制，若有人绕过 `requirements-optional.txt` 手工装包仍可能回退。
- **流程留痕**: 本批严格按 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 执行，未扩大范围（未升级 react-router、未改 CI、未改 lock）。任务书要求的「报告用 records 口径并同时标注 unique id 与包数」「门禁阈值 unique id = 0 且受影响包 = 0」已落入 §3.5 与立项文档 §5。
