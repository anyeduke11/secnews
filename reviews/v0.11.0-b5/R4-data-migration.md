# v0.11.0 B5 独立复验 R4 — 数据操作与迁移回滚（回改轮，HEAD 34ce78d5）

- reviewer: 同 R1（无上下文只读视角：活库数据操作与迁移回滚正确性）
- 日期: 2026-12-13
- 复验对象: `e6863248..34ce78d5` 单 commit 回改（R1 的 F1–F8 处置）
- 方式: 独立复跑，非复读断言——沙盒三连跑卫生脚本、端到端 crash 探针、10 个 down 注记与 db.py 语义逐文件核对、活库只读重算、测试计数实测。活库未做任何写操作；除本报告外未修改任何文件。

## 三态结论总表

| 项 | R1 问题 | 本轮处置 | 复验结论 |
|---|---|---|---|
| F1 | errors 计数无写入方，真失败被吞 | 打标段 try/except 计 errors + commit 级 commit_failed + collect 崩溃分支返回 errors=1 | **已修复** |
| F2 | INFO 行 `fail_open=` 输出恒零 errors | 日志改读 `summary['fail_open']` 并加 `errors=` 字段 | **已修复**（残留观察见下） |
| F3 | 157 down 误恢复边界未声明 | 157 down 头补「边界 (R1 复核 F3)」注记 | **已修复**（注记事实核见下） |
| F4 | 文档 149 up | 改 156 up / 11 down / 合计 167 | **已修复** |
| F5 | 文档 24 passed | 改「单文件 13 / 四文件集 23」 | **已修复** |
| F6 | 「今日 94 ticks」措辞 | 改「近 7 日窗」+ 注明当日 0 tick | **已修复**（数字随窗漂移，见下） |
| F7 | schema_version 手工回滚陷阱无注记 | 10 个 *_down.sql 头补注记 | **已修复** |
| F8 | NULL 吞原因 / 快照覆盖 | COALESCE + 重跑带时间戳文件名 | **已修复** |
| — | 新问题 | — | **无阻断性新问题**；4 条轻微观察 |

## 逐项复验证据

### F1 已修复（端到端实测贯通）

1. **写入方存在**: `backend/services/info_filter_gate.py:313-336` 打标/写库段包 `try/except Exception → summary["errors"] += 1`（单条不中断，失败条不打标 → 下轮重判，自愈语义保持）；`conn.commit()` 同构 → `commit_failed`（:337-341）；`backend/scheduler/jobs/collect.py:509-512` 整函数崩溃返回 `{"errors": 1, "skipped_reason": "crashed", ...}`。
2. **探针实测**（不依赖仓库测试）: monkeypatch gate 整体抛 RuntimeError → `asyncio.run(post_ingest_semantic_filter_job())` 实返 `{'candidates': 0, ..., 'errors': 1, 'skipped_reason': 'crashed'}`；按 `_runtime.py:111-114` 语义 `bool(errors)=True → failed`。输出摘录：`crash path result: {...'errors': 1...} / wrapper would set failed: True`。
3. **契约下游健在**: `backend/tests/test_ops_runs.py:172-184`（errors>0 → status=failed + "N sub-errors"）实测 **19 passed**；`scheduler.py:209 ensure_instrumented` 确认该 job 走 wrapper。
4. **新用例**: `test_writeback_failure_counts_errors` 实跑通过（`pytest -k writeback` → 1 passed），断言 `judged==2 and errors==2`。
5. 语义注意（非缺陷）: 写库失败条目同时计 judged 与 errors——judged 表「LLM 判别成功」，errors 表「落账失败」，docstring（:232-237）已如实声明该口径。

### F2 已修复

`info_filter_gate.py:346-351`：`fail_open={summary['fail_open']} errors={summary['errors']}`，两值均正确取源；R1 指出的「真实 fail_open 无处输出」消除。**残留观察①**: INFO 触发条件（:344 `judged or rejected or errors`）仍不含 fail_open——全 fail_open 的 tick 在 INFO 日志面无输出行（meta_json 与 llm_usage_log 仍可见），属 P0-10「有判别量才 INFO」设计选择的延续，不算回改未净。

### F3 已修复（注记如实，附一条核证说明）

