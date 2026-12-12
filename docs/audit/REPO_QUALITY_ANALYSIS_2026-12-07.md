# hotspot 仓库质量综合分析（v0.9.0 终态 · 2026-12-08 00:05 复测）

> **日期**：2026-12-08 00:05（第三轮复测）
> **对象**：`/Users/duke/Documents/hotspot`，分支 `main`，HEAD `1f15fc5c`
> **版本口径**：代码版本 `0.8.12`（`backend/version.py` + `frontend/package.json`）、产品立项 `v0.9.0`（PRD）、引擎 `0.1.0`（`agent-engine/package.json`）
> **性质**：独立只读分析。本轮不修改代码、不写库、不触发采集；关键数字均本机复跑，命令随文给出；少量历史基线注明来源。
> **与上一版（2026-12-07 23:49）的关键差异**：
> ① 复跑了前端全量测试、覆盖率、tsc、build、依赖审计与 86 条守卫测试；
> ② 新增运行态遥测：`llm_usage_log`、`job_runs.meta_json`、`observability_alerts`、三内核 KPI；
> ③ 发现并定位 **K3 KPI 结构性 null** 与 **K2 七日窗口即将清零**；
> ④ 修正上一版三项判断：`execution_runner` 已接线、SK 代号未进用户界面、`v1_materials` 并非零消费者；
> ⑤ 分析期间工作树被并发修改（详见 §1.3），本版严格区分「已提交 HEAD」与「在途工作树」。

---

## 0. 摘要与总判

**一句话**：hotspot 的工程底座仍在变好，但产品飞轮仍未闭合。本轮把「K3 空转」从「数据不足」升级为**可定位的结构性缺陷**（`advice_auto_tick_job` 不返回结果，`job_runs.meta_json` 永远为空，三内核面板的 K3 因此恒为 `null`）；同时把「K2 已闭环」修正为**「靠 2026-12-02 的 5 条 run 撑着的 7 日滚动窗口，约两天后会自然清零」**。

| 视角 | 评分 | 一句话 |
|---|---|---|
| ISO/IEC 25010 系统质量（8 特性均值） | **6.4 / 10** | 安全、可维护性较好；可靠性被 AI provider 失败与 job 可观测性拖累 |
| CMMI 过程成熟度 | **6.5 / 10**（L2 稳固 / L3 部分） | 门禁、复核、AST 度量真实；但 CI 未覆盖当前 HEAD，复核者仍出过假引用 |
| ATAM 架构质量属性权衡 | **7.0 / 10** | 敏感点识别清楚，安全边界成熟；AI 单出口存在「pi 旁路」这一已知权衡 |
| 技术债量化（SQALE 风格） | **6.5 / 10** | 存量债中等、增长≈0；异常吞没与迁移零回滚仍是两项高影响债 |
| 产品价值闭环（飞轮） | **5.3 / 10** | K1 达成、K2 代码闭环但窗口将清零、K3 结构性不可观测 |
| **综合（五项等权）** | **6.3 / 10** | 「工程优秀 + 产品未闭环」；比上一版 6.4 略降，原因是产品侧证据收紧，而非工程退步 |

**本轮最值得注意的三个事实**：

1. **K3 不是「没人用」，而是「用了也看不见」**：`advice_auto_tick_job` 把 `boost_applied` 写进日志后返回 `None`，而 `instrument_job` 只把返回值落 `job_runs.meta_json`；`kernel_kpi_service.k3_boost()` 读的正是 `meta_json`。105 次 `advice_auto_tick` 全部 `ok`，但 `meta_json` 全空，面板 K3 恒 `null`。
2. **K2 的回执率 1.0 是「时间窗口的礼物」**：9 条 run 中 8 成功/1 失败，7 日窗口内的 5 条全部发生在 **2026-12-02**；12-03 至 12-07 没有新增 run。到 12-09 前后，这 5 条会滑出 7 日窗口，`auto_run_7d` 将变为 0。
3. **AI 链实际靠本地 `pi` 通道在扛**：近 7 天 `llm_usage_log` 中 agnes 失败 **2958** / 成功 **363**，sensenova 失败 **200** / 成功 **94**，openai/qwen/ollama 全失败；`pi` 成功 **3607** / 失败 **92**。这解释了为什么 `llm_pi_service` 这条「编排层旁路」仍然存在，也说明 ai_hub 的 ProviderHealth 只覆盖了失败的那一半。

---

## 1. 分析范围与证据基线

### 1.1 硬指标（HEAD `1f15fc5c` + 00:05 工作树快照）

> 下表除特别注明外，后端静态指标按 **HEAD** 计；前端测试/覆盖率/tsc/build 在 **00:05 工作树**上实跑（工作树含在途死组件删除与 `_now_iso` 收敛，差异见 §1.3）。

