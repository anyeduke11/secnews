# PROGRESS.md — 执行进度台账（仅活跃段）

> **当前阶段 (2026-11-17)**: **v0.8.9 主干流量专项 P0~P6 已交付**（人工回执闭环 + 观测收口 + 边界协议 + pi 执行 + L3 加固 + Case 闭环/知识回流；演练①~⑥ 全 PASS，artifact_yield 活体 1.0）；**P7 C7-1 已交付**（版本 0.8.9 置位 + 全链对齐 + 权威 PRD 回写）+ **M-4 包体已修**（echarts tree-shaking，577,813 B / −23.6%）；**C7-2 `git tag v0.8.9` 待 owner**（前置：观测窗 2026-11-14 → 2026-12-14 满窗判定 M-9/M-10 + G1 计数达标 + T8 三主题走查归档，预审 `docs/audit/V089_RELEASE_GATE_2026-11-17.md`）。版本交付流水见 `docs/CHANGELOG.md`；更早日志见 git log 与 `docs/progress-archive/`。
> 接手顺序: 根 `AGENTS.md` → `PROJECT.md` → 本文件活跃段。历史完整段见 `docs/progress-archive/`，docs/ 全景见 `docs/README.md`。

## 历史索引

| 阶段 | 时间 | 归档文件 | 内容摘要 |
|---|---|---|---|
| **v0.5 baseline** | 2026-08-20/21 | [v0.5-baseline.md](docs/progress-archive/v0.5-baseline.md) (83 行) | 基线档案（347MB DB / 4.31M 行）+ 任务清单 |
| **v0.5 execution** | 2026-08-23/24 | [v0.5-execution.md](docs/progress-archive/v0.5-execution.md) (348 行) | M3.5 落地 + 整合 dsh 方案定稿 + 三层架构裁决 |
| **v0.6 records** | 2026-08-24/26 | [v0.6-records.md](docs/progress-archive/v0.6-records.md) (856 行) | 里程碑验收 + Phase 7 数据迁移 + P0-P3 治理全记录 |
| **v0.7 时代** | 2026-08-25 ~ 09-02 | [v0.7-records.md](docs/progress-archive/v0.7-records.md) | SettingsHub V2 + 观测批次 ①-⑨ + v0.6.3 性能/双根合并 |
| **v1.0 轨道** | 2026-09-03 ~ 09-08 | [v1.0-track-records.md](docs/progress-archive/v1.0-track-records.md) (1320 行) | T00-T19 / C01-C14 / v1.0.1 融合方案（路线已被 v0.8.5 反向收敛取代）+ REVIEW 20 项阻断 B0-B7 整改路径 |
| **v0.8.6~v0.8.7 时代** | 2026-10-04 ~ 10-12 | [v0.8.6-v0.8.7-era.md](docs/progress-archive/v0.8.6-v0.8.7-era.md) | v0.8.6 P2/P3 收口 + v0.8.7 P3 五工单 + 停机链 R1-R17 + 资讯偏好/清理告警族（DEV-0277~0325） |

> 原 v0.5 时代的「规格与文档 / 5 文件用法」小节随 v0.5 spec 一并归档（`docs/archived/2026-09-09-sweep/v0.5_refactor_plan/`），不再维护。

## 当前活跃段 (2026-11-10 起)

### 2026-11-21 v0.8.10 立项 + 旧记录清理 — DEV-0417/0418

