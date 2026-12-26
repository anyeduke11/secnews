# PRD 对齐审计 — 2026-12-22（v0.11.0 审计补齐 · T0-1 裁决预置落盘）

> 依据项目规则 1（唯一权威文档）、规则 7（重大设计/计划变更写对齐审计）与 `docs/superpowers/plans/2026-12-22-v0.11.0-audit-remediation.md` §G.0。
> 触发：2026-12-22 全仓深度审计（`docs/audit/HOTSPOT_FULL_REPO_DEEP_AUDIT_2026-12-22.md`）判定**不通过**（18 FR：成立 3 = FR-8/14/15；不成立 13；无法判定 2 = FR-7/17），据此创建 v0.11.0 审计补齐计划；owner 于 Goal 指令第 4 条授权「争议/需裁决内容按现有建议直接生效」。

## 1. 裁决预置（D-01 ~ D-07，按建议直接生效）

| 编号 | 裁决点 | 生效选项 | 生效口径 | 影响 Task |
|---|---|---|---|---|
| D-01 | 旧 `/api/agents/*` 路由处置 | 选项① | 410 退役 + 删除 `_registry_extensions` 扩展注册；与受管 Pi 引擎唯一执行面一致 | P0-3 |
| D-02 | D17/D18 与 FR-2 口径 | 选项①（D18 唯一） | 只留 D18：基线后 per-provider 成功率，固定窗口 `[起,止]`、`分母 total>0`、`≥80%` 为达标；无样本 `not_evaluated` 不得记通过 | P0-5 / P0-7(c) |
| D-03 | FR-4 观察窗与门槛 | 选项① | 统一「t0 起 14×24h 且 ≥10 个自然日有 human 动作，窗口未满不得判通过」；t0 取 B2 首日；12-13 起算至 12-27 不可达 → 记录新 t0 并重开窗 | P0-5 / P0-7(d) |
| D-04 | K1 字段口径 | 选项①+③ | 主值 `published_at`（`quality≥60`）；并列保留 `ingested_at` 统计作对照字段 | P0-5 / P0-6 |
| D-05 | FR-18 MCP 16/21 | 优先①；可控性不满足则② | 0.5 天时间盒内试①（补/解绑使默认 21/21，涉及 core_routers 变化须 `generate_meta --fix`）；不满足则②：豁免登记 + PRD 改宣称 16/21 + 守卫锁名单 | P1-6 |
| D-06 | `self_license` 激活 | 立即执行 | keygen 已完成；owner 执行激活并重启活实例；过期后只读锁定 | P0-4 |
| D-07 | 观察窗不可达 | 分项处置 | FR-4/7/13 重开窗（记录 `t0_new`）；FR-2 修复供应后按 D-02 复测；FR-17 无法执行记「无法判定」+豁免登记 | P0-7 / P2-5 |

> **依据**：Goal 指令第 4 条——按 T0-1 现有建议直接生效并纳入最终计划。**推翻规则**：若 owner 后续书面推翻某项，按计划 §G.8「裁决推翻处理」回改受影响 Task 与 Day 表，禁止边做边改口径。

## 2. 落盘位置

- `docs/v0.11.0/V0.11.0_PRD.md` §10.3（新增「审计补齐裁决 T0-1（D-01 ~ D-07）」表）+ 附录 B 修订记录「draft.5（进行中）| 2026-12-23」。
- `docs/superpowers/plans/2026-12-22-v0.11.0-audit-remediation.md` §G.0 裁决预置表（生效口径与排期约束）。
- 本文件（审计留痕）。

## 3. 执行事实（D0 · 2026-12-23 补跑，原定 2026-12-22）

- **P0-4 / D-06**：owner 授权执行 `POST /api/license/activate`（字段 `license`，自许可 blob 只读读取、不回显）→ HTTP 200 `activated=true` `enforced=true`；重启活实例（`127.0.0.1:8000`）后 `GET /api/license` 返回 `state=active`、`activated=true`，不再处于 trial 过期路径（12-27 硬截止解除）。
- 只读核验：`settings['license.v1']` 已写入激活记录（仅检查状态字段，不打印密钥）；`/api/license` 仍显示 `trial_days_left=5` 为历史字段，不影响 `state=active`。
- 重启后启动日志另见 `mcp exposure gap: 5/21 op ids 未注册`（P1-6 / D-05 处理范围，本批不改）。

## 4. 未完成（待后续 Task，不在 T0-1 范围内）

