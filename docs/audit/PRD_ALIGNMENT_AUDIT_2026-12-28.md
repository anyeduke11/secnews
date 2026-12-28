# PRD 对齐审计 — 2026-12-28 P2 批次 C（告警 ack 规则 + 410 错方法 405 + 缺测补上 + mcp 兼容键）留痕

- **日期**: 2026-12-28
- **性质**: 依据 2026-12-28 自动化任务审查 item 12；① 新增「告警 ack 规则」（产品规则变更，按项目规则 7 留痕）② 两处 UX 修正 ③ 三处缺测补上。
- **关联**: `docs/v0.11.0/V0.11.0_PRD.md` §FR-9（已同步规则口径）；`DEV_LOG.md` DEV-0607；
  `backend/services/observability_alert_service.py`、`backend/scheduler/jobs/observability.py`、
  `backend/scheduler/jobs/job_outguard.py`、`backend/retired_shims.py`、`backend/extensions/__init__.py`、
  `backend/api/settings_flags_api.py`、`backend/agent_engine/agentdir.py`、`scripts/cleanup_session_keys.py`。

## 1. 告警 ack 规则（新增产品规则）

**问题**: 2026-12-28 观察窗 Day-3 实测 critical 未 ack 17（10 `api.error_rate_pct` + 7
`api.p95_latency_ms`；到本批时按小时续增至 18）、warn 未 ack 517。此前**无 ack 规则**——
阈值 job 每小时对同 (metric, level) 只在 cooldown 内去重，cooldown 一过就再插一行未 ack
行，未 ack 只增不减。

**规则（v0.11.0 P2，已同步 v0.11.0 PRD §FR-9）**:

1. **同作用域未 ack 只保留最新一条** —— 作用域 = `(metric, level, detail._dedupe_key)`：
   新告警落库前，同作用域旧未 ack 行自动标 `acked=1`（`acked_by='auto:superseded'`），
   不删行（追溯链保留）。无 `_dedupe_key` 的指标型按 (metric, level) 一组；
   有 `_dedupe_key` 的按同 key 一组（`workflow-sla` per tracked_ref 重复触发合并）；
   不同 key 各自独立（`executor.boundary_violation` 跨 run 各自可见，不互相抹掉）。
2. **warn 未 ack 超 7 天自动 ack**（`acked_by='auto:warn_ageout'`）——对齐 v0.10.0 PRD
   「warn 7 天未 ack 汇总」口径。
3. **critical 不因龄自动 ack** —— 留给人工 ack 与 24h SLA escalation（`alert_ack_sla_job`）。

**落点**:

- `observability_alert_service.py`：`WARN_ACK_AGE_DAYS` / `ACKED_BY_SUPERSEDED` /
  `ACKED_BY_WARN_AGE_OUT` + `supsede_stale_unacked()`（规则①，单写入口 `_fire_alert_row`
  落库前调用）+ `ack_stale_warn()`（规则②）+ `apply_ack_rules_sweep()`（存量/周期扫，幂等）。
- `scheduler/jobs/observability.py::_insert_breach_alert` 与
  `scheduler/jobs/job_outguard.py::_insert_zero_output_alert`：INSERT 前调规则①。
- `scheduler/jobs/observability.py::alert_ack_sla_job`：每小时先跑 `apply_ack_rules_sweep`
  （存量顶替 + warn 超龄），再走原有 critical 24h 升级。

**存量一次性落库（活库只读+快照+扫）**: 未 ack **535 → 29**（critical 18→2：每 metric 1 条；
warn 517→27：`workflow.sla_overdue` 243→22 + 其余 6 metric 各 1）。`auto:superseded` 506 行，
不删行。快照落 `data/fr9-triage/alert-ack-rules-snapshot-2026-12-28-025217.json`（gitignored，
含被改行 `acked/acked_at/acked_by` 原值可回滚）。

**落盘复验**: 首次一次性脚本漏 `conn.commit()`（SQLite 非 autocommit）→ 进程退出即回滚；
已重做并在 `commit()+close()` 后用新鲜连接重读：未 ack 29 / `auto:superseded` 506 行。

**数量不再增长的依据**: 规则① 落在全部告警写入点（阈值 / 零产出 / 通用 fire_alert /
SLA），每小时 `alert_ack_sla_job` 再扫一遍存量兜底 → 每作用域未 ack ≤1 条（当前 29 条
= 8 个 (level,metric) 组 + workflow 22 个 tracked_ref 组）。规则② 另行把 7 天未看 warn
清出未 ack 面。

## 2. UX 修正：410 垫片对活端点错方法返回 410 → 405

**问题**: 活端点**方法错**（如 `POST /api/reports/daily/overview`）被退役前缀垫片
（`/api/reports/daily/...`、`/api/alerts/...`）接住并返回 410 —— 语义错：端点还活着，
只是方法不允许，应是 405 + Allow。

**修法** (`backend/retired_shims.py`): 注册时由 `app.openapi()["paths"]` 快照活端点表；
垫片 handler 用 `prefix + rest` 还原路径，命中活端点模板（`{param}` 段通配）→
`JSONResponse(405, headers={"Allow": ...}, content={detail, allow})`；未命中 → 原 410 五键信封。
`app.openapi()` 不含垫片自身（`include_in_schema=False`）⇒ 快照恰为真路由；快照失败退空表
（退化纯 410）。

