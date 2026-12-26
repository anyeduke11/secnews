# Hotspot 全仓深度审计报告（2026-12-22）

> **审计对象**：代码仓库 + 最新产品文档（`docs/v0.11.0/V0.11.0_PRD.md` draft.4，2026-12-19；权威定位文档 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`）
> **代码基线**：`6cdaf612`（`origin/main` 齐平）；工作树在审计开始时已有 1 个未提交文档改动：`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`（非本次审计产生）
> **审计方式**：只读源码/配置/测试/活库 + 真实 uvicorn 临时副本 HTTP 实测；未修改业务代码、未写活库
> **核心证据**：
> - 全接口 E2E：`docs/audit/api_e2e_results_2026-12-22.json`（398/398 operation 实测）
> - 横切控制 E2E：`docs/audit/controls_e2e_results_2026-12-22.json`
> - 机制消融：`docs/audit/ablation_v0110_results_2026-12-22.json`
> - 门控消融：`docs/audit/gate_ablation_2026-12-22.json`
> - 边界/接口消融：`docs/audit/boundary_ablation_2026-12-22.json`
> - 接口消费审计：`docs/audit/zero_consumption_2026-12-22.json`
> - 独立断言复核：`reviews/A-2026-12-22-断言复核.md`（见 §8）
> **范围说明**：本报告是审计报告，不是实现交付；`README` 未做索引改动。全量 pytest 的 18 个失败均为本机 `sandbox-exec` 环境限制（见 §1.5），不是代码回归。

---

## 0. 摘要（先看结论）

1. **最新 PRD 方向成立，但作为可执行验收契约不成立。** 三内核（K1 知识转化、K2 有回执行动、K3 学习回路）仍然正确；draft.3/draft.4 的 D18 补丁与 D17/FR-2/O4/FR-4 旧口径并存，口径未收口，容易把“无基线通道”误套“基线后”口径。PRD 头部与 §1 仍停留在 12-10/12-19 快照（写“routers 82 / 迁移 154 / v0.9/v0.10 未打 tag”），与当前 `86/169`、已存在 `v0.9.0/v0.10.0` tag 冲突。
2. **代码机制面很宽，但承重链的运行事实仍接近零。** 活库当前：`org_profiles=4`，但 `advice_drafts` 仍 12 条（最新 2026-12-03）、近 7 日新增 0、advice tick 的 `generated=0`；`v1_runs` 9 条全是演练，生产口径 **0**；`attention_events=0`；真实 adoption **0**（唯一 1 条为 `demo_user`）；K1 近 7 日按 PRD 的 `published_at` 严格滚动口径为 **1/766 = 0.13%**，按当前 `kernel_kpi_service` 的 `ingested_at` 口径为 **1/1083 = 0.09%**（粗日期边界 1/925=0.108% 仅作参照），均低于 ≥1%。这与 PRD 摘要“K1 已达标 7.53%”不一致。
3. **全量 E2E 找到 1 个真实 P0 功能缺陷。** 398 个 operation 全部被实际 HTTP 调用：319 个 2xx、69 个 4xx、9 个 5xx、1 个 timeout。9 个 5xx 中 8 个是隔离环境的预期 fail-closed/无 LLM，真正缺陷是 **`POST /api/v1/actions/generate` 在合法请求体下稳定 500**：请求模型没有 `submitted_by`，处理函数却读取 `req.submitted_by`；前端真实调用还会发送这个字段。该端点没有任何后端 API 测试。
4. **安全边界有可复现的绕过。** 过期许可下 `POST /api/v1/cases` 正确返回 402，但 `POST /api/v1/advice/{id}/adopt` 与 `POST /api/v1/advice/{id}/flow/advance`（`step=adopt`）仍返回 200 并创建 Case——许可墙只锁前缀，未锁会内部创建 Case 的 advice 入口。另有旧 `/api/agents/run` 在 `agent_engine` gate 关、token 缺失时仍可 spawn pi；ai_hub 的 pi fallback 不经过出站脱敏/TLP，且不带 `--no-tools`。
5. **测试门禁没有抓住上述缺陷。** 后端全量 5,350 个用例中 5,327 passed / 5 skipped / 18 个环境性失败；前端 945 passed、tsc 0。`test_route_smoke.py` 只覆盖 **161 个无参 GET**（40.5% operation），`actions/generate` 这种参数化写端点不在机械 5xx 门禁内。

**发布判定（按 PRD §9 当前口径）**：**不通过**。B6 尚未收口，`v0.11.0` tag 未打；P0 FR 中仍有多个不成立；系统就绪门 O1/O2/O4/O7 不满足。详见 §1.3。

---

## 1. 最新 PRD、开发状态与运行事实

### 1.1 审计基线

| 项 | 实测 | 证据 |
|---|---|---|
| HEAD | `6cdaf612`，`origin/main` 齐平（0 ahead / 0 behind） | `git rev-parse --short HEAD`、`git rev-list --left-right --count origin/main...HEAD` |
| 审计开始时工作树 | 1 个已存在的未提交文档改动；本次新增审计脚本/JSON 为 untracked | `git status --short` |
| Tag | `v0.10.0`、`v0.9.0` 已存在；`v0.11.0` 未打 | `git tag --sort=-creatordate` |
| 版本 SSOT | `backend/version.py:190` = `0.8.12`；前端 `frontend/package.json:4` 同 | 文件读取 |
| 架构门禁 | `generate_meta --check` OK：58 jobs / 19 collectors / 86 routers / 158 services / 76 core_routers / 169 migrations / 21 mcp_tools | 实测 |
| 后端全量 | 5,327 passed / 18 failed / 5 skipped；18 个失败全部 `sandbox-exec: sandbox_apply: Operation not permitted`（本机 macOS 27.3.1 不允许嵌套 sandbox） | `/tmp/hotspot_pytest_20261222.log`；`sandbox-exec -p '(version 1)(allow default)' /bin/echo hi` → rc=71 |
| 前端 | `tsc --noEmit` rc=0；131 files / 945 passed | `/tmp/hotspot_tsc_20261222.log`、`/tmp/hotspot_vitest_20261222.log` |

> 说明：18 个失败用例全部集中在 `test_engine_sandbox.py`、`test_execution_runner.py`、`test_execution_sandbox.py`、`test_v2_run_receipts.py`；直接测 `/usr/bin/sandbox-exec` 同样 rc=71。它们是环境限制，不是本轮代码回归；但也说明**在无法运行 sandbox-exec 的机器上，执行体安全测试不可验证**，不能笼统写“全部通过”。

### 1.2 PRD 设计：正确的部分与硬伤

**正确部分**：三内核定义清楚（K1/K2/K3）；18 个 FR 有编号、优先级、依赖、可数验收；D9-D18 决策台账、Non-goals、只读复跑附录齐全；把“观察窗”与“系统就绪门”分层，方向正确。相比旧版，已经能支撑逐条验收。

**硬伤（高置信，均有原文/代码对照）**：

| # | 位置 | 冲突/问题 | 后果 |
|---|---|---|---|
| P1 | `V0.11.0_PRD.md:92,141-143,356-357` | D17 仍写“AI 降级模式产品化/全站横幅/注册豁免”，D18 又写“不注册降级”；O4/FR-2 仍保留“或降级模式显式注册+owner 豁免” | 同一个 FR-2 既可判“三云主链”，又可判“降级注册”，无法仲裁 |
| P2 | `:159` vs `:303` vs `:317` | FR-4 的 P0 验收写“14 天内 ≥10 天人工研判”，B2 自造“研判动作 ≥5 天”中间闸，§9 又把“循环日 ≥10”放进**不阻断**的采用观察层 | 同一指标三种门槛；B2 退出与 P0 验收互斥 |
| P3 | `:141-143` | FR-2 原文“7 日成功率 ≥80%”，D18 补注“7 日成功率口径 = 基线后调用”；`llm_provider_baseline` 只有 agnes/sensenova/qiniu，**pi 无 baseline** | 当前 agnes 7 日 39.12%、pi 7 日约 57.9%，无一 ≥80%；pi 的 `baseline_at=null`，官方 per-provider 口径仍按完整 7 日算，不达标。只有手动把 12-19 基线套给 pi 才会得到 726/732=99.2%（非官方口径，不能据此判通过） |
| P4 | `:5,33` | 头部基线写 `9b4cdfff`，实际 HEAD `6cdaf612`；§1.1 写“v0.9.0/v0.10.0 未打 tag”，但头部/实测两 tag 均已存在 | 读者无法判断文档是现状还是快照 |
| P5 | `:33`（§1.1） | 写 routers 82 / jobs 57 / services 152 / migrations 154 / 测试 5089；实际 86/58/158/169/5350（5327 passed + 18 环境失败 + 5 skipped） | 基线数字全面过时，且 `generate_meta --check` 不覆盖这些 prose 槽位 |
| P6 | `:173`、`PLAN:33-34` | PRD 说 `drill 25/25`，PLAN 指向 `scripts/drill_v0811_t3.py`（其口径是 4/4+6/6 的拆解，不是 25 项）；`v090` 的 25/25 本体是 `scripts/drill_v090_v2.py` | 验收脚本/口径不一致，无法执行 |
| P7 | `:143` | “基线后尚无调用（total=0）按无样本放行”与“≥80% 才算达成”并列，没有说明“放行 ≠ 达成”的裁决权 | 容易把“不阻断路由”误读为“FR-2 通过” |
| P8 | `:235`、FR-15 | 写“复用 desktop/main.js setup 窗口模式扩展”，但 PROGRESS 自述 desktop 零改动，实际向导是纯前端 localStorage 覆盖层 | 需求与实现方式不一致 |
| P9 | `:279`、`kernel_kpi_service.py:41-56` | PRD §7 写 K1 分母用 `hotspots.published_at`；当前 KPI 实现用 `hotspots.ingested_at` | 同一 K1 可算出 0.13% 与 0.09% 两个值；不统一就无法验收 |

**第一性原理判断**：这份 PRD 的问题不是“方向错”，而是**把多次 owner 裁决直接叠加在同一份验收文本上，没有做一次“当前生效条款”的收口**。应先冻结一张“每个指标唯一公式、唯一数据源、唯一窗口、唯一通过条件”的验收表，再谈 B6 发布。

### 1.3 FR-1~FR-18 当前对照（本次审计口径）

> 判定规则：以 PRD §5 的可数验收为准；“代码有 + 测试绿”不等于“运行事实成立”。旧 spec 验收（12-13，8✅/6❌/4⏳）已过期，且未发现下述新增缺陷。

| FR | 判定 | 关键证据（实测/源码） |
|---|---|---|
| FR-1 | **不成立** | `origin==HEAD` ✅、两 tag ✅、P95 基线文件已补 ✅；但审计开始时工作树有 1 个未提交文档改动，clean 验收不满足；PRD 自身 HEAD/§1 数字仍漂移 |
| FR-2 | **不成立（口径冲突）** | `llm_provider_baseline.py --status`：agnes 501 次/失败 305/39.12%，pi 约 1253/527/57.94%，sensenova/qiniu 各 1/1，无通道 ≥80%；pi 的 `baseline_at=null`，官方按完整 7 日计算；手动套用 12-19 基线才会得 726/732=99.2%（仅 12-22 的 2.3h 突发，非官方口径）；settings 无 `llm_degraded_mode` |
| FR-3 | **不成立** | `org_profiles=4` ✅；`advice_drafts` 12 条、max 2026-12-03、近 7 日新增 0；近 7 日 advice tick 的 `generated=0`；`no_relevant_profile` 近 7 日无样本（分母为空） |
| FR-4 | **不成立** | draft 积压 7/548=1.28% ✅；但 `intel_items.status_source` 人工=0、`audit_log` 无 flow 人工动作；14 天窗约 12-13 起算，至 12-27 只剩 5 天，数学上已不可能凑满 10 天 |
| FR-5 | **不成立** | 后端 `POST /flow/advance` 返回 `{..., flow:{steps}}`（`approval_flow_api.py:71`），前端 `AdvanceFlowResponse extends FlowState` 假设顶层 `steps`（`advice.ts:229-246`），组件 `setFlow(res)`（`ApprovalStepper.tsx:60-61`）→ 点第一步后步骤数组消失；组件测试用扁平 mock（`ApprovalStepper.test.tsx:48`）掩盖；另端点净增 2 退役 1，违反“净减”纪律 |
| FR-6 | **不成立** | 生产口径 `v1_runs=0`（9 条全 `drill-*`/`v2-live-*`）；receipt 5 / artifact 8 全是演练样本；budget 机制与 tick meta 机制在，但无生产 run 可验收 |
| FR-7 | **无法判定** | 真实 adoption=0（唯一 1 条 `demo_user`，已标注）；14 天窗未闭；`knowledge_reuse`/boost 机制测试在 |
| FR-8 | **成立** | `tools_registry.endpoint_ids()`=11（≥8），GET-only/静态路径拒写守卫通过；`test_fr8_read_surface.py` 绿 |
| FR-9 | **不成立** | 3 个写回操作默认关、越界拒 ✅；但 `observability_alerts` critical 未 ack=102（total 171），12-13 后新增 critical 99/99 未 ack；存量未清零/未逐条标注 |
| FR-10 | **不成立** | `tlp_preference` 只在 org_profile 读写，`outbound.resolve_level` 只认显式请求/凭据自动 RED，不读 profile 字段；`gateway-audit.jsonl` 非默认 TLP 只有 12-13 测试窗口的 5 RED + 3 GREEN，12-13 后 1,809 条全 AMBER；RED 拒发本身有效 |
| FR-11 | **不成立** | `llm_pi_service` 的等效出站/`--no-tools`/豁免清单成立；但 ai_hub 的 pi fallback 未经过 `outbound.prepare`、无 `--no-tools`，且不在 `BYPASS_EXEMPTION`；运行层“100% 过 GW-2/GW-3 或豁免可查”被破坏 |
| FR-12 | **不成立**（P2 延后） | `data/agent-engine/session-keys.json` 502 键全 `intel` 前缀，无非 intel 真实产出；矩阵文档与机制测试在 |
| FR-13 | **不成立** | `attention_events=0`；面板/组件/K3 机制在，但 14 天增长验收无数据 |
| FR-14 | **成立（带尾账）** | `kl_dead_letters` 319/319 resolved；`ai_scores` 仍有 10 条孤儿；其余守卫与 down 迁移面未见阻断 |
| FR-15 | **成立（组件/API 面）** | OnboardingWizard/model 测试在，E2E 场景 1 曾过；真机 DMG 走查未做（并入 FR-17） |
| FR-16 | **不成立** | 三态测试/P95/回拨守卫通过；但过期态下 advice adopt / flow advance step=adopt 仍 200 并创建 Case（见 §2.3），付费面并非 100% 锁定；活库 `license.v1` 仍 trial、未激活 |
| FR-17 | **无法判定** | `reviews/V0.11.0-FR17-EXEMPTION.md` §3 检查表未执行；干净机 3 步装机/health/runbook 过审无执行记录 |
| FR-18 | **不成立** | 默认 gates 下 MCP 21 个 tool 只有 **16/21** 可解析（缺 `get_personal_profile`、`add_favorite`、`kl_enqueue/status/retry`），`feature_gates.toml:6` mcp=false；定价素材/N1 未过审 |

**汇总（本次口径）**：成立 3（FR-8/14/15）· 不成立 13（FR-1/2/3/4/5/6/9/10/11/12/13/16/18）· 无法判定 2（FR-7/17）。  
与 12-13 旧验收的 8✅/6❌/4⏳ 相比，**FR-5、FR-10、FR-11、FR-16 被本轮 E2E/边界复核翻为不成立**；FR-1 的 P95 缺口已补，但 clean 与文档漂移仍未闭合。

### 1.4 批次与交付状态

| 批次 | 状态 | 本轮判断 |
|---|---|---|
| B0 交付链止血 | 代码/CI 曾收口 | `origin==HEAD`、两 tag、P95 文件存在；工作树非 clean、PRD 基线过时 |
| B1 供给解锁 | 代码面收口 | 机制在，但 FR-2/FR-3 运行事实不达标；K1 近 7 日 0.13%（published_at 口径） |
| B2 行链贯通 | 代码面收口 | 生产 run=0；FR-5 审批一屏有真实契约 bug；FR-6 未达成 |
| B3 复用+首印象 | 代码面收口 | 真实 adoption=0；FR-8 成立；FR-15 组件面成立 |
| B4 商业载体 | 代码面收口 | 许可三态测试过，但存在过期绕过；FR-17 未走查 |
| B5 收敛与可见 | 代码面收口（带尾账） | FR-10/11/12/13/18 仍有运行/边界缺口 |
| B6 发布收口 | **进行中** | 无 `v0.11.0` tag；spec 验收不通过；观察窗未满/不可达项存在 |

### 1.5 当前活库运行事实（2026-12-22 只读）

| 指标 | 实测 | 对比/含义 |
|---|---|---|
| `org_profiles` | 4 | 达到 ≥3；但不代表建议供给恢复 |
| `advice_drafts` | 12 条，max `2026-12-03T10:45:24Z` | 近 7 日新增 0；FR-3 失败 |
| `advice_auto_tick` 近 7 日 `generated` | 0 | 连续多轮 candidates=0；FR-3 失败 |
| `attention_events` | 0 | FR-13 失败；K3 无行为信号 |
| `v1_runs` 总数 / 生产口径 | 9 / **0** | 9 条全 `drill-*`/`v2-live-*`；K2 失败 |
| `v1_run_receipts` / `v1_artifacts` | 5 / 8 | 全是演练样本，不构成生产回执 |
| `v1_knowledge` 总数 / 有 `source_intel_id` | 110 / 108 | 溯源率 98.18%，未达 100% |
| 近 7 日 `v1_knowledge` 新增 / `hotspots` 新增 | **1 / 766**（published_at 严格滚动）或 **1 / 1083**（当前 `kernel_kpi_service` 的 ingested_at） | K1=0.13% / 0.09%，均低于 ≥1%；粗日期边界 1/925=0.108% 仅作参照；PRD §7 写 `published_at`，实现用 `ingested_at`，口径不一致；PRD 摘要“7.53%”是 12-02~12-08 旧快照 |
| `v1_knowledge_adoptions` | 1，`demo_user` | 真实 adoption 0；FR-7 无法判定 |
| `observability_alerts` critical 未 ack / 总数 | 102 / 171 | FR-9 失败；告警持续增长 |
| LLM 7 日（official `--status`） | agnes 39.12%、pi 约 57.9%、其余 0% | 无 ≥80%；pi baseline_at=null，官方按完整 7 日计算；手动套 12-19 基线才得 99.2%（仅 12-22 2.3h 突发，非官方口径） |
| 后端测试 | 5,327 passed / 18 failed / 5 skipped | 18 个全部 sandbox-exec 环境失败；总收集数 5,350 与基线一致 |
| 前端测试 | 131 files / 945 passed；tsc 0 | 代码质量门通过；不覆盖真实后端响应形状 |

> 复跑命令（只读）见 §7 附录。活库为 `backend/hotspot.db`；测试/实验全部使用 `sqlite3.backup` 临时副本。

---

## 2. F1 批判性审查：现象、根因、影响、证据

### 2.1 高优先级发现

| # | 严重度 | 现象 | 根因 | 影响 | 证据 |
|---|---|---|---|---|---|
| F-01 | **P0** | `POST /api/v1/actions/generate` 合法请求体必 500 | `GenerateActionRequest` 无 `submitted_by` 字段，处理函数却读 `req.submitted_by`；前端发送该字段 | 案件详情“生成行动”按钮必失败；FR-5 行动链用户路径断裂 | `backend/api/action_ops_api.py:32-41,60`；`frontend/.../useCaseDetailMutations.ts:154-162`；E2E 500（§2.2） |
| F-02 | **P0** | 过期许可仍可通过 advice 创建 Case/推进 flow | `_LOCKED_PREFIXES` 未含 `/api/v1/advice`；adopt 与 flow step=adopt 内部调 CaseService | FR-16“过期后付费功能 100% 锁定”不成立；付费墙可被免费入口绕过 | `backend/license/gate.py:31-43`；`advice_api.py:120-127`；`advice_service.py:695-731`；controls E2E 200（§2.3） |
| F-03 | **P0/P1** | `agent_engine` gate 关、token 缺失时旧 `/api/agents/run` 仍 spawn pi | `agents_api` 无条件注册；`agent_bridge.run_agent_task` 直接 `subprocess.run(runner.command...)`，无 gate/token/tools/sandbox | 违反“Pi 引擎 fail-closed”红线；绕过唯一受管执行面；可读环境并执行外部 CLI | `_registry_extensions.py:22-25`；`agent_bridge.py:178-192`；`config/agents.yaml:21-54`；消融 §3.4 |
| F-04 | **P1** | ai_hub pi fallback 绕过出站脱敏/TLP，且未 `--no-tools` | `gateway._call_provider_chat` pi 分支直接 `run_pi_print`；`pi_transport` argv 无 `--no-tools`；未调用 `outbound.prepare` | D18 后 pi 是活跃 fallback；云端失败时原 prompt 可带凭据/敏感内容出站；工具面未按 fail-closed 关闭 | `config/llm.yaml:13-17`；`gateway.py:1033-1041,1147-1163`；`pi_transport.py:60-66`；对照 `llm_pi_service.py:169` |
| F-05 | **P1** | 出站脱敏只扫 `content`，不扫 `tool_calls` 参数 | `outbound.prepare` 循环只 `_tokenize_content(msg.get("content"))` | 工具调用参数中的邮箱/私网 IP/Bearer 可原样外发，auto-RED 不触发 | `outbound.py:252-255`；实测 `prepare` 返回 `tlp=AMBER,kinds=(),redactions=0`（§3.4） |
| F-06 | **P1** | 审批一屏点第一步后六步消失 | 后端响应 `{...,flow:{steps}}`；前端 `AdvanceFlowResponse extends FlowState` 假设顶层 `steps`，`setFlow(res)` | 用户走一步即丢状态，无法完成“一屏 ≤2 跳”；组件测试 mock 扁平响应掩盖 | `approval_flow_api.py:71`；`frontend/src/api/advice.ts:229-246`；`ApprovalStepper.tsx:60-61`；`ApprovalStepper.test.tsx:48` |
| F-07 | **P1** | FR-2 口径未收口，存在误判空间 | 7 日门槛 vs D18 基线后口径；pi 的 `baseline_at=null`，官方仍按完整 7 日算（不达标）；手动套基线才会得 99.2% | 可能把“无样本放行”误当“已达标”，或手动套基线误判通过 | `PRD:141-143,302`；`llm_provider_status_2026-12-22.json` |
| F-08 | **P1** | K1/K2/K3 实际未达标，PRD 摘要仍称 K1 已达标 | 文档沿用 12-08 快照；运行数据未回写 | 发布叙事与活库相反；资源继续投向装饰面而非闭环 | §1.5；PRD:20-25 |
| F-09 | **P1** | TLP profile 分级未实接 | `tlp_preference` 只在 profile CRUD 出现，outbound 不读 | FR-10“分级来源实接”不成立；生产非默认 TLP 仅测试流量 | grep `tlp_preference` 只命中 profile/repo；`outbound.py:216-231`；gateway audit 统计 |
| F-10 | **P1** | Agent Engine 子进程继承全部环境与后端全权 token | `_env = dict(os.environ)`；注入 `HOTSPOT_API_TOKEN` | 子进程/提示注入可读 provider key 并调用全 API；与最小权限/不落明文密钥叙事冲突 | `supervisor.py:43-69`；实测 `_env` 含 `SENSENOVA_API_KEY` 与 `HOTSPOT_API_TOKEN` |
| F-11 | **P2** | MCP 默认只暴露 16/21 | `feature_gates.toml` mcp=false；`mcp_config` 声称 21；缺 5 个 operation | FR-18 宣称 21 与默认能力不符；定价/配置口径错误 | `feature_gates.toml:6`；`mcp_config.py:84-88`；实测 16/21 |
| F-12 | **P2** | 入口文档数字漂移 | README/PROJECT/PROGRESS 仍写旧数/NAV3/旧 gate；`generate_meta --check` 只校验槽位 | 新人按 README 得到错误架构图；门禁绿灯掩盖漂移 | `README.md:114-115`；`PROJECT.md:34`；`PROGRESS.md:4` |
| F-13 | **P2** | 全路由冒烟只覆盖 161/398 | `_smoke_paths` 只取无参 GET | 参数化写端点 500 不被拦截；本轮 F-01 即漏网 | `test_route_smoke.py:61`；实测 161/398=40.5% |
| F-14 | **P2** | 零消费接口占比高、旧 KL 接口冗余 | 无“消费者/运维标签”注册契约；旧接口未退役 | 维护/测试/权限面膨胀；80/398（strict）无直接消费，修正口径约 66 | `zero_consumption_2026-12-22.json`；§3.3 |
| F-15 | **P2** | `ai_scores` 仍有 10 条孤儿 | FR-14 尾账未清 | 数据卫生未闭环 | 只读 SQL（§7） |

### 2.2 P0-1：`actions/generate` 的必现 500

**代码证据**：

- 请求模型 `GenerateActionRequest` 定义于 `backend/api/action_ops_api.py:32-41`，字段只有 `case_id/judgment_id/title/subject_name/cve_id/scope/evidence_materials`，**没有 `submitted_by`**。
- 处理函数第 60 行：`evidence_materials=req.evidence_materials, submitted_by=req.submitted_by`。Pydantic 默认忽略额外字段，因此 `req` 对象无此属性 → `AttributeError` → 全局 500。
- 前端真实调用 `frontend/src/components/v1/caseDetail/useCaseDetailMutations.ts:154-162` 会发送 `submitted_by: 'user'`；`frontend/src/api/v1.ts:239-248` 的 `GenerateActionBody` 也声明了该字段。
- 该端点无 API 级测试：`backend/tests/` 对 `actions/generate` 无直接调用；`test_run_receipt.py` 只测了同文件的 `finish`。

**最小复现（不调用 LLM）**：

```bash
.venv/bin/python3 -c "from backend.api.action_ops_api import GenerateActionRequest as R; r=R(case_id='c',judgment_id='j',title='t',subject_name='s',cve_id='CVE-2024-0001'); print(hasattr(r,'submitted_by'))"
# False
```

**真实 HTTP E2E**：`docs/audit/controls_e2e_results_2026-12-22.json` 的 `actions_generate_valid_body_500`：合法 schema 请求 → `500 INTERNAL`。全量 E2E 中同样复现（`docs/audit/api_e2e_results_2026-12-22.json` index 310）。

**影响**：不是边角接口，而是案件详情页“生成行动”主按钮；`submitted_by` 是审计字段，修复必须在请求模型补字段并校验，或移除服务调用里的该参数（同时更新前端/审计语义）。**验收**：合法请求不再 500；新增 API 测试；`submitted_by` 的审计来源有定义。

### 2.3 P0-2：过期许可的 advice 绕过

`backend/license/gate.py:31-43` 只锁 `cases/actions/runs/proposals/artifacts/agents/agent-engine/mcp/observability-alerts` 前缀；`/api/v1/advice` 不在列表。但：

- `POST /api/v1/advice/{id}/adopt`（`advice_api.py:120-127`）→ `advice_service.adopt`（`:695-731`）→ `confirm` + `escalate` → `CaseService.create_case`。
- `POST /api/v1/advice/{id}/flow/advance`（`approval_flow_api.py:37-56`）→ `flow.advance`；`_step_adopt` 会创建 Case，后续 step 还能审批/start action/plan（`approval_flow_service.py:281-314,341`）。

**实测（临时副本，`HOTSPOT_LICENSE_ENFORCE=1`，`license.v1` 置为 expired）**：

| 请求 | 结果 |
|---|---|
| `POST /api/v1/cases` | **402** `license_expired`（对照，锁生效） |
| `POST /api/v1/advice/{confirmed_id}/adopt` | **200** `ok:true, phase:"done"`，创建 Case |
| `POST /api/v1/advice/{id}/flow/advance {"step":"adopt"}` | **200**，`step=adopt`，`artifact.type=case`，创建新 Case |

证据：`docs/audit/controls_e2e_results_2026-12-22.json` 的 `expired_advice_adopt_bypass` / `expired_flow_advance_step_adopt_bypass`。独立复核更正：`step=case` 只是对已有 Case 的回执，不创建 Case；若 advice 尚无 Case，直接 `step=case` 返回 409。真正的绕过是 `step=adopt`（以及 `POST /advice/{id}/adopt`），其语义等价于被锁的 `POST /api/v1/cases`。

**验收**：过期态下所有会创建/推进 Case/Action/Run 的入口都必须 402；测试覆盖 `advice/adopt`、`flow/advance` 与 `cases` 的等价性；许可检查应在服务层兜底，而非只靠 URL 前缀。

### 2.4 执行面旁路：旧 agent runner 与 ai_hub pi fallback

**F-03 旧 `/api/agents/run`**：

- `agents_api` 无条件注册（`_registry_extensions.py:22-25`）；`agent_bridge.run_agent_task` 的外部 CLI 分支直接 `subprocess.run(runner.command + [input_text], cwd=cwd, timeout=...)`（`agent_bridge.py:178-192`），不检查 `agent_engine` gate、`AGENT_ENGINE_TOKEN`、`AGENT_ENGINE_TOOLS`、sandbox 或 TLP。
- `config/agents.yaml` 仍有 `pi`/`claude-code`/`codex` 外部命令；`pi` 是 `pi -p --mode json`。
- **消融实测**（临时 DB，gate `agent_engine=false`、`AGENT_ENGINE_TOKEN` 未设，mock `subprocess.run` 以捕获 argv）：`run_agent_task("execute","audit prompt",preferred_agent="pi")` → `ok:true`，argv 为 `['pi','-p','--mode','json','audit prompt']`，未带 sandbox/token，环境继承进程 env。证据见 §3.4。

**F-04 ai_hub pi fallback**：

- `config/llm.yaml:13-17` 把 `pi` 放入 `fallback_order`；`gateway._call_provider_chat` 的 pi 分支（`gateway.py:1147-1163`）直接 `run_pi_print`，**不调用 `outbound.prepare`**；`pi_transport.run_pi_print` 的 argv 是 `pi -p --mode json [--model M]`（`:60-66`），没有 `--no-tools`。
- 对照：`llm_pi_service.call` 会先 `outbound.prepare`，且 argv 带 `--no-tools`（`:152,169`）。也就是说“已登记豁免的旁路”有等效检查，但 **D18 新引入的 ai_hub pi fallback 没有被登记/守卫**。
- 影响：云端失败后落到 pi 的 prompt 可能是含凭据/敏感信息的原文；`outbound.prepare` 的 auto-RED 不会触发；pi 默认工具面也可能被打开。FR-11 的“运行层 100% 过 GW-2/GW-3 或豁免可查”因此不成立。

### 2.5 P1-1：审批一屏前后端契约不一致

后端 `advance_flow` 返回 `{"version": ..., **result, "flow": state}`（`approval_flow_api.py:71`），`result` 只有 `{step, ok, artifact, detail}`；`state` 里的 `steps` 在 `flow` 下。前端：

- `AdvanceFlowResponse extends FlowState`（`frontend/src/api/advice.ts:229-246`）把 `steps` 当顶层字段；
- `ApprovalStepper.tsx:60-61` 直接 `setFlow(res)`；`flow?.steps ?? []` 取不到值；
- `ApprovalStepper.test.tsx:48` 的 mock 是 `{...after, step, ok, ...}`，`after` 为顶层 `steps` 的扁平对象，所以组件测试绿，真实 API 会丢步骤。

**实测响应**：`controls_e2e_results_2026-12-22.json` 的 `expired_flow_advance_bypass` 返回体包含 `"flow":{"steps":[...]}`，顶层无 `steps`。**影响**：一屏审批第一步后六步进度消失，无法继续；FR-5 不成立。**验收**：以真实 HTTP 响应 fixture 重写组件测试，点第一步后仍渲染六步且进度 1/6。

### 2.6 P1-2：TLP/脱敏与 `tool_calls`

- `outbound.prepare` 只处理每条消息的 `content`（`outbound.py:252-255`），不扫描 `tool_calls[].function.arguments`。
- 实测：`prepare([assistant message with tool_calls containing alice@example.com / Bearer sk-test-123], None)` → `tlp=AMBER, source=default, kinds=(), redactions=0`，arguments 原样保留。也就是说即使文本 content 被脱敏，工具参数仍可把敏感信息发到上游。
- 另有 `agent_engine` 子进程 env 继承（F-10）：`_env` 复制 `os.environ`，并注入解析后的 `HOTSPOT_API_TOKEN`（`supervisor.py:43-69`）；实测设置 `SENSENOVA_API_KEY` 后 `_env` 含该值与后端 token。单机本地场景下风险级别可讨论，但与“最小权限/不落明文密钥”的声明不一致，应至少做白名单裁剪和 token 降权。

### 2.7 测试门禁为什么没抓住

1. `test_route_smoke.py:61` 只取 `GET` 且路径无 `{}`；实测 **161/398 = 40.5%**，且 `actions/generate` 是 POST，完全不在门禁。
2. `actions/generate` 只有 service 测试，没有 API 测试；全量 5,350 用例仍绿（除 18 个环境失败）。
3. `ApprovalStepper.test.tsx` mock 了扁平响应，而不是从真实 HTTP 响应生成 fixture；前端 945 passed 不能证明后端契约一致。
4. `test_feature_gates.py` 只覆盖 mcp/secnews/agent_engine 三个 router 扩展，未覆盖 info_filter/interest_engine；gate-only 的 security_graph/semantic_filter/ai_classify/pipeline_ner 无路由级断言。
5. `generate_meta --check` 只校验 `ARCHITECTURE.md` 槽位与 AGENTS 数字，不覆盖 README/PROJECT/PROGRESS 的 prose 数字。
6. 运行事实（K1/K2/K3）不是测试能替代的：全量测试通过 ≠ 生产链路发生。

---

## 3. F2 / F3 / F4：第一性原理、消融实验、剃刀化简

### 3.1 F2 第一性原理：真正承重的是什么

**不可再拆的用户结果**（≤3 条）：

1. **可信供给**：安全从业者每天能拿到可追溯来源、质量可辨的资讯/情报，而不是被采集噪声淹没。
2. **自动转化**：资讯 → 情报 → 可复用知识，必须自动发生且每条知识有来源证据。
3. **有回执的行动 + 学习**：建议能落到 Case/Action/Run/Artifact/Receipt，执行结果回流改变下一轮排序。

**当前现实**：第 1 条有存量（hotspots 13,885 / intel 548），第 2 条近 7 日只剩 1 条新知识（published_at 严格口径 1/766=0.13%；ingested_at 口径 1/1083=0.09%），第 3 条生产 run=0、attention=0、adoption=1 demo。也就是说**三内核中 K2/K3 未闭环，K1 也已跌破门槛**；系统更像“功能面很宽的机制集合”，不是“已经跑起来的证据工作台”。

**承重件（不可删）**：

- 采集/质量/去重 → `hotspots`、来源与质量标记；
- 情报 → `intel_items`（确认/驳回/自动确认留痕）；
- 建议 → Case/Judgment/Action/Run/Artifact/Receipt 一条链与状态机；
- 知识真源 `llm-wiki-2.0` + `v1_knowledge` 投影、证据引用与 adoption；
- `ai_hub` 统一出站边界（egress/TLP/脱敏/审计）；
- 唯一受管 Pi 执行面（gate + token + tools + sandbox + 审计）；
- 许可付费边界（必须完整，不能只锁前缀）；
- 四菜单壳与最小可读 UI。

**装饰/应收缩件（逐项判断）**：

| 部件 | 判断 | 理由 |
|---|---|---|
| 80 个零消费接口（strict） | 部分删除/合并/降级运维 | 其中 14 个实际有消费（模板拼接/MCP/Agent）；9 个 KL legacy 与现役接口同义；7 个旧 agent/security HTTP 仅测试/内部调用；其余 36 个属运维/诊断可保留但应转 CLI/补 RUNBOOK |
| MCP 21-tool 定价素材 | 待验证，先不扩 | 默认只暴露 16/21，owner 未过审；当前不是承重路径 |
| 多角色 Pi（FR-12） | 延后 | 502 个 session key 全 intel，无非 intel 真实产出；先把主链跑通 |
| TLP profile preference | 先接实或删字段 | 字段只写不读，制造“已分级”的错觉 |
| 付费/许可 UI | 保留但先修墙 | 过期锁定可被 advice 绕过；trial 活库未激活；支付通道非本版范围 |
| 历史 `/api/agents/*` | 删除或 410 | 无前端消费，绕过新执行面；保留只会扩大攻击面 |
| 旧 KL legacy 9 端点 | 合并/410 | 零消费且与 `/api/knowledge/*`、`/api/kl/pipeline/stats` 重复 |
| 独立 `observability` 运维 HTTP 面 | 保留但文档化/CLI 化 | 10 个零消费端点有诊断价值；需纳入消费者标签与 RUNBOOK |

**如果从零做，会不同吗？** 会：先做 4 个承重对象（source/intel → advice/case → run/artifact/receipt → adoption/feedback）和一个日循环，把 398 个 operation 压到一条窄主链；所有运维/调试能力走 CLI 或内部 service；接口注册前必须声明 consumer（frontend/agent/mcp/ops/internal）与守卫测试。当前“先铺接口、再补消费”的顺序导致大量表面能力无法证明必要。

### 3.2 F3 机制消融（E1–E9，全部实际执行）

命令：`PYTHONPATH=. .venv/bin/python3 docs/audit/ablation_v0110_runner.py` → 结果 `docs/audit/ablation_v0110_results_2026-12-22.json`。每个实验在临时库/临时文件内运行，比较“机制在”与“去掉机制”的反事实。

| ID | 机制 | 机制在（with） | 去掉后（without） | 判定 |
|---|---|---|---|---|
| E1 | FR-16 过期锁定 + 回拨防御 | expired POST cases=**402**；回拨 2 天 → `expired/clock_rollback` | 无中间件 POST=**200**；无回拨守卫 → `trial` | **必需** |
| E2 | FR-11 llm_pi_service 等效出站 | 凭据命中 RED，`PiUnavailable`（包装 OutboundBlocked），spawn=0，审计 1 行 | 去掉 prepare → spawn=1，`secret_in_argv=true` | **必需**（但仅覆盖该模块，不覆盖 ai_hub pi fallback） |
| E3 | FR-10 自动 RED/GREEN 降级 | 凭据自动 RED 拒发；GREEN+email → `AMBER/declared_green_downgraded` | 旧默认 AMBER 放行（令牌化后发送）；GREEN 原样放行 | **必需**（模拟口径，非真实旧代码分支） |
| E4 | FR-9 写回默认关 + 路径校验 | env 未设 → False；坏 id → WriteOpError；3 ops | 默认开 → True；模板直接拼出 `../../admin/delete` | **必需** |
| E5 | FR-8 GET-only/静态路径 | 11 端点；POST/动态/相对路径均 RegistryError | 去掉校验可登记 POST/动态路径 | **必需** |
| E6 | FR-3 三态 trial | 创建 3 条，低相关标记 [1,1,1] | 无 trial → 0 条（回到全阻断） | **条件性必需** |
| E7 | FR-13 阅读事件回流 | 接线前 0 → 记录后 1 | 不接线 → 0 | **机制必需，当前未激活**（活库 attention=0） |
| E8 | FR-2 降级状态机 | 全断 available=false；注册豁免 active；registered_present | 无注册路径 active=false | **机制必需，运行未启用**（无 `llm_degraded_mode`） |
| E9 | FR-15→FR-3 画像供给 | 活库 profiles=4，预置 2 | 0 profiles → 0 建议 | **条件性必需**（预置包已兜底，onboarding 是补充） |

**科学性评估**：

- E1/E4/E5 是最干净的反事实（直接移除中间件/校验/默认开关，输出可观测翻转）。
- E2 的 with 分支抛 `PiUnavailable` 而不是 `OutboundBlocked`，是 `llm_pi_service` 对外的异常包装；审计行/spawn=0 证明拦截发生在 spawn 前，结论可用。
- E3 的 without 是模拟旧逻辑（`resolve_level` 替换为旧默认），不是当前代码的另一分支；只能证明“旧默认会放行”，不能证明“当前去掉自动 RED 后会怎样”（当前代码若去掉自动 RED，凭据仍会令牌化后发送）。报告把它标为**模拟性较强**。
- E6/E9 是条件性必需；E7/E8 只证明机制存在，**不能证明生产必要**，因为活库数据为 0/未启用。

### 3.3 接口面必要性：消费覆盖 + gate 消融

**消费审计**（`scripts/audit_zero_consumption_endpoints.py --json`，strict）：398 个 operation 中 318 有消费、**80 无直接消费（20.1%）**；按模块：sources 17、observability 10、kl 9、knowledge 9、agent-engine 6、security 6、wiki 3、agents 2、attention 2、quality 2、reports 2、secnews 2，其余各 1。

人工交叉核对修正（模板拼接/MCP/Agent 注册表）后，至少 14 个“零消费”其实是真消费：前端 9 个（sources/custom 5、health/v2、stats、reset、recommend 等）、MCP 3 个（wiki graph/trace/write）、Agent 2 个（intel/detail、run-receipts）。修正口径约 **66 个无调用证据（16.6%）**；其中 36 个是运维/诊断、13 个旧版同义、10 个待证、7 个优先删除候选。**结论：零消费≠应删，但需要消费者/运维标签，否则接口面无法治理。**

**Gate 消融**（`docs/audit/gate_ablation_2026-12-22.py`，裸 `register_routers` 面 397 ops，主 app 加 `/` 共 398）：

| Gate | 默认 → 翻转 | operation 变化 | router/job 归属 |
|---|---|---|---|
| mcp | False → True | **+12** | 4 routers / 0 jobs |
| secnews | True → False | **-19** | 2 routers / 2 jobs |
| info_filter | True → False | **-6** | 1 / 0 |
| interest_engine | True → False | **-7** | 1 / 0 |
| agent_engine | True → False | **-10** | 2 routers / 1 job |
| security_graph | True → False | 0 ops | 0 routers / 3 jobs |
| semantic_filter | True → False | 0 ops | 0 / 0（消费点级 gate） |
| ai_classify | True → False | 0 ops | 0 / 0（消费点级 gate） |
| pipeline_ner | True → False | 0 ops | 0 / 0（消费点级 gate） |

**科学性**：gate 机制确实控制接口面（mcp/secnews/info_filter/interest_engine/agent_engine），但不是所有 gate 都等于“接口开关”；security_graph/semantic_filter/ai_classify/pipeline_ner 控制 job 或代码消费点，不能用路由数判定必要性。**默认 gate 下 MCP 只有 16/21 可解析**（缺 `get_personal_profile`、`add_favorite`、`kl_enqueue/status/retry`），`feature_gates.toml:6` 的 `mcp=false` 与 `mcp_config.py` 宣称的 21 工具不一致。

### 3.4 额外接口/边界消融（本轮新增）

| 实验 | 条件 | 实测 | 判定 |
|---|---|---|---|
| E10 许可墙全入口 | expired；`POST /api/v1/cases` vs advice adopt / flow advance step=adopt | cases=402；advice adopt=200 创建 Case；flow advance step=adopt=200 创建 Case | **边界不完整（漏洞）** |
| E11 旧 agent runner 负向 | `agent_engine=false` + token 未设 + mock subprocess | `/api/agents/run` 仍 spawn `pi -p --mode json`，env 继承 | **绕过 fail-closed** |
| E12 tool_calls 脱敏 | assistant message 的 `tool_calls.function.arguments` 含 email/Bearer | `tlp=AMBER,kinds=(),redactions=0`，arguments 原样 | **脱敏不完整** |
| E13 Agent Engine env | 设置 `SENSENOVA_API_KEY=audit-sentinel-key` | `_env` 含该 key 与 `HOTSPOT_API_TOKEN` | **最小权限未实现** |
| E14 MCP 默认解析 | 默认 gates 的 `app.openapi()` | 21 个 MCP tool 中 5 个 operation 缺失 → 16/21 | **默认能力与声明不符** |

以上 E10–E14 的可复跑脚本/结果：`docs/audit/boundary_ablation_2026-12-22.py`、`docs/audit/boundary_ablation_2026-12-22.json`（E10 的 HTTP 证据同时见 controls_e2e）。

### 3.5 F4 奥卡姆剃刀：复杂度数字与最小方案

**当前复杂度**：

- 86 routers / 398 operations（348 paths）；158 services；58 jobs；169 migrations；9 gates；21 MCP tools（默认 16 可解析）；114 张 SQLite 表（实测 `sqlite_master`）。
- 前端 131 test files / 945 tests；后端 5,350 tests（18 个环境失败）。
- 80/398 接口无直接消费（strict）；修正后约 66。

**最小方案**（与当前差异）：

1. **一条主链**：`hotspots → intel → advice → case → judgment → action → run/artifact/receipt → adoption`，每个对象只有一个写入口与一个读面；其他 CRUD 默认不做。
2. **一个执行面**：只保留受管 Pi 执行面；旧 `/api/agents/*` 删除/410；ai_hub pi fallback 要么并入同一 outbound 管线，要么移除。
3. **一个许可墙**：在服务层按“是否会创建/推进付费对象”判定，而不是 URL 前缀清单；免费浏览/研判保持开放。
4. **一个消费注册表**：每个 operation 必须声明 `frontend|agent|mcp|ops|internal` 消费者；没有标签不注册。
5. **一个验收表**：K1/K2/K3 各一个公式、一个数据源、一个窗口；删除重复/过时 prose 数字。

**逐部件去留**：见 §3.1 表。保留：采集/质量/知识真源/证据链/执行面/许可/四菜单；删除/410：旧 agents、旧 KL legacy 9 个、重复 reports/secnews 2+2；降级为 CLI：observability 10、部分 sources/attention 运维端点；暂缓：FR-12 多角色、MCP 定价素材、支付本体。

---

## 4. F5 SMART 需求分析

| 需求/验收 | S | M | A | R | T | 问题/改写 |
|---|---|---|---|---|---|---|
| FR-2 ≥1 通道 7 日成功率 ≥80% | ✓ | ✗ | ✓ | ✓ | ✗ | “7 日”与 D18“基线后”冲突；pi 无 baseline，不能手动套基线；改为“固定窗口 [起,止]、按 provider、分母 total>0、≥80%；无样本记 not_evaluated，不得记通过” |
| FR-3 tick 连续 7 日 generated>0 | ✓ | ✓ | ✓ | ✓ | ✓ | 但当前 generated=0；需补“candidate=0 是业务空还是供给失败”的区分指标 |
| FR-4 14 天 ≥10 天人工研判 | ✓ | ✓ | ✗ | ✓ | ✗ | 窗口起点未钉死，B2 又设 ≥5 天；统一为“以 B2 首日 t0 起 14×24h，≥10 个自然日有 human 动作；窗口未满不得判通过” |
| FR-5 一屏 ≤2 跳 | ✓ | ✗ | ✓ | ✓ | ✗ | “跳”未定义（点击？页面？）；建议“完成 6 步的 UI 交互 ≤2 次页面跳转 + 真实响应契约测试” |
| FR-6 生产 run 三件套 | ✓ | ✓ | ✓ | ✓ | ✗ | “真实输入/真实用户”无字段级定义；补 `trigger_source`、`idempotency_key`、输入来源、artifact hash/receipt hash 的 SQL 口径 |
| FR-7 14 天 ≥3 真实 adoption | ✓ | ✓ | ✓ | ✓ | ✗ | “真实用户”= `decided_by≠demo_user`；需补 14 天起止；当前 0 且窗口将闭 |
| FR-9 critical ack 率 100% | ✓ | ✓ | ✓ | ✓ | ✓ | 当前 102 未 ack；需区分“历史存量处置”与“新增观察窗”，不要混算 |
| FR-10 TLP 分级来源实接 | ✓ | ✗ | ✓ | ✓ | ✗ | “来源”没有字段级定义；补“profile.tlp_preference → outbound”映射表 + 生产非默认样本数 |
| FR-11 运行层 100% 过 GW-2/GW-3 或豁免 | ✓ | ✓ | ✓ | ✓ | ✓ | 当前 ai_hub pi fallback 未过；需要“每个 provider 分支的静态守卫 + 负向用例” |
| FR-16 过期 100% 锁定 | ✓ | ✓ | ✓ | ✓ | ✓ | 当前 advice 绕过；补“所有会创建/推进付费对象的入口”清单与 402 用例 |
| FR-18 MCP 21 tools surfaced | ✓ | ✗ | ✓ | ✓ | ✗ | “21”与默认 16 冲突；补“默认 gate 下 tools/list 可解析数=21”作为守卫，或改宣称 |
| K1 转化率 ≥1% | ✓ | ✓ | ✓ | ✓ | ✓ | 当前 1/766=0.13%（published_at）/ 1/1083=0.09%（ingested_at）；需解释是“知链停了”还是“窗口漂移”，并统一 PRD 与实现的字段口径 |

**需求空白**：

- 没有“知识转化率下跌”的告警/归因；K1 从 7.53% 跌到 0.13%/0.09% 未被任何门禁捕获。
- 没有“接口消费者/运维标签”的注册契约；没有默认 gate 下 MCP tools 可解析数守卫。
- 没有“过期许可下所有写入口”的服务层不变量；只有前缀表。
- 没有“旧 `/api/agents/*` 退役/隔离”的明确 owner 裁决与验收。
- 没有“前后端响应契约”的 OpenAPI/类型契约测试；组件 mock 与真实响应脱节。
- 没有“生产运行事实”与“代码测试通过”之间的独立发布门（当前 spec 已部分有，但未被自动门禁执行）。

---

## 5. 行动清单（优先级 × 收益/成本）

| 优先级 | 动作 | 收益 | 成本 | 验收标准 | 依赖 |
|---|---|---|---|---|---|
| **P0** | 修 `POST /api/v1/actions/generate`：请求模型补 `submitted_by`（或去掉服务参数）+ 新增 API 测试 | 恢复案件→行动主路径；关闭必现 500 | 低 | 合法请求 2xx；测试覆盖；E2E 不再出现该 500 | 无 |
| **P0** | 修许可绕过：把 advice/adopt、flow/advance step=adopt 纳入服务层许可判定（或扩展锁表并测等价入口） | 恢复 FR-16 付费边界 | 中 | expired 下 adopt/flow step=adopt 均 402 且无新 Case；trial/active 正常 | F-02 |
| **P0** | 处理旧 `/api/agents/*`：删除/410 或纳入同一 gate/token/tools/sandbox | 关闭执行面旁路 | 中 | `agent_engine=false`+无 token 时零 spawn；测试 | F-03 |
| **P0** | 收口 PRD：D17 vs D18、FR-4 三重门槛、FR-2 双口径、drill 脚本/基线数字 | 让验收可仲裁 | 低-中 | PRD 只保留一张唯一口径表；过期数字全部回写；独立复核 | 无 |
| **P0** | 恢复运行事实：查 K1 为何 1/766（或 1/1083）；统一 K1 的 published_at/ingested_at 口径；跑通 ≥1 条生产 run（三件套）；记录 attention/adoption | 让 K1/K2/K3 从“机制”变“发生” | 高 | K1≥1%（7 日）；生产 run≥1 且 receipt/artifact 齐；attention>0；真实 adoption≥1 | F-02、LLM 通道 |
| **P1** | ai_hub pi fallback 接 `outbound.prepare` + `--no-tools`，或移除该 fallback；tool_calls 参数也脱敏 | 关闭 D18 出站旁路与工具面风险 | 中 | 含凭据 tool_calls 触发 RED；argv 含 `--no-tools`；审计有记录 | F-04/F-05 |
| **P1** | 修审批一屏响应契约（后端返回顶层 steps 或前端取 `res.flow`），用真实 HTTP fixture 重测 | 恢复 FR-5 一屏可用 | 低 | 点第一步后六步仍在，进度 1/6；契约测试 | F-06 |
| **P1** | 补 FR-9/FR-10/FR-18：critical ack、profile TLP 映射、默认 MCP 21/21 | 关闭 P1 验收缺口 | 中 | 102→0 或有逐条标注；非默认 TLP 生产样本≥1；默认 gates 21/21 | owner 动作/数据 |
| **P1** | Agent Engine env 最小化：剥离 provider keys，token 降权/短期化 | 降低提示注入后凭据面 | 中 | 子进程 env 不含 provider key；token 仅必要 scope | F-10 |
| **P2** | 扩 route smoke 到全部 398 operations（或至少参数化写端点）；增加真实响应契约测试 | 防止 F-01/F-06 类漏检 | 中 | 覆盖 398/398，5xx 即红；CI 绿 | 无 |
| **P2** | 零消费治理：为 9 个 KL legacy 设 410/删除，补 consumer 注册表；36 个运维端点转 CLI/RUNBOOK | 减少维护/审计面 | 中 | 删除后前端/vitest/MCP/agent 无回归；审计清单更新 | 消费审计 |
| **P2** | 清理文档漂移：README/PROJECT/PROGRESS/PRD §1；把 prose 数字纳入守卫或生成化 | 降低误读 | 低 | `generate_meta --check` + 新 prose 守卫绿 | 无 |

---

## 6. 未证实项与限制

- **未做真机 DMG 安装/干净机走查**：FR-17 仍无法判定；`reviews/V0.11.0-FR17-EXEMPTION.md` §3 检查表未执行。
- **未做真实 LLM 端到端业务生成**：隔离 E2E 将 provider key 置空，`/api/v1/runs/{id}/plan/generate` 的 503 与部分 4xx 是环境/输入生成结果，不代表模型质量；FR-2/FR-7/FR-12/FR-13 的真实运行需 owner 环境复跑。
- **未做 398 个接口的逐接口“删除后全量回归”消融**：本轮做了 9 个机制消融 + 9 个 gate 消融 + 4 个边界消融 + 静态消费审计；逐接口删除的回归成本高，列为后续实验（见 §3.3 建议）。不能把“2xx”当作“业务正确性通过”。
- **未复跑全量 LLM 规则消融**（`rules_ablation_runner.py`）；该实验与本轮接口必要性不是同一对象，未纳入结论。
- **未改业务代码/README**：本报告只新增审计脚本、结果 JSON、报告；`README` 文档索引未新增（本仓库未发现强制审计索引门禁）。

---

## 7. 复跑命令与证据

```bash
# 1) 基线/架构门
git rev-parse --short HEAD
git rev-list --left-right --count origin/main...HEAD
git tag --sort=-creatordate | head -4
.venv/bin/python3 scripts/generate_meta.py --check

# 2) 全量测试（约 15 分钟；18 个失败均为 sandbox-exec 环境限制）
.venv/bin/python3 -m pytest backend/tests/ -q --tb=short
cd frontend && npx tsc --noEmit && npx vitest run

# 3) 全接口 E2E（临时副本；398 operations）
PYTHONPATH=. .venv/bin/python3 docs/audit/api_e2e_sweep_2026-12-22.py \
  --out docs/audit/api_e2e_results_2026-12-22.json --timeout 8
.venv/bin/python3 - <<'PY'
import json
d=json.load(open('docs/audit/api_e2e_results_2026-12-22.json'))
print(d['summary']['openapi_paths'], d['summary']['openapi_operations'])
print(d['summary']['by_status'])
PY

# 4) 横切控制 E2E（鉴权/许可/TLP/actions-generate 500）
PYTHONPATH=. .venv/bin/python3 docs/audit/controls_e2e_2026-12-22.py

# 5) 机制消融 + 门控消融
PYTHONPATH=. .venv/bin/python3 docs/audit/ablation_v0110_runner.py
PYTHONPATH=. .venv/bin/python3 docs/audit/gate_ablation_2026-12-22.py
PYTHONPATH=. .venv/bin/python3 docs/audit/boundary_ablation_2026-12-22.py
PYTHONPATH=. .venv/bin/python3 scripts/audit_zero_consumption_endpoints.py --json

# 6) 活库只读 KPI
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*), MAX(created_at) FROM advice_drafts;"
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM v1_runs WHERE trigger_source IN ('system','user') AND idempotency_key NOT LIKE 'drill-%' AND idempotency_key NOT LIKE 'v2-live-%';"
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM attention_events;"
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*), SUM(decided_by='demo_user') FROM v1_knowledge_adoptions;"
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM observability_alerts WHERE level='critical' AND acked=0;"
.venv/bin/python3 scripts/llm_provider_baseline.py --status
```

**关键实际输出**：

```text
OpenAPI: 348 paths / 398 operations
E2E: 200=313, 201=6, 400=19, 404=10, 409=26, 422=12, 410=2, 500=1, 502=1, 503=7, timeout=1
Actions generate: 500 INTERNAL (valid schema; req.submitted_by AttributeError)
Expired license: POST /api/v1/cases=402; advice adopt=200; flow advance step=adopt=200 (created case)
K1: v1_knowledge 7d=1; hotspots(published_at, quality>=60, 7x24h)=766 → 0.13%; ingested_at=1083 → 0.09%
K2: production v1_runs=0; v1_run_receipts=5; v1_artifacts=8
K3: attention_events=0; adoptions=1 (demo_user=1)
LLM 7d: agnes 501/305=39.12%; pi 1253/527=57.94%; sensenova/qiniu 1/1
MCP default: 21 declared, 16 resolvable
Backend tests: 5327 passed, 18 failed (sandbox-exec env), 5 skipped
Frontend: 131 files / 945 passed; tsc 0
```

---

## 8. 独立复核结论

> 复核文件：`reviews/A-2026-12-22-断言复核.md`（无上下文只读 reviewer；以下以复核文件为准）

| 断言 | 复核结论 | 关键输出/修正 |
|---|---|---|
| A1 OpenAPI 348 paths / 398 ops；E2E 状态分布 | **成立** | reviewer 临时 uvicorn 重测 348/398；method 与 results 集合完全一致；状态分布逐项复算一致 |
| A2 actions/generate 合法请求必 500 | **成立** | 带/不带 `submitted_by` 均 500；monkeypatch 的服务调用次数 0；`backend/tests` 无该端点 API 测试 |
| A3 过期许可下 advice adopt / flow advance 绕过 | **成立（措辞更正）** | `adopt` 与 `flow/advance step=adopt` 均创建 Case；`step=case` 只是既有 case 的只读回执，直接调用返回 409、不创建 Case。报告已按此更正 |
| A4 活库 KPI（K1 1/925=0.108%、runs=0、attention=0、adoption=1 demo） | **不成立（仅 K1 分母口径）；其余成立** | 严格 7×24h `published_at` 且 quality≥60 = 766 → K1=0.13%；当前 `kernel_kpi_service` 用 `ingested_at` = 1083 → K1=0.09%；925 仅日期边界/空格-T 字典序可得。runs=0、attention=0、adoption=1 demo 均成立。报告已更正为 0.13%/0.09% 并标注口径漂移 |
| A5 LLM 7 日成功率与 FR-2/D18 口径 | **成立（相反判定需限定）** | agnes 501/305=39.12%，pi 1252/526=57.99%（快照 57.94% 随时点微漂移），其余 0%；pi `baseline_at=null`，官方按完整 7 日算，不达标。手动套 12-19 基线才得 732/6=99.18%（2.19h、12-22 单日突发），非官方口径；FR-2 与 D18 官方口径同判不达标，**不产生相反判定** |

**复核对报告的修正**：A3 将“step=case 创建 Case”更正为“step=adopt/adopt 创建 Case”；A4 将 K1 从粗日期边界的 1/925=0.108% 更正为严格滚动 1/766=0.13%（PRD 的 `published_at` 口径）与 1/1083=0.09%（现行 `ingested_at` 口径）；A5 将“FR-2 与 D18 相反判定”收窄为“存在误判空间，但官方口径同判不达标”。以上修正已落入正文。

---

## 9. 证据文件索引

- `docs/audit/api_e2e_results_2026-12-22.json` — 398 个 operation 的逐条状态/耗时/响应片段
- `docs/audit/api_e2e_sweep_2026-12-22.py` — 全接口 E2E 扫描脚本
- `docs/audit/controls_e2e_results_2026-12-22.json` — 鉴权/许可/TLP/actions-generate 500 实测
- `docs/audit/controls_e2e_2026-12-22.py` — 横切控制 E2E 脚本
- `docs/audit/ablation_v0110_results_2026-12-22.json` — E1–E9 机制消融
- `docs/audit/gate_ablation_2026-12-22.json` — 9 个 gate 的接口面消融
- `docs/audit/boundary_ablation_2026-12-22.json` — E10–E14 边界/接口消融
- `docs/audit/zero_consumption_2026-12-22.json` — 398 个 operation 的消费审计
- `docs/audit/llm_provider_status_2026-12-22.json` — 当前 7 日 provider 统计
- `reviews/A-2026-12-22-断言复核.md` — 5 条决定性断言复核
