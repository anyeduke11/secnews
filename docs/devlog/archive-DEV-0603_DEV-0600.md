# DEV_LOG 归档：DEV-0603 ~ DEV-0600

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 09:54 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0603] 2026-12-26 · v0.11.0 对外口径校准（K1 0.12%→实测 0.23%）+ 定价素材刷新 + 剃刀化方案与决策卡

- **时间**: 2026-12-26
- **类型**: 对外文档口径校准（文档）+ 定价素材刷新（文档）+ 剃刀化方案（文档级，不含代码删除）
- **关联模块**: `docs:v0.11.0-prd`, `docs:v0.11.0-design`, `docs:v0.11.0-demo`, `docs:v0.11.0-pricing`, `docs:v0.11.0-razor`, `readme`, `live-db:hotspot`
- **关联文件**: `docs/v0.11.0/V0.11.0_PRD.md`（draft.7）、`docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`、`docs/v0.11.0/v0.11.0-frontend-demo.html`、`docs/v0.11.0/RELEASE_NOTES_v0.11.0.md`、`docs/v0.11.0/PRICING_PAGE_DRAFT.html`、`docs/v0.11.0/FR18_SPLIT_REVIEW.md`、`docs/v0.11.0/RAZOR_2026-12-26.md`（新）、`README.md`
- **问题描述**: ① 对外文档仍以 12-02/12-10 旧快照作为当前判定——PRD 摘要写「K1 已达标 7.53%」，与 2026-12-26 活库实测 0.23% 相反；RELEASE_NOTES 写 MCP「16/21」而 D-05=① 后默认已 21/21；② 定价素材（FR-18）声明段仍含 D-02 已撤销的「降级模式产品化」提法，且「脱敏/TLP 可在设置页审计查询」的覆盖范围未写清（实测脱敏只覆盖 pi 出站，三云直连不经网关）；③ 剃刀化缺按 2026-12-26 现状重做的复杂度盘点与 owner 决策卡。
- **实现思路**:
  - **不编造数字**：全部换为 `backend/hotspot.db` 只读（`mode=ro`）实测，每条写清实测时刻 + 口径 + 分子/分母 + 复跑命令；旧快照保留但逐条标注「旧快照，已被 2026-12-26 实测取代」。
  - **定价素材按代码事实核对**：锁表逐条对 `license/gate.py::_LOCKED_PREFIXES`（9 前缀 + alerts 仅 POST）；试用天数对 `TRIAL_DAYS=14`；MCP 对 `MCP_TOOLS` 21 条 + 默认 gate 下 OpenAPI 21/21；onboarding 5 步对 `ONBOARDING_STEPS`；「双签 run」对 `run_ledger_service` 保留；「语义搜索」无 embedding 实现 → 改「全文检索（FTS5）」；「趋势」端点早已退役 → 改「日报周报」；类目分布实测 tech 占多 → 「安全 / AI / 科技为主」。
  - **剃刀只出方案**：零消费审计 strict 74 条，核出 8 条常量基址假阳性 + 1 条中段动态假阳性 + 9 条非前端消费（MCP 7 / builtin_fetch 2）→ 真零消费 56 条；装饰表旧结论更正（`advice_suppressions`/`v1_materials`/`v1_evidence_receipts` 是活表，`v1_signals`/`v1_subjects` 停写 24 天+）。