| 维度 | 数值 | 复跑命令 / 来源 |
|---|---|---|
| 后端规模 | **921** 个 `.py`；非测试 **104,858** 行 | `find backend -name '*.py' \| wc -l`；`wc -l` 排除 tests |
| 前端规模 | **462** 个 `.ts/.tsx`；`components/` 生产组件 **232** 个；非测试 tsx **253** 个 | `find frontend/src ...` |
| 架构数字 | jobs **56** / collectors **19** / routers **81** / services **149** / core_routers **71** / migrations **150** / mcp_tools **21** / feature gates **9** | `python3 scripts/generate_meta.py --check`（7/7 OK） |
| API 端点 | `@router.*` **383** | `git grep -hoE "@router\.(get\|post\|put\|patch\|delete)" HEAD -- backend/api \| wc -l` |
| 零消费端点 | strict **80** / baseline **91** | `python scripts/audit_zero_consumption_endpoints.py` |
| 后端测试文件 | **395** 个 | `ls backend/tests/*.py \| wc -l` |
| 前端测试 | **845 passed / 117 files**（本轮实跑） | `cd frontend && npx vitest run` |
| 前端覆盖率 | lines **72.43%** / statements **72.43%** / functions **65.22%** / branches **80.03%**（本轮实跑） | `npx vitest run --coverage` + `coverage-summary.json` |
| 前端覆盖率门 | lines/statements **57.05%**、functions **57.42%**、branches **76.39%** | `frontend/vite.config.ts` |
| 后端覆盖率门 | `--cov-fail-under=88`，CI 注释记录实测约 **89%** | `.github/workflows/ci.yml` |
| tsc / build | **0 错误 / 0 错误**（本轮实跑） | `npx tsc --noEmit`；`npx vite build` |
| 依赖审计 | 后端 `pip-audit` **0 已知漏洞**（本轮实跑）；前端 `npm audit` 在本机镜像返回 `NOT_IMPLEMENTED`，且 CI 中为 `\|\| true` 非阻断 | `pip-audit -r backend/requirements.lock`；`ci.yml` |
| 守卫测试 | 7 个守卫文件 **86 passed / 5.80s**（本轮实跑） | `pytest test_large_file_guard test_repo_root_hygiene test_isolation_guard test_url_safety test_api_layer_guard test_async_sqlite_guard test_repo_write_guard -q` |
| 文档 / 复核 | `docs/` **319** 个 md；`reviews/` **77** 份；根目录 md **11** 个 | `find docs -name '*.md' \| wc -l`；`ls reviews \| wc -l` |
| 数据库 | `hotspot.db` **163MB**（23:52 快照；00:04 活库已增至 171MB）；**116** 张表 | `ls -lh`；`sqlite3 -readonly` |
| 热榜 / FTS | `hotspots` **10,769**；`hotspots_fts` **10,769** | 同上 |
| Wiki 真源 | items **5,058** 个 md；concepts **165** 个 md | `find llm-wiki-2.0/...` |
| 异常 / 复杂度 | `except Exception` **822**（HEAD）；立即 `pass` **63**（ruff S110；AST 65）；裸 `except:` **0**；C901 **120**；F841 **22** | `grep` + `ruff check --select C901/F841/S110` |
| 大文件 | >800 行 **6** 个（1599/1578/1375/1043/837/817）；>500 行 service **19** 个 | `wc -l`；`test_large_file_guard.py` |
| 重复 / 越层 | `_now_iso` 定义 **40** 个（HEAD）；router 直连 repo **29** 个文件；service 直连 `get_connection` **80** 个文件 | `grep` |
| 前端数据层 | 生产 `useQuery` **3** 个文件；手写 `setLoading` **46** 个组件；`any` **66** 处；`@ts-ignore` **0** | `grep` |
| 死代码 | 零 import 生产组件：HEAD **3** 个（`WikiItemBrowser.tsx`、`InboxScanner.tsx`、`PersonalAgentWorkbench.tsx` 627 行）；工作树已删除后者（未提交），剩 **2** 个 | 自写只读扫描 + `git status` |
| job 可观测 | `job_runs` **20,118** 行；`meta_json` 非空 **162** 行（**0.8%**）；`failed` **9** / `ok` **20,109** | `sqlite3 -readonly backend/hotspot.db` |
| LLM 7 日 | agnes 失败 **2958** / 成功 **363**；sensenova **200/94**；openai **105/0**；qwen **112/0**；ollama **141/0**；pi **92/3607** | `llm_usage_log`，ISO 截止时间 |
| 告警 | `observability_alerts` **159** 条（critical **54** / warn **105**），**0** 条已 ack | `sqlite3 -readonly` |
| 版本 / 发布 | `APP_VERSION` **0.8.12**；前端 **0.8.12**；引擎 **0.1.0**；PRD **v0.9.0**；发布线最新 tag **v0.8.10**（另有旧 `v1.0.0`）；共 **25** tags；**31** branches | `version.py`、`package.json`、`git tag`、`git branch -a` |
| 提交节奏 | 2026-12-01 起 **59** commits；**+52,614 / -25,198** 行 | `git log --since='2026-12-01'` |
| CI | 6 个 job；权威绿灯 run **`47765714514`** @ `b18fd40f`（backend job **1020s** success）；最新 docs run **`47786455550`** @ `319e79cf` success | `gh run list` |
| 当前推送状态 | `origin/main` = `319e79cf`；HEAD **领先 4 个未推送 commit**（DEV-0527/0528） | `git rev-list --left-right --count origin/main...HEAD` |

### 1.2 本轮实跑的验证结果

- `npx vitest run`：**845 passed / 117 files / 33.12s**，exit 0。
- `npx vitest run --coverage`：lines **72.43%**，高于 57.05% 门槛；exit 0。
- `npx tsc --noEmit`：**0 错误**；`npx vite build --logLevel error`：**0 错误**。
- `pip-audit -r backend/requirements.lock --skip-editable`：**No known vulnerabilities found**。
- 守卫子集：**86 passed / 5.80s**，exit 0。
- `generate_meta.py --check`：**7/7 OK**；`generate_agent_docs.py --check`：**OK**；`check_ci_workflows.py`：**OK**；`harness_analyze.py --check`：**exit 0**（5 warnings / 5 waivers）。
- 端点零消费审计：**383 total / 303 consumed / 80 zero**（strict）。
- 三内核 KPI 实跑：K1 **5.89%**（100/1698，溯源率 **1.0**，快照时点）；K2 **receipt_rate=1.0 / auto_run_7d=5 / queued_over_24h=0**；K3 **latest_boost_applied=null / sum=0 / runs_with_meta=0**。

> **后端全量 pytest**：本轮后台 fresh run 为 **4,956 passed / 5 skipped / 0 failed / 945.06s，exit 0**；该次运行与工作树并发编辑重叠（见 §1.3），作趋势参考。上一轮**干净**全量基线为 **4,953 passed / 5 skipped / 0 failed / 741.50s**（`reviews/B-P0-SPLIT.md` §0/E1，commit `4b7a07b7`）。CI 在 `b18fd40f` 的记录为 **4,943 passed / 5 skipped**。三者差异来自新增守卫/回归测试（DEV-0528/0529），不是回归。

### 1.3 基线漂移与并发改动（必须如实披露）

本轮分析期间，工作树被**并发修改**（不是本分析代理所为）：

