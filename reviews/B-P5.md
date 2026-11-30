# B-P5 独立只读复核（v0.8.10 阶段 P5「跟踪与理解」）

> 复核人视角：无前序上下文，仅凭仓库文件原文 + 自行复算。不采信交付总结结论。
> 复核日期：2026-11-29。除只读命令与本文件外未修改任何文件。

---

## ① 复核范围与命令清单

**权威依据（自行读取原文）**
- `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` P5 段（C1~C8、G4）
- `docs/v0.8.10/V0.8.10_PRD.md` §4.6、§8 P5（G4 三项）

**被复核实现文件（全部读全文或关键段）**
- 后端 service：`backend/services/workflow_service.py`、`sla_tracker_service.py`、`workflow_brief_service.py`
- 仓储：`backend/repository/workflow_sla_repo.py`、`workflow_brief_repo.py`
- 迁移：`backend/repository/migrations/143_p5_workflow_sla_brief.sql`
- API：`backend/api/workflow_api.py`；注册 `backend/api/_registry_extensions.py`、`backend/core/routers.py`
- 调度：`backend/scheduler/jobs/workflow_sla.py`、`backend/extensions/__init__.py`(JOB_TO_EXTENSION)、`backend/scheduler/scheduler.py`
- 测试：`backend/tests/test_workflow_service.py`、`test_sla_tracker_service.py`、`test_workflow_brief_service.py`
- 前端：`frontend/src/api/workflow.ts`、`frontend/src/components/sentinel/workflow/WorkflowOverviewPanel.tsx`(+`.test.tsx`)、`SentinelActionPage.tsx`
- 登记：`scripts/retention.json`
- 依赖只读核对：`case_repo.py`、`advice_repo.py`、`kpi_service.py`、`observability_alert_service.py`、`observability_query_service.py`、`ActiveAlertsBanner.tsx`、migration `082`/`142`

**实跑命令与结果（原样）**
```
.venv/bin/python3 -m pytest backend/tests/test_workflow_service.py backend/tests/test_sla_tracker_service.py backend/tests/test_workflow_brief_service.py -q
  → 15 passed, 1 warning in 3.78s

.venv/bin/ruff check <7 个 P5 文件>
  → All checks passed!

cd frontend && npx vitest run src/components/sentinel/workflow/WorkflowOverviewPanel.test.tsx
  → Test Files 1 passed (1) / Tests 5 passed (5)

cd frontend && npx tsc --noEmit
  → TSC_EXIT=0（无输出）

python3 scripts/generate_meta.py --classify backend/api/workflow_api.py
  → core（命中 core，exit 0）

git diff --stat -- backend/services/ai_hub/gateway.py backend/services/ai_hub/service.py
  → （空）
git status --porcelain -- <同上两文件>
  → （空）

只读库行类型（sqlite URI ?mode=ro, row_factory=sqlite3.Row）:
  SELECT * FROM intel_items LIMIT 1
  → type: Row / dict(row) ok: True / attr .id ok: False
```

---

## ② 逐项结论表（硬点 1~6）

