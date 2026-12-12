# PRD 对齐审计 · 2026-12-10 · v0.10.0 FR-6 degraded 路由口径

## 背景

独立验收 R2（`reviews/V0.10.0-ACCEPTANCE-R2.md`）判定 B4 仍不成立：PRD FR-6 要求「失败率 ≥20% 的 provider 标记 degraded，不参与默认路由」，而实现只按 5m 窗口排除；活库 7 日失败率 pi 28.45% / agnes 60.37% / sensenova 57.65% / ollama·qwen·openai 100%，六者当时 `_provider_allowed=True`。

## 事实与约束

- §10.2 D3 已裁决 **(b) pi 主 + 显式降级**（外部凭据不可控；a 修 agnes/sensenova 依赖外部账号）。
- 若对 pi 也执行「7 日 ≥20% 即排除」，活库六 provider 全部被排除 → `_try_order` 无可用通道，AI 全链停摆。这与 D3=b 冲突。
- `provider_health.py` 既有设计明确「判定只用 5min 窗口；1min/1h 仅为展示」；7 日统计是新加的历史可见性口径，不是实时熔断口径。
- 因此采用「外部 provider 看 7 日 + 5m；pi 作为显式主通道豁免 7 日排除，但必须 UI 标注」的口径。

## PRD 修订（先改文档，再改代码）

`docs/v0.10.0/V0.10.0_PRD.md`：
1. §4 O4：改为「外部 provider 失败率 <20%，或显式降级且不参与默认路由；pi 主通道按 D3=b 显式降级例外」。
2. FR-6 需求：拆成「7 日 ≥20% 标记 degraded」+「D3=b 路由口径」：degraded 外部 provider 不参与默认路由；pi degraded 仍可承接但 UI 必须标注「本地 pi 通道 / 已降级」；实时 5m ≥20% 同样跳过。
3. FR-6 验收：改为「外部 provider 要么 <20%，要么 degraded 且不参与默认路由；pi 允许 degraded 但必须显式标注」。
4. §7 AI 失败率指标行同步注明「外部不参与路由；pi 显式标注」。

## 代码落点

- `backend/services/ai_hub/gateway.py::_provider_allowed`：外部 provider 读 `provider_stats_7d()`，7 日失败率 ≥20% → 跳过；pi 跳过该 7 日检查，仍受 breaker 与 5m 门禁。
- `backend/services/observability_llm_health.py::provider_stats_7d()`：公开 7 日聚合（30s 缓存），DB 不可用时返回空表 `{}`，调用方据此跳过 7 日判定、只保留同进程 5m 窗口与 breaker（**不是**「回落实时窗口」——本函数不产出窗口数据）。该聚合已于 R4 下沉至 `backend/services/llm_usage_stats.py`，供路由与观测共用以免双向依赖。
- `frontend/src/components/settings/ProviderHealthPanel.tsx`：文案改为「外部 provider 7 日或 5m ≥20% → 不参与路由；pi 主通道 degraded 显式标注」；新增「外部 provider degraded N 个 → 默认路由收敛到本地 pi 通道」横幅。

## 实测（2026-12-10 11:15 UTC+8，活库）

| provider | 7 日失败率 | `_provider_allowed` |
| --- | --- | --- |
| pi | 28.45% | True（D3=b 主通道） |
| agnes | 60.37% | False |
| sensenova | 57.65% | False |
| ollama | 100% | False |
| qwen | 100% | False |
| openai | 100% | False |

测试：`test_provider_health_routing.py` 6 条 + `test_observability_llm_health.py` 3 条 → **9 passed**；前端 `ProviderHealthPanel.test.tsx` 5 passed。

## R4 追加：判定集收敛为单一实现（N-R4-1..3）

独立复核 R4（`reviews/V0.10.0-ACCEPTANCE-R4.md`）判 N-R3-1 的名义项已消除，但指出「面板判定集 == 路由排除集」严格不成立，实测出三类错位：

1. breaker `open` 且已过 `recovery_timeout`：面板显示 degraded，路由授出探针并放行；
2. `half_open` 探针在途：路由排除，面板只显示 half_open 不标 degraded；
3. 生效 `failure_threshold` <0.2 时：面板采信后端 `unhealthy`（阈值 0.5），路由按写死 ≥0.2 放行。

根因是**前端复刻了一份判定集**，且展示侧调 `allow()` 会占用探针。收敛改法：

