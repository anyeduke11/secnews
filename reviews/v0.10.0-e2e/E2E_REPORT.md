# v0.10.0 E2E 报告（FR-1 / FR-6 / FR-7）

- **执行时间**：2026-12-09 16:04 UTC（本地 2026-12-10 00:04）
- **执行方式**：独立 agent 使用 Playwright（Chromium headless）真实浏览器访问；主会话在其基础上复查并汇编本报告。
- **隔离环境**：后端 `127.0.0.1:8010`、前端 `127.0.0.1:8899`；数据库为 `backend/hotspot.db` 的独立副本 `/tmp/v0100_e2e/hotspot.db`；`HOTSPOT_WIKI_ROOT=/tmp/v0100_e2e/wiki`。进程环境已核实（`HOTSPOT_DB_PATH=/tmp/v0100_e2e/hotspot.db`、`HOTSPOT_PORT=8010`、`HOTSPOT_WIKI_ROOT=/tmp/v0100_e2e/wiki`）。
- **用户服务未受影响**：测试期间与结束后 `127.0.0.1:8000/health` 返回 401（服务存活、需 token），`127.0.0.1:8898` 返回 200；临时进程已停止，8010/8899 端口已释放。
- **原始证据**：`results.json`、`kpi.json`、`alerts.json`、`llm_health.json`、`01–11*.png`（均在本目录）。
- **执行限制（如实记录）**：独立 E2E agent 在最后的补充检查阶段被 API 额度终止（HTTP 429），未自行写出报告。本报告依据其落盘的 `results.json`、截图与复查输出汇编，未补造任何未实测的数据；`provider` 有数据时的行渲染未在浏览器中造数，判定为「无法判定」（见 D1b）。

## 逐项结果

| 编号 | 检查项 | 判定 | 证据 |
| --- | --- | --- | --- |
| A1 | `/api/v1/workbench/kpi` 含 `daily`，三键 count 为非负整数且有 `as_of` | 成立 | `kpi.json`：`triage.count=28`、`execute.count=0`、`reuse.count=12`，`as_of=2026-12-09T16:04:33Z`；三项均带 `source` 口径字符串 |
| A2 | 同一响应仍含 `kernels`（无回归） | 成立 | `results.json` → `api_has_kernels=true` |
| B1 | `/work` 无 console error / pageerror / 4xx-5xx / failed request | 成立 | `work-light`、`work-dark` 均 `console_errors=[]`、`page_errors=[]`、`bad_responses=[]`、`failed_requests=[]` |
| B2 | 三张卡片可见，数字与 API 一致 | 成立 | UI `triage=28`、`execute=0`、`reuse=12`，与 A1 完全一致；截图 `01-work-light-1280.png`、`02-work-dark-1280.png` |
| B3 | 三卡跳转正确 | 成立 | 研判→`/`，执行→`/action`，复用→`/knowledge`；`checks.B3_navigation` 三组 `matched=true` |
| B4 | 空数据不伪造 | 成立 | `execute.count=0` 时 UI 显示「无已审批行动」且数字为 0，非假数据 |
| C1 | `/settings?cat=tasks` 告警面板可见、行数正确 | 成立 | `alerts-panel` 可见；API `30` 条（critical 6 / warn 24），UI `30` 行；截图 `03/04` |
| C2 | 全部/真实/演练过滤生效 | 成立 | 全部=30 行、真实=30 行、演练=0 行且显示空态；演练过滤截图 `10-settings-tasks-drill-filter-light-1280.png` |
| C3 | ack 闭环 | 成立 | 目标 id 638：行数 30→29，`id_gone_from_api=true`，API count 30→29；截图 `11-settings-tasks-after-ack-light-1280.png` |
| D1a | `/settings?cat=ai` 健康面板可见，无记录时空态诚实 | 成立 | `provider-health-panel` 可见；`providers={}` 时显示「暂无 provider 调用记录」；截图 `05b/06b` |
| D1b | 有 provider 记录时行渲染（1m/5m/60m、breaker、degraded） | **无法判定** | 健康度数据源是后端进程内 deque，临时库无近期调用记录，浏览器未造数；行渲染仅由单测覆盖（`ProviderHealthPanel.test.tsx` 3 条） |
| E1 | light/dark 可读、无横向溢出、≤900px 单列 | 成立 | 1280 视口 `scrollWidth=innerWidth=1280`；880 视口三卡 `grid-template-columns:832px` 且纵向堆叠（y=201/385/569），截图 `01–07`；主会话人工查看截图，配色/圆角/间距与既有卡片一致 |
| E2 | 截图留档 | 成立 | `reviews/v0.10.0-e2e/` 共 11 张 PNG |
| F | `/` 与 `/knowledge` 回归渲染 | 成立 | 两页 `sentinel_shell_count=1`，正文非空，无 console/page error；截图 `08/09` |
| G | 经 Vite 代理的 API 链路（token 注入） | 成立 | `filter_check.cjs`：`/api/v1/workbench/kpi` 经 8899 代理返回 200，`daily` 三键与 `kernels` 均在，`errors=[]` |