- 起始（23:55）：`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`backend/api/maintenance_db_api.py`、`backend/services/maintenance/retention.py` 有 DEV-0529 在途改动；新增 `backend/tests/test_cleanup_history_tables.py`。
- 00:00–00:05（截至 00:05 快照）：出现 **45** 个 modified/untracked 条目，包括：
  - `frontend/src/components/sentinel/PersonalAgentWorkbench.tsx`（627 行）与 `personal-agent.css` **被删除**（未提交）；
  - 新增 `backend/utils/time.py`，把 `_now_iso` 收敛为单一实现；**33 个文件**已改为 `from backend.utils.time import now_iso as _now_iso`，HEAD 上仍有 **7** 个本地定义；
  - `backend/services/nav_service.py`、`backend/observability_records.py`、`backend/repository/db.py` 等文件被同步修改。
- 活库 `hotspot.db` 在 23:52–00:04 从 **163MB** 增至 **171MB**，说明后端/采集仍在运行。

**处理口径**：

1. 所有「已提交基线」数字以 **HEAD `1f15fc5c`** 为准；在途工作树的数字单独标注「在途」，不并入已提交结论。
2. 后端全量 pytest 与工作树并发编辑重叠，结果可能受文件变更干扰；本版以**上一轮干净全量**为正式基线，fresh run（4,956 passed）仅作趋势参考。
3. 本分析**未修改任何文件**；`PersonalAgentWorkbench` 的删除与 `_now_iso` 收敛是并发会话的改动，不是本分析的产出。

---

## 2. 方法论说明

本轮沿用 5 种方法，让「开发流程 / 代码质量 / 架构 / 产品设计」各有独立、可复算的判据；另加两项横切核对。

| # | 方法 | 回答的问题 | 对应范围 |
|---|---|---|---|
| 1 | **ISO/IEC 25010 产品质量模型** | 系统作为「产品」的 8 质量特性如何 | 运行质量 / 代码质量 / 安全 / 可用性 |
| 2 | **CMMI 过程成熟度（Level 1–5）** | 开发流程是否可重复、可度量、可优化 | 开发流程 |
| 3 | **ATAM 架构质量属性权衡分析** | 架构决策在哪些质量属性上敏感、哪些是风险 | 架构 |
| 4 | **技术债量化（SQALE 风格 + 代码度量）** | 维护性债务多大、集中在哪里 | 代码质量 |
| 5 | **产品价值闭环（第一性原理 / 飞轮闭合度）** | 产品是否真的产生「判断→行动→学习」闭环 | 产品设计 |
| 6 | **交付链核对** | 代码是否真的推送、CI 是否真的覆盖当前 HEAD、发布是否有 tag | 开发流程 |
| 7 | **运行态遥测核对** | 日志/账本是否支持「系统真的在按声称工作」 | 可靠性 / 产品 |

---

## 3. 开发流程（CMMI + 交付链）

### 3.1 优势：规则正在变成可执行门禁

| 证据 | 说明 |
|---|---|
| **CI 6 job 强阻断** | `backend`（ruff / pip-audit / pytest+coverage / 元数据 / docstring / warm 引用 / graph schema）、`backend-core-only`、`frontend`（tsc / vitest+coverage / build）、`agent-engine`（typecheck / test）、`e2e-smoke`、`weekly-m2-verify`；每个 job 都有 `timeout-minutes`。 |
| **pre-commit 6 钩** | `ruff-check`、`generate-meta-check`、`harness-analyze-check`、`frontend-tsc`、`ci-workflows-parse`、`gitleaks-staged`；全部 `repo: local`，离线可用，与 CI 一一对应。 |
| **AST 反推数字门** | `generate_meta.py --check` 7/7 OK；`generate_agent_docs.py --check` 保证 `AGENTS.md` 与 `CLAUDE.md` 规则块零差异。 |
| **守卫测试** | 17 个守卫文件；本轮 7 个核心守卫 **86 passed**；大文件阈值 800 + 冻结基线、API 层零 SQL/≤150 行/repo import 冻结 30 文件 47 处、async SQLite、测试离线、URL 安全、repo 写守卫、退役端点 410。 |
| **DEV_LOG 纪律** | 只保留最近 25 条（当前 118.5KB，低于 120KB 上限），全量索引 + 归档；每条含时间/类型/关联文件/问题/思路/变更/测试验证/风险。 |
| **独立复核文化** | `reviews/` 77 份；F5 复核结论只用「成立 / 不成立 / 无法判定」；复核报告会主动记录 reviewer 的假引用并「采结论、剔引用」。 |
| **自我纠错** | 本轮前 24 小时，DEV-0527/0528/0529 真实偿还了上一版指出的「巨型文件、异常吞没、测试出网」三项债，并补了守卫；DEV-0526 还自曝了 PRD「受 `generate_meta` 门禁」的失实声称。 |

### 3.2 劣势：流程仍有四个薄弱点

| # | 问题 | 证据 | 影响 |
|---|---|---|---|
| P1 | **CI 未覆盖当前 HEAD** | `origin/main` = `319e79cf`；HEAD `1f15fc5c` 领先 **4 个未推送 commit**（DEV-0527/0528）；最新绿灯 run 停在 `319e79cf` | 「CI 是唯一验收环境」的原则对当前 HEAD 不成立；本地 fresh 检查只能补一部分 |
| P2 | **复核者可靠性不稳** | `reviews/B-P0-SPLIT.md`：首派 reviewer 4 处假引用，重派 1 处假引用；`reviews/B-R0.5-C5B2.md` 也记录 1 处 `golden.py:43` 假引用 | F5 门禁真实存在，但「复核结论」本身需要二次抽检；验证成本被推高 |
| P3 | **CI 曾停摆 97 天** | 2026-12-07 DEV-0522 定位：`working-directory` 写在 `uses:` step 上，backend job **0 秒即红**；此前「4/5 job 全绿」是虚假声称 | 过程保证有历史污点；修复后 run `47765714514` 的 backend job **1020s** 才是真实执行证据 |
| P4 | **发布卫生不足** | 代码 `0.8.12`、PRD `v0.9.0`、引擎 `0.1.0` 三套版本；最新 semver tag 仍是 **v0.8.10**，没有 v0.8.11 / v0.8.12 / v0.9.0 tag；25 个 tag 中还有旧 v1.0.0；31 个 branch 中多条停留在 9 月 | 发布语义不清，回滚/对比基线不可靠；交接成本高 |
| P5 | **前端依赖审计弱** | CI 中 `npm audit --omit=dev --audit-level=high \|\| true` 非阻断；本机镜像 registry 的 audit 端点直接返回 `NOT_IMPLEMENTED` | 后端 pip-audit 是硬阻断且 0 漏洞；前端审计实际上没有形成阻断力 |
| P6 | **文档膨胀** | `docs/` 319 个 md；权威 PRD 不在 `generate_meta` 受管集合内，需人工随批同步；docs-only push 会被 `concurrency.cancel-in-progress` 取消，形成「提交→CI→再提交」的自循环边界 | 「唯一权威」与「319 份文档」并存；读者很难判断哪份是现行契约 |
| P7 | **并发工作树** | 本轮分析期间 45 个 modified/untracked；另一会话在删死组件、收敛 `_now_iso` | 单人仓库也会出现「多 agent 同树编辑」；测试与快照可能被污染，缺少 worktree 隔离纪律 |

### 3.3 CMMI 判定

**Level 2 稳固、Level 3 部分达成。** 正向信号是「度量→纠偏→防复发」的闭环真实存在：上一版指出的债务在 24 小时内被拆分/修复并配了守卫。L3 的门槛缺口仍是两条：**验证者可靠性**（假引用）与**度量/交付覆盖不全**（PRD 逃逸、CI 未覆盖 HEAD、前端审计非阻断）。

---

## 4. 代码质量（SQALE + ISO 25010）

### 4.1 优势：结构门禁与安全边界真实

| 证据 | 说明 |
|---|---|
| **架构数字可复算** | 56 jobs / 19 collectors / 81 routers / 149 services / 150 migrations / 9 gates / 21 MCP tools；`--check` 7/7。 |
| **端点净减** | `@router.*` 从审计期 430 → 422 → **383**（C-5 两批退役）；零消费 strict **80**；410 垫片统一五键响应。 |
| **大文件守卫** | `MAX_LINES=800` + `LARGE_FILE_BASELINE` 冻结 6 个存量文件，只减不增；注入 801 行文件会变红（F5 复核 A2 成立）。 |
| **API 层守卫** | api 零 SQL 直连、路由 ≤150 行、repo import 冻结 30 文件/47 处、豁免清单有效性；`test_api_layer_guard.py` 实跑通过。 |
| **测试与覆盖率** | 后端 395 个测试文件、上一轮干净全量 4,953 passed/5 skipped（本轮 fresh 4,956 passed，与并发编辑重叠）；前端 845 passed/117 files；前端覆盖率 72.43%（高于 57.05% 门）；tsc 0；build 0。 |
| **安全纵深** | 默认 token 三态 + TrustedHost/Origin/Sec-Fetch-Site + 写请求强制 JSON；SSRF 14 形态；TLP 五级；macOS `sandbox-exec`；密钥 0600；gitleaks；pip-audit 0 漏洞。 |
| **AI 单出口（导入层）** | 全仓无 `import openai` / `import anthropic` / `google.generativeai`；`ProviderHealth` 在 `gateway.py` 记账；`summary_mode` 让降级可见。 |
| **真实拆分** | `prompts.py` 1019 行 → `prompts/` 包 8 文件（最大 251）；`maintenance_service.py` 877 行 → 55 行门面 + `maintenance/` 包；提示词文本逐字节不变（F5 B3）。 |

### 4.2 技术债量化（SQALE 风格）

| 债务指标 | 实测（HEAD） | 影响 | 等级 | 备注 |
|---|---|---|---|---|
| 宽泛 `except Exception` | **822**（HEAD）；立即 `pass` **63**（ruff S110）；裸 `except:` **0** | 吞异常 → 静默失败根因 | **高** | 并非 822 处都坏；63 处「立即 pass」和 top 6 文件是优先治理面 |
| 圈复杂度 C901 | **120** 处（最重 34） | 难测难改 | 中高 | 与上一版持平 |
| 未使用变量 F841 | **22** 处 | 潜在逻辑缺陷 | 中 | 与上一版持平 |
| >800 行文件 | **6** 个：maintenance 1599 / hotspot_repo 1578 / gateway 1375 / fetchers 1043 / db 837 / knowledge_repo 817 | 认知负担 + 文档漂移 | 中高 | 已冻结「不增长」；gateway 内 `LLMService` 1184 行，拆分需 owner 裁决 |
| >500 行 service | **19** 个（含 `ai_hub/`、`execution_runner/` 子包） | 职责过载 | 中高 | 上一版记 16，本轮按全量 `wc -l` 校正 |
| 工具函数重复 | `_now_iso` **40** 个文件各定义一次（HEAD） | 复制粘贴债务 | 中 | **在途工作树已迁 33 个，剩 7 个**（未提交），方向正确 |
| 迁移不可回滚 | up **150** / down **1**；`apply_migrations` 非事务（DDL 自动提交，靠幂等重放自愈） | 事故恢复脆弱 | **高** | 与上一版持平 |
| 架构侵蚀 | 29 router 直连 repo；80 service 直连 `get_connection` | repository 边界部分架空 | 中高 | 已入冻结，未下降 |
| job 可观测 | 20,118 行 `job_runs`，`meta_json` 非空仅 **162**（0.8%）；9 failed | 指标不可见 | **高** | 新增证据；K3 的 null 就来自这里 |
| 死代码 | `WikiItemBrowser.tsx` 6KB、`InboxScanner.tsx` 4.5KB 零 import（工作树）；`PersonalAgentWorkbench` 627 行在途删除；HEAD 口径零 import 共 3 个 | 诚实性 / 维护负担 | 中 | 上一版只点名 1 个，本轮扫描出 2 个残留 + 1 个在途删除 |
| 前端数据层分裂 | 3 个生产 `useQuery` vs 46 个手写 `setLoading`；66 处 `any` | 两套心智 | 中 | 0 处 `@ts-ignore` 是亮点 |
| AI 旁路 | `llm_pi_service` 被 `maintenance.py` 与 `workbench_pilot_service.py` 调用 | 成本/健康/出站盲区 | 中高 | 模块 docstring 明示「编排层旁路，不改 ai_hub 内部」；属 owner 已知权衡 |
| 双本体 | `v1_materials` 9,412（9,306 `url` + 106 `intel_item`）、`v1_signals` 9,305、`v1_subjects` 40 | KPI 分母失真 | 中 | **修正**：`v1_materials` 并非零消费者，它被溯源/判定读取；`v1_signals` 才是停写后的只读遗留 |

**债务总量：中等、集中度高、增长率≈0。** 本轮最实质的改善仍是「把不增长变成机械约束」：大文件守卫、API 层守卫、测试离线守卫。尚未偿还的两项高影响债是**宽泛异常吞没**与**迁移零回滚**；本轮新增的第三项是**job 指标不落账**（它直接造成 K3 面板 null）。

### 4.3 代码质量的关键修正（相对上一版）

1. **`execution_runner` 已接线**：`backend/scheduler/jobs/maintenance.py:608/637` 调用 `execution_runner.execute_and_settle`；PRD §3.6「零生产调用者」是旧结论，已不成立。
2. **SK 代号未进用户界面**：`grep '>SK-\|"SK-\|`SK-' frontend/src --include='*.tsx'` 无命中；SK-xx 只出现在代码注释。上一版「SK-xx 代号进界面」不成立。
3. **`v1_materials` 有消费者**：`v1_evidence_repo.py`、`judgment_service.py`、`kernel_kpi_service.py` 都读它；9,306 条 `url` 存量是只读遗留，106 条 `intel_item` 是 K1 溯源活路径。
4. **FTS 投影数字过时**：`hotspots_fts` 当前 **10,769** 行，与 `hotspots` 同量；上一版「8,464」不再成立（`knowledge_chunks` 表当前不存在）。

---

## 5. 产品设计（飞轮 + IA + 诚实状态）

### 5.1 定位与 IA

产品公理：**安全从业者的判断，经本系统后更可信、更快转化为行动、且转化可观测**。当前壳为 **NAV4 四菜单 + V9 左侧栏**（`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置），唯一壳、232px 侧栏、60px topbar、内容 1240px。路由表 unique `path=` **50** 条；`nav4_shell.test.tsx` 锁定 4 个一级入口、`path=` 唯一、二级 chip 3/3/5/3，但**不锁路由总数**（见 §6 的 CR-3）。

