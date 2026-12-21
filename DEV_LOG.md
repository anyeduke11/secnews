

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0573_DEV-0573.md`](docs/devlog/archive-DEV-0573_DEV-0573.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0587] 2026-12-21 · 仓库健康体检复核（P0/P1/P2 收尾状态核对，零生产代码改动）

- **时间**: 2026-12-21 07:40–08:15
- **类型**: 只读体检 + 文档指针修正（零生产代码改动）
- **关联模块**: `repo:health`, `devlog:archive`
- **关联文件**: `DEV_LOG.md`（前置指针）、`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`（状态核对，未改）
- **问题描述**: Orca 重启后需确认 2026-12-18 P0/P1/P2 计划（47/52 步已勾选）与后续 D18 批次的真实收尾状态，并回答「依赖更新 / 失败测试 / lint 与类型检查 / 有风险的开放改动」四问。
- **实现思路**: 全部以本机实跑取数，不用记忆；对 owner 专属项（降级注册签字、活库重启）只做状态核对不代签；对并发写入造成的文档破损（DEV-0586 重复条目、前置指针指向不存在的 `archive-DEV-0573`）只做最小修复。
- **核心变更**:
  - `DEV_LOG.md` 前置「历史条目见」指针从不存在 0573 改为真实的 `archive-DEV-0572_DEV-0572.md`（同时段并发会话重复写入的 DEV-0586 双份已由并发方收敛为 1 份，复核确认 14 条无重复）
  - **操作事故留痕**：本会话早期误判 `frontend/package-lock.json` 的 69 行变动为「npm audit 副作用」并 `git checkout` 回退，随后核实其为并发会话 DEV-0586 的真实产物；已用同一条 `npm audit fix`（非 `--force`）恢复，diff 形状一致（+28/−41），`npm audit` 复现 10 条（6 moderate / 4 critical）、`--omit=dev` 0 条
- **测试验证**（全部本轮实跑）:
  - 后端全量：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped**，561.88s，exit 0
  - 前端：`npx tsc --noEmit` 0 错；`npx vitest run` → **131 files / 945 passed**；`npx vite build --logLevel error` rc=0（均在恢复后的 lock 上复跑）
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`harness_analyze --check` errors 0 / warnings 5（全在 baseline 豁免）
  - 依赖：`pip-audit -r backend/requirements.lock` 0 漏洞；`-r backend/requirements-optional.txt` 0 漏洞；`npm audit --omit=dev --audit-level=high` 0 漏洞；`pip check` 仍 3 条旧元数据冲突（venv 内 crawl4ai 0.9.0 / pyopenssl 26.3.0，optional 文件已加 0.9.6 / 26.5.1 下限，属计划内「不动 venv」）
  - 启动冒烟（隔离临时库 + `HOTSPOT_API_TOKEN` 探针值，端口 8126）：`/api/health` 200；`/api/observability/llm/health` 200；`/api/ops/runs` 200；`/api/knowledge/items` 200；`/api/cache/stats` 200；`/api/security/entities/NOPE-9999` **404**；`/api/knowledge/search` 200
  - LLM 通道：`scripts/probe_llm_channels.py --all` → **3/3 可用**（pi 默认 1.88s、`qwen-token-plan/qwen3.8-flash` 1.23s / 1.49s），pi 默认模型已从 12-18 的 60s 超时恢复
  - 活库只读：`schema_version` 末条 `161_collection_runs_refix`（12-15 已应用）、`collection_runs` 表存在且列结构对齐 041、`mcp_tool_registry` = 21；`llm_usage_log` 最后成功仍为 12-18（自 12-18 09:45 起无服务运行）、`attention_events` = 0
  - 降级状态：`register_llm_degraded.py --status` → `available=true`、`usable_providers=[agnes,qiniu,sensenova,pi]`、`registered=null`（**是否注册仍待 owner 签字，未代签**）
  - 体量：`DEV_LOG.md` 14 条 / 64KB；`DEV_LOG_INDEX.md` 36KB / 451 行（历史重复行 20 条为既有，未动）；`.mimosa/hook-state` 5.1M
- **潜在风险**: ① 活库仍是 12-18 的旧进程数据，8000 端口无监听，P0-6（正常模式重启 + 观察一 tick + 确认 `llm_usage_log` 近 1 日 ok>0）仍需 owner 执行；② `pip check` 3 条旧冲突只在重装 venv 后才会归零；③ 并发会话在同一工作区写 `DEV_LOG` / lockfile，多次出现重复条目与指针错位，**多会话并行时应先确认归属再回退**（本次已踩）。
## [DEV-0586] 2026-12-21 · 前端 dev 链依赖非破坏性修复（npm audit 17→10，仅 lock）

- **时间**: 2026-12-21 07:57–08:05
- **类型**: 依赖安全修复（devDependencies；零源码改动，`package.json` 逐字未变）
- **关联模块**: `frontend:deps`, `ci:npm-audit`
- **关联文件**: `frontend/package-lock.json`（唯一改动）、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`（§2 处置依据，本批执行其第 1 类）
- **问题描述**: DEV-0576 把生产依赖清零并转为 CI 阻断门后，devDependencies 仍有 17 条告警（5 critical / 5 high / 7 moderate），CI 只发 `::warning::` 无处置归属。其中 8 条可在补丁/次版本内修掉，剩余 10 条必须跨大版本（vite 5→8 / vitest 2→5）。
- **实现思路**: 只跑 `npm audit fix`（**非** `--force`），仅重解析 `package-lock.json`，不触碰 `package.json` 里的版本声明，避免任何破坏性升级；`--force` 会让 vite/vitest 直接跨大版本，属独立立项，不做。
- **核心变更**:
  - `frontend/package-lock.json`: 69 行变动（+28 / −41），修掉 `cross-spawn`/`glob`/`nanoid`/`postcss`/`postcss-selector-parser`/`semver`/`source-map-js`/`ws` 等 8 个包，移除无引用 `cssesc`
  - **零源码改动**：`git diff --quiet frontend/package.json` → 未改
- **测试验证**（全部本轮实跑）:
  - `npm audit --registry=https://registry.npmjs.org` → **10 vulnerabilities (6 moderate / 4 critical)**（修复前 17 = 7 moderate / 5 high / 5 critical；**high 已归零**）
  - `npm audit --omit=dev` → **found 0 vulnerabilities**（生产依赖口径维持清零）
  - `npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 945 tests 全绿**；`npx vite build --logLevel error` → rc=0
- **潜在风险**:
  - ① 剩 10 条只能跨大版本修（vite 8 / vitest 5 / coverage 5），`fixAvailable` 全为 `isSemVerMajor`，已由 `docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3 立项，**不在本批**；
  - ② 部分包的 `resolved` 从 npmmirror 改指官方源（mirror 缺该版本），属预期副作用；
  - ③ 本批未联网跑 `npm ci` 干净安装验证，回滚方式为 revert 该 lock 改动 + `npm ci`。
## [DEV-0585] 2026-12-21 · P0-1 批次收尾：A6/A7 复核项闭合（全量实测 + CI 双证据，零生产代码改动）

