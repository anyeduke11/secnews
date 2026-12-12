# DEV_LOG 归档：DEV-0539 ~ DEV-0537

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 04:54 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0539] 2026-12-10 · v0.10.0 R3/R4/R5/R7 回改：D3=b 七日降级路由口径落地 + 判定集收敛为单一实现 + 阈值整数口径 + breaker 标签对齐 + PRD draft.3 记录补齐

- **时间**: 2026-12-10 11:40（R4 加固至 13:45；R5 后加固 14:20–15:05；R7 补修 15:25；收口回归 15:40）
- **类型**: 验收回改（独立复核 R2 判 B4 不成立：面板承诺 7 日 ≥20% 不参与路由，实现只查 5m）+ 文档欠账补齐（R3 列出）
- **关联文件**: `backend/services/ai_hub/gateway.py`, `backend/services/ai_hub/route_gate.py`（新增）, `backend/services/llm_usage_stats.py`（新增）, `backend/scheduler/jobs/advice_tick.py`（新增）, `backend/utils/circuit_breaker.py`, `backend/api/observability_router.py`, `backend/services/observability_llm_health.py`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.test.tsx`, `backend/tests/test_provider_health_routing.py`（新增）, `backend/tests/test_observability_llm_health.py`（新增）, `docs/v0.10.0/V0.10.0_PRD.md`, `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-10.md`（新增）, `reviews/V0.10.0-ACCEPTANCE-R3.md`, `reviews/v0.10.0-e2e/E2E_REPORT.md`
- **问题描述**: R2 的 B4 判不成立——PRD FR-6 写「失败率 ≥20% 的 provider 标记 degraded，不参与默认路由」，`_provider_allowed` 只按 5m 窗口 + breaker 排除；活库 7 日失败率 pi 28.45% / agnes 60.37% / sensenova 57.65% / ollama·qwen·openai 100%，六者当时全部可路由。若照字面对 pi 也排除，则六 provider 全被排除、AI 全链停摆，与 §10.2 D3=b「pi 主 + 显式降级」冲突。
- **实现思路**:
  - 先改文档再改代码：把 D3=b 裁定为「外部 provider 看 7 日 + 5m；pi 作为显式主通道豁免 7 日排除，但必须 UI 标注」，同步改 §4 O4、FR-6 需求/验收、§7 指标行、§9.1 O4 条件，并落 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-10.md` 留痕；§10.2 D3 标「已决 = b」，PRD 版本升 draft.3 并加附录 B.1 修订记录。
  - `gateway._provider_allowed`：外部 provider 读 `provider_stats_7d()`，7 日失败率 ≥20% 即跳过；pi 跳过该检查但仍受 breaker 与 5m ≥20%（样本达 `min_samples`）门禁；异常时 fail-open 并 `log.warning`；三处调用点补「skipped (breaker open or failure ≥20%)」日志。
  - 面板：`isDegraded` 增 7 日失败率 ≥20% 口径；新增 `.st-raildesc` 横幅「外部 provider degraded N 个 → 默认路由收敛到本地 pi 通道」；pi 行标「本地 pi 通道」。
- **核心变更**: 路由口径与面板承诺对齐（D3=b）；新增 2 个守卫测试文件（6 + 3 条）；无新 router/job/迁移/端点。顺带修 R3 记录性欠账 4 项：D3 标「已决」、PRD 升 draft.3 并加附录 B.1、本条 DEV 记录、N-R3-3/N-R3-4 两处口径文字（`provider_stats_7d` docstring 的「回落实时窗口」改为如实说明「返回空表→调用方跳过 7 日判定」；6 处路由跳过日志由 `5m failure >=20%` 改为 `breaker open, or external 7d / 5m failure >=20%`；测试文件头补 7 日与 pi 豁免）。
- **追加（N-R3-1 面板判定集对齐）**: 原 `isDegraded` 计入 60m ≥20%、不含 5m 样本/阈值，与路由排除集（breaker / 5m ≥20% 且样本达 `min_samples` / 7 日 ≥20%）不同 → 存在「面板标 degraded、路由仍选它」的反向错位。已改为逐项对齐，60m 降为纯展示；新增 2 条前端守卫（60m 66.7% 但 5m/7 日正常 → 不标 degraded；5m 100% 但样本 1 条 → 不标 degraded）。
- **加固（R4 N-R4-1..3：判定集移出前端）**: 逐项对齐仍不够——R4 实测出 3 类时序/配置错位。根因是**前端复刻了一份判定集**，且展示侧调 `allow()` 会占用 half-open 探针。改法：
  - 新增 `backend/services/ai_hub/route_gate.py::route_gate(provider, *, consume_probe)`，成为 breaker / 外部 7 日 ≥20% / 5m ≥20% 三类排除的**唯一实现**；`gateway._route_gate` / `_provider_allowed` 均为其薄包装。
  - `CircuitBreaker.would_allow()`：只读预判，与 `allow()` 同语义但**不推进状态、不占用探针**，供展示侧用。
  - `llm_health_snapshot()` 增 `routing={allowed,reasons}`，由 api 层注入 `route_gate(..., consume_probe=False)` 现算；前端 `isDegraded` 改为 `!routing.allowed`（`routing` 缺失时只认 `breaker === 'open'`），并在行内显示排除原因。
  - 为解 `ai_hub ⇄ observability_llm_health` 环形依赖（`test_service_cycle_guard` 硬门禁），7 日聚合下沉为 `backend/services/llm_usage_stats.py`，两处都只依赖它。
  - 为守住 `test_large_file_guard` 基线（只减不增），把 advice tick 实现拆到 `backend/scheduler/jobs/advice_tick.py`，`maintenance.py` 重新导出并注入本命名空间函数，既有 patch 点不变；`gateway.py` 由 1395 行降至 1358 行。