## 缺陷与验证缺口

1. **非阻塞（验证缺口，非代码缺陷）**：D1b provider 有数据行未在浏览器实测。现有单测覆盖三窗口、breaker 三态与 degraded 判定；补测需要能向运行中的 ProviderHealth 单例注入记录（当前无此端点），或触发一次真实 pi 调用。未列为阻塞。
2. **流程记录**：E2E agent 因 API 额度（429）在补充检查阶段终止；核心 17 项检查在其终止前已完成并落盘，补充的过滤/代理/live-server 检查由主会话复跑通过。

## 总判定

- FR-1（今日三件事）、FR-7（告警闭环）及前端明暗主题/响应式：**成立**。
- FR-6 面板空态与接口链路：**成立**；有数据行渲染：**无法判定**（单测覆盖，E2E 未造数）。
- 本报告范围内的功能缺陷：**0 条阻塞、0 条非阻塞代码缺陷**；1 条验证缺口（D1b）。

---

## R2 复验（验收阻塞修复后，2026-12-10 10:31 本地）

- **执行方式**：主会话 Playwright 对活栈复验（前端 `:8898`、后端 `:8000` 已重启加载新代码）；独立性弱于 R1 的独立 agent，特此标明。
- **证据截图**：`r2-work-light-1280.png`、`r2-work-actions-k3-1280.png`、`r2-knowledge-due-light-1280.png`、`r2-settings-ai-light-1280.png`。
- **结果**：
  - `/work`：三列 `42 / 0 / 12`；每列显示「更新：2026/12/10 10:31」；对象链接 6 条（三列各 3 条），点击首条跳 `/` 成功；0 console/page error。
  - K3 三态：重启后、首次 tick 前（10:31）活库 `runs_with_meta=0` → 显示「未落账 / 等待下一次 advice_auto_tick 落 meta」，不再显示 `—`；10:59:59 首次 tick 落账 `meta_json.boost_applied=1`，`k3_boost()` 返回 `latest=1 / sum=1 / runs_with_meta=1`，面板转为正常态「1 / 近 7 天累计 1」（截图 `r2-work-actions-k3-after-tick.png`）。
  - `/knowledge/v1?due=1`：过滤条「仅显示到期复查 · 12 条」，渲染 12 张卡，与 cockpit「待复用 12」一致（修复前为 14 vs 12，因未排除非 published 行）。
  - `/settings?cat=ai`：6 个 provider 行，均有 7 日成功率/P95；`pi` 行标注「本地 pi 通道」；`agnes` 7 日成功率 39.3% → degraded；`pi` 72.6% → degraded；最近错误可见。
  - `/settings?cat=tasks`：告警面板 55 行，正常渲染。
  - 全量前端回归：**122 files / 869 tests passed**；`tsc --noEmit` exit 0。

