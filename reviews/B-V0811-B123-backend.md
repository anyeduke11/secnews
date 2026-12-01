# 独立复核 — v0.8.11 B1~B3 后端改动（F5 无上下文只读 reviewer · 2026-12-01）

> 方式：只凭仓库文件原文 + 本机复算（pytest / ruff / generate_meta / vitest / tsc / node 实跑 / sqlite 实证）。未采信实现者总结性结论；除本复核件外未修改任何文件；无 git 写操作。
> 口径：成立 / 不成立（附复现命令 + 实际输出）/ 无法判定（附缺口）。所有行号均为复核时实读。

## 0. 开工事实（5 行）

1. **B1~B3 后端改动全部未提交**：`git status --porcelain backend/tests/ backend/scheduler` → `M backend/scheduler/jobs/maintenance.py`、`M backend/scheduler/jobs/__init__.py`、`M backend/scheduler/scheduler.py`、`M backend/api/advice_api.py`、`M backend/core/routers.py`、`M backend/config/feature_gates.toml`、`M scripts/retention.json`、`M backend/tests/{test_feature_gates,test_intel_extraction_job,test_intel_service,test_sla_tracker_service,test_telemetry_window}.py`、`?? backend/agent_engine/{sessions,skills,tools_registry}.py`、`?? backend/api/nav_api.py`、`?? backend/{repository/nav_repo.py,services/nav_service.py}`、`?? backend/repository/migrations/144_nav_events.sql`、`?? agent-engine/src/builtins.ts`、`?? backend/tests/{test_agent_engine_b1,test_advice_auto_tick,test_pusher_chain_e2e,test_nav_events,test_advice_intake_batch_api}.py`。
2. **权威 spec 未入库**：`git ls-files docs/v0.8.11/` 无输出（`docs/v0.8.11/V0.8.11_PLAN.md` 处于未跟踪态）。
3. **B2 / B3 无 DEV_LOG 条目**：`grep -n "^## \[DEV-04" DEV_LOG.md` → L7 DEV-0445（B4 前端）、L17 DEV-0444（B1）、L31 DEV-0443、L43 DEV-0442、L57 DEV-0441（v0.8.10 易用性）、L69 DEV-0440 —— B1 与 B4 之间无 B2/B3 后端条目。
4. **F5 复核件此前只有 B1/B4**：`ls reviews/` → `B-V0811-B1.md`、`B-V0811-B4.md`（无 B2/B3；本件补齐）。
5. **门禁基线全绿**：`ruff check backend/` → `All checks passed!`；`generate_meta.py --check` → exit 0；三组 `-k` 测试 166 / 91 / 54 passed，0 failed 0 skipped。

---

## 1. B1 符号与安全边界 — **成立**

