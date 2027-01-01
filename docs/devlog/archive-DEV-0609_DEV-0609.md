# DEV_LOG 归档：DEV-0609 ~ DEV-0609

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 15:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0609] 2026-12-28 · P2 批次 C：告警 ack 规则（未 ack 535→29）+ 410 错方法 405 + mcp 兼容键隐藏 + 3 处缺测补上

- **时间**: 2026-12-28
- **类型**: 产品规则落地（告警 ack）+ UX 修正 ×2 + 缺测补上 ×3 + 根因复核
- **关联模块**: `backend:services`, `backend:scheduler/jobs`, `backend:api`, `backend:extensions`, `backend:agent_engine`, `backend:tests`, `scripts:cleanup`, `docs:audit`
- **关联文件**: `backend/services/observability_alert_service.py`、`backend/scheduler/jobs/observability.py`、`backend/scheduler/jobs/job_outguard.py`、`backend/retired_shims.py`、`backend/extensions/__init__.py`、`backend/api/settings_flags_api.py`、`backend/agent_engine/agentdir.py`、`scripts/cleanup_session_keys.py`、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-28.md`（新）、`docs/v0.11.0/V0.11.0_PRD.md`（FR-9 规则注记）、`backend/tests/test_alert_ack_rules.py`（新，7）、`backend/tests/test_audit_zero_consumption_seg_match.py`（新，12）、`backend/tests/test_cleanup_session_keys.py`（+2）、`backend/tests/test_agent_engine.py`（+2）、`backend/tests/test_retired_endpoints_410.py`（+1）、`backend/tests/test_settings_flags_api.py`（改 1 补 1）
- **问题描述**: 2026-12-28 自动化任务审查 item 12：① critical 未 ack 17（本批时 18，10 `api.error_rate_pct` + 8 `api.p95_latency_ms`）/ warn 517 无 ack 规则 — cooldown 一过就再插未 ack 行，只增不减；② `intel_extraction` 零产出根因待查清；③ 三处缺测：audit `_seg_match`、`cleanup_session_keys` 并发、agentdir `models.json` chmod 0600；④ 两处 UX：feature_gates 的 `mcp` 兼容键仍展示、410 垫片对活端点错方法返 410。
- **实现思路**:
  - **告警 ack 规则**（新，按 (metric, level, detail._dedupe_key) 聚合）: ① 同作用域未 ack 只留最新一条 —— 新告警落库前旧行自动 `acked=1, acked_by='auto:superseded'`（不删行；不同 `_dedupe_key` 各自独立，跨 run 越界不抹）；② warn 未 ack >7 天自动 ack（`auto:warn_ageout`，对齐 v0.10.0 PRD「warn 7 天未 ack 汇总」）；③ critical 不因龄 ack（保留人工 ack 与 24h SLA escalation）。规则①落全部写入点（阈值/零产出/通用 fire_alert/SLA）；`alert_ack_sla_job` 每小时加跑 `apply_ack_rules_sweep` 幂等兜底。
  - **410→405**: 退役前缀垫片注册时快照 `app.openapi()["paths"]`（不含垫片，恰为真路由）；handler 由 `prefix+rest` 还原路径，命中活路由模板 → 405 + `Allow` 头（不把活端点说成 410）；未命中仍 410 五键信封。
  - **mcp 兼容键**: `extensions` 加 `_COMPAT_GATE_NAMES={"mcp"}` + `visible_extension_names()`，`/api/settings/feature-gates` 列表由 9→8（兼容键仍可解析/可 PUT）；`/api/settings/features` 仍含 `mcp`（前端 `useFeatureFlags` 有真实消费）。
  - **缺测 ×3**: ① `_seg_match` 单测（模板段/端点段对齐 12 用例）；② `cleanup_session_keys` 并发 —— 写回前重读最新索引只删「仍 stale」的候选键（`_pruned`），丢新键 bug 修掉 + 4 线程并发 apply 用例；③ `agentdir._write_if_changed` 恒 chmod 0600（含幂等短路纠正旧盘 0644）+ 2 用例。
  - **intel_extraction 零产出根因**: 查清 = R-A（`ROOT_CAUSE_AND_CANDIDATE_REVIEW_2026-12-27.md` §1.1：引擎会话默认装工具 → 工具回合仅 openai/ollama 类 provider → 全被 route_gate 7d 排除 → 503 → session error → extract None）；已由 DEV-0606（2e560076，`tools=[]`）修。本批复核代码/测试在位 + 活库 12-27T16:37Z 起 created>0 复常（7/7、1/1、3/3…）+ 末次 `job.zero_output.intel_extraction` warn 12-27T12:11Z。**未再改 intel 业务代码**。
- **核心变更**:
  - `observability_alert_service.py`: `WARN_ACK_AGE_DAYS=7` / `ACKED_BY_*` / `_dedupe_key_of()` / `supsede_stale_unacked()` / `ack_stale_warn()` / `apply_ack_rules_sweep()`；`_fire_alert_row` 落库前调规则①；`__all__` 扩。
  - `observability.py` / `job_outguard.py`: 两处直插 INSERT 前调规则①；`alert_ack_sla_job` 加 ack 规则扫。
  - `retired_shims.py`: `_live_endpoint_table()` / `_live_methods_for_path()` + handler 405 分支。
  - `extensions/__init__.py` + `settings_flags_api.py`: mcp 兼容键隐藏（展示 8）。
  - `agentdir.py`: `_write_if_changed` 恒 `os.chmod(path, 0o600)`。
  - `scripts/cleanup_session_keys.py`: `_pruned()` + `apply_cleanup` 写前重读合并。
  - 活库一次性扫: 未 ack **535→29**（critical 18→2、warn 517→27；`auto:superseded` 506 行；快照 `data/fr9-triage/alert-ack-rules-snapshot-2026-12-28-025217.json` 可回滚）。首次执行漏 `conn.commit()` 被 SQLite 回滚，重做 `commit()+close()` 后新鲜连接重读确认 29/506 已落盘。
- **测试验证**（本轮实跑）:
  - 全量后端 `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **5477 passed / 17 skipped / 0 failed**（809.91s；总数 5494 = 上轮 5469 + 本轮 +25 用例；12 条转 skip 属本机环境限制）。
  - 定向：`test_alert_ack_rules.py` **7 passed**；`test_audit_zero_consumption_seg_match.py` **12 passed**；`test_cleanup_session_keys.py` **7 passed**；`test_retired_endpoints_410.py`+`test_zero_consumption_guard.py`+`test_agents_legacy_retired.py` **28 passed**；`test_settings_flags_api.py`+`test_feature_gates.py` **53 passed**；`test_agent_engine.py -k AgentDir` **6 passed**；告警相关 8 文件 **109 passed**。
  - 门禁：`generate_meta.py --check` OK（58/19/85/158/79/169/21）· `generate_agent_docs.py --check` OK · ruff 改文件 All checks passed。
  - 活库实测（只读 SQL）：扫前未 ack 535 → 扫后 29；acked_by 分布 `auto:superseded` 506。
- **潜在风险**:
  - ① 活后端仍是旧代码（本批未重启）：`alert_ack_sla_job` 新扫需重启后周期生效；本批已用同函数一次性扫活库（有快照可回滚）。
  - ② 「critical 24h ack 率 100%」观察口径现在会含 `auto:superseded` 的 ack —— 若要区分「人工 ack vs 机械顶替」，需按 `acked_by` 分列（交 owner/观察账本）。
  - ③ `workflow.sla_overdue` 是 per tracked_ref，未 ack 基线 22 条（22 个 ref）；如 ref 数增长该 metric 仍会长（属真实积压，不是重复行）。
  - ④ 12-28 二例 `intel_extraction` LLM Request timed out（19.6min/16.7min abort → job 1500s 超时）记观察池，未本批修。
