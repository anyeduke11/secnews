# DEV_LOG 归档：DEV-0513 ~ DEV-0513

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 20:27 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0513] v0.9.0 R3 · D-4 守卫测试三条合入（api→仓储冻结 / 豁免有效性 / 数字门覆盖）+ 周界测试修复

- **时间**: 2026-12-06
- **类型**: 守卫测试 + 门禁脚本（无业务逻辑改动；CR-1 净增 0 / CR-3 无前端改动）
- **触发**: 计划 §3 R3 批次 D-4；审计 FULLSITE_AUDIT「守卫测试优先」（根规则 12）三条落地：① api 层 SQL/仓储直连冻结、② 各类豁免清单有效性、③ 架构数字门覆盖面补强。
- **内容**:
  - **`backend/tests/test_api_layer_guard.py`（4 守卫）**: ① `backend/api/` 全部源码零 `execute(` / `executescript(` SQL 直连（AST 级，注释/字符串不算）；② api 路由文件行数 ≤150（`backend/api/AGENTS.md` 硬约束机械化），超限走 `_LINE_EXEMPTIONS` 显式豁免；③ `_REPO_IMPORT_FREEZE` 冻结清单 —— 存量 api→repository 直 import 30 文件 / 47 处**只降不升**（新增直连即红），退役一删即从清单除名防漂移；④ `_LINE_EXEMPTIONS` 16 条豁免有效性断言（条目文件必须存在且确实超限，禁止死豁免占位）。
  - **`scripts/generate_meta.py` 数字门覆盖**: 数字口径行支持**双源**（`docs/ARCHITECTURE.md` L7 与根 `AGENTS.md`/`CLAUDE.md` 口径行同校验），漏改一处即 `--check` 失败；`backend/tests/test_generate_meta.py` 补 28 用例覆盖 classify/双源/AST 反推路径。
  - **配套修正**: `docs/ARCHITECTURE.md` L7 口径行、`scripts/AGENTS.md` 同步说明。
  - **`backend/tests/test_hotspots_api.py` 周界修复（本批排查副产品）**: 全量跑恰逢上海周一 00:10，`_make_titled_hotspot` 固定 `now-N 小时` 整体落到 `TimeRange.D7`（=上海本周一 00:00，Phase 35/48 日历周语义，非滚动 7 天）窗外 → 3 失败。定性为**测试边界脆弱**而非产品回归：改为按 `D7.start_datetime()` 窗口已流逝时长比例摆放时间戳，新→旧相对时序不变，任何时刻运行都在窗内。修复后本文件 16 passed。
- **验证**: `test_api_layer_guard.py` **4 passed**；`test_generate_meta.py` **28 passed**；`test_hotspots_api.py` **16 passed**；全量 pytest **4934 passed / 5 skipped / 0 failed** @447s（前轮 4 失败经上述周界修复+跨零点抖动复跑转绿）；`ruff check backend/ scripts/` All checks passed；`generate_meta.py --check` 7/7 OK；`generate_agent_docs.py --check` 差异 0。
- **挂账**: 无新增。D-3 挂账①②（observability taint 口径 / attention total_changes）不变。
- **关联文件**: `backend/tests/test_api_layer_guard.py`(新) · `backend/tests/test_generate_meta.py` · `backend/tests/test_hotspots_api.py` · `scripts/generate_meta.py` · `docs/ARCHITECTURE.md` · `scripts/AGENTS.md` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`