- **测试验证**:
  - 后端 `test_provider_health_routing.py` + `test_observability_llm_health.py`：**9 passed**（2.79s）；其中 5m 20% 拦截 / 10% 放行 / 样本不足放行 / 7 日外部拦截 / 7 日外部放行 / pi 7 日豁免但面板可见 degraded。
  - 前端 `ProviderHealthPanel.test.tsx`：**7 passed**（原 5 + 判定集对齐 2 条）；全量前端 **122 files / 871 tests passed**；`tsc --noEmit` 0。
  - 记录性回改后复跑：`test_provider_health_routing` + `test_observability_llm_health` + `test_llm_pi_accounting` **16 passed**（3.35s）。
  - `ruff check` 变更后端文件 All checks passed；`generate_meta.py --check` 57/19/82/151/72/154 + 7/7 文档 OK。
  - 活库实测（11:15，重启后）：`pi=True`（D3=b 主通道），`agnes/sensenova/ollama/qwen/openai=False`；浏览器 `/settings?cat=ai` 6 行 + 横幅「外部 provider degraded 5 个 → 默认路由收敛到本地 pi 通道」，截图 `reviews/v0.10.0-e2e/r3-provider-panel-banner.png`。
  - 判定集对齐后浏览器复验（12:55，`r4-provider-panel-aligned.png`）：6 行；pi 显示 `open | degraded`（breaker 打开，同时被路由排除——证明 pi 豁免只针对 7 日一项）；外部 5 行全部 `degraded`；徽标 `degraded 6 / provider 6`；横幅仍为「外部 provider degraded 5 个」；0 console/page error。
  - R4 加固后复跑（13:35–13:45）：相关域 8 文件 **72 passed**（provider 路由 + 7 日健康 + ai_hub 路由/故障转移 + advice tick + pusher chain e2e + 环守卫 + 大文件守卫）；新增 2 条门禁守卫（`would_allow` 只读不占探针、`llm_health_snapshot` 注入后 routing 与门禁一致且未注入时为 None）；前端面板 **8 passed**，全量 **122 files / 872 passed**，`tsc` 0；`generate_meta --check` 57/19/82/**152**/72/154 + 7/7 OK（+1 services = `llm_usage_stats`）。
  - R4 加固后活库复验（后端重启 13:41）：6 provider 全部带 `routing`；`pi={'allowed': True, 'reasons': []}`，外部 5 个均为 `{'allowed': False, 'reasons': ['7d']}`；浏览器每行显示排除原因「7 日失败 ≥20%」，徽标 `degraded 5 / provider 6`，横幅「外部 provider degraded 5 个」，0 console/page error，截图 `r5-provider-panel-gate-shared.png`。