| 子项 | 证据（实读行号） |
|---|---|
| `sessions.py` 三模式 | `backend/agent_engine/sessions.py` L31-33 `MODE_LIVE/MODE_RESUME/MODE_CREATE = "live"/"resume"/"create"`；L134 `def resolve_session(client, key, role, *, index, skill, system_prompt, cfg)`；L149-150 空 key → `ValueError`；L155-157 live 命中直接复用既有 session_id（mode=live，不建会话）；L159 取 `entry.session_file` 且 `Path(...).is_file()` 才作 resume 种子；L163 `create_session(role, session_file=resume_file, system_prompt=prompt)`；L168-173 回写索引并按 `resume_file` 有无返回 `MODE_RESUME` / `MODE_CREATE`。测试 `backend/tests/test_agent_engine_b1.py` `class TestResolveSession`（L261）：`test_first_call_creates_and_indexes`（L262）、`test_live_hit_skips_creation`（L269）；索引层 `test_put_get_keys_remove`（L203）、`test_file_is_private_and_tmp_free`（L216）、`test_corrupt_entry_ignored`（L222）；路径穿越守卫 `test_resolve_rejects_path_traversal`（L171）。 |
| `skills.py::compose_system_prompt` | `backend/agent_engine/skills.py` L74 `def compose_system_prompt(`。测试 `class TestSkills`（L165）：`test_repo_skill_dirs_are_discoverable`（L166）、`test_load_skill_fail_soft`（L175）、`test_compose_prompt_order_and_truncation`（L178）、`test_missing_skill_does_not_break_prompt`（L189）、`test_all_empty_returns_none`（L192）、`test_prefix_reads_env`（L196）。 |
| `builtin_fetch` GET-only | 后端登记侧 `backend/agent_engine/tools_registry.py` L62 `raise RegistryError(f"builtin_fetch 只允许 GET, 拒绝登记 {method!r} ({id})")`；引擎装载侧 `agent-engine/tests/builtins.test.ts` L52「非 GET 条目在装载时被丢弃 —— 写方法进不了白名单」、L104「GET-only: 请求方法恒为 GET 且 redirect manual（不跟随跳转）」。 |
| 回环 host | `agent-engine/src/builtins.ts` L27 `INTERNAL_HOSTS = new Set(["127.0.0.1","localhost","::1"])`；L163 `if (!INTERNAL_HOSTS.has(base.hostname))` 拒绝；L175 `redirect: "manual"`；L181 3xx 一律 refuse 不跟随。测试 L83「外部 host → 拒绝, 零请求」。 |
| ≤64KB | 同文件 L29 `MAX_FETCH_BYTES = 64 * 1024`；L195-196 流式累加达上限时只保留 `room` 字节并标 `truncated`。测试 L114「响应 ≤64KB: 超出截断并标注 truncated」。 |
| 登记写方法/动态路径即拒 | `tools_registry.py` L25 `class RegistryError(ValueError)`；L50 `def add_endpoint(`；L60 空 id 拒；L64 `raise RegistryError(f"端点必须是静态绝对路径, 收到 {path!r} ({id})")`（非绝对路径 / 含动态段）。测试 `class TestToolsRegistry`（L58）：`test_builtin_endpoints_are_get_only`（L59）、`test_write_method_rejected_at_registration`（L64）、`test_dynamic_path_rejected`（L70）、`test_relative_path_and_empty_id_rejected`（L77）、`test_registry_paths_are_registered_get_routes`（L84，反向断言白名单路径确为已注册 GET 路由）。 |
| gate=true + `AGENT_ENGINE_TOOLS` unset 仍零工具 | `backend/config/feature_gates.toml:23` `agent_engine = true`；`backend/agent_engine/supervisor.py:44` `env.setdefault("AGENT_ENGINE_TOOLS", "none")`；`agent-engine/src/config.ts:95-96` 未设或 `"none"` → `tools: []`；`agent-engine/src/runtime.ts:109-119` `allowed = options.tools ?? []`，custom tool 仅当 `allowed.includes(t.name)` 才注册。单测 `test_agent_engine_b1.py::test_tools_stay_fail_closed_despite_registry`（L339-344）。**本机实证**：<br>`python3 -c "... load_config({}) → supervisor._env(cfg)"` → `unset -> 'none'` / `explicit -> 'read,builtin_fetch'`<br>`node -e "loadConfig(...).tools"` → `unset -> []`、`none -> []`、`explicit -> ["read","builtin_fetch"]` |

**附带发现（非阻断）**：`builtins.ts` L8 注释称 `::1` 属允许 host，但 L163 用 `base.hostname` 比对，WHATWG URL 对 IPv6 主机解析为 `[::1]`（含方括号）→ `INTERNAL_HOSTS.has("[::1]")` 为假，IPv6 回环实际被拒。方向 fail-safe（不会放行外部地址），但注释与行为不符。

## 2. B1 验证门 — **成立**

```
$ .venv/bin/python3 -m pytest backend/tests/ -k "agent_engine or engine" -q
166 passed, 4731 deselected, 1 warning in 19.32s          # exit 0，0 failed / 0 skipped
$ .venv/bin/python3 -m ruff check backend/
All checks passed!
$ (cd agent-engine && npx vitest run)   →  Test Files 5 passed (5) / Tests 49 passed (49)
$ (cd agent-engine && npx tsc --noEmit) →  TSC_EXIT=0
```

## 3. B2 推手链路 — **成立**