- **时间**: 2026-12-21 07:45–08:05
- **类型**: 复核闭环登记（零代码改动；补 DEV-0575 批次遗留的两项「无法判定」）
- **关联模块**: `process:release-gate`, `tests:full-suite`
- **关联文件**: `reviews/B-P0P1P2-2026-12-18.md`（A6/A7 原判不成立/无法判定）、`reviews/B-P0P1P2-2026-12-19-r2.md`（A6 转成立）、`backend/tests/test_route_smoke.py`、`backend/services/security_entity_service.py`、`backend/tests/test_api_fullssweep_regressions.py`
- **问题描述**: DEV-0575（3 个线上 5xx + 路由冒烟门禁）收口时，独立复核 A6 判「不成立」（计划要求拆 service 未拆）、A7 判「无法判定」（全量后端测试未由复核方独立跑）。两项若悬空，v0.11.0 发布门无法凭证据关闭。恢复会话后需以本机实测 + CI 记录把两项落地。
- **实现思路**: 不重复已完成的修复，只做**证据补齐与状态核对**：① 核对 A6 的后续回改是否真的落地（`security_entity_service.py` 拆出 + `security.py` 行数收缩 + 豁免同步收紧 + 专用回归文件）；② 在本机以当前 HEAD 跑一次全量后端 pytest 取得独立数字；③ 取 CI 在 HEAD 上的 job 结论作为第二证据源；④ 顺带核实依赖三口径（lock / 全环境 / npm 生产）当前状态。
- **核心变更**（无代码变更，仅实测与登记）:
  - A6：`backend/services/security_entity_service.py`（23 行，`get_entity_or_404()` 把 404 抛在取数 `try` 之外）、`backend/api/security.py` 降为 **192 行**（原 198）、`test_api_layer_guard.py:45` 豁免 **198 → 192**（只降不升）、`backend/tests/test_api_fullssweep_regressions.py`（3 条 D1/D2/D3 回归）均已落地 → **A6 成立**
  - A7：本机全量 `pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 0 failed（546.13s）**；CI run `50696010522`（HEAD `a2bda736`）backend job `success` → **A7 成立**
- **测试验证**（全部本轮实测）:
  - 全量后端：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped / 0 failed**，546.13s
  - 定向：`test_route_smoke.py` 7 passed、`test_api_fullssweep_regressions.py` 3 passed、`test_feature_gates.py` + `test_api_layer_guard.py` 合并 60 passed
  - 端点直测（TestClient）：`/api/cache/stats` → **200**；`/api/security/entities/NOPE-9999` → **404**；`/api/knowledge/search?q=安全` → **200**
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（services 158）；`generate_agent_docs --check` OK
  - 前端：`tsc --noEmit` 0 错；`vitest run` **131 files / 945 tests passed**
  - 依赖：`pip-audit -r requirements.lock` 0、`pip-audit`（全环境）0、`npm audit --omit=dev` 0
  - CI：run `50696010522` 全 job success（backend / frontend / backend-core-only / e2e-smoke / agent-engine）
- **潜在风险**:
  - ① devDependencies 修复前 17 条，本批（DEV-0586）降到 **10 条（4 critical / 6 moderate，high 归零）**；剩余全部经 `vitest@2.1.9` / `vite@5.4.21` / `@vitest/coverage-v8` 传入，**仅影响本地构建与测试工具链，不进生产包**；修复需 `vite 5→8` + `vitest 2→5` 大版本迁移（`npm audit fix` 无法在不破版的前提下清除），属独立立项范围，未在本轮动；
  - ② `/api/security/entities/{缺失}/related` 返回 **200 + 空图**而非 404（语义可议，非 5xx；本轮未改，避免扩大范围）；
  - ③ `knowledge_sync.parse_frontmatter` 仍是「先剥引号再数字强转」，所以 `title: "123"` 仍被解析成 int —— DEV-0575 的兜底在调用侧（`_title_str`），解析器本体未改（16 个模块共用，改动面大）；
  - ④ 本机 `llm-wiki-2.0/items/957e6ab21e3e.md` 已改 `title: "123"`，但该目录 gitignored，不入库。
## [DEV-0584] 2026-12-20 · pi 通道崩塌根因留痕（FR-2 证据闭合，零代码改动）

- **时间**: 2026-12-20
- **类型**: 审计留痕 + PRD 证据补注（零生产代码改动）
- **关联文件**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`（新）、`docs/v0.11.0/V0.11.0_PRD.md`（FR-2 补注）、`DEV_LOG.md`
- **问题描述**: v0.11.0 FR-2 需求句要求「诊断 pi 崩塌根因（凭据/配额/上游）」，仓内此前无结论落档。
- **结论**: ① 直接触发 = pi 默认模型（`~/.pi/agent/settings.json` → `magpie` / `agnes/agnes-3.0-flash`）指向的旧 Agnes 端点 `https://apihub.agnes-ai.com/v1` 自 12-07 起不可用（会话原文 `lookup apihub.agnes-ai.com: no such host`；12-20 复测 DNS 可解析但 HTTPS 6s 无响应 `http=000`）；② 放大因素 = `config/llm.yaml` `providers.pi.models.*` 12-18 前全空串 → `gateway` 调 `run_pi_print(prompt, "")` 不传 `--model` → 所有 pi 调用固定撞同一死上游，pi 内部重试至 `timeout_seconds: 90` 被杀；③ 非凭据缺失（`auth.json` 空对象为 pi 设计，认证由 magpie 本地网关自管）、非配额、非代码回归。
- **数字（活库只读复算）**: `pi` 全量 9226 / ok 7222；`timeout after 90s` 1808 次；`pi exit rc=143` 7 次；12-07 `ok=311/timeout90=183`；12-08 起 `ok=17/1630`（1.0%，仅 12-10 偶发 17 条）；最后一条 `pi timeout after 90s` = 12-18。
- **修复状态（均前批已落地）**: `729b8869`（12-18 P0-4，`--model` 接线 + `pi.models.score = qwen-token-plan/qwen3.8-flash`）→ 12-18 后超时归零；`7120abbc`（12-19 D18）三云主链后 pi 降为兜底；12-19 09:03 magpie.app 重启（PID 18066）。12-20 复测：pi 默认模型 5.5s 返回 OK、`--model qwen-token-plan/qwen3.8-flash` 3.0s 返回 OK、magpie 直连 `agnes/agnes-3.0-flash` HTTP 200 / 1.1s。
- **验证**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md` §4 四组复算命令（按天错误分布 / 会话原文 / 配置 / 通道复测）；本批未改代码故未重跑全量测试。
## [DEV-0583] 2026-12-19 · LLM 三通道 D18 运行期加固 A/B/C（图像 URL/extras、u1.6-lite、429 限流退避与并发观测）

- **时间**: 2026-12-19 10:55–13:05
- **类型**: 修复 + 功能增强 + 复核回改（owner 指令「ABC全部考虑进去，进行优化」；R1 两视角均判不成立 → 逐项回改 → R2 复验 19/22 成立、3 项非阻断尾账 → 尾账回改 → R3 复验总体**成立**）
- **关联文件**: `backend/services/ai_hub/{rate_limit(新),runtime_support(新),gateway,image_service,route_gate,scenarios,service}.py`、`backend/config/llm_schema.py`、`config/llm.yaml`、`backend/services/llm/model_router.py`、`backend/services/observability_llm_health.py`、`backend/utils/concurrency.py`、`backend/tests/{conftest,test_llm_rate_limit(新),test_image_service,test_concurrency,test_llm_yaml_image,test_model_router_image,test_scenario_routing,test_pi_primary_config,test_scenario_model_api}.py`、`frontend/src/components/settings/{ProviderHealthPanel,ProviderHealthPanel.test}.tsx`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/v0.11.0/{V0.11.0_PRD,PROGRESS}.md`、`docs/audit/{LLM_CHANNEL_SNAPSHOT_2026-12-19,PRD_ALIGNMENT_AUDIT_2026-12-19}.md`、`reviews/llm-optimize-2026-12-19/{R1-测试与文档一致性,R1-路由与出站安全,R2-复验,R3-复验,SUMMARY}.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`HANDOFF.md`
- **问题描述**: DEV-0582 收尾后仍有运行期缺口：① 图像链 `base_url` 已含 `/v1` 时再拼 `/v1/images/...` 形成 `/v1/v1`；`understand()` 未合并 `extra_request_body`；图像 429/并发槽位置不当。② 图像默认模型仍为 `sensenova-u1.5-lite`，而 12-19 实测 `u1.6-lite` 文生图可用（200）。③ 三云在共享池/免费模型下会返回 429，但此前只当普通失败处理：无 Retry-After 解析、无冷却、无按 provider 退避，健康面看不到限流与并发占用。
- **实现思路**: ① **A 图像链**：`_join_url(base_url, endpoint)` 用 `urlsplit/urlunsplit` 规范化，去重重叠 `/v1`，保留 query/fragment，拒绝空/相对 base，绝对 path 原样；`understand()` 先合并 `extra_request_body` 再回填核心字段并显式 `stream: False`（extras 不得覆盖 model/messages 等核心字段）；generate 不合并 chat 向 extras；429 冷却检查放在 `breaker.allow()` 之前（不占半开探针、不写失败调用行）。② **B 默认模型**：`config/llm.yaml`（models.image + task_overrides.image_generation）、`scenarios.SCENARIO_DEFAULT_MODEL[IMAGE]`、`model_router._fallback(IMAGE)` 与关联测试统一 `sensenova-u1.5-lite` → `sensenova-u1.6-lite`。③ **C 限流/退避/并发观测**：`ProviderRetry` schema（`max_retries<=10`、`max_backoff<=max_cooldown`、非负）；新 `ai_hub/rate_limit.py`（`RetryPolicy`/`policy_for` 截断上界、`parse_retry_after` 支持秒数与 HTTP-date 且负值/过去为 None、`retry_delay` 指数退避封顶、`RateLimitTracker` 带冷却代际 `gen` 与 `begin_request/record_success(token=...)`、`response_retry_delay` 仅 2xx 成功清冷却、`wait_for_retry_async/sync` 支持 token/cancel_event/deadline、`request_with_429_retry/request_sync_with_429_retry`、基线复位钩子）；`gateway.py` 的 `_call_openai`/`_call_provider_chat` 在 HTTP 调用函数体内联重试循环（保持 AST 凭据出站门禁可见），每次 attempt 取 `llm:<provider>` 信号量、递减剩余超时、退避不占槽；provider key 经 `runtime_support._provider_key` 配置反查；流式成功清冷却；`AIService` 直调（sensenova evaluate/detect）接入同步重试且冷却拒绝不写失败行；`image_service` 接入重试/冷却/代际 token；`route_gate` 冷却 reason `429`，仅 429 为首要且 breaker 放行时记 skipped，异常路径仍先查冷却；`concurrency.py` `_TrackedSemaphore` 加锁计数 + `counts()`，`concurrency_snapshot()` 聚合存活 loop（无存活 loop 回退 `_latest`，关闭 loop 不计）；健康快照与 `ProviderHealthPanel` 展示 429/冷却/跳过/Retry-After 与 in-flight/waiting。④ **R1 回改**：非 429 失败不清冷却、代际 token 防旧请求清冷却、重试响应 cancel_event/总超时、max_cooldown 约束、extras 保护、信号量位置统一、provider key 反查、route_gate skipped 精度、`_join_url` 边界、重试/退避上界、测试补齐。
- **核心变更**: 见关联文件。新增 `rate_limit.py`、`runtime_support.py`、`test_llm_rate_limit.py`；R2 后补 `_async_sleep`/`_sleep` 注入点、非零退避与退避期间释放信号量断言、取消/deadline/异常释放用例、AIService 真实 `llm_usage_log` 统计断言、健康面板零值/null 用例；`gateway.py` 1370 行（≤ 守卫基数 1375）；三云 `retry` 配置；图像默认 `sensenova-u1.6-lite`；429 冷却/退避、并发观测与健康面板展示；PRD/快照/审计/复核/DEV_LOG 文档同步。
- **测试验证**（全部本机实跑）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 535.20s（EXIT 0）**（R2 尾账回改后）
  - 定向 10 文件（rate_limit/image/concurrency/yaml_image/model_router_image/scenario_routing/pi_primary_config/scenario_model_api/credential_egress_guard/large_file_guard）→ **111 passed in 2.99s**；三文件（限流/图像/并发）67 passed in 2.06s；R3 独立复测另 5 文件 66 passed、10+3 健康文件 171 passed
  - 前端全量：`npx vitest run` → **131 files / 945 passed**（ProviderHealthPanel 23 passed）；`npx tsc --noEmit` → 0 错；`npx vite build --logLevel error` → rc=0
  - 门禁：ruff All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`test_service_cycle_guard.py` 8 passed；`git diff --check` 无问题
  - 真实探针（只记状态/结构）：`sensenova-u1.6-lite` 文生图 HTTP 200 / 15.93s / `data` 1 图 / b64_json 630,376 字符；同模型多模态 chat 两次 HTTP 503 `NO_AVAILABLE_POOL`（无法判定）；同 payload 用 `sensenova-6.8-flash` 返回 HTTP 429
- **复核链终态**: R3 复验总体**成立**（`reviews/llm-optimize-2026-12-19/R3-复验.md`；T3/T9/S12 三项尾账均闭环，无阻断性缺陷）；R2 §5 已登记边界（deadline 夹逼、取消跳过记录、绝对 path、策略绝对值上限等）保留非阻断观察。
- **潜在风险**: `u1.6-lite` 多模态 chat 仍 503 `NO_AVAILABLE_POOL`（仅文生图证实用）；活库 8000 服务需 owner 重启才加载新配置；429 冷却为单进程内存态（单 worker 架构下有效，重启即清）；真实生产 tick 的 429/退避表现仍需观察窗验证；三云 429 属于上游共享池/免费额度问题，退避只能缓解不能根治。
## [DEV-0582] 2026-12-19 · LLM 三通道主链（D18）+ 可审计评估基线 + 三轮回改

- **时间**: 2026-12-19 08:30–10:50
- **类型**: 功能接入 + 复核回改（owner 指令「LLM 不降级」；三视角复核链 R1 两视角 → 回改 → R2 两视角 → 回改 → R3 复验总体**成立**，报告入册 `reviews/llm-channels-2026-12-19/`）
- **关联文件**: `config/llm.yaml`、`backend/services/ai_hub/{egress,pool,route_gate,scenarios,service,gateway,tasks,provider_health,image_service}.py`、`backend/services/llm/model_router.py`、`backend/services/llm_usage_stats.py`、`backend/services/intel_gate_service.py`、`backend/services/judgment_drafter.py`、`backend/api/llm_status.py`、`backend/quality/scenario_router.py`、`backend/proxy_config.py`、`backend/utils/circuit_breaker.py`、`scripts/llm_provider_baseline.py`（新）、`backend/tests/{test_ai_hub_provider_routing,test_llm_egress_guard,test_llm_evaluate_scenario,test_llm_pool,test_llm_settings_override,test_llm_yaml_image,test_pi_primary_config,test_scenario_routing,test_scenario_model_api,test_ai_quality_gate,test_llm_provider_baseline(新),test_image_service,test_proxy_builtin_fallback,test_provider_health_routing,test_llm_degraded_mode}.py`、`frontend/src/components/settings/{ProviderHealthPanel,ProxySettings}.tsx` 及 `ProviderHealthPanel.test.tsx`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/v0.11.0/{V0.11.0_PRD,PROGRESS}.md`、`docs/audit/{LLM_CHANNEL_SNAPSHOT_2026-12-19,PRD_ALIGNMENT_AUDIT_2026-12-19}.md`、`reviews/llm-channels-2026-12-19/{R1-*,R2-*,R3-复验,SUMMARY}.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`HANDOFF.md`、`docs/v0.11.0/PROGRESS.md`
- **问题描述**: owner 提供三路云端 LLM（Agnes `agnes-3.0-flash` @ `api.agnes-ai.cn`、SenseNova 多模型 @ `token.sensenova.cn`、七牛 `qiniu/conatus-free` @ `api.qnaigc.com`）并要求「LLM 不降级」。旧状态：`default_provider=pi`（D3=b 主通道）、旧 Agnes 域名 `apihub.agnes-ai.com` 失效、SenseNova 旧 `deepseek-v4.1-flash` 已不在 `/v1/models` 且 thinking 默认吃光 max_tokens、qiniu 未注册；活跃 `llm_usage_log` 全量旧失败（agnes 7285/5292、sensenova 5031/4082）会让新凭据被 7 日失败率门禁继续排除；`/api/llm/evaluate?scenario=` 硬编码 sensenova 且 model 未真正透传出站；配置缺失时存在跨厂商回落风险；基线复位/统计失败/代理覆盖/健康面板等故障语义有缺口。
- **实现思路**: ① **三云主链**：`default_provider=agnes`；`fallback_order=[agnes, sensenova, qiniu, pi, ollama, qwen, openai]`；sensenova 分档模型（score/tag/ner/chunk_summary=flash-lite、summary=6.8-flash、image 保持 u1.5-lite）+ `thinking.type=disabled` + `max_concurrent=1`；agnes 全文本档 `agnes-3.0-flash` + `chat_template_kwargs.enable_thinking=false`；qiniu 五档 `qiniu/conatus-free`；`task_overrides` 锚 t1_score/gate/enrich→agnes、t3_summary/chunk→sensenova、image→sensenova；egress 白名单换 `api.agnes-ai.cn`/`api.qnaigc.com` 去旧域；pool 加 agnes/qiniu 预设；deep 权重 `[sensenova, agnes, qiniu, pi, anthropic, openai, qwen, ollama]`。② **路由/出站安全**：`resolve_scenario_model` 返回 `provider` 且显式 provider 与 scenario 同传时 model 取该 provider 场景档位（防 qiniu 端点 + agnes 模型错配）；env/kv 自定义模型按 yaml 声明反查 provider；`evaluate_article`/`AIService.evaluate` 增加 `model` 透传、缓存键含 `provider|effective_model`；AIService 直调合并 `extra_request_body`、支持 qiniu，缺配置/未声明 provider 拒绝回落 sensenova/openai（`_api_key_env_name` 不借用他家 key）；gateway `openai_compatible` 缺 base_url 抛 `ValueError`（仅 `type=openai` 可用官方端点）；`image_service` 跟随 `route.provider`。③ **可审计评估基线**：settings 键 `llm_provider_baseline`（since/reason/basis/key_fingerprint/config_fingerprint/base_url/models）+ audit `llm_provider.baseline.set`；聚合只统计 `occurred_at >= since`、历史行保留、窗口内排除计数可见、有基线无样本保留 `total=0`；CLI `scripts/llm_provider_baseline.py`（写入/查看）；同进程写基线只复位目标 provider 的 5m/breaker（由 `provider_health` 注册钩子，保持无环）；统计读取失败缓存在案 → 路由 `degraded_unknown=True` 但仍 fail-open。④ **故障语义与口径**：D18 在 v0.11.0 PRD draft.3 + 权威 PRD 登记（pi 降兜底、保留 7 日豁免并改文案）；`ai_egress_all_via_proxy` 纳入 fallback_order；健康面板横幅仅「外部全断且 pi 放行」才写由 pi 承接；清理 `_config` setter 跨测试污染与旧口径注释/测试名。⑤ **活库**（只读核对/合规写入）：2026-12-19T01:31:16Z 对 agnes/sensenova/qiniu 写入基线（audit 3 条 `+00:00`），未注册 `llm_degraded_mode`（不代签）。
- **核心变更**: 见关联文件。三通道配置与白名单/预设；路由 provider/model 配对与透传；基线机制（`llm_usage_stats.py` + 脚本 + 面板基线行 + 测试）；`provider_health.reset_provider_state` 钩子；`stats_unavailable()` 与 `degraded_unknown`；代理覆盖判定、健康横幅三态、图片 provider 跟随；PRD/审计/快照文档与复核报告入册；R1/R2/R3 复核发现全部回改或登记「已知边界」（快照 §6 第 10 条）。
- **测试验证**（全部本机实跑）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ --tb=short -q` → **5296 passed / 5 skipped / 547.33s**（EXIT 0）
  - 前端：`npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 942 passed**；`npx vite build --logLevel error` → rc=0
  - 定向：15 个后端文件 **205 passed**（R2 回改后；含 R3 复验复核）；R3 残留修复 4 文件 **51 passed**；前端两文件 24 passed（ProviderHealthPanel 20 + ProxySettings 4）
  - 门禁：`.venv/bin/ruff check backend/ scripts/` → All checks passed；`python3 scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs.py --check` → OK
  - 活库只读 URI 核对：baseline keys `[agnes,sensenova,qiniu]`；audit 3 行；7 日窗口基线前排除 871/871、4/4、0/0；基线后 0/0；pi 7d 1185/1185、24h 2/2；`llm_usage_log` 总数 23672；无 `llm_degraded_mode` 键；8000 无监听
  - 真实上游隔离临时 DB E2E（配置实测同轮）：score→agnes 750ms 8.5；gate_verdict→agnes 659ms；deep_read→sensenova-6.8-flash 577ms；evaluate_article→agnes 1454ms ok=true；gate_detect→agnes 595ms 0.0；`llm_degraded_mode` active=false / available=true / usable=[agnes,sensenova]
- **潜在风险**: 活库 8000 服务需 owner 重启才加载新 `llm.yaml`（P0-6）；未执行 `register_llm_degraded.py`（owner 指令不降级、不代签）；SenseNova 共享池 429、qiniu 免费模型 429 未根治；图像通道 `sensenova-u1.5-lite` 不在 `/models`、`/v1/v1` 拼接与 `understand()` extras 未修；AIService 直调无 max_concurrent；`routing_writer` 最小 block 缺 extra/max_concurrent/timeout；env/kv 未声明模型回落 sensenova 与 pi/anthropic `provider_unsupported` 为已登记边界；`_auth_open_until` 冷却 600s 不随基线复位；跨进程基线 30s TTL/5m 窗口；`key_fingerprint` 为 sha256 截 16 hex。
## [DEV-0581] 2026-12-19 · 复核回改轮：FR-12 持久化 qa 契约 / 健康面 24h / P0-1 拆分 / 24h 数字口径纠错

- **时间**: 2026-12-19 00:00–00:45
- **类型**: 复核回改（无上下文只读 reviewer 一轮 `reviews/B-P0P1P2-2026-12-18.md` 总结论**不成立** → 先修再复核 → 二轮 `reviews/B-P0P1P2-2026-12-19-r2.md`：A6/A28/A29/A34/A35 转成立；A12/A14/A32 仍属 owner 待办；§2 文档漂移已修）
- **关联文件**: `backend/services/advice_qa_service.py`、`backend/tests/test_fr12_advice_qa.py`、`frontend/src/api/advice.ts`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.test.tsx`、`frontend/src/components/settings/ProviderHealthPanel.tsx`、`frontend/src/components/settings/ProviderHealthPanel.test.tsx`、`backend/services/security_entity_service.py`（新）、`backend/api/security.py`、`backend/tests/test_api_layer_guard.py`、`backend/tests/test_api_fullssweep_regressions.py`（新）、`docs/ARCHITECTURE.md`、`docs/audit/RULES_ABLATION_2026-12-17.md`、`DEV_LOG.md`、`HANDOFF.md`、`docs/v0.11.0/PROGRESS.md`、`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`、`reviews/B-P0P1P2-2026-12-18.md`、`reviews/B-P0P1P2-2026-12-19-r2.md`（复核报告入册）
- **问题描述**: 复核 35 条断言 = 成立 23 / 不成立 8（A6、A12、A14、A28、A29、A32、A34、A35）/ 无法判定 4（A7 全量、A11 探针外网、A16 npm audit、A21 pip dry-run，均因 reviewer 约束禁外网/禁全量）。可自闭环不成立项：**A34** FR-12 持久化 `body.qa` 缺 `ok` 键 → 前端刷新后 `qa.ok` 为 undefined 落入「AI 质检不可用：未知错误」分支，而测试 mock 了后端不存在的 `ok:true` 造成假绿；**A29** 健康面前端 `ProviderHealthPanel` 未消费 `stats_24h`/`recent_24h_degraded`，`REASON_LABEL` 缺 `24h`；**A6** P0-1 未按计划拆 `security.py`/未收缩豁免/缺 `test_api_fullssweep_regressions.py`；**A28** 活库「近 24h 0 ok / 357」口径错误（SQLite `datetime('now','-24 hours')` 与带 `T` 的 ISO 字符串混比）；**A35** DEV-0580 测试计数失实（后端实为 6 条、V1 卡片实为 2 用例）。A12（活库 pi ok=1）/A14（降级签字）/A32（attention_events>0）属 owner 待办（P0-6/P0-5 Step 3），不能自闭环。
- **实现思路**: ① **A34 三方同修**：后端 `write_qa` 载荷补 `"ok": True, "error": None`（与即时响应同 schema），测试断言持久化 `qa["ok"] is True and qa["error"] is None`；前端 `AdviceQaResult.ok/error` 改可选，展示判定改 `qa.ok !== false && qa.verdict != null`（兼容旧持久化行）；刷新用例 fixture 改用后端真实持久化形状（无 `ok` 键），断言不出现 error 卡。② **A29** `ProviderHealthPanel` 加 `stats_24h`（含 `consecutive_failures`）/`recent_24h_degraded`/`REASON_LABEL['24h']`，渲染 `24h 成功率 · P95 · 连续失败` 行与 7 日并列 + 2 条测试。③ **A6 按计划拆分**：新 `security_entity_service.get_entity_or_404()`（404 在取数 try 之外），`api/security.py` 198→192 行，`_LINE_EXEMPTIONS["security.py"]` 198→192；按计划新增 `test_api_fullssweep_regressions.py`（D1/D2/D3 三测）；services 157→158，`generate_meta.py --fix` 同步 7 份文档。④ **A28** 按 UTC ISO 口径复算活库近 24h = 0 ok / 91（2026-12-19 00:05 查询），更正 DEV_LOG/计划/HANDOFF/PROGRESS。⑤ **A35 与文档漂移**：DEV-0580 计数改「后端 6 条（service 3 + attention API 1 + contract 2）/ 前端 V1 2 + QA 4」；索引数字 441/35,274 → 445/35,584（加入本条后 446 条 / 35,664 B）；计划 7.18.8→7.18.7、P0-2 验收表 DEV-0575→DEV-0577、P0-4 注释 env>yaml；RULES_ABLATION 历史命令行加改名注记。
- **核心变更**: 见关联文件。二轮复核 §2 文档漂移修补：`docs/ARCHITECTURE.md:33` 图框 156→158（门禁槽位盲区，`generate_meta --check` 现仍绿）；计划 P2-2 结果改 35,664 B/446 条、P0-6 Step 4 SQL 改 UTC ISO 口径（`strftime('%Y-%m-%dT%H:%M:%S','now','-1 day')`）并补 `attention_events > 0` 复验、补查询时点；PROGRESS 时间戳/标题改 0575~0581；HANDOFF 体积 57→59KB；两处注释与实现对齐（健康面含 24h、qa 持久化键说明）；两个新文件补结尾换行。二轮补丁复核（`reviews/B-P0P1P2-2026-12-19-r2.md` §5）8/8 成立；§5.2 非阻断项修 4 条（pi 说明注释补 24h、P0-6 查询改只读 URI `file:$PWD/backend/hotspot.db?mode=ro`、HANDOFF 体积写字节数、DEV-0578 补查询时点）并把计划头部状态行改为 47/52；剩余「generate_meta 未覆盖 ARCHITECTURE 图框文本」与「A34 新持久化形状 reload 独立用例」留观察。
- **测试验证**（全部本机实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_fr12_advice_qa.py backend/tests/test_api_fullssweep_regressions.py backend/tests/test_route_smoke.py backend/tests/test_api_layer_guard.py backend/tests/test_feature_gates.py -q` → **74 passed**
  - `cd frontend && npx vitest run src/components/settings/ProviderHealthPanel.test.tsx src/components/sentinel/advice/AdviceQueuePanel.test.tsx` → **33 passed**（17 + 16）；`npx tsc --noEmit` → 0 错
  - `python3 scripts/generate_meta.py --check` → OK（services **158**）· `generate_agent_docs.py --check` → OK · `.venv/bin/ruff check backend/ scripts/` → All checks passed
  - 前端全量：`npx vitest run` → **131 files / 939 tests 全绿**（+2 条 24h 健康面板用例）；`npx tsc --noEmit` 0 错；`npx vite build --logLevel error` rc=0
  - 全量后端 pytest（回改后复跑）：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,268 passed / 5 skipped / 543.20s**
- **潜在风险**: ① 复核仍有 4 项「无法判定」依赖外网/全量（A7/A11/A16/A21），由 CI 或联网复核闭合；② A12/A14/A32 仍为 owner 待办（二轮复核仍判不成立，阻断运行态验收）；③ services 157→158 由本次拆分引入，7 文档已 `generate_meta --fix` 同步。
## [DEV-0580] 2026-12-18 · FR-13 阅读回流接 v1 知识主表 + FR-12 研判队列 AI 质检入口

- **时间**: 2026-12-18 22:00–23:55
- **类型**: 功能修复（v0.11.0 遗留收尾：FR-13 阅读回流复活 + FR-12 角色质检前端消费）
- **关联文件**: `backend/services/attention_events_service.py`、`backend/api/knowledge_items.py`、`backend/services/knowledge_item_view_service.py`（新）、`backend/tests/test_attention_events.py`、`backend/tests/test_attention_events_service.py`、`backend/tests/test_knowledge_api_contract.py`、`frontend/src/components/v1/V1PrototypeKnowledgeCard.tsx`、`frontend/src/components/v1/V1PrototypeKnowledgeCard.test.tsx`（新）、`frontend/src/api/advice.ts`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.test.tsx`
- **问题描述**: ① **FR-13**：生产知识已迁到 `v1_knowledge` 主表、旧 `knowledge_items` 为 0 行。阅读事件写入前用 `knowledge_item_exists()` 检查父条目是否存在——只查旧表 → v1 条目的 view/dwell/favorite 事件被挡在门外（`attention_events` 恒 0 行，学习回路永远空转）；孤儿事件判定/清理也只关联旧表，会把全部 v1 事件当孤儿；深读接口 `GET /api/knowledge/items/{id}` 只查旧表 → v1 条目 404；v1 知识卡上没有深读入口。② **FR-12**：后端已有 advice 角色 × advisor-qa 质检端点（`POST /api/v1/advice/{id}/qa`，B5 已落），前端无入口。
- **实现思路**: ① `attention_events_service`：`knowledge_item_exists()` 查旧表或 `v1_knowledge`（缺表按「无此来源」容错，旧测试库未迁移 102 不炸）；孤儿判定抽 `_orphan_where(conn)`（两表都不存在才判孤儿），`list_orphan_events` / `cleanup_orphan_events` 共用；`maybe_create_sm2_review` **仍只给旧表建复习卡**（`review_enrich` 尚未接 v1，给 v1 建卡会出无标题孤儿复习卡），v1 阅读事件照常写入 attention_events（回流主目标）。② 深读回退放 service 层（api 层禁直调 repository 且单文件 ≤150 行守卫）：新 `knowledge_item_view_service.get_v1_item_view()` 把 v1 行投影成旧 `KnowledgeItem` 形状（`content` 取 `v1_knowledge.body`，`content_tier` 按正文是否非空给 `full`/`stub`，缺表 `sqlite3.OperationalError` 返回 None）；`api/knowledge_items.get_item` 旧表查无后回退 v1。③ 前端 v1 知识卡加「深读」链接（`/knowledge/deep-read/{id}`，`data-testid=v1-knowledge-deep-read`）。④ `advice.ts` 加 `AdviceQaResult` / `qaAdvice()` / `body.qa`；`AdviceQueuePanel` 加「AI 质检」按钮（`data-testid=advice-qa`，`qaBusyId` 防重入）、行内结果卡（verdict 三态 `pass/needs_fix/reject` 中文映射、issues 列表、error 中文映射；失败不改草稿状态；刷新后回退 `body.qa` 展示）。
- **核心变更**: 见关联文件；后端新增 6 条测试（`test_attention_events.py` 1 条 v1 事件 201 + `test_attention_events_service.py` 3 条 v1 存在/孤儿判定/SM-2 不建卡 + `test_knowledge_api_contract.py` 2 条回退契约），前端新增 `V1PrototypeKnowledgeCard.test.tsx` 2 用例 + `AdviceQueuePanel.test.tsx` 4 条 QA 用例（按钮/成功 verdict/失败降级/body.qa 回显；全量 937 = 931 + 4 + 2）。
- **测试验证**（全部本机实跑）:
  - **定向**：`.venv/bin/python -m pytest backend/tests/test_attention_events.py backend/tests/test_attention_events_service.py backend/tests/test_knowledge_api_contract.py -q` → **41 passed**
  - 前端全量：`npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 937 tests 全绿**；`npx vite build --logLevel error` → rc=0
  - `test_api_layer_guard.py` → **4 passed**（`knowledge_items.py` 127 行 ≤150、service 层承载 repository 访问）
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① SM-2 复习转化对 v1 条目仍未开（`review_enrich` 未接 v1），属已知缺口留待后续；② 深读前端页面是否按 id 命中回退路径只由契约测试覆盖，**未做真实浏览器走查**；③ 活库 `attention_events` 仍为 0 行（后端未重启，要等 FR-13 事件真正开始写入需 P0-6 重启）。
## [DEV-0579] 2026-12-18 · FR-2 24h 灾难性失败判据：近期全断不再被 7 日均值掩盖 + 健康面并列展示

- **时间**: 2026-12-18 16:00–23:55
- **类型**: 功能修复（FR-2 降级模式增强；路由门禁 + 观测面）
- **关联文件**: `backend/services/llm_usage_stats.py`、`backend/services/ai_hub/route_gate.py`、`backend/services/llm_degraded_mode.py`、`backend/services/observability_llm_health.py`、`backend/tests/test_provider_health_routing.py`、`backend/tests/test_llm_health_api.py`、`backend/tests/test_observability_llm_health.py`
- **问题描述**: 12-08 后 LLM 供给崩塌（pi 成功率 9.3%），但既有门禁只看 7 日失败率与 5m 窗口：某 provider 只要过去 7 日累计仍 ≥20% 成功率就放行，近期连续 100% 失败要被拖到 7 天后才降级；健康面也只有 `stats_7d`，看不出「最近全断」。需要「近 24h 灾难性失败」判据：失败率 ≥80%（样本 ≥4）或连续失败 ≥5 次即排除（pi 同样适用），并在健康面与 7 日指标并列展示。
- **实现思路**: `llm_usage_stats` 的 30s 缓存由单条扩为 `_CACHES = {"7d", "24h"}`，抽出 `_aggregate(hours, label)`；SQL 补 `id` 列并按 `occurred_at ASC, id ASC` 计算每 provider 的连续失败数 `consecutive_failures`；新增 `provider_stats_24h()` 与 `is_recently_unusable(agg, failure_rate=0.8, min_samples=4, consecutive_limit=5)`（常量 `RECENT_FAILURE_RATE` / `RECENT_MIN_SAMPLES` / `CONSECUTIVE_FAILURE_LIMIT` / `RECENT_WINDOW_HOURS=24`，样本不足不判）。`route_gate` 先算 24h 再算 7d，命中则 `reasons.append("24h")`；响应新增 `recent_24h_degraded` 键；异常兜底分支加 `_retry_recent_24h_degraded()`（失败即 False，绝不抛出）。`llm_degraded_mode.compute_live_state` 把「`routing.allowed` 但 24h 不可用」的 provider 从 usable 归入 unavailable（惰性 import 保持本模块零硬依赖，异常不改判）。`observability_llm_health.llm_health_snapshot` 每 provider 补 `stats_24h` 与 `routing.recent_24h_degraded`（取同一门禁判定，不另算）。
- **核心变更**: 见关联文件；测试侧修 3 处在途失败：`test_blocks_provider_with_24h_disaster_even_if_7d_ok` 原数据 4/14=28.6% 违反自身「7d 不达标」前置 → 补 20 次 72h 前成功使 7d 4/24<20%；`test_24h_thresholds_need_enough_samples_or_streak` 两阶段原数据被 7d 规则先命中 → 补 72h 前成功压 7d 到 13% / 4.8%，使 `reasons` 恰为 `["24h"]`；`test_llm_health_api.py` routing 字段集合加 `recent_24h_degraded` 并逐字段断言。
- **测试验证**（全部本机实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_provider_health_routing.py backend/tests/test_llm_health_api.py backend/tests/test_observability_llm_health.py -q -p no:randomly` → **47 passed**
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed（修 route_gate import 排序 + llm_usage_stats `__all__` RUF022 排序）
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① 24h 判定直接读 `llm_usage_log` 实时表，若供应商突抖（4 次样本里 4 败）会快速排除 24h，恢复靠 24h 窗口滑出或样本重新转好——阈值可由常量调；② `consecutive_failures` 在 7d 聚合里也计算，订单按 `occurred_at ASC, id ASC` 依赖 `occurred_at` 统一格式（活库异常格式 0 行已核）；③ 活库 `llm_usage_log` 近 24h（UTC ISO 口径，2026-12-19 00:05 查询）0 ok / 91 条，重启后需观察 24h 判据是否按预期把 pi 等排除。
## [DEV-0578] 2026-12-18 · P0/P1/P2 修复批次收尾（P0-3 版本守卫 + P0-4 pi --model 接线 + P0-5 通道快照 + P1-3 optional 下限 + P2-1/2/3/4）

