# DEV_LOG 归档：DEV-0585 ~ DEV-0585

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-25 21:56 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0585] 2026-12-21 · P0-1 批次收尾：A6/A7 复核项闭合（全量实测 + CI 双证据，零生产代码改动）

- **时间**: 2026-12-21 07:45–08:05
- **类型**: 复核闭环登记（零代码改动；补 DEV-0575 批次遗留的两项「无法判定」）
- **关联模块**: `process:release-gate`, `tests:full-suite`
- **关联文件**: `reviews/B-P0P1P2-2026-12-18.md`（A6/A7 原判不成立/无法判定）、`reviews/B-P0P1P2-2026-12-19-r2.md`（A6 转成立）、`backend/tests/test_route_smoke.py`、`backend/services/security_entity_service.py`、`backend/tests/test_api_fullssweep_regressions.py`
- **问题描述**: DEV-0575（3 个线上 5xx + 路由冒烟门禁）收口时，独立复核 A6 判「不成立」（计划要求拆 service 未拆）、A7 判「无法判定」（全量后端测试未由复核方独立跑）。两项若悬空，v0.11.0 发布门无法凭证据关闭。恢复会话后需以本机实测 + CI 记录把两项落地。
- **实现思路**: 不重复已完成的修复，只做**证据补齐与状态核对**：① 核对 A6 的后续回改是否真的落地（`security_entity_service.py` 拆出 + `security.py` 行数收缩 + 豁免同步收紧 + 专用回归文件）；② 在本机以当前 HEAD 跑一次全量后端 pytest 取得独立数字；③ 取 CI 在 HEAD 上的 job 结论作为第二证据源；④ 顺带核实依赖三口径（lock / 全环境 / npm 生产）当前状态。
- **核心变更**（无代码变更，仅实测与登记）:
  - A6：`backend/services/security_entity_service.py`（23 行，`get_entity_or_404()` 把 404 抛在取数 `try` 之外）、`backend/api/security.py` 降为 **192 行**（原 198）、`test_api_layer_guard.py:45` 豁免 **198 → 192**（只降不升）、`backend/tests/test_api_fullssweep_regressions.py`（3 条 D1/D2/D3 回归）均已落地 → **A6 成立**
  - A7：本机全量 `pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 0 failed（546.13s）**；CI run `50696010522`（HEAD `a2bda736`）backend job `success` → **A7 成立**
- **测试验证**（全部本轮实测）:
  - 全量后端：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped / 0 failed**，546.13s
  - 定向：`test_route_smoke.py` 7 passed、`test_api_fullssweep_regressions.py` 3 passed、`test_feature_gates.py` + `test_api_layer_guard.py` 合并 60 passed
  - 端点直测（TestClient）：`/api/cache/stats` → **200**；`/api/security/entities/NOPE-9999` → **404**；`/api/knowledge/search?q=安全` → **200**
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（services 158）；`generate_agent_docs --check` OK
  - 前端：`tsc --noEmit` 0 错；`vitest run` **131 files / 945 tests passed**
  - 依赖：`pip-audit -r requirements.lock` 0、`pip-audit`（全环境）0、`npm audit --omit=dev` 0
  - CI：run `50696010522` 全 job success（backend / frontend / backend-core-only / e2e-smoke / agent-engine）
- **潜在风险**:
  - ① devDependencies 修复前 17 条，本批（DEV-0586）降到 **10 条（4 critical / 6 moderate，high 归零）**；剩余全部经 `vitest@2.1.9` / `vite@5.4.21` / `@vitest/coverage-v8` 传入，**仅影响本地构建与测试工具链，不进生产包**；修复需 `vite 5→8` + `vitest 2→5` 大版本迁移（`npm audit fix` 无法在不破版的前提下清除），属独立立项范围，未在本轮动；
  - ② `/api/security/entities/{缺失}/related` 返回 **200 + 空图**而非 404（语义可议，非 5xx；本轮未改，避免扩大范围）；
  - ③ `knowledge_sync.parse_frontmatter` 仍是「先剥引号再数字强转」，所以 `title: "123"` 仍被解析成 int —— DEV-0575 的兜底在调用侧（`_title_str`），解析器本体未改（16 个模块共用，改动面大）；
  - ④ 本机 `llm-wiki-2.0/items/957e6ab21e3e.md` 已改 `title: "123"`，但该目录 gitignored，不入库。
