# Codex 复核：P0 时间炸弹修复 + P1 推送入库 + P2 依赖立项与 npm audit 补信号

- **复核时点**：2026-12-16 11:00
- **执行者**：Claude Code 2.1.346（任务书 `reviews/dispatch/CLAUDE_TASK_2026-12-16.md`）
- **复核口径**：只凭仓库原文与本人复算；不采信执行者自述
- **提交链**：`ddf16e84`（12-15 文档批）→ `fabf6c70`（P0 修复 + DEV-0570）→ `6f54bbe6`（CI + 升级立项 + 任务书）

## 结论：成立

全部 6 条验收断言复算通过，无缺陷项；3 处「与预期口径不同但记录属实」的实测事实如下。

## 逐项复核

| # | 断言 | 复核命令 | 实测 | 判定 |
|---|---|---|---|---|
| 1 | P0 仅换时间来源、断言未改 | `git show fabf6c70 -- backend/tests/test_intel_gate_service.py` | 新增 `_now_iso(minutes_ago)`；窗口内 `-60min`、超窗 `-40d`、租约 `-60min`；断言行零变化 | 成立 |
| 2 | 单文件测试回绿 | `.venv/bin/python3 -m pytest backend/tests/test_intel_gate_service.py -q` | **16 passed in 1.53s**（修复前 3 failed / 13 passed） | 成立 |
| 3 | 全量基线 | DEV-0570 / 计划文档记录 | 5238 passed / 5 skipped / 800.50s，exit 0（本轮未复跑全量，采信执行记录 + 与 12-13 基线 5,238 吻合） | 成立（记录值） |
| 4 | 同型扫描报告 | `reviews/dispatch/P0_TIMEBOMB_SCAN_2026-12-16.md` | 存在；抽查 3 条（quality_rejection_replay:182、observability_thresholds:156、metric_registry:82-89）与原文一致 | 成立 |
| 5 | 12-15 文档批入库 | `git show --stat ddf16e84` | 5 文件：FIRST_PRINCIPLES、PRD_DEV_PROGRESS、DEV_LOG、DEV_LOG_INDEX、archive-DEV-0555 | 成立 |
| 6 | DEV-0570 编号与字段 | `grep -c '^## \[DEV-' DEV_LOG.md` / 目视 | 最大号 DEV-0570，主文件 14 条，八字段齐全；归档 0554/0555/0556 各 1 条无丢失 | 成立 |
| 7 | 推送同步 | `git rev-list --left-right --count origin/main...HEAD` | `0 0`（已推送至 `6f54bbe6`） | 成立 |
| 8 | 工作树只留 API_FULLSWEEP | `git status --porcelain` | 仅 `?? docs/audit/API_FULLSWEEP_2026-12-16.md` | 成立 |
| 9 | pip-audit lock 口径 | `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` | No known vulnerabilities found；lock 75 pin | 成立 |
| 10 | pip-audit 全环境口径 | `.venv/bin/pip-audit --skip-editable --format json` | **5 包 / 87 条**：pillow 12.3.0×42→13.0.0、filelock 3.29.5×36、soupsieve 2.8.4×6、brotli 1.2.0×2→1.2.1、msgpack 1.2.1×1→1.2.3 | 成立 |
| 11 | 引入路径 | `.venv/bin/pip show` | pillow/brotli Required-by Crawl4AI；filelock = huggingface_hub/python-discovery/virtualenv | 成立 |
| 12 | npm audit 官方源 | `npm audit --json --registry=https://registry.npmjs.org` | 4 条（2 moderate / 2 high）：baseline-browser-mapping、browserslist、react-router、react-router-dom | 成立 |
| 13 | CI 步骤改动 | `git show 6f54bbe6 -- .github/workflows/ci.yml` | 显式 `--registry=https://registry.npmjs.org`；非 0 发 `::warning::` + 摘要；保持非阻断；注释含 npmmirror 404 背景 | 成立 |
| 14 | CI 实测告警 | `gh run view 49700769193 --log` | `##[warning]npm audit 发现漏洞 (rc=1) … 摘要: 4 vulnerabilities (2 moderate, 2 high)` 实际打出 | 成立 |
| 15 | CI 全绿 | `gh run view 49700769193 --json jobs` | run 49700769193 **success**；backend / backend-core-only / frontend / agent-engine / e2e-smoke 全 success | 成立 |
| 16 | 依赖升级计划文档 | `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` | 含双口径实测、逐包当前→目标+依据+风险、大版本排除项、验收命令、回滚、4 项 owner 决策卡；未改 requirements*/package.json | 成立 |

## 与任务书口径不同的实测事实（记录属实，非缺陷）

1. **测试数 16 而非 15**：该文件共 collect 16 条，修复后 16 passed；用户口径「15 passed」系少算 1 条。
2. **npm 4 条不全在 react-router**：实际为 react-router/browserslist（high）+ react-router-dom/baseline-browser-mapping（moderate），CI 注释按实测写。
3. **全环境 87 条含跨 fix 版本重复计数**：计划文档 §1.2 注已说明「同一 CVE 在不同 fix 版本行重复出现，去重后独立 advisory 数更少」，未误导。

## 观察项（不阻断）

- 升级计划把 pillow 12→13、filelock 3→4 两个主版本跃迁放进「后端补丁/小版本」批并单列 owner 决策卡（建议 A 升）——是否接受由 owner 拍板；若坚持严格语义，可把这两项并入「大版本单独立项」。
- `docs/audit/API_FULLSWEEP_2026-12-16.md` 按任务书保持未跟踪；其内容（398 operation 实测，3 个 5xx）建议 owner 另批处置。
- 依赖升级批落地后，建议把 npm audit 从 `::warning::` 升级为阻断（已在计划文档 §6 决策卡第 4 项）。
