# DEV_LOG 归档：DEV-0607 ~ DEV-0607

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 11:35 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0607] 2026-12-28 · P1 批次：MCP 写面绕付费锁 + 引擎取数只读凭据 + optional 新 CVE 受控豁免

- **时间**: 2026-12-28
- **类型**: 安全修复（付费边界 / 引擎凭据 / 依赖 CVE 处置）+ 守卫测试
- **关联模块**: `backend:license`, `backend:api`, `backend:agent_engine`, `agent-engine:src`, `backend:tests`, `docs:SECURITY_AUDIT`, `.github:workflows`
- **关联文件**: `backend/license/gate.py`、`backend/api/api_token.py`、`backend/api/token_auth_middleware.py`、`backend/agent_engine/supervisor.py`、`agent-engine/src/config.ts`、`agent-engine/tests/config.test.ts`、`backend/tests/test_fr16_license.py`、`backend/tests/test_agent_engine_env_allowlist.py`、`backend/tests/test_b4_auth_default.py`、`backend/requirements-optional.txt`、`.github/workflows/ci.yml`、`docs/RUNBOOK.md`、`docs/SECURITY_AUDIT.md`（§3.9）、`docs/v0.11.0/FR18_SPLIT_REVIEW.md`
- **问题描述**: 2026-12-28 自动任务审查 item 11 三条 P1：① 付费锁 `_LOCKED_PREFIXES` 只锁 `/api/mcp`，MCP 写工具直打 `/api/favorites` `/api/annotations` `/api/knowledge/items` `/api/wiki/write` → 5 个写工具可绕 expired 付费墙（另 2 个 `/api/mcp/kl/*` 早已锁）；② P1-7 env allowlist 默认不注 `HOTSPOT_API_TOKEN`，而 `AGENT_ENGINE_TOOLS` 含 `builtin_fetch` → 重启后 11 个取数端点全 401；③ `requirements-optional.txt` 的 `pillow>=13.0.0` 命中 CVE-2026-137940，weekly-m2-verify optional pip-audit 红。
- **实现思路**:
  - ① 付费锁 = 中间件锁表补 4 前缀（与 D12 切分表「行域」对齐）；MCP 只读类 POST（wiki_search/db_trace）不锁，守卫测试锁死豁免名单。
  - ② 凭据方案 = **由后端 token 派生 scope 受限只读令牌**（`resolve_fetch_token()` = sha256 标签域派生，引擎拿到无法反推 admin）；`TokenAuthMiddleware` 只放行 GET + `builtin_fetch` 白名单内 11 个静态路径；`supervisor._env` 默认总注入 `AGENT_ENGINE_FETCH_TOKEN`（admin token 仍只在 `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` opt-in 时注入，builtin_act 写回仍需它）；引擎 `config.ts` backendToken 优先 admin（opt-in）否则 fetch token。
  - ③ 外部事实实查：PyPI 最新=13.0.0，`pillow>=13.0.1` 解析失败，OSV/PyPI advisory `fix_versions=[]` → **无修复版可升**；crawl4ai 0.9.7 不 import PIL、本仓生产代码零 PIL/ImageMath → 单条 `--ignore-vuln CVE-2026-137940` + 注释/SECURITY_AUDIT §3.9 留痕（非静默；上游出修复版后替换）。
- **核心变更**:
  - `gate.py` 锁表 +4 前缀（`/api/favorites` `/api/annotations` `/api/knowledge/items` `/api/wiki/write`）；
  - `api_token.py` +`ENGINE_FETCH_TOKEN_ENV` / `resolve_fetch_token()`；`token_auth_middleware.py` 双凭据（admin 全权 / fetch 只读 scope）；
  - `supervisor.py` `_env` 注 fetch token；`config.ts` backendToken fallback；
  - 守卫测试：`test_fr16_license.py::test_mcp_non_get_tools_locked_or_exempt` + 表钉值；`test_b4_auth_default.py::TestEngineFetchTokenScope`（白名单 GET 200 / 越界 GET 401 / 写 401 / superviser→app 链路）；`test_agent_engine_env_allowlist.py` 断言 fetch token 注入且 ≠ admin；`config.test.ts` 凭据优先级。
  - `ci.yml` optional audit 步骤 +`--ignore-vuln CVE-2026-137940`；`requirements-optional.txt` 注释。
- **测试验证**（本轮实跑）:
  - 定向 11 文件：`.venv/bin/python3 -m pytest backend/tests/test_fr16_license.py ... test_agent_engine.py --tb=short -q` → **242 passed**；
  - optional 审计：`python3 -m pip_audit -r backend/requirements-optional.txt --format json --ignore-vuln CVE-2026-137940` → `No known vulnerabilities found, 1 ignored` / **rc=0**；
  - 活 HTTP 实测（worktree uvicorn 8019 + 隔离 db，`HOTSPOT_API_TOKEN` 设定）：无凭据 GET `/api/hotspots` → **401**；fetch Bearer GET `/api/hotspots` → **200**（builtin_fetch 形态非 401）；fetch GET `/api/profile`（越界）→ 401；fetch POST `/api/annotations` → 401；admin Bearer GET `/api/profile` → 200；
  - agent-engine：`npx vitest run` → **103 passed (8 files)**；`npx tsc --noEmit -p tsconfig.test.json` → rc=0；
  - 门禁：ruff backend/ All checks passed；`check_ci_workflows` OK；`check_docstrings` OK；`generate_meta --check` OK（58/19/85/158/79/169/21）；`generate_agent_docs --check` OK；
  - 全量（worktree 干净 checkout，与 p2-fix 全量并行跑）：`python3 -m pytest backend/tests/ --tb=short -q` → **5461 passed / 12 skipped / 0 failed**（995.32s）。对账：基线 5464/5 + 本批 4 新 pytest 用例 = 5468 预期通过；worktree 干净 checkout 多跳 7 条（缺 gitignored 的 llm-wiki 语料 / backend/hotspot.db / dev_data/seed.json / cache_data.json；文件存在时本应通过）→ 5461 + 7 = 5468 吻合，零 failed。
- **潜在风险**:
  - ① 锁 `/api/wiki/write` = FR18_SPLIT_REVIEW 边界① 选项 b；若 owner 裁 a（wiki 写回免费）回退 = 删该前缀一行 + 守卫豁免登记（已在 FR18_SPLIT_REVIEW §2 留痕）；
  - ② fetch token 由 admin token 派生（同源数据）：能读 `data/api_token` 的本机用户仍可推出两者；且 `agentDir/models.json` 的 apiKey 仍物化 admin token（D1=a/DEV-0518 既有设计，P1-7 未覆盖它，本批未动）→ 引擎侧仍持 admin 凭据；真降权需后续把出站网关换成独立短期/受限凭据；
  - ③ builtin_act（FR-9 写回）仍依赖 opt-in admin token；默认 fetch-only 下写回端 401（与原默认无 token 同样 fail-closed）；
  - ④ CVE-2026-137940 为风险接受（无修复版），上游出修复版后须抬下限并删 ignore；
  - ⑤ 活进程生效需重启后端（引擎自动装配另需 agent-engine dist build）。
