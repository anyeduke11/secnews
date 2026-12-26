# DEV_LOG 归档：DEV-0588 ~ DEV-0588

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-26 13:11 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0588] 2026-12-23 · v0.11.0 Day1 P0 代码止血（P0-1/P0-2/P0-3 + controls_e2e 复跑）

- **时间**: 2026-12-23（Day1；D0 T0-1/P0-4 见前轮）
- **类型**: 审计补齐 P0 修复（F-01 / F-02 / F-03）
- **关联模块**: `api:action_ops`, `license:gate`, `services:advice`, `services:approval_flow`, `api:agents(退役)`, `audit:controls_e2e`
- **关联文件**: `backend/api/action_ops_api.py`、`backend/license/gate.py`、`backend/exceptions.py`、`backend/services/advice_service.py`、`backend/services/approval_flow_service.py`、`backend/api/agents_api.py`（删除）、`backend/api/_registry_extensions.py`、`backend/core/routers.py`、`backend/extensions/__init__.py`、`backend/main.py`、新测试 `backend/tests/test_action_ops_generate_api.py` / `test_agents_legacy_retired.py`、扩展 `backend/tests/test_fr16_license.py`、探针迁移 `test_feature_gates.py` / `test_p0_security.py` / `test_b4_auth_default.py`、`docs/audit/controls_e2e_results_2026-12-22.rerun.json`
- **问题描述**: 2026-12-22 全仓深度审计判不通过，P0 三项：① `POST /api/v1/actions/generate` 必 500（`GenerateActionRequest` 无 `submitted_by` 而处理函数读取）；② 过期许可态下 `advice/adopt` 与 `flow/advance step=adopt` 绕过 `_LOCKED_PREFIXES` 建 Case；③ 旧 `/api/agents/*` 无条件注册、直调 `agent_bridge.run_agent_task` 绕过 engine gate/token/sandbox。
- **实现思路**: 按计划 §G.0 已生效裁决执行：P0-1 只补模型字段并保缺省兼容；P0-2 把许可判定收进 gate.py 单一源（`LOCKED_MESSAGE` + `locked_extras` + `require_paid_domain`），中间件与服务层 402 信封同 9 键，**不**给 `/api/v1/advice` 整前缀上锁；P0-3 按 D-01=① 删路由面留服务层，走 `_RETIRED_PREFIXES` 410 垫片（先例 `/api/ops/kpi`）。
- **核心变更**:
  - P0-1: `GenerateActionRequest` 增 `submitted_by: str = Field(default="user", max_length=64)`；服务 `ActionService.create_with_ai` 原已有该参数，未改签名。
  - P0-2: `exceptions.py` `HotspotException` 增可选 `extras`，全局 handler 透传给 `_err_response`；`license/gate.py` 增 `LOCKED_MESSAGE` / `locked_extras(domain)` / `require_paid_domain(domain)`（未强制或未锁定直接 return，否则抛 402），中间件改为复用同源文案与字段；`advice_service.adopt` 顶部（confirm 之前，domain=`cases`）与 `approval_flow_service.advance` 首行（解析/分派之前，domain=`approval_flow`）调用；`_LOCKED_PREFIXES` 保留 `/api/agents` 不动（与 D12 切分表 pin 测试一致）。
  - P0-3: 删除 `backend/api/agents_api.py`；`_registry_extensions` 删两行无条件注册；`backend/main.py` `_RETIRED_PREFIXES` 加 `/api/agents`（detail / `code=E_GONE` / `deprecated_since=0.11.0` / `replacement=/api/agent-engine/sessions` / `sunset_date=0.11.0`）；**垫片缺陷修复**：`register_retired_endpoint_shims` 原默认参数 `_body: dict = body` 被 FastAPI 当请求体注入，POST 410 响应体被请求 JSON 覆盖 → 改工厂闭包生成无参 handler；`core/routers.py` 移除 `agents_api`；`agent_bridge` 服务保留（`execution_plan/enforcer.py` 仍有非路由调用）。
  - 测试: 新 `test_action_ops_generate_api.py`（3）；新 `test_agents_legacy_retired.py`（5：GET 410 / 五键 / POST 410 `E_GONE` / OpenAPI 无 `/api/agents*` / 全 9 gate 开也不注册 + 模块不可导入）；`test_fr16_license.py` 追加 4 函数 9 用例（过期 adopt 402 + advice 仍 draft + `v1_cases` 行数不变；advance 六 step 全 402 零副作用；免费域 confirm/dismiss/qa/GET flow 200 且 `locked_rule("/api/v1/advice/{id}/adopt","POST") is None`；trial 透传 adopt 200 且 Case +1）；三处既有探针 `/api/agents/available` → `/api/hotspots`。
  - 数字: `generate_meta --fix` 自动改写（routers 86→**85**、core_routers 76→**75**；services 158 / jobs 58 / collectors 19 / migrations 169 / mcp_tools 21 不变）。
  - E2E（R-3 合规）: 先备份原件 `/tmp/controls_e2e_results_2026-12-22.audit.json`，复跑输出另存 `docs/audit/controls_e2e_results_2026-12-22.rerun.json`（原件内容保持不动）：`actions_generate_valid_body_500` 500→**400**（`E_VALIDATION`）、`expired_advice_adopt_bypass` 200→**402**、`expired_flow_advance_step_adopt_bypass` 200→**402**，其余控制项结果不变。
- **测试验证**（本轮实跑）:
  - `pytest backend/tests/test_action_ops_generate_api.py backend/tests/test_fr16_license.py backend/tests/test_agents_legacy_retired.py backend/tests/test_retired_endpoints_410.py backend/tests/test_core_routers_completeness.py` → 46 passed；`-k "action_ops or actions or case_detail"` → 10 passed
  - `pytest backend/tests/test_action_ops_generate_api.py -q` → 3 passed
  - `pytest backend/tests/test_fr16_license.py -q` → 29 passed；`-k "license or approval_flow or advice" -q` → 137 passed
  - `pytest backend/tests/test_agents_legacy_retired.py backend/tests/test_retired_endpoints_410.py backend/tests/test_core_routers_completeness.py` → 14 passed
  - `pytest backend/tests/ -k "agents or route_smoke or generate_meta"` → 51 passed；`test_feature_gates.py test_p0_security.py test_b4_auth_default.py` → 93 passed
  - `python scripts/generate_meta.py --fix && --check` → OK；ruff 触碰文件 All checks passed；`generate_agent_docs.py --check` OK
  - 全量后端/前端本轮未重跑（Day1 定向范围；P0-8 收口门禁在 D3 重跑全量）
- **潜在风险**: ① 活实例（`127.0.0.1:8000`）仍运行旧进程代码，410/402 新行为需重启活实例后在活服务可见（当前由临时实例 e2e + pytest 证明）；② `/api/agents` 仍留在 `_LOCKED_PREFIXES`（过期态 POST 由中间件先行 402、GET/trial 态 410），若要移表须同步 D12 切分表与 pin 测试；③ `require_paid_domain` 每调用读 `license_service.get_status()`（本地 KV），开销可忽略但属新读点。