- `backend/services/ai_hub/route_gate.py::route_gate(provider, *, consume_probe)`：breaker / 外部 7 日 ≥20% / 5m ≥20% 三类的**唯一实现**；`gateway._route_gate` 与 `_provider_allowed` 为其薄包装。
- `CircuitBreaker.would_allow()`：与 `allow()` 同语义但只读，不推进状态、不占用探针，供展示侧用。
- `llm_health_snapshot(route_gate=...)`：新增 `routing={allowed,reasons}`，由 api 层注入 `route_gate(..., consume_probe=False)`；前端 `isDegraded` 改为 `!routing.allowed`，`routing` 缺失时只认 `breaker === 'open'`，并显示排除原因。
- 为解 `ai_hub ⇄ observability_llm_health` 环（`test_service_cycle_guard` 硬门禁），7 日聚合下沉 `backend/services/llm_usage_stats.py`。

实测（2026-12-10 13:45 活库）：6 provider 全带 `routing`；`pi={'allowed': True, 'reasons': []}`，外部 5 个 `{'allowed': False, 'reasons': ['7d']}`；浏览器每行显示「7 日失败 ≥20%」。

## 风险

- 外部 provider 全部处于 degraded，未来即使恢复，7 日窗口仍需滚动衰减；30s 缓存可接受，但恢复后最多 7 天才回到默认路由。若需更快恢复，应加「近 1h 成功率达标即解除」的探针规则（本轮未做，列入观察池）。
- pi 豁免是 D3=b 的显式策略，不等于 pi 健康；面板必须始终显示其 degraded 状态（已实现）。

## R5 追加：数值口径、判定顺序与 pi 可见性（2026-12-10 15:05）

独立复核 R5（`reviews/V0.10.0-ACCEPTANCE-R5.md`）判「判定集收敛为一处：成立」，同时指出「收敛未引入新结构债：不成立」，其中三条属**已声明不变量 × 既有表面**的覆盖缺口，本轮修完：

1. **5m 阈值口径与 7 日不一致**：`route_gate` 原先读 `snapshot()["windows"]["5m"]["failure_rate"]`，该字段是 `round(rate, 4)`。实测 4001 次调用 / 800 次失败（19.995%）被舍成 0.2 而误排除。改为整数计数 `failures * 5 >= total`，与 7 日 `is_degraded` 同口径。守卫 `test_exactly_20pct_5m_counts_as_degraded`。
   - 文字口径同步：PRD FR-6 验收原写「≥20% 含恰好 20%（整数计数）」，未点明是 7 日**与 5m 两窗口**都如此；已补明。
2. **判定顺序会消费不该消费的探针**：原顺序 `allow()`（消费探针）→ 7d → 5m，被 7 日排除的 provider 仍把 breaker 从 `open` 推进到 `half_open`，探针悬空到超时。改为 `would_allow()` 只读预判，**仅当其它排除项全空时才 `allow()`**。守卫 `test_excluded_provider_does_not_consume_breaker_probe`。
3. **pi 7 日 degraded 在 UI 不可见**：D3=b 要求「pi degraded 必须 UI 标注」，但 pi 豁免 7 日 ⇒ `routing.allowed=true` ⇒ `isDegraded` 为假 ⇒ 行上没有任何降级徽标，只有「本地 pi 通道」字样，读起来像「一切正常」。新增纯展示用的 `isPiSevenDayDegraded()` 与徽标 `7 日降级 · 仍承接`（不参与路由判定），并删除未使用的 `DEFAULT_MIN_SAMPLES`。守卫 3 条（32% 显示 / 正常不显示 / 恰好 20% 显示）。

附带：7 日查询由 `datetime(occurred_at) >= datetime(?)` 改为裸列范围比较，`EXPLAIN` 从 `SCAN` 变 `SEARCH ... occurred_at>?`（活库异常格式 0 行，字典序即时间序）。

**「同源可复算」的正式限定**（写进 PRD FR-6）：同源指的是**同一时点**。面板是快照、路由是逐次调用，探针在途或快照刷新会造成「上一秒快照 vs 这一秒调用」的不同 —— 这不是判定集差。`routing=null`（旧后端 / 取数失败）时前端只认 `breaker === 'open'`，属**保守降级**，也不构成「两套口径」。

**未改，进观察池**：`observability_llm_health` 的双转调包装（`_stats_7d` / `provider_stats_7d` 两份同义入口）；`image_service` 直接 `breaker.allow()` 绕过门禁（仓内无生产调用方）；`ARCHITECTURE.md:33` 的陈旧叙述行。

## R7 追加：breaker 标签与 routing 结论的展示对齐（2026-12-10 15:25）