### 5.2 三内核实测

| 内核 | 定义 | 本轮实测 | 判定 |
|---|---|---|---|
| **K1 知识转化** | 资讯 → 知识，且可溯源 | 近 7 日 `v1_knowledge` **100** ÷ `hotspots` **1698** = **5.89%**（阈值 ≥1%，快照时点）；溯源率 **100%**（105/105）；`v1_knowledge` 总 **106** | **✅ 达成** |
| **K2 有回执的行动** | 行动 → 执行 → 回执可核 | `v1_runs` **9**（8 succeeded / 1 failed）；7 日 `auto_run_7d=5`、`receipt_rate=1.0`、`queued_over_24h=0`；但 5 条 run **全部在 2026-12-02** | **⚠ 代码闭环，窗口将清零** |
| **K3 可观测学习回路** | 建议 → 采纳 → 反馈回灌 | `v1_knowledge_adoptions` **1**（2026-09-07，case `C12LIVE...`）；`attention_events` **0**；`advice_suppressions` **379 / reverted 0**；K3 面板 `boost_applied` **null / 0** | **❌ 不成立（结构性不可观测）** |

### 5.3 K3 的根因：不是「没人采纳」，而是「采纳了也看不见」

代码路径（HEAD）：

- `backend/scheduler/jobs/maintenance.py::advice_auto_tick_job()` 调用 `_run_advice_tick()`，把 `boost_applied` 写进日志后**返回 `None`**。
- `backend/scheduler/jobs/_runtime.py::instrument_job()` 只在 job 返回 `dict` 时把结果落 `job_runs.meta_json`。
- `backend/services/kernel_kpi_service.py::k3_boost()` 读的正是 `job_runs.meta_json`。

