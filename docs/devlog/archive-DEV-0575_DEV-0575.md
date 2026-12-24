# DEV_LOG 归档：DEV-0575 ~ DEV-0575

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-24 12:42 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0575] 2026-12-18 · 修 3 个线上 5xx + 补全路由冒烟门禁 + 清前端死代码

- **时间**: 2026-12-18 15:15–15:50
- **类型**: Bug修复 + 测试门禁补强（关联审计：`docs/audit/API_FULLSWEEP_2026-12-16.md`）
- **关联文件**: `backend/api/cache.py`、`backend/api/security.py`、`backend/services/federation_service.py`、`backend/tests/test_route_smoke.py`（新）、`backend/tests/test_feature_gates.py`、`frontend/src/api/settings/ops.ts`
- **问题描述**: 2026-12-16 全仓接口实测报出 3 个稳定 5xx，当时全量 5,243 个测试全绿。① `GET /api/cache/stats` 恒 500（`AttributeError: 'TTLCache' object has no attribute 'size'`）；② `GET /api/security/entities/{不存在id}` 返回 500 而非 404（`NotFoundException` 被同函数 `except Exception` 吞掉）；③ `GET /api/knowledge/search?q=<任意非空>` 恒 500（wiki 条目 `title: 123` 被 YAML 解析成 int，`title.lower()` 崩）。漏测根因：`test_feature_gates.py` 只断言 `!= 404`（500 也算过），且全仓没有任何"每个已注册路由真打一次"的门禁。
- **实现思路**: ① `cache.py` 删掉两行多余的 `.size()` 调用，直接用 `stats()`（其返回本就含 `size`）；② `security.py` 把"取数"与"判空→404"拆开，`NotFoundException` 移出 `try` 块，不再被兜底吞掉；③ `federation_service` 新增 `_title_str()` 统一把 frontmatter title 收敛为 str（脏数据只降级不炸接口），并在 hotspot/local 两处取值点接入；④ 新增 `backend/tests/test_route_smoke.py`：从**生产 app** 的 `openapi()` 枚举全部无参 GET（实测 168 条，排除 7 条后实探 161 条），打到按同一 `register_routers` 装配的轻量 app，断言全部 `< 500`，另加三条历史 5xx 定点回归钉；⑤ `test_feature_gates.py` 的 `test_core_endpoints_not_404` 增加 `< 500` 断言并改名注释说明目标函数修正；⑥ 删 `ops.ts` 里 5 个 `/api/skill-registry*` 死函数（后端该域 2026-11-19 已退役，前端零调用）。
- **核心变更**:
  - `backend/api/cache.py`: `cache_stats` 改为 `{"list_cache": list_cache.stats(), "detail_cache": detail_cache.stats(), ...}`，删除不存在的 `.size()` 调用
  - `backend/api/security.py`: `get_entity` 的 `except Exception` 只包 `_repo.get_entity()`，缺失判断挪到 try 外，404 语义恢复
  - `backend/services/federation_service.py`: 新增 `_title_str()`；`search()` 两处 `fm.get("title")` 改走该函数
  - `backend/tests/test_route_smoke.py`（新，7 用例）：全路由 5xx 冒烟 + 缺失资源 404 + 三条历史缺陷回归钉 + 脏 title 端到端 + 覆盖面下限断言
  - `backend/tests/test_feature_gates.py`: 核心端点断言由 `!= 404` 收紧为 `< 500` 且 `!= 404`
  - `frontend/src/api/settings/ops.ts`: 删 5 个 skill-registry 死函数及随之无用的 `ApiFetchOptions` 类型导入（200 → 153 行）
- **测试验证**（全部本机实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_route_smoke.py -q` → **7 passed / 1.52s**
  - **变异验证（关键）**：`git checkout` 回退三个修复文件后重跑 → **4 failed**（`test_no_registered_get_route_returns_5xx`/`test_missing_resource_routes_return_404_not_500`/`test_known_5xx_regressions_stay_fixed`/`test_frontmatter_title_coercion...` 全红）；单独回退 `federation_service.py` 时 `test_search_survives_numeric_title_in_wiki` 报 `AttributeError: 'int' object has no attribute 'lower'` → 证明门禁对三个缺陷均**真承重**，不是靠数据修复蒙过
  - 端点直测（TestClient）：`/api/cache/stats` → **200**、`/api/security/entities/NOPE-9999` → **404**、`/api/knowledge/search?q=安全` → **200**
  - `test_feature_gates.py` → **49 passed**
  - 全量 `.venv/bin/python -m pytest backend/tests/ -q` → 见本条"补记（全量测试结果）"
  - `.venv/bin/ruff check` 本批 5 个文件 → All checks passed；`npx tsc --noEmit` → 0 错
  - 生产库未被污染：冒烟测试前后 `backend/hotspot.db` mtime 不变（15:29:29）
- **潜在风险**:
  - ① 排除名单是我的选择（SSE `/api/events`、出网 `/api/proxy/test`、受管子进程 `/api/agent-engine/*`、两个 LLM advisor 端点），每条都有理由但**不是**"天然无需检查"——若将来这些端点出现 5xx，本门禁抓不到；
  - ② 冒烟只覆盖**无参 GET**（168/210 条 GET）；42 条带路径参数的 GET 与 188 条写操作仍未纳入，写操作需独立数据根 fixture 才安全；
  - ③ `parse_frontmatter` 的**更深根因未修**：它先 `strip('"')` 再数字强转，所以 `title: "123"` 加引号也仍会被转成 int（仓库已有注释记录 id/slug 只能豁免）。本次只做调用侧兜底，解析器本身仍是 16 个模块共用，改动面大，未动；
  - ④ 本地 `llm-wiki-2.0/items/957e6ab21e3e.md` 已改 `title: "123"`（该目录 gitignored，不入库），仅本机生效，代码兜底才是长期保护。
- **补记（全量测试结果）**: `.venv/bin/python -m pytest backend/tests/ -q` → **5,247 passed / 5 skipped / 3 failed / 631.72s**。3 条失败**全部来自并行 agent 未完成的 FR-2 改动**（`route_gate` 24h 判据 + `llm_usage_stats` 24h 聚合）：`test_provider_health_routing.py::test_blocks_provider_with_24h_disaster_even_if_7d_ok` / `test_24h_thresholds_need_enough_samples_or_streak` / `test_llm_health_api.py::test_health_returns_routing_verdict_from_route_gate`（后者因 `route_gate` 返回值新增 `recent_24h_degraded` 键，未同步面板断言）。**归属证据**：把 `route_gate.py`/`llm_usage_stats.py` 临时回退到 HEAD 后，失败数从 3 变 **9**（该文件新增的 6 条 24h 用例全红）→ 说明这 3 条依赖对方的在途代码；`route_gate` 与 `llm_usage_stats` 均不 import 本批任何改动模块。**本批自测面全绿**：`test_route_smoke.py` 7 passed、`test_feature_gates.py` 49 passed、`test_api_layer_guard.py` 对本批两文件通过（`security.py` 198 = 豁免上限 198，未超）、`test_cache.py` + `test_knowledge_api_contract.py` 全绿。同日另见 `test_api_layer_guard` 两报红（`knowledge_items.py` 159 行 / repository 直调 2 处）同属并行 agent 的 FR-13 改动，非本批。
