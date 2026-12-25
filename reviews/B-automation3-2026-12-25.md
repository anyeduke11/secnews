# 独立复核：自动化 A4 / A8 / A2 / A6 / A7 落实批次（2026-12-25）

> 复核者：无上下文、只读（`fork_turns=none`，视角 = 「断言是否成立 + 守卫能否失败」）。
> 未修改仓库任何文件，未 commit；活库仅 `file:backend/hotspot.db?mode=ro` 只读；临时探针只写 `/tmp/review_probe/`。
> 范围：`backend/tests/test_route_smoke.py`、`backend/observability_records.py`、`backend/api/observability_metrics_api.py`、`scripts/hooks/post_edit_quality.py`、`.github/workflows/ci.yml`(weekly-m2-verify)、`docs/RUNBOOK.md`(A7 节)、3 个新测文件、`DEV_LOG.md` DEV-0597、`docs/superpowers/plans/2026-12-24-automation-remediation.md` A4/A8/A2/A6/A7 节。

**总判：成立**（阻断项为空。① 中 5 条均为措辞/覆盖缺口/守卫强度类非阻断备注）

---

## ① 可复现问题清单（均非阻断）

1. **计划文档「67 个…进入处理层」为 overstated** — `docs/superpowers/plans/2026-12-24-automation-remediation.md:145-149`
   - 复现：`.venv/bin/python3 -m pytest /tmp/review_probe/test_probe5.py -q -s 2>&1 | grep -E "^BYCODE|^N422"`
   - 实测：`BYCODE {404: 26, 201: 3, 400: 14, 200: 13, 422: 11}` · `N422 11`
   - 结论：56/67 进入业务/处理层（16 条 2xx；40 条业务 4xx），**11/67 停在 422 校验层**（`_smoke_val` 不读 `pattern`、不处理 path 参数类型：`scenario`/`protocol`/`kind`/`action_id` 等）。`test_valid_body_smoke_does_not_500` 仍有效（见 C-A4-2），但「67 个都进入处理层」不确。

2. **12-25 的 job_runs 措辞不准** — 计划同段 / `DEV_LOG.md` DEV-0597「12-25 仅 00–01（01:19 后停）」
   - 复现：`sqlite3 "file:backend/hotspot.db?mode=ro" "SELECT COUNT(*), MIN(started_at), MAX(started_at) FROM job_runs WHERE job_type='intel_extraction' AND started_at >= '2026-12-25'"`
   - 实测：`1 | 2026-12-25T00:47:49.278887+00:00 | 2026-12-25T00:47:49.278887+00:00` → **只有 1 行（00 时桶），01 时桶为空**。若「00–01 时段」意指「仅落在 00:00–01:59 窗口内」则成立；若指「00 时与 01 时两桶均有行」则不成立。

3. **文档陈旧：`backend/tests/test_route_smoke.py:24-28` 说「三个 advisor 推荐端点」，但 `EXCLUDED_PREFIXES` 只列 2 条**，且 `openapi()` 里只有 2 条 `/api/interest/*/recommandations`。

4. **`test_operation_smoke_coverage_guard` 自指式** — `backend/tests/test_route_smoke.py:231-250`：`expected` 与 `_all_smoke_ops()` 用同一套 `_FULL_SKIP`+`_is_excluded` 过滤，新增路由时两侧同增，不会「新增漏网即红」（只有 `_all_smoke_ops` 自己的过滤被改坏时才红）。

5. **`_smoke_val` 不看 `pattern`** — `backend/tests/test_route_smoke.py:87-107`（是第 1 条的根因，也让 11 条 op 到不了处理层）。

## ② 独立算出的关键数字（与文档对比）

