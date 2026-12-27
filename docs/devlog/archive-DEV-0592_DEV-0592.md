# DEV_LOG 归档：DEV-0592 ~ DEV-0592

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-27 23:43 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0592] 2026-12-24 · 自动化门禁卫生 A3（去死门 + 退役/修陈旧工具 + 接入前端死代码 advisory）

- **时间**: 2026-12-24
- **类型**: 自动化门禁卫生（按 `2026-12-24-automation-remediation.md` A3 / A1 落实，owner 批准「按建议」）
- **关联模块**: `ci:backend`, `ci:frontend`, `scripts:devlog_coverage`, `scripts:retired`, `docs:runbook`
- **关联文件**: `.github/workflows/ci.yml`、`scripts/check_devlog_coverage.py`、`scripts/retired/check_v1_endpoint_parity.py`（git mv）、`docs/RUNBOOK.md`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`
- **问题描述**: 评审发现门禁自身卫生差 —— `check_graph_schema`/`check_retention_decay` 断言 gitignored 运行数据（CI 干净 checkout 走 missing→pass 死门、本地必红）；`check_v1_endpoint_parity` 检查已退役域恒不过；`check_devlog_coverage` 按最近 14 条误判 237 条历史提交为漏记；`check_frontend_dead_modules` 发现 11 个真实死模块却未入门禁。
- **实现思路**（决策卡建议项）：
  - 决策卡 2 → **B**：从 CI `backend` job 删除 2 个死门 step，本地运维命令移入 `docs/RUNBOOK.md`（新增「本地运维与审计工具（不入门禁）」节）。
  - 决策卡 3 → A+B：`check_v1_endpoint_parity` `git mv` 到 `scripts/retired/`（docstring 加退役横幅）；`check_devlog_coverage` 改读 `DEV_LOG_INDEX.md` 全量索引，且「unlogged」仅计**晚于最近已登记提交**的引用。
  - A1：`check_frontend_dead_modules` 接入 CI `frontend` job（advisory，`continue-on-error`），不进阻断。
- **核心变更**:
  - `ci.yml`：删除 `graph schema check` / `retention health check` 两 step；`frontend` job 增 `Frontend dead modules (advisory)` step。
  - `check_devlog_coverage.py`：`_devlog_ids()` 合并主文件 + 索引；`_commits()` 带提交时间戳；unlogged 仅取 `ts > latest_logged_ts`，历史未登记降为 INFO。
  - `scripts/retired/check_v1_endpoint_parity.py`：退役横幅 + 移出 `scripts/` 顶层。
  - `docs/RUNBOOK.md`：登记 2 个移出 CI 的运维脚本 + 孤儿本地工具 + 退役 + advisory。
  - `docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`：16 孤儿处置表（新）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python3 scripts/check_ci_workflows.py` → `check-ci-workflows-ok (1 file(s))`（ci.yml 语义合法）
  - `.venv/bin/python3 scripts/check_devlog_coverage.py` → `[FAIL] 提交未落台账 0`、`结论: 无台账漏记`（旧版为 237）；`DEV_LOG 条目 436`（读索引后）
  - 负例：注入 `DEV-9999` 假提交（ts 晚于全部已登记）→ exit 1、FAIL 命中（守卫可失败）
  - `check_frontend_dead_modules` 从仓库根运行 OK（11 不可达）；CI step shell 计数 `N=11` 实测吻合
  - `ruff check scripts/check_devlog_coverage.py` → All checks passed
  - `check_docstrings` / `check_warm_refs` / `generate_meta --check` / `generate_agent_docs --check` 均 OK（移除 2 个死门后其余门全绿）
- **潜在风险**: ① CI 改动未在远端 runner 实跑（本地 `check_ci_workflows` 语义校验 + shell 逻辑本地复算通过）；② `check_devlog_coverage` 仍为孤儿（未入门禁），本轮只修口径未接入；③ advisory 前端死代码 11 个含两个整模块（`InboxScanner`/`WikiItemBrowser`）是否删需 owner 判；④ 全量后端 pytest 未复跑。
