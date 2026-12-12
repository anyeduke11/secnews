# B2 R1 复核 · 链正确性与状态机视角（无上下文 reviewer）

> reviewer: general-purpose agent a235399070ede1b4d（2026-12-13 01:15–01:31）
> 基线: HEAD=68c9e1e6 · 工作树 clean · 全程只读（复现脚本在 /tmp/review_b2/repro.py，tmp DB）
> 原文按 reviewer 返回内容整理存档；实现侧处置见文末与 SUMMARY.md

## ① 问题清单（reviewer 原文要点）

- **P1（阻断级，FR-4）** revert_auto 回退被 6h sweep 覆写：`intel_service.py:520-545`（revert→draft+human）× `jobs/maintenance.py:303-305`（sweep 对全部 draft 无差别 conf≥θ 再 confirm(auto)，不看 status_source）。复现 `repro.py R1`：`after next 6h sweep: confirmed auto ← 人工留痕被机器覆写`。PRODUCT_DESIGN §3.1「回退后进人工队列」与 revert_auto docstring「人工动作不可被机器撤销」落空。
- **P2（中，FR-5）** flow_state action done 集含不存在状态值 `completed`（`approval_flow_service.py:160`）；真实 7 态含 `succeeded`（`action_service.py:42-54`）。succeeded/failed 落 else → 误标 ready；「六步全绿」在真实生命周期末端不可达。复现 R2：`step4 = ('ready','succeeded')`。
- **P3（中，FR-5）** `_step_action` 对 rejected/cancelled/failed 返回 ok=True + 写 `flow.step4.action.done` 假成功留痕；⑤又 409「先完成④」→ 一屏死区。复现 R5：`advance(action) on rejected: True`，审计两条 done。
- **P4（低-中，FR-5）** action running-无-run（start 两步非原子残留）无自救：`approval_flow_service.py:275-284` × `action_service.py:284-296`。复现 R3 trap：`ActionConflictError … status=running (start requires approved)`。概率低，失败会留 failed 痕（正确面）。
- **P5（低，FR-5）** 展示/可达不一致三处：run 任意状态（含 failed）标 done（:164-167）；plan 信封 rejected ⑥标 ready 而 advance 必 409；judgment superseded/retracted 标 done 但 publish 只收 draft（`judgment_service.py:334`）。死分支：:148 `escalated`、:171 `submitted`（枚举无此值）。
- **P6（低，退役遗留）** `advice_service.py:245` confirmed 的 allowed_actions 仍列 `escalate`（端点已 410），响应契约滞后。
- parity exit=1 的 15 条 MISS 全为退役域存量 → 非本轮引入，成立为已知债。

## ② 独立复算数字

- 指定六文件：**62 passed / 0 failed**（approval_flow 8 · advice_api 5 · intel_api 8 · execution_plan 24 · run_auto_execute 14 · workbench_pilot_trial 3）
- 后端全量：**5,130 passed / 5 skipped / 0 failed @459.54s**（vs 记录 5,128——+2 同量级正偏差，非倒退）
- 前端触及目录：11 files **76 passed**；tsc 0
- meta --check OK（routers 83 / services 154 / migrations 157）
- budget 接线：全链 run 行 budget=(8192,900)；空信封不清旧值 ✓
- 六步链状态映射表（reviewer 独立读码）：见 P2/P3/P5 各条

## ③ 三态结论（reviewer 原文）

| 断言 | 结论 |
|---|---|
| 前置校验拦跳步 | 成立 |
| flow_state 三态与库内状态机一致 | **不成立**（P2/P3/P5） |
| advance 重复调用幂等不重复建行 | 成立 |
| idempotency_key 与 (action_id,attempt) 冲突 | 不成立（即无冲突） |
| revision CAS TOCTOU 无防护 | 不成立（服务内重读比对，冲突 fail-closed；ExecutionPlanService.approve 无信封 CAS 为既有债） |
| 失败路径落 audit_log、case_id 来源可靠 | 成立 |
| escalate 退役无调用残留 | 成立 |
| budget COALESCE 防冲 | 成立（MAX_TOKENS import 失败路径无实测用例） |
| test_approval_flow 钉住六步语义 | 正向成立，**失败态/终态全在盲区 → 判定不成立** |

总判定：P1+P2+P3 修复后再收口（不满足豁免线）。

## 实现侧处置（bd53892d 后续 R1 回改批）

| 项 | 处置 | 落点 |
|---|---|---|
| P1 | 修：sweep 循环 `status_source=='human'` 直接跳过（不确认/不归档/不计溢出）；回归 `test_reverted_rows_protected_from_backlog_sweep`（含对照组自动确认） | maintenance.py + test_intel_api.py |
| P2 | 修：action done 集改 `approved/running/succeeded`，新增 rejected/cancelled/failed→failed 分支；回归 `test_terminal_states_honest_mapping` | approval_flow_service.py |
| P3 | 修：`_step_action` 终局态抛 ApprovalFlowError「已终局」+出路指引；回归 `test_rejected_action_blocks_and_audits`（done 恰 1 次 + failed 留痕） | 同上 |
| P4 | 修文案（running 无 run → 明示「无公开补建端点，需运维直调 RunService.create_or_replay」）；机制本身系 action_service 既有非原子设计 → **进观察池** | 同上 |
| P5 | 修：run failed/cancelled/timed_out→failed；plan rejected→⑥failed + `_step_plan` 守卫；judgment superseded→done、retracted→failed + `_step_judgment` 守卫；删死值 escalated/submitted | 同上 + test_terminal_states_honest_mapping |
| P6 | 修：allowed_actions confirmed→`["adopt","dismiss"]`；同步 test_advice_service.py 钉值断言 | advice_service.py |
| 全量数字 | 记录值 5,128 vs 实测 5,130 的 +2 差额 → 本批收口时以新一轮全量为准刷新基线 | PROGRESS.md |
