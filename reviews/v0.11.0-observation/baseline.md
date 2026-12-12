# v0.11.0 测试与门禁基线（B0 · 2026-12-12）

> 采集方式：`git status` clean 前的工作树全量实测（v0.10.0 工作 + v0.11.0 文档均已提交）。
> 后续任何批次完成后测试数不得少于本基线、skipped 不得增加（Spec §0.2）。

## 测试基线

| 项 | 命令 | 结果 |
|---|---|---|
| 后端全量 | `.venv/bin/python3 -m pytest backend/tests/ -q` | **5,089 passed / 5 skipped**（452.65s） |
| 前端全量 | `cd frontend && npx vitest run` | **122 files / 879 tests passed**（11.28s） |
| 类型检查 | `cd frontend && npx tsc --noEmit` | 0 错 |
| 架构数字 | `.venv/bin/python3 scripts/generate_meta.py --check` | OK：57 jobs / 19 collectors / 82 routers / 152 services / 72 core_routers / 154 migrations / 21 mcp_tools；AGENTS.md 7/7 + 版本一致性 |

## 交付链状态（B0 完成后）

- 工作树：`git status --porcelain` = 0 行
- 推送：`git log origin/main..HEAD` = 0 commit（HEAD = 4976b1dd）
- Tag：v0.9.0（1f15fc5c，2026-12-07 收口点）、v0.10.0（4976b1dd）已推送
- 本次入库 5 commit：d6477dcc（backend+scripts+数字文档）/ 7f7f62a8（frontend）/ e5b4a116（v0.10.0 docs）/ 8d216464（v0.11.0 文档）/ 4976b1dd（根杂项）

## 活库关键数字（只读复核基准）

`sqlite3 -readonly backend/hotspot.db`：org_profiles=1；v1_runs=9（生产 0）；receipt 5/9；artifact 8/9；advice_suppressions=381（no_relevant_profile）；adoptions=1（demo_user）；attention_events=0；observability_alerts=263（acked 0）；llm_usage_log 7 日 pi 757/1369、sensenova 584/1368。