| # | 硬点 | 结论 | 关键证据 |
|---|------|------|----------|
| 1 | P5 契约逐项对照 | **部分成立**（核心行为全部成立；4 处 shape/命名偏离 spec，见③） | 投影 8 段链（`PIPELINE_STAGES` 长度=8，测试断言）；漏斗三段 `_rate` 分母 0→`None`（`test_funnel...` 断言 `rate is None`）；积压四组 `pending_intel/pending_advice/open_cases/running_runs`；三类 SLA due 由 `created_at/updated_at + 档位` 推导（vuln: critical24/high72/medium168/low720/def168；obligation: PCI90/GDPR-隐私365/等保-MLPS180/数安180/缺省90；advice: emergency24/detection72/protection168）；日报 `next_period = MAX+1`；AI 失败首行 `FALLBACK_NOTICE`+`source="deterministic"` |
| 2 | `_chain` 对 Row/dict 安全性 | **成立**（附防御性建议） | `_chain` 对 hotspot/intel/knowledge/advice/run/artifact 一律经 `_row_dict`（`dict(row)`）归一为 dict；真实库 `intel_items` 行为 `sqlite3.Row`（`dict(row)` 可用、`.id` 不可用），已被 `test_workflow_service` 走真实 Row 路径覆盖。`case` 未归一化但 `case_repo.get()` 返回 Pydantic `CaseRecord`（属性访问 `.id/.title/.status/.created_at`），无误 |
| 3 | 红线 | **成立** | ai_hub `gateway.py`/`service.py` diff 与 status 均空（未改动）；`workflow_api.py` 122 行 ≤150；`WorkflowOverviewPanel.tsx` 与 `workflow.ts` 对 `#[0-9a-fA-F]{3,6}`/`rgb(`/`hsl(` 零命中；面板 `useState(false)` 默认折叠、`onToggle` 展开懒加载；`SentinelActionPage.tsx` 新增挂载区块=1（≤2）；无 `/workflow` 顶级路由（仅 `/action` 内嵌入） |
| 4 | 迁移与登记 | **成立** | migrations 仅 `143_p5_workflow_sla_brief.sql`（无重复 143）；`IF NOT EXISTS` 命中 7 次；`retention.json` 含 `workflow_slas`/`workflow_briefs`，均 `action=keep`/`recovery=evidence` |
| 5 | 测试是否验证意图 | **部分成立**（逾期去重用例不可失败，见③） | 三测试均 `autouse temp_db` 隔离首行生效；due 推导/幂等/close-reopen 断言可失败；「只提醒一次」用例第二评估 `reminded==0 & sse==0` 可失败；日报同日幂等 `created False`+同 period+仅一期，可失败；**但逾期「只告警一次/按 ref 去重」用例的 fake 告警不落库，第二次评估未断言 `stats2["alerts"]`，去重失效时该用例仍通过** |
| 6 | 实跑 | **成立** | pytest 15 passed / ruff All checks passed / vitest 5 passed / tsc exit 0 / classify=core，见① |

---

## ③ 问题清单

### 阻断（blocker）
- 无。G4 三项（投影可答、造逾期→overdue+告警落库、日报≥5 期）均已满足；红线全清；测试全绿。

### 建议（非阻断，按优先级）

**建议-高：SLA 逾期告警 `level="warning"` 不在观测告警枚举 {warn, critical} 内**
- 位置：`backend/services/sla_tracker_service.py:260`（`level="warning"`）。
- 复现/证据：
  - 全库其它发射点一律 `level="warn"` / `"critical"`（`observability_router.py:158`、`maintenance.py` 多处、`execution_runner/runner.py:181`），无 `"warning"`。
  - 前端 `ActiveAlertsBanner.tsx`：`level: 'warn' | 'critical'`（第 13 行），`LEVEL_BG/LEVEL_FG` 仅 `critical`/`warn` 两键（第 32~39 行），渲染 `LEVEL_BG[a.level]`（第 91 行）→ 对 `"warning"` 取到 `undefined`，横幅该行无背景/无色。
  - 后端计数 `observability_query_service.py:213`：`warn_count = sum(1 for i in items if i["level"] == "warn")` → `"warning"` 告警计入 `items`（可见）却不计入 `warn_count`，出现「列表有项但 warn_count=0」的不一致。
- 影响：告警**确实落库且横幅可见**（行文本 `[warning]` 会渲染），故 G4「落库」不破；但严重度样式与计数异常。建议改为 `level="warn"`。

**建议：逾期「按 ref 去重/只告警一次」缺可失败断言（测试意图缺口）**
- 位置：`backend/tests/test_sla_tracker_service.py:141-174`（`test_evaluate_overdue_marks_and_alerts_once`）。
- 证据：`_fake_alert` 只 `append` 不写 `observability_alerts`；`_should_alert` 依赖该表存在未 ack 的告警行，fake 不落库 → 第二次 `evaluate` 的 `_should_alert` 恒为 True。用例仅断言 `stats2["overdue"] == 0`，未断言 `stats2["alerts"] == 0`。若补 `assert stats2["alerts"] == 0` 会**失败**，正好暴露去重路径未被真实覆盖。
- 影响：去重逻辑（含 `detail LIKE '%workflow-sla:<ref>%'` 与 fire_alert 的 `_dedupe_key` 抑制）无真正能失败的用例保护。建议改为落库式断言或真实写一条告警后再评估。

**建议：投影返回体缺 C2 声明的 `upstream` / `downstream`**
- 位置：`backend/services/workflow_service.py` `projection()` 返回 `{ref, stage, focus_id, chain, next_hint}`。
- spec C2 要求返回含 `upstream, downstream`。当前仅 `chain`（8 节点含 `present`）+`next_hint`，上下游信息可由 `chain` 的 `present` 推导。属 shape 不全，非功能错误。建议补两个视图键或修订 spec C2。

