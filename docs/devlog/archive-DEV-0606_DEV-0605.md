# DEV_LOG 归档：DEV-0606 ~ DEV-0605

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 11:12 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0606] 2026-12-27 · v0.11.0 卡 A：不需要工具的引擎会话按会话声明 tools=[]（intel 提取 / advice 质检零工具，绕开工具回合 provider 互斥）

- **时间**: 2026-12-27
- **类型**: 根因修复（引擎按会话工具装配 + 后端调用面声明零工具 + 回归测试）
- **关联模块**: `agent-engine:src`, `agent-engine:tests`, `backend:agent_engine`, `backend:services`, `backend:tests`
- **关联文件**: `agent-engine/src/runtime.ts`（`CreateSessionInput/CreatedSession.tools`、纯函数 `resolveSessionTools`）、`agent-engine/src/server.ts`（`POST /v1/sessions` 解析 `tools`、`asStringArray`、201 响应回显 `tools`）、`agent-engine/tests/sessionTools.test.ts`（新，9 用例）、`agent-engine/tests/server.test.ts`（+2 用例）、`backend/agent_engine/client.py`（`create_session/use_session` 增 `tools`）、`backend/agent_engine/sessions.py`（`resolve_session` 增 `tools` 透传）、`backend/services/intel_service.py`（命名会话 + 匿名退化会话传 `tools=[]`）、`backend/services/advice_qa_service.py`（质检会话传 `tools=[]`）、`backend/tests/test_agent_engine_b1.py` / `test_intel_service.py` / `test_pusher_chain_e2e.py` / `test_fr12_advice_qa.py`
- **问题描述**: 根因链（`docs/v0.11.0/ROOT_CAUSE_AND_CANDIDATE_REVIEW_2026-12-27.md` §1.1）：引擎会话默认装配 `AGENT_ENGINE_TOOLS` 8 个工具；带 `tools` 键的回合只能经 `openai/openai_compatible/ollama` 类型 provider（`gateway_stream.py:111`），而这些 provider 全在 route_gate 7 天失败率排除集内 → 503 → 会话 `status=error` → `extract_payload` 判 None → `intel_extraction` 长期 0 产出。网关审计 3,786 条工具回合失败 vs 270 条成功，无工具回合 5 条成功。
- **实现思路**:
  - **方向（A2）**：不碰 `gateway_stream.py` 白名单 / route_gate 排除规则 / `_try_order` / `_resolve_provider`，也不放行任何 provider（A1 已被实测否掉：被排除 provider 全 0% 成功）。只让「纯文本提取/质检」这类不需要工具的会话不装工具。
  - **装配点**：引擎侧 `SdkAgentRuntime.createSession` 原本把 `this.options.tools`（引擎级白名单）直接传给 `createAgentSession({tools})`。新增按会话参数 `tools?: string[]`：`undefined` = 沿用引擎级白名单（旧调用不变）；`[]` = 零工具；子集 = 收窄；**超出引擎级白名单 → HttpError 400**（先于任何资源创建，不静默放宽 fail-closed 白名单）。
  - **SDK 语义（探针实测）**：`tools: []` 时 pi SDK 发往网关的请求体**不含 `tools` 键** → ai_hub 走无工具流式通道（pi 类型可用、route_gate 放行）；续接带工具声明的旧转录 + `tools: []` 时 SDK 发 `toolsRemoved` 且请求体同样无 `tools`。因此无需改建会话后的动态工具开关，也无需迁移转录。
  - **后端**：`AgentEngineClient.create_session(..., tools=None)` 仅在 `tools is not None` 时写入请求体（旧请求体逐字节不变，`test_legacy_create_session_body_unchanged` 守住）；`use_session(tools=None)` → `resolve_session(tools=None)` → `create_session(..., tools=tools)`。调用面 `intel_service`（`use_session` 与匿名 `create_session` 两路）与 `advice_qa_service` 传 `tools=[]`；`agent_engine_api` 通用建会话接口不变（省略 = 引擎级白名单）。live 复用不重建会话，工具装配沿用该会话建立时的结果。
  - **未改**：gateway 白名单、route_gate、provider 选择、`_try_order`、`_resolve_provider`、业务表、迁移、任何安全校验。