- **gate 早退已删**：`grep -n "is_extension_enabled" backend/scheduler/jobs/maintenance.py` → **整文件零命中**；`intel_extraction_job`（L83 起）函数体无任何 gate 判定，L87 仅 docstring 描述旧行为；实际调用链 L93-99 `intel_service.list_hotspot_candidates` → L103 `create_draft_from_hotspot`。gate 判定已下沉服务层：`backend/services/intel_service.py` L155-160 `_agent_engine_enabled()`（读 `is_extension_enabled("agent_engine")`）、L176 引擎路径入口、L222 降级日志 `"intel 提取降级 ai_hub (agent_engine 关闭或不可用)"` → 满足 §3「gate 开走引擎、关/故障走 ai_hub 现路径」。
- **advice_auto_tick_job 存在 + 1800s + core 无条件**：定义 `backend/scheduler/jobs/maintenance.py`（`# ── advice_auto_tick (B2 / spec §3, 每 30min)` 段，L120-123 常量）；注册 `backend/scheduler/scheduler.py:629-632` `add_job(jobs.advice_auto_tick_job, trigger=IntervalTrigger(seconds=1800, start_date=_now_utc), id="advice_auto_tick")`，与相邻 core job 同块、无 `_is_job_enabled`/扩展映射包裹。
- **相关性 top≤10**：`maintenance.py` L121 `_ADVICE_TICK_TOP = 10`；L157 / L159（interest 不可用 fail-open 原序截断）/ L169（加权排序后截断）。
- **连续 3 败熔断有测试**：实现 L122 `_ADVICE_TICK_FAIL_LIMIT = 3`、L123 settings KV 键、L182-188（进 tick 先判，超限 `return {"skipped": "circuit_open"}`）、L204-212（失败计数 +1、落 KV、`if fail_count >= _ADVICE_TICK_FAIL_LIMIT: break`、成功后清零）。测试 `backend/tests/test_advice_auto_tick.py`：`test_run_advice_tick_breaks_after_three_consecutive_failures`（L95）、`test_run_advice_tick_skips_round_when_circuit_open`（L157）、`test_run_advice_tick_success_clears_fail_streak`（L114）、`test_run_advice_tick_counts_exception_as_failure`（L128）、`test_run_advice_tick_empty_list_is_dedup_skip_not_failure`（L145）、`test_advice_auto_tick_job_swallows_tick_crash`（L173）。链路级另有 `backend/tests/test_pusher_chain_e2e.py`：`test_full_chain_engine_path`（L122）、`test_full_chain_ai_hub_path_when_gate_off`（L141）、`test_advice_tick_skips_intel_without_profile`（L160）。
- **去重按 intel_id**：建议级由 `advice_service.generate_for_intel` 承担——`backend/services/advice_service.py` L249-252 `existing = advice_repo.find_active_anchor(intel_ref, profile.id, None)` / `if existing is not None: skipped.append("dedup")` / `continue`；情报级另有候选 SQL 幂等：`backend/repository/intel_repo.py:95` `AND NOT EXISTS (SELECT 1 FROM intel_items i WHERE i.anchor_hotspot_id = h.id)`（已有情报的热点不再进候选，`intel_service.py` L553 docstring「尚无情报的资讯」同义）。

## 4. B2 验证门 — **成立**

```
$ .venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or extraction" -q
91 passed, 4806 deselected, 1 warning in 14.07s            # exit 0
$ .venv/bin/python3 scripts/generate_meta.py --check        # exit 0
OK: ARCHITECTURE.md matches code ({"jobs": 53, "collectors": 19, "routers": 93, "services": 147, "core_routers": 72})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
```
主张中的 **jobs=53 / routers=93 / services=147 逐项吻合**（`nav_api` 计入 routers、`advice_auto_tick` 计入 jobs、`nav_service` 计入 services）。

## 5. B3 埋点 — **成立**

