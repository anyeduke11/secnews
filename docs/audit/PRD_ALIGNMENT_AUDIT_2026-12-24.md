# PRD / 门禁对齐审计 — 2026-12-24（自动化门禁卫生 A3 + A1）

> 依据项目规则 7（重大设计/计划变更写对齐审计）。本文件只登记**门禁/CI 口径变更**（不涉及产品 FR），对应计划 `docs/superpowers/plans/2026-12-24-automation-remediation.md` 的 A1 / A3。
> 评审与证据源：`docs/audit/AUTOMATION_REVIEW_2026-12-24.md`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`。

## 1. CI `backend` job 变更（决策卡 2 = 选项 B）

| 变更 | 改前 | 改后 | 原因 |
|---|---|---|---|
| 删除 `llm-wiki-2.0 graph schema check` | step 存在，断言 `llm-wiki-2.0/graph.json` | step 移除 | 该目录 `.gitignore` 忽略，CI 干净 checkout 无文件 → 脚本 missing→SKIP 通过（假绿）；本地有运行数据则必红（噪声） |
| 删除 `llm-wiki-2.0 retention health check` | step 存在，断言 `llm-wiki-2.0/retention.json` | step 移除 | 同上；且 retention 健康度口径与 `retention_decay` job 的 Ebbinghaus 衰减语义存在张力 |

> 运维价值未丢失：两命令保留在 `docs/RUNBOOK.md`「本地运维与审计工具（不入门禁）」，本地有数据时手动跑。
> 未改动：`check_graph_schema.py` / `check_retention_decay.py` 脚本本体（文件保留，只是不再被 CI 调用）。

## 2. CI `frontend` job 变更（A1 接入）

| 变更 | 改前 | 改后 | 原因 |
|---|---|---|---|
| 新增 `Frontend dead modules (advisory)` | 无 | `check_frontend_dead_modules.py` + `continue-on-error: true` | 发现 11 个从入口不可达的源文件（含 2 个整模块），advisory 仅告警不阻断（死代码需人工判误报） |

## 3. 脚本退役 / 修正

| 脚本 | 变更 | 原因 |
|---|---|---|
| `scripts/check_v1_endpoint_parity.py` | `git mv` → `scripts/retired/`，加退役横幅 | 检查 skill-registry/codegarden/dsh 等 2026-11 已退役域，恒 `58/73` 不通过；从未接入任何门禁 |
| `scripts/check_devlog_coverage.py` | 改读 `DEV_LOG_INDEX.md` 全量索引；unlogged 仅计「晚于最近已登记提交」的引用 | 旧版只比主文件 14 条，误判 237 条历史提交漏记；修正后实测 0 漏记，负例仍可失败 |

## 4. 未变更 / 边界

- **不增一级入口**（NAV4 不变）；本批不涉及前端路由/组件。
- **不改调度频率**（A8 归因后未动 APScheduler misfire/coalesce 策略；是否要求严格 hourly 需 owner 决定）。
- **活库只读**：本批未写活库；A8 诊断全部 `mode=ro`。
- **实现与验证分离**：本批收尾派无上下文只读 reviewer → `reviews/B-automation2-2026-12-24.md`。

## 5. 复验

- `python scripts/check_ci_workflows.py` → `check-ci-workflows-ok`
- `python scripts/check_devlog_coverage.py` → 0 漏记；负例（注入 DEV-9999）exit 1
- `ruff check scripts/check_devlog_coverage.py` → clean
- `generate_meta --check` / `generate_agent_docs --check` / `check_docstrings` / `check_warm_refs` → OK
