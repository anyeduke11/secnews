# DEV_LOG 归档：DEV-0597 ~ DEV-0597

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-29 21:45 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0597] 2026-12-25 · 自动化 A4/A8/A2/A6/A7 落实（契约形状门 + 写失败可见性 + 钩子提示 + weekly 聚合 + 守卫化回路；附 live-DB 事故回滚）

- **时间**: 2026-12-25
- **类型**: 自动化补充落实（`docs/superpowers/plans/2026-12-24-automation-remediation.md` A4 / A8 / A2 / A6 / A7）
- **关联模块**: `tests:route_smoke`, `observability:write_failures`, `hooks:post_edit_quality`, `ci:weekly`, `docs:runbook`
- **关联文件**: `backend/tests/test_route_smoke.py`、`backend/observability_records.py`、`backend/api/observability_metrics_api.py`、`scripts/hooks/post_edit_quality.py`、`.github/workflows/ci.yml`、`docs/RUNBOOK.md`、新测 `backend/tests/test_observability_write_failures.py` / `test_post_edit_hook_feedback.py` / `test_weekly_summary_ci_guard.py`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`
- **问题描述**: 自动化评审计划剩 A4/A8/A2/A6/A7 五项未做 —— ① route smoke 只发空 body（到不了处理函数，抓不到 F-01 型「模型缺字段→AttributeError→500」）且缺 schema 驱动的合法 body 覆盖；② A8 的 job_runs 漏记通道（`start_job_run` 吞错→None→`finish_job_run(None)` 不 INSERT）仍是静默；③ 改到 `backend/api/*_api.py` / `frontend/src/api/*.ts` 时没有定向冒烟/契约测试提示；④ weekly-m2-verify 的报告模式失败只发 `::warning::`（无人看即静默）；⑤ 审计 finding → 守卫的回路未入 RUNBOOK。
- **实现思路**:
  - **A4**: 按 `openapi()` requestBody schema 的 `required` 字段造「类型合法的最小 body」（`_smoke_val` 支持 default / enum / pattern 枚举取样 / string(minLength/maxLength) / integer minimum / boolean / array / object；`_smoke_url` 按 path 参数 schema 取类型值），新增 `test_valid_body_smoke_does_not_500`（含 2xx 下界 ok2xx ≥12） + `test_valid_body_smoke_coverage_guard`（≥60）。全量 operation 冒烟 381/395（缺口 14；coverage guard 断言缺口 == 14）与跨端契约 fixture（`test_approval_flow_contract.py` + `frontend/src/api/advice.flow.contract.test.ts`）已存在于工作树（DEV-0566），本轮补「真实最小 body」这一块 + 复核后的 pattern/path 补缺。
  - **A8**: `observability_records._note_write_failure` 把吞错的 `log.debug` 升为 `log.warning` + 进程级计数（`_WRITE_FAILURES`，按写点分桶）；`write_failures_snapshot()` 经 `/api/observability/summary` 的 `write_failures` 块暴露。覆盖 job_runs 四写点（start / finish / missed / reconcile）。
  - **A2**: `post_edit_quality` 加 `API_ROOTER_GLOB`（`^backend/api/.*_api\.py$`）→ 提示跑 `test_route_smoke.py`；`API_CONTRACT_GLOB`（`^frontend/src/api/.*\.ts$`）→ 提示跨端契约测试。warn-only、不在钩子里跑测试（秒级）。
  - **A6**: weekly-m2-verify 4 个报告步把失败行写 `/tmp/weekly-summary.md`；新增 `if: always()` 的「Weekly M2 summary」步 → `$GITHUB_STEP_SUMMARY`。未改「新 CVE 不硬阻断」口径（报告模式保留）。
  - **A7**: `docs/RUNBOOK.md` 新增「审计结论 → 守卫化回路」节（P0/P1 7 天内落「会失败的守卫」或登记「接受风险」）+ F-01 闭环样例（finding → DEV-0588 修 → `test_action_ops_generate_api.py` 3 用例，回退即失败）。
- **核心变更**:
  - `backend/tests/test_route_smoke.py`: +`_smoke_val` / `_pattern_sample` / `_path_param_value` / `_smoke_url` / `_minimal_valid_body` / `_valid_body_ops` + 2 tests; `test_operation_smoke_coverage_guard` 改「缺口 == 14」。
  - `backend/observability_records.py`: +`_note_write_failure` / `write_failures_snapshot`；job_runs 四写点改用它。
  - `backend/api/observability_metrics_api.py`: `/summary` 响应加 `write_failures`。
  - `scripts/hooks/post_edit_quality.py`: +2 globs + 2 notes.
  - `.github/workflows/ci.yml`: weekly 4 步喂 `/tmp/weekly-summary.md` + always summary 步。
  - `docs/RUNBOOK.md`: +A7 节（含 F-01 样例）。
  - 新增测试 3 文件（`test_observability_write_failures.py` 3 / `test_post_edit_hook_feedback.py` 3 / `test_weekly_summary_ci_guard.py` 3）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_route_smoke.py backend/tests/test_observability_write_failures.py backend/tests/test_post_edit_hook_feedback.py backend/tests/test_weekly_summary_ci_guard.py -q` → **20 passed**。
  - `-k "observability or route_smoke or hook or weekly or job_runs or job_metrics"` → **169 passed, 5251 deselected**。
  - `hook_runner.py post-edit` 冒烟 → additionalContext 含 `test_route_smoke.py` 提示 1 条。
  - `ruff check`（7 个触碰文件）→ All checks passed；`check_ci_workflows.py` → OK；
  - `generate_meta --check` → OK（85 routers / 79 core / 158 services / 58 jobs / 19 collectors / 169 migrations / 21 mcp_tools）；`generate_agent_docs --check` / `check_prose_numbers --check` / `check_docstrings`（369 模块）/ `check_warm_refs`（0）→ 全 OK；`harness_analyze --check` rc=0。
  - 冒烟计数实测：`_valid_body_ops()` = 67、`_all_smoke_ops()` = 381/395（14 排除）；valid-body 状态分布 20×2xx + 46×业务 4xx + 1×422（`match_kind` 自定义校验）→ 66/67 进业务层。
  - A8 口径读数（活库只读）：12-24 `intel_extraction` 00–23 时 **24/24 整点有行**（22 ok + 2 failed）→ 频率正确（缺行=进程停机）；12-25 仅 1 行（00:47 时桶）。
  - 独立只读复核 `reviews/B-automation3-2026-12-25.md` → 总判 **成立**（阻断 0）；5 条非阻断备注已补（见计划「🔎 独立复核」段）；补后 4 文件 pytest 复跑 20 passed；R2 复验 成立（①-1..5 闭合）。
- **潜在风险**: ① 全量后端 pytest 未复跑（定向 169；本机 sandbox-exec 18 项既有环境限制）；② `write_failures` 是进程内计数（重启归零），不含持久化；③ A4 的 schema 填充只覆盖 top-level `required`（nested object 留 {} 可能得 422——仍是非 5xx）；④ 独立只读复核已做：`reviews/B-automation3-2026-12-25.md` 总判 成立（阻断 0），5 条非阻断备注已补；⑤ weekly summary 未在远端 runner 实跑（本地 check_ci_workflows 语义过）。
- **操作事故（已回滚）**: 为跑 A4 原型，用裸 python（未走 pytest/conftest 隔离）打了 67 个 valid-body 请求 → 写入活库 `backend/hotspot.db`（15 个 2xx）与 `hotspot-warm.db`、`llm-wiki-2.0/items/{s.md,s-03c7c0ac.md}`、`knowledge/concepts/s.md`。已按时间窗（12:03）全表扫描并逐条回滚：settings 2（feature.mcp、collection.refresh_interval_seconds，audit 记 from:null）、v1_cases 1、annotations 1、sm2_reviews 1、review_log 1、wiki_events 3、v1_evidence_receipts 1、audit_log 5、api_events 7、kl_queue 1、warm knowledge_items 1；3 个 filesystem 文件已删。回滚前全量备份在 `/tmp/hotspot_incident_backup_2026-12-25.db` / `/tmp/hotspot-warm_incident_backup_2026-12-25.db`；重扫 `%2026-12-25T12:03%` 两库零命中 + `PRAGMA integrity_check` = ok。教训已入 `~/.ai-usage/PITFALLS.md`。
