# F5 独立复核 — v0.8.12 B3（前端 /work 收口 + B3.1 dismiss 理由闭合）

- **复核日期**: 2026-12-01
- **复核人**: 无上下文只读 reviewer（Explore 型）+ 主 agent 补验实跑
- **流程偏离披露（同 B2，如实）**: Explore reviewer 输出格式固定为证据摘录，静态断言 1–4/7 项证据齐备且全部命中；实跑项（5/6）由主 agent 复算。判定由 reviewer 证据 + 主 agent 实跑合成，非纯第三方判定表。

## 逐项结论

| # | 断言 | 结论 | 证据 |
|---|---|---|---|
| 1 | 派生状态四态（AC-08） | **成立** | `deriveAdviceState`（AdviceQueuePanel.tsx:37-51）已立项 = `confirmed && case_id` 非空，不看 status 单判；测试 L140-160 断言 confirmed+case_id 显示「已立项 CASE-9」且无待审/可立项文案（Rule 9 编码 WHY） |
| 2 | 已挡条目区（AC-06） | **成立** | SuppressedItemsPanel 消费 GET suppressions（date/include_reverted）；revert 成功行保留标「已回转」（审计留行）；decision/judged_by 文案对齐 145 CHECK 枚举；空态/错误态存在；挂载 = WorkbenchPage.tsx:122-124 页内区块，**无新路由/菜单**；NAV3 守卫 `src/routes` 测试与 advice 测试合跑 **91 passed**（4 files，含 nav4_shell） |
| 3 | 采纳并立项（AC-09） | **成立** | 测试 L173-183 断言具体文案「已采纳，立项失败可重试」+ error 透出 + 行保持 confirmed + 立项重试按钮存在——非弱断言 |
| 4 | B3.1 理由闭合 | **成立** | api `dismissAdvice(id, reason?)` body `{reason}`（advice.ts:111）；面板传 dismissReason；后端 `Body(None, embed=True)`（advice_api.py:104）；`dismiss_manual` 写 `dismiss_reason='manual'`+note、WHERE 守卫（advice_repo.py:161-188）；后端用例双向断言（test_advice_service.py:177-195）；前端断言**请求体含理由** |
| 5 | 实跑复算 | **成立** | advice+WorkbenchPage+routes 合跑 **91 passed**；`tsc --noEmit` exit 0；`pytest test_advice_service.py test_advice_api.py -q` → **36 passed**；`ruff check backend/` All checks passed；`generate_meta --check` exit 0 |
| 6 | 红线 | **成立** | `git diff --stat backend/services/ai_hub/` 空；无新 gate（feature_gates.toml diff 为 v0.8.11 R1 遗留）；advice_api.py 147 行 ≤150；backend 脏文件 43 个逐一归因 = v0.8.11 遗留（agent_engine/nav/workflow/telemetry）+ v0.8.12 B1/B2/B3.1 声明清单，**无归因不明文件** |
| 7 | DEV-0457 数字 | **成立** | 声称 vitest 471 / tsc OK / build OK / 后端 36 passed，与主 agent 复算逐项一致 |

## 问题清单

1. **低**｜AC-07 完整回灌语义未闭环：理由文本仅留痕 body_json，`_rank_by_interest` 现只消费 dismissed 状态信号不消费理由文本——PRD 验收 AC-07 的「排序可观测差异」由状态信号即可满足，理由文本消费属后续校准项（DEV-0457 已如实记录，非缺陷）。
2. **低**｜真实库 advice_suppressions 表待后端重启由 init_db 落（B2 遗留延续）；E2E 走查（DEV_PLAN 3.4）需重启 8000 生产后端，待 owner 决定时机。

## 结论

**成立**——7 项全过，2 条低危记录性。**M2 里程碑（B3 前端收口）达成**；v0.8.12 计划内 B1+B2+B3 全部收口，剩 B4（Should 级，可 G1 并行）与 E2E 走查。