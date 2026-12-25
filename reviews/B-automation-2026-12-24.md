**成立**（R2 复核：上轮唯一阻断项「24 次 ok」已在文档与 DEV_LOG 改为实测「8 ok + 1 failed」，经只读 SQL 复算一致；crash→failed 语义修复经端到端复现证实；A1–A6 全部成立，无新阻断项。详见文末「R2 复核」节。）

> 复核范围：HEAD `6cdaf612` + 未提交工作树。只读文件、只跑只读命令/定向测试；活库 `file:backend/hotspot.db?mode=ro`；未写任何文件（除本复核文件）、未 commit、未写活库。
>
> 说明：下方「R1 断言表」保留上轮原始结论（A5-d 当时「不成立」），R2 已在该节登记处置与复验，故顶部总判以 R2 为准。

## 断言表

| 编号 | 断言 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|---|
| A1 | `intel_extraction_job` 所有退出路径返回 dict，且业务逻辑未变（对比 HEAD 仅新增返回值） | 成立 | `git diff HEAD -- backend/scheduler/jobs/maintenance.py` | 4 条退出路径全返回 dict：背压 `return metrics`(outcome=queue_full)、正常末尾 `return metrics`(extracted/no_candidates)、异常 `except` 后 `return metrics`(crashed)。HEAD 版本仅 1 处裸 `return`（背压）+ 隐式 None；diff 中候选选取(`list_hotspot_candidates`)、`create_draft_from_hotspot`、`conf>=auto_conf` 门槛、confirm 调用**逐行未动**，只加 metrics 赋值。 |
| A2 | `@instrument_job` 在 job 返回 dict 时写入 `job_runs.meta_json` | 成立 | `sed -n '100,140p' backend/scheduler/jobs/_runtime.py`；`sed -n '62,88p' backend/observability_records.py`；`sed -n '199,211p' backend/scheduler/scheduler.py` | `_runtime.py:127` `finish_job_run(..., meta=result if isinstance(result, dict) else None)`；`finish_job_run` 把 meta dump 到 `meta_json`（≤2000 字）。本 job 未挂模块级装饰器，由 `scheduler._ensure_run_records` → `ensure_instrumented(job.func, "intel_extraction")` 补包，故确实落表。 |
| A3 | 新测试 3 passed，且是「能失败」的守卫（回退成 `return None` 必失败） | 成立 | `.venv/bin/python3 -m pytest backend/tests/test_intel_extraction_job_metrics.py -q`；+ 负例驱动（monkeypatch 把 job 换成 `return None` 重放三用例） | 正向 `3 passed in 0.68s`。负例：`test_no_candidates...` → `AssertionError: job 必须返回 dict 才能落 job_runs.meta_json`；`test_extracted...` / `test_queue_full...` → `TypeError: 'NoneType' object is not subscriptable`。三例在回退下**全部失败** → 守卫可失败。 |
| A4 | 无回归：`test_intel_service.py` 通过；ruff clean | 成立 | `.venv/bin/python3 -m pytest backend/tests/test_intel_service.py -q`；`.venv/bin/python3 -m ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_intel_extraction_job_metrics.py` | `17 passed in 3.30s`；`All checks passed!`。额外：`test_intel_extraction_job.py`+`test_advice_auto_tick.py`=31 passed、`test_pusher_chain_e2e.py`=3 passed（其余调用方只 `await`、忽略返回值，无破）。 |
| A5-a | `scripts/` 下 `check_*`/`audit_*` 合计 23，仅 7 接入门禁，16 孤儿 | 成立 | `ls scripts/check_*.py scripts/audit_*.py \| wc -l` + 对 ci.yml/pre-commit/hooks/scheduler 逐个 grep 脚本名 | 计数 23 ✓（scripts 顶层 .py 共 130）。接入 7：`check_ci_workflows`(pre-commit)、`check_docstrings`(ci+hooks)、`check_graph_schema`(ci)、`check_prose_numbers`(ci)、`check_retention_decay`(ci)、`check_temp_db_sizes`(ci)、`check_warm_refs`(ci)。孤儿 16：`audit_dead_source_triage`/`audit_interest_hit_rate`/`audit_interest_recalibration`/`audit_network_paths`/`audit_practice_domain_sample`/`audit_quality_gates`/`audit_source_value`/`audit_zero_consumption_endpoints`/`check_devlog_coverage`/`check_endpoints`/`check_frontend_dead_modules`/`check_practice_domain_lexicon`/`check_router_fragmentation`/`check_source_fetch`/`check_v1_endpoint_parity`/`check_workstation_runtime`。 |
| A5-b | `check_graph_schema`/`check_retention_decay` 断言 gitignored 的 `llm-wiki-2.0/*.json`，干净 checkout 走 missing→pass（死门） | 成立 | `git check-ignore -v llm-wiki-2.0/graph.json llm-wiki-2.0/retention.json`；读两脚本 main() 的 missing 分支 | `.gitignore:78 llm-wiki-2.0/` 命中两文件。两脚本均 `if not PATH.exists(): print("SKIP: ... 通过"); return 0` → 干净 checkout 无文件即 exit 0（死门）；本地有残留数据则必红（`FAIL: graph.json schema 不合法 (165 nodes/5864 edges)`、`FAIL: retention 健康度 0/4149 >0.7`）。 |
| A5-c | `check_v1_endpoint_parity` 检查已退役的 `skill-registry`/`codegarden`/`dsh` | 成立 | `.venv/bin/python3 scripts/check_v1_endpoint_parity.py`；`ls backend/api/ \| grep -iE 'skill\|codegarden\|dsh'` | `58/73 端点已注册`，缺失 15 条全为 `codegarden`(4)/`skill-registry`(10)/`dsh/health`(1) + 1 条 `/api/trends`。`backend/api/` 无对应文件；`backend/extensions/__init__.py:35,54` 注明 dsh/codegarden/skill_registry 已退役。脚本 `exit=1`。 |
| A5-d | 活库：`intel_extraction` 近 3 日多次 ok 但 `intel_items` 自 12-17 无新增、`meta_json` 全空 | R1：**不成立**（数字错）→ R2：**成立**（已修，见 R2 §1） | `sqlite3 mode=ro`：按 status/日期计数；`SELECT MAX(created_at) FROM intel_items`；`COUNT(*) WHERE job_type='intel_extraction' AND meta_json!=''` | R1 实测：`intel_items` 最大 `created_at=2026-12-17T12:48:32`，之后零新增；`intel_extraction` 历史 `meta_json` 非空行数 = **0**；但窗口实际 **ok=8**（+1 failed +1 missed），非 24。R2 复算文档已改为「8 ok + 1 failed」且与活库一致。 |
| A5-e | LLM 通道 pi 近 7 日成功率 ≈92.5% | 成立 | `sqlite3 mode=ro`：`SELECT COUNT(*), SUM(ok) FROM llm_usage_log WHERE provider='pi' AND occurred_at>=datetime('now','-7 day')` | 实测 2831/3059 = **92.55%**，与「≈92.5%」一致（-8d 为 86.18%、-6d 为 98.74%，窗口选 7d 合理）。 |
| A6 | 文档诚实区分「已验证/仅开发/推断」；§3 只描述真实的 1 项、§4 覆盖计划所有未做项 | 成立 | 读 REVIEW §0/§3/§4/§5 + 计划 Task 表 | §3「已落地」仅 1 项（intel_extraction metrics），状态标 ✅已验证，与我实测一致；§4 未落实 6 行恰好覆盖计划 A1/A2/A3/A4/A5/A6/A7 全部 7 个 Task（无遗漏、无「把未做写成已做」）；§5 明确登记「全量 pytest 未复跑」「16 孤儿未逐个复跑」。**唯一瑕疵**：§1.4 与 DEV-0591 把「24 次 ok」当作实测写入（实为 8）。 |