验证「面板与门禁同源可复算」时，活栈连续 5 次采样出现**同一响应内** `breaker.state=half_open` 而 `routing.allowed=true`。排查后确认：

- **不是判定集分歧**：`would_allow()` 的 `half_open` 分支代表「探针滞留超时（调用方失联）→ 下次调用重新授予并放行」，`route_gate` 与它一致。
- **是展示标签没对齐**：面板直接呈现裸 `state`（「探针在途」），与同一响应里的「会放行」读起来矛盾。

修法（**最终版，经 R8 复核后修正**）：门禁在**同一次** `would_allow()` 里同时产出排除原因与展示标签 `breaker_verdict`，快照直接透传。标签值域：

| 标签 | 含义 | 与 routing 的关系 |
| --- | --- | --- |
| `closed` | 正常 | 放行 |
| `probing` | `open` 且恢复期已过，下一次调用即探针 | 放行 |
| `stale` | `half_open` 且探针滞留超时，将重新授予 | 放行 |
| `open` | 熔断中，未到恢复期 | 排除（`reasons` 含 `breaker`） |
| `half_open` | 探针在途 | 排除（`reasons` 含 `breaker`） |

不变量：`"breaker" in routing.reasons` ⟺ `breaker_verdict ∈ {open, half_open}`。

**两轮返工的教训（如实登记）**：

1. R7 首版让 `breaker_verdict` 在循环里另取一次 `get_breaker()`，与 `snapshot_all()` 的时点不同，可出现 `state=closed` + `verdict=half_open`——比原问题更糟。
2. R7 二版把基准钉在快照 state，修了 state↔verdict，但 `verdict` 与 `routing` 仍各调一次 `would_allow()`，在 stale 边界可相反（R8 实测 `verdict=stale` + `reasons=['breaker']`）。**根因是「派生字段本身又成了一处判定」**：只要它自己再调一次，就必然有时点差。最终版把两者并到同一次调用里才真正消除。

**对「同源可复算」的最终表述**：可复算的比较对象是 `routing` 与 `breaker_verdict` **这一对**，两者出自同一次门禁调用，必须满足上述不变量。裸 `state` 与它们可以不同（`state` 是状态机当前位置，标签是「这一次会不会放行」），这是设计内差异，不构成两套口径。

**顺带撤回一处误判**：首轮排查时我把 5m 窗口 `total=1 / failures=1` 判成「被整数口径误命中」，实际 `min_samples` 有 `or MIN_SAMPLES_DEFAULT` 兜底（4），1 个样本不参与判定。该结论不成立，已撤回，未进入任何记录。

## R8 追加：前端阈值剔除与正向守卫（2026-12-10 16:30）

R8 判 FR-6 不可收口，三条阻塞，逐条落地：

1. **前端复刻阈值**：`isPiSevenDayDegraded` 自己算 `failures >= 0.2 * total`，与 PRD FR-6「不得在前端复刻阈值或窗口」字面冲突。改为门禁返回 `routing.seven_day_degraded`，前端只做 `=== true` 透传；删除前端 `DEGRADED_FAILURE_RATE` 常量。缺字段（旧后端）按未降级处理。
2. **标签与 routing 时点差**：见上「最终版」。
3. **正向守卫缺口**：删掉 `breaker.allow()` 后测试全绿，说明「该授予探针时确实授予」这半边没锁。新增 `test_route_gate_grants_probe_when_nothing_else_excludes`，双向断言（授予 → `state=half_open`；`consume_probe=False` → `state` 保持 `open`）。

四条守卫均做过反向验证（各自改坏 → 变红 → 恢复 → 转绿）。
## R8 增量复核后的第二轮回改（2026-12-10 17:00）

R8 附录（`reviews/V0.10.0-ACCEPTANCE-R8.md` 357 行）判「FR-6 仍不成立」，新增四条，逐条落地：

