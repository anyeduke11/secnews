# DEV_LOG 归档：DEV-0589 ~ DEV-0589

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-26 16:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0589] 2026-12-23 · v0.11.0 Day2 PRD draft.5（硬伤 P1–P9）与 K1 口径统一（P0-5 / P0-6）

- **时间**: 2026-12-23（Day2）
- **类型**: 文档口径收口 + K1 分母口径修复（审计补齐 P0-5 / P0-6）
- **关联模块**: `docs:prd`, `services:kernel_kpi`, `tests:kernel_kpi`, `audit:prd_alignment`
- **关联文件**: `docs/v0.11.0/V0.11.0_PRD.md`、`backend/services/kernel_kpi_service.py`、`backend/tests/test_kernel_kpi.py`、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-22.md`、`docs/v0.11.0/PROGRESS.md`、`docs/superpowers/plans/2026-12-22-v0.11.0-audit-remediation.md`
- **问题描述**: 2026-12-22 审计 §1.2 列 PRD draft.4 硬伤 P1–P9（D17/D18 并存、FR-4 三重门槛、FR-2 口径冲突与 pi 无 baseline、头部基线/tag 过时、§1.1 数字过时、drill 口径错误、无样本放行≠达成、FR-15 实现写错、K1 双口径）；且 `kernel_kpi_service.k1_conversion` 分母用 `ingested_at` 与 PRD `published_at` 不一致（1/1083=0.09% vs 1/766=0.13%）。
- **实现思路**: 按 §G.0 已生效裁决（D-02/D-03/D-04）统一口径：PRD 只留 D18、观察窗门槛单一化、FR-2 固定窗口 per-provider + `not_evaluated`；K1 主值切 `published_at`+quality≥60，并保留 `ingested_at` 对照字段（D-04=①+③），返回字段向后兼容。
- **核心变更**:
  - PRD 升 `v0.11.0-draft.5`（2026-12-23）：P1–P9 全消解；§9 新增发布门三态表（pass/fail/not_evaluated，not_evaluated 单列不记通过）；F5 字段级口径补全（FR-3/5/6/7/9/10/11/16/18）；FR-5 端点纪律登记（不增端点 + `escalate` / 旧 `/api/agents/*` 410 退役）；附录 A 改 macOS 可用 `python3` 只读连接；附录 B 修订记录更新。
  - `kernel_kpi_service.k1_conversion`: `denominator` = `hotspots WHERE published_at >= since AND COALESCE(quality_score,0) >= 60`；新增 `intel_rows_published`（同值）与 `intel_rows_ingested`（`ingested_at >= since` 对照）；`value/numerator/trace_rate/traced/intel_rows/source` 保留；模块 docstring 与 `source` 说明同步 D-04。
  - 测试 `test_kernel_kpi.py`: 新 `_hotspot_window` helper；新增 `test_k1_denominator_is_published_at_with_quality_gate`（A published 内/ingested 外、B 反之、C quality=30、D quality=60 边界 → 主分母 2 / 旧口径 3；trace_rate 不受口径影响）与 `test_k1_zero_published_denominator_returns_none`（主分母 0 → `value=None`，`intel_rows_ingested=1` 可区分）；既有 `test_k1_conversion_and_traceability` 独立 SQL 改 D-04 口径。
  - 审计留痕 §6：P1–P9 对照表、K1 只读复算与归因（供给枯竭为主 + 口径差为辅，trace 未坏）、代码联动表、未决事项与复验日期。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python3 -m pytest backend/tests/ -k "kernel_kpi or kpi" --tb=short -q` → 20 passed, 5348 deselected
  - `python3 scripts/generate_meta.py` → `{"jobs": 58, "collectors": 19, "routers": 85, "services": 158, "core_routers": 75, "migrations": 169, "mcp_tools": 21}`；`--check` OK；`generate_agent_docs.py --check` OK
  - `ruff check backend/services/kernel_kpi_service.py backend/tests/test_kernel_kpi.py` → All checks passed
  - PRD 旧口径 Grep（`D17`/`≥5 天`/`desktop/main.js`/`25/25`/`82 routers`/`82 /`/`5089`/`D9-D17`）→ 0 命中
  - 只读复算（2026-12-23T01:58Z since）：published+quality≥60 = 708、ingested = 1080、knowledge 7d = 1 → 主值 0.14%、旧口径 0.09%
- **潜在风险**: ① `scripts/drill_v3.py::conversion_rate_7d` 仍用 `ingested_at`（不在 P0-6 Files，已登记 P2-3 同步，未静默）；② PRD draft.5 落盘日期取实际系统日期 2026-12-23（计划写 2026-12-22），全文一致；③ 全量回归与独立 reviewer 复核属 P0-8 / D3。