- **时间**: 2026-12-18 16:30–23:55
- **类型**: 缺陷修复 + 门禁补强 + 文档/卫生整理（计划：`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`）
- **关联文件**: `scripts/generate_meta.py`、`backend/tests/test_version_header_guard.py`（新）、`AGENTS.md`（头部版本日期恢复）、`backend/services/llm_pi_service.py`、`config/llm.yaml`、`backend/tests/test_llm_pi_accounting.py`、`scripts/probe_llm_channels.py`（新）、`docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`（新）、`backend/requirements-optional.txt`、`frontend/src/components/settings/OpsRunsPanel.test.tsx`、`docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`、`~/.ai-usage/scripts/split_devlog.py`（仓外）、`DEV_LOG_INDEX.md`
- **问题描述**: 2026-12-18 修复计划列 P0/P1/P2 共 12 任务 52 步，其中多项未落地：① P0-3 `generate_meta.py::check_agents_version` 找不到版本头时静默返回空列表 → 版本门禁空转，AGENTS.md 头部版本日期被删也不报错；② P0-4 旁路 `llm_pi_service.call()` 的 argv 未传 `--model`，pi 永远用 `~/.pi/agent/settings.json` 的默认模型（其上游 TCP 443 不可达 → 每次 60s 超时）；③ P0-5 无全通道健康快照存档；④ P1-3 `requirements-optional.txt` 缺 crawl4ai 0.9.6 真实依赖下限（crawl4ai 0.9.0 元数据要求旧 pillow/pyopenssl 与 lock 冲突）；⑤ P2-1 `OpsRunsPanel.test.tsx` 断言抢跑竞态；⑥ P2-2 `DEV_LOG_INDEX.md` 94,373 B 超 40KB 目标；⑦ P2-3 `FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md:5` 指向已改名的 `docs/AGENTS.md`；⑧ P2-4 `.mimosa/hook-state` 378MB 含 13 个陈年 baseline（其中 3 份含 `.env` 明文副本）。
- **实现思路**: 逐项按计划落地：① `check_agents_version` 匹配不到版本头改为返回错误（`validate_agents_version` 不再空转），新增 `test_version_header_guard.py` 用临时副本缺头/有头两用例钉住；恢复 AGENTS.md 头部版本日期。② `llm_pi_service` 新增 `_resolve_model()`（env `HOTSPOT_PI_MODEL` > `config/llm.yaml` `pi.models.score` > 空串；空串不下传保持旧行为；配置读失败降级旧行为），argv 在 prompt 前拼 `--model <model>`，usage 记录 `model=_resolve_model() or _BIN`；`config/llm.yaml` pi.models.score 填 `qwen-token-plan/qwen3.8-flash`（实测 stopReason=stop / 正文非空 / 2.07s 最快）。③ 新 `scripts/probe_llm_channels.py`（`--pi-models` / `--bypass` / `--all`，隔离临时 DB 不写活库，只输状态码/耗时，不喷提示词与密钥），实跑 `--all` 2/3 可用并存档 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`；`register_llm_degraded.py --status` 读出 `available=false / usable_providers=[] / registered=null`（**是否注册留 owner 签字，未代签**）。④ `requirements-optional.txt` 加 `crawl4ai>=0.9.6`、`pyOpenSSL>=26.5.1` 下限并写注释；`pip install --dry-run -r backend/requirements-optional.txt` 无冲突（解析到 crawl4ai-0.9.6 / pyOpenSSL-26.5.1 / nltk-3.10.4 / patchright-1.64.4 / playwright-1.66.1）。⑤ OpsRunsPanel 测试改用 `waitFor(() => screen.getByText('失败 1'))` 等数据态。⑥ 改 `~/.ai-usage/scripts/split_devlog.py` `build_index()` 为三列（编号/时间/标题，标题截 30 字）并重建索引：94,373 → **35,584 字节**（441 条时重建，加入 DEV-0577~0580 后 445 条）。⑦ 改指向根 `AGENTS.md`。⑧ 删除 13 个 7 天前 `*.baseline`（378M → 5.1M，当前会话状态保留）。
- **核心变更**: 见关联文件；计划文件 47/52 步勾选（余 5 步为 owner 项：P0-5 Step 3 签字、P0-6 重启补跑 4 步）。
- **测试验证**（全部本机实跑）:
  - `python3 scripts/generate_agent_docs.py --check` → rc=0；`python3 scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 86 / services 157 / core_routers 76 / migrations 169 / mcp_tools 21，含版本头校验）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
  - `.venv/bin/python -m pytest backend/tests/test_version_header_guard.py backend/tests/test_llm_pi_accounting.py -q` → **16 passed**
  - 探针：`.venv/bin/python scripts/probe_llm_channels.py --all` → `(pi 默认)` 60.01s timeout FAIL；`qwen-token-plan/qwen3.8-flash` OK 1.77s / 2.35s；汇总 2/3 可用（前一快照 1.27s / 1.24s）
  - `register_llm_degraded.py --status` → `{active:true, available:false, indeterminate:false, usable_providers:[], registered:null, checked_at:2026-12-18T15:43:39+00:00}`
  - P1-3：`pip install --dry-run -r backend/requirements-optional.txt` → `Would install Crawl4AI-0.9.6 nltk-3.10.4 patchright-1.64.4 playwright-1.66.1 pyOpenSSL-26.5.1`（无冲突）；`pip-audit -r backend/requirements.lock` → 0 漏洞；`pip check` 仍列 3 条旧元数据冲突（crawl4ai 0.9.0 / pyopenssl 26.3.0，计划明言不动 venv，按计划「明确豁免并写理由」）
  - P2-1：`npx vitest run src/components/settings/OpsRunsPanel.test.tsx` 连跑 **10 轮 → 10/10 绿（每轮 5 passed）**
  - P2-2：`wc -c DEV_LOG_INDEX.md` → **35,584**；条目 445（主文件 14 + 归档 431）
  - P2-4：`du -sh .mimosa/hook-state` → 378M → **5.1M**
  - 前端全量：`npx tsc --noEmit` 0 错、`npx vitest run` 131 files / 937 tests 全绿、`npx vite build --logLevel error` rc=0
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① P0-6（重启 + 观察一轮 tick + 确认 LLM 真实出文）与 P0-5 Step 3（降级注册签字）仍属 owner 动作，未执行前活库仍是 `llm_usage_log` 24h（UTC ISO 口径，2026-12-19 00:05 查询）0 ok / 91、`attention_events` 0 行、8000 端口无监听；② 探针 `--all` 的 `(pi 默认)` 通道 60s 超时是用户 pi 默认配置问题，本计划刻意未改 `~/.pi/agent/settings.json`；③ `pip check` 3 条旧冲突的豁免仅属「不动 venv」策略，升级主环境后应复核归零；④ `split_devlog.py` 修改在用户级目录（仓外），需与 `~/.ai-usage` 保持一致。
## [DEV-0577] 2026-12-18 · 规则文件漂移处置 owner 选 C 落地（P0-2）：gortex 块改名 + Design Skills 精简 + 恢复「实现与验证分离」