- ~~`V0.11.0_PRD.md` draft.4 硬伤 P1–P9 修订 → P0-5（D2–D3）~~（Day2 已完成，见 §6）
- ~~K1 分母口径代码改造 → P0-6（D2）~~（Day2 已完成，见 §6.2）
- 观察窗 t0 重开窗与运行事实恢复 → P0-7（D3，owner 操作）

> 2026-12-23 更新：P0-1 / P0-2 / P0-3 已在 Day1 闭合（见 §5）；P0-4 已在 D0 闭合（见 §3）；P0-5 / P0-6 已在 Day2 闭合（见 §6）。

## 5. 执行事实（Day1 · 2026-12-23：P0-1 / P0-2 / P0-3）

- **P0-1（F-01 / FR-5）**：`GenerateActionRequest` 补 `submitted_by: str = "user"`；`POST /api/v1/actions/generate` 复跑由 500 变 400 `E_VALIDATION`（业务校验态，不再 500）；新 `backend/tests/test_action_ops_generate_api.py` 3 用例（带/省略字段 200 + 服务收到 `submitted_by`；非法 body 422）。
- **P0-2（F-02 / FR-16）**：`backend/license/gate.py` 新增 `require_paid_domain(domain)` 与共用 `locked_extras(domain)`/`LOCKED_MESSAGE`（402 信封与中间件同 9 键）；`advice_service.adopt`（confirm 前，domain=`cases`）与 `approval_flow_service.advance`（入口，domain=`approval_flow`）服务层守卫；未把 `/api/v1/advice` 整前缀加入 `_LOCKED_PREFIXES`；`test_fr16_license.py` 追加 4 测试 / 9 用例（过期 adopt/advance 六 step 全 402 零 Case + advice 状态不变；免费域 200；trial 透传）。controls_e2e 复跑：两处绕过 200→**402**。
- **P0-3（F-03 / D-01=①）**：删除 `backend/api/agents_api.py` 与 `_registry_extensions` 无条件注册；`main.py` `/api/agents` 410 垫片（五键，`E_GONE`，replacement `/api/agent-engine/sessions`）；修垫片 POST 响应体被请求体覆盖缺陷（工厂闭包）；`core/routers.py` 移除 `agents_api`；`agent_bridge` 保留（enforcer 非路由调用）；新 `backend/tests/test_agents_legacy_retired.py` 5 用例；`generate_meta --fix` 后 `--check` OK（routers **85** / core_routers **75**）。
- **E2E 留痕（R-3）**：原件 `docs/audit/controls_e2e_results_2026-12-22.json` 已备份并保持不动；复跑结果另存 `docs/audit/controls_e2e_results_2026-12-22.rerun.json`。
- **复核状态**：实现侧不自评 PASS；独立只读 reviewer（`reviews/B-v0110-P0.md`）属 P0-8 / D3，待派。

## 6. 执行事实（Day2 · 2026-12-23：P0-5 draft.5 + P0-6 K1 口径）

### 6.1 硬伤 P1–P9 修正对照表（draft.4 → draft.5）

