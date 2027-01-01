# DEV_LOG 归档：DEV-0610 ~ DEV-0610

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 17:35 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0610] 2026-12-28 · v0.11.0 接口缺陷修复：favorites/by-hotspot 500 + actions/generate 400（asyncio.run 事件循环）

- **时间**: 2026-12-28
- **类型**: 接口缺陷修复 ×2（HttpUrl 绑定 / 事件循环）+ 缺测补齐（真路径不 stub）+ 守卫回钉
- **关联模块**: `backend:api`, `backend:tests`
- **关联文件**: `backend/api/mcp_adapters.py`、`backend/api/action_ops_api.py`、`backend/tests/test_mcp_write_tools.py`、`backend/tests/test_action_ops_generate_api.py`、`backend/tests/test_route_smoke.py`
- **问题描述**: 2026-12-28 全量接口审计（`docs/v0.11.0/API_TESTS_2026-12-28.md` §4.2/§4.3/§10 候选 1、3）两处真实缺陷：① `POST /api/favorites/by-hotspot` 有真实 hotspot_id → 500 `Error binding parameter 5: type 'HttpUrl' is not supported`（`mcp_adapters.py:198` 把 `HotspotItem.url` 的 `HttpUrl` 对象直接交给 SQLite）；② `POST /api/v1/actions/generate` 合法 body → 400 `asyncio.run() cannot be called from a running event loop`（`async def` 路由同步调 `create_with_ai` → `action_service.py:191` 的 `asyncio.run`）。既有 3 条 generate 测试 stub 了 `create_with_ai` 未覆盖真路径；route_smoke 占位符 `hotspot_id='smoke'` 走 404 分支掩盖 500。
- **实现思路**:
  - ① 用 `HotspotItem.url_str()`（`backend/domain/models.py:97-99`，即 `str(self.url)`）替换 `item.url or ""`；只改该处，不动其它端点 / repo。
  - ② 沿用仓库既有 `to_thread` 惯例（`v1_knowledge_write_api.py:119-120`、`action_api.py`）：路由层 `await asyncio.to_thread(svc.create_with_ai, ...)`，**不改** `action_service._call_ai` 的 `asyncio.run` 语义（sync 路径契约、单测注入 `_ai_caller`）。`finish_action` 不涉及 AI / `asyncio.run`（纯同步 DB 状态机），检查后确认无同类问题、未改。
  - 测试: ① `test_mcp_write_tools.py` 加 2 条（真实 id → 200 `created=True` + favorites 行校验；重复 → 200 `created=False`；不存在 → 404 且不写行，原用例同文件）；② `test_action_ops_generate_api.py` 加 1 条**不 stub `create_with_ai`** 的真路径用例（临时库插 published judgment + monkeypatch `ai_service.generate_text` 异步 fake 返回合法 inspection-materials JSON）；③ 守卫（候选 1 二选一取「`test_route_smoke.py` 的 `test_known_5xx_regressions_stay_fixed` 加回钉」）：临时库/会话根造真实 hotspot 行 → `POST /api/favorites/by-hotspot` 200 + `created=True` + `created_via='mcp'`，finally 清理；未改 `_valid_body_ops` 枚举逻辑。
- **核心变更**:
  - `mcp_adapters.py:198`: `url=item.url or ""` → `url=item.url_str()`。
  - `action_ops_api.py`: +`import asyncio`；`generate_action` 的 `svc.create_with_ai(...)` → `await asyncio.to_thread(svc.create_with_ai, ...)`。
  - `test_mcp_write_tools.py`: +2 用例；`test_action_ops_generate_api.py`: +1 用例；`test_route_smoke.py`: 在 `test_known_5xx_regressions_stay_fixed` 加 by-hotspot 真实 id 回钉（含清理）。
- **测试验证**（本轮实跑）:
  - 修复前红: `pytest test_action_ops_generate_api.py::test_generate_real_path_no_event_loop_400 test_mcp_write_tools.py::test_add_favorite_by_hotspot_real_id_created_then_idempotent -q` → **2 failed**（400 `asyncio.run() cannot be called from a running event loop`；500 `Error binding parameter 5: type 'HttpUrl' is not supported`），定向三文件 3 failed / 21 passed。
  - 修复后: 三文件定向 `pytest backend/tests/test_action_ops_generate_api.py backend/tests/test_mcp_write_tools.py backend/tests/test_route_smoke.py -q` → **24 passed**。
  - 扩展相关 9 文件（action_service / action_ops_generate / mcp_write_tools / mcp_default_exposure / mcp_tool_operation_resolution / run_receipt / async_sqlite_guard / api_layer_guard / route_smoke）→ **61 passed**。
  - 全量 `.venv/bin/python3 -m pytest backend/tests -q` → **5496 passed / 5 skipped / 0 failed**（540.64s；收集 5501 = 本轮 +3 新用例 + 前序 commit 增量，见汇报对账）。
  - 三门禁 `generate_meta.py --check` OK（58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools）· `generate_agent_docs.py --check` OK · `check_prose_numbers.py --check` OK；`ruff check` 改文件 All checks passed；`git diff --check` OK。
- **潜在风险**:
  - ① `HotspotItem.url_str()` 对 `item.url` 为 None 不安全（字段必填 `HttpUrl`，`get_by_id` 构造成立即非空才走该分支；原 `or ""` 对 HttpUrl 本就不生效）。
  - ② `to_thread` 后 `create_with_ai`（含 `_call_ai`→ai_hub LLM 调用）在工作线程跑：LLM 超时受原有 90s/provider 超时约束；DB 连接为 thread-local，工作线程独立连接（WAL）无共享冲突。
  - ③ `finish_action` 未改：其路径无 `asyncio.run`（状态机纯同步），非同类缺陷。
  - ④ 候选 1 的「`_valid_body_ops` id 类字段从临时库取真实 id」泛化未做（范围外/后续候选），本轮仅按 by-hotspot 专项 + route_smoke 回钉覆盖。
  - ⑤ 活后端仍是旧代码（98ca5ea5），未重启；修复需下次重启部署后生效。