- **核心变更**:
  - PRD 升 draft.7：§0 摘要四条、§1.1 架构与测试基线（5,441 passed / 132 files 946 passed / 346 paths 395 ops）、§1.2 三内核表、§1.5 标注历史快照、§1.6 MCP 21/21、§1.7 G1-G5 校准、§7 唯一表全表重写（每行带 SQL 口径与复跑命令）、FR-18 问题陈述标注「16/21 为 2026-12-13 时点」。
  - 设计方案：新增 §1.0 事实底座（2026-12-26 实测 7 行）+ 「知链已达标」结论推翻；§9 按 D-02/D18 重写「AI 故障显式可见」，删「降级模式产品化」措辞。
  - 演示原型：KPI 卡/漏斗/今日三件事/死账队列/告警/产出目录/onboarding 通道检测全部换实测值，按钮触发的状态翻转标注「模拟」；内嵌 JS 过 `node --check`。
  - RELEASE_NOTES：诚实注记改 D-02/D18 口径 + pi 98.82% / agnes 61.77% 实测 + MCP 21/21；新增 KPI 实测表与复跑命令。
  - README：MCP「16 read」→ 实测「14 read」；FAQ 的 `/api/agents/run` → `/api/agent-engine/*`（旧面 410）。
  - 定价页：诚实声明三条按实况重写（pi 网关边界写清）；免费卡补「Copilot 起草与提案创建属付费面」；删「升级内含」等未裁决承诺；`mailto:` 改仓库已公开的 owner 邮箱；补 14 道门禁与 FTS5 措辞。
  - FR18_SPLIT_REVIEW：§1 表按 2026-12-26 复跑重建 + 服务层兜底说明；§3 registry 实测 21 行、默认 gate 21/21；§6 N1 改「已由 D-05=① 解决，仅剩 owner 关单」；§5 送审清单刷新。
  - 新增 `RAZOR_2026-12-26.md`：复杂度现况 12 行、零消费口径修正、逐部件去留表 11 组、4 张决策卡、R1 剃刀批次可数验收与「不要」。
- **测试验证**（本轮实跑）:
  - `python3 scripts/generate_meta.py --check` → OK（58/19/85/158/79/169/21）
  - `python3 scripts/generate_agent_docs.py --check`、`scripts/check_prose_numbers.py --check`、`scripts/harness_analyze.py --check` → 均 OK（exit 0）
  - `.venv/bin/python3 -m pytest backend/tests/test_zero_consumption_guard.py backend/tests/test_mcp_default_exposure.py backend/tests/test_fr18_mcp_tools.py backend/tests/test_fr16_license.py -q` → **45 passed**
  - MCP 默认可解析复跑：`openapi paths=346 ops=395`，`resolvable 21/21 (read=14 write=7)`
  - 活库只读：MCP registry **21 行全 enabled=1**；K1 **2/874=0.23%**（ingested 对照 2/1,234=0.16%）；溯源 **109/109**；生产 run **3**；adoption **1** 真实 + attention **2**；critical 未 ack **0/205**
  - 零消费审计：strict **74/395**（12-22 为 80/398）；修正后真零消费 **56**
  - 定价页 HTML 结构校验（`html.parser` 栈匹配）0 错误；敏感措辞（`OWNER@example.invalid` / `降级模式` / `升级内含` / `语义搜索` / `咨询时薪`）全部 0 命中
- **潜在风险**:
  - ① 活库数字随采集增长（hotspots 7 日 +1,218/日增量），文档内所有数字均带实测时刻，复跑须同时刻口径对比；
  - ② 零消费审计的两类误差（常量基址、中段动态参数）尚未修工具，已在 RAZOR §1.1 登记并列入 R1；
  - ③ 剃刀化未删任何代码（owner 未授权）；4 张决策卡等 owner 裁决后才可执行 R1；
  - ④ 定价页 `mailto:` 使用 SECURITY.md 已公开的 GitHub 隐私邮箱，仍待 owner 在送审清单确认是否同意对外使用；
  - ⑤ 未 push、未打 tag；观察记录/审计账本/reviewer 文件均未改动（只读引用）。
## [DEV-0602] 2026-12-26 · v0.11.0 观察窗 t0_new 落盘 + 活库首个生产 run 闭环 + FR-9 存量清零与归因更正

