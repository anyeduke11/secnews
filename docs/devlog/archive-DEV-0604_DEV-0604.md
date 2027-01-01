# DEV_LOG 归档：DEV-0604 ~ DEV-0604

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 10:29 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0604] 2026-12-26 · v0.11.0 R1 剃刀批次「死面收口」（旧 KL legacy 13 + /api/v1/signals 转 410、删实现、session-keys 清理脚本、零消费审计修两类假阳性）

- **时间**: 2026-12-26
- **类型**: 死面收口（代码删除 + 410 垫片 + 审计工具修正 + 运维脚本）
- **关联模块**: `backend:api`, `backend:license`, `backend:agent-engine`, `scripts:audit`, `scripts:cleanup`, `docs:v0.11.0-razor`, `tests`
- **关联文件**: `backend/retired_shims.py`（新，退役前缀表 + 注册函数从 main.py 抽出）、`backend/main.py`（844→549 行）、`backend/api/kl_pipeline_api.py`（241→120 行）、`backend/api/reports.py`、`backend/api/secnews_dashboard_api.py`、`backend/api/v1_signals_api.py`（清空 handler）、`backend/license/gate.py`、`scripts/cleanup_session_keys.py`（新）、`scripts/audit_zero_consumption_endpoints.py`、`scripts/t085_golden_walkthrough.py`、`docs/audit/zero_consumption_2026-12-26.json`（新快照）、`backend/tests/test_zero_consumption_guard.py` / `test_kl_path_traversal.py` / `test_v1_signals_api.py` / `test_fr16_license.py` / `test_api_layer_guard.py` / `test_cleanup_session_keys.py`（新）
- **问题描述**: RAZOR §4「死面收口」R1 五项——① 旧 KL legacy 13 已隐藏但实现仍在（应 410 + 删实现）；② `/api/v1/signals` 停写 24 天+ 仍返回 200；③ `_LOCKED_PREFIXES` 仍留已 410 的 `/api/agents` 行；④ `session-keys.json` 无 TTL 清理机制；⑤ 零消费审计 strict 有 8 条常量基址 + 1 条中段动态参数假阳性。
- **实现思路**:
  - **410 垫片收口而非 404**：沿用 main.py 既有五键信封（`detail/code=E_GONE/deprecated_since/replacement/sunset_date`），「已退役」须可与「从未存在」区分；replacement 按 `zero_consumption_disposition_2026-12-22.md` §1。前缀取最具体值 + 依赖「真实路由先于垫片」注册序，保证不吞存活面（reports/…/overview、secnews/stats、kl/pipeline/stats 等实测仍 200）。
  - **main.py 减重**：退役前缀表 + 注册函数原样搬到 `backend/retired_shims.py`（main.py re-export 兼容既有 import）。落 `backend/` 顶层而非 `backend/api/`（后者 ≤150 行硬规则，本表约 300 行）；不在 `generate_meta` 的 `API_ROUTER_SOURCES` 内，router 计数不受影响。
  - **审计工具修假阳性**：① 先提取 `const NAME='/api/...'` 常量，把模板 `${NAME}` 还原为基址；② 模板按 `/` 分段（`${...}` 视作单段通配），与端点段数相等时逐段对齐，端点 `{param}` 可由模板动态段填充、或由字面段填充**仅当该 param 之后全为 param**（中段动态值）；③ 修脚本自污染（扫描排除审计脚本自身）。`--no-fix` 保留旧 74 口径对照。
  - **session-keys 清理**：默认 dry-run、`--apply` 才写、按 `updated_at` 保留近 30 天、写前 `.<ts>.bak` 备份、原子替换 0600。
- **核心变更**:
  - `backend/retired_shims.py` 新增 13 条 410 前缀（旧 KL 9 + reports 2 + secnews 2）+ `/api/v1/signals`；删 9 个 kl handler、reports daily/monthly、secnews feed/knowledge、v1_signals handler。
  - `_LOCKED_PREFIXES` 删 `/api/agents`；`test_fr16_license` 钉值同步删 + 加「写=None」断言。
  - `audit_zero_consumption_endpoints.py`：strict 零消费 74→65；输出非前端消费 9 条（MCP 7 + builtin_fetch 2）单列；新快照 `docs/audit/zero_consumption_2026-12-26.json`。
  - `scripts/cleanup_session_keys.py` + 5 用例；`test_api_layer_guard` 删 `kl_pipeline_api.py` 行数豁免（241→120 达标）。
- **测试验证**（本轮实跑）:
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests/` → **5,455 passed / 5 skipped**（550.18s），0 failed（基线 ≥5,441）
  - 前端 `npx vitest run` → **132 files / 946 passed**；`npx tsc --noEmit` rc=0
  - 门禁：`generate_meta.py --check` OK（58/19/**85**/158/79/169/21，均不变）· `generate_agent_docs.py --check` OK · `check_prose_numbers.py --check` OK
  - OpenAPI `backend.main.app.openapi()` → **345 paths / 394 operations**（原 346/395，−1 = /api/v1/signals）
  - 13 条 legacy + /api/v1/signals 经 TestClient 逐条 → **410 + 五键信封**（实测打印全 `code=E_GONE`）；存活端点（daily/monthly/overview、secnews/stats、kl/pipeline/stats、kl/inbox/list）→ **200**
  - `wc -l backend/api/kl_pipeline_api.py` → **120**（≤150）；`backend/main.py` → 549（<800）
  - 审计：strict **74→65**（−8 常量基址 −1 中段动态，0 回归，9 flips 逐条核对）；`--no-fix` 复现 **74**；非前端消费 **9** 条单列
  - `scripts/cleanup_session_keys.py`（活库 dry-run）→ 638 键全在 30 天窗内（最老 23.8 天），**剪除 0**，无需 apply
- **潜在风险**:
  - ① 旧外部客户端从「可用」变 410（13 + signals）；仓库内零消费证据成立，但仓库外无法证明；
  - ② `v1_signals`/`v1_subjects` 两表仍保留（DROP 属数据迁移 162，另批）；
  - ③ 决策卡 4=B 后半「零消费数不得增加」CI 守卫未落地（须钉随前端/端点变动的绝对基线 = 脆弱基线，与「不加脆弱基线」冲突），登记下批待办；
  - ④ 未 push、未打 tag、未建 PR；未 DROP 表、未动 MCP 21 工具面与 `mcp_tool_registry`、未改 410 五键信封格式、未新增端点。