实测：`advice_auto_tick` 共 **105** 行 `job_runs`，全部 `ok`，但 `meta_json` 全空；因此 `kernel_kpis()['k3']` 恒为 `null` / `0`。这不是「样本少」，而是**数据从未落账**。修复只需让 `advice_auto_tick_job()` 返回 `result`，并加一条守卫断言「`boost_applied > 0` 时 KPI 不得为 null」。

### 5.4 K2 的「绿色」是时间窗口的礼物

`v1_runs` 的日期分布：2026-11-14（1）、2026-11-15（3）、2026-12-02（5）。7 日窗口内只剩 12-02 的 5 条；12-03 至 12-07 **没有新增 run**。到 **12-09 前后**，这 5 条会滑出窗口，`auto_run_7d` 将变为 0。D2 裁决的新口径是「每日 ≥1 次真实执行且覆盖 ≥3 个不同案件（观察窗 14 天）」——当前显然不满足。**建议在它自然变红之前主动补执行，而不是等面板变红后再解释。**

### 5.5 AI 运行态：pi 在扛，其他 provider 大面积失败

近 7 天 `llm_usage_log`（ISO 截止 2026-11-30T15:59Z）：

| provider | 失败 | 成功 | 失败率 |
|---|---:|---:|---:|
| agnes | 2,958 | 363 | **89.1%** |
| sensenova | 200 | 94 | **68.0%** |
| openai | 105 | 0 | **100%** |
| qwen | 112 | 0 | **100%** |
| ollama | 141 | 0 | **100%** |
| pi | 92 | 3,607 | **2.5%** |

24 小时窗口方向一致：agnes 408 失败/160 成功，sensenova 83/35，openai/qwen/ollama 全失败，pi 75/311。**产品当前的 AI 能力实际上依赖 `llm_pi_service` 这条旁路**；它绕开 ai_hub 的 ProviderHealth、TLP、egress 记账，因此「AI 单出口」在导入层成立、在运行层不成立。这是 ATAM 里的已知权衡，但需要显式降级与成本可见，不能只留在模块 docstring 里。

### 5.6 告警与诚实状态