- **潜在风险**:
  - 7 日窗口滚动衰减慢：外部 provider 即使恢复，最长 7 天才能回到默认路由（30s 缓存不影响）。快速恢复需「近 1h 达标即解除」探针规则，本轮未做，进观察池。
  - ~~面板 `isDegraded` 仍计入 60m ≥20%~~：已按 N-R3-1 对齐（见「追加」）。
  - 更正（R4 N-R4-4）：早期把差异写成「只剩 pi 一项」属**过度声称**。当时前端自算判定集，与路由仍有三类错位——① breaker `open` 且已过 `recovery_timeout` 时，面板显示 degraded 而路由会授予探针放行；② `half_open` 探针在途时路由排除、面板不标 degraded；③ 生效 `failure_threshold` <0.2 时面板采信后端 `unhealthy`、路由按写死的 ≥0.2 放行。已按 N-R4-1..3 改为**判定集单一处**（见「加固」），不再靠文档解释。
  - 7 日聚合查询走 `datetime(occurred_at)` 包裹列 → `SCAN llm_usage_log`，索引失效（R3 N-R3-3 / R4 N-R4-7）。**已修**（见下「R5 后加固」）：改裸列范围比较，`EXPLAIN` 由 `SCAN` 变 `SEARCH ... occurred_at>?`。
  - pi 豁免是策略选择，不等于 pi 健康：面板必须持续显示其 degraded（见下「R5 后加固」补齐 UI 标注）。
- **R5 后加固（2026-12-10 14:20–15:05）**: R5 独立复核判「判定集收敛为一处：成立」「收敛无新结构债：不成立（6 条非阻塞）」，并提出 3 条准入通过的候选（并入既有 FR-6 验收，非新增强条目）。逐条落地：
  1. **5m 改用整数计数**：原 `route_gate` 读 `snapshot()["windows"]["5m"]["failure_rate"]`，该字段是 `round(rate,4)`；实测 4001 次 800 失败（19.995%）被舍成 0.2 而**误排除**，与 7 日整数口径不一致。改读 `failures * 5 >= total`，两窗口同口径。守卫 `test_exactly_20pct_5m_counts_as_degraded`（19.995% 放行 / 恰好 20% 排除）。
  2. **判定顺序改为先 7d/5m 再取探针**：原顺序 `allow()`（消费探针）→ 7d → 5m，被 7 日排除的 provider 仍会把 breaker 从 `open` 推进到 `half_open`，探针悬空。改为 `would_allow()` 只读预判记账，**仅当其它排除项全空时才 `allow()`**。守卫 `test_excluded_provider_does_not_consume_breaker_probe`（注入 clock 造 open-过期态，断言 state 仍为 `open`）。
  3. **pi 7 日 degraded 的 UI 标注**：D3=b 要求「pi degraded 必须 UI 标注」，但 pi 豁免 7 日 → `routing.allowed=true` → `isDegraded` 为假 → 行上无任何降级提示，只显示「本地 pi 通道」字样，读起来像「一切正常」。新增 `isPiSevenDayDegraded()` 与徽标 `7 日降级 · 仍承接`（纯展示、不参与路由），并删除未使用的 `DEFAULT_MIN_SAMPLES`。守卫 3 条（32% 显示 / 正常不显示 / 恰好 20% 显示）。
  4. **7 日查询走索引**：`WHERE occurred_at >= ?` 取代 `datetime(occurred_at) >= datetime(?)`（活库 `occurred_at` 异常格式 0 行，字典序即时间序）。
  5. 顺手修 ruff I001（`maintenance.py` 多别名 import 被 isort 拆条会丢常量，改为别名赋值）与缺文件末换行（N-R2-7）。
  - **测试验证（R5 后）**: 后端 `test_provider_health_routing.py` **13 passed**；健康域 + 三项结构门禁（large_file / service_cycle / api_layer）**46 passed**；前端面板 **11 passed**，全量 **122 files / 875 passed**，`tsc --noEmit` 0；`ruff check backend/` All checks passed；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK。三条新守卫均做过**反向验证**（改回旧写法各自变红，恢复后转绿）。
    - 反向验证暴露一个**假守卫**：首版 `test_7d_query_uses_index_not_full_scan` 在测试里另写一条裸列 SQL 跑 `EXPLAIN`，与服务实际发出的 SQL 无关，改回旧写法仍通过。改为包装 `get_connection` 截获真实 SQL 后才可失败。
  - **活栈实测（15:00 重启后）**: `pi` 7 日成功 66.8%（失败 33.2%）→ 行显示 `7 日降级 · 仍承接`；外部 5 个显示 `degraded / 7 日失败 ≥20%`；横幅「外部 provider degraded 5 个」；0 console/page error。截图 `reviews/v0.10.0-e2e/r7-provider-panel-pi-7d.png`。
  - **未一并做的（如实登记）**: R5 非阻塞 4（`observability_llm_health` 双转调包装）、5（`image_service` 绕过门禁，仓内无生产调用方）、7（`ARCHITECTURE.md:33` 陈旧叙述）、8（并发编辑，过程事实）本轮未改，进观察池。