- **migration 144 含事件类型 CHECK + 双索引**：`backend/repository/migrations/144_nav_events.sql` L12 `CREATE TABLE IF NOT EXISTS nav_events (`、L14 `event TEXT NOT NULL CHECK (event IN ('page_view','chip_click','tab_click','card_click'))`、L22 `idx_nav_events_path_ts`、L24 `idx_nav_events_ts`。**DB 层实证**（内存库执行该迁移后插入 `'nav_click'`）：`CHECK=enforced: CHECK constraint failed: event IN ('page_view', 'chip_cli…`；`INDEXES= ['idx_nav_events_path_ts', 'idx_nav_events_ts']`。
- **批量上限 / stats 行为与测试一致**：`backend/services/nav_service.py` L15 `VALID_EVENTS`、L17 `MAX_BATCH = 50`、L35 非法 event 丢弃、L53 `def record_events(`；`backend/api/nav_api.py` L41 `events: list[NavEventIn] = Field(..., max_length=MAX_BATCH)`（超限 422）、L55 `days: int = Query(30, ge=1, le=365)`。stats 侧 `nav_service.py` L60-69：非整数入参回落 30（L63-65）、`days = max(_DAYS_MIN, min(_DAYS_MAX, days))` clamp 1..365（L66）。对应测试 `backend/tests/test_nav_events.py`：`test_post_over_batch_limit_rejected_422`（L158）、`test_post_invalid_event_rejected_422`（L152）、`test_post_events_returns_201`（L144）、`test_post_empty_batch_ok`（L163）、`test_stats_clamps_days`（L135-137，断言 `stats(0)["days"]==1` / `stats(9999)["days"]==365`）、`test_get_stats_roundtrip`（L168）/ `test_get_stats_default_days`（L180）、聚合与窗口 `test_stats_aggregation`（L72）/ `test_stats_window_excludes_old_events`（L105）、meta 折叠 `test_record_folds_layer_target_into_meta`（L127）、脏事件 `test_record_drops_invalid_event`（L120）。
- **retention 台账 90d + 测试断言**：`scripts/retention.json` L1157-1165 `"table": "nav_events"` / `"ts_column": "ts"` / `"ts_format": "iso"` / `"retention_days": 90` / `"action": "truncate"` / `"scheduled_in": "telemetry_window"`。断言两处：`backend/tests/test_nav_events.py::test_nav_events_registered_in_telemetry_ledger`（L189）与 `backend/tests/test_telemetry_window.py` L87（表集合含 `nav_events`）+ L96 `assert by_name["nav_events"] == 90, "B3: nav_events 90 天滚动清理"`。调度侧由既有 job 承担：`backend/scheduler/scheduler.py:527-529` `add_job(jobs.telemetry_window_job, ..., id="telemetry_window")`。
- **清理路径真删（本 reviewer 独立实证，测试集未覆盖此行为）**：临时库 `init_db()` → 插入 120 天前与 2 天前行 → `run_telemetry_window(dry_run=False, specs=[nav_events])` → `SPEC: 90 truncate ts telemetry_window`；`RUN: {"rows_deleted": 1, "failed": 0, "results": [{"table": "nav_events", "action": "truncate", "retention_days": 9…`；`REMAINING: ['/new']`。
- 测试门：`.venv/bin/python3 -m pytest backend/tests/ -k "nav" -q` → **54 passed, 4843 deselected, 11.01s**（exit 0）。

## 6. 交叉一致性（PLAN §3 / §7 vs 实现）— **不成立（存在未登记漂移与留痕缺口）**

先说已登记项，复核属实：
- **settings 双开关（§0 R1）未实现 → 已如实登记**：全仓 grep `agent_engine\.enabled|agent_engine_enabled` 仅命中 `docs/v0.8.11/V0.8.11_PLAN.md:10` 与 `reviews/B-V0811-B1.md`（后端/前端零实现，仅 `feature_gates.toml:23` 单开关）；登记见 DEV-0444 条目（`DEV_LOG.md` L17 起）与 `reviews/B-V0811-B1.md` 漂移清单，留 B5。判定：**该项漂移已登记**。

未登记漂移 / 缺口（逐条附复现）：

1. **§3 L40 `advice_drafts(status=generated)` 与实现不可调和，且查无登记**。复现：
   `grep -n "class AdviceStatus" -A6 backend/domain/v1_0_models.py` → L203-206 枚举仅 `draft / confirmed / dismissed`（**无 generated**）；`backend/services/advice_service.py` L309 落库 `"status": AdviceStatus.draft.value`；`backend/tests/test_pusher_chain_e2e.py` L134 `assert {r["status"] for r in advice} == {"draft"}`；`grep -in "generated" DEV_LOG.md` → **0 命中**。即任务书所称「已知登记项：advice status=generated vs draft 口径」在仓内**没有登记痕迹**，PLAN 文本也未同批修正 → 违反根 `AGENTS.md`「spec 漂移禁止：同 commit 修正文档或代码，不允许静默漂移」。
