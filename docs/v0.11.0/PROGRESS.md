# v0.11.0 开发进度（断点续跑面板）

> 依据 `docs/v0.11.0/V0.11.0_GOAL.md` §3 与 `V0.11.0_PLAN.md` §10 维护。
> 基线不可退（B6 E2E 裁决批，2026-12-13 DEV-0566）：后端 5,238 passed / 5 skipped · 前端 931 passed · tsc 0 错 · `generate_meta --check` OK（routers 86 / services 156 / jobs 58 / migrations 169）· drill 4/4+6/6。
> 最新门禁（2026-12-19 LLM 三通道 D18 运行期加固 A/B/C + R2 尾账回改 + R3 复验成立，DEV-0583）：后端 **5,345 passed / 5 skipped（535.20s）** · 前端 **131 files / 945 passed** · tsc 0 错 · build rc=0 · `generate_meta --check` OK（services 158 / migrations 169）· ruff All checks passed · 定向 10 文件 111 passed · DEV_LOG 14 条（68,365 B）· 索引 448 条（35,820 B）。
> 最新门禁（2026-12-23 v0.11.0 Day1 P0 止血，DEV-0588）：定向 pytest 全绿（action_ops_generate_api 3 · fr16_license 29 · license/advice/approval_flow 137 · agents_legacy_retired+retired_endpoints_410+core_routers 14 · agents/route_smoke/generate_meta 51 · feature_gates+p0_security+b4_auth_default 93）· `generate_meta --check` OK（routers **85** / core_routers **75** / services 158 / jobs 58 / migrations 169 / mcp_tools 21）· ruff 触碰文件 All checks passed · controls_e2e 复跑 500→400、两处许可绕过 200→402（原件已备份，结果另存 `.rerun.json`）· 全量后端/前端未在本轮重跑（最近全量见上一行 DEV-0583）。
> 最新门禁（2026-12-23 v0.11.0 Day2 PRD draft.5 + K1 口径，DEV-0589）：`pytest -k "kernel_kpi or kpi"` → **20 passed** · ruff（`kernel_kpi_service.py` / `test_kernel_kpi.py`）All checks passed · `generate_meta --check` OK（85/75/158/58/19/169/21）· `generate_agent_docs.py --check` OK · PRD 旧口径 Grep（`D17`/`≥5 天`/`desktop/main.js`/`25/25`/`82 routers`/`5089`/`D9-D17`）= 0 · 活库只读复算 K1 主口径 1/708=0.14%（旧 ingested 1/1080=0.09%）· 全量后端/前端未在本轮重跑（P0-8 收口门禁在 D3）。
> 最新门禁（2026-12-23/24 v0.11.0 P1/P2 审计补齐，实现侧自检）：定向 pytest **291 passed**（P1/P2 新测试 + 既有引擎/门控/路由冒烟）· 前端 **132 files / 946 passed**（新增 `advice.flow.contract.test.ts`）· tsc 0 错 · `generate_meta --check` OK（routers 85 / core_routers **79** / services 158 / jobs 58 / migrations 169 / mcp_tools 21）· `generate_agent_docs --check` OK · `check_prose_numbers --check` OK · ruff All checks passed · 全量后端未在本轮复跑（上次全量 5,327 passed / 18 env-fail `sandbox-exec` / 5 skipped）。
> 最新门禁（2026-12-29 v0.11.0 接口缺陷修复 + Item #26 gate 硬闸收口）：后端 **5,485 passed / 17 skipped / 0 failed** · 前端 **132 files / 946 passed** · tsc 0 错 · 三门禁 OK（58/19/85/158/79/169/21）· OpenAPI 345 paths / 394 operations
> 最后更新：2026-12-29（v0.11.0 接口缺陷修复 + Item #26 gate 硬闸收口；对外口径文档刷新同日）

## 最新完成（R1 剃刀批次「死面收口」，2026-12-26）

> 依据 `docs/v0.11.0/RAZOR_2026-12-26.md` §4 范围 1–5，owner 四张决策卡全按建议（卡1=A/卡2=A/卡3=A/卡4=B）。本轮门禁实测：后端 **5,455 passed / 5 skipped（550.18s）** · 前端 **132 files / 946 passed** · tsc rc=0 · `generate_meta --check` OK（58 jobs / 19 collectors / **85 routers** / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools，均不变）· `generate_agent_docs --check` OK · `check_prose_numbers --check` OK · OpenAPI **345 paths / 394 operations**（原 346/395）。

- **范围1 旧 KL legacy 13 → 410 + 删实现**（决策卡 1=A）：`backend/retired_shims.py`（新，从 `main.py` 抽出退役前缀表 + 注册函数）新增 13 条前缀（旧 KL 9 + reports 2 + secnews 2），五键信封 `code=E_GONE`，replacement 按 `zero_consumption_disposition_2026-12-22.md` §1。删 `kl_pipeline_api.py` 9 handler（241→120 行）、`reports.py` daily/monthly、`secnews_dashboard_api.py` feed/knowledge。`test_zero_consumption_guard.py` 由「隐藏」断言改「410 五键」断言（13 条逐条 410）；`test_kl_path_traversal.py` 保留存储层白名单回归 + 端点 410 守卫。
- **范围2 `/api/v1/signals` → 410**（决策卡 3 前半）：`v1_signals_api.py` 清空 handler（保留空 router 免 loader 改动），端点转 410；`scripts/t085_golden_walkthrough.py` S02 由「200+items」改「期望 410 E_GONE」；OpenAPI 395→394。底层 `signal_service`/`v1_evidence_service` 与两表保留（DROP 属数据批次 162，另批）。
- **范围3 `_LOCKED_PREFIXES` 删 `/api/agents`**：`license/gate.py` 摘 `/api/agents`（已 410 不可写），`test_fr16_license.py` 钉值同步删除并加「`/api/agents` 写 = None」断言。
- **范围4 `scripts/cleanup_session_keys.py`**（新，默认 dry-run / `--apply` 才写 / 按 `updated_at` 保留近 30 天 / 先备份 / 原子写）：`test_cleanup_session_keys.py` 5 用例。活库实测：638 键全部在 30 天窗内（最老 2026-12-02，23.8 天），dry-run **剪除 0** → 无需 apply。
- **范围5 `audit_zero_consumption_endpoints.py` 修两类假阳性**（决策卡 4=B 前半）：① 常量基址模板 8 条（`${SOURCES_URL}/custom` 等，先提取 `const NAME='/api/...'` 再还原）；② 中段动态参数 1 条（`/api/recommend/{entity_type}/{entity_id}`）；并修脚本自污染（扫描时排除审计脚本自身）。strict 零消费 **74→65（−8 −1）**，`--no-fix` 可复现旧 74；非前端消费 9 条（MCP 7 + builtin_fetch 2）单列不计入前端消费。新快照 `docs/audit/zero_consumption_2026-12-26.json`。**口径变更单列，旧 74 与新 65 不混算**。
- **决策卡 4=B 后半（「零消费数不得增加」CI 守卫）**：本轮**未落地**——该守卫须钉一个随前端/端点变动的绝对基线数字（脆弱基线），与「不加脆弱基线」条件冲突，登记为下批待办（详见 DEV 条目「未完成」）。

## 最新完成（Day4+ · P1/P2 审计补齐，2026-12-23 晚~24 凌晨）