| 硬伤 | 位置（draft.4） | 改前 | 改后（draft.5） | 依据 |
|---|---|---|---|---|
| P1 D17/D18 并存 | `:92`、`:141-143`、`:356-357` | D17「AI 降级模式产品化=a」与 D18「不注册降级」并存；O4/FR-2 保留「或降级模式显式注册+owner 豁免」 | 只留 D18；原降级模式决策撤销（编号不复用）；O4/FR-2 去掉降级注册/横幅分支；全文 `D17` 0 命中 | D-02 |
| P2 FR-4 三重门槛 | `:159`、`:303`、`:317` | FR-4「14 天内 ≥10 天」、B2「研判动作 ≥5 天」、§9 把「循环日 ≥10」放不阻断层 | 统一「t0 起 14×24h 且 ≥10 个自然日有 human 动作；窗口未满不得判通过」；B2 中间闸删除；§9 采用观察层与 P0 验收同步；原 t0=12-13 不可达 → 记录 `t0_new` 重开窗 | D-03 / D-07 |
| P3 FR-2 7日 vs 基线后 / pi 无 baseline | `:141-143` | 「7 日成功率 ≥80%」与「基线后口径」冲突；pi 无 baseline 却可被手工套 12-19 基线 | 固定窗口 `[起,止]`、per-provider、分母 total>0、≥80%；`baseline_at` 仅对已登记 provider（agnes/sensenova/qiniu）生效；**pi 无官方 baseline 不得手动手套**（按完整 7 日）；无样本 `not_evaluated` | D-02 |
| P4 头部基线/§1.1 tag | `:5`、`:33` | 头部基线 `9b4cdfff`；§1.1「v0.9.0/v0.10.0 未打 tag」 | 头部基线 = 审计基线 `HEAD 6cdaf612`（2026-12-23，origin/main 齐平）；§1.1 改「`v0.9.0` / `v0.10.0` tag 已存在，`v0.11.0` 未打」 | 实测 `git tag` |
| P5 §1.1 数字过时 | `:33-36` | 82/57/19/152/154；5089 passed；207 dirty | `python3 scripts/generate_meta.py` 实跑：**85 / 58 / 19 / 158 / 169**（core_routers 75 / mcp_tools 21；用户表 114 只读 `sqlite_master` 实测）；测试口径 5,350 collected = 5,327 passed / 18 failed（macOS sandbox-exec rc=71 环境性，非回归）/ 5 skipped；前端 131 files / 945 passed；工作树 HEAD `6cdaf612` | 实跑输出（不手算） |
| P6 drill 脚本/数字错误 | `:173`、`:267`、`:339` | 「drill 25/25」口径不明（PLAN 误指 `drill_v0811_t3.py`） | 实物口径：`scripts/drill_v090_v2.py` 25 项全 PASS 本体；`scripts/drill_v0810_t3.py` 4/4；`scripts/drill_v0811_t3.py` 6/6（B1-①~⑥，B1-⑥ 复跑 v0810 四项） | `Glob scripts/drill_*` + 脚本内 check 计数 |
| P7 无样本放行≠达成 | `:143` | 「无样本放行」与「≥80% 才算达成」并列，未说明裁决权 | 明确 `not_evaluated` 单列、不得记通过、不阻塞路由；§9 新增发布门三态表（pass / fail / not_evaluated），`not_evaluated` 不计入通过栏 | D-02 |
| P8 FR-15 实现方式写错 | `:235` | 「复用 `desktop/main.js` setup 窗口模式扩展」 | 改「纯前端 `localStorage` 覆盖层（键 `hotspot:onboarding.v1`），`desktop/` 零改动；可跳过、可重入（/settings → `OnboardingReplayCard`）」 | 代码事实（PROGRESS §B3） |
| P9 K1 字段口径 | `:279`、`kernel_kpi_service.py:41-56` | PRD 写 `published_at`，实现用 `ingested_at`；当前值停在 7.53% | PRD §7 与 `kernel_kpi_service.k1_conversion` 统一 D-04：主值 `published_at >= since AND COALESCE(quality_score,0) >= 60`，返回 `value/numerator/denominator/intel_rows_published` + 对照 `intel_rows_ingested`（`ingested_at >= since`，不参与主值）；当前值 0.14%（1/708，2026-12-23 复算；审计时点 1/766=0.13%） | D-04 / P0-6 |

**F5 字段级口径补全**：FR-3（tick meta 区分 `candidates=0` 业务空 vs `supply_failed` 供给失败）；FR-4（t0 起 14×24h、≥10 自然日、`t0_new`）；FR-5（「跳」= 页面级导航 ≤2 次，stepper 按钮点击不计；真实响应形状契约测试，禁止扁平 mock）；FR-6（三件套字段：`trigger_source`、`idempotency_key`、`inputs_json` 真实输入、`receipt_hash` + `content_hash` 同 `run_id`）；FR-7（真实用户 = `decided_by ≠ demo_user`，14×24h 起止可复算）；FR-9（历史存量处置与新增观察窗分列、不混算）；FR-10（`org_profiles.tlp_preference → outbound.resolve_level` 映射表 + 生产非默认样本 ≥1 不含测试/drill 窗口）；FR-11（每 provider 分支静态守卫 + 负向用例 ≥2）；FR-16（全入口清单：中间件 9 前缀 + 服务层 `require_paid_domain` 两处，每入口 402 用例且行数不变）；FR-18（按 D-05 落 21/21 或 16/21 + 豁免登记 + 守卫锁名单）。

**端点纪律（FR-5）**：本版本 P0-1（`GenerateActionRequest.submitted_by`）与 P1-3（审批响应形状契约）均不新增端点；退役端点登记：旧 `/api/agents/*` → 410（D-01，P0-3 删除 `agents_api.py`）、`POST /api/v1/advice/{id}/escalate` → 410（v0.11.0 B2 FR-5 退役，语义并入 `advice_service.adopt`）。

