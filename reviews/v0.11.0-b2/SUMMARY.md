# v0.11.0 B2（行链贯通）复核 SUMMARY

> 批次范围：FR-4 研判队列批量处置（`59b3a7d6`）· FR-5 审批一屏（`68c9e1e6`）·
> FR-6 机制面（`b08d84b7`）· 复核回改（`bd53892d` / `df6e906f` / `efbe6110` / `d971c8c3`）
> 流程：R1 双视角无上下文 reviewer → 逐条处置 → R2/R3 复验（反证 + 变异实验）
> 结论口径：只用「成立 / 不成立 / 无法判定」

## 轮次一览

| 轮 | reviewer | 视角 | 结论 |
|---|---|---|---|
| R1 | a962ded29f8de89c（无上下文） | 向后兼容/消费面/门禁 | 基本成立；P1 backfill 漏标 auto 为实质缺口 → bd53892d 修 |
| R1 | a235399070ede1b4d（无上下文） | 链正确性/状态机 | 正向链五面成立；**失败态/终态派生不成立**（P1 阻断+P2/P3/P5/P6）→ df6e906f 修 |
| R2 | a3007a2faa38cfa94 | 兼容兑现复验 + 全 HEAD 门禁复扫 | P1-P6 **兑现成立**（含守卫突变实验×2）；三笔待办 → efbe6110 |
| R2 | a19d89fe0a072e776 | 链修复反证复验 | 主体成立；残留 3 笔（⑤步门/P6 钉值/DEV 交叉）→ d971c8c3 |
| R3 | a19d89fe0a072e776（续） | 三笔收口快验 | **三项全部成立；B2 链视角收口线达标**（21 断言 + 变异 M6'/M7） |

## 验收对账（PLAN §3 / PRD §5）

| 验收项 | 状态 | 依据 |
|---|---|---|
| FR-4 draft 积压 <30% | 🕐 观察窗 | before=42（12-13 00:53 起窗）；批量端点+队列 UI 已上线 |
| FR-4 确认→建议端到端 ≥3 例 | 🕐 观察窗 | tick 活化（画像 3 条），待窗满计数 |
| FR-4 循环日口径（自动不计入） | ✅ 成立 | status_source 列 + revert 保护（sweep 不覆写 human 件，R2 复验+M1 变异）|
| FR-5 单屏 ≤2 次人工跳转走全链 | ✅ 成立 | 六步内联零跳转（R1 兼容判定；空态最坏 2 跳）|
| FR-5 每步三态 + 审计留痕 100% | ✅ 成立 | 显示/门两侧终态一致（R2/R3 复验，M2/M3/M5/M7 变异钉住）；失败同样留痕 |
| FR-6 端点净减纪律 | ✅ 成立 | +2 flow −1 escalate（410），全仓无调用残留（R1/R2 双核）|
| FR-6 run tick meta 100% | ✅ 机制成立 | 活库 job_runs.meta_json 新轮次非 NULL（实测）|
| FR-6 budget 接线 | ✅ 成立 | 全链 run 行 budget=(8192,900)；COALESCE 防冲（R1 复算）|
| FR-6 drill 25/25 回归 | ✅ 成立 | v0810 4/4 + v0811 6/6（DEV-0545）|
| **FR-6 ≥1 条生产 run（活库）** | ⬜ 未完成 | 链依赖 LLM（③ 步）；探针仍超时（R1 风险既定态）。机制已被 test_full_chain 钉住，键=flow-* 与三件套口径就绪；待 LLM 恢复窗由 owner 走 /work 一屏产出（观察窗并行，两层制不阻断）|

## 门禁数字（HEAD=d971c8c3，两 reviewer 独立复跑一致）

- 后端全量 **5,133 passed / 5 skipped / 0 failed**（@456s/@525s/@528s 三跑同数）
- 前端 **125 files / 898 passed** · tsc 0 错 · ruff 净
- `generate_meta --check` OK：jobs 57 / collectors 19 / routers 83 / services 154 / core_routers 73 / migrations 157（编号至 160）/ MCP 21
- CI：`df6e906f` 全 job success；`d971c8c3` 在跑（本 SUMMARY 落盘时未回）

## 观察池（B2 沉淀，均已落 PROGRESS.md 对应行）

1. parity 存量 15 条 MISS（退役域表未清）→ B5 处置
2. 测试顺序污染既有债（feature_gates 注册表单例，596e8a92 前树同败）→ B14 工程债
3. V1Prototype.tsx:42 escalate 旧文案 → 随手批
4. `_ensure_material` SELECT→INSERT 并发 PK（单机单用户低概率，失败可自愈）→ 观察
5. `ExecutionPlanService.approve` 无信封 CAS（既有债）→ FR-9 批评估
6. DEV-0548 文件清单未含 d971c8c3/efbe6110 哈希（粒度）→ 下批登记时并正

## 判定

**B2 代码面收口成立**（观察窗项与 FR-6 生产 run 活库执行按两层制并行推进，
不构成收口阻断）。B3 依赖面已解锁：FR-4/5/6 链通 + 一屏可用。

---

## 更正（2026-12-13，spec 验收 §4.2 实证）

上表「FR-6 drill 25/25 回归 ✅ 成立」的**口径错位**：该行的复跑证据写的是
`drill_v0810_t3 4/4 + drill_v0811_t3 6/6`（红线演练本体），而 PRD FR-6 验收的
「drill 25/25」指 `scripts/drill_v090_v2.py`（溯源 `reviews/B-V2.md`）。
spec 验收 agent 于 HEAD=e1afaeb6 实跑 v090_v2 = **24/25**——唯一 FAIL 为
「B3 默认 AGENT_ENGINE_TOOLS=none」，根因是本机 `.env:31` 显式放开工具的环境
覆盖（`backend/config/__init__.py:27 load_dotenv` 注入，非代码回归；CI 无
`.env` 语境按 `supervisor.py:64 setdefault` 应回 25/25）。
**登记修正**：FR-6 drill 项当时判定依据应记「红线演练 10/10 成立；v090_v2
25/25 本体在 B2 收口时点未复跑」；v0.11.0 期的 25/25 成立与否以
无 `.env` 覆盖环境的复跑为准（收口命令：`env -u AGENT_ENGINE_TOOLS
.venv/bin/python3 scripts/drill_v090_v2.py`）。其余各行判定不受影响。