- **P1-1（F-04）**：ai_hub pi fallback 统一经 `backend/services/ai_hub/outbound.py` → `agent_engine.outbound.prepare`（GW-2 脱敏/GW-3 RED），prompt 回显 rehydrate，审计落 `ai_hub.pi_outbound`（仅指纹/类别）；`pi_transport.run_pi_print` 默认 `--no-tools`。新 `test_ai_hub_pi_fallback_outbound.py` 6 用例 + `test_pi_transport.py` 更新。红线函数 `_try_order`/`_resolve_provider` 未改。
- **P1-2（F-05）**：`outbound.prepare` 对 `tool_calls[].function.arguments` 做同一脱敏/凭据 RED；新增 `test_outbound_contract.py` 3 用例。
- **P1-3（F-06）**：前端 `advice.ts` 将真实 `{flow:{steps}}` 解包为平铺 FlowState；`ApprovalStepper` 兼容 `res.flow ?? res`；新增 `advice.flow.contract.test.ts` 真实嵌套响应 fixture；前端全量 132 files / 946 passed。
- **P1-4（FR-9）**：`docs/audit/FR9_CRITICAL_TRIAGE_2026-12-22.md` 完成 107 条未 ack critical 的处置（105 `api.error_rate_pct` + 2 `api.p95_latency_ms` 登记 E1 巡检噪声；不写活库）。
- **P1-5（FR-10）**：`agent_engine/tlp_profile.py` 读 `org_profiles.tlp_preference`；`outbound.resolve_level/prepare` 支持 profile 偏好（凭据强制 RED，explicit 与 profile 取更严）；agent-engine gateway API 接入；10 用例。
- **P1-6（FR-18）**：`mcp` gate 默认 true；`mcp`/`mcp_adapters`/`mcp_agent_tools`/`mcp_phase5_tools` 4 router 升 core（`_registry_flags.py` + `core/routers.py`，core_routers 75→79）；默认 OpenAPI 21/21 MCP tool 可解析；`test_mcp_default_exposure.py` + `test_mcp_tool_operation_resolution.py`（default/all-on/mcp=false/core-only 四组合 21/21）守卫。注：`extensions.mcp=false` 仅影响 server 兼容键/本体，core 路由仍 21/21（已写入 PRD FR-18 draft.6 注）。
- **P1-7（F-10）**：`supervisor._env` 改 allowlist，剥离 `*_API_KEY`/`HOTSPOT_API_TOKEN`；`test_agent_engine_env_allowlist.py` + 引擎套件全绿。
- **P2-1**：`test_route_smoke.py` 扩至全量 operations（`_all_smoke_ops` 395 个，排除 14 ops：SSE/主动出网/agent-engine 受管进程/两个 LLM 推荐），9 用例全绿。
- **P2-2**：13 个零消费旧版同义端点（KL 9 / reports 2 / secnews 2）从 OpenAPI 隐藏（`include_in_schema=False` + deprecated，实现保留兼容）；登记 `docs/audit/zero_consumption_disposition_2026-12-22.md`；`test_zero_consumption_guard.py` 4 用例。
- **P2-3**：`scripts/check_prose_numbers.py --check`（README/PROJECT 架构数字与 `generate_meta.collect()` 一致）；CI 增加 step；README/PROJECT 已修正 158 services/79 core/9 gate。
- **文档**：PRD draft.6、`PRD_ALIGNMENT_AUDIT_2026-12-22.md` §7、本文件；`generate_meta --fix` 后 `--check` OK。
- **独立复核**：`reviews/B-v0110-P0.md`（13 成立 / 1 不成立，文件数口径已在本批修正）、`reviews/B-v0110-P1.md`（初版：2 对象参数/3 跨端证明/5a admin token 等）与 `reviews/B-v0110-P1-r2.md`（回改复验：#2/#3 后端真实路由/#5a 成立；跨端 UI 点击、tuple/键名边界、内置取数 opt-in 运行语义登记为残留/需文档）。

## 最新完成（Day2 · PRD draft.5 硬伤 P1–P9 + K1 口径统一，2026-12-23）

- **P0-5（PRD draft.5）**：`V0.11.0_PRD.md` 升 `v0.11.0-draft.5`（2026-12-23）。P1 只留 D18（原降级模式决策撤销、编号不复用，D-02）；P2 FR-4/§8/§9 统一「t0 起 14×24h 且 ≥10 个自然日有 human 动作；窗口未满不得判通过」+ `t0_new` 重开窗（D-03）；P3 FR-2 固定窗口 `[起,止]` per-provider、分母 total>0、无样本 `not_evaluated` 不记通过、pi 不手动手套 baseline（D-02）；P4 头部基线 `HEAD 6cdaf612` + §1.1 tag 陈述；P5 §1.1 数字用 `generate_meta` 实跑（85/58/19/158/169、core 75、mcp 21、表 114）+ 测试口径（5,350 collected / 18 env-fail 归因）；P6 drill 实物口径（`drill_v090_v2.py` 25 项 + `drill_v0810_t3.py` 4/4 + `drill_v0811_t3.py` 6/6）；P7 §9 发布门三态表（pass/fail/not_evaluated）；P8 FR-15 改纯前端 `localStorage` 覆盖层、`desktop/` 零改动；P9 K1 口径按 D-04；F5 字段级口径补全（FR-3/5/6/7/9/10/11/16/18）；FR-5 端点纪律登记；附录 A 改 macOS 可用 Python 只读写法。
- **P0-6（K1）**：`backend/services/kernel_kpi_service.py::k1_conversion` 主分母切 D-04（`published_at >= since AND COALESCE(quality_score,0) >= 60`），新增对照字段 `intel_rows_published`（= denominator）与 `intel_rows_ingested`（`ingested_at >= since`，不参与主值），旧返回字段保持兼容；`backend/tests/test_kernel_kpi.py` 加 2 用例（窗口两侧 fixture + quality 30/60 边界 → 主分母 2 / 旧口径 3，回退必失败、trace_rate 不受口径影响；空主分母 → `value=None` 不除零）。
- **K1 归因（只读 SQL，2026-12-23）**：不是数据丢失、trace 未坏；主因知识与情报供给近零（`v1_knowledge` 7 日仅 1 条，前 107 条集中 12-04~12-07；`intel_items` 12-17 后零新增、7 日内 5 条全 draft 0 confirmed；相关 job 均 ok）；分母口径差仅使 1080→708，两种比值均 ≪1%。见审计 `PRD_ALIGNMENT_AUDIT_2026-12-22.md` §6.2。
- **审计留痕**：`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-22.md` §6（P1–P9 对照表 / K1 归因 / 代码联动 / 未决事项与复验日期）。
- 已知残留：`scripts/drill_v3.py::conversion_rate_7d` 仍用 `ingested_at`（不在 P0-6 Files，登记 P2-3 同步）；独立 reviewer 复核属 P0-8 / D3。

## 最新完成（Day1 · P0-1/P0-2/P0-3 代码止血 + controls_e2e 复跑，2026-12-23）

- **P0-1（F-01）**：`GenerateActionRequest` 补 `submitted_by: str = "user"`；`POST /api/v1/actions/generate` 不再 500（复跑为 400 `E_VALIDATION` 业务校验态）；新 `backend/tests/test_action_ops_generate_api.py` 3 用例（带/省略字段均 200 且服务收到 `submitted_by`；非法 body 422）。
- **P0-2（F-02）**：`backend/license/gate.py` 新增 `require_paid_domain(domain)`（复用 `enforce_enabled()`+`paid_locked()`，抛 `HotspotException("license_expired", 402, extras=locked_extras)`，信封与中间件同源 9 键）；`advice_service.adopt` 顶部（confirm 之前、try/except 之外，domain=`cases`）与 `approval_flow_service.advance` 入口（解析/分派之前，domain=`approval_flow`）调用；`HotspotException` 增可选 `extras`。**未**把 `/api/v1/advice` 整前缀加进 `_LOCKED_PREFIXES`（免费域 confirm/dismiss/qa/GET flow 仍 200）。`test_fr16_license.py` 追加 4 测试 / 9 用例。
- **P0-3（F-03，D-01=①）**：删除 `backend/api/agents_api.py` 与 `_registry_extensions` 无条件注册；`backend/main.py` `_RETIRED_PREFIXES` 追加 `/api/agents` 410 垫片（五键，`code=E_GONE`，replacement `/api/agent-engine/sessions`），并修垫片 POST 响应体被请求 JSON 覆盖的缺陷（工厂闭包替代默认参数）；`core/routers.py` 移除 `agents_api`；`agent_bridge` 服务保留（enforcer 非路由调用）；新 `backend/tests/test_agents_legacy_retired.py` 5 用例。
- **controls_e2e 复跑（R-3 合规）**：原件备份 `/tmp/controls_e2e_results_2026-12-22.audit.json`，复跑输出另存 `docs/audit/controls_e2e_results_2026-12-22.rerun.json`，原件内容不动；`expired_advice_adopt_bypass` 200→**402**、`expired_flow_advance_step_adopt_bypass` 200→**402**、`actions_generate_valid_body_500` 500→**400**，其余控制项不变。
- **generate_meta**：`--fix` 改写（routers 86→**85**、core_routers 76→**75**），`--check` OK。
- 备注：活实例（8000）仍为旧进程代码，未重启；新行为由临时实例 e2e + pytest 证明。

## 最新完成（D0 · T0-1 裁决落盘 + P0-4 owner 许可激活，2026-12-23）