## 阻断项（R1 结论，已在 R2 清除）

1. **「`intel_extraction` 12-22~24 共 24 次 ok」这一实测数字不成立**。活库实为 **8 次 ok**（+1 failed +1 missed，共 10 行）。同句出现在 `docs/audit/AUTOMATION_REVIEW_2026-12-24.md` §1.4 表 与 `DEV_LOG.md` DEV-0591「问题描述」。属「声明为实测、但实际未实测/记忆补全」，违反记录协议「测试验证必须是实测输出」。**修法**：改为「12-22~24 共 8 次 ok（另 1 failed/1 missed）」或按真实窗口重述；结论（ok 但零产出、meta 空）不受影响，仍成立。

> **R2 处置**：已清除。文档与 DEV_LOG 均改为「8 ok + 1 failed」，只读 SQL 复算一致；该条不再阻断。

## 非阻断备注

- **hourly job 记录严重缺失（值得另立议题）**：`intel_extraction` 设计为每 1h，但 3 日窗口仅落 10 行、全表该 job 仅 53 行；缺失的 run 既非 ok 也非 missed 记录——job_runs 观测本身存在漏记面（可能是调度未启动/进程空窗）。这与本评审「运行事实信号」主题同源，建议纳入计划 A5。
- **「crashed」可观测但恒 ok 存疑（观察项）**：异常路径 `outcome='crashed'` 但函数正常返回 dict，`@instrument_job` 只看是否抛异常（`errors` 键）→ `crashed` 的 run 在 `job_runs.status` 仍记 `ok`。修复未破坏现有行为，但「崩溃 vs 正常」在 status 列仍不可区分，靠 meta 的 outcome 值补，建议 A5 扩面时统一约定。
- **文档 §0/§1.2 对 F-01/F-06 因果的归因属推断**：文档已用「这正是……的直接原因」措辞，但未附可复现的机制实验；建议标「推断」或补一条最小复现，以免被后续引用为既成事实。
- **A5-d 的结论方向正确**：即使 ok 计数写错，核心事实（job ok、`intel_items` 12-17 后零新增、meta 全空）经只读 SQL 完全证实，修复动机成立。
- **复跑一致性**：`check_graph_schema`/`check_retention_decay`/`check_v1_endpoint_parity`/`check_devlog_coverage` 本地均 FAIL，与 DEV-0591「本地 FAIL、属既有卫生问题」描述一致。