| 量 | 复核实测 | 文档/计划 | 对比 |
|---|---|---|---|
| `_valid_body_ops()` | **67** | 67 | 一致 |
| `_all_smoke_ops()` | **381** | 381 | 一致 |
| `openapi()` 全量 operation | **395** | 395 | 一致 |
| 显式排除 operation | **14**（agent-engine 10 + `/api/events` + `/api/proxy/test` + 2×interest） | 14 | 一致 |
| 4 个测试文件 pytest | **20 passed** | 20 | 一致 |
| weekly feeders（≥4） | **5**（4 报告步 + summary 步） | ≥4 | 一致 |
| intel 12-24 桶 | **24 桶 / 24 行（22 ok + 2 failed）** | 同 | 一致 |
| intel 12-25 | **1 行（00:47 ok）** | 「仅 00–01 时段」 | ⚠ 见①-2 |
| `test_action_ops_generate_api.py` | **3 passed** | 3 | 一致 |
| valid-body 状态分布 | 16×2xx（13·200+3·201）· 40×业务4xx（26·404 + 14·400）· 11×422 | 「进入处理层」 | ⚠ 56/67 |

另：`test_api_observability.py + test_observability_integration.py + test_action_ops_generate_api.py` → **25 passed**；`test_llm_observability + test_ops_runs + test_repo_write_guard + test_llm_settings_api` → **57 passed**。

## ③ 断言表

| 编号 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|
| C-A4-1 | **成立** | `.venv/bin/python3 -c "…print(len(m._valid_body_ops()), len(m._all_smoke_ops()), len(all_ops))"` | `67 381 395`；14 条差集全部为 `_FULL_SKIP`/`EXCLUDED_PREFIXES` 命中 |
| C-A4-2 | **成立** | ① 67 条分布探针（`/tmp/review_probe/test_probe5.py`）；② `/tmp/review_probe/test_probe3.py`（把 `GenerateActionRequest` 换为缺 `submitted_by` 的同构模型） | ① 56/67 进业务层（16 条 2xx，含 `POST /api/v1/cases` 201、`/api/wiki/write` 200 等）；② 同一 valid body 打 `/api/v1/actions/generate` → **500** `'_NoSubmitBy' object has no attribute 'submitted_by'` ⇒ `test_valid_body_smoke_does_not_500` 会红；`_valid_body_ops()` 确实含该端点 |
| C-A4-3 | **成立**（余量 7） | 读 `backend/tests/test_route_smoke.py` 的 `assert len(ops) >= 60`，当前 67 | 跌到 <60 必红；67→60 之间 7 条余量不报警 |
| C-A8-1 | **成立** | `grep -n "_note_write_failure\|log.debug" backend/observability_records.py`；job_runs INSERT/UPDATE 在 backend 内全量 grep | 4 写点（:78 / :107 / :129 / :153）全走 `_note_write_failure`；job_runs INSERT/UPDATE 只在 `observability_records.py` 这 4 处（+测试）；job_runs 路径无 `log.debug`（残留 `log.debug` 属 agent_runs/process_event/audit/api_call/stage_span，不在本范围） |
| C-A8-2 | **成立** | 读 `backend/api/observability_metrics_api.py` get_summary + `backend/observability_records.py` `__all__`；`test_summary_endpoint_surfaces_write_failures` | `"write_failures": write_failures_snapshot()`；`__all__` 列有 `"write_failures_snapshot"`；用例在 20 passed 中 |
| C-A8-3 | **成立（但只有 1/3 用例会红）** | `/tmp/review_probe/test_probe4.py`（把 `_note_write_failure` monkeypatch 成 no-op 后跑 `start_job_run`） | `REVERT rid=None before=0 after=0 -> test1 WOULD FAIL = True`。回退只红 `test_start_job_run_failure_is_counted`；`success_does_not_count` 与 `summary_endpoint_surfaces_write_failures` 在「仅改回 log.debug」下仍绿（整块回退时 collection 也会炸/或 test3 红） |
| C-A8-4 | **基本成立（措辞见①-2）** | 只读 SQL 12-24 分桶 + 12-25 MIN/MAX | 12-24：`failed|2`、`ok|22`、`24|24`（24 桶）；12-25：`1|00:47:49…`（仅 1 行、00 时桶） |
| C-A2-1 | **成立** | 读 `scripts/hooks/post_edit_quality.py` | 两 glob：`^backend/api/.*_api\.py$` / `^frontend/src/api/.*\.ts$`；两分支仅 `notes.append`（warn-only），无 `_run`；注：`backend/api/*.py` 本就命中既有 `DOCSTRING_GLOB` → 仍会跑 `check_docstrings.py` 子进程（既有行为，非测试）。盲点：`*_router.py`（如 observability_router.py）不匹配 |
| C-A2-2 | **成立（2/3 会红）** | 读 `backend/tests/test_post_edit_hook_feedback.py` | 去掉任一 glob：前两用例红；第 3 用例是负向守卫（守 GLOB 过宽），回退后仍绿 |
| C-A6-1 | **成立** | `.venv/bin/python3 scripts/check_ci_workflows.py`；yaml 探针读 weekly job | `check-ci-workflows-ok (1 file(s))`；steps=8、feeders=5（4 报告步 + summary 步自读）；`if: always()` 1 个且写 `GITHUB_STEP_SUMMARY`；`::warning::pip-audit` in run=True、`::error::pip-audit` in run=False |
| C-A6-2 | **成立（3/3 会红）** | 读 `test_weekly_summary_ci_guard.py` | 删 summary 步→1红；feeders 归到 1（<4）→2红；warning→error→3红 |
| C-A7-1 | **成立** | `sed -n 446,470p docs/RUNBOOK.md`；`.venv/bin/python3 -m pytest backend/tests/test_action_ops_generate_api.py -q` | 节在 :446；:448「P0/P1…7 天内」、:449/:454「接受风险（owner 签字）」、:457-465 F-01 样例；测试文件存在 → **3 passed**；回退可信：同构负例得到 500（见 C-A4-2②），两用例断 `status_code == 200` 必红 |
| C-X-1 | **成立** | 4 测试文件 pytest；ruff check 8 个触碰文件；`generate_meta.py --check` | 20 passed in 2.97s；All checks passed!；OK: ARCHITECTURE.md matches code（85 routers / 79 core / 158 services / 58 jobs / 19 collectors / 169 migrations / 21 mcp_tools）+ AGENTS 校验 OK |
| C-X-2 | **无阻断回归风险** | 既有 observability / ops_runs / settings 测试实跑 | 既有 summary 断言均为子集断言（`data["total"]` / `"p95_latency_ms" in data` 等），25 passed；新 glob 只命中真路由/真前端 API 目录；无 `__all__`/导出数量断言受影响（57 passed） |