- T0-1：D-01 ~ D-07 按建议生效落盘 —— `V0.11.0_PRD.md` 新增 §10.3 裁决表 + 附录 B「draft.5（进行中）」；审计留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-22.md` 新建；补齐计划 §G.0 落盘 checkbox 勾选。
- P0-4（D-06）：owner 授权执行 `POST /api/license/activate`（响应 `activated=true` `enforced=true`）；重启活实例后 `GET /api/license` 返回 `state=active` / `activated=true` / `enforced=true`；只读 SQL 确认 `settings['license.v1']` 已写入激活记录（不打印密钥）。12-27 trial 到期硬截止解除。
- 启动日志记录：`mcp exposure gap: 5/21 op ids 未注册`（属 P1-6 / D-05 处理范围，未在本批改动）。

## 批次状态

| 批次 | 状态 | 备注 |
|---|---|---|
| B0 交付链止血 | ✅ 收口 | CI run 48988483055 全 job success（含根卫生修复）；tag+push 达成 |
| B1 供给解锁 | ✅ 代码面收口 | FR-3 `cc9cc959` + FR-2 `bca1287d` + 复核回改 `77b33254` + N1/G1 `596e8a92` 全部 CI success（48993706515/48995842295）；双 reviewer + R2 轮复验闭环（`reviews/v0.11.0-b1/`）；观察窗项（7 日 tick + 阻断率）留 B6 窗满复核 |
| B2 行链贯通 | ✅ 代码面收口 | FR-4 `59b3a7d6` + FR-6 机制面 `b08d84b7` + FR-5 `68c9e1e6` + 回改 `bd53892d`/`df6e906f`/`efbe6110`/`d971c8c3`；双视角 R1→R2→R3 闭环（`reviews/v0.11.0-b2/SUMMARY.md`，R3 三项成立）；CI df6e906f 全绿、d971c8c3 在跑；观察窗项 + FR-6 生产 run 活库执行留 LLM 恢复窗（两层制不阻断） |
| B3 复用+首印象 | ✅ 代码面收口 | 六 commit 链：四组代码 + `86fc9979`（CI 失败回改）+ `694db791`/`edcfe077`（R1/R2轮 回改）；复核链三报告 + SUMMARY 判定**成立**（`reviews/v0.11.0-b3/`）；CI @edcfe077 全 job success；后端 5,146 / 前端 912 / drill 4/4+6/6；观察窗项（FR-7 真实 adoption ≥3、FR-15 干净机走查）留 B6 两层制 |
| B4 商业载体 | ✅ 收口成立（2026-12-13） | FR-16 许可三态 + FR-9 写回/告警闭环 + FR-17 降级文档三件；复核链 R1/R2→回改 d1dda426→复验 R3（F-I 首判不成立→重做 8b338791→复验成立，四缺陷终态全成立）；后端 5,183/5skip · 前端 920 · 引擎 91 · drill 4/4+6/6 · CI @8b338791 success · `reviews/v0.11.0-b4/SUMMARY.md`；残留待 owner 见 SUMMARY（keygen 12-27 硬步骤等） |
| B5 收敛与可见 | ✅ 收口成立（带尾账，2026-12-13） | 六 FR ✅（FR-10/11/12/13/14/18，DEV-0556~0559 + 9f8dc458/2d0b5e65，CI @e6863248 success）；三视角复核 R1/R2/R3 已回（`reviews/v0.11.0-b5/`）：R1 数据迁移（down 六维互逆独立复算成立，F1 errors 死字段等 8 项）、R2 api 链路（fail-open 四态/纪律成立，P1-1 清单读面 gated 断链等 6 项）、R3 商业诚实（切分表-代码一致成立，买断写成已定/活库 23 行时态等 4+低项）；回改全部落地（DEV-0562，errors 契约接通 / ungated 清单端点+三态徽章 / 配对守卫抓出 2 处真实路径声明漂移 / 素材买断→待定）；**R4 三视角复验全回**（data 全修复 / api 通过带 P1 尾账 N1 / honesty 通过附注 N2-N5）→ N1 启动差集告警+双向守卫（DEV-0563 `15a0b8d0`）+ 决策卡待 owner（FR18_SPLIT_REVIEW.md §6）→ CI flake 修复（DEV-0565 `44138f17` success 终门）；终量 **5,234/931**；`reviews/v0.11.0-b5/SUMMARY.md` 判定**成立（带尾账）** |
| B6 发布收口 | 🟡 已启动（硬步骤①完成；硬步骤②许可激活 2026-12-23 落库并重启核验 `state=active`） | **FR-16 keygen 正式密钥对入册 + 自签发 365 天 pro 激活码**（DEV-0564：私钥 `~/.hotspot-license/` 0600 离线、公钥常量替换、`-k license` 20 passed、blob 离线验签 OK；**活实例激活 2026-12-23 已落库并重启核验 active**，见 T0-1 + P0-4）；余：观察窗复核、v0.11.0 tag、发布门 |

## 最新完成（LLM 三通道主链 D18 运行期加固 A/B/C，2026-12-19 DEV-0583）

- A 图像链：`image_service.py` 新增 `_join_url` 修复 `/v1/v1` 拼接；`understand()` 合并 `extra_request_body`；429 冷却前置快速失败；每次 attempt 内联循环并取并发槽（退避不占并发额度）。
- B 图像默认模型：`config/llm.yaml`、`scenarios.SCENARIO_DEFAULT_MODEL[IMAGE]`、`model_router._fallback(IMAGE)` 与关联测试统一 `sensenova-u1.5-lite` → `sensenova-u1.6-lite`。
- C 429 限流/退避与并发观测：`ProviderRetry` schema + 三云 `retry` 配置；新 `ai_hub/rate_limit.py`（Retry-After 解析、指数退避、冷却 tracker、async/sync 重试）；`gateway.py`/`AIService`/`image_service.py` 接入；`route_gate` 冷却 reason `429`（仅 `consume_probe` 记 skipped）；`concurrency.py` `_TrackedSemaphore` + `concurrency_snapshot()`；健康快照与 `ProviderHealthPanel` 展示限流/并发。
- 真实探针：u1.6-lite 文生图 200（15.93s，b64_json 630,376 字符）；u1.6-lite 多模态 chat 两次 503 `NO_AVAILABLE_POOL`（无法判定）；同 payload 用 `sensenova-6.8-flash` 返回 429。
- 文档：v0.11.0 PRD draft.4（FR-2 补注 / D18 备注 / 修订记录）、权威 PRD 追加 DEV-0583、快照 §8、对齐审计 §4/§5。
- 复核：`reviews/llm-optimize-2026-12-19/`（R1 两视角均判不成立 → 全部回改 → R2 复验 19/22 成立（3 项非阻断尾账）→ 尾账回改 → R3 复验**成立**，结论见 `SUMMARY.md`）。
- 终局门禁（R2 尾账回改后，R3 成立）：后端 **5,345 passed / 5 skipped（535.20s）**；前端 **131 files / 945 passed**；tsc 0；build rc=0；定向 10 文件 111 passed；ruff All checks passed；`generate_meta --check` OK；`generate_agent_docs --check` OK。

## 前批完成（LLM 三通道主链 D18 + 可审计评估基线，2026-12-19 DEV-0582）

- 三云接入：Agnes `agnes-3.0-flash` @ `api.agnes-ai.cn/v1`、SenseNova 多模型 @ `token.sensenova.cn/v1`（`thinking:{type:"disabled"}`）、七牛 `qiniu/conatus-free` @ `api.qnaigc.com/v1`；`default_provider=agnes`，`fallback_order=[agnes, sensenova, qiniu, pi, ollama, qwen, openai]`，pi 为兜底通道（保留 7 日豁免）。
- 可审计基线：活库 `llm_provider_baseline` 基线 keys `[agnes, sensenova, qiniu]`（2026-12-19T01:31:16Z + 微秒），audit 3 条无明文；7 日旧失败排除 871/4/0；基线后 0/0；新增 `scripts/llm_provider_baseline.py` 与 `test_llm_provider_baseline.py`。
- 安全与路由回改：缺配置拒绝回落、scenario+显式 provider 模型配对、model 透传出站、evaluate 缓存键含 provider/model、deep 权重含 pi、基线定向复位（不误清其他 provider）、settings 失败 `degraded_unknown=True`、代理覆盖纳入 fallback、image 跟随 `route.provider`、健康面板三态横幅；观察边界见 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md` §6.10。
- 复核链：R1 两视角（不成立）→ 回改 → R2 两视角（部分闭合）→ 回改 → R3 复验**成立**（`reviews/llm-channels-2026-12-19/SUMMARY.md`）。
- 终局门禁：后端 5,296 passed / 5 skipped；前端 131 files / 942 passed；tsc 0；build rc=0；ruff / `generate_meta --check` / `generate_agent_docs --check` OK。
- owner 待办：`python run.py` 重启验 `/api/observability/llm/health` 与真实 tick 走三云；`register_llm_degraded.py` 签字（当前 `available=true / usable=[agnes, sensenova]`，不注册）；三云 429 限流/并发的运行期表现继续在观察池跟踪（DEV-0583 已加按 provider 退避/冷却与观测）；SenseNova 图像默认已切 `sensenova-u1.6-lite`（文生图实测 200；多模态 chat 用 u1.6-lite 两次 503 `NO_AVAILABLE_POOL`，无法判定）。