### R3 · B4 七日路由口径复验（2026-12-10 11:16 本地）

- 活库 `_provider_allowed` 实测：`pi=True`（D3=b 主通道豁免）、`agnes/sensenova/ollama/qwen/openai=False`（7 日失败率均 ≥20%）。
- 浏览器 `/settings?cat=ai`：6 个 provider 行；横幅「外部 provider degraded 5 个 → 默认路由收敛到本地 pi 通道」；截图 `r3-provider-panel-banner.png`。
- PRD 已先改口径并落审计：`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-10.md`。

### R4 · 面板判定集对齐与登记补齐复验（2026-12-10 12:55，主会话 + Playwright）

- **代码**：`ProviderHealthPanel.isDegraded` 改为与 `gateway._provider_allowed` 的排除集逐项对齐（breaker open / 5m ≥20% 且样本达 `thresholds.min_samples` / 7 日 ≥20%），1m 与 60m 降为纯展示；新增 2 条前端守卫（60m 66.7% 但 5m+7 日正常 → 不标；5m 100% 但样本 1 条 → 不标）。
- **登记**：PRD 升 `draft.3`（D3 标「已决 = b」+ 附录 B.1 修订记录）；`DEV_LOG.md` 增 DEV-0539（+ 索引行）；`provider_stats_7d` docstring 与 6 处路由跳过日志口径同步。
- **实测**：前端 `ProviderHealthPanel.test.tsx` **7 passed**；全量前端 **122 files / 871 passed**；`tsc --noEmit` 0；后端路由+7 日健康 **9 passed**；`ruff` 全过；`generate_meta --check` 57/19/82/151/72/154 + 7/7 OK。
- **浏览器**（活栈 `:8898`，0 console/page error）：6 行 provider；`pi` 显示 `open | degraded`（breaker 打开 → 同时被路由排除，证明 pi 豁免只限于 7 日一项）；外部 5 行全部 degraded；徽标 `degraded 6 / provider 6`；横幅「外部 provider degraded 5 个 → 默认路由收敛到本地 pi 通道」；截图 `r4-provider-panel-aligned.png`。
### R5 · 判定集收敛为单一实现后复验（2026-12-10 13:45，主会话 + Playwright）

- **起因**：R4 判「B4 修复成立、FR-6 可收口」，同时指出面板与路由仍有三类时序/配置错位（N-R4-1..3）——根因是前端复刻了判定集。本轮不再用文档解释，直接把判定收到后端一处。
- **代码**：新增 `ai_hub/route_gate.py`（唯一实现）+ `CircuitBreaker.would_allow()`（只读预判，不占探针）；`llm_health_snapshot` 增 `routing` 字段，由 api 层注入 `consume_probe=False`；前端 `isDegraded = !routing.allowed` 并显示排除原因；7 日聚合下沉 `llm_usage_stats.py` 解环；advice tick 拆到 `jobs/advice_tick.py` 守住大文件基线。
- **实测**：相关域后端 8 文件 **72 passed**；前端面板 **8 passed**，全量 **122 files / 872 passed**；`tsc --noEmit` 0；`ruff` 全过；`generate_meta --check` 57/19/82/**152**/72/154 + 7/7 OK。
- **活库**：6 provider 全带 `routing`；`pi={'allowed': True, 'reasons': []}`（D3=b 主通道），`agnes/sensenova/ollama/qwen/openai={'allowed': False, 'reasons': ['7d']}`；浏览器 `/settings?cat=ai` 每行显示「7 日失败 ≥20%」，徽标 `degraded 5 / provider 6`，横幅「外部 provider degraded 5 个」，0 console/page error，截图 `r5-provider-panel-gate-shared.png`。

### R6 · R5 独立复核后加固（2026-12-10 15:05，主会话 + Playwright）