- **R7 补修（2026-12-10 15:25，由活栈复算发现）**: 验证「面板与门禁同源」时，活栈连续 5 次采样出现同一响应内 `breaker.state=half_open` 而 `routing.allowed=true`。排查结论：
  - **不是本轮引入**：`would_allow()` 的 `half_open` 分支语义是「探针滞留超时（调用方失联）→ 允许重新授予」，R4 起就是这样；`route_gate` 改顺序后结论与它一致。
  - **是展示口径不对齐**：面板直接呈现裸 `state=half_open`（「探针在途」），同一响应里 `routing.allowed=true`（「会放行」），读者会以为两个口径打架。
  - 修法：`observability_llm_health._breaker_verdict()` 增派生标签 `stale`（仅当 `half_open` 且 `would_allow()` 为真），写进快照 `breaker_verdict` 字段；前端 `breakerLabel()` 优先用它、旧后端缺字段时退回裸 `state`。徽标 tone 同 `half_open`（warn）。
  - 守卫：后端 2 条（stale 判定 + 正常三态不被改写，并断言 `stale ⇒ routing 放行`）；前端 2 条（`stale` 显示 / 缺字段退回 `half_open`）。
  - 说明：首轮我误以为 5m 整数判定在 `total=1 < min_samples=4` 时命中，属**误判**——`min_samples` 有 `or MIN_SAMPLES_DEFAULT` 兜底，该条不成立，已撤回。
  - **R7 二次自查（16:02，自己写的派生字段引入的新矛盾）**: 用受控注入复现「同一响应内三字段」时发现 `breaker.state=closed`、`breaker_verdict=half_open` 并存——比原问题更糟。根因是 `breaker_verdict` 在循环里**另取一次** `get_breaker()`，而 `snap["breaker"]["state"]` 来自更早的 `snapshot_all()`；真实路由若在这两步之间推进状态，两者就不是同一时点。修法：`_breaker_verdict(breaker, snapshot_state)` 以**本响应已写入的 state** 为基准，只有它确为 `half_open` 时才可能判 `stale`。守卫 `test_snapshot_fields_consistent_within_one_response` 覆盖三场景（在途 half_open / 滞留 stale / snapshot-closed 但 breaker 已推进），并做过反向验证（改回旧写法 → C 场景变红 `assert 'open' == 'closed'`）。
  - 教训：派生字段本身也会创造新的「双口径」，凡是「同一响应内两个时点各读一次」的地方都要先问「这两个值是不是同一次读出来的」。
- **收口实测（2026-12-10 15:20–15:40）**: 后端全量 **5080 passed / 5 skipped / 0 failed**（1102s，第五次跑，**含 R7 补修全部代码**；第四次为 5078 passed，差 2 条 = R7 新增的两条后端守卫）；前端全量 **122 files / 877 passed**、`tsc --noEmit` 0（含 stale 与 pi 7 日守卫）。
  - 活栈口径自洽复算（15:26 重启后，6 provider）：当时写的不变量 `breaker 排除 ⟺ verdict ∉ {closed, stale}` **是错的**（R8 用 open-过期态证伪：那时 verdict=open 却被放行）—— 该版本该态尚未单独成标签，6/6 只是活栈恰好没采到 open-过期。**现行正确不变量**: `"breaker" in routing.reasons` ⟺ `breaker_verdict ∈ {open, half_open}`（标签值域 `closed/probing/stale` 表示放行）。`pi` 显示 `closed + 7 日降级 · 仍承接`（7 日 66.1%），外部 5 个 `degraded | 7 日失败 ≥20%`，0 console/page error，截图 `reviews/v0.10.0-e2e/r7-provider-panel-final.png`。