- `observability_alerts` **159** 条（54 critical / 105 warn），**0** 条 ack；主要是 `api.error_rate_pct` 与 `api.p95_latency_ms`。
- 其中 `executor.boundary_violation` 1 条是**演练**（`run-x`、临时 workspace），但未被标记为 drill，也未 ack。它会和真实越界混在一起，削弱告警可信度。
- 正面：KPI 面板把分子/分母与口径 notes 一起下发；错误态 `role=alert`、空态显式；`summary_mode` 让简报降级原因可见；深读输出仍是全站标杆（结构化 6 段 + 诚实空态）。

### 5.7 产品设计优势 / 短板

**优势**：

1. **深读体验标杆**：结构化输出 + 原文为空时如实说明，是全站唯一被审计标为 ✅ 的体验基准。
2. **诚实状态**：错误 ≠ 空态、降级声明原因、`ok:true` 必须有结果；KPI 面板带口径说明。
3. **IA 克制**：四菜单 + 对象导航；v0.9.0 C-1/D5 删掉了 `khub`、`heatmap`、`reader`、`secnews/feed` 等无入口页面，保留重定向与深读出口。
4. **真实接线**：无 localStorage mock 顶替；`FeedRadar` 的 mock target 已降级为 `count>0` 并在注释中留痕。

**短板**：

1. **K3 结构性 null**：面板永远显示 `—`，用户无法判断「是没数据还是坏了」。
2. **K2 窗口衰减**：回执率 1.0 会在两天后自然清零，属于「被动绿灯」。
3. **AI provider 可靠性**：agnes/sensenova 大面积失败，pi 旁路缺少成本/健康/出站记账。
4. **告警不闭环**：159 条 0 ack；演练告警未标记。
5. **口径一致性仍有风险**：`kernel_kpi_service` 用 ISO 字符串比较得 1698；裸 SQLite `datetime('now','-7 day')`（空格格式）会算出 1915（同一快照时点）。两者差 217 条，说明「一个概念一个口径」仍需靠服务层收口，不能靠临时 SQL。
6. **发布语义**：版本三套、无 v0.9.0 tag；用户无法从 tag 判断当前交付。

**产品飞轮评分 = 5.3**（K1 ✅ + K2 代码闭环但窗口将清零 + K3 ❌）。

---

## 6. v0.9.0 交付对账

| 批次 | 交付状态 | 关键证据 | 未达成 / 挂账 |
|---|---|---|---|
| **R0 止血** | 代码面达成 | DEV-0499；R0.1/R0.3/R0.4/R0.5/R0.6/R0.7/R0.8；F5 复核 | R0.2 `AGNES_API_KEY` 轮换（owner 侧）；R0.5 人工金标为 AI 替代口径，分域 non-other 80.9%<85%，`threat_intel` 4/10=40% |
| **R1 可信** | 达成 | DEV-0500；B-4 鉴权默认态全量（DEV-0518）；`test_b4_auth_default.py` | — |
| **R2 结构** | 达成（出口部分未达） | DEV-0501~0509/0511；C-5 第一批；KPI 三内核；C-1/D5 | C-5「零消费 ≤60」实测 68>60（strict 80 扣外部 agent 面 12）；需第三批或 owner 裁决 |
| **R3 工程** | 达成 | DEV-0510/0512~0517；CI timeout/concurrency/gitleaks/coverage/agent-engine/e2e；async SQLite 违例 0；Dialog/Confirm；useQuery 竞态；i18n 中文默认 | CR-3「路由 36→≤30」**无法判定**：守卫不锁总数；仓内 unique `path=` 50，与 36 无桥接 |
| **R0.5 量化** | 部分成立 | 200 条金标整体 88.5%；无词/兜底占比 **3.2%（模拟投影）/ 4.5%（现库）**；生产 re-tag 13 行 | 人工金标缺失；分域确率不达标；金标数量守卫只断言 ≥100，未锁 200 |
| **C-5 第二批** | 已执行 | 15 端点 / 6 路由文件；410 垫片 5→12；gate 10→9；`@router.*` 398→383 | `tech_stack` service/repo/表仍为孤儿；410 垫片 `sunset_date=0.9.0` 待摘 |
| **G-V 验证层** | 闭合 | run `47765714514` @ `b18fd40f` 6 job success；backend job 1020s；测试出网=0；数字门覆盖 7/7 | 当前 HEAD 未推送，最新 4 commit 无 CI 证据 |
| **G-T 信任层** | 基本闭合 | 凭据越界、假威胁标签、夹具入库、失败可见性均有修复 | 演练告警未标记；159 条告警 0 ack |
| **G-C 回路层** | 部分闭合 | K1 5.89%、K2 receipt 1.0、KPI 三内核上屏 | K3 结构性 null；K2 窗口将清零；C-5 ≤60 未达 |

**结论**：`V0.9.0_FULLSITE_REMEDIATION_PLAN.md` 的「开发面已收口」对**代码批次**成立；但**产品出口条件**并未全部成立。剩余项分两类：

- **owner 裁决 / 侧执行**：`AGNES_API_KEY` 轮换；C-5 是否开第三批；CR-3 路由计量口径；`tech_stack` 孤儿清理与 410 垫片摘除。
- **开发面仍应继续**：K3 KPI 落账、K2 执行节律、AI provider 可靠性/旁路记账、HEAD 推送并跑 CI。

---

## 7. 优势 / 劣势总表（跨方法交叉，带证据）

### 7.1 优势