## ④ 阻断项 + 非阻断备注

**阻断项：无**

非阻断备注：
- `write_failures` 加键：既有 `/api/observability/summary` 测试只做子集断言；前端 `secnews.ts` `getJSON<T>` 泛型无运行期校验 → 不破；`_WRITE_FAILURES` 是进程级字典、无 per-test 复位，但新测只用前后差值，前置用例只会让它非零，不影响断言。
- `post_edit_quality` 新 glob 不会误报无关文件：只命中 `backend/api/**/*_api.py` 与 `frontend/src/api/**/*.ts`（含 `advice.flow.contract.test.ts`，提示跑契约测试仍合理）；盲点是 `*_router.py` 不触发提示。
- `test_operation_smoke_coverage_guard` 自指式（见①-4），不是真「新增漏网即红」的守卫。
- `_smoke_val` 不处理 `pattern` / path 参数类型 → 11 条 op 停在 422（见①-1/5），是 A4 的真实覆盖缺口（非阻断）。
- `test_valid_body_smoke_does_not_500` 自身没有「至少发 N 条 / 至少 N 条 2xx」的下界断言，靠独立 `test_valid_body_smoke_coverage_guard`（≥60，余量 7）兜底。
- 新测文件的回退拦截面：`test_observability_write_failures.py` 仅 1/3、`test_post_edit_hook_feedback.py` 仅 2/3 会在「功能回退」时红；其余是成功路径/负向守卫（设计如此，但「3 用例钉 3 态」不宜读作 3 条全为回退守卫）。

## ⑤ 总判

**成立**（阻断项为空。① 中的 5 条均为措辞/覆盖缺口/守卫强度类非阻断备注）。