### 6.2 P0-6 K1 归因（只读 SQL，2026-12-23，活库 `backend/hotspot.db` `mode=ro`）

**结论（不含糊）**：K1 跌破 1% **不是数据丢失、也不是 trace 链路损坏**，而是**知识/情报供给近零（分子塌缩）**叠加**分母口径差**；两种口径的比值均远低于门槛。

- 只读复算（`since = now-7d = 2026-12-16T01:58Z`）：
  - D-04 主口径 `hotspots WHERE published_at >= since AND COALESCE(quality_score,0) >= 60` = **708**（审计 12-22 时点 766）；
  - 旧口径 `hotspots WHERE ingested_at >= since` = **1080**（审计时点 1083）；
  - 分子 `v1_knowledge WHERE created_at >= since` = **1** → 主值 **0.14%（1/708）**，旧口径 0.09%（1/1080）。
- 分子为何只剩 1 条：
  - `v1_knowledge` 总 110 条，30 日内 109 条中绝大多数集中在 **12-04~12-07** 批量；14 日内仅 2 条（12-13、12-22）；7 日内仅 1 条（id `455NHRTX7VYV755K2BJ3OBVXLJ`，`kind=compliance_obligation`，created `2026-12-22T07:57:26Z`）。
  - 该条 `source_intel_id='1dc3d93b2cba437186bcab024bb094f7'` 命中 **`intel_items`**（非 `hotspots`；created 2026-12-10、status=confirmed、anchor_hotspot_id 指向另一热点），其 `evidence_refs_json` 的 `material_id=intel_1dc3d93b…` 在 `v1_materials`（共 108 条 `intel_%`）中**可解析 → trace 未失败**；该 knowledge 行与窗口口径无关（分子按 `created_at` 计，不按来源行时间）。
  - `intel_items` 近 14 日：12-09 archived 20、12-10 archived 8 + confirmed 1、12-15 draft 2、12-16 draft 3、12-17 draft 2，**之后 0 新增**；7 日内 5 条全 draft、0 confirmed → 情报供给近零且无 confirm。
  - `knowledge_intake`（7 日 47 次 ok）、`intel_gate`、`kl_trigger_t1..t4`、`kl_pipeline_heartbeat` 均定期 ok（meta 为空）→ 不是调度器停机，而是**上游供给枯竭**。
- 分母口径差分解（同一 since）：
  - `ingested_at >= since` 但 `published_at IS NULL 或 < since` = 141；`published_at >= since` 但 `ingested_at < since` = 5；
  - 质量门差：`ingested>=since & quality>=60 & published<since` = 86；`published>=since & quality>=60 & ingested<since` = 1；窗口内 `published_at IS NULL` = 0；
  - 即口径切换使分母 1080 → 708，但分子为 1，两者比值都 ≪ 1%，**门槛失败的主导因是分子供给，不是口径**；口径统一的意义是消除「同一 K1 两个值」的验收歧义。
- 实现（D-04=①+③）：`backend/services/kernel_kpi_service.py::k1_conversion` 主分母切 `published_at` + `COALESCE(quality_score,0)>=60`；新增 `intel_rows_published`（= `denominator`）与 `intel_rows_ingested`（旧 `ingested_at` 对照）；`value/numerator/denominator/trace_rate/traced/intel_rows/source` 保留向后兼容；`trace_rate` 计算路径未变（只依赖 knowledge 侧与 `v1_materials`）。
- 测试（`backend/tests/test_kernel_kpi.py`）：新增 `test_k1_denominator_is_published_at_with_quality_gate`（published/ingested 分属窗口两侧 + quality 30/60 边界：主分母=2、旧口径=3，回退 `ingested_at` 必失败；trace_rate 不受口径影响）与 `test_k1_zero_published_denominator_returns_none`（主分母 0 → `value=None` 不除零，`intel_rows_ingested=1` 可区分）；既有 `test_k1_conversion_and_traceability` 独立 SQL 同步为 D-04 口径。
- **已知残留（不静默）**：`scripts/drill_v3.py::conversion_rate_7d` 仍用 `ingested_at`（无 quality 过滤），与 kernel 主口径分叉——不在 P0-6 Files 范围；登记为 P2-3 文档/守卫同步项（或在 drill 内标注为旧口径基线），下次触碰 `drill_v3.py` 时统一。