| # | 优势 | 证据 | 支撑方法 |
|---|---|---|---|
| A1 | **可执行门禁真实且在增强** | CI 6 job + pre-commit 6 钩 + AST 7/7 + 17 个守卫文件；大文件 800 行守卫；86 守卫 passed | CMMI / ATAM |
| A2 | **自我纠错诚实文化** | 主动回改「CI 4/5 全绿」失实；记录 reviewer 假引用；DEV-0526 自曝 PRD 门禁失实 | CMMI |
| A3 | **对批评的真实响应** | 24h 内拆分 prompts/maintenance、修异常吞没、测试离线化；在途又收敛 `_now_iso` | CMMI / SQALE |
| A4 | **安全纵深防御** | token 三态、TrustedHost/Origin、SSRF 14 形态、TLP、sandbox、0600、gitleaks、pip-audit 0 漏洞 | ISO 25010 / ATAM |
| A5 | **测试真实且离线** | 后端 395 文件/上一轮 4,953 passed（本轮 fresh 4,956）；前端 845/117；DNS fail-closed；e2e 临时数据根 | ISO 25010 |
| A6 | **前端工程纪律** | tsc 0、build 0、覆盖率 72.43% > 57.05% 门、0 `@ts-ignore`、色值 token 化 | ISO 25010 |
| A7 | **深读体验标杆** | 结构化 6 段 + 诚实空态；全站唯一 ✅ 体验基准 | 产品飞轮 |
| A8 | **K1 知识主线在动** | 5.89% ≥1%；溯源率 100%；`v1_knowledge` 106；105 条有 `source_intel_id` | 产品飞轮 |
| A9 | **K2 代码闭环** | 8 succeeded/1 failed；receipt_rate 1.0；queued 0；`execution_runner` 已接线 | 产品飞轮 |
| A10 | **AI 单出口在导入层成立** | 无 provider SDK 直连；ProviderHealth 记账；`summary_mode` 降级可见 | ATAM / ISO 25010 |
| A11 | **端点治理有净减** | 430→383；零消费 80；410 垫片统一语义 | CMMI / SQALE |

### 7.2 劣势（按影响排序）

| # | 劣势 | 证据 | 影响 | 支撑方法 |
|---|---|---|---|---|
| D1 | **K3 结构性不可观测** | `advice_auto_tick_job` 返回 `None`；105 条 `job_runs` meta 全空；面板 K3 null；adoption 仅 1（2026-09-07）；attention 0 | 产品闭环差最后一环，且当前无法自证 | 产品 / SQALE |
| D2 | **K2 窗口将清零** | 5 条 run 全在 12-02；12-03~12-07 无新增；12-09 前后 `auto_run_7d` 归零 | 「已闭环」是时间窗口假象 | 产品 / CMMI |
| D3 | **AI provider 大面积失败** | agnes 89.1% 失败；sensenova 68.0%；openai/qwen/ollama 100%；pi 承担 3,607 成功 | 可靠性/成本/出站盲区 | ATAM / ISO 25010 |
| D4 | **宽泛异常 + job 指标不落账** | `except Exception` 822；立即 pass 63；`job_runs` meta 0.8%；9 failed | 静默失败根因仍在 | SQALE / ISO 25010 |
| D5 | **迁移零回滚** | up 150 / down 1；`apply_migrations` 非事务 | 数据事故恢复脆弱 | SQALE / ATAM |
| D6 | **大文件/厚 service 残留** | 6 个 >800 行（已冻结）；19 个 >500 行 service；gateway 1375 | 可维护性 | SQALE |
| D7 | **前端数据层两套心智** | 3 个生产 `useQuery` vs 46 个手写 loading；66 处 `any`；覆盖率门 57% 偏低 | 长期维护成本 | ISO 25010 |
| D8 | **死代码与内部语言** | HEAD 3 个零 import 组件（工作树 2 个）；`PersonalAgentWorkbench` 在途删除；12 TODO / 65 print | 诚实性/维护负担 | SQALE / 产品 |
| D9 | **版本/发布漂移** | 0.8.12 / v0.9.0 / 0.1.0；发布线最新 tag v0.8.10（另有旧 v1.0.0）；25 tags；31 branches | 发布与回滚语义不清 | CMMI |
| D10 | **CI 未覆盖 HEAD** | 4 个未推送 commit；绿灯停在 `319e79cf` | 「CI 是唯一验收环境」不成立 | CMMI |
| D11 | **复核者可靠性** | 首派 4 处假引用、重派 1 处；B-R0.5-C5B2 1 处假引用 | 验证可信度打折 | CMMI |
| D12 | **告警不闭环** | 159 条 / 0 ack；演练 boundary 告警未标记 | 运维可信度 | 产品 / ISO 25010 |
| D13 | **路由总数口径未桥接** | unique `path=` 50；守卫不锁总数；CR-3 36→≤30 无法判定 | 表面积治理无法验收 | CMMI |
| D14 | **文档/工作树并发** | 319 md；45 个在途改动；多 agent 同树编辑 | 交接与复现成本 | CMMI |

---

## 8. 综合评分

| 方法 | 得分 | 说明 |
|---|---|---|
| ISO/IEC 25010（系统质量） | **6.4** | 功能 6 / 性能 6.5 / 兼容 6 / 可用 6.5 / 可靠 6 / 安全 7.5 / 可维护 6.5 / 可移植 6 |
| CMMI（过程成熟度） | **6.5**（L2 稳固 / L3 部分） | 纠偏能力被实证；验证者可靠性与 HEAD 未覆盖拖后 |
| ATAM（架构权衡） | **7.0** | 安全边界成熟；AI 旁路与 provider 失败是已知风险点 |
| SQALE（技术债） | **6.5** | 存量债中等、增长≈0；异常与迁移两项高债未还 |
| 产品飞轮 | **5.3** | K1 ✅；K2 窗口将清零；K3 结构性 null |
| **综合（五项等权）** | **6.3 / 10** | (6.4+6.5+7.0+6.5+5.3)/5 ≈ 6.34 |

**解读**：6.3 不是「工程退步」，而是**产品侧证据收紧**的结果。工程侧（ISO/ATAM/SQALE）约 6.6–7.0，产品侧 5.3。它准确描述了当前状态：**多数能力真实、少数关键回路空转、且系统具备持续自我修复能力**。后者比分数更重要。

---

## 9. 排序改进路线（按「影响 × 可复算验收」排序）

