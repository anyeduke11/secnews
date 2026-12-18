# 独立复核：V0110 消融审计（B-V0110-ABLATION）

- **复核时间**: 2026-12-17
- **复核对象**: `docs/audit/V0110_ABLATION_2026-12-17.md` 的 5 条断言
- **复核方式**: 只读；`sqlite3 -readonly backend/hotspot.db` + 运行 `docs/audit/ablation_v0110_runner.py`（临时库）+ ruff + AST 只读脚本 + 12 个测试文件；未修改业务代码或活库。

| # | 断言 | 结论 | 复现命令 | 关键输出/反证 |
|---|---|---|---|---|
| A1 | 12-12~12-16 pi/agnes 每日 ok=0（报告 0/921、0/669）；近 7 日 agnes 47.9% / pi 1.3% / sensenova 45.7% | 成立 | `sqlite3 -readonly backend/hotspot.db "SELECT substr(occurred_at,1,10) d, provider, SUM(ok), COUNT(*) FROM llm_usage_log WHERE occurred_at>='2026-12-08' GROUP BY 1,2 HAVING COUNT(*)>5 ORDER BY 1 DESC"`；`... WHERE occurred_at>='2026-12-09' GROUP BY provider` | 12-12~12-16 每日 pi/agnes 均 `ok=0`；复核时计数 pi `0/926`、agnes `0/672`（比报告多 5/3 条，均为 ok=0，活库在报告后继续写入所致）。`occurred_at>='2026-12-09'` 得 agnes 1243/2602=47.8%、pi 17/1284=1.3%、sensenova 404/884=45.7%（47.9% 系报告采样时分母略小；"近 7 日"实际截点为 12-09，跨 8 个自然日但 12-11 无数据）。结论方向与数值量级均成立。 |
| A2 | runner 可复现 E1（机制在 402 / 去掉中间件 200）、E2（在 blocked/spawned=0 / 去掉后 spawned=1 且 secret_in_argv=true）；报告称 12 项机制全部必需/必需未激活 | 成立（附覆盖缺口） | `PYTHONPATH=. .venv/bin/python docs/audit/ablation_v0110_runner.py` | E1：`expired_POST_cases=402`、`no_middleware_expired_POST_cases=200`、回拨 `state=expired, reason=clock_rollback`；E2：`blocked=true, error=PiUnavailable, spawned=0, audit_lines=1`；去掉后 `spawned=1, secret_in_argv=true`。与报告一致。**覆盖缺口**：runner 仅产出 E1–E9 共 9 个 verdict，报告表中的 E10（FR-4 阈值）、E11（FR-18 告警）、E12（FR-14 S110）不在 runner 内；E12 已由 A3 独立复核成立，E10/E11 本次未独立复现（不构成反证，但不能由 runner 佐证）。 |
| A3 | backend 非测试代码广义 except-pass 65 处且 65/65 带 S110 noqa 原因；`ruff check --select S110 backend/` 退出码 0 | 成立 | `.venv/bin/ruff check --select S110 backend/; echo $?`；AST 脚本按 `ExceptHandler` 且 body 仅 `Pass`、异常类型为 `Exception`/`BaseException`/裸 except 统计，并用正则校验 `noqa: S110` 后有原因文本 | `ruff`: `All checks passed!`，`EXIT=0`；AST：`broad_except_pass 65 with_S110_reason 65 bad 0`。（若把具体异常如 `except sqlite3.Error: pass` 也计入则总数 102，其中 37 处为具体异常，不属于"广义"口径，ruff S110 不报。） |
| A4 | 活库只读计数：org_profiles=4、advice_drafts=12（max 12-03）、attention_events=0、v1_runs=9（全 drill-*/v2-live-*）、intel_items max confirmed=12-10、advice_auto_tick 最新轮 status=ok 且 candidates=0 | 成立 | `sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM org_profiles; SELECT COUNT(*),MAX(created_at) FROM advice_drafts; SELECT COUNT(*) FROM attention_events; SELECT COUNT(*),GROUP_CONCAT(DISTINCT ...) FROM v1_runs; SELECT MAX(created_at) FROM intel_items WHERE status='confirmed'; SELECT job_id,status,started_at,meta_json FROM job_runs WHERE job_id LIKE '%advice%' ORDER BY started_at DESC LIMIT 1;"` | `org_profiles=4`；`advice_drafts=12, max=2026-12-03T10:45:24Z`；`attention_events=0`；`v1_runs=9`，前缀仅 `drill`/`v2-live`；`intel_items` 最新 `status='confirmed'` 的 `created_at=2026-12-10T00:22:59Z`；`job_runs` 最新 `advice_auto_tick-1797441416`：`status=ok, started_at=2026-12-16T17:16:56Z, meta={"candidates":0,"attempted":0,"generated":0,...}`（报告写 16:46，复核时已有更新一轮 17:16，仍为 ok + candidates=0，结论不变）。 |
| A5 | 12 个 FR 测试文件 103 passed | 成立 | `.venv/bin/python -m pytest backend/tests/test_fr16_license.py backend/tests/test_fr11_bypass_guard.py backend/tests/test_fr8_read_surface.py backend/tests/test_fr9_writeback.py backend/tests/test_fr13_learning_loop.py backend/tests/test_fr14_silent_pass.py backend/tests/test_fr14_readonly_guard.py backend/tests/test_advice_trial_tier.py backend/tests/test_llm_degraded_mode.py backend/tests/test_fr18_mcp_tools.py backend/tests/test_fr12_advice_qa.py backend/tests/test_fr7_adoption_boost.py -q -p no:randomly` | `103 passed in 26.95s`（与报告 103 passed in 25.04s 一致）。 |

## 总体判断

**5 条断言全部成立（A2 附覆盖缺口说明）。**

- 核心事实（12-12 起 pi/agnes 0 成功、E1/E2 消融结果、65/65 广义 except-pass 带原因、活库各计数与 `advice_auto_tick` 绿灯空转、103 passed）均按给定命令独立复现，无一条被反证。
- 需向 owner 披露的两点非阻断偏差：
  1. 活库在报告生成后仍有写入（pi +5、agnes +3，均 ok=0；`advice_auto_tick` 最新轮从 16:46 推进到 17:16），报告中的计数是更早快照，结论不变。
  2. 报告"12 项消融"中仅 E1–E9 由 `ablation_v0110_runner.py` 实际产出；E10/E11/E12 的"必需"判定不由该脚本输出（E12 已由 ruff/AST 独立证实；E10/E11 未在本次 2 分钟窗口内复核，建议后续补跑或标注证据来源）。
