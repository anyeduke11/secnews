# F5 独立复核：V0810 易用性报告（修订版）

复核时间: 2026-11-30
复核方式: 无上下文只读复验
复核对象: `docs/V0810_USABILITY_ANALYSIS_REPORT.md`（修订版）5 条关键事实断言
证据原则: 只凭仓库源码/配置/台账直接检查，不引用被审报告或任何审计/设计文档的结论

---

## A1 §2.1 场景出处（V0.8.10_PRD.md §2 L63-69 五场景 + 权威 PRD §6.1 L599-601 日常流）

结论: **成立**

命令与输出:
- `Read docs/v0.8.10/V0.8.10_PRD.md L50-84`：§2「用户画像与核心场景」L61「一天的工作节奏（v0.8.10 支撑视角）」，L63 表头 `| 场景 | 动线 | v0.8.10 支撑 |`，L65-69 恰为五行场景：**晨检**(L65)、**情报确认**(L66)、**知识沉淀**(L67)、**建议处置**(L68)、**盯守与复盘**(L69)。与报告 §2.1 表五行逐一对应。
- `Read docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md L585-615`：L597「## 第6章 操作流分析」、L599「### 6.1 日常流」、L601 正文「用户查看门禁后的资讯摘要，选择需要处理的类型，确认 AI 预填内容，进入案件队列，处理案件并验收成果。」——与报告「日常流」行动线一致。
- 佐证报告修订注（「权威 PRD 第 6 章实为日常流/周期流/配置流三流，无晨检」）：L599/L603/L607 确为 6.1 日常流 / 6.2 周期流 / 6.3 配置流；`Grep 晨检 docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → **0 匹配**。

---

## A2 §1.1 台账总计 155 项、分布 已交付117/部分22/偏差5/未覆盖10/无法判定1

结论: **成立**

命令与输出:
- 独立解析 `docs/v0.8.10/V0810_PRD_FEATURE_INVENTORY.md`（内联 python3，未落盘脚本）：行识别 `^\|\s*[A-Z]{2}-\d+\s*\|`，按未转义竖线切列 `re.split(r'(?<!\\)\|', line)` 正确处理 `\|` 转义，取第 4 列为状态。
- 复算结果：`total rows: 155`、`dup ids: []`（12 张明细表，表头位于 L49/66/84/97/115/129/157/174/201/222/242/251）。
- 状态分布：`{'已交付': 117, '部分实现': 22, '存在偏差': 5, '未覆盖': 10, '无法判定': 1}` —— 与报告总计行完全一致。
- 分域抽验（全部与报告 §1.1 逐行一致）：SH 12=10/0/2/0/0、FE 13=12/1/0/0/0、IN 8=5/2/1/0/0、KL 13=12/1/0/0/0、AD 9=9/0/0/0/0、EX 23=15/6/1/1/0、WF 12=10/1/0/1/0、AI 22=12/4/0/6/0、GW 16=13/2/0/1/0、ST 15=12/2/1/0/0、MG 4=1/2/0/1/0、UI 8=6/1/0/0/1。
- 台账自带汇总表（L27-40）与明细复算一致，无内外矛盾。

---

## A3 §2.4 WorkflowOverviewPanel 三态齐备（L152/L154-158/L160-164）+ OrgProfileCard「无显式 loading 分支」有 error(L129)/empty(L192)

结论: **不成立**（WorkflowOverviewPanel 部分成立；OrgProfileCard「无显式 loading 分支」被源码推翻）

成立部分命令与输出:
- `Read frontend/src/components/sentinel/workflow/WorkflowOverviewPanel.tsx L140-175`：
  - loading：L152 `{loading && <div data-testid="workflow-loading" ...>加载中…</div>}` ✅
  - error：L154-158 `{error && (<div data-testid="workflow-error" role="alert" ...>加载失败：{error}...)}` ✅
  - empty：L160-164 `{!loading && !error && isEmpty && (<div data-testid="workflow-empty" ...>暂无工作流数据，可先同步 SLA 或生成日报。...)}` ✅
- `Read frontend/src/components/settings/OrgProfileCard.tsx`：error L129 `{error && <p ... role="alert" ...>{error}</p>}` ✅；空态 L192 `暂无画像, 先新建一条以启用场景化建议。` ✅。

不成立部分（反证）:
- 复现命令: `Read frontend/src/components/settings/OrgProfileCard.tsx L41-59, L189-192`
- 实际输出:
  - L42 `const [profiles, setProfiles] = useState<OrgProfile[] | null>(null);`（null = 未加载哨兵）
  - L189-190 `{profiles === null ? (` / `<p className="st-raildesc">载入中…</p>`
- 判定: L189-190 即显式 loading 分支（首帧渲染「载入中…」），报告 §2.4 表「⚠️ 无显式 loading 分支」失实。准确表述应为「无独立 `loading` 布尔 state，改用 `profiles === null` 哨兵分支」。
- 影响: 报告「三态覆盖 4.5/5」应为 **5/5**（OrgProfileCard 三态实际齐备）；§2.4 结论行与 §5.2 中据 4.5/5 得出的表述需相应修正。不改变其余四维结论。

---

## A4 §四 CaseQueuePanel 已挂 /action（SentinelActionPage L270 附近，blocked 置顶 limit 50）

结论: **成立**

命令与输出:
- `Read frontend/src/components/sentinel/SentinelActionPage.tsx L245-292`：L269 注释 `{/* R1 补挂 (2026-11-18): v1.0 能力区块 · Case 队列 (blocked 置顶, → /cases/:id 研判) */}`，L270 `<CaseQueuePanel />`。挂载点存在且行号吻合「L270 附近」。
- `Read frontend/src/components/v1/panels/CaseQueuePanel.tsx`：
  - L28 `listCases({ status: ['blocked'], limit: 50 })` —— 请求含 blocked 状态、limit 50 ✅
  - L29 `listCases({ status: ['open', 'in_progress'], limit: 50 })`
  - L34-37 `rank = (s) => (s === 'blocked' ? 0 : ...)` + `.sort(...)` —— blocked 置顶 ✅
  - 组件头注释 L4-5 亦声明该数据契约。

---

## A5 execute_plan 零生产调用方 + workflow_sla_tick 已不受 agent_engine gate 控制

结论: **成立**（两个子断言均成立）

子断言 1（execute_plan 零生产调用方）命令与输出:
- `Grep execute_plan /Users/duke/Documents/hotspot`（全文件类型）→ 8 个文件：
  - 文档/台账 4：`docs/V0810_USABILITY_ANALYSIS_REPORT.md`、`DEV_LOG.md`、`docs/devlog/archive-DEV-0392_DEV-0074.md`、`docs/v0.8.9/V0.8.9_IMPLEMENTATION_PLAN.md`
  - 测试 1：`backend/tests/test_execution_runner.py`
  - execution_runner 包内 2：`runner.py` L202 `def execute_plan(` 定义、L438 包内 `execute_and_settle` 调用、L463 `__all__` 导出；`__init__.py` L7/L15 re-export
  - `backend/config/__init__.py` L134 仅为注释（「关闭时 execute_plan 直接拒绝」），非调用
- 前端（*.ts/*.tsx）零命中。包外无任何 import 或调用点 → 零生产调用方成立。

子断言 2（workflow_sla_tick 脱离 agent_engine gate）命令与输出:
- `Read backend/extensions/__init__.py L87-104`：`EXTENSION_JOBS["agent_engine"] = ["intel_extraction"]`，L102 注释「workflow_sla_tick 已移出 (2026-11-30 DEV-0439): 确定性 DB 计算无引擎依赖, 归 core 无条件」→ 明细表中无该 job ✅
- `Read backend/scheduler/jobs/workflow_sla.py`（全文 40 行）：`workflow_sla_tick_job` L16-26 仅 lazy import `sla_tracker_service` 并 `sync`/`evaluate`，**无** `is_extension_enabled('agent_engine')` 或任何 gate 自查 ✅
- `Read backend/scheduler/scheduler.py L609-626`：`_register_workflow_jobs` L612-618 无条件 `add_job(id="workflow_sla_tick")`，L611 注释「core 无条件 … DEV-0439 移出 gate」✅
- 旁证: `backend/tests/test_sla_tracker_service.py` L243 `test_workflow_sla_tick_job_runs_with_gate_off` 存在。

---

## 总结

| 断言 | 结论 |
|------|------|
| A1 场景出处 | 成立 |
| A2 台账 155/117/22/5/10/1 | 成立 |
| A3 三态核查 | **不成立**（OrgProfileCard L189-190 有显式 loading 分支「载入中…」，其余行号均准确） |
| A4 CaseQueuePanel 挂载 | 成立 |
| A5 execute_plan 零调用 + SLA 脱 gate | 成立 |

**4 成立 / 1 不成立 / 0 无法判定**

唯一翻案点为 A3 的 OrgProfileCard loading 子断言：属报告 §2.4 表格与「4.5/5」结论的事实性错误（应为 5/5），不动摇报告其余四维结论与 §四 重评主线。建议修订 §2.4 该行及对应结论后即可视为与源码一致。