- **R8 复核后的三项阻塞修复（2026-12-10 16:10–16:30，R8 判 FR-6 不成立）**: `reviews/V0.10.0-ACCEPTANCE-R8.md` 用三条阻塞推翻「可收口」，逐条落地：
  1. **`verdict` 与 `routing` 各读一次 `would_allow()`（时点差可相反）** → `route_gate` 现在在**同一次** `would_allow()` 里同时产出排除原因与标签，快照侧直接透传，不再另算。标签值域扩充为 `closed` / `probing`(open 已过恢复期) / `stale`(half_open 滞留超时) 三「放行语气」+ `open` / `half_open` 两「拒绝语气」。五态实测不变量 `"breaker" in reasons` ⟺ `verdict ∈ {open, half_open}` **全部成立**（含 R8 指出的 open-过期反例，现标 `probing`）。
  2. **前端复刻阈值与 PRD 283 冲突** → 删前端 `DEGRADED_FAILURE_RATE` 与 `isPiSevenDayDegraded` 的阈值表达式；门禁返回 `routing.seven_day_degraded`，前端只做 `=== true` 透传；缺字段按未降级（少标不错标）。守卫 `前端不复刻阈值：7 日 32% 失败但后端未标降级 → 不显示`。
  3. **「无排除项时确实授予探针」无守卫（假守卫面）** → 新增 `test_route_gate_grants_probe_when_nothing_else_excludes`，双向断言（授予 → state=half_open；`consume_probe=False` → state 保持 open）。
  - **反向验证**: 删 `breaker.allow()` → 新守卫变红；改回前端阈值 → 前端 2 条守卫变红。**「改回各读一次 → 一致性守卫变红」这句不成立**（R8 增量复核实测该守卫仍 passed，因其时钟在测试内不推进，构造不出时点差）—— 已在本轮用 `test_route_gate_reads_breaker_once` 补上真正有判别力的守卫，见下条。
  - **实测**: 健康域 `test_provider_health_routing` **14 条中 1 failed**（R8 增量复核发现两处精确 dict 断言未随 `seven_day_degraded` 新字段更新，`test_route_gate_result_is_single_source_for_panel` 红）、`test_observability_llm_health` **6 passed**；前端面板 **13 passed**、`tsc` 0。**该轮并未全绿**，收口回归亦报 `2 failed, 5080 passed`；修复见下条。
- **R8 增量复核后的第二轮回改（2026-12-10 16:45–17:00，R8 判 FR-6 仍不成立）**: `reviews/V0.10.0-ACCEPTANCE-R8.md` 附录（357 行）新增四条，逐条落地：
  1. **两条指定测试是红的（B1）**：`test_route_gate_result_is_single_source_for_panel` / `test_health_returns_routing_verdict_from_route_gate` 的精确 dict 断言未含 `seven_day_degraded`。改为显式含该字段（不改成子集比较——精确比较才能同时锁住「不许偷偷多加字段」）。`route_gate` 异常分支补同构字段，否则前端 `=== true` 拿到 `undefined`，会让「降级可见」在异常时静默失效。
  2. **第六态：`route_gate` 内 state 与 `would_allow()` 两次读**（`state = breaker.state` 一次、`would_allow()` 再一次），两读之间一次 `trip()`/`reset()` 即可造出 `reasons=['breaker']` + `verdict='closed'`。修法：`CircuitBreaker.would_allow_with_state()` 在同一把锁内返回 `(state, allowable)`，门禁只读这一次。性质与 R7 教训同源——**派生字段自己再读一次，就又是一处判定**。
  3. **一致性守卫对「各读一次」无判别力**（假守卫面）：新增 `test_route_gate_reads_breaker_once`，用「两次读必给出互相矛盾组合」的假 breaker，并断言 `reads == 0`（门禁不得在原子读之外再碰 state / would_allow）。**反向验证：改回各读一次 → 该守卫变红（实测），恢复后转绿。**
  4. **死代码与门面冗余清理**（R5/R8 重复点名的观察池项，本轮一并收口）：删 `observability_llm_health._breaker_verdict`（展示路径早已不经它）与重名包装 `provider_stats_7d`；保留 `_stats_7d` 作为观测侧唯一入口。两条原测试改为直接调 `_breaker_label(*cb.would_allow_with_state())`。
  5. **阈值常量分叉风险**（R8 非阻塞 2）：`route_gate.DEGRADED_FAILURE_RATE` 与 `is_degraded` 默认参数因循环依赖无法共享符号，加守卫 `test_degraded_threshold_constant_has_one_value` 用 `inspect.signature` 锁死两者相等。
  6. **展示与判定口径的视觉不一致**（R8 非阻塞 5）：`windows["5m"].failure_rate` 是舍入值，4001/800 会显示「20.0%」而实际 19.995% 放行。不新增 `degraded_5m`（与 `"5m" in reasons` 完全冗余），改为面板加一行说明「百分比为四舍五入展示值，判定用整数计数」。
  7. **`probing` 无前端 tone**（R8 非阻塞 5 附带）：原落 `neutral` 灰，改为 `warn`——`probing`/`stale` 都是「正在试探」而非「已恢复」，用 ok 会误读成健康。
