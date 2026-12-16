# 任务书：P0 时间炸弹修复 + P1 推送/入库 + P2 依赖升级立项与 npm audit 补信号

> 派发人：Codex。执行者：Claude Code 无上下文实例。仓库：`/Users/duke/Documents/hotspot`。
> 完成后由 Codex 独立复核（按仓库原文复算，不采信自述）。

## 当前事实（2026-12-16 实测，不要重复摸底）

- `pytest backend/tests/test_intel_gate_service.py -q` → **3 failed / 13 passed**（共 16 条）。三条失败：
  `test_expired_lease_is_reclaimable`、`test_concurrent_gate_batch_is_skipped_not_duplicated`、`test_backlog_counts_out_of_window_pending`。
  根因：测试把 `2026-12-08` 硬编码为「今天」，而 `intel_gate_service.DEFAULT_WINDOW_HOURS = 168`（7 天），今天 12-16 已出窗。
- `git rev-list --left-right --count origin/main...HEAD` = `0 2`：未推送的两条提交是 `378fcd21`、`b35390a8`（v0.11.0 B6 文档收口 + 复核留痕）。
- 工作树另有 12-15/16 会话留下的未提交物：`DEV_LOG.md`/`DEV_LOG_INDEX.md`（含 DEV-0569）、`docs/devlog/archive-DEV-0555_DEV-0555.md`、`docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`、`docs/v0.11.0/PRD_DEV_PROGRESS_2026-12-15.md`、`docs/audit/API_FULLSWEEP_2026-12-16.md`（后两者未跟踪）。`原型/README_V3_深度解读demo.html` 已在库中。
- 本机 npm registry = `https://registry.npmmirror.com`，`npm audit` 返回 404 NOT_IMPLEMENTED（盲区）。官方源实测：`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **4 vulnerabilities（2 moderate, 2 high）**，全在 `react-router`/`react-router-dom`。
- CI `frontend` job 现有步骤：`npm audit --omit=dev --audit-level=high || true`（静默吞掉）；后端主 job 的 `pip-audit -r backend/requirements.lock --skip-editable` 是阻断式的；weekly job 是「报告模式 + `::warning::`」。

## 交付物

### P0：修 `backend/tests/test_intel_gate_service.py` 三条时间炸弹
- 把硬编码 `2026-12-08` 改成**相对 now 生成**的 UTC ISO 时间戳（复用 DEV-0565 的「测试与墙钟解耦」手法）：
  「今天/窗口内」用 `now - 1h` 级别相对偏移（勿用固定钟点，避免跨午夜/时区问题），「超窗旧闻」用 `now - 40d`。
- 只改时间来源，**不改任何断言意图与断言值**（除 `now` 相关构造外零语义变化）；`published_at`/`fetched_at`/`ingested_at` 同步相对化。
- 顺手扫 `backend/tests/` 其它硬编码绝对日期的窗口/日期断言：在最终报告里列 `文件:行号 + 是否会随墙钟过期 + 建议`（**只扫不改**，除非扫描发现其它当前已红且同型的用例——那也只在报告里列出并说明未改原因）。
- 验收：`pytest backend/tests/test_intel_gate_service.py -q` → 0 failed；实测 16 collected，如全过应为 16 passed（用户口径说 15，按实测写实数，不许凑数）。

### P1：文档入库与推送
- 先提交 12-15 文档批（一 commit，显式 pathspec）：
  `docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`、`docs/v0.11.0/PRD_DEV_PROGRESS_2026-12-15.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/devlog/archive-DEV-0555_DEV-0555.md`。
  提交信息建议 `docs(v0.11.0): 深度解读第一性原理方案 + PRD 开发进度盘点入册（DEV-0569）`。
- P0 修复单独一 commit：测试文件 + 新增 `DEV-0570` 条目（`DEV_LOG.md`/`DEV_LOG_INDEX.md`；若超 14 条按脚本 `--keep 14` 再拆，归档文件一并入库）。提交信息建议 `test(intel): 修 test_intel_gate_service 三条时间炸弹（相对 now 时间戳）(DEV-0570)`。
- `docs/audit/API_FULLSWEEP_2026-12-16.md` **不在本批范围，保持未跟踪**，最终报告里注明。
- 提交后 `git push origin main`（用户已授权推送）；推送后 `gh run list --limit 1` 记下 run id/状态（不必等待 20 分钟，Codex 复核时再看）。
- 严禁 `git add -A`、`--force`、跳过 hook、改历史条目。

### P2-A：后端补丁/小版本升级批次立项（只出计划，不改依赖）
- 实跑并把结果写进新文档 `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`：
  `pip-audit -r backend/requirements.lock --skip-editable`（用 `.venv/bin/pip-audit`）与 `.venv/bin/pip-audit --skip-editable`（全环境），记录漏洞包/版本/fix 版本/数量。
- 实跑修复后的全量后端基线：`.venv/bin/python3 -m pytest backend/tests/ -q`（约 8–12 分钟），记录 passed/skipped/时长（写入 DEV-0570 的测试验证）。
- 计划文档须含：① 范围（仅 backend 补丁/小版本，逐包列出 当前版本 → 目标版本、依据=漏洞或补丁、风险）；② 排除项（大版本升级如 React 19 / Vite 8 等单独立项，不在本批）；③ 验收命令（pip-audit 清零 + 全量 pytest 不低于本次基线 + ruff + 启动冒烟）；④ 回滚方式（requirements.lock 版本回退）；⑤ 风险与需 owner 拍板项。**本任务不改 requirements*.txt、不升级任何包。**

### P2-B：前端 npm audit 盲区修复（CI）
- 改 `.github/workflows/ci.yml` 的 frontend job「Dependency audit (npm)」步骤：
  - 显式指向官方源：`--registry=https://registry.npmjs.org`（与 runner 默认配置解耦）；
  - 保留非阻断（当前有 4 条已知漏洞，改硬阻断会让 CI 立刻红），但**不再静默**：捕获 rc，非 0 时输出 `::warning::npm audit 发现漏洞 ...` 并回显摘要（对齐 weekly pip-audit 的报告模式惯例）；
  - 注释写明：为何用官方源（npmmirror audit 404）、当前已知 4 条（2 high react-router）留待依赖升级批处理。