`157_..._down.sql` 头新增「边界 (R1 复核 F3)」：承认「已停用但 media_kind/status 非目标态」的历史手动停用行会被第 1) 段误恢复，并给出灾备前 `SELECT` 复核指引——与我 R1 复现的行为一致。注记断言「活库 2026-12-13 实测该类行 0」**无法被直接验证**（历史态不可回溯）；我的旁证：活库备份 `hotspot.db.bak-B3-20261206`（157 之前）中 13 个名单名 **0 行**、DEV-0533 标记 **0 行**——13 行系 12-06 后新进表（seed 落库即启用态），前提可信但不构成全窗证明。判定：修复成立（注记本为「如实声明」要求）；该子断言列为**观察**而非证据闭环。

### F7 已修复

- 10/10 down 文件均含注记，且逐文件机器核对 `WHERE version = '<stem>'` 的 stem **与该文件对应 up 的实际 stem 全部一致**（脚本比对 10/10 OK）。
- 与 `backend/repository/db.py:429`（`version = f.stem`）、:428（`if version in executed: continue`）语义吻合——R1 复现的「down 后 schema_version 仍记 151–160 → 重启静默跳过」陷阱，注记给出正确解法。
- **观察②**: 第 11 个 down 文件 `046_v1.7_lifecycle_down.sql` 无此注记（R1 F7 范围即「10 个新 down」，不判未修复，登记一致性观察）。
- down 文件改动经 diff 验证为**纯注释**（剔除 `--` 行后增量为空），不影响回归：`test_fr14_migration_down.py` 重跑 4 passed。

### F8 已修复（沙盒实测）

沙盒（活库副本 + 新脚本，/tmp，零接触活库）四连跑：
- run1 已处置态幂等：`pending=0`，0 变化；
- run2 翻转 resolved=0 重处置：id=1/319 各追加一次（marks=2 含首轮），**未翻转的 317 行未被触碰**（`WHERE resolved=0` 保护健在）；
- 快照不覆盖：首个孤儿写固定名，重跑新孤儿写 `fr14_aiscores_orphans_2026-12-13_rerun-20261213T083901.csv`，固定名文件原样保留（ls 证实双文件并存）；
- run4 dry 终态 `orphans=0 / pending=0` 幂等收敛。
- 附带发现：`kl_dead_letters.error_msg` 为 schema **NOT NULL** 列（pragma 实测 notnull=1）——R1 担忧的 NULL 吞原因场景在本 schema 本不可达，COALESCE 属纯防御性收紧，无副作用。

### F4/F5/F6 已修复（文档 vs 独立复算）

| 文档现值（更正后） | 我的独立复算 | 判定 |
|---|---|---|
| 156 up / 11 down / 167 文件 | `ls` 计数 156/11/167；generate_meta --check 通过 | 一致 |
| 单文件 13 passed / 四文件集 23 passed | pytest 实测 **13 passed** / **23 passed** | 一致 |
| 「近 7 日窗 94 ticks / 18 failed；当日 0 tick，最后一条 12-12 23:45」 | failed=18 不变；窗口现为 **96 ticks**（94→95→96 系滚动窗 + 今日新 tick 自然漂移，最后一条已非 12-12） | 口径修正成立；数字为测量时点记录，建议此类滚动窗数字标注「截至 XX 时点重算」 |

## 新问题清单

无阻断性新问题。轻微观察汇总：
1. `collect.py:488` 返回注解 `-> None` 与两条返回 dict 路径不符（注解漂移，ruff 未拦因非严格 typing）。
2. `046_down` 未同步 F7 注记（范围外一致性）。
3. 全 fail_open tick 的 INFO 日志静默（设计选择残留，meta_json 兜底）。
4. 文档 §② 新增「缺列后炸」一行中「runner 视该迁移已应用、静默跳过重放」正确，但补一句「若回滚后不打算重放（永久退役），也可保留版本行」会使指引更完整——吹毛求疵级，不登记。

## 结论

R1 提出的 F1–F8 全部处置**已修复**，其中 F1 经端到端探针 + 契约下游测试双重证实、F7/F8 经沙盒与机器比对实测；F3/F6 各附一条「注记断言不可完全回溯/滚动窗漂移」的观察性说明。未发现回改引入的新缺陷。数据操作与迁移回滚视角下，本轮 B5 可判定**成立**。