- **起因**：R5 无上下文复核判「判定只在一处实现：成立」，但列出 6 条非阻塞结构债，其中 3 条经准入测试**通过**（并入既有 FR-6 验收，不另立条目）；另有 2 条进观察池。
- **修正的三条（均已做反向验证：改回旧写法变红，恢复转绿）**：
  1. **5m 改用整数计数**：原读 `round(rate,4)` 的 `failure_rate`，4001 次 800 失败（19.995%）被舍成 20% 误排除。改为 `failures * 5 >= total`。守卫 `test_exactly_20pct_5m_counts_as_degraded`。
  2. **判定顺序**：原 `allow()` → 7d → 5m，被 7 日排除的 provider 仍占用探针（`open` 被推进到 `half_open`）。改为先只读预判，仅当无其它排除项时才 `allow()`。守卫 `test_excluded_provider_does_not_consume_breaker_probe`。
  3. **pi 7 日 degraded 的 UI 标注**：pi 豁免 7 日 ⇒ `routing.allowed=true` ⇒ 无 degraded 徽标，与 D3=b「必须 UI 标注」不符。新增 `7 日降级 · 仍承接` 徽标（纯展示，不参与路由）。守卫 3 条（`ProviderHealthPanel.test.tsx`）。
- **附带**：7 日聚合改裸列比较，`EXPLAIN` 由 `SCAN` 变 `SEARCH ... occurred_at>?`（R4 N-R4-7 结案）；修 ruff I001 与缺文件末换行。
- **实测**：后端 `test_provider_health_routing` **13 passed**；健康域 + 三项结构门禁 **46 passed**；前端面板 **11 passed**，全量 **122 files / 875 passed**；`tsc --noEmit` 0；`ruff` All checks passed；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK。
- **活栈**（15:00 重启后）：`pi` 7 日成功 66.8%（失败 33.2%），因 5m 窗口亦超阈值，行显示 `open | degraded | 5m 失败 ≥20%`；外部 5 行 `degraded | 7 日失败 ≥20%`；横幅「外部 provider degraded 5 个」；0 console/page error。同一次会话中另有一次采样为 `closed` 状态、7 日 33.2%，此时显示的是新增的 `7 日降级 · 仍承接` 徽标。截图 `r7-provider-panel-pi-7d.png`。
- **未做（进观察池）**：`observability_llm_health` 双转调包装；`image_service` 绕过门禁（无生产调用方）；`ARCHITECTURE.md:33` 陈旧叙述；并发编辑冻结（过程事实）。

### R7 · breaker 展示标签与 routing 对齐（2026-12-10 16:05，主会话 + Playwright）

- **起因**：验证「面板与门禁同源」时，活栈连续 5 次采样出现**同一响应内** `breaker.state=half_open` 而 `routing.allowed=true`。
- **定性**：不是判定集分歧（`would_allow()` 的 `half_open` 分支表示「探针滞留超时 → 重新授予并放行」），而是**展示标签没对齐**：面板照抄裸 `state`（拒绝语气），与同一响应里的「会放行」读起来矛盾。
- **修法（首版）**：快照增派生字段 `breaker_verdict`，`half_open` 且 `would_allow()` 为真时标 `stale`；前端 `breakerLabel()` 优先读它。
- **首版缺陷（自查发现）**：`breaker_verdict` 在循环里另取一次 `get_breaker()`，与 `snapshot_all()` 的时点不同，可出现 `state=closed` + `verdict=half_open`——比原问题更糟。改为以本响应已写入的 state 为基准。
- **截图**：`r7-provider-panel-final.png`（pi 显示 `closed | 7 日降级 · 仍承接`；外部 5 行 `degraded | 7 日失败 ≥20%`；0 console/page error）。

### R8 · 独立复核后三项阻塞修复（2026-12-10 16:30）