**受影响活端点（4 模板 / 5 endpoint）**: `GET /api/alerts/v2/unread-count`、
`POST /api/kl/liveness/sweep`、`GET /api/reports/daily/overview`、
`GET /api/reports/monthly/overview`、`GET /api/reports/monthly/available`。

## 3. UX 修正：feature_gates 的 mcp 兼容键不再展示

P1-6 后 MCP 4 个 router 已升无条件 core，`extensions.mcp` 只是**纯兼容键**（历史
TOML/env 引用可解析），没有真实开关作用；但 `/api/settings/feature-gates` 仍把它当第 9 个
gate 展示（空转开关误导用户）。

- `backend/extensions/__init__.py`：`_COMPAT_GATE_NAMES = frozenset({"mcp"})` +
  `visible_extension_names()`（排除兼容键）；`extension_names()` / `set_toml_gate()` 不变
  （兼容键仍可解析、PUT 仍可写，不破旧调用）。
- `backend/api/settings_flags_api.py::_list_gates` 改迭代 `visible_extension_names()` →
  返回 8 条（原 9 条）。
- **未动** `/api/settings/features`（前端 `useFeatureFlags` 消费 `features.mcp` 控 MCP
  设置卡与导航；该键有真实 UI 消费，不能删）。

## 4. 三处缺测补上

1. **audit `_seg_match`** → `backend/tests/test_audit_zero_consumption_seg_match.py`（新，12 用例）：
   `_template_segments` 契约（动态块单段/查询丢弃/内斜杠不切分）+ `_seg_match`
   （精确字面 / 动态填 param / 中段动态值 / 端点字面段不可被动态冒充 / 字面前缀+动态后缀 /
   段数不等）+ `is_consumed_v2`。
2. **`cleanup_session_keys` 并发** → `backend/tests/test_cleanup_session_keys.py`（+2 用例）
   + 代码修 `scripts/cleanup_session_keys.py`：`apply_cleanup` 快照后**写回前重读最新索引**，
   只删「快照判定 stale 且此刻仍 stale」的键（`_pruned()`）—— 期间后端
   `SessionKeyIndex.put` 写入的新会话索引不再被旧快照覆盖丢失；另验 4 线程并发 apply
   文件不损坏。
3. **agentdir `models.json` chmod 0600** → `backend/tests/test_agent_engine.py`（+2 用例）
   + 代码修 `backend/agent_engine/agentdir.py::_write_if_changed`：写后 `os.chmod(... 0o600)`，
   幂等短路分支也纠旧盘 0644 权限（`models.json` 含回环 apiKey）。

## 5. intel_extraction 零产出根因（查清；已由 DEV-0606 修）

- **根因**（`docs/v0.11.0/ROOT_CAUSE_AND_CANDIDATE_REVIEW_2026-12-27.md` §1.1 / R-A）：引擎
  会话默认装配 8 工具 → 带 `tools` 的回合只能走 `openai/openai_compatible/ollama` 类型
  provider，而它们全被 `route_gate` 7 日失败率排除 → 503 → 会话 `status=error` →
  `extract_payload` 判 None → `intel_extraction` created 恒 0。
- **修复在位**（DEV-0606 / commit `2e560076`, 12-27 23:45 +0800）：按会话声明 `tools=[]`
  （`intel_service.py:204/218` 两路 + `advice_qa_service.py`），引擎
  `runtime.ts::resolveSessionTools` 按会话收窄，`client.py`/`sessions.py` 透传 `tools`。
  本批复核代码在位、回归测试在位（`test_intel_service.py` 断言 `client.tools == [[]]` +
  `test_agent_engine_b1.py` 引擎侧）。
- **活库实测（只读）**：修复重启（12-27T16:37Z）后 `intel_extraction` created>0 复常
  （16:37 7/7、19:37 1/1、20:37 3/3、22:37 2/2、23:37 2/2、12-28 00:37 7/7、01:40 1/1、
  03:37 1/1、04:37 3/3、06:37 2/2、07:37 2/2、09:46 1/1），`job.zero_output.intel_extraction`
  末次 warn 12-27T12:11Z 后无新告警；该 metric 存量 5 条已由 §1 规则归约。
- **本批未再改** intel 业务代码：根因已由 DEV-0606 修，无独立残留。
- **观察项（未修）**：12-28T00:47 一次 `intel_extraction` job 超 `JOB_TIMEOUT_SECONDS=1500s`
  （`job_runs.status=failed`），12-28T01:40 一次单候选 6.5min — 会话内 LLM
  `Request timed out`（单次 19.6min / 16.7min abort），属 LLM 通道延迟（非零产出根因），
  记观察池，不属本批。

## 6. 验证（本轮实跑）

- 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` →
  **5477 passed / 17 skipped / 0 failed**（809.91s；总数 5494 = 上轮 5469 + 本轮 +25 用例；
  12 条由 passed 转 skip 属本机环境限制）。
- 定向：`test_alert_ack_rules.py` 7 passed；`test_audit_zero_consumption_seg_match.py` 12 passed；
  `test_cleanup_session_keys.py` 7 passed；`test_retired_endpoints_410.py` +
  `test_zero_consumption_guard.py` + `test_agents_legacy_retired.py` 28 passed；
  `test_settings_flags_api.py` + `test_feature_gates.py` 53 passed；
  `test_agent_engine.py -k AgentDir` 6 passed；告警相关 8 文件 109 passed。
- 门禁：`generate_meta.py --check` OK；`generate_agent_docs.py --check` OK；
  ruff 改文件 All checks passed。
- 活库：未 ack 535 → 29（见 §1 快照路径）。