---

## R2（2026-12-25，第二轮复验：① 的 5 条非阻断备注的补做）

> 复核者：同一无上下文只读 reviewer（`/root/review_a4a8a2a6a7`），未改仓库文件，探针只写 `/tmp/review_probe/`。
> **总判：成立**（R2-1..6 全部成立；无未闭合项，无阻断项）。

| 编号 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|
| R2-1 | **成立**（66/67 进业务层；剩 1 条 = `match_kind` 自定义 422） | `.venv/bin/python3 -m pytest /tmp/review_probe/test_probe6.py -q -s 2>&1 \| grep -E "^BYCODE\|^N422\|^422\|^NOPS"` | `BYCODE {404: 29, 201: 4, 400: 17, 200: 16, 422: 1}` · `N422 1` · `422 ('POST','/api/quality/custom-rules',… "expert match_kind 须为 [...]")` · `NOPS 67 NSMOKE 381` → 2xx=20、业务 4xx=46、422=1（合 67）；该 422 由 `backend/api/quality_rules_api.py:68-70` 在 pydantic 校验后的处理器内抛（自定义校验），非 5xx |
| R2-2 | **成立**（改排除名单会红） | 探针把 `EXCLUDED_PREFIXES` 加 `"/api/health"` 再调 guard | `GUARDRES base_ok=True after_add_excl -> FAILED: operation 冒烟覆盖 380/395，缺口 15 ≠ 14`；代码在 `backend/tests/test_route_smoke.py:293-299`；新增路由两侧同增（gap 不变）；静默加排除 / 改 `_FULL_SKIP` / 收窄 method 白名单 → gap>14 必红；删排除 → gap<14 也红 |
| R2-3 | **成立** | `grep -n "两个 advisor" backend/tests/test_route_smoke.py`；`.venv/bin/ruff check` 8 个触碰文件 | :26「- 两个 advisor 推荐端点」（原「三个」已改）；ruff `All checks passed!`（含新 `import re` 的 import 顺序） |
| R2-4 | **成立**（措辞与实测一致） | `sed -n 143,160p docs/superpowers/plans/2026-12-24-automation-remediation.md`；`sed -n 7,40p DEV_LOG.md`；对照 sqlite3 读数 | 计划/DEV_LOG 均「66/67 进业务层（20×2xx + 46×业务 4xx）、余 1 条 match_kind 自定义校验」「381/395，缺口 14」「12-24 00–23 时 24/24（22 ok + 2 failed）」「12-25 仅 1 行（00:47 时桶）」；实测 67 / 381 / 395、24 桶、12-25 `1\|2026-12-25T00:47:49…` → 逐项一致 |
| R2-5 | **成立** | ① 4 文件 pytest；② `-k "observability or route_smoke or hook or weekly or job_runs or job_metrics"`；③ `generate_meta.py --check` | ① **20 passed**（3.36s）；② **169 passed, 5251 deselected**；③ `OK: ARCHITECTURE.md matches code ({"jobs":58,"collectors":19,"routers":85,"services":158,"core_routers":79,"migrations":169,"mcp_tools":21})` + 两行 AGENTS 校验 OK。另：`test_route_smoke.py` 单跑 11 passed；`check_prose_numbers --check` OK、`check_docstrings` 369 模块 OK |
| R2-6 | **成立**（①-1..5 全部闭合） | 逐条见下 | ①-1→已改 66/67（实测一致）；①-2→12-25 改「仅 1 行 00:47 时桶」；①-3→docstring 改「两个」；①-4→guard 改 `gap == 14`（实测可失败）；①-5→加 `_pattern_sample` / `_smoke_url` / `_path_param_value`（422 从 11→1，66/67 到业务层） |

**R2 非阻断小备注**：`ok2xx >= 12` 下界 vs 实测 20（余量 8）；剩 1 条 422 抛在 `backend/api/quality_rules_api.py` 处理器内（严格说 67/67 都进了处理函数）；`_pattern_sample` 只处理简单 `^(a|b)$` 形式（复杂 pattern 回退类型值）。