### 6.3 与代码修复的联动（口径变化）

| Task | 代码修复 | PRD draft.5 对应变化 |
|---|---|---|
| P0-1 | `GenerateActionRequest.submitted_by` 默认 `"user"`（不新增端点） | FR-5 端点纪律登记「不增端点」 |
| P0-2 | `require_paid_domain`（`advice_service.adopt` / `approval_flow_service.advance`） | FR-16 全入口清单 + 402 用例 |
| P0-3 | 删 `agents_api.py`，旧 `/api/agents/*` → 410；routers 86→85 / core 76→75 | FR-5 退役端点登记；§1.1 数字（85/75） |
| P0-6 | `k1_conversion` 分母切 `published_at` + quality≥60，保留 `intel_rows_ingested` | §7 K1 行公式/当前值/归因 + §1.2 实测 |
| P1-3（待做） | 审批响应形状契约（不新增端点） | FR-5「跳」定义 + 真实响应契约测试（已写入） |
| P1-6（待做） | MCP 默认 gate 可解析数按 D-05 落 21/21 或 16/21+豁免 | FR-18 验收按 D-05 双分支（已写入） |

### 6.4 未决事项与复验日期

| 事项 | 状态 | 复验日期/方式 |
|---|---|---|
| FR-4 观察窗原 t0=12-13 不可达 | 待 P0-7（owner）记录 `t0_new` 并重开 14×24h 窗 | D3（2026-12-25）记录；B6 满窗复核（`t0_new+14d`） |
| FR-7 / FR-13 观察窗 | 同 D-07 重开窗记 `t0_new` | D3 记录；B6 复核 |
| FR-2 供应 | 2026-12-22 审计无 provider ≥80%（agnes 39.12% / pi 57.99%；sensenova/qiniu 无样本 `not_evaluated`） | D3 跑 `llm_provider_baseline.py --status` 固定窗口口径；B1 复测 |
| FR-17 干净机走查 | 无法判定 + 豁免登记（D-07） | P2-5 |
| `scripts/drill_v3.py::conversion_rate_7d` 口径分叉 | 登记未改（不在 P0-6 Files） | P2-3 或下次触碰 drill_v3 时统一 |
| P1-3 / P1-6 联动项 | 计划 D4 / D5 执行 | D4 / D5 |

> **Day2 复核状态**：实现侧不自评 PASS；独立只读 reviewer（`reviews/B-v0110-P0.md`）属 P0-8 / D3，待派。
## 7. 执行事实（Day4+ · P1/P2 实现对齐，2026-12-23 晚至 2026-12-24 凌晨）

### 7.1 PRD draft.6 对齐清单

- `docs/v0.11.0/V0.11.0_PRD.md` 升 **draft.6**：追加 P1/P2 实现对齐修订行；§1.1 core_routers 由 75 更新为 **79**（P1-6 MCP 4 个 router 升为 core 后 `generate_meta --fix` 反推）；工作树文件数改为“以 `git status --short` 为准”（避免快照数字再次漂移）。
- 与实现对应的条款：
  - FR-18 / D-05 = ①：`mcp` gate 默认 `true`；`mcp`/`mcp_adapters`/`mcp_agent_tools`/`mcp_phase5_tools` 4 个 router 升为无条件 core；默认 OpenAPI 下 21 个 `MCP_TOOL_OPERATION_IDS` 全部可解析（`test_mcp_default_exposure.py`）。
  - FR-11 / F-04：ai_hub pi fallback（generate/chat）经 `backend/services/ai_hub/outbound.py` 统一 `outbound.prepare`（GW-2/GW-3），回显 `rehydrate`，并默认 `--no-tools`（`pi_transport.run_pi_print(..., no_tools=True)`）。
  - FR-10 / F-05：`outbound.prepare` 对 `tool_calls[].function.arguments` 做同一脱敏/凭据 RED；`resolve_level` 接入 `tlp_preference`（凭据强制 RED，profile 与显式取更严；`profile_tlp_preference` 只取 `status=active` 的最新画像，归档画像不参与）。
  - FR-5 / F-06：前端 `advice.ts` 将真实后端 `{version, step, ok, artifact, detail, flow:{steps}}` 解包为平铺 `FlowState`；`ApprovalStepper` 兼容 `res.flow ?? res`；新增 `advice.flow.contract.test.ts` 以真实嵌套响应 fixture 断言六步不丢失。
  - FR-9：新增 `docs/audit/FR9_CRITICAL_TRIAGE_2026-12-22.md`（不写活库；107 条未 ack critical 中 105 条 `api.error_rate_pct` + 2 条 `api.p95_latency_ms` 登记为 E1 巡检噪声，安全 `executor.boundary_violation` 已 ack；PRD FR-9 区分存量处置与新增观察窗）。
  - FR-16 / P0-2 补充复核记录：P0 reviewer 14 条断言 13 成立、1 条不成立（draft.5 §1.1 文件数 46 与 collected 5,350 过时，本批已改“以 `git status` 为准”，实际测试数以当次 pytest 汇总为准）。