- **时间**: 2026-12-26
- **类型**: 观察窗起点重设（文档）+ 活库真实业务动作（执行）+ 存量告警处置与归因更正（审计）
- **关联模块**: `reviews:observation`, `docs:v0.11.0-progress`, `audit:fr9-triage`, `audit:suppression`, `scripts:observation-snapshot`, `live-db:hotspot`
- **关联文件**: `reviews/v0.11.0-observation/t0-new-2026-12-26.md`（新）、`scripts/audit_observation_snapshot.py`（新）、`docs/audit/FR9_CRITICAL_TRIAGE_2026-12-26.md`（新）、`docs/audit/SUPPRESSION_ATTRIBUTION_2026-12-26.md`（新）、`docs/v0.11.0/PROGRESS.md`（+1 行）、`.gitignore`（+3 行）
- **问题描述**: ① 原 `t0=2026-12-13` 的 14×24h 观察窗在数学上凑不满「≥10 个自然日有 human 动作」（实测窗内 human 动作日 0 天），按 PRD D-03/D-07 需记新起点并重开窗；② `observability_alerts` 有 136 条 critical 未 ack，既有处置文档 `FR9_CRITICAL_TRIAGE_2026-12-22.md` 把 `api.error_rate_pct` 判为「巡检噪声」但缺实测支撑；③ `advice_suppressions` 382 条全为 `no_relevant_profile`，需归因；④ P0 要活库走通首条完整生产 run 三件套。
- **实现思路**:
  - **t0_new 落盘**：按 +0800 自然日计循环日、按 UTC 24h 倍数算窗长，记 `t0_new=2026-12-26T00:00:00+08:00`（= `2026-12-25T16:00:00Z`）、窗止 `2027-01-09T00:00:00+08:00`（= `2027-01-08T16:00:00Z`）；给出 8 个每日必录字段的取数 SQL 与判据；配套只读快照脚本连接串固定 `file:<db>?mode=ro`，各表时间列显式映射（`hotspots.published_at` / `observability_alerts.fired_at` / `v1_knowledge_adoptions.adopted_at`）避免 `last_7d` 静默为 None。
  - **生产 run**：先快照活库（`data/snapshots/`，已 gitignore），再经产品自带审批流六步 `/api/v1/advice/{id}/flow/advance` 做真实业务动作。前两条建议的 AI 起草计划分别撞上两个产品缺陷（见「潜在风险」），改用产品 D3 裁决③ 明确保留的人工手写计划路径（`POST /api/v1/runs/{id}/plan`，`source=manual`）完成，命令限 `python3 -c` 且给 `writable_paths=["out"]` 让 workspace 目录被预建。
  - **FR-9 处置**：逐条用 `api_metrics_hourly` 按告警自身 `window_minutes` 重算归因，不套用旧文档结论；写逐条账本后 ack（`acked_by='fr9-triage-2026-12-26'`，`detail.triage` 写类别+证据），不删行，ack 前导出 136 行全字段快照。
  - **suppression 归因**：按「同一情报是否被重复抑制」切分存量，边界落在 `2026-12-02T09:48`，与 `active_suppression()` 回读口合入 commit `37786415` 的时序对照。
- **核心变更**:
  - 新增 `reviews/v0.11.0-observation/t0-new-2026-12-26.md`：t0_new 与窗界、8 字段表、Day-1 开工/收尾双快照、三件套复合验收表、审计落点澄清、4 条候选改进。
  - 新增 `scripts/audit_observation_snapshot.py`：只读快照（12 张表规模 + K1 D-04 主口径 + 生产 run 三件套 + 告警存量/新增分列 + 供给 job meta + 画像/adoption），支持 `--json-out/--md-out`。
  - 新增 `docs/audit/FR9_CRITICAL_TRIAGE_2026-12-26.md`：136 条逐条账本 + 对 12-22 版「巡检噪声」结论的实测证伪 + 真实根因链（工具回合 provider 白名单 ∩ 路由闸放行集 = 空集）。
  - 新增 `docs/audit/SUPPRESSION_ATTRIBUTION_2026-12-26.md`：382 条分两时期归因、当前 0 条阻断的只读复算、恢复实例、4 条可执行建议。
  - `docs/v0.11.0/PROGRESS.md` 在 B6 段补 1 行 t0_new 决策记录（不改 PRD 条款原文）；`.gitignore` 增 `data/snapshots/`。
