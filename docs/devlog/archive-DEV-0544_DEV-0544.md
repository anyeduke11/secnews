# DEV_LOG 归档：DEV-0544 ~ DEV-0544

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 06:51 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0544] 2026-12-13 · v0.11.0 B1 R2 轮复核落盘与 N1/G1 连锁修复（pilot escalate 目标联动 + case_id 伴生修正）


- **时间**: 2026-12-12 23:55–2026-12-13 00:30
- **类型**: 复核闭环（R2 轮修订复验）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round2-recheck.md`（新增，R2 轮原始结论存档+处置表）, `reviews/v0.11.0-b1/SUMMARY.md`（追加 R2 轮结论/N1/G1/口径处置、观察池 +2）, `backend/services/workbench_pilot_service.py`（confirmed_ids 联动 + case_id 伴生修正）, `backend/tests/test_workbench_pilot_trial.py`（新增 3 用例）, `DEV_LOG.md`（DEV-0543 口径注记）, `docs/v0.11.0/PROGRESS.md`（基线/状态刷新）
- **问题描述**: R2 轮独立复验判「修订兑现成立」但留两条连锁——**N1（中等）**：DEV-0543 的 P2 修正让 pilot 对 trial 草稿跳过 confirm，但 action 阶段仍 `escalate(advice_ids[0])`；画像按 `created_at DESC` 迭代时首条若是 trial，escalate 抛 `is draft, only confirmed can be escalated`，本可立项的 confirmed 草稿被静默吞掉，全 trial 场景也报错而非显式留人工。**G1**：P2 修正零自动化测试，仅靠 reviewer 探针实证。另 R2 轮独立复算 DEV-0543 记录口径 +1（164→165、18→19，方向为少记非虚报）。
- **实现思路**（技术决策原因）:
  - N1 修法选「confirm 循环同步维护 `confirmed_ids`」而非「escalate 前重查状态」：循环里 confirm 成功即追加，零额外 DB 读，且 escalate 目标与 skip 决策同源单点，不会再漂移；无 confirmed 但有草稿 → `skipped detail=all_trial_pending_manual`（三态语义：skipped≠error，FR-3 低相关的定位就是留人工研判，pilot 不应制造假失败）。
  - advice 阶段 `artifact_id` 改 `(confirmed_ids or advice_ids)[0]`：有可立项草稿时展示/锚定已确认者，全 trial 时仍回锚草稿（徽标语义不变）。
  - **伴生修正**：新回归测试暴露 `res.case_id = escalate(...).get("id")` 恒取到**草稿主键**而非 Case 主键（escalate 返回回填后的草稿 dict，Case id 在 `case_id` 字段，advice_service.py:234/727 佐证）——属修复前既有语义错误，非本轮引入；改为 `.get("case_id")`。消费面核对：仅 `scripts/ablation_workbench.py` 统计 case_id 覆盖率，真实 Case id 只会更正确，无钉旧语义的测试。
- **核心变更**: pilot 链 escalate 目标改为 `confirmed_ids[0]` + 全 trial 显式 skip；`res.case_id` 语义修正；R2 轮报告落盘（存档 reviewer 原文，实现侧只加处置列）；DEV-0543 口径以复算数为准注记。
- **测试验证**（均本轮实测）:
  - 新增 `test_workbench_pilot_trial.py` 3 用例：混合（trial 在前 + confirmed）→ action=escalated、case_id=真实 Case ULID、trial 保持 draft 无 case_id、confirmed 回填 case_id；全 trial → skipped=all_trial_pending_manual 不报错、case_id=None；无草稿 → no_advice 不变（回归对照：修复前混合场景 action 必为 error）。
  - 单文件 3 passed；`test_workbench_pilot_trial + retry + test_advice_trial_tier` → **16 passed / 2.99s**。
  - 关联集 `-k "pilot or advice"` → **104 passed / 15.21s**（全绿）。
  - 全量后端 `pytest backend/tests/ -q` → **5,112 passed / 5 skipped / 496.22s**（5,109+3，零倒退）。
  - 守卫：`generate_meta --check` OK（7/7 文档）；workbench_pilot_service 436 行（<800）；ruff 干净。前端零改动，基线 123 files/886 passed 不动。
- **潜在风险**:
  - 全 trial 的热点在 pilot 链中 action 恒 skipped——按设计留人工（B2 FR-4 研判队列是其出口）；若观察窗内 all_trial_pending_manual 占比高，说明 relevance judge 过严，属 FR-3 阻断率指标监控范围。
  - `res.case_id` 历史演练 run 记录里存的可能是草稿 id（修正后新数据才真）；不回改历史 v1_runs（演练产物，非生产数据）。
  - R2 轮 nit（compute_live_state 直断、fallback_note 混合成因）入观察池/B2 顺带项，见 `round2-recheck.md` 处置表。