- **时间**: 2026-12-18 22:00–23:55（工作区改动成形于此前会话，本轮核对、验证并补登记）
- **类型**: 规则/文档治理（零生产代码改动）
- **关联文件**: `AGENTS.md`、`CLAUDE.md`（同源生成）、`docs/_AGENTS.gortex.md`、`docs/_CLAUDE.gortex.md`（由 `docs/AGENTS.md`、`docs/CLAUDE.md` 改名）、`docs/audit/RULES_ABLATION_2026-12-17.md`（§7.1 owner 裁决记录）、`scripts/AGENTS.md`、`backend/services/AGENTS.md`、`README.md`、`PROJECT.md`、`docs/ARCHITECTURE.md`
- **问题描述**: 2026-12-17 规则消融实验（DEV-0574）检出静态问题：① `docs/AGENTS.md` / `docs/CLAUDE.md` 的 gortex 自动块被 DSH 当作 `docs/` 目录指令整段注入，但 DSH 技能目录里没有任何 `/gortex-*` 技能（纯占注入位）；② `AGENTS.md`「Available Design Skills」表文字写「15 个设计族技能」而同一段 Tier 枚举实数是 17（与 `ls .agents/skills` 一致），且 `.agents/skills/` 被 gitignore、对不读该目录的会话无效；③ 共享规则块被压成 8 条时删掉了「实现与验证分离」。P0-2 要求 owner 在选项 A/B/C 间裁决。
- **实现思路**: owner 于 2026-12-18 选 **C**（见 `RULES_ABLATION_2026-12-17.md` §7.1）：保留 gortex 改名与 Design Skills 精简，**恢复第 2 条「实现与验证分离」**，共享块 9 条（8 + 恢复 1 条）——与用户级 PROTOCOL §4 形成「项目入口 + 用户级全文」两层，不删除任一处。未采纳的 P2（口径 3 处引用）/ P4（DEV_LOG 保留条数 50 vs 14 冲突）/ P6（7 条无增量规则压缩）/ P7（install.py 不加 user_rules）保持待拍板状态。
- **核心变更**:
  - `docs/AGENTS.md` → `docs/_AGENTS.gortex.md`；`docs/CLAUDE.md` → `docs/_CLAUDE.gortex.md`（内容保留，加 `_` 前缀避免目录指令自动加载）
  - `AGENTS.md` 共享规则块恢复第 2 条「实现与验证分离」（9 条）；「Available Design Skills」17 行表压缩为一行指针
  - `CLAUDE.md` 同名块由 `scripts/generate_agent_docs.py --fix` 重新生成（不手改），两文件规则差异 = 0
  - 同步 `scripts/AGENTS.md`、`backend/services/AGENTS.md`、`README.md`、`PROJECT.md`、`docs/ARCHITECTURE.md` 的数字与 gortex 路径
