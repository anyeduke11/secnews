# 自动化脚本清单与处置（A1 · 2026-12-24）

> **来源**：`docs/audit/AUTOMATION_REVIEW_2026-12-24.md` §3.3；计划 `docs/superpowers/plans/2026-12-24-automation-remediation.md` A1。
> **口径**：`scripts/` 顶层 `check_*.py` 与 `audit_*.py` 共 **23** 个；其中 **7** 个已接入门禁（CI / pre-commit / hooks / scheduler），其余 **16** 个为孤儿。本表逐个给出处置，本轮只**接入高价值项**，删除/归档留待 owner 拍板（不批量删）。
> **快照说明**：下方「16 个孤儿处置表」是 2026-12-24 初始盘点（含后来接入的 `check_frontend_dead_modules` 与已退役的 `check_v1_endpoint_parity`）；当前本地 16 个不入门禁脚本的权威清单见 `scripts/AGENTS.md`「本地运维 / 审计工具（不入门禁，A1 2026-12-25）」表。

## 已接入门禁（7，保持）
`check_ci_workflows`（pre-commit）、`check_docstrings`（CI+hook）、`check_graph_schema`（CI，本轮移出→见 §2）、`check_prose_numbers`（CI）、`check_retention_decay`（CI，本轮移出→见 §2）、`check_temp_db_sizes`（CI weekly）、`check_warm_refs`（CI）。

## 本轮处置（A3）
- **A3-1**：`check_graph_schema` + `check_retention_decay` 从 CI 移除（断言 gitignored 运行数据，干净 checkout 走 missing→pass 死门、本地必红），本地运维命令保留在 `docs/RUNBOOK.md`。
- **A3-2**：`check_v1_endpoint_parity` 下线（检查已退役的 skill-registry/codegarden/dsh，永不通过）；`check_devlog_coverage` 修「全量索引 + 时间晚于最近提交」双条件（见 §3）。

## 16 个孤儿处置表

| # | 脚本 | 用途（实测） | 处置 | 本轮接入？ | 依据 |
|---|---|---|---|---|---|
| 1 | `check_frontend_dead_modules` | 前端可达性：359 源文件 / 348 可达 / **11 不可达**（含两个整模块 InboxScanner、WikiItemBrowser） | **接入 CI**（前端 job，advisory） | ✅ 本轮 | 机械可复算，发现真实死代码；advisory 不阻断 |
| 2 | `check_router_fragmentation` | router 碎化体检（行数/方法数），rc=0 | 接入 CI（advisory） | 后续 | 与 `check_api_layer_guard` 有重叠，先观察 |
| 3 | `check_endpoints` | 需活后端；输出 `/api/health: status=ok` | **keep（本地）** | 否 | 依赖活后端，CI 无法跑；RUNBOOK 登记 |
| 4 | `check_workstation_runtime` | 需活环境；rc=1 因端口探测环境相关 | **keep（本地）** | 否 | 依赖本机运行态；RUNBOOK 登记 |
| 5 | `check_source_fetch` | 需 args（`--offline` 等），live 抓取 | **keep（本地）** | 否 | 主动出网，不能入 CI；RUNBOOK 登记 |
| 6 | `check_practice_domain_lexicon` | 词表评测，rc=0 | keep（本地） | 否 | 评测类，需人工判读 |
| 7 | `audit_quality_gates` | 质量门审计（DB） | keep（本地） | 否 | 一次性审计工具 |
| 8 | `audit_zero_consumption_endpoints` | 零消费端点审计（DB） | keep（本地） | 否 | 已在 `zero_consumption_disposition_2026-12-22.md` 用过 |
| 9 | `audit_dead_source_triage` | 离线源诊断 | keep（本地） | 否 | 已产出 `reports/dead_source_triage.*` |
| 10 | `audit_interest_hit_rate` | 兴趣引擎命中率 | keep（本地） | 否 | 周期性人工审计 |
| 11 | `audit_interest_recalibration` | 兴趣权重校判定 | keep（本地） | 否 | 同上 |
| 12 | `audit_network_paths` | 抓取网络路径清单 | keep（本地） | 否 | 已产出 `reports/network_paths.*` |
| 13 | `audit_practice_domain_sample` | 实践域人评采样 | keep（本地） | 否 | 人评流程，非机械门 |
| 14 | `audit_source_value` | 源有用性排行 | keep（本地） | 否 | 已产出 `reports/source_value.*` |
| 15 | `check_devlog_coverage` | DEV_LOG↔git 对账 | **修（A3-2）** | ✅ 本轮修 | 见 §3 |
| 16 | `check_v1_endpoint_parity` | v1 端点对齐 | **下线（A3-2）** | ✅ 本轮 | 检查已退役域，无价值 |

> 「keep（本地）」= 不进 CI、不删，保留为运维/审计工具；建议后续统一加 `scripts/AGENTS.md` 注释说明「本地工具，不入门禁」，或按 owner 拍板迁入 `scripts/legacy/`。

## 3. `check_devlog_coverage` 修正口径

- **旧行为**：只比对 `DEV_LOG.md`（最近 14 条）↔ 全量 git，导致历史已归档的 237 条被误判「提交未落台账」。
- **新行为**：① DEV_LOG 编号集 = 主文件 + `DEV_LOG_INDEX.md` 全量索引；② 仅当「提交引用某编号且该提交时间 **晚于** 最近一条已登记提交时间」才判 unlogged（会话进行中/尚未提交的条目不误报）。
- **验证**：见 DEV-0592 实测输出。

## A1 收尾（2026-12-25，按建议：AGENTS 注记，不迁目录）

- 在 `scripts/AGENTS.md` 新增 **「本地运维 / 审计工具（不入门禁，A1 2026-12-25）」** 节：逐个登记本表「keep（本地）」
  与留本地的 `check_*` / `audit_*`（16 项）+ 不入门禁的理由；并列「已接入门禁 6 个」与「已退役 1 个」作对照。
- **未**迁入 `scripts/legacy/`（不改名/不搬目录 → RUNBOOK 与脚本互引路径不变）；**未**删任何脚本。
- 验收：`scripts/AGENTS.md` 覆盖全部「不入门禁」脚本；`generate_agent_docs --check` / `check_prose_numbers --check` / docstrings 不破。