- **R9 独立复核后的第三轮回改（2026-12-10 17:25–17:40，单视角「回归是否真的被锁住」）**: `reviews/V0.10.0-ACCEPTANCE-R9.md` 判「FR-6 仍不成立」，三条都属**假守卫/未锁**，逐条补真守卫：
  1. **新原语 `would_allow_with_state()` 自身无守卫**（阻塞）：R9 把它内部改回「先读 `self.state` 再读 `self.would_allow()`」，全部 38 条仍全绿，且用竞态时钟可复现 `('closed', False)` —— 第六态可被重新引入。补 `test_would_allow_with_state_is_atomic`：用假 Lock（第一次 `__exit__` 时把状态推进为 open-未到期），断言「只进一次锁」+ 得到的对不得跨时点。**反向验证：原语改两次读 → 变红。**
  2. **一致性守卫仍是假守卫**（阻塞）：`test_snapshot_fields_consistent_within_one_response` 的时钟在单次快照内不推进，改回「展示侧自己再算一次」仍全绿。补 `test_snapshot_never_recomputes_label_from_breaker`，改从**来源**判别：构造 breaker 实际 `closed`、注入门禁却返回 `stale` 的场景——只有原样透传才得 stale，自算必得 closed。**反向验证：快照改自算 → 变红。** 原守卫注释补「判别力边界」段落，指明它锁语义不锁来源。
  3. **异常分支降级可见性静默失效**（阻塞）：`route_gate` 的 `except` 硬编码 `seven_day_degraded=False`，pi 真实降级遇 7 日聚合异常时「7 日降级 · 仍承接」徽标消失。修法：异常分支**单独重试一次** 7 日判定（`_retry_seven_day_degraded`），并加 `degraded_unknown=True` 标记置信度下降；快照同步透传该字段。守卫 `test_exception_branch_still_reports_seven_day_degraded`（两种情形：重试可得分真值 / 聚合彻底挂则为 False 且仍带 unknown）。**反向验证：改回硬编码 False → 变红。**
  4. **`probing` tone 无覆盖**：补前端 `breaker_verdict=probing → warn 语气` 一条，断言 `.badge.b-none`（warn 档）存在且无 `.badge.b-disc`（neutral 档）。**反向验证：删掉 `probing: 'warn'` → 变红（1 failed / 13 passed）。**
  - **第二次踩同一个坑并改法**：加 `degraded_unknown` 字段又让两处「精确 dict 断言」变红（本轮第三次）。改为**锁字段集合 + 逐字段值**（`set(routing) == {...}`），既能挡住「悄悄塞判定字段」，又不会每加一个展示字段就整轮变红。
  - **补：`degraded_unknown` 的展示消费**：该标记初版只被测试消费（前端没人看，等于没提示）。补前端中性徽标「降级判定不可用」+ `title` 说明「上述降级判定为 fallback，不作数」——异常路径是 fail-open，若不提示，用户会从一个**正在降级**的 pi 行上读到「一切正常」，比不显示更糟。守卫第 15 条。
  - **实测（第三轮）**: 三文件 **41 passed**；前端面板 **15 passed**；`ruff` All checks passed；`tsc --noEmit` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK；`generate_agent_docs --check` OK。
  - **最终全量（代码冻结后）**: 后端 **5089 passed / 5 skipped / 0 failed**（483.71s）；前端 **122 files / 879 passed**；`ruff` All checks passed；`tsc --noEmit` 0。活栈（17:58 重启后）6 provider 不变量 **6/6**；浏览器 `/settings?cat=ai` 6 行、`pi` 为 `closed | 7 日降级 · 仍承接`、外部 5 行 `degraded | 7 日失败 ≥20%`、横幅与精度说明行在位，0 console/page error。
  - **R10 复核后的第四轮回改（2026-12-10 18:00）**: `reviews/V0.10.0-ACCEPTANCE-R10.md` 判「四条新守卫均有判别力：成立」，但指出**放宽断言带来的真回退**——`routing` 改为「字段集合 + 逐字段比较」后，`degraded_unknown` 只出现在集合断言里，**从未比较其值**；三个变异（正常分支默认值改 True / 快照丢弃透传 / 门禁正常分支谎报 True）全部 41 条全绿。修法：
    1. 两处断言补齐 `degraded_unknown` 的值比较（正常路径 `is False`）。
    2. `route_gate` **正常分支也显式给出** `degraded_unknown: False`，让两个分支字段集真正同构（此前正常分支根本没有该键，测试只能靠 `.get` 猜）。
    3. 新增 `test_snapshot_passes_through_degraded_unknown`，锁异常路径的透传。
  - **反向验证**: 5f（正常分支改 True）→ 2 failed；5b（快照改常量 False）→ 1 failed；恢复后 42 passed。
  - **R10 数字更正**: 第三轮实际新增 5 条守卫（后端 3 + 前端 2：probing tone 与 degraded_unknown 展示），非 4 条；现三文件 **42 passed**、前端面板 **15 passed**。
  - **测试噪音清理**: `test_exception_branch_still_reports_seven_day_degraded` 的「模拟 DB 抖动」注释与实际触发点不符（进 `except` 的直接原因是 `snapshot` 抛错），第二段 `calls["n"]=-100` 是死写。改为两个清晰情形并删除无效赋值。