2. **§6 L70 `GET /api/v1/advice/?order=relevance`（标注「既有列表 + 排序参数」）后端未实现**。复现：`grep -c "order" backend/api/advice_api.py` → **0**；`backend/services/advice_service.py` L335 `def list_drafts(profile_ref=None, intel_ref=None, advice_type=None, status=None, limit=50)` 无排序入参。→ B4 前端按 relevance 消费该端点时须自行排序，属未登记的接口承诺缺口（超出 §3/§7 字面范围，但同批同表，必须计入）。
3. **§2「工具」行关键文件路径失效**：PLAN 写 `backend/agent_engine/command_guard.py`；实际 `ls backend/agent_engine/` 无该文件（`__init__ / agentdir / client / config / outbound / sessions / skills / streaming / supervisor / tools_registry`），argv 守卫在 `backend/services/command_guard.py`（与根 AGENTS.md 一致）。
4. **B2/B3 批次零留痕 + DEV 号误引**：见 §0 第 3 条——B2/B3 无 DEV 条目；而 `backend/scheduler/scheduler.py:627` 注释写 `# B2 / DEV-0441 推手链路第二段`，`DEV_LOG.md:57` 的 DEV-0441 实为「fix(v0.8.10 易用性): 批量生成端点…」→ **同号异事**，直接违反根 AGENTS.md「DEV 号唯一性：新增条目必须取当前最大号 +1，不得复用历史编号」。
5. **文档精度（轻微）**：§3 L37 标注 `删 gate 早退(maintenance.py L90-93)`，现 `intel_extraction_job` 在 L83；§0 R3 称白名单由 `agent_tools_registry` 声明，实际模块 `backend/agent_engine/tools_registry.py`。
6. **§7 三项本体一致**：migration 144 结构 / nav_api 两端点 / 90 天保留与实现、测试逐项吻合（见主张 5）；`nav_api.py:24` 路由前缀 `/api/v1/nav` 与 §6 表一致。§4 前端映射、§9 门 4（ROUTE_REGISTRY / 硬规则 0）属 B4，已由 `reviews/B-V0811-B4.md` 处置，不在本件判定。

---

## 7. 最终可收口判定

**代码与测试层面：B1~B3 可收口（0 阻断缺陷）** —— 主张 1~5 全部成立，且 DB CHECK 生效、90 天 truncate 真删、fail-closed 工具链两侧行为均由本 reviewer 独立实跑证实。

**治理与文档层面：本批不得直接标「收口完成」** —— 主张 6 不成立，收口前必须补齐：

1. 新增 B2、B3 后端 DEV_LOG 条目（取当前最大号 +1，即 **DEV-0446 / DEV-0447**），并修正 `backend/scheduler/scheduler.py:627` 对 DEV-0441 的错误引用。
2. 同 commit 处理 §3 L40 `status=generated`：改 PLAN 为 `status=draft`（推荐，与 `AdviceStatus` 一致），或按规程在 `docs/audit/` 留痕登记为已知漂移并指定收口批次。
3. 同批处置 §6 L70 `order=relevance`：补实现（`advice_api` + `list_drafts` 排序入参）或显式降级登记为「未实现，留 Bx」。
4. 修正 PLAN §2 `backend/agent_engine/command_guard.py` → `backend/services/command_guard.py`、§0 R3 模块名、§3 L37 行号；提交时把 `docs/v0.8.11/` 纳入版本控制。
5. 建议（非阻断）：`backend/tests/test_telemetry_window.py` 增 1 例断言 `run_telemetry_window` 对 `nav_events` 真删 >90d 行（该行为本轮仅由 reviewer 手工实证，测试集留有空白）；`builtins.ts` IPv6 `::1` 注释与 `hostname` 判定对齐（或改用去括号比较）。

*实测命令与输出：`pytest -k "agent_engine or engine"` → 166 passed；`-k "intel or advice or extraction"` → 91 passed；`-k "nav"` → 54 passed；`ruff check backend/` → All checks passed!；`generate_meta.py --check` → exit 0（jobs 53 / routers 93 / services 147 / core_routers 72）；`npx vitest run` → 49 passed (5 files)；`npx tsc --noEmit` → exit 0；`supervisor._env` / `loadConfig` / sqlite CHECK / `run_telemetry_window(nav_events)` 实跑见 §1、§5。生产库零写入（实证均在内存库或 `tempfile.mkdtemp()` 临时库）。*