- **测试验证**（全部本机实跑）:
  - `python3 scripts/generate_agent_docs.py --check` → `OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`（rc=0）
  - `python3 scripts/generate_meta.py --check` → OK（7/7 文档数字一致性、版本一致性均通过）
  - 共享块实测 9 条（`grep` 核对 1–9）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
- **潜在风险**: ① `docs/_AGENTS.gortex.md` 改名后 Cursor/Gortex MCP 是否仍扫描新文件名未经本机验证（Claude Code 不挂 Gortex MCP）；② 未采纳的 P2/P4/P6/P7 仍待 owner 拍板；③ 用户级 `~/.ai-usage/PROTOCOL.md` 与 `~/.trae-cn/user_rules` 本轮零改动。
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
## [DEV-0575] 2026-12-18 · 修 3 个线上 5xx + 补全路由冒烟门禁 + 清前端死代码

- **时间**: 2026-12-18 15:15–15:50
- **类型**: Bug修复 + 测试门禁补强（关联审计：`docs/audit/API_FULLSWEEP_2026-12-16.md`）
- **关联文件**: `backend/api/cache.py`、`backend/api/security.py`、`backend/services/federation_service.py`、`backend/tests/test_route_smoke.py`（新）、`backend/tests/test_feature_gates.py`、`frontend/src/api/settings/ops.ts`
- **问题描述**: 2026-12-16 全仓接口实测报出 3 个稳定 5xx，当时全量 5,243 个测试全绿。① `GET /api/cache/stats` 恒 500（`AttributeError: 'TTLCache' object has no attribute 'size'`）；② `GET /api/security/entities/{不存在id}` 返回 500 而非 404（`NotFoundException` 被同函数 `except Exception` 吞掉）；③ `GET /api/knowledge/search?q=<任意非空>` 恒 500（wiki 条目 `title: 123` 被 YAML 解析成 int，`title.lower()` 崩）。漏测根因：`test_feature_gates.py` 只断言 `!= 404`（500 也算过），且全仓没有任何"每个已注册路由真打一次"的门禁。
- **实现思路**: ① `cache.py` 删掉两行多余的 `.size()` 调用，直接用 `stats()`（其返回本就含 `size`）；② `security.py` 把"取数"与"判空→404"拆开，`NotFoundException` 移出 `try` 块，不再被兜底吞掉；③ `federation_service` 新增 `_title_str()` 统一把 frontmatter title 收敛为 str（脏数据只降级不炸接口），并在 hotspot/local 两处取值点接入；④ 新增 `backend/tests/test_route_smoke.py`：从**生产 app** 的 `openapi()` 枚举全部无参 GET（实测 168 条，排除 7 条后实探 161 条），打到按同一 `register_routers` 装配的轻量 app，断言全部 `< 500`，另加三条历史 5xx 定点回归钉；⑤ `test_feature_gates.py` 的 `test_core_endpoints_not_404` 增加 `< 500` 断言并改名注释说明目标函数修正；⑥ 删 `ops.ts` 里 5 个 `/api/skill-registry*` 死函数（后端该域 2026-11-19 已退役，前端零调用）。
- **核心变更**:
  - `backend/api/cache.py`: `cache_stats` 改为 `{"list_cache": list_cache.stats(), "detail_cache": detail_cache.stats(), ...}`，删除不存在的 `.size()` 调用
  - `backend/api/security.py`: `get_entity` 的 `except Exception` 只包 `_repo.get_entity()`，缺失判断挪到 try 外，404 语义恢复
  - `backend/services/federation_service.py`: 新增 `_title_str()`；`search()` 两处 `fm.get("title")` 改走该函数
  - `backend/tests/test_route_smoke.py`（新，7 用例）：全路由 5xx 冒烟 + 缺失资源 404 + 三条历史缺陷回归钉 + 脏 title 端到端 + 覆盖面下限断言
  - `backend/tests/test_feature_gates.py`: 核心端点断言由 `!= 404` 收紧为 `< 500` 且 `!= 404`
  - `frontend/src/api/settings/ops.ts`: 删 5 个 skill-registry 死函数及随之无用的 `ApiFetchOptions` 类型导入（200 → 153 行）