- **测试验证**（本轮实跑，活库只读复算）:
  - `python scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）
  - `python scripts/generate_agent_docs.py --check`、`scripts/check_prose_numbers.py --check` → 均 OK
  - `py_compile` + `ruff check scripts/audit_observation_snapshot.py` → OK / All checks passed
  - critical 未 ack：**136 → 0**（快照 `data/fr9-triage/critical-unacked-snapshot-2026-12-26T044558Z.json`，136 行 / 60 KB；ack 前后逐 id 比对无漂移）
  - `advice_drafts` 近 7 日：**0 → 9**（03:21Z `advice_auto_tick`，`provider=pi`）
  - `v1_runs` 生产口径：**0 → 3**；三件套齐全 **1/3**（`run_6EIOIPMJBWV4QDLWGYFMAHJQDQ`：`trigger_source=user`、`inputs_json` 124 字节、`budget 8192/300`、`receipt_hash` 与 `content_hash` 同为 `49b9572…`、产物 1847 字节）
  - `v1_knowledge_adoptions` 真实用户：**0 → 1**（`decided_by=web`）；`attention_events`：**0 → 2**（真实浏览器读 `/knowledge/deep-read/<id>` 产生 view+scroll）
  - `advice_suppressions`：382 条，当前仍阻断 **0** 条（`active_suppression()` 逐条复评 52 条历史情报）
- **潜在风险**:
  - ① 三次生产 run 里 2 次失败，暴露 3 个产品缺陷（本轮不改业务逻辑，只在文档登记）：**计划生成器提示词引导白名单外命令**（`generator.py:40` 写「用 cat/ls/python」，执行体白名单只有 `pi/python/python3/node/npx`）；**`writable_paths=[]` 时 workspace 目录不创建**（`ensure_writable_dirs` 只建声明目录，执行时 cwd 不存在）；**run 失败后 action 卡在 `running` 无 retry 路径**（`_ACTION_ALLOWED_ACTIONS["failed"]` 的 `retry`/`revise` 无实现无 API）。
  - ② 网关工具回合 503 未修复：`/api/agent-engine/v1/chat/completions` 7 日 754 请求全失败，根因是「工具回合 provider 白名单 ∩ 路由闸放行集 = 空集」，修复会动 `_try_order`/`_resolve_provider` 红线，需 owner 裁决。
  - ③ 既有 `FR9_CRITICAL_TRIAGE_2026-12-22.md` 的「巡检噪声」结论已被证伪，本轮未改旧文档（避免动历史审计记录），新账本内已注明取代关系；建议后续在旧文档顶部加更正指针。
  - ④ 本轮 ack 的是观察窗**起点之前**的存量；窗内新增 critical 需按新文档逐日单独统计，不得与存量混算。
  - ⑤ 未打 `v0.11.0` tag、未 push；活库已真实写入（3 条 run、1 条 adoption、2 条 attention、136 条 ack），回滚依据为 `data/snapshots/hotspot-2026-12-26-pre-flow.db` 与两份 triage 快照。
## [DEV-0601] 2026-12-26 · 仓库健康治理剩余增强项开发需求说明书（独立复核 R2 成立）

- **时间**: 2026-12-26
- **类型**: 工程需求分析与开发需求说明书（仅文档，未改业务代码）
- **关联模块**: `docs:healthfix-enhancements`, `tests:guards`, `repo:large-files`
- **关联文件**: `docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md`（新）、`reviews/B-healthfix-enhancements-2026-12-26.md`（新）、`backend/tests/test_temp_db_fixture_hygiene.py`、`backend/tests/test_credential_egress_guard.py`、`backend/tests/test_proxy_builtin_fallback.py`、`backend/tests/test_large_file_guard.py`、`backend/repository/{hotspot_repo,db,knowledge_repo}.py`、`backend/collectors/fetchers.py`
- **问题描述**: DEV-0600 后仍有 4 类系统性治理缺口：`temp_db`、凭据出站和代理回退守卫可被常见写法绕过；拆分后的旧模块 `re-export` 不等于 monkeypatch 兼容；4 个巨型文件共 4023 行仍在例外名单；当前工作树混有多个并行批次，验证基线不可复现。owner 要求系统分析“需补充考虑和增强”部分，并输出符合当前仓库的开发需求说明书。
- **实现思路**: 以当前源码 AST、行数、守卫测试、既有复核记录和根 `AGENTS.md` core 门禁为事实源，将问题分为 ER-01～ER-07：三个静态守卫加固、兼容/patch 契约、四个巨型文件逐批拆分、工作树隔离和私有参数外部知会。每项写明范围、功能需求、可数验收、依赖、风险与不做项；明确区分本轮实测、历史实测和静态分析，并提供 4 张 owner 决策卡与完整 core 验证命令。
- **核心变更**:
  - 新增 `docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md`：7 项需求、实施顺序、测试门禁、4 张决策卡、文档义务与完成定义。
  - 新增独立复核报告 `reviews/B-healthfix-enhancements-2026-12-26.md`：R1 发现 4 个阻断（ER-01 旧连接访问漏检、ER-02/03 强制形状与验收不对齐、ER-04 core 门禁遗漏、优先级矛盾）；修订后 R2 为 **0 阻断 / 总判成立**。
  - 未修改产品代码、测试代码、产品 PRD 或门禁配置；说明书本身仅排期与验收契约，实施仍待 owner 批准。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_credential_egress_guard.py backend/tests/test_temp_db_fixture_hygiene.py backend/tests/test_proxy_builtin_fallback.py backend/tests/test_large_file_guard.py -q --tb=short` → **65 passed in 3.01s**
  - `python scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）
  - `python scripts/generate_agent_docs.py --check`、`scripts/check_prose_numbers.py --check`、`git diff --check` → 全通过
  - 复核者 R2 独立复跑：65 passed in 2.75s；当前 14 处 `httpx` 调用、22/22 maintenance 导出、19 个缺失旧名 0 引用、4 个文件行数/余量均与文档一致
  - 本轮未重跑约 8～9 分钟的全量后端套件；文档明确标注 `5430 passed / 5 skipped` 为 DEV-0600 历史实测，不冒充本轮结果
- **潜在风险**: ① 说明书待 owner 在基线选择、旧名兼容、分析深度和拆分节奏上拍板，尚未进入实现；② 当前工作树持续受并行会话改动，正式开工必须先固定 commit 或补丁基线；③ 4 个巨型文件仍原样保留，文档交付不代表行数债已偿还；④ 独立只读复核已做：R1 4 阻断已全部闭合，R2 总判成立（`reviews/B-healthfix-enhancements-2026-12-26.md`）。
## [DEV-0600] 2026-12-25 · 修复 10 个 temp_db 缓存连接隐患 + 真正拆分 gateway.py / maintenance.py

- **时间**: 2026-12-25
- **类型**: 测试隔离修复 + 巨型文件拆分（守卫基线清零两处）+ 静态守卫补齐
- **关联模块**: `tests:temp_db`, `ai_hub:gateway-split`, `jobs:maintenance-split`, `tests:large-file-guard`
- **关联文件**: `backend/tests/test_*.py`（10 个 fixture 文件）、`backend/tests/test_temp_db_fixture_hygiene.py`（新）、`backend/services/ai_hub/gateway.py`、`gateway_calls.py`（新）、`gateway_stream.py`（新）、`gateway_support.py`（新）、`backend/scheduler/jobs/maintenance.py`、`housekeeping.py`（新）、`observability.py`（新）、`backend/scheduler/jobs/__init__.py`、`backend/tests/test_large_file_guard.py`、`backend/tests/test_repo_write_guard.py`、`backend/tests/test_proxy_builtin_fallback.py`、`backend/tests/test_llm_rate_limit.py`、`backend/tests/test_ai_hub_chat_stream.py`、`backend/tests/test_credential_egress_guard.py`
- **问题描述**: ① DEV-0598 粗扫的「11 个 temp_db 副本」实为 8 个同名 `temp_db` + `test_import::isolated_import` + `test_db::temp_db`：切 `config.db_path` 前未关闭 thread-local 缓存连接，顺序跑全量时可能读写到上一个库；② `gateway.py` 1370 行 / `maintenance.py` 1598 行仍贴着守卫上限，任何新增都会撞门禁；③ `LLMService._call_pi_print` 已删 `provider_name` 私有参数，需确认仓库内调用面。
- **实现思路**:
  - **temp_db 全量收口**：按 AST 精确扫描找出 10 个「patch `config.db_path` 但 `init_db()`/`yield` 前无 `close_db()`」的 fixture（上一轮三处误报已排除），逐处补 `db.close_db()`；新增纯 AST 守卫 `test_temp_db_fixture_hygiene.py`：只认 `@pytest.fixture`、解析模块级/函数内 `import` 别名、只把函数顶层实际执行的 `db.close_db()` 计为已关闭，并内嵌嵌套函数/错误对象/别名 patch 三个反例与一个正例自测。
  - **gateway 按职责拆 3 文件**：纯 helper 移至 `gateway_support.py`（152 行）；流式 5 方法移至 `gateway_stream.py`（301 行）；provider 非流式调用 7 方法移至 `gateway_calls.py`（341 行）；`gateway.py` 仅保留配置/路由/score/summarize/extract/generate/chat/模型解析（644 行），通过 mixin 继承并 re-export 旧 helper 与 `httpx`，`_try_order` 与路由调用链一字未动。
  - **maintenance 按职责拆 2 文件**：清理/遥测/衰减/统计移入 `housekeeping.py`（585 行）；观测表 TTL/聚合/阈值/ack SLA 移入 `observability.py`（444 行）；`maintenance.py` 保留趋势/推手/计划执行（623 行）并重新导出全部旧入口，`jobs/__init__.py` 的公开契约不变。
  - **测试缝同步**：`test_llm_rate_limit.py` / `test_ai_hub_chat_stream.py` 的 `check_credential_egress` patch 目标按实际执行模块改为 `gateway_calls` / `gateway_stream`；`test_credential_egress_guard.py` 的已知凭据函数清单改认 `gateway_calls.py`；`test_proxy_builtin_fallback.py` 改为自动扫描 `ai_hub/**/*.py`，防新网关文件漏出 proxy 守卫；`test_repo_write_guard.py` 仅把宿主路径同步到新 job 模块，未扩张豁免表。
  - **守卫基线归零**：`gateway.py` 与 `maintenance.py` 均 <800 行，从 `LARGE_FILE_BASELINE` 删除两条登记；其余巨型文件未动。
- **核心变更**:
  - 10 个 test fixture 补 `db.close_db()`，新增 `test_temp_db_fixture_hygiene.py`。
  - 新增 `gateway_support.py` / `gateway_stream.py` / `gateway_calls.py`，`LLMService` 改为 `(StreamMixin, ProviderCallMixin)`；原 helper/`httpx` 继续从 `gateway` 可导入。
  - 新增 `housekeeping.py` / `observability.py`，`maintenance.py` re-export 22 个旧名；`_fire_alert` 等既有调用面保留。
  - `test_llm_rate_limit.py`、`test_ai_hub_chat_stream.py`、`test_credential_egress_guard.py`、`test_proxy_builtin_fallback.py`、`test_repo_write_guard.py` 随拆分同步 patch 目标/扫描范围。
- **测试验证**（本轮实跑）:
  - 全量后端（复核阻断项修复后的最终态）：`.venv/bin/python -m pytest backend/tests/ --tb=short -q` → **5430 passed, 5 skipped / 498.95s**
  - temp_db 10 文件 + 新守卫：**97 passed, 4 skipped**
  - gateway 相关（chat_stream + rate_limit + egress_guard + observability + tool_preservation）：**109 passed**
  - 全仓 `-k "ai_hub or gateway or pi_transport or tlp_profile or outbound or llm_"`：**434 passed, 5001 deselected**
  - maintenance 影响面：`rg -l "jobs\.maintenance|jobs\.housekeeping|jobs\.observability|maintenance\." backend/tests -g '*.py' | xargs pytest -q` → **135 passed**（15 文件）；独立复核扩大样本另得 164 passed
  - 守卫与拆分相关 4 文件（temp_db 守卫 + proxy fallback + credential egress + large_file）：**65 passed**（复核阻断项修复后终态）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed；`git diff --check` 通过
  - `generate_meta --check` OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check`、`check_prose_numbers --check`、`check_docstrings.py`（372 模块）均 OK
  - 行数：`gateway.py` 1370→**644**；`maintenance.py` 1598→**623**；新增模块最大 585（均 ≤800）
  - 独立只读复核 R1 发现 2 个阻断（proxy 守卫漏新文件、temp_db 守卫可伪造 close），修复后 R2 复核 **0 阻断 / 总判成立**（见 `reviews/B-split-2026-12-25.md`）
- **潜在风险**: ① 拆出后内部 patch 缝迁移到 `gateway_calls` / `gateway_stream` / `housekeeping` / `observability`，仓外若有直接 patch 旧模块内部符号的脚本会失效（`gateway`/`maintenance` 只 re-export 名字，不拦截对定义模块的 patch）；② `maintenance._fire_alert` 现只是别名，改绑它不会影响 `housekeeping` 内部调用（仓内无此 patch）；③ `LLMService._call_pi_print` 为私有方法且仓内 0 处传 `provider_name`，仓外调用方无法确认，若有需知会；④ 工作树含并行会话大量未提交改动，本轮验证以其为基线。