- **清理**: 四路线立项材料（a36033c 4 件）+ 对比分析文档（99edb17）整体退场（commit `61d9a8a`）；台账 §21.6 ②改判终结。
- **立项**: owner 裁决 = **现有基础演进 + AI native 基于 Pi 二次开发**。新 PRD `docs/v0.8.10/V0.8.10_PRD.md`（单人安全从业者助手：四类资讯→情报→知识→场景化三类建议→工作流理解跟踪；R-1~R-7 / P0~P6 / 实现级裁决点 D1~D5 待 owner）。零代码变更；audit 留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`。
- **实现未启动**: 实施计划待 P0 启动时另立（v0.8.9 先例）；v0.8.9 观测窗流程（2026-12-14 满窗）不受影响。
- **二轮裁决（同日，DEV-0419）**: owner 定 **dsh 去掉 + pi 核心 AI 能力**；dsh 现状盘点（真实 vendor 从未可运行、生成主路径已在 ai_hub）与退役范围清单入决策简报；D1/D2/D4/D5/B2.1 详版决策材料 = `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`，待 owner 回执（格式见简报 §8）；PRD P0 拆 P0-a（dsh 退役）/P0-b（引擎基座）。
- **三轮裁决 + P0 首项交付（DEV-0420）**: owner 指令「P0 首项复核锁版本 → 裁决」。锁版本登记 = `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（pi CLI 1.5.2 实测：短 1.64s / 长 11.75s·1766 tokens 干净收尾；SDK @earendil-works/* 1.6.0 锁定，引擎 SDK 与系统 CLI 独立）；裁决定稿 **D1=a / D2=a / D4=a / D5=a / B2.1=收拢 pi**（执行门 = P0 管线冒烟）。
- **P0-a dsh 整体退役已交付（2026-11-24, DEV-0421）**: dsh 运行时/控制面/gate/MCP 工具/前端卡全删, AI 运行时收敛 pi 一族；生成路径收拢为 ai_hub 直调（兜底分支即原实现）；argv 守卫迁出为 `backend/services/command_guard.py`（enforcer 红线件依赖）；migration 138 删 `settings` 表 `dsh.*` 键。**架构数字: routers 88→85 / services 138 / core_routers 65→66 / jobs 48 / collectors 19 / MCP 23→21 / gates 10→9**。门禁: **全量 pytest 4638 passed / 5 skipped** + 前端 99 文件 679 passed + tsc 0 + build OK + ruff clean + meta --check OK + harness --check exit 0。实施计划 = `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`。
- **P0-b B2 引擎基座已交付（2026-11-28, DEV-0422）**: `backend/agent_engine/` 受管子进程控制面（config/supervisor/client 三层 + 三前置 fail-closed 校验） + 控制面 API 9 端点（status/health/start/stop/sessions CRUD+prompt）+ D1=a 出站网关 `POST /api/agent-engine/v1/chat/completions`（OpenAI 兼容包装 ai_hub，fail-closed timeout→504/其余→503/空文本→503）；新 gate `agent_engine` 默认关。**架构数字: routers 85→87 / gates 9→10**（开 8 关 2 = mcp+agent_engine）/ services 138 / core_routers 66 / jobs 48 / MCP 21 均不变。门禁: **全量 pytest 4669 passed / 5 skipped / 10m33s** + 定向 93 passed + ruff clean + meta --check OK + harness --check exit 0；**引擎 hello 实测** = supervisor.start/health/create_session/list/stop 五步通过；JSONL 落 `~/.pi/agent/sessions/<cwd-bucket>/`（pi SDK 1.6.0 重定向未生效，已记入风险①移交 B3）。
- **P0-b B3 引擎基座收口 + SDK 升 1.7.0（2026-11-28, DEV-0423）**: **B2 风险①翻案关闭** —— 复现证实 pi SDK `SessionManager.create(cwd, sessionsDir)` 重定向**有效**（1.6.0/1.7.0），B2 观察到的「空目录 + `~/.pi` 命中」是 hello **未发 prompt** 的假象（`appendCustomEntry` 仅入缓冲，首个 message flush 才建文件）；owner 裁决 SDK 升 **1.7.0**（`@earendil-works/pi-{agent-core,ai,coding-agent}` 三包同升 + lockfile 重生 + build/typecheck/vitest 回归） + 引擎 `sessionFile` 字段透传（创建/列表/详情三处；**创建即返回预期路径**，文件本身在首个 prompt 的 message flush 后才创建） + `runtime.ts` 注释按缓冲语义更正 + `backend/agent_engine/config.py` docstring 纠偏 + `persistence.test.ts` 补「缓冲态 vs flush 态」用例 + `config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本，版本漂移即红）。**带 prompt 的端到端实测**: JSONL 落 `<repo>/data/agent-sessions/<ts>_<id>.jsonl`（7 条 entry: session/custom/model_change/thinking_level_change/message×3，assistant 回复「收到」），可回放。**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48）。复核 `reviews/B-P0b-B3.md`。
- **P0-b B4 引擎接出站网关 GW-1（2026-11-28, DEV-0425）**: 落地 D1=a 第一条 —— 引擎模型调用真正收拢 hotspot 出站网关。新建 `backend/agent_engine/agentdir.py` 幂等物化 `<agentDir>/models.json`（provider `hotspot` → `cfg.gateway_url`，`api=openai-completions`，model `hotspot-chat`，apiKey 占位符不落真实凭据）+ `settings.json`（锁定 defaultProvider/Model，防 pi 回退）；`EngineConfig` 加 `agent_dir`（env `AGENT_ENGINE_AGENT_DIR`）/ `gateway_url`（默认 `http://127.0.0.1:8000/api/agent-engine/v1`）；`supervisor.start()` spawn 前物化（OSError → fail-loud 拒绝）+ `_env` 注入；网关端点补 SSE（pi-ai 强制 `stream:true` + `include_usage`）—— `chat.completion.chunk` 三帧（role→content→finish stop）+ `[DONE]`，上游 ai_hub 非流式故 SSE 为**协议兼容层**（真逐 token 留 P1），usage 不伪造，失败态仍在开流前 504/503。引擎侧 `config.ts`（`agentDir`）/ `runtime.ts`（`resourceLoader`+`createAgentSession` 均传 agentDir，删 `getAgentDir()`）/`main.ts` 接线；`.gitignore` 加 `data/agent-engine/`。**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48）。门禁: 定向 pytest **42 passed** + vitest **26 passed** + tsc 0 + ruff clean + meta --check OK + harness --check OK；**端到端实测**（pi 1.7.0 + 桩 SSE 网关）请求携带 `stream:true/include_usage/max_completion_tokens`、回放 `PONG`、JSONL 落 sessionsDir。复核 `reviews/B-P0b-B4.md`。
- **P0-b B5 出站边界 GW-2/3/4 + B2.1 收拢 pi（2026-11-28, DEV-0426）**: 网关补齐 D1=a 出站边界三条 —— 新建 `backend/agent_engine/outbound.py`（`load_rules` / `prepare` / `rehydrate` / `prompt_fingerprint` / `classify_failure` / `append_audit` + `record_call`）+ `backend/config/redaction_rules.toml`（email / private_ip / internal_host / bearer_token，凭据类 `rehydrate=false` 永不还原）；**GW-2** 消息文本令牌化为 `__PII_<name>_<n>__` 后出站、回显按类还原；**GW-3** 请求体 `tlp` 五档，RED → 403 且不调 ai_hub、未标注按 AMBER、未知 422；**GW-4** 审计落 `data/agent-engine/gateway-audit.jsonl`（0600）仅 prompt_sha256/类别/元数据，不落原文；**B2.1** `config/llm.yaml task_overrides.t1_score` → `provider: pi`（model 留空），`t3_summary` 维持既有 sensenova 覆盖。门禁: 定向 pytest **58 passed** + ruff clean + 网关 **140 行**（≤150）+ **四管线冒烟 PASS**（`llm_usage_log` 佐证 score/NER/verdict 位（`semantic_filter`）`provider=pi ok=1`；summary 首轮 sensenova 成功、复跑 429 由 pi 兜底 4044ms）；**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48）。复核 `reviews/B-P0b-B5.md`。
- **v0.8.10 P1 四域定标 + 引擎移交项（2026-11-28, DEV-0427）**: **四域轴** = `139_intel_domain.sql`（`hotspots.intel_domain` + 索引）+ `IntelDomain` 5 值枚举 + `classify_intel_domain(source,title,summary) → (domain,tier)` 三级归域（源精确表/族规则 → 标题词表 → LLM fail-open，复用 ai_hub 单出口）+ 与 `category` **正交**（D2=a）；**数据语义** = `item_builder` 落库归域 + `hotspot_repo` 重采 `CASE WHEN` 不降级 + stats `intel_domain_counts`（D7 窗口）+ 列表 `intel_domain` 过滤 + `intel_domain_backfill` job（6h，只扫 `other`）+ `scripts/backfill_intel_domain.py`；**首页四域 tab** = `FeedDomainBar` 嵌入 `SentinelHomePage` feed 区块（四菜单壳与一级路由不变）；**引擎移交** = ai_hub `chat_stream_events` 真 SSE/NDJSON 逐 token（`_parse_stream_delta` 保留 tool_calls）+ `agent_engine/streaming.py` 首事件预取 fail-closed（空流 503/超时 504）+ 网关 `tools`/`tool_choice`（非 stream+tools → 422）+ audit 记 tools + 非流式 `chat(tools=…)` 显式 ValueError + **默认链路能力过滤**（tools 非空只路由流式兼容 provider，无可用项 RuntimeError；无 tools 真流式优先、pi/anthropic 尾部单 chunk）+ TS `AGENT_ENGINE_TOOLS` 白名单与 `tool_execution_*` → `tool_call*` 别名桥接。盘点表 `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md`（19 collectors / 源名 100 / 去重 95）。**架构数字: 迁移 135→136 / services 138→139 / jobs 48→49**；routers 87 / gates 10 / collectors 19 / core_routers 66 不变。门禁: **全量 pytest 4757 passed / 5 skipped / 621.46s** + 定向 `-k "ai_hub or gateway or stream"` **106 passed** + `test_intel_domain` **30 passed**（含附记 C 的 fail-open/回填 5 例）+ 引擎 typecheck 0 / vitest **29 passed** / build OK + 前端 tsc 0 / vitest **99 文件 680 passed** / build OK + ruff clean + meta/harness 双 check exit 0；`scripts/backfill_intel_domain.py` 改为**默认 dry-run**（`--apply` 才落库，对齐 `scripts/AGENTS.md` 硬约束 3）。复核 `reviews/B-P1.md`（第一轮判不可收口 → 盘点表/ARCHITECTURE 数字/默认链路三项修复 → **第二轮 6/6 成立 · 可收口**；附记 A 盘点表重复次数措辞 / B 脚本默认 dry-run / C fail-open 回填用例均已处理）。

- **v0.8.10 P2 情报链（2026-11-29, DEV-0428）**: 四类资讯 → 情报对象落地 —— `140_intel_items.sql`（`intel_items`: anchor_hotspot_id UNIQUE / item_type / intel_domain / payload / confidence / status / created_by / reject_reason + 2 索引）+ `IntelItemType/Status/CreatedBy` 三枚举与 `IntelItem` 模型 + `intel_repo`（候选查询/幂等锚点/状态迁移）+ `intel_service`（四域技能模板 `backend/config/intel_skills/*.md` → prompt → 引擎会话轮询 → JSON 提取 → 分域实体校验剔除非法 CVE/TTP/IOC → 草案/确认/驳回/patch；驳回联动 `InterestEngineService.record_signal("dislike")` 异常仅 warning；confirm/reject 二次 409）+ `/api/intel` 5 端点 + `intel_extraction` 1h job（agent_engine gate 控，近 2h 未锚定候选 ≤10 条/批、单条 ≤45s，引擎不可用返回 None 不造伪成功）+ 前端 `IntelQueuePanel` 嵌入资讯右栏（rail-mod 折叠 + 抽屉，无新一级入口）。**G1 试点第二轮成立**: 首轮授权开启 `agent_engine` 时四域真实会话均 `status=error`，后端日志真因 = **sensenova 429 Too Many Requests**（qwen/openai 无 key、breaker open），60s 冷却后 probe 仍失败 → 第一轮按 fail loud 记「无法判定」；第二轮 owner 提供 Agnes 通道（`https://apihub.agnes-ai.com/v1` + `agnes-3.0-flash`；原 `agnes-2.0-flash` 已下架，实测 500 `get_channel_failed`）后重启引擎 3211 / 后端 8000（`HOTSPOT_DISABLE_SCHEDULER=1`、`agent_engine:true`、出网放行 `HOTSPOT_LLM_ALLOWED_HOSTS=apihub.agnes-ai.com`，未改 `egress.py` 常量）：网关 SSE 冒烟通过，四域各 1 条 draft 生成（耗时 4.2~14.2s，confidence 0.45~0.85），owner 人工确认 4 条全部通过 → `intel_items` 四域各 1 条 `confirmed`（`6476b1d8` compliance_regulatory / `c37b79ce` security_tech / `01866e1c` vulnerability / `4bc978f0` threat_intel）；首轮按 `intel_domain` 标签取到的 4 条无关资讯已 `reject` 并留理由。**独立缺陷（未修，不在 P2 范围）**: `intel_domain` 分类器误标率高（特斯拉收购机床商→compliance_regulatory、鸿蒙系统升级→vulnerability、手游上架→threat_intel），第二轮 4 条锚点中 3 条靠显式域覆盖才落到正确域，需单独立项。**架构数字: 迁移 136→137 / routers 87→88 / services 139→140 / jobs 49→50**；collectors 19 / gates 10 / core_routers 67 不变；`retention.json` 登记 `intel_items`（证据层 keep）。门禁: **全量 pytest 4779 passed / 5 skipped / 572.52s**（首轮 1 failed = `test_db_diet` 要求 `intel_items` 登记 retention.json，补登后全量复跑通过）+ 新测试 15 passed + 前端 `IntelQueuePanel` 5/5 / 全量 vitest **685 passed** / tsc 0 / build OK + ruff clean + meta `--check` 7/7 + harness `--check` exit 0。**第三轮复跑（同日，同 Agnes 通道）**: 重启引擎/后端后按语义选锚四域各 1 条 draft（conf 0.9/0.9/0.6/0.7），owner 确认 → `ac5598ae`/`d579291a`/`a128fda2`/`4aed349b` 均 confirmed，DB 四域 confirmed 各 2；首锚产出模板占位符回显（conf 0.0）已 reject 换锚 → **未修缺陷**: `intel_service` 不校验模型回显模板占位符。**agnes 转常驻（2026-11-29 owner 裁决，DEV-0429）**: `egress.py` 登记 `apihub.agnes-ai.com`，`fallback_order` 第 2 位保留，不再依赖 env 放行。

### 2026-11-14 v0.8.8 全阶段收口 + 计划 plan.9 终态对账 — DEV-0330~0365

- 阶段账：P0~P5 全交付（P3 移除 routers 101→97 / P2.5 数据热冷分层 主库 794→113MB / P4 七段埋点+幂等语义 / P4.5 四段指挥台+孤儿清理 services 161→153 / P5 版本 0.8.8 对齐）；发布门 10/13 勾，tag 待 owner。
- 详见 `docs/v0.8.8/V0.8.8_REFACTOR_PRD.md` + `V0.8.8_IMPLEMENTATION_PLAN.md` plan.9；更早时代见下方「历史索引」。
- **门禁终态**: pytest **5,374 passed / 0 failed** · tsc 0 · vitest 703 · build OK · meta/harness 双 check exit 0 · 回滚演练过（抽 C5-5③ revert→tsc→abort）。

### 2026-11-14 P2.5 尾巴 + P3 验收复核 — DEV-0363/0364

- P2.5 最后开口 p2.5.3④ 闭合: retention.json `$warm_boundary` WARM 层边界与保留策略声明（warm.db 36 表零 v1_* 命中; 陈旧副本经恢复+持续写入回归活跃, qcl MAX(checked_at)=当日）。
- P3 验收③首次复核: 两表停写超窗（最新行 11-04/11-08 早于生效日 11-11）+ 端点行为生产活体实测（410 契约体完整 / 404×3 / 回归路由活体 / health 200）。

### v0.8.8 留白清单（owner 侧, 实现侧不得代办）

| # | 项 | 材料 |
|---|---|---|
| 1 | T8 三主题人工走查（light/dark/paper × 四菜单） | `docs/audit/P45_ACCEPTANCE_TAIL_2026-11-14.md` §2 走查入口 |
| 2 | M-4 包体裁决（742,547 B, −1.8% 未达 −3%; 接受或改口径） | 同上 §1 |
| 3 | `v0.8.8` tag 打点授权（前置 = 1+2 闭合; M-9/M-10 观测窗可发布后继续） | `docs/audit/V088_RELEASE_GATE_2026-11-14.md` owner 清单 |

### 2026-11-16 v0.8.9 主干流量专项 — P0~P3 全交付（DEV-0368~0378）

- **阶段账**: P0 基线盘点 ✅（`docs/v0.8.9/EXECUTION_CHAIN_AUDIT_2026-11-14.md` 六断点 file:line + D1~D8 裁决 DEV-0368）→ P1 人工回执 ✅（`5aa219a` run claim/start/finish/cancel · `7ba0747` action finish 收口 · `d2d72a5` 四段指挥台接线；**演练① 达成首个 closed case**，v1_runs/v1_artifacts 0→1）→ P2 观测收口 ✅（`9b4aa97` artifact_yield 分母 `status='done'`→`outcome='done'`；活体 yield_ratio=**1.0**，此前恒 None；M-9/M-10 观测窗 **t0=2026-11-14**）→ **P3 边界协议 ✅**（`3e5cc14` migration 136 三列 + claim 落 executor · `22501a3` ExecutionPlan schema/service 状态机 + boundary_hash · `17eecb3` ai_hub 起草生成器（红线不动）+ 人工兜底 · C3-4 审批 API+UI `5ef86b5`）。
- **P3 不变式落地**: 默认拒绝（未 approved 不被执行体消费）· approve 即冻结（快照+boundary_hash+revision，改 plan = 新 attempt）· 仅 queued/claimed run 可做 plan 操作 · LLM 不可用 → 503 `fallback: manual_form`（不产半可信 plan）。
- **偏差留痕**: C3-4 落点由 `run_ledger_api.py` 改为新建 `run_plan_api.py`（142 行；原文件达体量上限 + `backend/api/AGENTS.md` ≤150 行硬约束；routers 98→99），实施计划 §4 已同步回写，无静默漂移。
- **门禁**: tsc 0 · vitest **713 passed**（98 文件）· pytest 全量 **5,388** / 相关域 130（test_execution_plan 22）· ruff clean · meta `--check` OK（56 jobs / 19 collectors / **99 routers** / 153 services / 66 core_routers）。
- **待办**: ① ~~C3-4 提交~~ ✅ `5ef86b5`；② `vite build` + `harness_analyze --check` 复跑 ✅；③ P4 pi 执行 ✅（见下段）→ P5 加固 → P6 Case 闭环/知识回流 → P7 收口 + 30 天观测窗。

### 2026-11-16 v0.8.9 P4 pi 执行 — 4 commit 全交付（DEV-0379~0382）

- **阶段账**: C4-1 enforce 编译器 ✅（`execution_plan/enforcer.py` 165 行：审批快照 → 进程约束；argv = 静态白名单 ∩ plan 子集；`boundary_hash` 不一致拒绝）→ C4-2 执行体 ✅（`execution_runner/` 267 行：逐条 subprocess 确定性 argv · `pi_executor_enabled` **默认关** · 每条落 `agent_runs`）→ C4-3 终态回写 ✅（`execute_and_settle` = 执行 + artifact 落盘登记（R08 hash 对账）+ `RunService.finish`；空 stdout → `E_ARTIFACT_EMPTY`；前端补 `v1_run` SSE 订阅 800 ms 节流重拉）→ C4-4 越界演练 ✅（`curl` → `E_ARGV_NOT_ALLOWED` **spawn 前**拦截，无 artifact、`agent_runs` 无 curl 行；熔断未触发）。
- **演练②③ 证据**（隔离 DB，`docs/audit/V089_PILOT_DRILL_2026-11-14.md`）: ② run succeeded/done + artifact report 63 B（落盘 sha256 == content_hash）+ `v1_run` outbox 3 条；③ run failed 带原因码，step1 已执行留 marker（合法步骤跑完、越界步骤未 spawn）。
- **偏差留痕**: 偏差注② —— 派发形态由 agent_bridge jsonl 改为**确定性 argv 执行**（owner 裁决；理由：plan 已冻结，LLM 转述命令 = 重新引入自由度），实施计划 §5 C4-2 已同 commit 回写。
- **如实披露**: L4 仅 500 字（全量 stdout 由 artifact `content_ref` 承接）· 路径约束是声明校验非沙箱（真隔离属 P5/L3）· `pi_executor_enabled` 生产仍默认关，开启须 owner 授权 · 首跑调试在 live DB 留 2 组演练②形态行（未删，不计观测窗）。
- **门禁**: pytest **全量 5,432 passed / 7 skipped / 0 failed**（11m18s，P4 提交后复跑）· 相关域 60 · tsc 0 · vitest **713 passed**（98 文件）· ruff clean · meta `--check` OK（core_routers **66→67**）。
- **顺手修复（DEV-0383，非 P4 新增）**: ① `action_api.py` 在 C1-2 拆分时误删 `_action_to_dict`/`_list_response` → `/api/v1/actions` 列表/详情/finish 运行时 NameError（已复原）；② `run_plan_api` 未登记 `CORE_ROUTERS` → `test_core_routers_completeness` 失败（已补登记）。

### 2026-11-16 P7 前置两笔债 —— 台账差集 + router 碎化体检（DEV-0384）

- **债一 `scripts/check_devlog_coverage.py`**（只读）: DEV_LOG ↔ git 三向差集（已对账 / 仅台账未提交 / **提交未落台账 = exit 1**）+ 重复编号检出。首跑: 248 条条目 / 1022 提交 → 已对账 171 · 仅台账 77 · **未落台账 13**（历史漂移，暴露不追溯） · 重复编号 19 组。
- **债二 `scripts/check_router_fragmentation.py`**（只读）: AST 端点密度体检。首跑: 136 模块 / 122 路由模块 / 521 端点 / 中位 112 行 → 超 150 行 **29**（存量 advisory）· 碎化候选 **6**（`kl_rollback_api` 等 1 端点 ≤40 行）· 同域前缀簇 **12**（`knowledge` 11 模块 / `v1` 8 / `secrets`·`source` 各 6 / `quality` 5 …）。
- **定位**: 均为 `check_*` 只读、恒不写代码；**未接 CI**（合并/拆分决策归 owner），避免与 ≤150 行硬约束冲突产「假门禁」。入口已登记 `scripts/AGENTS.md`。
- **提交切分**: P4 与两笔债共 4 commit —— ① `feat(exec)` C4-1~C4-3 ② `fix(api)` DEV-0383 ③ `docs(v0.8.9)` 演练留档 + 台账 ④ `chore(scripts)` 两笔债脚本（本段即台账落点）。

### 2026-11-16 v0.8.9 进展检查 + 4 处文档漂移清偿（DEV-0385）

- **检查结论**: P0~P4 全交付（17 commit），P5 加固 / P6 Case 闭环 + 知识回流 / P7 收口 **未启动**；活体 DB 实测 v1_runs 4（有效 1）/ v1_artifacts 3 / v1_cases 10（closed 1）/ agent_runs 3（`pi-executor`·argv）/ v1_knowledge 1。G2/G3 达成，G4 部分（拦截 ✅ 告警 ⬜），G1/G5 观测中（t0 = 2026-11-14 → 2026-12-14）。
- **漂移 1**: PRD §6 安全模型把 L3/L4 标「R-4 交付」而 P5 未启动（全仓无 ulimit/sandbox-exec/boundary_violation）→ 改为 ⬜ 未交付，L4 拆「逐命令审计 ✅ / 越界告警 ⬜」两行。
- **漂移 2**: PRD §4.3 + §9 D3 仍写「agent_bridge jsonl 派发」→ 回写为**确定性 argv 执行**（偏差注②），裁决理由栏保留原裁决 + 2026-11-16 改判理由。
- **漂移 3**: 权威 PRD `HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 滞后 → 原文改「原定 … 见 D3」+ 新增 2026-11-16 条目（P0~P4 阶段账 + 安全模型状态 + P5/P6/P7 待启动）。
- **漂移 4**: 实施计划 §4 C3-4「工作区已实现待提交」→ 已提交 `5ef86b5`；§11 步骤表 6 行加状态列（✅/🔶/⬜）。
- **同族顺带**: PRD 内 3 处「待裁决 D1/D2/D8」措辞与 §9 矛盾 → 改「✅ 已裁决」；PRD §8 发布计划加状态列 + commit 数订正；实施计划总 commit 数 **20→18**（与逐阶段合计不符）+ §6/§7 补未启动状态块与现状取证。
- **验证**: `generate_meta.py --check` 通过（56/19/99/153/67 零漂移）；纯文档改动，未触发 pytest/前端门。

### 2026-11-16 v0.8.9 P5 加固 — L3 系统层落地 + 红线演练④（DEV-0386）

- **交付**: C5-1 一 commit —— 新建 `execution_runner/sandbox.py`（per-plan Seatbelt profile + ulimit exec launcher）+ `observability_alert_service.py`（告警基建下沉，scheduler `_fire_alert` 改委托去重复实现）+ runner 接线（L3 约束 + `executor.boundary_violation` 告警 + CPU 信号宽限）+ 27 测试用例（21 新 + 6 改）+ 可复跑演练脚手架 `scripts/drill_v089_c5.py`。
- **红线演练④ 6 步全达成**（隔离 DB）：① 基线合法执行 ok（stdout=`source material`）② 写 workspace 外 → 内核 `PermissionError` + **文件未产生** ③ 读仓库 `.env` → 内核 `PermissionError` ④ 出网 → `NET-BLOCKED gaierror` ⑤a 死循环 → **内核 SIGXCPU（rc=-24）** ⑤b `sleep(30)` → `E_COMMAND_TIMEOUT`；告警落 **2 条** `executor.boundary_violation`。
- **演练暴露并修复 2 个真实缺陷**: ① 全局 cooldown 吞掉跨 run 越界（6 次越界只落 1 条告警，违反「失败必可见」）→ `fire_alert` 新增 `dedupe_key`，执行体传 `run_id`；② CPU 限额与 wall timeout 同值 → 内核限额永不触发 → wall timeout 加 2s 信号投递宽限。
- **Seatbelt 实测语义 5 条**（macOS 27.2，已写进模块 docstring）: last-match-wins · subpath 匹配 realpath · `deny default`+读白名单会让 CPython abort（改定向 deny 收窄）· host 级出网白名单不可表达 · 仓库内 venv 解释器需 subpath + literal 祖先目录双重放行。
- **已知边界（如实）**: 仅 macOS 生效（非 macOS 降级为仅 ulimit，audit_log 留痕 `sandbox=unavailable`）· `plan.network` 非空仍全禁（更严不放松）· `RLIMIT_AS` 内存上限 macOS 不可收紧（未实现）· 仓库外系统文件仍可读（边界目标是「计划外项目数据与凭据」）。
- **门禁**: pytest 全量 **5,461 passed / 7 skipped / 0 failed**（33m35s，较上轮 11m18s 慢 — 采样定位卡点在 SQLite prepare/parse 而非 sandbox 测试）· 相关域 75 · ruff clean（`backend/` + 演练脚本）· `generate_meta.py --check` OK（services **153→154**，新 service 已 `--fix` 同步 7 份文档）· 消融验证通过（关掉 sandbox → L3 测试确实失效）。
- **文档联动**: PRD §6 安全模型表（L3/L4 越界告警 → ✅）· PRD §8 发布计划 P5 行 · 实施计划 §0/§6/§11 · 权威 PRD 2026-11-16 条目 · 演练留档。

### 2026-11-16 v0.8.9 P6 C6-1 试点演练⑤ — 运营型 case 全链关闭（DEV-0387）

- **补齐 P5 尾巴**: `plan.network` 非空时 L3 仍恒 deny-all，但 `describe_limits` 只记声明值不记「声明被忽略」→ 增 `network_enforced="deny-all"` + `network_declared_ignored` 两字段 + runner warning + 断言（sandbox 测试 21→22），运维不再把「plan 声明了 net 却被拒」误诊为 bug。
- **演练⑤ PASS**: 运营型全链（case→judgment→published→action→run→artifact）经服务层合法通道关闭；`content_hash` 与落盘 sha256 一致（`8389dbca…beb9`）。
- **四守卫反向各自取证**（不是「结构性通过」）: (a) N1 action running 拦 · (b) N4 action cancelled × run queued 拦（`cancel` 不级联 run 是唯一可行组合）· (c) N2 artifact 仍 pending 拦 · (d) N3 无 judgment 的 case 拦。脚手架 `scripts/drill_v089_c6.py` 可复跑，留档 `docs/audit/V089_PILOT_DRILL_2026-11-14.md#演练⑤`。
- **C6-2 输入**: 演练实测 close **无 outbox 事件**（action/artifact/run 均有，case 无）→ `close_case` 需补 `v1_case_closed` 生产者，复盘提案才可能有触发源。

### 2026-11-17 v0.8.9 P6 C6-2 知识回流 glue — 事件直连全链 + 演练⑥（DEV-0388）

- **三处断点修复**: ① `CaseService.close_case` CAS 成功后 enqueue `v1_case_closed`（失败只 debug，不阻断关闭）② `OutboxDispatcher.add_handler` 新增订阅钩子（广播后 `asyncio.to_thread` fire-and-forget，`delivered_at`/SSE 语义不变）+ 新建 `retrospective_service`（订阅 → `copilot_draft("report")` **只起草**，`exists_for_case` 幂等）③ `_materialize_artifact` 尾部补 `_materialize_knowledge_draft`（report → `v1_knowledge` draft kind=playbook，evidence_refs 取 case 绑定材料，失败只 error 不改 Run 终判）。
- **演练⑥ PASS**（与演练⑤ 同一脚本、同一主链，隔离 DB + 临时 wiki）: 关闭后事件恰 1 条 → 提案 draft **0.015s** → 人批准 → 知识 draft(playbook) → publish → `auto_recall_for_case` 命中。人主律不破：起草、批准、发布三段各自独立。
- **首跑失败留痕（未伪造通过）**: 提案未产生 —— `copilot_draft` 契约要求 case 有绑定证据材料，演练⑤ 只把路径塞进 judgment 的自由字符串 `evidence_refs`。处置 = 主链补「7.5 绑定证据材料」（`insert_material` + `v1_case_materials`，hash 取真实文件 sha256），不放宽产品契约。
- **门禁**: ruff clean（7 文件）· `pytest -k "outbox or case_service or run_ledger or proposal or retrospective"` **78 passed** · `generate_meta.py --check` OK（services **155**）· 演练 `RESULT: PASS`。
- **文档联动**: 实施计划 §7 状态行 + C6-2 状态行 + §0 阶段表 + §11 · 演练留档（追加演练⑥）· DEV_LOG。
- **剩余**: P7 收口（version 0.8.9 + CHANGELOG + 权威 PRD 回写 + tag）须待观测窗 2026-12-14 满窗判定。

### 2026-11-17 v0.8.9 P7 C7-1 收口 — 版本 0.8.9 置位 + 全链对齐 + G1~G5 分档（DEV-0389）

- **C7-1 交付**: `backend/version.py::APP_VERSION` 0.8.8 → **0.8.9**（v0.8.9 段落说明）；全链对齐 = AGENTS.md 头部版本门 + CLAUDE.md + PROJECT.md + README.md 中英版本表/main 动态 + `frontend/package.json` + `assets/readme/{hero,roadmap,architecture}.svg` + `docs/CHANGELOG.md` v0.8.9 条目。`generate_meta.py --check` 版本一致性 7/7 通过（56 jobs / 19 collectors / 99 routers / **155 services** / 67 core_routers）。
- **G1~G5 分档（如实，不宣称未达项）**: G2 ✅ / G3 ✅ / G4 ✅ · **G1 ◐ 观测中**（活体 runs=4 / artifacts=3，目标 ≥10 / ≥5，窗口仅过 3 天）· **G5 ◐ 部分**（口径已修 yield=1.0 + `v1_run` 事件 12 条；M-9 七段 p95 / M-10 埋点开销需 2026-12-14 满窗）。
- **全量门禁抓出的真实回归（C6-2 遗留）**: `run_ledger_service` 引 `knowledge_service` facade + facade 反向引 `run_ledger_service` → **services 域依赖环**（`test_service_cycle_guard` 2 failed；定向测试未覆盖该守卫）。修复 = `_insert_draft` 落库逻辑提取为 `knowledge_evidence_bridge.insert_knowledge_draft()` module 级入口（mixin 方法改委托，公开 API 不变），`run_ledger_service` 改引 mixin 模块（计划 §C6-2 本就写明复用该 mixin）→ 单向无环；**新增哨兵** `test_run_ledger_does_not_import_knowledge_facade` 锁死（WHY: 误引 facade 即成环）。
- **演练⑥ 重跑 PASS**（解环后，全新隔离目录 `/tmp/v089_drill8*`）: 事件 1 条 → 提案 draft **0.008s** → 人批准 → 知识 draft(playbook) → publish → 同类召回命中；四守卫 N1~N4 全拦。
- **门禁全绿**: 全量 pytest **5,463 passed / 7 skipped / 0 failed** (1052.79s) · 前端 tsc 0 / vitest **713 passed** / build OK · ruff clean · `generate_meta.py --check` exit 0（版本门 7/7）· `harness_analyze.py --check` exit 0。
- **顺带纠偏**: README MCP 工具数 19 → **23**（16 读 + 7 写，与 PRD §6.1 权威口径一致；正文表格原为 v0.8.7 前旧账）；roadmap 脚注数字同步（99 routers / 155 services / 56 jobs / 133 migrations / 14 tags）。
- **发布门预审留档**: `docs/audit/V089_RELEASE_GATE_2026-11-17.md`（G1~G5 分档 + 10 项发布门 + owner 授权清单）。
- **剩余（C7-2，待 owner）**: `git tag v0.8.9` + 发布说明 —— 须待观测窗 2026-12-14 满窗判定 + G1 计数达标 + T8 三主题人工走查归档（M-4 包体遗留项已由 DEV-0390 修复，见下段）。

### 2026-11-17 M-4 包体修复 — echarts tree-shaking（745,356 → 577,813 B，关闭 v0.8.8 门 13）（DEV-0390）

- **实测**: **745,356 → 577,813 B**（75 产物 gzip 总和）= **−23.63%** vs 基线 756,187 B；M-4 目标 ≤733,501 B，**余量 155,688 B**；vendor-echarts chunk 384,512 → 213,513 B。
- **根因修正（v0.8.8 C5-7 当时归因只对了一半）**: 当时归因「R-15 四段指挥台新增量对冲删除量」；真实杠杆是 **echarts 整包进 vendor chunk（gzip 384KB = 全包 52%）** —— `echarts-for-react` 默认入口硬编码 `import * as echarts from 'echarts'`，而全仓仅 3 处用图、实际只用 4 种 chart。此前多轮「删文件减包体」减的都是长尾，头部 384KB 从未被触碰。
- **修复**: 新建统一入口 `frontend/src/components/shared/EChart.tsx`（`echarts/core` + 按需 `use([...])`，引 `echarts-for-react/lib/core` —— 官方 README「按需引入」组合）+ 三处消费方改引（option/事件/样式逐字未动）+ `vite.config.ts` `manualChunks` pin 跟随。**未改 M-4 目标定义、未减任何业务能力面**。
- **守卫（防「新增图表忘注册 → 图表空白」）**: echarts 对未注册 series 是 `console.error` + **静默跳过**（不抛异常）→ 守卫改为捕获 `console.error`；**消融验证**：去掉 `GaugeChart` 注册 → 测试如期失败，恢复 → 通过。另建 `scripts/verify_echarts_bundle.mjs`（真 Chromium 加载生产 dist 产物，验 canvas 真绘制）。
- **门禁**: tsc exit 0 · vitest **99 文件 / 717 passed**（+4）· build OK · 生产产物验证 `RESULT: PASS` · `generate_meta --check` exit 0 · 零后端改动（未重跑后端 pytest）。
- **遗留**: ① echarts chunk 内仍含未用图表类型约 213KB gzip（桶文件 + `sideEffects` 限制，再压需绕过公开 API）→ 当前余量已远超目标，不做；② **T8 三主题人工走查仍待 owner 目视**（与 M-4 无关）。
- **留档**: `docs/audit/V089_M4_BUNDLE_FIX_2026-11-17.md`。

### 下一版本指针

- **v0.8.10 立项（2026-11-21, 单人安全从业者助手 AI Native 重构）**: PRD = `docs/v0.8.10/V0.8.10_PRD.md`（Pi 引擎嵌入 + 四类资讯→情报→知识→场景化三类建议→工作流理解跟踪；R-1~R-7 + P0~P6 + 裁决点 D1~D5 待 owner）。依据: owner 2026-11-21 指令（现有基础演进 + AI native 基于 Pi 二次开发实现）；四路线旧材料已清理（`61d9a8a`）。实现未启动；实施计划待 P0 启动时另立。
- **v0.8.9（主干流量专项, 已关闭）**: PRD = `docs/v0.8.9/V0.8.9_PRD.md`，实施计划 = `docs/v0.8.9/V0.8.9_IMPLEMENTATION_PLAN.md`。立项依据（生产实测 v1_runs=0 / v1_artifacts=0 零流量）与 P0~P7 全记录见上方活跃段与 CHANGELOG。
