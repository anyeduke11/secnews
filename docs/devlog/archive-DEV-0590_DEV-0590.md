# DEV_LOG 归档：DEV-0590 ~ DEV-0590

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-26 19:51 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0590] 2026-12-23 · v0.11.0 审计补齐 P1/P2（pi fallback 出站、tool_calls 脱敏、审批契约、TLP profile、MCP 21/21、env allowlist、零消费隐藏、route smoke 扩面、prose 守卫）

- **时间**: 2026-12-23 晚 ~ 2026-12-24 凌晨
- **类型**: 审计补齐 P1/P2 实现 + 守卫测试（实现侧；复核见 `reviews/B-v0110-P1.md`）
- **关联文件**: `backend/services/ai_hub/outbound.py`, `gateway.py`, `pi_transport.py`, `backend/agent_engine/outbound.py`, `tlp_profile.py`, `supervisor.py`, `backend/api/_registry_flags.py`, `core/routers.py`, `backend/config/feature_gates.toml`, `backend/api/{kl_pipeline_api,reports,secnews_dashboard_api,agent_engine_gateway_api}.py`, `frontend/src/api/advice.ts`, `frontend/src/components/sentinel/work/ApprovalStepper.tsx`, `frontend/src/api/advice.flow.contract.test.ts`, `backend/tests/test_{ai_hub_pi_fallback_outbound,outbound_contract,tlp_profile_preference,agent_engine_env_allowlist,mcp_default_exposure,zero_consumption_guard}.py`, `backend/tests/test_{route_smoke,pi_transport,feature_gates}.py`, `scripts/check_prose_numbers.py`, `.github/workflows/ci.yml`, `docs/audit/{FR9_CRITICAL_TRIAGE,zero_consumption_disposition}_2026-12-22.md`
- **核心变更**:
  - P1-1：ai_hub pi fallback（generate/chat）统一经 `ai_hub/outbound.py` → `agent_engine.outbound.prepare`（GW-2/GW-3），回显 rehydrate，审计 `ai_hub.pi_outbound`（只落指纹/类别）；`pi_transport.run_pi_print` 默认 `--no-tools`。不改 `_try_order`/`_resolve_provider`。
  - P1-2：`outbound.prepare` 对 `tool_calls[].function.arguments` 做同一脱敏/凭据 RED；`resolve_level` 支持 `tlp_preference`（凭据强制 RED，explicit+profile 取更严）。
  - P1-3：前端 `advice.ts` 解包真实 `{flow:{steps}}` 形状；`ApprovalStepper` 兼容 `res.flow ?? res`；新增真实嵌套响应契约测试。
  - P1-4：`FR9_CRITICAL_TRIAGE_2026-12-22.md` 登记 107 条未 ack critical（105 `api.error_rate_pct` + 2 `api.p95_latency_ms` → E1 巡检噪声；不写活库）。
  - P1-6：D-05=① —— `mcp` gate 默认 true；4 个 MCP router 升 core（core_routers 75→79）；默认 OpenAPI 21/21 MCP tool 可解析；`test_mcp_default_exposure.py` + `test_mcp_tool_operation_resolution.py`（四 gate 组合 21/21）守卫；`extensions.mcp=false` 仅保留兼容键、core 路由仍 21/21。
  - P1-7：`supervisor._env` 改 allowlist（只透传宿主必需变量 + `AGENT_ENGINE_*`，剥离 `*_API_KEY`；默认不再回填 `HOTSPOT_API_TOKEN`，仅 `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` 显式 opt-in，见 RUNBOOK 注）。
  - P2-1：`test_route_smoke.py` 扩至全量 operations（395 个，排除 14 ops：SSE/主动出网/agent-engine 受管进程/两个 LLM 推荐）。
  - P2-2：13 个零消费旧版同义端点从 OpenAPI 隐藏（`include_in_schema=False` + deprecated，实现保留兼容）；新增 `zero_consumption_disposition_2026-12-22.md` 与 `test_zero_consumption_guard.py`。
  - P2-3：新增 `scripts/check_prose_numbers.py`（README/PROJECT 架构数字与 `generate_meta.collect()` 一致）+ CI step；README/PROJECT 修正为 158 services / 79 core / 9 gate。
  - PRD 升 `v0.11.0-draft.6`；`PRD_ALIGNMENT_AUDIT_2026-12-22.md` §7；`docs/v0.11.0/PROGRESS.md` 更新。
- **测试验证**:
  - `.venv/bin/python3 -m pytest` 定向多轮最终 277 passed（含新增 `test_approval_flow_contract.py` / `test_mcp_tool_operation_resolution.py` / outbound 对象用例）（新 P1/P2 测试 + 既有 agent_engine/feature_gates/core_routers/api_layer_guard/mcp_server/route_smoke/fr16_license/action_ops_generate_api/agents_legacy_retired）
  - `cd frontend && npx tsc --noEmit` rc=0；`npx vitest run` → 132 files / 946 passed
  - `.venv/bin/python3 scripts/generate_meta.py --check` OK（85 routers / 79 core_routers / 158 services / 58 jobs / 19 collectors / 169 migrations / 21 mcp_tools）
  - `.venv/bin/python3 scripts/generate_agent_docs.py --check` OK；`scripts/check_prose_numbers.py --check` OK；`ruff check backend` All checks passed
- **潜在风险**: ① 全量后端 pytest 未在本轮复跑（上次全量 5,327 passed / 18 env-fail `sandbox-exec` / 5 skipped，环境限制，非回归）；② 独立复核见 `reviews/B-v0110-P1.md` 与 `reviews/B-v0110-P1-r2.md`（#2 对象参数/#3 后端真实路由/#5a 默认不回填均复验成立；跨端 UI 点击整链、tuple/键名非常规参数、引擎取数 opt-in 运行语义为登记残留）；③ P2-2 的 36 个运维端点为保留清单、未转 CLI；④ FR-17 干净机、FR-12 非 intel 真实样本、P0-7 生产 run 需 owner；⑤ `outbound.prepare` 对 tuple/set/None 等非常规 arguments 已 fail-closed（source=`unsupported_tool_arguments`）。