## B1 已完成（FR-3 门禁三态化，commit cc9cc959）

- 迁移 `158_advice_trial_tier.sql`：仅 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`
- `advice_service.py`：`TRIAL_THRESHOLD=0.3`；[0.3,0.5) 生成并标 `low_relevance=1`，<0.3 才落阻断；阈值 0.5 不动（D14=d 不降门禁）
- `advice_repo.py`：INSERT 列 + `_COLUMNS` 补 `low_relevance`（读回缺口曾致 1 测试失败，已修）
- `advice_tick.py`：tick 返回加 `trial_generated` 观测位
- `org_profile_service.py` + `main.py`：预置画像包启动幂等种子 `ensure_preset_pack()`（先例 mcp_tool_registry_seed，fail-soft；不走迁移 INSERT——OrgProfile id 必须匹配 ULID `^[A-Z2-7]{26}$`，迁移小写 id 会炸 row_to_model 全路径，教训见 PITFALLS）
- 后端测试：新增 `test_advice_trial_tier.py`（4 用例）；`test_advice_service.py::test_low_match_skips_ai` 适配三态语义；域五件套 69 passed / 8.4s
- 前端：`api/advice.ts` 类型 + `AdviceQueuePanel` 低相关徽标（data-testid=advice-low-relevance）+ 新用例；vitest 122 files / 880 passed；tsc 0
- 活库：`backend/hotspot.db` 迁移 158 已应用、org_profiles=3（支付+互联网/云+制造）

## B1 已完成（FR-2 降级一等状态 + provider 标注，本批）

- 新 `llm_degraded_mode.py`：active 判定唯一来源=route_gate 结论/显式注册（settings 键 `llm_degraded_mode`，owner 豁免机器可读留痕，可撤销）；health 顶层透传 `degraded_mode`
- 新 `shell/DegradedBanner.tsx` 挂 AppShell 主列（NAV4 恒可见）；测试 5 用例
- provider 标注：迁移 159（advice_drafts.provider）+ usage.py 线程局部快照（**非 contextvar**，asyncio.run 边界测试锁定）+ advice 生成轮次 clear/read + deep_read 真实值优先（router 推导退为兜底）
- 实测：全量后端 5,105/5skip（+12 用例零倒退）· 前端 885 · tsc 0 · 守卫 22 · meta OK（services 153/migrations 156）
- 待办：活库 `register_degraded_mode()` 需 owner 签字 reason/basis 后落库（DEV-0542 风险段）

## 下一步（顺序固定）

1. B4 commit 分组（FR-16 / FR-9 / FR-17 docs / 数字文档）+ push → 盯 HEAD CI → 派 2 个无上下文只读 reviewer（建议视角：许可与写回的安全边界 / 兼容与门禁数字）→ `reviews/v0.11.0-b4/` → 回改闭环后 B4 代码面收口
2. FR-6 生产 run 活库执行：LLM 探针恢复后由 owner 在 /work 一屏走六步（键=flow-{advice_id}，trigger_source=user，三件套口径已钉）
3. FR-15+FR-17 干净机走查：owner 全新环境（exemption §3 checklist + 向导 5 步）
4. B5 复核链：push 2d0b5e65 → 盯 CI → 派 2-3 个无上下文只读 reviewer（建议视角：活库数据操作与迁移回滚 / api 层与依赖方向纪律 / 商业诚实与素材-代码一致性）→ `reviews/v0.11.0-b5/` → 回改闭环 → B6 发布收口（含 FR-16 keygen 硬步骤 + 观察窗复核：FR-7 真实 adoption、FR-13 attention_events>0 14 天增长、FR-14⑥ semantic_filter 修复后 7 日 tick 失败率 <10% 复跑、FR-18 定价素材 owner 过审 + 边界①-④裁决）；全部完成后独立 agent E2E（Spec §8 → `reviews/v0.11.0-e2e/E2E_REPORT.md`）+ 独立 spec 验收（Spec §9）
5. 待 owner：`register_llm_degraded` reason/basis 签字落库（DEV-0542 风险段）；FR-16 私钥 keygen（12-27 trial 到期前）

## 观察池（本轮新增）

- `check_v1_endpoint_parity.py` 存量 15 条 MISS（skill-registry 9 / codegarden 4 / dsh 1 / trends 1——退役域 EXPECTED 表未清；非 CI 门）→ B5/工程债批处置
- R2 链复验遗留：① `test_run_auto_execute.py`→`test_feature_gates.py` 顺序组合 6 failed（注册表单例泄漏；596e8a92 前树同败=既有债，全量串行绿）→ B14 工程债；② `V1Prototype.tsx:42` 帮助文案残留「升级 (escalate)」（退役文案）→ 随手批；③ `_ensure_material` SELECT→INSERT 非 UPSERT，双线程并发同 advice 理论撞 PK（失败留痕可重试自愈，单机单用户概率极低）→ 观察
- `ExecutionPlanService.approve` 无信封 CAS（B2 前既有债，R2 reviewer 注记）→ 并入 FR-9 写回审计批评估
- **B3 复核轮（R1/R2 观察，@2026-12-13）**：① 文档 prose 数字漂移在 generate_meta 钉值槽位外（本轮修 PROJECT core 73→74、scripts/AGENTS 迁移 150→157；候选守卫：prose 纳入 --check 需先给 `scripts/AGENTS.md` 类文件建槽位）；② `v1.ts` decided_by 注释「≤64」与后端校验 200 不符（随手批）；③ SentinelActionPage.test 硬编码 localStorage 键字面量 ×3（应 import `ONBOARDING_STORAGE_KEY` 常量，防漂移）；④ tools_registry 无法表达必填参数（靠 description 软约束 + handler 422 兜底，写回白名单批 FR-9 若扩 POST 面需重估）；⑤ R2 OBS-1 老用户升级首见向导（可跳过/可重入，FR-15 设计内）→ owner 干净机走查一并确认
- **B5 FR-13 轮（@2026-12-13）**：① 12-10 快照「summaries 停 W44 / feed 停 2026-11」被当轮实测推翻（W50 已生成、feed 属 30 天沉降节奏）——FR 问题描述类快照数字在实施当日必须复跑，设计文档快照只作线索不作验收依据；② 面板每次进入 /knowledge 全表 COUNT 聚合（adoptions/dead_letters），当前毫秒级，数据涨大后需 TTL 缓存（heatmap 无缓存同型先例）→ 观察；③ attention_events 真实增长属生产观察项（埋点已接线，活库仍 0 行）→ B6 窗满按 PRD 验收「>0 且 14 天增长」；④ `docs/ARCHITECTURE.md` 模块地图顶部框「SentinelShell NAV3」为 prose 残留（真源 NAV4），generate_meta 槽位不覆盖该短语——prose 漂移守卫候选（B3-① 同类实证再+1）→ 随手批
- **B5 FR-12 轮（@2026-12-13）**：① tick 自动 QA 未接（熔断期 job 刷 session-keys 风险）→ 真实回合成功率稳定后再扩面；② QA 历史仅保留最近一次（body_json 单键），多轮质检需独立表 → 观察池；③ advisor.md 生成侧直读路径与 skills.py 注入面双轨并存，统一属引擎扩面后续
- **B5 FR-14 轮（@2026-12-13）**：① semantic_filter 修复后「失败率 <10%」终验需修复后运行数据 → B6 窗复跑（FR14_DATA_HYGIENE.md 附复跑命令）；② tick 预算 1200s 下 R1 长期持续时每 tick 判别量下降（24h 窗口 48 ticks 容量足够无丢失面）→ 观察；③ PRD FR-14「semantic_filter 失败率」口径未指明 tick vs 调用——本轮按 job_runs tick 口径执行并在文档双口径拆分登记，B6 验收措辞需钉口径；④ job_runs.meta_json 既有行 meta 全 NULL 不回溯（新轮次起可观测）→ 无需处置，记录即可
- **B5 FR-18 轮（@2026-12-13）**：① MCP_TOOLS.name↔operation_ids 双清单 index 对齐脆弱——长度守卫+错位全集兜底，长期应合并为单清单（带 tool 元数据一张表）→ 观察池；② tool 启停「重启后生效」语义与全局 toggle 一致，用户预期管理靠 toast 文案——定价素材过审时 owner 一并复核文案；③ 活库 23→21 收敛依赖 owner 下次重启（测试已钉收敛语义，勿手改 owner 域数据）；④ 切分表边界①-④（wiki_write 域归属/proposals 过锁/Pi 表措辞 vs GET 可读/stdio 旁路加 paid_locked 检查）待 owner 裁决 → FR18_SPLIT_REVIEW.md §6；⑤ **复核 R3-P2**：expired 态启动不跑 seed/prune（main.py paid_locked 分支）→ 活库 registry 收敛 21 依赖一次**非锁定态**重启（FR-16 激活后自然发生），B6 活库复验一并核；未收敛窗内卡片按 registry-first 渲染 dsh_* 2 行、点击 switch 必 404（R4-N2，自愈型，重启 prune 后消失）；⑥ **复核 R2-P3-4**：并发连点两个工具 switch 的乐观更新回滚基线短暂过期（单机单用户 UI 概率极低）→ 观察；⑦ **复核 R4-N1（P1）**：默认 `extensions.mcp=false` → handler 路由（mcp_adapters/kl_router）不注册，fastapi-mcp 静默丢弃 → 出厂真实暴露 16/21 而卡片宣称 21 → 启动差集告警+双向守卫已落地（本 commit），本体解绑（选项 A，core_routers 76→78）或登记豁免（选项 B）= owner 决策卡 → FR18_SPLIT_REVIEW.md §6
- **B4 轮（@2026-12-13）**：① PRD FR-9「263 条」与活库实测 281（90 critical + 191 warn）漂移——B6 复核口径统一，文档数字以实测为准；② MCP stdio 直启不经 lifespan，FR-16 锁定仅覆盖 SSE 挂载面（开发者路径，DEV-0551 风险⑤）；③ alert_ack_sla_job 无 channel 配置时 dispatch 空转（dispatched:0），提醒可见性依赖 B5 告警渠道联调；④ FR-9 body 参数必填性沿用 registry 同款软约束（description+422 兜底，同 B3-④ 未解）；⑤ 干净机 FR-17 走查 + FR-16 首启 trial 起算点口径（后端首读非装机）→ owner/定价页素材；⑥ 复验 N-2：`POST /api/wiki/write`（MCP 21 tools 家族唯一 HTTP 直连写面）不在 FR-16 锁表——与 proposals 域 copilot-draft/draft-judgment/failed 随前缀过度锁定同属切分表边界，并 FR-18 定价页素材 owner 复核一并裁决；⑦ 复验 N-4：`generate_meta --classify` 不校验路径存在性（不存在路径也输出 core），工具卫生候选；⑧ 复验测试学训：钉值样例必须取自产生器实际输出形态（F-I 首轮红测漏网根因，DEV-0555）

## B2 已完成（FR-4 研判队列批量处置，DEV-0546）

- 迁移 160 `intel_items.status_source`（auto|human|NULL=存量不可回溯）；confirm/reject/archive 落源，tick/pilot 自动路径标 auto
- `POST /api/intel/items/batch`（confirm|reject|archive|revert，≤50，逐条 fail-soft 保留 reject 联动语义）
- `revert_auto`：仅 confirmed∧auto 可回退人工，回退后计循环日（PRD §7 口径落字段）
- 前端：IntelQueuePanel 多选批量条 + 「自动确认 N 条·查看/回退」区；async-state allowlist 登记 1 条
- 实测：后端 intel 集 118 passed（新增 4）；前端 123 files/888 passed（新增 2）+ tsc 0；meta migrations 157；活库 160 已落，draft 积压 42 = before 值

## B2 已完成（FR-6 机制面，DEV-0545）

- run tick job 返回结构化 dict（errors 语义分离：业务 failed≠job 错误）→ job_runs.meta_json 起新轮次可观测
- budget 两列接线（C12）：`set_execution_plan` 单点派生（seconds=plan.total_timeout_sec，tokens=agentdir.MAX_TOKENS 同源），COALESCE 防冲
- drill T3-tools 适配 12-02 引擎边界收紧（工作根迁 workspace/ + ALLOWED_PATHS 显式）：v0810 4/4 + v0811 6/6 实测恢复
- 回归：关联集 457 passed；新增 5 用例全绿

## B2 已完成（FR-5 审批一屏，DEV-0547）

- `approval_flow_service.py`：六步三态从库中沿链派生（advice→judgment→action→run→plan，无新表无会话态）；advance 逐步执行，每步成功/失败均写 audit_log（flow.stepN.*）
- 八跳收六步：①adopt（=confirm+escalate 幂等）②case 回执 ③judgment generate+publish ④action generate+approve ⑤start+plan/generate ⑥plan approve；LLM 降级按原语义透传（HotspotException 先 raise，其余 424）
- 证据诚实：intel 先登记 v1_materials 台账再引用（hash 取台账值，judgment 校验链锁定）
- 端点净减：GET flow + POST flow/advance 新增，**POST /advice/{id}/escalate 退役 410**；parity EXPECTED +2；core.routers 白名单 +1
- 前端：`work/ApprovalStepper.tsx` + `approvalModel.ts`（纯函数）挂 WorkbenchPage DailyCockpit 后；AdviceQueuePanel 立项按钮改 adopt（端点已退役，testid 不变）；escalateAdvice client 移除
- 实测：test_approval_flow 8 passed；后端全量 5,128/5skip（+7）· 前端 898（+10）· tsc 0 · 守卫全绿 · meta OK（routers 83/services 154）

## B3 已完成（FR-8 Pi 态势读取面 3→11，DEV-0549）

- `tools_registry.py` 白名单 3→11：intel.items/intel.detail/case.list/**action.list**/run.list/run.receipt/alert.list/advice.drafts（action.list 为链闭环补登——run.list 需 action_id，引擎须先查行动）
- 新只读端点 2：`GET /api/intel/detail?id=`（intel_service.get_item）、`GET /api/v1/run-receipts?run_id=`（新 `run_receipt_api.py` 45 行，独立前缀避开 `/{run_id}` 顺序契约；run 缺失 404 / 未落账 receipt=null 诚实空态）
- api→repo 冻结守卫触发后改经 `RunService.get_receipt`（service 层收口）
- 守卫：`test_fr8_read_surface.py` 5 用例（含**生产 app openapi 路径存在性**——白名单指向不存在路径即红）；`test_agent_engine_b1.py` 清单钉值 3→11 + 禁模板断言
- 活库冒烟：intel/detail 200 真实行、run-receipts 404/200（带真实 rcpt 行）；drill v0810 4/4 + v0811 6/6 全 PASS（token 注入链既有，新端点自动物化）
- parity 存量 15 条无新增（新端点非前端消费，EXPECTED 不需登记）

## B3 已完成（FR-7 知识复用回执机制，DEV-0549）

- **adoption→boost 接线**（`knowledge_reuse.auto_recall_for_case`）：近 30 天 adopted 计数 → 分数 +1/条封顶 +3，reasons 带「近30天人工采用 ×n」可解释；**只作用于已文本达标候选，不放宽门槛**；表缺失 → 空表兜底不炸召回
- **三动作 UI**：`RecallKnowledgeSection` 采用/跳过/拒绝按钮组（写 `POST /knowledge/{id}/adopt` decision 三态），已决以徽标替代；`decided_by='owner'`（单机即 owner，验收口径=非 demo_user）
- 新测试：`test_fr7_adoption_boost.py` 5 用例（提升+可解释/封顶/不放宽门槛/30 天窗口/skipped+rejected 不计）+ `RecallKnowledgeSection.test.tsx` 3 用例
- 活库：id=1 demo 行 outcome_note 已标注（保留不删，「标注」路径）
- 观察窗项（B6 复核）：14 天 ≥3 条真实 adoption、knowledge_reuse 真实调用留痕（采用后 recall reasons 即留痕）

## B3 已完成（FR-15 首启 5 步向导，DEV-0549）

- 新 `sentinel/onboarding/OnboardingWizard.tsx`（238 行，**覆盖层非新路由** — 壳纪律）+ `onboardingModel.ts` 纯逻辑（5 步定义/钳制/持久化键）；挂 `SentinelShell` 主列（AppShell）
- 五步全部复用既有 API 零新端点：①诚实声明原文卡 ②org-profiles 预置包选择+自建 create ③llmHealth 可用 provider+降级提示+重检 ④interests 词表勾选（步④→⑤ 时 patchInterests 落库，失败不推进）⑤/work 引导；每步 nav 埋点（card_click + meta.flow=onboarding，本地落账 nav_events）
- 可跳过可重入：localStorage `hotspot:onboarding.v1`；`/settings → 个人画像` 尾挂 `OnboardingReplayCard`（重播事件重开，不静默抹历史完成态）
- desktop 衔接：首启 setup→主窗加载 web→向导自动出现（localStorage 空），main.js 零改动
- 测试：model 4 + wizard 6 用例（含五步全链、跳过持久化、重开、自建画像 createProfile、④空选显式清空 — R1 回改后计数）
- 待 owner：干净机走查 checklist（自测记录，B6 前）；`SentinelActionPage.test.tsx` 3 处 beforeEach 预置向导完成态（该文件假定无 dialog）

## B3 已完成（复核回改两轮：CI 失败处置 + R1/R2轮 九项闭环，DEV-0550）

- `86fc9979`：根卫生门 HANDOFF.md 白名单（同 commit 注理由）+ smoke.spec 全局预置向导 done（e2e 390px 抽屉被覆盖层拦截，CI 超时实证；本地复跑 790ms 过）
- `694db791`（DEV-0550）：FR-7 窗口 cutoff 改 Python isoformat 参数绑定（P3-1 根因：`'T'>' '` 字节比较虚增窗口）+ `my_decision` 读时回填跨刷新（P3-2）+ 向导④空选显式清空（P3-3）+ 文案「个人画像」（P2-1）+ prose 口径（P3-4/5）
- `edcfe077`（R2轮复验 F-1/C1/C2）：cutoff 单源 `_adoption_cutoff()` 三处统一（reuse_stats/ledger 同根因补全）+ test_fr8 命名残尾 + DEV-0549 命令组合实测钉死（107 = fr8+test_agent_engine.py+b1）
- 复核链：R1（9 发现）→ R2（成立 2 观察）→ R2轮复验（4/5+1）→ 全闭环，SUMMARY 判定**成立**；主链独立复算成立（11 端点零漂移/boost 门槛顺序/三接口字段全符）
- 终局门禁：后端 5,146/5skip · 前端 912 · tsc 0 · drill 4/4+6/6 · CI @86fc9979/@694db791 success

## B4 已完成（FR-16 许可与试用机制，DEV-0551）

- `backend/license/` 新包：三态机（trial 懒起算 14 天全功能 / active Ed25519 验签+机器绑定 / expired 五 reason 枚举含 clock_rollback）；状态单键 settings `license.v1`（先例 llm_degraded_mode，零新表零迁移）
- `LicenseGateMiddleware` 锁表=D12 切分表逐行（cases/actions/runs/proposals/artifacts/agents/agent-engine/mcp 写方法 + alerts POST；研判域写面免费；GET 全免）；402 统一 envelope；中间件序位于 TokenAuth 内侧；`HOTSPOT_LICENSE_ENFORCE=0` 逃生阀
- MCP 装配层锁定：expired → /mcp/sse 不挂载（404 不崩溃）+ withheld 日志；stdio 直启盲区入观察池（DEV-0551 风险⑤）
- 签发 CLI `scripts/license_issue.py keygen|issue`（私钥 `~/.hotspot-license/ed25519.pem` 永不入库；`PUBLIC_KEY_B64` 空占位期间 activate 恒拒显式报错）；requirements.txt 显式声明 cryptography
- 前端 LicenseCard（设置→个人画像）：三态徽标/倒计时/机器指纹复制/激活输入 + 状态形状校验
- 实测：fr16 20 passed（含 CLI 契约）· LicenseCard 8（R1 F-D 回改后）· 结构守卫 17 · P95 200 次 <100ms · 签发→验签→激活 E2E 过；routers 84→85 / core 74→75
- 待 owner（B6 硬步骤）：活库 trial **12-27 到期**前 keygen+自签发激活，否则行链被自家锁

## B4 已完成（FR-9 Pi 受控写回 + 告警闭环，DEV-0552）

- 第二注册面 `write_ops_registry.py`（与 builtin_fetch GET 红线完全隔离）：3 op 全映射既有已鉴权 POST 端点；防注入双保险（Python `render_path` 与 TS `renderPath` 同 `^[A-Za-z0-9_-]{1,64}$`）；0600 原子物化 `write-ops.json`
- 默认关三闸：`AGENT_ENGINE_WRITEBACK=1` 才物化（关闭翻转清残留）+ supervisor 从子进程 env 移除两键 + 引擎 `loadWriteOps` 自闸；另需 `AGENT_ENGINE_TOOLS` 点名 builtin_act（六层 fail-closed 不放松）
- 引擎 `writeback.ts`：performWrite 回环闸/redirect manual/3xx 拒/64KB 上限；审计 `kind:"writeback"` 同源 JSONL，请求体/响应原文不落审计（GW-4）
- `alert_ack_sla_job`（jobs 57→58，+25min 错峰）：critical 未 ack ≥24h → detail.escalated_at（同 isoformat 比较，DEV-0550 纪律）+ record_audit + dispatch(source=alert_ack_sla)
- 存量处置：`scripts/fr9_alert_triage.py` 规则归类（drill_test 1 / test_load 55 / llm_outage 20 / collector_errors 14；未知 metric 拒跑）；副本库 apply→rollback 往返验证后活库 --apply：**critical 存量 90→0**（快照后新触发 id=716 一条真实活跃告警，非处置遗漏），不删行，快照 `data/fr9-triage/`（gitignored）；drill 打标源头既有（HOTSPOT_DRILL=1）
- UI 面：AlertsPanel/ActiveAlertsBanner 既有 ack 复用，零改动满足「UI 告警列表+ack」
- 实测：fr9 15 passed · test_feature_gates 49 passed（58 钉值）· 引擎 vitest **91 passed**（+13）+ tsc 0 + build 过 · drill v0810 **4/4** + v0811 **6/6**（写回面后红线回归）· meta OK（jobs 58）

## B4 已完成（FR-17 签名降级交付 D10=b，DEV-0553）

- 三文档：`SIGNING_RUNBOOK.md`（95 行，codesign→notarytool→staple→spctl 六步 + PyInstaller 自底向上 + entitlements 最小集）、`INSTALL_UNNOTARIZED.md`（34 行，3 步安装+FAQ 含诚实声明）、`reviews/V0.11.0-FR17-EXEMPTION.md`（45 行，豁免登记+干净机 checklist 3.1-3.8）
- 外部事实纪律：Apple 文档核实失败（域校验拒绝+搜索后端 401，2026-12-13）→ 三处显式标「未证实」，执行时官方复核；零代码改动（build_v5_dmg.sh 本批未动）
- 待 owner：干净机走查 checklist（B6 前）；notarized DMG 留 v1.0.0


## B5 已完成（FR-13 学习回路面板与阅读回流复活，DEV-0558）

- **埋点接线**：`ReviewMode.tsx` 复习卡报 `view`、切卡/离开报 `dwell`（dwell_seconds 全量上报，>30 转 SM-2 判定留后端）；仅 `entity_type==='knowledge_item'` 上报（hotspot 不在 knowledge_items，record_event 必 404）。至此埋点面 = DeepRead（既有）+ Review（本批）双路径。
- **聚合端点**：`GET /api/attention/learning-loop?days=N`（attention_events_service.learning_loop_snapshot）——回流日聚合/类型分布/首末事件 + K3 三态（not_recorded/no_boost/normal，demo_user 与 NULL decided_by 不计 real）+ recent adoption 联查标题 + boost（复用 kernel_kpi_service.k3_boost 同源）+ 死信现状 + 四产出目录计数。单端点、零新 router/service 模块（门禁数字零漂移）。
- **面板**：`LearningLoopPanel.tsx` 挂 KnowledgeHomePage /knowledge 区块（NAV4 纪律，非新入口），三态骨架/错误重试/诚实空态 + demo 披露条 + 现状条；`normalize()` 防御缺字段。
- **目录处置登记 100%**：`docs/v0.11.0/FR13_OUTPUT_DIRS.md`——summaries **恢复**（weekly-2026-W50 实测存在，weekly_maintenance 链活跃）/ feed **恢复-正常**（30 天沉降节奏非断链）/ digest、sources **退役**（全仓零写入方；简报能力由 digests 表 + `/` 简报卡承接），退役目录保留磁盘不删（wiki 根属 owner 域）。
- **验收状态**：面板三态组件测试 5 ≥3 ✅ · K3 KPI 非 null（活库 boost sum=11 / runs_with_meta=20 / last_run 2026-12-12）✅ · 目录登记 4/4 ✅ · attention_events>0 且 14 天增长 → **生产观察项**（埋点已接、活库 0 行，B6 窗满复核，同 FR-7 adoption 处置）。
- **数字**：后端全量 5,201 passed / 5 skipped（474.99s，+8）· 前端全量 927 passed（+7）· tsc 0 错 · vite build ✓ · ruff ✓ · `generate_meta --check` OK。

## B5 已完成（FR-12 advice 角色质检与角色×技能矩阵，DEV-0559）

- 新 skill `backend/config/advice_skills/advisor-qa.md`（四维检查 + pass/needs_fix/reject 裁决），与生成模板 advisor.md（ai_hub 直读路径）明确分离。
- `POST /api/v1/advice/{id}/qa` → `advice_qa_service.qa_draft`：命名会话 `advice:{id}`（role=advice, skill=advisor-qa 注入面）→ 回合解析 → 消毒（非法 verdict 钉 needs_fix）→ 合入 `body_json["qa"]` 留痕；失败全路径 fail-soft 不写脏痕。
- 行数守卫处置：advice_api/advice_service 超限 → 按 R3 先例拆 `advice_qa_api.py`/`advice_qa_service.py`，routers 85→86 / services 154→155 / core_routers 75→76 同 commit `generate_meta --fix`。
- 矩阵文档 `docs/v0.11.0/FR12_ROLE_SKILL_MATRIX.md`：intel 活跃 166 / advice-qa 本批激活 / knowledge-editor·reporter 零消费列后续；真实非 intel 产出受阻于运行环境（引擎 401 token 不一致 + R1 熔断），owner 复跑命令在册，计 B6 窗。
- 数字：新测试 11 passed · `-k advice` 95 passed 无回归 · 后端全量 5,212/5skip（+11）· ruff ✓ · `generate_meta --check` OK。

## B5 已完成（FR-14 工程债与数据卫生，DEV-0560）

- **①S110 治理**：backend 45 文件 65 处立即 pass 逐条读上下文全为有意 fail-soft → `# noqa: S110  # 原因`；`ruff.toml` select 纳入 S110（ignore 删除 + scripts 演练脚本豁免 17 处）→ **CI ruff 即防回潮守卫**；守卫 `test_fr14_silent_pass.py`（3 用例：全量 exit 0 / noqa 必带原因 / 配置不回退）。RUF100 联动实证：S110 不入 select 则 65 noqa 全判 unused——三处必须成对改。
- **②迁移 down**：151~160 各补 `*_down.sql`（runner `_down` 后缀排除，先例 046）；`test_fr14_migration_down.py`（4 用例）空库全链 up→逆序 down→再 up schema 快照复原 + 152 去重语义 + 155/156/157 wechat 链。152 纯数据删除不可逆（down=占位+快照口径如实注记）。
- **③⑤活库卫生**：`scripts/fr14_data_hygiene.py --apply`——**实测推翻快照两处**：dead_letters「未处置 317」方向反了（实为已处置 317/未处置 2），处置后 **319/319=100%**；ai_scores 孤儿 25,865 全为 `kl-` 前缀旧 id 方案遗存（三域 0 命中）→ CSV 快照 3.0MB → DELETE → 0。回执 `docs/v0.11.0/FR14_DATA_HYGIENE.md`。
- **④⑦守卫**：`test_fr14_readonly_guard.py`（3 用例）——v1_signals 唯一活写点=C05 evidence 链（白名单），scheduler/collectors 零写；`_now_iso` 生产代码 0 处（tests fixture 不在口径）。
- **⑥semantic_filter**：实测 18/94=19.1% tick 失败率，16/18 为 **1500s 看门狗超时**非 LLM 错 → tick 自预算（env 默认 1200s，超预算 `budget_exhausted` 温和收尾复用下轮重扫自愈）+ fail-open 计数移出 errors（P1-3 契约留给真失败）+ job 透传 summary 落 meta_json；llm_usage_log 调用口径 36.7% 属 R1 供应面归 FR-2。
- 数字：后端全量 **5,228/5skip（578.60s）** · ruff ✓ · migrations 157→167 · commit `9f8dc458`。