## [DEV-0538] 2026-12-10 · v0.10.0 R1 验收阻塞回改：时区 / 对象链接 / K3 三态 / 7 日健康 / drill 打标

- **时间**: 2026-12-10 11:05
- **类型**: 验收回改（独立复核 R1 判 FR-1/5/6/7 不成立）
- **关联文件**: `backend/services/workbench_kpi_service.py`, `backend/repository/v1_knowledge_repo.py`, `backend/services/observability_llm_health.py`, `backend/services/ai_hub/gateway.py`, `backend/services/llm_pi_service.py`, `frontend/src/components/sentinel/work/DailyCockpit.tsx`, `frontend/src/components/v1/V1PrototypeKnowledgeView.tsx`, `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/api/workbenchKpi.ts`, `frontend/src/components/sentinel/sentinel.css`, `scripts/drill_v089_c5.py`, `scripts/drill_v089_c6.py`, `scripts/drill_v090_v2.py`, 测试 10 个文件
- **问题描述**: R1 复核 5 条阻塞——① review_at 字符串比较在 +08:00 偏移下晚 8 小时；② 待复用计数与入口页不是同一集合且无对象链接；③ K3 面板未落账仍显示 `—`、缺端到端守卫与消融 `ordering_changed`；④ 健康面板 20% 路由承诺失实、pi 不进 ProviderHealth、无 7 日/P95；⑤ 产出边界告警的 c5 演练未设 `HOTSPOT_DRILL`。
- **实现思路**:
  - B1: 服务与 repo 两处改 `datetime(review_at) <= datetime(?)`，补 Z/+00:00/+08:00 混合偏移用例。
  - B2: daily 三列返回 `items`（id/title/url，最多 10）；`/knowledge/v1?due=1` 按 published + 语义时间过滤并显示过滤条；cockpit 渲染对象链接。
  - B3: 面板三态（未落账 / 无 boost / 正常）；新增真实 `instrument_job` 端到端守卫；固定池翻转对输出 `ordering_changed=True`。
  - B4: 健康端点增 `stats_7d`（`llm_usage_log` 聚合成功率/P95/最近错误，DB-only provider 也返回）；pi 记账补 `cost_usd=0` 与 ProviderHealth.record；gateway 路由按 5m 失败率 ≥20%（样本达 min_samples）排除；面板文案与实现对齐并展示 7 日/pi 本地通道。
  - B5: c5/c6/v090_v2 统一 `HOTSPOT_DRILL=1`，补 env 开/关时 `detail.drill` 断言。
- **核心变更**: 修复 5 条阻塞 + 顺带 N1/N2/N3/N5/N7/N8；新增 2 个后端测试文件、1 个前端纯函数测试；无新 router/job/迁移。
- **测试验证**:
  - 后端定向 6 文件：**76 passed**（workbench/advice/pi 记账/provider 路由/7 日健康/execution runner）。
  - 相关域回归：**361 passed / 4711 deselected**。
  - 前端全量：**122 files / 869 tests passed**；定向新增用例 20 passed；`tsc --noEmit` 0；`npm run build` 0。
  - `ruff check` 变更文件 All checks passed；`generate_meta --check` 57/19/82/151/72/154 + 7/7 文档 OK。
  - 活库复验（后端重启后）：10:59:59 `advice_auto_tick` 落 `meta_json.boost_applied=1`；`k3_boost(1)` = `latest 1 / sum 1 / runs_with_meta 1`；`/work` 面板由「未落账」转「1 / 近 7 天累计 1」。真实 pi 调用超时也落 `pi_bypass` 行（ok=0, error=timeout 60s, cost=0）。
  - 浏览器复验：cockpit 42/0/12、对象链接 6 条、`/knowledge/v1?due=1` 12 条与 cockpit 一致、健康面板 6 provider（含 pi 本地通道、7 日成功率/P95）、告警 55 行、0 console error。