| 优先级 | 动作 | 对应劣势 | 可数验收 |
|---|---|---|---|
| **P0** | **修 K3 落账**：`advice_auto_tick_job()` 返回 `_run_advice_tick()` 的 `result`；加守卫断言「`boost_applied>0` ⇒ KPI 非 null」 | D1 | 下一次 tick 后 `job_runs.meta_json` 含 `boost_applied`；`kernel_kpis()['k3']['latest_boost_applied']` 非 null；新增 1 条守卫测试 |
| **P0** | **K2 执行节律**：在 12-09 窗口清零前补真实 run；建立「每日 ≥1 次、14 日 ≥3 案件」的自动检查 | D2 | 连续 7 日 `auto_run_7d ≥1`；14 日覆盖 ≥3 个 `case_id`；窗口不再归零 |
| **P0** | **AI provider 可靠性**：修 agnes/sensenova 或显式降级；把 pi 调用计入 ProviderHealth/成本/出站审计 | D3 | agnes/sensenova 失败率 <20%，或 UI 显式「降级到 pi」；pi 调用有 cost/health 记录 |
| **P0** | **推送并跑 CI**：把 4 个未推送 commit 推到 `origin/main`，确认 6 job 全绿 | D10 | `origin/main == HEAD`；最新 run 6 job success |
| **P1** | **系统性收窄异常**：先治理 63 处立即 pass + top 6 文件；补「`ok:true` ⇒ 有结果」守卫 | D4 | 立即 pass 0；top 6 文件异常数下降 ≥50%；新守卫可失败 |
| **P1** | **迁移可回滚**：为最近迁移补 down；`apply_migrations` 包事务或显式补偿 | D5 | `*_down.sql` 覆盖最近 10 个迁移；up→down→up 回归 0 fail |
| **P1** | **job 指标覆盖**：关键 job 返回 dict；`meta_json` 覆盖率 >50% | D4 | `job_runs` meta 非空比例 ≥50%；KPI 相关 job 100% 有 meta |
| **P1** | **清死代码**：删 `WikiItemBrowser` / `InboxScanner`；确认 `PersonalAgentWorkbench` 删除提交 | D8 | 零 import 生产组件 = 0 |
| **P1** | **前端覆盖率门从 57% 提到 65%**；先迁高频手写三态到 `useQuery` | D7 | 门槛 65%；手写 loading 组件数下降 ≥20 |
| **P2** | **发布卫生**：打 v0.9.0 tag；对齐 `version.py` / `package.json` / PRD / 引擎版本；归档过期 docs | D9 / D14 | 三处版本一致；tag 存在；活跃 docs <100 |
| **P2** | **告警闭环**：critical 24h 内 ack；演练告警打标 | D12 | critical ack 率 100%；drill 告警有 `drill` 标记 |
| **P2** | **路由总数守卫**：owner 先定口径（一级入口 4 / unique path 50 / 去 redirect 可达页），再写进 `nav4_shell.test.tsx` | D13 | 守卫锁总数；CR-3 可判定 |
| **P2** | **收尾 C-5**：`tech_stack` 孤儿 service/repo/表清理；410 垫片按 `sunset_date=0.9.0` 摘除 | D9 / 计划挂账 | 孤儿表/服务 = 0；垫片清单 = 0 或明确续期 |
| **P2** | **完成 `_now_iso` 收敛**：在途 33/40 已迁，剩 7 个收口 | 重复债 | HEAD `_now_iso` 定义 = 0；`utils/time.py` 单源 |

> **排序原则**：先闭产品回路（P0），再还高影响技术债（P0/P1），最后做可维护性利息（P2）。本轮的教训是「**单点修复有效，但不等于根因消除**」——异常吞没修了 2 处，822 处存量仍在；K3 面板做了，但数据没落账。

---

## 10. 方法局限与未验证项（诚实披露）

- **后端全量测试**：本轮 fresh run **4,956 passed / 5 skipped / 945.06s / exit 0**，但与工作树并发编辑重叠，作趋势参考；正式基线采用上一轮干净全量 **4,953 passed / 5 skipped / 741.50s**（`reviews/B-P0-SPLIT.md`）。CI 在 `b18fd40f` 的记录为 **4,943 passed / 5 skipped**。
- **后端覆盖率**：本轮未重跑 `pytest --cov`；引用 CI 门 `--cov-fail-under=88` 与 CI 注释中的实测约 **89%**。本机 `.coverage` 文件停留在 12-06，且引用已删除的 `backend/api/image.py`，不能作为 fresh 证据。
- **未验证**：真实高并发下 `SQLITE_BUSY` 出现率（未压测）；远端 CI 长期稳定性（只看单次成功 run）；WARM/COLD 生效路径与恢复演练；非 macOS 沙箱降级路径。
- **口径依赖**：K1/K2/K3 采用 `kernel_kpi_service` 的服务层口径；裸 SQLite `datetime('now','-7 day')` 与 ISO 列比较会多算 217 条（1915 vs 1698，快照时点），本版未用裸 SQL 作为 KPI 判据。
- **活库漂移**：`hotspot.db` 在分析期间持续写入，同一截止时点复跑也可能出现 1 行级差异（K1 分母 1697→1698、agnes 失败 2957→2958）；本版已按复核值回改，并保留「快照时点」标注。
- **独立复核**：本轮已派无上下文只读 reviewer 复核 8 项关键断言：7 项成立、1 项不成立（异常计数原为 821/58/1，复核为 822/63/0，已回改）；无「无法判定」项。
- **工作树状态**：HEAD 为 `1f15fc5c`；工作树有 DEV-0529、`_now_iso` 收敛、`PersonalAgentWorkbench` 删除等 **45** 个在途改动；本版不把在途改动计入已提交结论。
- **主观边界**：ISO 25010 / CMMI / ATAM / SQALE / 飞轮的评分是基于证据的专家判断；证据给到文件/行号或可复跑命令，但分数本身不可被命令复算。
- **引用纪律**：引用既有审计/复核仅采信其事实基线（数字、行号、命令），不采信其结论；关键断言均经本机只读复跑。

---

## 附录：一句话结论

> hotspot 已经证明它能**诚实指出自己的病**，也能**真的吃药**：24 小时内拆分巨型文件、修异常吞没、测试离线化，本轮又看到 `_now_iso` 收敛与死组件删除在途。它尚未证明的是**能否让飞轮真正转起来**——K3 的面板是 null，K2 的绿灯两天后会熄灭，AI 链靠 `pi` 旁路在扛。**下一步不是再加机制，而是把这三条回路接通，并让当前 HEAD 真正过一遍 CI。**
