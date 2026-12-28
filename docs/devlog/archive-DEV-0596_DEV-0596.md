# DEV_LOG 归档：DEV-0596 ~ DEV-0596

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-28 17:31 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0596] 2026-12-25 · 自动化 A5 扩面：knowledge_intake job 静默 ok 盲区修复（job_runs.meta_json 可观测）

- **时间**: 2026-12-25
- **类型**: 自动化可观测性修复（承接 `docs/audit/AUTOMATION_REVIEW_2026-12-24.md` + `docs/superpowers/plans/2026-12-24-automation-remediation.md` A5；实现侧，复核待派）
- **关联模块**: `jobs:knowledge_intake`, `tests:knowledge_intake_job_metrics`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`、`backend/tests/test_knowledge_intake_job_metrics.py`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`
- **问题描述**: 自动化评审 A5「job 产出守卫」要求把 intel_extraction 已落地的 `outcome` 范式扩到其它「供给/产出型」job。排查发现：`advice_auto_tick`（`advice_tick.run_tick_job`）与 `knowledge_review_due_job` 已返回 dict 无需改造；`knowledge_intake_job`（K1 主线：已确认情报→知识→wiki，唯一自动推进点）仍返回 `None` → `@instrument_job` 不写 `job_runs.meta_json`，知识供给枯竭时「ok=没东西可沉淀」与「ok=发布 N 条」完全不可区分（与 intel_extraction 同类盲区，且 K1 分子近 7 日仅 1 条）。
- **实现思路**: 与 intel_extraction 同构 —— `knowledge_intake_job` 返回类型 `None → dict`；新增 `_classify_intake_outcome(stats)` 把服务层统计归约成 `no_candidates`/`idempotent`/`generated`/`published`/`crashed` 五态；异常路径返回 `errors=1` 让 `@instrument_job` 记 `status=failed`（堵住「crashed 仍记 ok」）。关键决策：`stats["errors"]` 是服务层 `list[str]`（单条失败原因），落 job_runs 时归约成 `int` 计数（`errors=len(list)`），否则 `@instrument_job` 的 `errors>0→failed` 分支不生效。零业务逻辑变更（候选选取 / AI 调用 / 发布 / 熔断均不动）。
- **核心变更**:
  - `maintenance.knowledge_intake_job`: 返回 `dict`；新增 `_classify_intake_outcome()` 分类助手；metrics 落 `candidates/generated/published/idempotent/skipped_*/failed/errors/outcome`。
  - 新增 `test_knowledge_intake_job_metrics.py` 4 用例（no_candidates / published / idempotent / crash→errors>0）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_knowledge_intake_job_metrics.py backend/tests/test_intel_extraction_job_metrics.py -q` → **8 passed**（新增 4 + intel 4）。
  - `.venv/bin/python -m pytest backend/tests/test_knowledge_intake_service.py -q` → **8 passed**（服务层无回归）。
  - `.venv/bin/python -m pytest backend/tests/ -k "scheduler or job_registration or instrument or feature_gates or maintenance" -q` → **132 passed, 5277 deselected**。
  - `ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_knowledge_intake_job_metrics.py` → All checks passed。
  - `generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）。
- **潜在风险**: ① 全量后端 pytest 未复跑（本轮定向 132 + 20 passed；本机 sandbox-exec 18 项为既有环境限制，非回归）；② 独立只读 reviewer 复核待派（结论未出前不宣称收口）；③ A5 三个供给型 job 现已全部可观测，但「连续零产出→告警」的守卫（检测面）尚未建，仅保证产出字段落库可见。
