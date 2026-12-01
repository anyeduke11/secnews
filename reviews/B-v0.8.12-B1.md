# F5 独立复核 — v0.8.12 B1（advice_suppressions + harness 口径）

- **复核日期**: 2026-12-01
- **复核人**: 无上下文独立只读 reviewer（Explore 型，仅只读命令），独立复算 migration/repo/写点/测试/harness/数据/retention/DEV_LOG/主 PRD diff 九项
- **落盘**: 主 agent（reviewer 未修改任何文件）

## 复核结论（原始）

**总体成立，第 9 项断言不成立 + 三项实现口径缺陷**：项 1/2/3/4/5/6/7 复算通过；项 8 定向 53 passed / ruff / generate_meta --check 与 DEV-0455 声称一致（全量 4902 以 collect-only 4907 交叉自洽，未复跑）；项 9 主 PRD diff 超出「仅数字同步」（含 NAV4→NAV3、agent_engine 默认开等 v0.8.11 漂移清偿，无新增能力承诺）。

问题清单：
1. **中**｜judged_by 误标：pilot 相关性 LLM 抛异常 → `selected=set()` → lambda 恒 False 不抛 → `advice_service` `blocked_by_ai` 保持 True → 落库 `judged_by='ai'`，AI 未答被记为「AI 明确判定」，污染 K5 抽检与 prompt 校准样本；无该路径用例
2. **中**｜K1 高估：harness `_item_decision` 以 `profiles=0` 单条件判 suppressed，混同三成因（AI 判无关 / 判定异常 / 无 active 画像），后两者不该入「AI 明确判定」分子
3. **低**｜K2 分母漂移：`advice_coverage` 用全部条目，PRD §10.1 定义为「参与判定条目」
4. **低**｜DEV_PLAN §5 要求 core 变更跑全开/全闭 gates 矩阵，DEV-0455 无留痕
5. **低**｜v0.8.11 全部 + v0.8.12 B1 均在工作树未提交，git diff 无法按批归因（批次硬约束禁 commit 的必然结果，记录性）

## 处置记录（同日均已完成）

| # | 处置 | 证据 |
|---|---|---|
| 1 | **已修**：`workbench_pilot_service.py` 三成因显式区分——判定异常经 `relevance_caller` 上抛 → advice_service except 路径 `blocked_by_ai=False` → `judged_by='literal_fallback'` + `reason_summary` 含「判定异常」；无画像走 no_profile 写点。`advice_service.py` 新增 `fallback_note` 区分字面兜底/判定异常文案。**新增回归用例** `test_relevance_exception_records_literal_fallback`（Rule 9：编码「AI 没说的话不得当成 AI 说的」） | 定向 `pytest test_advice_suppression/test_advice_service/test_pusher_chain_e2e/test_advice_auto_tick -q` → **32 passed** |
| 2 | **已修**：`_item_decision` 新增 `config_or_error` 桶（detail 带 `no_active_profile`/`judge_error` 标记即不入 K1 分子）；旧 n=30 数据无标记 → 维持启发式并在 `metric_notes.k1_caveat` 声明「基线 K1 为启发式上界」。分类函数 6 例离线验证通过；基线回放 full 仍 K1=1.0 / decisions 18+12 与报告 §2 一致 | 离线回放输出 `{'case':18,'suppressed':12,'config_or_error':0}`（无标记数据行为不变，新数据将精确） |
| 3 | **已修**：`advice_coverage` 分母改「advice 阶段未 skipped 条目」+ `advice_coverage_denominator` 字段 + metric_notes 注 | 同上回放 0.6 一致 |
| 4 | **已补**：`HOTSPOT_FEATURE_GATES='{"extensions":{"agent_engine":false}}'` 全闭矩阵跑 suppress/pusher/feature_gates 三文件 → **68 passed**，留痕见 DEV-0455 补记 | 本文件 + DEV_LOG |
| 5 | 记录性，无动作（禁 commit 为批次硬约束；提请 owner：收口批统一提交时按批切分） | — |
| 9 | 主 PRD diff 内容确认为 v0.8.11 已裁决漂移的文档清偿（gate 默认开 / NAV3 / 迁移数），非 B1 新增能力承诺；符合「单一权威 PRD 维护纪律」方向，予以追认 | git diff 复核 |

## 残余（如实）

- 全量 4902 未复跑（collect-only 4907 交叉自洽替代）；修复 1/2/3 后未再全量（改动面为 advice_service 文案分支 / pilot 闭包 / harness 分类函数，由 32 passed 定向 + 68 passed 矩阵覆盖）。
- 冒烟 K1 的 suppressed 判定在 B1 首跑（smoke_b1）时无成因标记，按 caveats 计为启发式；下一次全矩阵（G1 前）将产出精确分类数据。

## 结论

**处置后成立**——五项问题 4 项修复（含回归用例）、1 项记录性；批次可收口。