## B5 已完成（FR-18 MCP 产品化 surfaced，DEV-0561）

- registry 收敛：活库实测 23 行 vs MCP_TOOLS 21（dsh_* 残留，seed 只增不减）→ seed 自带 `prune_except`（空清单防御不清表），下次重启自动收敛 21（活库不手改）。
- 新 `mcp_registry_service.py`（services 155→156）：api 层 repo 直调禁令下的服务层门面；暴露面过滤 `enabled_operation_ids` **清单作参数注入**（不 import backend.api，依赖方向守卫）；空表/DB 异常/清单错位 **fail-open 全集**。
- 启停链：`PUT /api/settings/mcp/tools/{name}/enabled`（越界 404 / 未 seed 409 / note 如实「重启后生效」，与全局 feature.mcp 同启动期语义）+ MCPSettingsCard 状态列 switch（乐观更新+失败回滚+toast）。
- 送审物（owner 过审不可自评）：`PRICING_PAGE_DRAFT.html`（诚实声明位/知免费·行+MCP 付费切分/D16 定价即将公布）+ `FR18_SPLIT_REVIEW.md`（切分表 vs `license/gate.py _LOCKED_PREFIXES` 逐行实测 + **边界①-④ owner 裁决清单**）。
- 数字：`test_fr18_mcp_tools.py` 5 · `MCPSettingsCard.test.tsx` 11（+2）· 前端全量 **929** · tsc 0 · api 层/行数守卫全绿（mcp_config 177 踩上限零新增）· commit `2d0b5e65`。

