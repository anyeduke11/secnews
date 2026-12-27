# DEV_LOG 归档：DEV-0591 ~ DEV-0591

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-27 14:37 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0591] 2026-12-24 · 自动化任务综合评审 + intel_extraction 静默 ok 盲区修复（job_runs.meta_json 可观测）

- **时间**: 2026-12-24
- **类型**: 自动化任务评审 + 自动化可观测性修复（实现侧；复核待派）
- **关联模块**: `automation:review`, `jobs:intel_extraction`, `tests:intel_extraction_job_metrics`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`、`backend/tests/test_intel_extraction_job_metrics.py`、`docs/audit/AUTOMATION_REVIEW_2026-12-24.md`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`、`reviews/B-automation-2026-12-24.md`
- **问题描述**: 对仓库全部自动化任务（CI 门 / pre-commit / ZCode 钩子 / 审计与消融脚本 / 产品调度器 job）的产出做综合评审，发现三类系统性问题：①产品自动化「ok 但零产出」盲区 —— `intel_extraction` 12-22~24 窗口 job_runs 8 ok + 1 failed，但 `intel_items` 自 12-17 起零新增、所有 ok 轮 `job_runs.meta_json` 为空，导致「ok=没东西可做」与「ok=提取了 N 条」无法机械区分（正是审计 FR-3 供给盲区的运行期证据）；②机械门对运行事实/契约类缺陷不敏感 —— 审计 2026-12-22 的 P0 缺陷（actions/generate 500、许可绕过、审批一屏契约断裂、ai_hub pi fallback 未过出站）后端/前端全量均绿，route smoke 仅覆盖 161/398 无参 GET；③门本身卫生差 —— 23 个 `check_*/audit_*` 脚本仅 7 个接入门禁、16 个孤儿；`check_graph_schema`/`check_retention_decay` 断言的是 gitignored 运行数据（CI 走 missing→pass 路径，本地必红）；`check_v1_endpoint_parity`/`check_devlog_coverage` 为陈旧工具（前者检查已退役域、后者按 HEAD 14 条误判）。
- **实现思路**: 评审结论与三部分计划写入 `docs/audit/AUTOMATION_REVIEW_2026-12-24.md` + 计划 `docs/superpowers/plans/2026-12-24-automation-remediation.md`；本轮只落实唯一零风险代码修复 —— 让 `intel_extraction_job` 返回 metrics dict（`@instrument_job` 已在 `_runtime.py:127` 支持 dict→meta_json，无行为变更），`outcome` 区分 `no_candidates`/`queue_full`/`extracted`/`crashed`。其余门禁卫生/自动化补充项列入计划待 owner 决策。
- **核心变更**:
  - `maintenance.intel_extraction_job`: 返回类型 `None → dict`；各退出路径落 `candidates/created/confirmed/outcome`（背压路径加 `backlog/cap`）；异常路径 `outcome='crashed'` + `errors=1`（使 `@instrument_job` 记 `status=failed`，避免外层吞异常后假 ok）。零业务逻辑变更（候选选取、AI 调用、自动确认门槛均不动）。
  - 新增 `test_intel_extraction_job_metrics.py` 4 用例：无候选→`no_candidates`、有候选→`created/confirmed`+`extracted`、背压→`queue_full`、crash→`errors>0`。回退成 `return None` 必失败（已用 monkeypatch 负例验证）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python3 -m pytest backend/tests/test_intel_extraction_job_metrics.py -q` → **4 passed**
  - 负例：monkeypatch 旧行为 `return None` → `AssertionError: job 必须返回 dict 才能落 job_runs.meta_json`（守卫可失败，非空断言）
  - `.venv/bin/python3 -m pytest backend/tests/test_intel_service.py -q` → 17 passed（无回归）
  - `ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_intel_extraction_job_metrics.py` → All checks passed
  - 评审侧门禁实测：`generate_meta --check` / `check_prose_numbers --check` / `generate_agent_docs --check` / `harness_analyze --check` 均 OK；`check_graph_schema` / `check_retention_decay` / `check_v1_endpoint_parity` / `check_devlog_coverage` 本地 FAIL（均为卫生问题，非本改动引入）
- **潜在风险**: ① 全量后端 pytest 未在本轮复跑（本机 18 `sandbox-exec` env-fail 为既有环境限制，非回归）；② 新增的 `intel_extraction` 供给盲区守卫属「可观测性」层，不改变供给枯竭本身 —— 真正恢复 FR-3 分子需 FR-2 通道质量 + 候选供给（见审计 §6.2，非本轮范围）；③ 门禁卫生（孤儿脚本、死门、陈旧工具）只登记不修，待 owner 就计划中 A1/A3 选项拍板后再动，避免自作主张改 CI 口径。