**建议：路由前缀 `/api/v1/workflow/*` 与 spec C5 声明的 `/api/workflow/*` 漂移**
- 位置：`backend/api/workflow_api.py`（`APIRouter(prefix="/api/v1/workflow")`，10 个端点齐全，行数 122）。
- 前端 `frontend/src/api/workflow.ts` 与后端一致（同用 `/api/v1/workflow`），故功能自洽；job docstring 亦写 `POST /api/v1/workflow/slas/evaluate`。但 spec C5 明文为 `/api/workflow/*`。按 AGENTS「spec 漂移禁止，同 commit 修文档或代码」建议二选一对齐。

**建议：若干契约命名偏离 spec（行为不影响，仅字段/标签名）**
- `evaluate()` 返回键 `alerts`（`sla_tracker_service.py:220,235`），spec C3 为 `alerts_sent`；`sync()` 额外返回 `reopened`（超集，含 spec 要求的 created/updated/closed，可接受）。
- 日报 AI 调用 `task="workflow_watchdog"`（`workflow_brief_service.py:121`），spec C4 为 `task="watchdog_brief"`。`ai_hub.generate_text` 不校验 task 名（仅作遥测/日志标签），不影响功能。建议与 spec 归一以免误读。

**建议：日报 prompt 统计未含「采集源失败 / 待办计数」**
- 位置：`workflow_brief_service._stats_for()`（第 43~66 行）仅含 `funnel/backlog/sla/today`。
- impl-plan C4 提示词要求「+ 采集源最近失败 + 待办计数」；当前未纳入。PRD §8 P5 只要求「漏斗变化+在途积压+SLA 逾期」，此三项已由 `_sections()` 覆盖，故产品契约不破；仅 impl-plan 的增补项未实现。建议补齐或修订 C4。

**建议（说明性）：`SentinelActionPage.tsx` 292 行 > spec C1 字面「≤150 行」**
- 证据：`wc -l`=292；`git diff HEAD -- <文件>` 显示 P5 仅 `8 insertions`（import + 挂载 + 注释），新增高度集中。
- 判断：若「≤150」按字面=整文件行数则不满足；若按 C1 括注「新增集中」理解（P5 增量 ≤150）则满足。建议 spec 明确口径。

**建议（说明性）：`_chain` 未对 `case` 归一化**
- `case` 直接属性访问依赖 `case_repo.get()` 恒返回 `CaseRecord`。当前契约成立、无缺陷；若未来该 get 改为返回 dict/Row，`case.id` 将 AttributeError。建议加类型注释或改 `_row_dict` 后统一 dict 读取以增强鲁棒性。

**建议（低，边缘）：ack 后同日可重复告警**
- `_should_alert` 过滤 `acked = 0`（第 247 行），fire_alert 抑制判定同样以未 ack 为前提；故用户 ack 后同一 24h 内可再次告警，与「按 tracked_ref+日 去重」字面略有出入。常规场景可接受，建议确认 ack 后是否应保持当日静默。

---

## ④ 总结论

**P5 可收口。** 理由：
1. G4 三项验收全部成立——投影 API 可回答（stage/chain/present 正确、未知 ref 抛 `WorkflowRefNotFound`）；造逾期→`overdue` 落库 + 观测告警落库；日报一天一期 `period=MAX+1`、AI 失败确定性降级、`backfill(5)` 连续 5 期且幂等。
2. 五条红线全部通过：ai_hub 两文件未被改动、`workflow_api` ≤150 行、前端两文件零写死色值、面板默认折叠且 `/action` 新增区块=1、无新一级入口/新壳。
3. 迁移 143 唯一 + `IF NOT EXISTS`、retention 两表已登记。
4. 实跑全绿：pytest 15 passed / ruff passed / vitest 5 passed / tsc exit 0 / classify=core。

**阻断问题：0。建议问题：9 项**（其中「`level="warning"` 不在枚举」建议收口前优先修正，其余为命名/shape 与测试补强）。

> 注：本复核未发现可复现的运行时崩溃（含 `_chain` 的 Row/dict 路径，已在真实 `sqlite3.Row` 与 temp_db 两条路径下验证）。