## B6 已启动（FR-16 keygen 硬步骤①，DEV-0564；观察窗基线 2026-12-13 实测）

- **硬步骤①（完成）**：`scripts/license_issue.py keygen` 正式 Ed25519 对——私钥 `~/.hotspot-license/ed25519.pem`（0600，离线，永不入库，**owner 待办：异地加密备份**）；`PUBLIC_KEY_B64` 占位 `""` → 正式公钥入册（配对断言 True）；自签发 365 天 pro 激活码 `~/.hotspot-license/self_license.txt`（含机器指纹 `m-D383BC48…`、expires 2027-12-13，离线验签 OK，不入库）。**激活待重启走查**（当前 8000 进程载空钥旧码，R4-honesty N1 同源）：重启 → `/api/license` 指纹一致 → 设置页粘贴 → 三态断言 + registry 23→21 收敛 + 新端点活库复跑。12-27 trial 到期前为硬线。
- **观察窗基线（只读实测 @12-13，非验收时点）**：FR-7 adoption **1 行且 demo_user（09-07）→ 真实 ≥3 未达标**，窗自 B2 收口起算；FR-13 attention_events **仍 0 行**（埋点已码未活——旧进程未载新码，重启后起计，14 天窗相应顺延）；FR-4 advice_drafts 近 7 日 **0** 新增（FR-12 真实非 intel 产出同样受制 LLM 供应 R1 面）；v1_runs 9 条最晚 12-02（无新生产 run）；registry 23 行等 prune。→ B6 复核以「重启后窗满」复跑为准，本块仅钉基线防口径漂移。
- **t0_new 决策记录（2026-12-26，D-03/D-07 执行）**：原 `t0=2026-12-13` 的 14×24h 窗在数学上凑不满「≥10 个自然日有 human 动作」（实测窗内 human 动作日 0 天），按 D-03 记新起点 **`t0_new = 2026-12-26T00:00:00+08:00`（= `2026-12-25T16:00:00Z`）**，窗止（不含）`2027-01-09T00:00:00+08:00`（= `2027-01-08T16:00:00Z`），重开 14×24h 窗。逐日字段表、Day-1 实测快照、可复跑只读脚本见 `reviews/v0.11.0-observation/t0-new-2026-12-26.md`。**本行只补记决策与落点，未修改 PRD §7/§8/§9 合同条款原文**；窗满前 FR-4/FR-7 一律记 `not_evaluated`。

