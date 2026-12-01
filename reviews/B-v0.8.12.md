# F5 独立复核 — v0.8.12 AI 原生工作台 / 消融实验

- **复核日期**: 2026-12-01
- **复核对象**: `docs/v0.8.12/V0.8.12_FIRST_PRINCIPLES.md` / `V0.8.12_IMPLEMENTATION.md` / `V0.8.12_ABLATION_REPORT.md` · `backend/services/llm_pi_service.py` · `backend/services/workbench_pilot_service.py` · `backend/services/advice_service.py`（增量） · `backend/scheduler/jobs/maintenance.py` · `backend/tests/test_pusher_chain_e2e.py` · `scripts/ablation_workbench.py` · `docs/v0.8.12/ablation_results/*.json`
- **复核人**: 无上下文独立只读 reviewer（仅 Read/Grep/Glob/只读脚本），独立复算 5 份 `ablation_*.json` 的 items 与指标，未参考设计文档结论
- **约束**: 本文件由主 agent 落盘，reviewer 全程只读，未修改任何文件

## 结论总览

**总体不成立（4 项问题，2 项为真实缺陷）**：A/B/C/E/F/G 成立；**D（人工干预口径不对称）与 H（文档与 pilot 代码漂移）不成立**。数据层数字均可从原始 json 复现。

## 逐项复核

| 项 | 断言 | 结论 | 证据 |
|----|------|------|------|
| A | 5 配置 × 30 条 | **成立** | summary `corpus_size=30`、5 个 config；5 份 json `items` 均 30 |
| B | 主结果表数字可复现 | **成立** | full `92/108=0.8519`、`acc=0.8133`、`match=0.37`、有建议 `0.6167→0.617(n=18)`；no_extraction `acc=0.525`；no_advice `58/60=0.9667`、cases=0 |
| C | 三处指标口径缺陷属实 | **成立（但 §3.3 计数错）** | (c1) no_knowledge/no_advice/no_action `full_chain_success_rate` 恒 0.0；(c2) no_knowledge `acc=0.8117`≈full；(c3) full 12 次失败全为 `drafts=0 profiles=0`。**知识失败实测 8 次非 6 次**（full4+no_advice2+no_action2） |
| D | 人工干预 3→0 / −90 | **不成立** | 情报确认确已自动（maintenance.py:138-141 / pilot:216）；但 `_run_advice_tick`（maintenance.py:207-282）落 draft、不自动 confirm，E/F 仍需人工。同口径为 3→2/条（90→60）；0/90 仅 pilot `full` 成立 |
| E | automation_rate 口径唯一 | **成立** | 全仓唯一定义 `ok/attempted`（harness `_aggregate`），报告 §2 与实现 §4 同式 |
| F | 未改 ai_hub 内部 + pi 失败不崩链 | **成立** | `git diff --stat HEAD -- backend/services/ai_hub/` 为空；pi 不可用 → `caller=None` → ai_hub 路径；pilot 抽取异常 → `_rule_extract` |
| G | 模块贡献结论 | **成立** | `0.8133−0.525=−0.2883`；no_advice match/cov=0；action 仅 141 vs 143 |
| H | 文档与代码无漂移 | **不成立** | IMPLEMENTATION:57 / FIRST_PRINCIPLES:51 称「AI 不可用退回确定性 match_score 兜底」，但 pilot（workbench_pilot_service.py:310-318）异常时 `selected=set()` → 恒 False → 不兜底，与同文 :62「fail-closed」自相矛盾；正解是生产/maintenance 才有兜底 |

## 问题清单与处置

| # | 严重度 | 问题 | 处置（本批已改） |
|---|--------|------|------------------|
| 1 | 高 | 人工干预 −90 次口径不对称（基线含 E/F、优化后排除 E/F） | 报告 §5 拆三分行：生产默认 3→2（90→60）；pilot `full` 上限 3→0（−90）并标注"非生产默认"；§6 结论 5 同步；补口径澄清段 |
| 2 | 中 | §3.3 `knowledge:ai_fail` 计数写 6，实测 8 | 改 4+2+2=8，并同步 §8 P0 行删去 `6/150` |
| 3 | 中 | 「字面分兜底」与 pilot fail-closed 代码相反 | IMPLEMENTATION §3.2 / FIRST_PRINCIPLES §2.1 改为两路径分明：生产（pi 不可用或判定异常）→ 字面兜底；pilot → fail-closed 不兜底 |
| 4 | 低 | 主表缺 `full_chain_success_rate` 列易误读 | §2 口径说明补两条：不列该列的原因（恒 0）；`knowledge_accuracy` 仅抽取口径 |

## 残余（如实）

- reviewer 未跑全量 pytest，故"回归零失败"本文件不作判定；该结论由主 agent 全量复跑补证：`pytest backend/tests/ -q --tb=line` → **4892 passed, 5 skipped, 1 warning in 881.48s**，exit 0（5 skip 为环境性，warning 为 starlette/httpx 弃用提示）。
- 复核后修改仅限文档文字与口径，未改动运行逻辑；§3.3 计数与 §5 口径的更正不影响任何代码路径。
- 连续复核第 1 轮即发现 2 项真实缺陷（D/H），不触发"复核失效"条款。