- 本地复跑命令验证：`cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` 能复现 4 条；YAML 语法经 pre-commit 的 `ci workflows parse + actions semantics` 校验通过。

## 验收（可数）

① `pytest backend/tests/test_intel_gate_service.py -q`：0 failed（记实数，预期 16 passed）。
② 全量 `pytest backend/tests/ -q`：0 failed（记 passed/skipped/耗时）。
③ `.github/workflows/ci.yml` 的 npm audit 步骤含 `--registry=https://registry.npmjs.org` 且非 0 时发 `::warning::`。
④ `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` 存在，含 pip-audit 实测数字、逐包升级清单、大版本排除项、验收与回滚。
⑤ `git status --porcelain` 仅剩 `?? docs/audit/API_FULLSWEEP_2026-12-16.md`；`git rev-list --left-right --count origin/main...HEAD` = `0 0`。
⑥ `DEV_LOG.md` 最大号 = DEV-0570，条目数 ≤14（超了按脚本拆），八字段齐全。

## 边界

- 可改：`backend/tests/test_intel_gate_service.py`、`.github/workflows/ci.yml`（仅 audit 步骤）、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/devlog/archive-*.md`、新增 `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`、`docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`、`docs/v0.11.0/PRD_DEV_PROGRESS_2026-12-15.md`、`reviews/dispatch/`。
- 只读：`backend/`（除那一个测试文件）、`frontend/`、`backend/requirements*.txt`、`package.json`、`docs/audit/API_FULLSWEEP_2026-12-16.md`、`AGENTS.md`/`CLAUDE.md` 规则块、其它 CI job。
- 预算：≤45 分钟、≤70 次工具调用；触限即写 `reviews/dispatch/BLOCKED_2026-12-16.md` 停下。
- 不 commit/push 无关文件；不跑会写活库的命令（只读 `sqlite3 -readonly`）；不升级依赖。

## 不要

- 不要用固定日期/固定钟点代替「相对 now」；不要改断言语义；不要加 skip/xfail。
- 不要把 npm audit 改成阻断式（已知 4 条会立刻挂 CI）。
- 不要在 `DEV_LOG.md` 中间插条目（用脚本拆分，防吞标题）。
- 不要报告未实际运行的命令结果。