- **E2E 首跑（独立 agent，`reviews/v0.11.0-e2e/`）**：六场景 **4 成立**（onboarding / 许可三态全 HTTP 流转含现场签发激活 / Pi 态势 / 壳纪律）**2 无法判定**（行链 HTTP 段、降级横幅活证据——同因 AI 通道全断，环境性；收口条件=通道可用后复跑报告附录命令）。缺陷裁决（E2E_VERDICT.md）：**D1 generate「failed:false」不成立**——复现踩幂等锚路径（AI 未被调用），真 AI 失败必 failed:true，API 层三面性补钉 ×3（此前零覆盖）；**D2 活库 collection_runs 漂移成立**——001/041 已录而表缺失，新增 161 幂等自愈迁移（+down 边界注记），活库待重启自动修复；migrations 167→169。观察池：① D2 漂移成因未证实（自愈后观察复发）；② 前端「锚齐」与「确无建议」呈现同形——FR-4 队列既有数据可辨，不改契约；③ 场景 2/3 复跑入口已附报告。
- **spec 验收首跑（独立 agent，PLAN §9，`reviews/v0.11.0-spec-acceptance.md` @e1afaeb6）**：18 FR 三态——P0 成立 FR-5/15/16 + 无法判定 FR-4/7（观察窗第 1 天，非阻断层）+ **不成立 FR-1/2/3/6**；P1 成立 8/9/10/11、无法判定 13/17；P2 成立 14、延后登记 12/18。**通过条件不满足，v0.11.0 未获发布授权**——阻断全部集中在**运行事实层**（LLM 全断致 tick/drafts/生产 run 零发生 + owner 未执行的注册/走查/裁决），机制面与仓库声称逐项复算吻合（全量 5,238、meta 169、82+33+11 定向守卫、活库只读 SQL 复算）。本轮已闭环：FR-1 三页 P95 基线补采（Playwright 临时副本实例，含 161 自愈活证——副本重启后 health 全 ok）、B2 SUMMARY「drill 25/25」口径更正段、RELEASE_NOTES 169 数字。剩余收口条件见报告 §2：FR-2=owner `register_llm_degraded.py` 签字（机器可读豁免即闭环）；FR-3/6=LLM 恢复窗复跑 + owner /work 一屏生产 run；FR-4/7/13=窗满复跑；FR-17=owner 干净机走查；FR-18=过审+N1 裁决。**观察池**：④ D2 副本经 161 自愈实证（重启后 collection health ok），复发监控待 owner 重启后复跑；⑤ drill v090_v2 本机 24/25 的环境覆盖型 FAIL 已更正登记，B6 发布门复跑口径=`env -u AGENT_ENGINE_TOOLS`。
- **CI 状态**：@34ce78d5 success；@15a0b8d0 被 `cancel-in-progress` 取代（非失败，@479366d5 树含其全部改动）；**@479366d5 backend job 红**——`test_fr13_learning_loop` 日桶断言跨午夜 flake（UTC 01:17 跑，`now-120min` 落前一日；非 B6 改动引入），修复锚定当日固定时刻（DEV-0565，8 passed）→ **@44138f17 success**。后续链：@e33aa267（发布说明）success → @e1afaeb6（E2E 裁决 commit19）success → **@476da195（spec 处置 commit20）success**（5 job 全绿，weekly-m2-verify 常规 skip）。**教训**：CI 凌晨时段跑批暴露时区敏感测试，此类断言一律墙钟解耦（PITFALLS 已录）。

