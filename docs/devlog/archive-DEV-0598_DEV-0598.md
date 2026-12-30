# DEV_LOG 归档：DEV-0598 ~ DEV-0598

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-30 00:09 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0598] 2026-12-25 · 健康体检回改：P1-7 过时测试对齐 + gateway 拆回 1375 守卫内 + security_graph 顺序 flake 根因修复（+ maintenance 守卫回压）

- **时间**: 2026-12-25
- **类型**: 测试修复 + 拆分回改 + flake 根因修复（修复全量后端测试 3 个 failed；承接 DEV-0590 / DEV-0596）
- **关联模块**: `agent_engine:supervisor-env`, `ai_hub:pi-outbound`, `tests:security_graph`, `jobs:maintenance`
- **关联文件**: `backend/tests/test_b4_auth_default.py`、`backend/services/ai_hub/gateway.py`、`backend/services/ai_hub/outbound.py`、`backend/tests/test_security_graph.py`、`backend/scheduler/jobs/maintenance.py`
- **问题描述**: 全量后端测试 3 failed —— ① `test_supervisor_env_injects_resolved_token` 仍断言旧行为（自动回填 `HOTSPOT_API_TOKEN`），而 DEV-0590 P1-7 已把 `supervisor._env` 改白名单、默认不回填（仅 `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` opt-in）；② `test_large_file_guard` 报 `gateway.py` 1401 行 > 登记上限 1375（DEV-0590 的 `_call_pi_print` 直接写进 gateway）；③ `test_build_graph_empty_returns_stats` 顺序相关 flake：全量跑读到 `techniques == 867`（与脏会话根库同值），单独跑 / 整文件跑通过。修完 ② 后守卫又报 `maintenance.py` 1615 > 1599（DEV-0596 新增 metrics 代码 + docstring 净 +74 行）。
- **实现思路**:
  - ① 按 P1-7 契约改测试：默认 `"HOTSPOT_API_TOKEN" not in _env(cfg)`，`AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` 时才等于解析后的 `sup-tok`（未改生产代码）。
  - ② `gateway.py` 瘦身回守卫内：把 `_call_pi_print` 的编排（prepare → compile → `run_pi_print` → 审计 → rehydrate）移入 `ai_hub/outbound.py::call_pi_print`；`LLMService._call_pi_print` 仅 7 行委托（保留测试对 `LLMService()._call_pi_print(...)` 的调用面）；chat 分支去掉 `serialize_messages_to_prompt` 局部 import（outbound 缺省即用）；`outbound.py` 内 `run_pi_print` 仍**函数内**惰性 import，保住 `monkeypatch.setattr(pi_transport, "run_pi_print")` 测试缝；删 gateway 不再使用的 `import asyncio`。行为不变：prepare 仍在 try 之外、`PiOutboundBlocked` 在 spawn 前上抛、失败先 `record_result(ok=False)` 再 raise、`--no-tools` 默认仍在 `pi_transport.run_pi_print`。
  - ③ `test_security_graph.py` 本地 `temp_db` fixture 切 `config.db_path` 后**未先 `db.close_db()`** → `get_connection()` 线程本地缓存连接仍指向会话根库（被别的测试灌了 867 条 technique）→ `init_db()` / 查询全读旧库。补 `db.close_db()`（与 conftest 的 `temp_db` 同构）。探针验证：先往会话根写 1 条 technique → 未修时 `assert 1 == 0` 复现；修后 11 passed。
  - ④ `maintenance.py` 回到 1599 内：仅压缩 DEV-0596 新增的 docstring 行（不改一行可执行代码），1615 → 1596。
- **核心变更**:
  - `backend/tests/test_b4_auth_default.py`: `test_supervisor_env_injects_resolved_token` → `..._only_when_opted_in`（默认不注入 + opt-in 注入双断言）。
  - `backend/services/ai_hub/outbound.py`: 新增 `call_pi_print(...)`（`__all__` 登记）。
  - `backend/services/ai_hub/gateway.py`: `_call_pi_print` 改薄委托；chat 分支删局部 import；删 `import asyncio`（1370 行）。
  - `backend/tests/test_security_graph.py`: 本地 `temp_db` fixture 加 `db.close_db()`。
  - `backend/scheduler/jobs/maintenance.py`: 3 处 docstring 压缩（1596 行；零行为改动）。
- **测试验证**（本轮实跑）:
  - 全量后端：`.venv/bin/python -m pytest backend/tests/ --tb=short -q` → **5415 passed, 5 skipped / 491.15s**（3 项修完终态；修 flake 前为 5414 passed / 1 failed）。
  - 定向 8 文件（large_file_guard + knowledge_intake_job_metrics + intel_extraction_job_metrics + b4_auth_default + agent_engine_env_allowlist + ai_hub_pi_fallback_outbound + pi_transport + outbound_contract）→ **71 passed**。
  - `-k "ai_hub or gateway or pi_transport or tlp_profile or outbound or llm_"` → **434 passed, 4986 deselected**。
  - 红→绿探针（临时文件，已删）：会话根写 1 条 technique 后，未修 `test_build_graph_empty_returns_stats` → `assert 1 == 0` FAIL；修后 11 passed。
  - `ruff check`（5 个触碰文件）→ All checks passed；`generate_meta --check` → OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` / `check_prose_numbers --check` → OK。
  - 行数：`gateway.py` 1401 → **1370**（cap 1375）；`maintenance.py` 1615 → **1596**（cap 1599）。
- **潜在风险**: ① `LLMService._call_pi_print` 删了从未被传的 `provider_name` kwarg（私有方法、无调用方）；② 另有 **11 个测试文件**自带的 `temp_db` fixture 同样未先 `db.close_db()`（同 ③ 的顺序串库风险，本批未动）；③ 工作树含并行会话未提交改动（DEV-0596/0597），本轮验证以其为基线；④ 独立只读复核已做：`reviews/B-healthfix-2026-12-25.md` 总判 成立（C1–C6 全成立，阻断项 0）。