- **R8 判定**（`reviews/V0.10.0-ACCEPTANCE-R8.md`）：阈值整数口径**成立**、探针不误消费**成立**、breaker 标签与 routing 全态自洽**不成立**、FR-6 **不成立（不可收口）**。三条阻塞：
  1. `verdict` 与 `routing` 各读一次 `would_allow()`，时点差下可相反（`verdict=stale` + `reasons=['breaker']`）；`open` 已过恢复期时 `verdict=open` 却被放行。
  2. 前端 `isPiSevenDayDegraded` 复刻 0.2 阈值，与 PRD FR-6「不得在前端复刻阈值或窗口」字面冲突。
  3. 「无排除项时确实授予探针」没有守卫——删掉 `breaker.allow()` 后测试全绿（假守卫面）。
  另指出：`DEV_LOG` 写下的不变量 `verdict ∉ {closed, stale}` 被 open-过期态证伪。
- **修复**：
  - 门禁在**同一次** `would_allow()` 里同时产出排除原因与标签；标签值域 `closed/probing/stale`（放行）与 `open/half_open`（排除），不变量改为 `"breaker" in reasons` ⟺ `verdict ∈ {open, half_open}`。
  - 7 日降级改由门禁返回 `routing.seven_day_degraded`，前端只透传；删掉前端阈值常量。
  - 新增正向守卫 `test_route_gate_grants_probe_when_nothing_else_excludes`。
  - `DEV_LOG` 被证伪的不变量文字已改写。
- **实测**：五态不变量 5/5 成立；四条反向验证（删 `allow()` / 改回前端阈值 / 改回各读一次 / 前端自己算）分别变红后恢复转绿；健康域 14 + 6 + API 不变量断言、前端面板 13 passed、`tsc` 0。
- **活栈复验**（16:26 重启后）：6 provider `breaker 排除 ⟺ verdict ∈ {open, half_open}` **6/6 True**；`pi` 7 日成功 65.4% → `closed | 7 日降级 · 仍承接`；外部 5 行 `degraded | 7 日失败 ≥20%`；0 console/page error。

### R9 · R8 增量复核后第二轮回改（2026-12-10 17:00）

- **起因**：`reviews/V0.10.0-ACCEPTANCE-R8.md` 增量复核判「FR-6 仍不成立」，指出两条指定测试实测为红（精确 dict 断言未随 `routing.seven_day_degraded` 更新）、`route_gate` 内 state 与 `would_allow()` 仍是两次读（第六态）、一致性守卫对「各读一次」无判别力。
- **修复**：
  1. 两条断言改为显式含 `seven_day_degraded`；`route_gate` 异常分支补同构字段（避免前端 `=== true` 拿 `undefined` 导致降级不可见）。
  2. `CircuitBreaker.would_allow_with_state()` 同锁返回 `(state, allowable)`，`route_gate` 只读一次。
  3. 新增 `test_route_gate_reads_breaker_once`（假 breaker 两次读必矛盾 + `reads == 0` 断言）；反向验证：改回各读一次 → 变红 → 恢复转绿。
  4. 删死代码 `_breaker_verdict` 与重名包装 `provider_stats_7d`；加阈值一致性守卫；`probing` tone 由 `neutral` 改 `warn`；面板加「百分比为四舍五入展示值」说明行。
- **实测**：三文件 **37 passed**；前端面板 **13 passed**；`ruff` 全过；`tsc --noEmit` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK；`generate_agent_docs --check` OK。全量见收口回归。
- **D1b 状态更新**：面板测试现为 **13 条**（D1b 原记「3 条」为早期计数），仍未在浏览器中对「有 provider 数据」的行造数，该验证缺口保持。

### R10 · R9 单视角复核后第三轮回改（2026-12-10 17:40）