---

## R2 复核（2026-12-24 回改复验）

**总判：成立。阻断项 0。**

### 1. 阻断项修复（数字对齐活库）

- 只读 SQL（`job_id LIKE 'intel_extraction%'`，`started_at` 落在 2026-12-22..24）：**ok=8，failed=1**，合计 9 行；`job_type='intel_extraction'` 口径另含 1 条 `missed`（job_id 前缀为 `missed-intel_extraction-…`，故不匹配 `intel_extraction%`）。
- 文档 `AUTOMATION_REVIEW_2026-12-24.md:49` 与 `DEV_LOG.md` DEV-0591「问题描述」现均为「12-22~24 窗口 job_runs 8 ok + 1 failed」，与实测一致 → **成立**。
- 残留机制事实复算：`intel_items` 最大 `created_at=2026-12-17T12:48:32`（12-17 后零新增）；`intel_extraction` 历史 `meta_json` 非空行数=0（ok 轮全空）→ 成立。

### 2. crash→failed 语义修复

- 源码：`maintenance.py` 异常分支 `metrics.update(outcome="crashed", errors=1)`；`_runtime.py:111-114` `errors = result.get("errors") …; if errors: ok=False; error_msg=f"{errors} sub-errors"` → 经 `finally` 的 `finish_job_run(ok=ok,…)` 落 `status=failed`。
- **端到端最小复现**（临时库 + 真实 decorator + 崩溃 job，未写仓库/活库）：返回 `{'outcome':'crashed','errors':1}`；`job_runs` 落 `status=failed`、`error='1 sub-errors'`、`meta_json` 含 `"errors": 1` → 证明确实记 failed，不再「crashed 仍 ok」。
- 第 4 个测试：`test_intel_extraction_job_metrics.py` **4 passed**（`.... [100%] 4 passed in 0.67s`）；且可失败——把 crash 分支改成「吞异常返回 dict 但不带 errors」后该用例 FAILED（GOOD）。

### 3. 计划 A8（漏记面）入册

- `docs/superpowers/plans/2026-12-24-automation-remediation.md:76` 确有 **A8 — job_runs 覆盖/漏记面核查（reviewer 提出）**：做什么（核查调度频次 vs job_runs 行数差，定位漏记或确认低频）、验收（给出频次差；漏记则定位修、低频则确认意图）、不要（未定位根因前不改调度频率）。内容合理、与实测（全表 53 行 / `intel_extraction%` 51 行 / 窗口 10 行）一致。
- A5 已补「异常路径必须 `errors>0`」教训（计划 A5 节「附带教训（本轮实证）」）→ 成立。

### 4. A1/A2/A3 仍成立（无夹带业务逻辑变更）

- **逻辑行级 diff**（剔除注释/docstring 后对比 HEAD）：仅新增 `metrics` 初始化、背压分支 `metrics.update + return metrics`、正常分支 `metrics.update(...)`、异常分支 `metrics.update(outcome="crashed", errors=1)` 与末尾 `return metrics`，签名 `-> None`→`-> dict`。候选选取、`create_draft_from_hotspot` 调用、`conf>=auto_conf` 门槛、`confirm` 调用**逐行未动** → A1 成立，无新增业务逻辑改动。
- A2（decorator 写 meta）：`_runtime.py` dict→`finish_job_run(meta=...)` 路径未变，R2 端到端已落 `meta_json` → 成立。
- A3（可失败守卫）：原 3 例回退成 `return None` 仍全部失败（1 AssertionError + 2 TypeError）→ 成立。

### 5. 无回归

- `.venv/bin/python3 -m pytest backend/tests/test_intel_service.py backend/tests/test_intel_extraction_job.py backend/tests/test_advice_auto_tick.py backend/tests/test_pusher_chain_e2e.py -q` → **51 passed in 39.45s**。
- `ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_intel_extraction_job_metrics.py` → `All checks passed!`。
- A5 机械事实复跑：`scripts/check_*/audit_*` 仍 23 个；`check_v1_endpoint_parity` 仍 `58/73`；`llm-wiki-2.0/graph.json` 仍被 `.gitignore:78` 忽略 → 上轮 A5-a/b/c 结论不变。

### R2 非阻断备注

- `AUTOMATION_REVIEW` §4（未落实）仍列 A1–A7，未显式列 A8；但 §1.4 表已注明「→ 见计划 A8 漏记面」，溯源链不断，不构成阻断。若追求一致，可在 §4 补一行「job_runs 漏记面 → §A8」。
- 计划 A8 的「窗口仅 10 行（8 ok + 1 failed + 1 未完成窗口）」措辞：按 `job_type='intel_extraction'` 口径窗口确为 10 行（8 ok + 1 failed + 1 missed），数字正确；「1 未完成窗口」实指那条 `missed` 行，建议直接写「1 missed」以免误读（按 `job_id LIKE 'intel_extraction%'` 口径则只有 9 行，因 missed 行 job_id 前缀为 `missed-`）。