- **潜在风险**:
  - gateway 路由新增 5m ≥20% 排除属行为变更：已有 3 条守卫，但可能让 pi 在抖动期更早 fallback；观察窗内需看 fallback 率。
  - pi 旁路与网关共享 `provider='pi'` 健康口径；7 日失败率 27.4% 会如实标 degraded（pi 仍可作 bypass 使用，不被路由门禁拦截）。
  - FR-7 的告警对象链接、critical 24h 升级、warn 7 日汇总、存量 critical 清理（R1 N6）本轮未做；后端全量 pytest 未跑。
  - R2 独立复验结论待回填。
## [DEV-0537] 2026-12-09 · v0.10.0 FR-1/5/6/7 纵切：今日三件事 / K3 落账 / pi 记账 / 告警闭环

- **时间**: 2026-12-09 23:55
- **类型**: 功能开发（v0.10.0 B1/B3 纵切）
- **关联模块**: `scheduler:advice-tick` · `services:workbench-kpi` · `services:llm-pi` · `services:execution-runner` · `frontend:work/settings`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`, `backend/services/workbench_kpi_service.py`, `backend/api/workbench_kpi_api.py`, `backend/services/llm_pi_service.py`, `backend/services/execution_runner/runner.py`, `scripts/drill_v0810_t3.py`, `scripts/drill_v0811_t3.py`, `frontend/src/api/workbenchKpi.ts`, `frontend/src/api/alerts.ts`, `frontend/src/components/sentinel/work/DailyCockpit.tsx`, `frontend/src/components/settings/AlertsPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/components/sentinel/WorkbenchPage.tsx`, `frontend/src/components/settings/SettingsPage.tsx`, `frontend/src/components/sentinel/sentinel.css`, 测试 6 个文件
- **问题描述**: PRD v0.10.0 的四个 P0/P1 缺口——① K3 落账断在 job 返回值（108 条 advice tick meta 全空、KPI 恒 null）；② /work 无「今日三件事」入口；③ pi 旁路调用不写 `llm_usage_log`，成本/健康不可见；④ 告警无前端闭环入口，演练与真实越界混排。
- **实现思路**:
  - FR-5 最小根因修复：`advice_auto_tick_job` 返回 `_run_advice_tick()` 的 dict；熔断路径补 `boost_applied=0`；异常返回 `errors=1` 让 `instrument_job` 落 `ok=False`（不再伪装成功）。
  - FR-1 不新增端点：在既有 `GET /api/v1/workbench/kpi` 响应追加 `daily` 字段（一列一 SQL：draft 情报 / approved 且无 run 的 action / review_at 到期的 published 知识）；前端 `/work` 顶部新增三列卡片，复用既有 `sn-*` 卡片语言。
  - FR-6：`llm_pi_service.call` 成功/失败均调 `ai_hub.usage.record_llm_call(provider="pi", task="pi_bypass")`；设置页 AI 区新增 ProviderHealthPanel（复用 `/api/observability/llm/health`）。
  - FR-7：越界告警 `detail.drill` 由 `HOTSPOT_DRILL` 环境变量标记（两个 drill 脚本已设置）；设置→定时任务区新增 AlertsPanel（复用 active/ack API），支持真实/演练过滤。
- **核心变更**: 新增 5 个前端组件/客户端与 4 个后端落点；无新 router / 新 job / 新迁移（架构数字不变）。
- **测试验证**:
  - 后端定向：`pytest {test_advice_auto_tick, test_workbench_kpi_api, test_llm_pi_accounting}` → **37 passed**（新增 3 条 K3 守卫 + 1 条 cockpit 计数 + 3 条 pi 记账）。
  - 前端：`vitest run` → **860 passed / 121 files**（基线 850/118，+10/+3）；`tsc --noEmit` 0；`npm run build` 0。
  - `ruff check` 变更文件 → All checks passed。
- **潜在风险**:
  - 未跑后端全量 pytest（上一基线 5045 passed / 5 skipped）；本批仅定向 37 passed。
  - 14 天观察窗、真实写 run、FR-2 队列 UI、FR-3 日节律取证、FR-4 adoption 端到端、FR-8/9/10 未在本批完成；E2E/验收结果见 `reviews/v0.10.0-e2e/` 与 `reviews/V0.10.0-ACCEPTANCE.md`。
  - `daily` 三列中「待执行」以「approved 且无任何 run」为口径，失败/取消 run 也算已执行；若需重试语义，后续单列。