- **核心变更**:
  - `runtime.ts`：`resolveSessionTools(engineTools, requested)` 纯函数（undefined 原样 / 去重保序子集 / 越权 400）+ `createSession` 顶部求值 `allowed`，`customTools` 与 `tools` 均按 `allowed` 过滤，返回 `tools: session.getActiveToolNames()`。
  - `server.ts`：`POST /v1/sessions` 接受可选 `tools`（字符串数组，允许 `[]`；非数组 / 空白 / 非字符串 → 400），201 响应回显本会话实际工具。
  - `client.py` / `sessions.py`：`tools` 可选参数，None 不进请求体。
  - `intel_service.py:203/217`、`advice_qa_service.py:152`：`tools=[]`。
  - 测试桩同步接受 `tools=None` 并记录：`FakeClient`（intel）、`FakeEngineClient`（pusher e2e）、`StubClient`（fr12）、`_StubClient`（b1）。
- **测试验证**（本轮实跑）:
  - 引擎（红）：`sessionTools.test.ts` 初版 9/9 失败（`resolveSessionTools` 未导出）；补全后 `npx vitest run` → **102 passed / 8 files**（基线 91 / 7 files；+9 sessionTools +2 server）；`npx tsc --noEmit -p tsconfig.test.json` rc=0；`pnpm build` rc=0（`dist/runtime.js`、`dist/server.js` 已重编，dist 不入库）。
  - 后端（红）：修复前 `pytest test_agent_engine_b1.py test_intel_service.py test_pusher_chain_e2e.py test_fr12_advice_qa.py` → **7 failed / 61 passed**；修复后 → **169 passed**（含 test_agent_engine / v2_boundary 子集）。
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests -q` → **5464 passed / 5 skipped / 0 failed**（469.95s；基线 5460/5，+4 新用例：b1 三 + intel 一）。
  - 门禁：`generate_meta.py --check` OK（58/19/85/158/79/169/21）· `generate_agent_docs.py --check` OK · `check_prose_numbers.py --check` OK · ruff 改文件 All checks passed。
  - 进程：后端 pid 68696 / 引擎 pid 68780 存活未动（health 正常）；**活引擎仍是旧 dist，需 coordinator 重启后生效**。
- **潜在风险**:
  - ① 生效需重启：旧进程内存里已有 23 个会话（旧工具装配）；重启后 `session-keys.json` 里的 intel 会话走 resume + `tools=[]`，SDK 会自动发 `toolsRemoved`（sessionTools.test.ts 用例 3 已实证请求体无 `tools`）。
  - ② `tools: []` 只解决「工具回合 provider 互斥」这一环；pi 无工具通道能否产出合格 payload 仍需 1 条真实候选实测（根因文档 §卡 A 的诚实声明），本轮未触网验证。
  - ③ 未 push / 未打 tag / 未重启后端（按任务边界，由 coordinator 负责）。
## [DEV-0605] 2026-12-27 · 观察窗 Day-2 处置：新增 critical 归因/ack（22 条）+ knowledge_intake 连败修复（LLM 输出缺开引号对象键容错）

- **时间**: 2026-12-27
- **类型**: 观察窗处置（告警 ack 留痕 + 解析器容错修复 + 回归测试）
- **关联模块**: `backend:services`, `backend:tests`, `docs:audit`, `live-db:hotspot`
- **关联文件**: `backend/services/knowledge_intake_service.py`（`_repair_loose_json` 补缺开引号对象键修复）、`backend/tests/test_knowledge_intake_tick.py`（+4 用例）、`backend/tests/test_knowledge_intake_service.py`（+1 用例）、`backend/tests/fixtures/knowledge_intake_bare_key_2026_12_27.json`（新，真实失败样本回灌）、`docs/audit/FR9_CRITICAL_TRIAGE_2026-12-27.md`（新，22 条逐条账本）
- **问题描述**: ① 观察窗 Day-2 新增 critical 未 ack 20 条（`api.error_rate_pct`，id 1132…1195；ack 期间 05:37:46Z / 06:37:46Z 又各触发 id 1197 / 1200，共 22 条）；② `knowledge_intake` 自 2026-12-26T10:37Z 起连续 20 次 failed：唯一候选 intel `e057f407…` 输出 JSON 在 char 1751 处解析失败（`Expecting property name enclosed in double quotes`）→ 重试 3 次耗尽 → fail-open None → 每小时重跑同一候选。
- **实现思路**:
  - **B1 归因口径**：改用告警产生器同源数据 `api_events`（滚动 60min `occurred_at > fired_at-60min`，`observability_threshold_check_job._api_summary` 原样取数），逐条**精确复现**告警 value（含 1136 的 5/9=55.56%）；`api_metrics_hourly` 整小时桶口径对不上滚动窗（且 2 条桶未 flush），作废。22 条全部归 A 类（网关工具回合无可用 provider，根因链引用 12-26 账本 §4.1），不删行，ack 前三次快照留底。
  - **B2 根因**（逐环有实证）：① `workspace/ai-failures/ai-failures-2026-12-26/27.jsonl` 20 条记录 raw **逐字节相同**（sha256 `fe483769087c`，1881 字符）——模型把对象键 `"evidence_refs"` 的开引号漏掉，输出 `],evidence_refs":[`（char 1751 即 `e`），`json.loads` 报 `Expecting property name`；② 该响应被 `llm_cache` 键 `knowledge_intake:5614c41750902aac`（TTL 86400s，2026-12-26T10:37:47Z 写入）缓存，之后 3 次重试与每小时重跑全是缓存回放（`llm_usage_log` 仅 1 次真实调用，后续 job 耗时 18–49ms）→ 24h 内必然复现同一失败。
  - **B2 修复（最小）**：`_repair_loose_json` 增加「字符串外 `ident"` 后接 `:` → 补开引号 `"ident"`」判定（仅字符串外触发，不改字符串内容）；原有直引号/裸控制字符修复保留；截断/残缺输出仍返回 None（fail-open 不变）。**不动** ai_hub 缓存语义、不改 `intel_items` 状态、不加「拒绝非安全」业务规则。
  - **未修的**：`llm_cache` 缓存了坏响应属 ai_hub 范围（缓存/路由红线），本轮不动；修复即时生效：缓存里那份坏响应可被新的 `_parse_output` 直接解析，无需清缓存。