- **R9 判定**（`reviews/V0.10.0-ACCEPTANCE-R9.md`，单视角「回归是否真的被锁住」）：**FR-6 不成立**。三条假守卫：新原语 `would_allow_with_state()` 自身无测试（改回两次读 38 全绿，竞态可复现 `('closed', False)`）；一致性守卫对「谁算的」无判别力；`except` 分支硬编码 `seven_day_degraded=False` 会让 pi 的降级徽标静默消失。
- **修复**：
  1. `test_would_allow_with_state_is_atomic`——假 Lock 在第一次退锁时推进状态，断言只进一次锁。
  2. `test_snapshot_never_recomputes_label_from_breaker`——注入门禁返回与 breaker 实际相反的值，只有原样透传才通过。
  3. 异常分支单独重试 7 日判定 + `degraded_unknown` 标记；守卫 `test_exception_branch_still_reports_seven_day_degraded`。
  4. 前端 `probing → warn` 断言（`.badge.b-none`，无 `.badge.b-disc`）。
  5. 两处「精确 dict 断言」改为字段集合 + 逐字段值（本轮第三次因此变红，已止损）。
- **反向验证**：四条各自改坏均变红，恢复后转绿（原子读 / 快照来源 / 异常分支 / probing tone）。
- **实测**：三文件 **41 passed**；前端面板 **14 passed**、全量 **122 files / 877 passed**；`ruff` 全过；`tsc` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK。

### R10 补记 · `degraded_unknown` 展示消费（2026-12-10 17:50）

- R9 阻塞 3 引入的 `degraded_unknown` 初版只被测试消费，前端未使用。补中性徽标「降级判定不可用」（`title`：「后端健康门禁取数异常，上述降级判定为 fallback，不作数」）。
- 理由：异常路径 fail-open（`allowed=true` / `seven_day_degraded=false`），无提示会让用户从降级中的 pi 行读到「一切正常」。
- 前端面板测试 **15 passed**（新增第 15 条）；`tsc --noEmit` 0。


## 最终回归（2026-12-10 17:58，代码冻结后）

| 项 | 结果 |
| --- | --- |
| 后端全量 | **5089 passed / 5 skipped / 0 failed**（483.71s） |
| 前端全量 | **122 files / 879 passed** |
| `ruff` / `tsc` | All checks passed / exit 0 |
| `generate_meta --check` | 57/19/82/152/72/154 + 7/7 OK |
| 活栈不变量 | 6 provider **6/6** |
| 浏览器 `/settings?cat=ai` | 6 行；`pi` `closed / 7 日降级 · 仍承接`；外部 5 行 `degraded / 7 日失败 ≥20%`；0 console/page error |

截图：`r9-provider-panel-final.png`（最终版面板）。

### R11 · R10 复核后第四轮回改（2026-12-10 18:00）

- **R10 判定**（`reviews/V0.10.0-ACCEPTANCE-R10.md`）：「四条新守卫均有判别力」**成立**；但指出放宽断言带来的真回退——`degraded_unknown` 只出现在集合断言、从未比较值，三个变异（5a/5b/5f）均 41 全绿。
- **修复**：两处断言补值比较；`route_gate` 正常分支显式给 `degraded_unknown: False`（此前正常分支根本没有该键）使两分支同构；新增 `test_snapshot_passes_through_degraded_unknown`。
- **反向验证**：5f → 2 failed；5b → 1 failed；恢复后 42 passed。
- **实测**：三文件 **42 passed**；前端面板 **15 passed**。

### R12 · 最终活栈回归（2026-12-10 18:10，四页 + 面板）

| 页面 | `.sn-shell` | console/page error | 4xx-5xx | 正文长度 |
| --- | --- | --- | --- | --- |
| `/work` | 1 | 0 / 0 | 0 | 3290 |
| `/settings?cat=tasks` | 1 | 0 / 0 | 0 | 8850 |
| `/` | 1 | 0 / 0 | 0 | 4835 |
| `/knowledge` | 1 | 0 / 0 | 0 | 1342 |

截图：`r12-work.png`、`r12-settings_tasks.png`、`r12-root.png`、`r12-knowledge.png`。

注：`/` 与 `/` 同源的首页有长连接，`waitUntil: 'networkidle'` 会 30s 超时，改用 `domcontentloaded` + 2.2s 等待；这不是页面缺陷。
