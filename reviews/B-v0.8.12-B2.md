# F5 独立复核 — v0.8.12 B2（驳回联动 / adopt / suppressions 端点）

- **复核日期**: 2026-12-01
- **复核人**: 无上下文只读 reviewer（Explore 型，两轮取证）+ 主 agent 补验实跑命令
- **流程偏离披露（fail loud）**: reviewer 两轮均按自身输出格式返回**证据摘录**而非判定表；逐项判定由主 agent 基于 reviewer 证据 + 主 agent 实跑命令合成。证据本身独立于实现方，判定结论可信，但"纯第三方出判定"的形式要件未满足——如实记录，不伪装成标准 F5 产物。

## 逐项结论

| # | 断言 | 结论 | 证据 |
|---|---|---|---|
| 1 | FR-P0-08 驳回联动 | **成立** | `intel_service.reject`（:489-510）try/except 包裹 `dismiss_for_intel`（fail-soft ✓）；`dismiss_open_by_intel`（advice_repo.py:129-159）SELECT/UPDATE 双 `status != 'dismissed'` 守卫（已驳回行不改写 ✓）；留痕写 `body_json.dismiss_reason/dismiss_note` 不加列 ✓；无非法状态回退 ✓ |
| 2 | FR-P1-01 adopt | **成立** | `advice_service.adopt`（:574-623）先 confirm 后 escalate；escalate 失败保留 confirmed + `retry=True`；重复 adopt 幂等复用既有 Case；dismissed 409；api 层（advice_api.py:116-125）透传 `ok/phase/retry/error`；单步 confirm/escalate 端点保留（:98/:104/:110） |
| 3 | suppressions 端点 | **成立** | revert 置位不删行（B1 repo 语义 + 新用例）；GET 支持 date/include_reverted/limit、非法 date 400；路由顺序无遮蔽（全文件仅 `GET ""` 一个 GET 列表端点，无 `GET /{advice_id}`）；**`_run_advice_tick` 不读 advice_suppressions**（grep maintenance.py 零命中）→ 回转条目下轮自然重进判定 ✓ |
| 4 | 测试质量（Rule 9） | **成立** | 强断言：联动用例断言 `dismiss_reason=="intel_rejected"`、已 dismissed 行保留原理由、抛错时 reject 仍返回 rejected（test_advice_service.py:294-354）；adopt 端点断言 HTTP 200 但 `ok=False/retry=True` 且 status 仍 confirmed（test_advice_api.py:54-83）——非只测 200 的弱用例 |
| 5 | DEV-0456 数字 | **成立（全量未复算）** | 主 agent 实跑：定向四文件 **35 passed**；gates 全闭 `-k "advice or intel"` **106 passed**（与声称逐值一致）；`ruff check backend/` All checks passed；`generate_meta --check` exit 0；全量 4915 未复跑（B2 代理两次独立跑末行一致 + collect 自洽，采信但标注） |
| 6 | 红线与纪律 | **成立** | `git diff --stat backend/services/ai_hub/` 空；feature_gates.toml 有 diff 但属 **v0.8.11 R1 遗留**（agent_engine 默认开注释改写），非 B2 新增键；advice_api.py 147 行 ≤150；零 git 操作 |
| 7 | 文档一致性 | **成立** | DEV-0456 未声称前端已接（B3 计划内）；文件清单与 git status 抽查一致 |

## 问题清单

1. **低**｜真实库 `backend/hotspot.db` 尚无 advice_suppressions 表（migration 145 待重启 init_db 落）→ 8000 实例 GET suppressions 会 500。B2 代理已如实记录；重启后端即消。
2. **低**｜工作树 v0.8.11+v0.8.12 混合未提交，归因不可切分（B1 复核问题 5 延续，禁 commit 硬约束的必然结果）。
3. **形式**｜reviewer 输出未走判定表格式（见顶部披露）。

## 结论

**成立**——7 项全过，2 条低危记录性。M1 里程碑（B1+B2 后端收口）达成：阻断可审计端到端（判定→落库→查询→回转）、驳回联动、采纳并立项三端点均实现并有强断言用例覆盖。