- **核心变更**:
  - `knowledge_intake_service.py::_repair_loose_json` 改为游标扫描（可补多字符），新增 `_BARE_KEY_RE`；`_parse_output` 链路不变（`parse_knowledge_publish_response` → `_extract_json_object` → `_repair_loose_json`）。
  - 新增测试 5：真实 fixture 回灌、裸键样本、截断仍拒、字符串内容不被改、`generate_from_intel` 端到端产 draft 且溯源仍强制指向 material。
  - 活库 ack：22 条 `acked=1`、`acked_by='fr9-triage-2026-12-27'`，`detail.triage` 含 A 类 + `api_events` 窗口实测；三次快照 `data/fr9-triage/critical-unacked-snapshot-2026-12-27T052421Z.json`（20 行）/ `…T055703Z.json`（1 行）/ `…T064005Z.json`（1 行）；账本 `docs/audit/FR9_CRITICAL_TRIAGE_2026-12-27.md`。
- **测试验证**（本轮实跑）:
  - 修复前红：新增用例中 `test_parse_output_repairs_bare_object_key_missing_opening_quote`、`test_parse_output_repairs_real_2026_12_27_failure_fixture` 失败（`Expecting property name ... char 1751`）；用 HEAD 旧 `_repair_loose_json` 对同 raw 复跑仍 ValueError，新实现解析出 6 字段。
  - 修复后：`pytest test_knowledge_intake_tick.py test_knowledge_intake_service.py test_knowledge_prompt.py` → **35 passed**；含 job_metrics + job_outguard 子集 **53 passed**。
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests/` → **5,460 passed / 5 skipped / 0 failed**（464.77s；基线 5,455 + 5 新增）。
  - 门禁：`generate_meta.py --check` OK（58/19/85/158/79/169/21）· `generate_agent_docs.py --check` OK · `check_prose_numbers.py --check` OK · ruff 改文件全过；`wc -l knowledge_intake_service.py` 532（<800）。
  - B1 实测：ack 后 `level='critical' AND acked=0` = **0**；`acked_by='fr9-triage-2026-12-27'` = **22**；最早 fired（1132，2026-12-26T09:00:22Z）→ ack（05:26:02Z）**20.43h < 24h**；新增 1197 间隔 21.4min、1200 间隔 2.4min。
- **潜在风险**:
  - ① 根因（工具回合 503）未修，`api.error_rate_pct` critical 仍每小时产生（红线，owner 决策）；
  - ② `llm_cache` 仍可能缓存坏响应 24h（本轮只让解析器能救这一例；若坏的是别的形态仍会失败）——观察池；
  - ③ 未重启后端（活进程为旧代码），修复需 coordinator 重启后生效；未 push / 未打 tag。