## B2 实施底账（只读调研 2026-12-13，Explore agent 佐证齐全）

- **FR-4 差距**：demo `v0.10.0-frontend-demo.html:224-390` 研判对象=intel draft（置信列/auto 0.9 留痕/revert/循环日只认人工，archive 不计）；现 `AdviceQueuePanel.tsx` 有筛选/单条采纳/驳回留痕，缺批量处置与自动确认可视化；后端 `advice_api.py`/`intel_api.py` 全部单条端点，**无批量 confirm/dismiss**；auto 段=`jobs/maintenance.py:99-112`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 默认 0.9）
- **FR-5 挂点**：`ActionQueueView.tsx:80-96` 已同屏堆叠 Judging+Case+Advice+Approval 四队列（一屏雏形在 /action）；新屏挂 /work 或 /action 均归 work 菜单（`menuOf.ts:91-92`），挂 /work 需补 `SUBNAV_DEFS.work :50-54` 入口；8 跳链各落点见调研（intel→knowledge→advice→case→approve→run→proposals→artifacts）
- **FR-6 缺口**：`run_auto_execute_tick_job() jobs/maintenance.py:489 返回 None 吞异常 → job_runs.meta 全空`，修法照抄 `advice_tick.py:209-236`（返回 dict，注释先例=108 条 meta 教训）；budget 列已存在（101 :54-55）未接线；生产 run 链=escalate→action approve（run_api.py:186）→`run_service.create_or_replay :98`→claim/start/finish→`execution_runner/runner.py:473 execute_and_settle`（receipt :453 / artifact :417 写入方齐）
- **回归面**：test_run_auto_execute / test_run_ledger / test_run_receipt / test_execution_* / AdviceQueuePanel.test.tsx / nav4_shell.test.tsx

## 已知坑（本批命中）

- 迁移里 INSERT 业务数据违反模型约束 → 小写 id 触发 24 失败 + 38 分钟异常慢（修复后 8.4s）
- 全量 pytest 超 590s 会被 timeout 掐死 → 后台跑用 1500s
- pre-commit 的 generate_meta --check 在未暂存 scripts/ 改动时用旧脚本反推 → 数字改动与代码同 commit
- contextvar 不跨 `asyncio.run` 回传 → provider 快照必须用线程局部（有回归测试锁定）
- 线程局部快照泄漏：deep_read 测试曾读到上一测试残值 → 生成前必须 clear

## 2026-12-18 P0/P1/P2 修复收尾（DEV-0575~0581）

- 计划 `docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`：47/52 步完成并勾选；剩 5 步为 owner 项（P0-5 Step 3 降级签字、P0-6 重启补跑 4 步）。
- 代码面：P0-1 3 个 5xx 修复 + 路由冒烟门禁（DEV-0575）；P0-2 owner 选 C 规则落地（DEV-0577）；P0-3 版本头守卫；P0-4 pi `--model` 接线（`qwen-token-plan/qwen3.8-flash`）；P0-5 快照 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`；P1-1/P1-2 react-router 7.18.7 + npm audit 阻断（DEV-0576）；P1-3 optional 依赖下限；P2-1~P2-4。在途 FR-2 24h 灾难性失败判据（DEV-0579）、FR-13 v1 知识表阅读回流 + 深读回退、FR-12 advice QA 前端入口（DEV-0580）。
- 复核：一轮 `reviews/B-P0P1P2-2026-12-18.md`（无上下文只读 reviewer，总结论不成立：35 条断言 成立 23 / 不成立 8 / 无法判定 4）→ 复核回改 DEV-0581（FR-12 持久化 qa 契约、健康面 24h、P0-1 拆 security.py、数字口径纠错）→ 二轮 `reviews/B-P0P1P2-2026-12-19-r2.md`（A6/A28/A29/A34/A35 转成立；A12/A14/A32 仍属 owner 待办；文档漂移 §2 已修）。
- 待 owner：P0-6 重启补跑（8000 无监听；llm_usage 24h 0 ok/91（UTC ISO 口径，2026-12-19 00:05 查询）；attention_events 0）；`register_llm_degraded.py` 签字；12-27 许可激活硬线；FR-17 干净机走查；FR-18 N1 裁决；D16。