1. **两条指定测试实测为红（B1，阻塞）**：`test_route_gate_result_is_single_source_for_panel` 与 `test_health_returns_routing_verdict_from_route_gate` 的精确 dict 断言未随 `routing.seven_day_degraded` 新字段更新。实现正确、测试未同步。改为显式含该字段；`route_gate` 异常分支同时补同构字段（否则前端 `=== true` 拿 `undefined`，「降级可见」会在异常路径静默失效）。
2. **第六态，函数内两次读（阻塞）**：`route_gate` 原 `state = breaker.state` 与 `breaker.would_allow()` 是两次加锁读取，两读之间一次 `trip()`/`reset()` 可造出 `reasons=['breaker']` + `verdict='closed'`。修法：新增 `CircuitBreaker.would_allow_with_state()`，同锁返回 `(state, allowable)`；门禁只用这一次。**这是 R7 教训的完整形态：派生字段自己再读一次，就又是一处判定。**
3. **一致性守卫无判别力（阻塞的配套）**：原 `test_snapshot_fields_consistent_within_one_response` 的时钟在测试内不推进，改回「各读一次」仍绿。新增 `test_route_gate_reads_breaker_once`，用「两次读必矛盾」的假 breaker + `reads == 0` 断言。反向验证实测：改回各读一次 → 变红 → 恢复转绿。
4. **PRD:297 引用与测试集不符（非阻塞）**：PRD 写「pi 7 日 32% / 恰好 20% 两条」，而「恰好 20%」那条已不存在（前端阈值已删）。改为如实列出现存三条守卫的语义。

**顺带收口三项观察池积压**（R5/R8 重复点名）：

- 删 `observability_llm_health._breaker_verdict`（死代码，展示路径早已不经它）与重名包装 `provider_stats_7d`；保留 `_stats_7d` 为观测侧唯一入口。
- 加 `test_degraded_threshold_constant_has_one_value`：`route_gate.DEGRADED_FAILURE_RATE` 与 `is_degraded` 默认参数因循环依赖无法共享符号（`route_gate → llm_usage_stats`，反向成环），用 `inspect.signature` 锁死数值一致。
- 展示口径：`failure_rate` 是 `round(rate,4)`，4001/800 显示「20.0%」而实为 19.995% 放行。不新增 `degraded_5m`（与 `"5m" in reasons` 完全冗余），改为面板加说明行。`probing` 的 tone 由 `neutral` 改 `warn`。

**实测**：三文件 **37 passed**（含新增 2 条 + 阈值守卫）；前端面板 13 passed；`ruff` 全过；`tsc` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK；`generate_agent_docs --check` OK。

## R9 单视角复核后的第三轮回改（2026-12-10 17:40）

R9（`reviews/V0.10.0-ACCEPTANCE-R9.md`）只审「回归是否真的被锁住」这一个视角，判「FR-6 仍不成立」。三条均属**假守卫**（改坏实现测试不变红）：

| # | 缺口 | 判别方式 | 补的守卫 | 反向验证 |
|---|---|---|---|---|
| 1 | `CircuitBreaker.would_allow_with_state()` 自身无测试 | R9 改回两次读 → 38 全绿，竞态可复现 `('closed', False)` | `test_would_allow_with_state_is_atomic`（假 Lock，第一次退锁时推进状态） | 原语改两次读 → 变红 |
| 2 | 一致性守卫对「谁算的」无判别力 | R9 让展示侧自算 → 38 全绿 | `test_snapshot_never_recomputes_label_from_breaker`（注入门禁返回与 breaker 实际相反的值） | 快照改自算 → 变红 |
| 3 | `except` 分支硬编码 `seven_day_degraded=False` | 代码阅读 + 覆盖率 miss 3 行全在此分支 | 异常分支单独重试 7 日判定 + `degraded_unknown` 标记；`test_exception_branch_still_reports_seven_day_degraded` | 改回硬编码 → 变红 |
| 4 | `probing` tone 无覆盖 | R9 删该行 → 13 全绿 | 前端 `probing → warn 语气` 断言 `.badge.b-none` | 删 `probing: 'warn'` → 变红 |

**设计取舍（异常分支）**：路由 fail-open 是刻意容错（AI 全链不停摆），但「降级可见」是 PRD FR-6 硬要求。两者不能在同一次 `except` 里一起吞，所以异常分支**独立重试一次** 7 日判定，并用 `degraded_unknown=True` 告知展示侧该值置信度下降（与「确认未降级」区分）。聚合彻底不可用时才回 `False`，这是唯一接受的情形。

**同类问题第三次出现的修正**：本轮加 `degraded_unknown` 又撞红两处「精确 dict 断言」。已把两处改为**锁字段集合 + 逐字段值**——`routing` 是纯展示投影，加字段属正常演进；字段集合仍能挡住「悄悄塞进判定字段」。

**实测（第三轮）**：三文件 **41 passed**；前端面板 **15 passed**（含 degraded_unknown 展示那条）；`ruff` 全过；`tsc` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK；`generate_agent_docs --check` OK。

**对 R9 关键数字的更正**：R9 指出 DEV_LOG/审计原文写「37 passed / 新增 2 条守卫」而实测为 38 / 3 条（第 3 条 `test_7d_below_threshold_uses_integer_counts_not_rounded_rate` 于 17:04 追加未登记）。该条已在本段与 DEV_LOG 第三轮段补记；现计数为 41（= 38 + 本轮 3 条：原子读、快照来源、异常分支）。