### 7.2 代码与守卫新增（本批 P1/P2）

| 项 | 落点 | 测试 |
|---|---|---|
| pi 出站统一入口 | `backend/services/ai_hub/outbound.py`、`gateway.py::_call_pi_print`、`pi_transport.py` | `test_ai_hub_pi_fallback_outbound.py`（6）+ `test_pi_transport.py` 更新 |
| tool_calls 脱敏 | `backend/agent_engine/outbound.py::prepare` | `test_outbound_contract.py`（3） |
| TLP profile 偏好 | `backend/agent_engine/tlp_profile.py` + `outbound.resolve_level/prepare` + `agent_engine_gateway_api.py` | `test_tlp_profile_preference.py`（10） |
| Agent Engine env allowlist | `backend/agent_engine/supervisor.py::_env` | `test_agent_engine_env_allowlist.py` + 全量 engine 套件 |
| MCP 21/21 默认面 | `feature_gates.toml` mcp=true；4 MCP router 升 core（`_registry_flags.py` + `core/routers.py`） | `test_mcp_default_exposure.py`（2） |
| 零消费 13 端点隐藏 | `kl_pipeline_api.py`(9)/`reports.py`(2)/`secnews_dashboard_api.py`(2) `include_in_schema=False` + deprecated；登记 `docs/audit/zero_consumption_disposition_2026-12-22.md` | `test_zero_consumption_guard.py`（4） |
| route smoke 扩面 | `backend/tests/test_route_smoke.py::_all_smoke_ops` 覆盖 395/全量（排除名单 14 ops：SSE/主动出网/agent-engine 受管进程/两个 LLM 推荐） | 同文件 9 用例全绿 |

### 7.3 未决/环境限制（诚实登记）

- 全量 pytest 不在本批短窗内复跑（前次 2026-12-22 审计：5,327 passed / 18 env-fail `sandbox-exec` / 5 skipped；本批仅跑定向 291 passed + 前端定向 5 passed）。
- FR-17 干净机走查、FR-12 非 intel 真实样本、P0-7 生产 run/attention/adoption：owner 专属动作，保持「无法判定」。

### 7.4 B-v0110-P1 复核回改（r2）

- **R2-1（已成立）**：`outbound.prepare` 对象型/嵌套列表 `tool_calls[].function.arguments` 递归脱敏（`_tokenize_json_value`），凭据强制 RED；非常规类型（tuple/set/None 等）fail-closed 拒发（source=`unsupported_tool_arguments`）；`test_outbound_contract.py` 6 用例。
- **R2-3（已成立）**：新增 `backend/tests/test_approval_flow_contract.py` 真实 TestClient 临时库 POST flow/advance，断言顶层无 steps、flow.steps 6 步、前二 done；前端 API 解包 + Stepper 5 passed。跨端一次 UI 点击经实际 fetch 未做整链集成（双端分别验证，如实登记）。
- **R2-5a（已成立）**：`supervisor._env` 默认不再回填后端 admin token（仅 `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` 显式 opt-in）；`test_agent_engine_env_allowlist.py` 断言默认无 `HOTSPOT_API_TOKEN`。
- 独立复核报告：`reviews/B-v0110-P1.md`（初版）与 `reviews/B-v0110-P1-r2.md`（回改复验）；R2 结论仅覆盖回改正例，不代替全量发布签核。
- 残留边界：MCP `extensions.mcp=false` 仅关 server 本体（`config.feature_mcp`），core 路由 21/21 仍可解析；route smoke 枚举 395 / 实际发出 380（1 个 deep-read 业务 skip + 14 排除 ops）；`AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` 运行语义未真跑引擎验证，需部署文档明示。
