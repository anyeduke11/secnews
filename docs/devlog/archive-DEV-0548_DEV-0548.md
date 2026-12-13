# DEV_LOG 归档：DEV-0548 ~ DEV-0548

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 08:36 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0548] 2026-12-13 · v0.11.0 B2 复核 R1 双视角回改（sweep 保护人工回退 + 终态映射诚实 + 文档数字清扫）

- **时间**: 2026-12-13 01:15–01:50
- **类型**: 复核回改（B2 双 reviewer R1 轮发现的处置，先例 DEV-0543/0544 单立条目）
- **关联文件**: commit `bd53892d`（兼容视角 P1-P6）+ `df6e906f`（链正确性 P1-P6）+ 本批 N1-N4（README.md / PROJECT.md / CLAUDE.md / `approvalModel.test.ts`）+ `reviews/v0.11.0-b2/round1-*.md`
- **问题描述**: R1 双 reviewer 判链的失败态/终态派生不成立（P1 revert_auto 被 6h sweep 覆写=阻断级；P2 action done 集用不存在值 `completed`；P3 rejected action 过闸假 done 污染审计；P5 run failed/plan rejected/judgment retracted 误标 ready/done；P6 advice allowed_actions 契约滞后 escalate）+ 兼容面 backfill 脚本自动确认漏标 source。
- **实现思路**: (1) sweep 循环开头对 `status_source=='human'` 直接 continue（不确认/不归档/不计溢出）——「人工动作不可被机器撤销」落为可执行分支，对照组 NULL 存量仍自动确认（不矫枉过正）；(2) 三态映射与库内真实状态机逐一对齐（action 7 态真值取 action_service、run 取 run_service._RUN_ALLOWED_ACTIONS、plan 信封 draft/approved/rejected），终局态在**显示与步执行两侧同步**改 failed/抛 ApprovalFlowError——只改显示不改 advance 会留「按钮可点必 409」误导；(3) P4（start 两步非原子的 running-无-run 残留）flow 层无法代偿，如实给运维指引后进观察池；(4) 守卫测试用「删除修复行→测试变红」的突变实验验证有效性（R2 reviewer 在 /tmp 副本实测两组形态均被抓住）。
- **核心变更**: 新增回归 5 用例（终态映射 1、rejected 阻断+审计计数 1、sweep 保护 1、其余见 bd53892d）；`_ensure_material` 幂等复用台账 hash；`approvalModel.test.ts` fixture 死值 escalated→confirmed+case_id；README services 138→154、PROJECT repo 数/迁移叙述、CLAUDE 51→50 repo 文件数清扫。
- **测试验证**（实测）: 后端全量 **5,133 passed / 5 skipped / 0 failed @456s**（R2 兼容 reviewer 独立复跑同数 5,133@528s）；前端 125 files / **898 passed**；tsc 0；`test_approval_flow` 10 passed；meta --check OK。
- **潜在风险**: 守卫为白名单制（清单外新增自动确认文件不会被捕获）——docstring 已自述约定，依赖 review 时补清单；parity 存量 15 条 MISS 观察池未动（B5 处置）。