## 补记：`degraded_unknown` 的展示消费（2026-12-10 17:50）

R9 阻塞 3 的修法引入了 `degraded_unknown`，但初版只被测试消费、前端未用——「标记了但没人看」等于没有提示。补：

- 前端 `ProviderHealthPanel` 读 `routing.degraded_unknown === true` 时显示中性徽标「降级判定不可用」，并在 `title` 说明「上述降级判定为 fallback，不作数」。
- 理由：异常路径是 fail-open（`allowed=true`、`seven_day_degraded=false`），若不给提示，用户会从一个**正在降级**的 pi 行上读到「一切正常」，这比不显示更糟。
- 守卫 `degraded_unknown → 显示「降级判定不可用」`（前端面板测试第 15 条）。
- 前端面板测试由 14 → **15 passed**（第四轮后不变）；`tsc --noEmit` 0。


## 最终回归实测（2026-12-10 17:58，代码冻结后）

| 项 | 结果 |
| --- | --- |
| 后端全量 | **5089 passed / 5 skipped / 0 failed**（483.71s） |
| 前端全量 | **122 files / 879 passed** |
| `ruff check backend/` | All checks passed |
| `tsc --noEmit` | 0 |
| `generate_meta.py --check` | 57 jobs / 19 collectors / 82 routers / 152 services / 72 core / 154 migrations + 7/7 文档 OK |
| `generate_agent_docs.py --check` | OK |
| 活栈不变量 | 6 provider **6/6**（`"breaker" in reasons` ⟺ `verdict ∈ {open, half_open}`） |
| 浏览器 `/settings?cat=ai` | 6 行；`pi` = `closed / 7 日降级 · 仍承接`；外部 5 行 `degraded / 7 日失败 ≥20%`；横幅+精度说明在位；0 console/page error、0 个 4xx/5xx |

5 条 skip 为环境性（`backend/cache_data.json` 等不存在），非本批引入。

## R10 单视角复核后的第四轮回改（2026-12-10 18:00）

R10（`reviews/V0.10.0-ACCEPTANCE-R10.md`）判「四条新守卫均有判别力：**成立**」，并指出一处**放宽断言的判别力回退**（非阻塞但应修）：

| 变异（R10 实测） | 修复前 | 修复后 |
| --- | --- | --- |
| 5a 正常分支 `degraded_unknown` 默认 `False→True` | 41 全绿（漏） | 变红 |
| 5b 快照改为常量 `False`，丢弃门禁透传 | 41 全绿（漏） | 变红（1 failed） |
| 5f `route_gate` 正常分支多吐 `True` | 41 全绿（漏） | 变红（2 failed） |
| 5d 翻转子 `allowed` / 5e 塞额外字段 / 5c 拼错字段名 | 2 failed（挡住） | 仍挡住 |

根因：`routing` 改用「字段集合 + 逐字段比较」后，**`degraded_unknown` 只出现在集合断言里，从未比较其值**。修法三条：

1. 两处断言补 `degraded_unknown` 的值比较（正常路径 `is False`）。
2. **`route_gate` 正常分支显式给出 `degraded_unknown: False`**，让两分支字段集真正同构。此前正常分支根本没有该键——这也是 `gate["degraded_unknown"]` 直接 KeyError 的原因（暴露得正是时候）。
3. 新增 `test_snapshot_passes_through_degraded_unknown`，锁异常路径透传。

**R10 附带核实**：`_retry_seven_day_degraded` 无重复 I/O（30s 缓存吸收重试：`stats7d_calls=2` 但 `conn_calls=1`）、无递归；`degraded_unknown` 确已被前端消费（`ProviderHealthPanel.tsx` 徽标）。

**R10 数字更正**：第三轮实际新增 **5 条**守卫（后端 3 + 前端 2），DEV_LOG 原写「4 条」已改；现三文件 **42 passed**、前端面板 **15 passed**。

**测试噪音清理（同轮）**：`test_exception_branch_still_reports_seven_day_degraded` 第一段的「模拟 DB 抖动」注释与实际触发点不符（进入 `except` 的直接原因是 `snapshot` 抛错），第二段 `calls["n"] = -100` 是死写（`_flaky` 已被 `_always_down` 覆盖）。已改为两个清晰情形（快照抛错 + 聚合正常 → 重试得真值；聚合也挂 → False 且带 unknown），删掉无效赋值与误导注释。

