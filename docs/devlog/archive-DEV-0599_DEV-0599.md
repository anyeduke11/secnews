# DEV_LOG 归档：DEV-0599 ~ DEV-0599

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-30 10:21 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0599] 2026-12-25 · 自动化 A1 收尾 + A5 连续零产出告警守卫 + 全量后端复跑

- **时间**: 2026-12-25
- **类型**: 自动化收尾（A1 本地工具注记）+ 运行事实告警（A5）+ 全量回归验证
- **关联模块**: `scripts:inventory`, `jobs:zero-output`, `tests:full-suite`
- **关联文件**: `scripts/AGENTS.md`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`、`backend/scheduler/jobs/job_outguard.py`（新）、`backend/scheduler/jobs/maintenance.py`、`backend/tests/test_job_outguard.py`（新）
- **问题描述**: 自动化计划剩两项需收口：① A1 的 16 个孤儿 `check_*` / `audit_*` 脚本虽已逐个判定用途，但缺少长期可发现的「本地工具、不入门禁」说明，容易被误删或重复盘点；② A5 仅让 3 个供给型 job 落 `meta_json`，尚无「连续 ok 但零产出 → 告警」的机械检测，供给枯竭仍会静默。
- **实现思路**:
  - **A1（按建议不删/不迁）**：在 `scripts/AGENTS.md` 增「本地运维 / 审计工具（不入门禁，A1 2026-12-25）」表，逐项写 16 个不入门禁脚本及原因；并列 6 个已接入门禁与 1 个已退役脚本作对照，保持 RUNBOOK 与脚本互引路径不变。
  - **A5（告警面）**：新增 `job_outguard.py`，读 `job_runs` 最近 24h 的行，从最新往回数连续零产出；阈 3 轮（`advice_auto_tick` 30min / 两个供给 job 1h），遇非 `ok` 行、`meta_json` 缺/损坏/`crashed` → 断链不误报；达阈写 `observability_alerts`（`level=warn`、`metric=job.zero_output.<job_type>`、cooldown 6h）+ `audit_log`。挂到既有每小时 `observability_threshold_check_job` 末尾，不新增调度 job（jobs 计数仍 58）。
  - **口径收紧**：零产出以实际计数（`created/confirmed`、`generated/published`、`generated/trial_generated`）为准；即使 `outcome` 声称 `extracted/generated`，实际计数为 0 仍判零产出，避免漏报。
- **核心变更**:
  - `scripts/AGENTS.md` / `AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md` / 计划文档：补 A1 收尾与 A5 告警守卫记录；计划「下一步」只剩 A8②（严格 hourly，待 owner）。
  - `backend/scheduler/jobs/job_outguard.py`：新增 `JOB_OUTPUT_SPECS`、`_run_is_zero_output`、`detect_consecutive_zero`、`_insert_zero_output_alert`、`scan_zero_output_alerts`。
  - `backend/scheduler/jobs/maintenance.py`：`observability_threshold_check_job` 末尾以 `asyncio.to_thread` 调用扫描（1598 行，低于 1599 守卫上限）。
  - `backend/tests/test_job_outguard.py`：14 用例覆盖三 job 口径、连续零产出、单轮有产出断链、更早产出不清零、缺 meta/失败行不误报、最新失败行断链、outcome 标签不掩盖零计数、告警形状/审计/cooldown 去重、挂点。
- **测试验证**（全部本轮实跑）:
  - `.venv/bin/python3 -m pytest backend/tests/ -q` → **5429 passed, 5 skipped / 508.90s**
  - `.venv/bin/python3 -m pytest backend/tests/test_job_outguard.py -q` → **14 passed**
  - 定向 6 文件（outguard + observability integration/api + ops_runs + feature_gates + large_file_guard）→ **106 passed**
  - `.venv/bin/ruff check`（3 个代码/测试文件）→ All checks passed
  - 门禁：`generate_meta --check` OK（58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools）；`generate_agent_docs --check`、`check_prose_numbers --check`、`check_docstrings`（369 模块）、`check_warm_refs`、`check_ci_workflows` 全 OK；`git diff --check` 通过
- **潜在风险**: ① 告警是进程内阈值扫描写入 DB，需后端运行到每小时挂点才会触发（停机会先表现为 job_runs 缺行）；② cooldown 6h、连续阈 3 轮为固定常量，暂未提供配置项；③ 仅覆盖 3 个供给型 job，其他 job 未纳入；④ 告警直写 `observability_alerts`，前端 30s 轮询可见但未走统一 SSE/外部渠道发射；⑤ 独立只读复核 R1 成立，3 条可收紧项回改后 R2 复验成立（见 `reviews/B-automation4-2026-12-25.md`）；活库重启后的真实定时触发与前端渲染仍待部署后观察；⑥ 工作树含并行会话未提交改动，本轮验证以其为基线。