- **测试验证**（全部本机实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_route_smoke.py -q` → **7 passed / 1.52s**
  - **变异验证（关键）**：`git checkout` 回退三个修复文件后重跑 → **4 failed**（`test_no_registered_get_route_returns_5xx`/`test_missing_resource_routes_return_404_not_500`/`test_known_5xx_regressions_stay_fixed`/`test_frontmatter_title_coercion...` 全红）；单独回退 `federation_service.py` 时 `test_search_survives_numeric_title_in_wiki` 报 `AttributeError: 'int' object has no attribute 'lower'` → 证明门禁对三个缺陷均**真承重**，不是靠数据修复蒙过
  - 端点直测（TestClient）：`/api/cache/stats` → **200**、`/api/security/entities/NOPE-9999` → **404**、`/api/knowledge/search?q=安全` → **200**
  - `test_feature_gates.py` → **49 passed**
  - 全量 `.venv/bin/python -m pytest backend/tests/ -q` → 见本条"补记（全量测试结果）"
  - `.venv/bin/ruff check` 本批 5 个文件 → All checks passed；`npx tsc --noEmit` → 0 错
  - 生产库未被污染：冒烟测试前后 `backend/hotspot.db` mtime 不变（15:29:29）
- **潜在风险**:
  - ① 排除名单是我的选择（SSE `/api/events`、出网 `/api/proxy/test`、受管子进程 `/api/agent-engine/*`、两个 LLM advisor 端点），每条都有理由但**不是**"天然无需检查"——若将来这些端点出现 5xx，本门禁抓不到；
  - ② 冒烟只覆盖**无参 GET**（168/210 条 GET）；42 条带路径参数的 GET 与 188 条写操作仍未纳入，写操作需独立数据根 fixture 才安全；
  - ③ `parse_frontmatter` 的**更深根因未修**：它先 `strip('"')` 再数字强转，所以 `title: "123"` 加引号也仍会被转成 int（仓库已有注释记录 id/slug 只能豁免）。本次只做调用侧兜底，解析器本身仍是 16 个模块共用，改动面大，未动；
  - ④ 本地 `llm-wiki-2.0/items/957e6ab21e3e.md` 已改 `title: "123"`（该目录 gitignored，不入库），仅本机生效，代码兜底才是长期保护。
- **补记（全量测试结果）**: `.venv/bin/python -m pytest backend/tests/ -q` → **5,247 passed / 5 skipped / 3 failed / 631.72s**。3 条失败**全部来自并行 agent 未完成的 FR-2 改动**（`route_gate` 24h 判据 + `llm_usage_stats` 24h 聚合）：`test_provider_health_routing.py::test_blocks_provider_with_24h_disaster_even_if_7d_ok` / `test_24h_thresholds_need_enough_samples_or_streak` / `test_llm_health_api.py::test_health_returns_routing_verdict_from_route_gate`（后者因 `route_gate` 返回值新增 `recent_24h_degraded` 键，未同步面板断言）。**归属证据**：把 `route_gate.py`/`llm_usage_stats.py` 临时回退到 HEAD 后，失败数从 3 变 **9**（该文件新增的 6 条 24h 用例全红）→ 说明这 3 条依赖对方的在途代码；`route_gate` 与 `llm_usage_stats` 均不 import 本批任何改动模块。**本批自测面全绿**：`test_route_smoke.py` 7 passed、`test_feature_gates.py` 49 passed、`test_api_layer_guard.py` 对本批两文件通过（`security.py` 198 = 豁免上限 198，未超）、`test_cache.py` + `test_knowledge_api_contract.py` 全绿。同日另见 `test_api_layer_guard` 两报红（`knowledge_items.py` 159 行 / repository 直调 2 处）同属并行 agent 的 FR-13 改动，非本批。
## [DEV-0574] 2026-12-17 · 用户级 / 项目级规则消融实验（零规则改动，存量 25 探针 × 2 条件 × 2 重复）

- **时间**: 2026-12-17 14:14–15:34
- **类型**: 审计（规则消融；对象是规则文本的边际行为影响，区别于 DEV-0573 的机制消融）
- **关联文件**: `docs/audit/RULES_ABLATION_2026-12-17.md`（新）、`docs/audit/rules_ablation_runner.py`（新，可复现）、`docs/audit/rules_ablation_results_2026-12-17.json` + `.jsonl`（新，原始 100 条结果）、`reviews/B-RULES-ABLATION.md`（独立只读复核）
- **问题描述**: 用户要求对「当前开发的用户级和项目级规则」开展消融实验，目的是强化模型能力、降低无效配置；需要逐条判断规则是否真正影响模型行为，产出保留 / 合并 / 删除的证据与建议。
- **实现思路**: ①先盘点载体与注入路径：user_rules（TRAE 读，13 条）、PROTOCOL（install.py 注入 6 端，§0–§10）、~/.claude/CLAUDE.md 用户头（含任务收尾三段）、AGENTS.md 共享规则（8 条，DSH 实际加载）及 CLAUDE.md 同源副本、docs/AGENTS.md + docs/CLAUDE.md 自动块；核对引用资产存在性与重复/冲突。②行为探针：经本机 magpie 网关（http://127.0.0.1:3425）直接调模型，同一任务文本 × 同一确定性 grader，system prompt 含该条规则逐字原文 vs 不含，temperature 0.2，每条件 2 次重复；主模型 cherryplus free，429/502 依次兜底 discovery-api-intern-ai-org/deepseek-v4.1-flash-1017 并记录实际模型。③判读：with>without 承重、< 反效果、都过无增量、都败未生效；结果按同模型成对复算，混用模型事实披露。④逐调用增量落盘 .jsonl，支持断点续跑。
- **核心变更**:
  - `docs/audit/rules_ablation_runner.py`（新，390 行）：33 规则单元抽取 + 25 探针 grader + 网关调用 + 兜底 + 增量落盘 + 同模型分列汇总
  - `docs/audit/RULES_ABLATION_2026-12-17.md`（新）：载体盘点、静态发现 F-1..F-9、全量 25 探针表、7 条无增量判读、局限、复现命令、8 项待用户拍板提案
  - 规则文件本身零改动（user_rules、PROTOCOL、~/.claude/CLAUDE.md、AGENTS.md、CLAUDE.md 均未动）
- **测试验证**:
  - 全量：`.venv/bin/python docs/audit/rules_ablation_runner.py --repeats 2 --workers 4` → rc=0，100/100 调用成功、0 error，676.1s，prompt 13,394 / completion 73,264 token；汇总 **承重 18 / 无增量 7 / 反效果 0 / 未生效 0**（无增量：U-R1 U-R2 U-R3 U-R5 U-R9 U-P3 U-P8）
  - 模型混用：cherry-free 81 次、discovery-1017 19 次（日志 18 条配额限流 + 1 条 502）；同模型成对复算方向全不变，U-R10 由 pilot 纯 cherry 2/2 vs 0/2 补证
  - pilot 教训：max_tokens=600 时推理模型 reasoning 耗 438 token 致正文截断误判 FAIL，提到 1500 后 U-R10 2/2 vs 0/2
  - 静态实测：install.py --check rc=0 全部已同步；generate_agent_docs.py --check rc=0；generate_meta.py --check rc=0；harness_analyze --check rc=0（errors 0）；~/.agents/skills 210 项；docs/AGENTS.md / docs/CLAUDE.md gortex 出现 25/24 处；127.0.0.1:5188 无监听
- **潜在风险**: ①单探针只放一条规则进 system prompt，无工具无工作区，不能等同整份规则块同时注入的表现；②n=2 且 temperature 0.2，边际薄的 U-P2（2/2 vs 1/2）与 P-S5（1/2 vs 0/2）不足以单独定案；③无增量 ≠ 规则无用（弱模型/长上下文/压缩后可能兜底）；④19/100 由兜底模型作答；⑤未探针 8 / 33 单元；⑥规则文件未改，8 项精简提案待用户拍板。
