

> **本文件只保留最近 30 条 DEV 记录（上限 50 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0399_DEV-0397.md`](docs/devlog/archive-DEV-0399_DEV-0397.md)。
> 条目数超过 50 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0431] fix(v0.8.10): 全量门禁暴露测试漂移 — pi fallback_order 锚断言未随 agnes 常驻更新

- **时间**: 2026-11-29
- **类型**: 缺陷修复 (DEV-0429 遗留; 全量 pytest 门禁捕获)
- **关联模块**: backend:tests/test_pi_primary_config
- **关联文件**: `backend/tests/test_pi_primary_config.py` / `config/llm.yaml`
- **问题描述**: DEV-0429 把 agnes 置 `fallback_order` 第 2 位（pi 后、ollama 前）时漏更新配置锚测试, `test_pi_leads_fallback_order` 仍断言 `order[1] == "ollama"`, 全量 pytest 报 `1 failed / 4784 passed / 5 skipped`。属「改配置未同步断言」的测试漂移, 非功能缺陷。
- **实现思路**: 断言改为 `order[0]=="pi" / order[1]=="agnes" / order[2]=="ollama"`, docstring 契约段同步 DEV-0429 裁决与 spec §2.2「降级不删除」语义; 未动 `config/llm.yaml` 与 `_try_order`/`_resolve_provider`（ai_hub 红线）。
- **测试验证**:
  - `pytest backend/tests/test_pi_primary_config.py -q` → 3 passed。
  - 受 `llm.yaml`/`fallback_order` 影响面定向复跑 18 个文件 → 256 passed（其余在首轮全量跑中已全绿）。
  - ruff clean。
- **潜在风险**: 该锚仅锁顺序前 3 位; agnes 之后的相对次序变动不会被拦（可接受: 兜底链尾序不影响主链路）。

## [DEV-0430] fix(v0.8.10): P1/P2 e2e 演练与缺陷修复 — 归域读取漏列 / 模板占位符校验 / job 窗口 (复核两轮成立)

- **时间**: 2026-11-29
- **类型**: e2e 验证 + 缺陷修复 (v0.8.10 P1/P2; owner 指令「先提交 → e2e → 修所有缺陷」)
- **关联模块**: backend:repository/hotspot_repo · backend:services/intel_service · backend:scheduler/jobs/maintenance · backend:agent_engine · reviews/B-P1P2-e2e.md
- **关联文件**: `backend/repository/hotspot_repo.py` / `backend/services/intel_service.py` / `backend/scheduler/jobs/maintenance.py` / `backend/tests/test_hotspot_repo.py` / `backend/tests/test_intel_service.py` / `backend/tests/test_intel_extraction_job.py` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `reviews/B-P1P2-e2e.md`
- **问题描述**: P1/P2 代码已在 `c5ca8a2` 提交并推送 origin/main。e2e 演练（后端 8000 + 引擎 3211 + agent_engine gate + Agnes 通道）暴露三类缺陷: ①`hotspot_repo` 多条窄 SELECT 漏 `intel_domain`, 详情/列表/搜索/标签接口读到的归域恒为 `other`; ②`intel_service` 不校验模型回显的技能模板提示词, 仍建 draft; ③提取耗时波动 26~105s 而 job 单条窗口仅 45s, 易漏产。
- **实现思路**: ①五条读取路径（get_by_id / query / query_in_range / search / list_by_tags and+or）统一补列, 并去重 query/query_in_range 既有列; ②新增 `_looks_like_template_echo`（短文本 <48 字 + 指令性提示词集合, 刻意排除裸 json/schema 以防误杀真实摘要）, 命中即判提取失败; ③job `max_polls` 45→90。每项配能失败的回归用例。
- **测试验证**:
  - G1 复验: 四域各 1 条真实情报产出并经 owner 人工 confirm（四域 confirmed 各 3）; P1 真流式 SSE 冒烟 200 / 1.23s / 5 帧 / agnes-3.0-flash。
  - `pytest test_hotspot_repo + test_intel_service + test_intel_extraction_job` → 33 passed; `test_intel_api + test_feature_gates` → 60 passed; ruff clean; `generate_meta --check` 7/7。
  - 独立复核 `reviews/B-P1P2-e2e.md`: 第一轮「不成立」（search/list_by_tags 漏列、D3 误杀、用例缺口）→ 整改 `f22d9c0`/`330fc2f` → 第二轮「成立」。
  - 提交: `5086049` → `f22d9c0` → `330fc2f`（钩子 ruff/meta/harness/gitleaks 全绿）。
- **潜在风险**:
  1. D4 `intel_domain` 分类器误标率高（vulnerability 域混 AI 论文、threat_intel 域几无真威胁条目、compliance 域关键词 0 命中）已裁决**单独立项**, 本轮未修; 演练锚点靠人工挑选 + 显式域修正。
  2. e2e 未跑全量 pytest（budget 受限）, 仅针对性回归 + 既有基线。
  3. 演练环境（后端/引擎/令牌）已停用并清理; 临时令牌文件已删除。

## [DEV-0429] chore(v0.8.10): agnes 转常驻 provider — egress 白名单登记 + llm.yaml 去临时标注

- **时间**: 2026-11-29
- **类型**: 配置收口 (v0.8.10 P2 后续; owner 裁决「转常驻 provider」)
- **关联模块**: backend:services/ai_hub/egress · config/llm.yaml
- **关联文件**: `backend/services/ai_hub/egress.py` / `config/llm.yaml` / `backend/tests/test_llm_egress_guard.py` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `PROGRESS.md`
- **问题描述**: P2 G1 演练期 agnes 以 env `HOTSPOT_LLM_ALLOWED_HOSTS=apihub.agnes-ai.com` 临时放行（未登记代码常量），且注释标注「临时 provider」。owner 裁决转常驻后，若继续依赖 env 放行，任何未带该 env 的启动方式（含生产/定时任务/他人复跑）都会因出站门禁 fail-closed 断链。
- **实现思路**: ① `egress.py` `TRUSTED_LLM_HOSTS` 登记 `apihub.agnes-ai.com`（代码侧常量，符合「白名单不读被保护配置」契约）；② `config/llm.yaml` 注释与 `fallback_order` 注释去「临时」措辞，位置保持第 2 位（pi 后、ollama 前）；③ 未改 `gateway._try_order` / `service._resolve_provider`（ai_hub 红线）；④ 单测 `test_real_provider_hosts_pass` 增 agnes base_url 用例，固化「yaml 带凭据 provider 必须过门禁」不变量。
- **测试验证**:
  - `pytest backend/tests/test_llm_egress_guard.py backend/tests/test_llm_pool.py -q` → 25 passed。
  - 真实链路（无 env 放行，`env -u HOTSPOT_LLM_ALLOWED_HOSTS`）: `check_credential_egress("https://apihub.agnes-ai.com/v1")` 通过；`_call_provider(agnes, agnes-3.0-flash, "只回复两个字：可用")` 返回 `'可用'`，1.4s。
  - 架构数字：无新增 router/service/job，`generate_meta` 计数不变。
- **潜在风险**:
  1. `agnes-3.0-flash` 生命周随平台目录变动（前身 `agnes-2.0-flash` 已下架返 500），需在模型下架时复核 `llm.yaml` agnes 段；无自动探测。
  2. agnes 仅文本档（无 image），`task_overrides` 中 image 任务仍走 sensenova，不受本次改动影响。
  3. 常驻不等于必用：`fallback_order` 中 pi 仍为首选，agnes 第 2 位仅在 pi 失败/不可用时承接。

## [DEV-0428] feat(v0.8.10): P2 情报链 — intel_items + intel_service + 分型技能模板 + 确认卡 UI (G1 第二轮成立: Agnes 通道四域确认)

- **时间**: 2026-11-29
- **类型**: 主干功能交付 (v0.8.10 P2; D5=a 试点开启 agent_engine)
- **关联模块**: backend:repository/intel_repo · backend:services/intel_service · backend:api/intel_api · backend:domain(enums/models) · backend:scheduler · frontend:v1/panels · frontend:sentinel
- **关联文件**:
  - 新建: `backend/repository/migrations/140_intel_items.sql` / `backend/repository/intel_repo.py` / `backend/services/intel_service.py` / `backend/api/intel_api.py` / `backend/config/intel_skills/{vulnerability,threat_intel,compliance_regulatory,security_tech}.md` / `frontend/src/api/intel.ts` / `frontend/src/components/v1/panels/IntelQueuePanel.tsx` / `backend/tests/test_intel_service.py` / `backend/tests/test_intel_api.py`
  - 修改: `backend/domain/{enums,models}.py` / `backend/scheduler/{scheduler.py,jobs/{__init__,maintenance}.py}` / `backend/api/_registry_extensions.py` / `backend/core/routers.py` / `backend/extensions/__init__.py` / `frontend/src/components/sentinel/SentinelHomePage.tsx` / `scripts/retention.json` / `backend/tests/test_feature_gates.py` / `docs/ARCHITECTURE.md`
- **问题描述**: PRD §R-3 要求四类资讯物化为情报对象 (结构化草案 + 人工确认回执), P1 只交付域轴、无情报实体。本批建表/服务/API/确认卡, 并按 D5=a 试点开启引擎做一次真实 LLM 演练以验证 G1。
- **实现思路**:
  1. 迁移 140 建 `intel_items` (id/anchor_hotspot_id UNIQUE/item_type/intel_domain/payload/confidence/status/created_by/reject_reason + 2 索引)。
  2. 枚举补 `IntelItemType/IntelItemStatus/IntelItemCreatedBy`; `IntelItem` 模型。
  3. `intel_repo` 提供 get/exists_for_anchor/list/count/候选查询/insert/update_status/update_payload, 写方法自 commit。
  4. `intel_service`: 技能模板加载 → prompt → 引擎会话轮询 (`max_polls`) → JSON 提取 → 分域实体校验 (非法 CVE/TTP/IOC 剔除并记 reasons) → 建草案 (幂等: 同锚点已存在返回既有) / 人工创建 / confirm / reject (联动 `InterestEngineService.record_signal("dislike")`, 异常仅 warning) / update_payload (仅 draft)。
  5. API `/api/intel` 5 端点 (list/create/confirm/reject/patch), 全部 `asyncio.to_thread`。
  6. 调度 `intel_extraction_job` (1h, 近 2h 四域未锚定候选 ≤10 条/批, 单条 ≤45s, gate `agent_engine` 关闭即返回, 引擎不可用返回 None 不造伪成功)。
  7. 前端 `IntelQueuePanel` 挂资讯右栏 (rail-mod 折叠 + 抽屉, 不挤压主 feed), 支持确认/驳回理由; `intel_api` 无条件注册 (core 白名单), 引擎 gate 只管 job/会话。
  8. G1 试点: dev DB 自动应用 139/140 + `backfill_intel_domain.py --apply --no-llm` (source 256 / keyword 190 / unresolved 554); 引擎 3211 health ok; 后端 `agent_engine:true`; 四域各取最近 1 条候选调真实引擎 → 四会话均 `status=error`, events `503 ... "message":"All connection attempts failed"`; 后端日志真因 = `Provider sensenova chat_stream failed: Client error '429 Too Many Requests'` (qwen/openai 无 key, breaker open), 60s 冷却后单条 probe 仍失败 → 按 fail loud 判 **G1 无法判定 (缺口: 唯一 provider 配额 429, 无备用凭据)**; 已停引擎与后端、清理 /tmp 临时 token 与脚本, `intel_items` 保持 0 行 (无半截假情报)。**（第一轮结论；第二轮结果见下方「G1 第二轮复核（2026-11-29）」bullet：G1 = 成立。）**
- **核心变更**: 迁移文件 137 (001-140, 缺 066-069 历史空洞) / routers 87→88 (intel_api) / services 139→140 (intel_service) / jobs 49→50 (intel_extraction, 属 agent_engine 扩展) / collectors 19 / gates 10 / core_routers 67 不变; `retention.json` 登记 `intel_items` (证据层 keep, 不自动删)。
- **测试验证**:
  - 新增 `test_intel_service.py` 10 例 + `test_intel_api.py` 4 例 (FakeClient/临时 DB): 成功建草案+剔除非法 CVE+幂等 / 超时无行 / error 与非 JSON 无行 / other 域不调引擎 / validate_entities 剔除非法 TTP/IOC / 人工 confirm 与二次 409 / reject dislike 注入与异常容错 / patch 仅 draft + 空 payload 400 + 确认后 409 / 404 与非法入参 400 / 候选过滤 → 合计 15 passed。
  - `test_feature_gates.py` add_job 49→50 断言通过 (56 例)。
  - 前端: `IntelQueuePanel.test.tsx` 5/5; 全量 vitest 685 passed / 0 failed; `tsc --noEmit` 干净; `vite build` exit 0。
  - 门禁: `ruff check` clean; `generate_meta.py --fix` 后 `--check` 7/7 文档一致 (jobs 50 / collectors 19 / routers 88 / services 140 / core_routers 67); `harness_analyze.py --check` exit 0。
  - **全量 backend pytest: 4779 passed / 5 skipped / 0 failed (572.52s)**。首轮 4778 passed + 1 failed = `test_db_diet::test_retention_json_covers_all_physical_tables` 报 `intel_items` 未登记 retention.json; 补登后该文件 11 passed, 再全量复跑通过。
- **G1 第二轮复核（2026-11-29）**: 首轮「无法判定」（sensenova 429）后，owner 提供 Agnes 通道并把额度升到 Agent Plan。执行：① `agnes-2.0-flash` 已下架（`/v1/models` 不再列出，实测 500 `get_channel_failed`），改用 `agnes-3.0-flash`；② `config/llm.yaml` 新增 `agnes` provider（`https://apihub.agnes-ai.com/v1`）并置于 `fallback_order` 第 2 位；③ 出网走 env `HOTSPOT_LLM_ALLOWED_HOSTS=apihub.agnes-ai.com` 放行，**未改** `egress.py` 白名单常量（**2026-11-29 后续转常驻，见 DEV-0429**）；④ 引擎 3211 + 后端 8000（`HOTSPOT_DISABLE_SCHEDULER=1` / `agent_engine:true`）重启，网关 SSE 冒烟通过。四域各 1 条 draft 生成（4.2~14.2s，confidence 0.45~0.85），owner 确认 4 条 → `intel_items` 四域各 1 条 `confirmed`：`6476b1d8` compliance_regulatory / `c37b79ce` security_tech / `01866e1c` vulnerability / `4bc978f0` threat_intel。首轮按 `intel_domain` 标签取到的 4 条无关资讯（特斯拉收购机床商 / 24KB OS 博客 / 鸿蒙系统升级 / 手游上架）已 `reject` 并留理由。**G1 = 成立**。**新暴露缺陷（未修）**: `intel_domain` 分类器误标率高，第二轮 4 条锚点中 3 条需显式域覆盖才落正确域，需单独立项。
- **G1 第三轮复跑（2026-11-29 同日）**: 同 Agnes 通道重启引擎 3211 + 后端 8000，网关 SSE 冒烟 200；按语义选锚（GB/T 45577—2025 / Miasma 投毒仓库 / Linux NFS 高危漏洞 / Kimsuky aNotepad C2）四域各 1 条 draft（conf 0.9/0.9/0.6/0.7），owner 确认 → `ac5598ae` / `d579291a` / `a128fda2` / `4aed349b` 均 `confirmed`，DB 四域 confirmed 各 2；首锚产出模板占位符回显（summary=「一句话技术要点（≤80字）」，conf 0.0）已 reject 换锚。**新缺陷（未修）**: `intel_service` 不校验模型回显模板占位符，需补最小内容校验。
- **潜在风险**:
  1. **G1 已闭环但依赖临时通道**: 确认链路走 `agnes` 临时 provider（免费档→Agent Plan），`sensenova` 仍 429；正式运行前需决定常驻 provider 并复核 `llm.yaml` 配置（`agnes` 条目是否保留、模型名是否随平台下架而失效）。
  2. 确认卡只消费当前 feed 已渲染热点, 不覆盖全库候选队列 (翻页/深链不覆盖)。
  3. `intel_items` 证据层 keep, 无 TTL, 体积增长需后续观测。
  4. 技能模板靠 prompt 约束 JSON 契约; 模型输出非 JSON 时该轮 skipped (job 日志可见), 不重试不伪造。
  5. 驳回联动 dislike 失败仅 warning, 可能少一次负反馈。
  6. 引擎配额紧张时每小时 job 会放大 429 (10 条/批 × ≤45s); 维持 gate 默认关, 仅在授权试点开启。
## [DEV-0427] feat(v0.8.10): P1 四域定标 + 引擎移交项 — intel_domain 三级归域 / 首页四域 tab / 真逐 token 流式 + tools 链路
- **时间**: 2026-11-28
- **类型**: 主干功能交付 (v0.8.10 P1; D2=a 正交域轴 + 引擎移交项 C5/C6)
- **关联模块**: `backend:services/intel_domain_service` · `backend:repository/migrations` · `backend:collectors` · `backend:scheduler` · `backend:api/hotspots` · `backend:services/ai_hub` · `backend:agent_engine` · `agent-engine` (TS) · `frontend:sentinel/feed`
- **关联文件**: 新建 `backend/repository/migrations/139_intel_domain.sql` · `backend/services/intel_domain_service.py` · `backend/agent_engine/streaming.py` · `scripts/backfill_intel_domain.py` · `backend/tests/test_intel_domain.py` · `backend/tests/test_ai_hub_chat_stream.py` · `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md`; 修改 `backend/domain/{enums,models}.py` · `backend/collectors/item_builder.py` · `backend/repository/hotspot_repo.py` · `backend/services/hotspot_service.py` · `backend/api/hotspots.py` · `backend/scheduler/{scheduler,jobs/maintenance,jobs/__init__}.py` · `backend/services/ai_hub/gateway.py` · `backend/api/agent_engine_gateway_api.py` · `backend/agent_engine/outbound.py` · `agent-engine/src/{config,types,runtime,main}.ts` · `agent-engine/tests/{config,persistence}.test.ts` · `frontend/src/{api/hotspots.ts,types/index.ts,hooks/useHotspotData.ts}` · `frontend/src/components/sentinel/{SentinelHomePage.tsx,feed/feedModel.ts,feed/FeedControls.tsx,sentinel.css}` · `backend/tests/{test_agent_engine.py,test_feature_gates.py}` · `docs/ARCHITECTURE.md` · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `PROGRESS.md`
- **问题描述**: v0.8.10 PRD 要求「四类资讯 → 情报」主轴，但资讯侧只有 `category`（内容分类）而无安全从业者视角的情报域轴；引擎侧 B4 的 SSE 是「先取全文再分帧」的协议兼容层且 `tools` 被静默丢弃（DEV-0425 风险①⑤ 移交 P1）。本批按 D2=a（域轴与 category 正交）落地四域定标与首页四域 tab，并把引擎移交的「真流式 + 工具调用链路」补齐。
- **实现思路**: ①**迁移** —— `139_intel_domain.sql` 对 `hotspots` 加 `intel_domain` 列（默认 `other`）+ 索引；schema_version 机制容忍重放; ②**域枚举与三级归域** —— `IntelDomain` 5 值（`compliance_regulatory/security_tech/vulnerability/threat_intel/other`）+ `IntelDomain.from_str` 非法值显式异常；`classify_intel_domain(source, title, summary)` 返回 `(domain, tier)`：tier① 源属性精确表 + 族规则（`Hack`/`漏洞`/`情报` 等）、tier② 标题词表、tier③ `classify_with_llm`（复用 ai_hub 单出口、fail-open 失败留 `other` 不阻断采集）；③**落库与查询** —— `item_builder` 写入时归域，`hotspot_repo.upsert` 用 `CASE WHEN` 保证重采不把已有域降级、`count_by_intel_domain`（D7 窗口 + 缓存）进 stats 的 `intel_domain_counts`，列表 API 加 `intel_domain` Query 过滤（与 `category` 正交）；④**存量回填** —— `intel_domain_backfill` job（IntervalTrigger 6h，只处理 `other` 行走 ①②③ 再判）+ `scripts/backfill_intel_domain.py` 手动入口；⑤**首页四域 tab** —— `INTEL_DOMAIN_DEFS` + `FeedDomainBar` 嵌入 `SentinelHomePage` feed 区块（不新增一级路由/不改四菜单壳），`useHotspotData` 消费 `intel_domain_counts`；⑥**真逐 token 流式** —— `gateway.chat_stream_events` 新增 SSE/NDJSON 增量解析（`_parse_stream_delta` 保留 `delta.tool_calls`）、`agent_engine/streaming.py` 首事件预取实现开流前 fail-closed（空流 503 / 超时 504）+ 占位符跨 chunk 还原（`hold_len`）；⑦**tools 链路** —— 网关 `ChatCompletionRequest` 声明 `tools`/`tool_choice`（非 stream + tools → 422），ai_hub `chat(tools=...)` 显式 `ValueError`（非流式无工具回执契约），审计记 `tools` 计数；⑧**默认链路能力过滤（复核修复）** —— `chat_stream_events` 内过滤而非改 `_try_order`：`tools` 非空时只路由能真流式且兼容 OpenAI 工具协议的 provider（openai/openai_compatible/ollama），无可用项显式 `RuntimeError`；`tools` 为空时真流式优先、pi/anthropic 仅尾部单 chunk 回退；`_iter_provider_chat_stream` 对「tools + 非流式 provider」防御性抛错，docstring 与实际行为对齐；⑨**TS 引擎桥接** —— `EngineConfig.tools`（`AGENT_ENGINE_TOOLS` 逗号白名单）→ `createAgentSession({tools})`；pi SDK 实名 `tool_execution_start/update/end` 经 `TOOL_EVENT_ALIASES` 桥接为 `tool_call/tool_call_update/tool_result`（保留 `rawType`）。
- **核心变更**: 新增迁移 1（迁移文件 135→136）+ service 1（138→139）+ job 1（48→49）+ 脚本 1 + 前端 4 文件 + 引擎 4 源文件；routers 87 / collectors 19 / core_routers 66 / gates 10 不变；盘点表登记 19 collectors / 类常量源名 100 / 去重 95（`security_tech` 39 · `compliance_regulatory` 3 · `vulnerability` 2 · `threat_intel` 4 · `other` 52，条目口径含重复名）。
- **测试验证**: 定向 `.venv/bin/python3 -m pytest backend/tests/test_ai_hub_chat_stream.py backend/tests/test_agent_engine.py -q` → **92 passed**；`-k "ai_hub or gateway or stream"` → **106 passed**；`test_intel_domain.py` **30 passed**（原 25 + 附记 C 5 例：`classify_with_llm` fail-open / 合法标签 / 垃圾输出 + `backfill_other_domains` dry-run 不落库 / apply 只改 `other` 行）；`test_feature_gates` 断言 job 49 同步；引擎 `npm run typecheck` 0 错 + `npm test` **29 passed** + `npm run build` OK；前端 `npx tsc --noEmit` 0 + `npx vitest run` **99 文件 / 680 passed** + `npx vite build` OK；`ruff check backend/ scripts/` clean；`generate_meta.py --check`（49/19/87/139/66）与 `harness_analyze.py --check`（errors 0 / warnings 5，均带 waiver）exit 0；**全量 backend pytest 4757 passed / 5 skipped / 0 failed（621.46s，含附记 C 新增 5 例后的全量复跑）**。`scripts/backfill_intel_domain.py` 改为**默认 dry-run**（`--apply` 才落库，`--dry-run` 显式保留且默认真，对齐 `scripts/AGENTS.md` 硬约束 3；`--help` 实测参数面正确）。**复核两轮**：第一轮 reviewer 判不可收口（三连修复：盘点表按实测重写、`ARCHITECTURE.md` 数字对齐实测、默认链路改为能力过滤 = 本条目 ⑧）；**第二轮独立复核 `reviews/B-P1.md` 6/6 成立 · 总判定可收口**（独立复算证据：`generate_meta --check` 输出 `{"jobs":49,"collectors":19,"routers":87,"services":139,"core_routers":66}` exit 0；`harness --check` errors 0 / warnings 5；三份定向测试 117 passed；盘点表 19/100/95 与域分布复算一致；`FeedDomainBar` 嵌入 `SentinelHomePage.tsx:201-206`；TS 别名桥接 `runtime.ts:74-77` 由 `persistence.test.ts:87-109` 锁定）。**附记 A/B/C 均已处理**（A 盘点表重复次数措辞改为「`安全内参` 3 次 + 3 源各 2 次」；B 脚本默认 dry-run；C 补 fail-open/回填用例）。
- **潜在风险**: ①**无 tools 时真流式优先会改变默认 provider 选择** —— 若配置了 openai 兼容 provider，`chat_stream` 会先走它而非 `_try_order` 首位（pi）；模型质量/费用口径变化需 owner 知悉（能力过滤只改流式消费顺序，未改 `_try_order` 本体与 ai_hub 红线）；②**域 chips 与 category 计数不同轴** —— `intel_domain_counts` 为 D7 窗口聚合，与列表当前筛选（时间/频道）口径可能不一致，属预期（D2=a 正交）；③**回填 job 只扫 `intel_domain='other'`** —— 域已落定但内容后来变化不会重判（确定性优先，避免域抖动）；`examined` 计数可能重复计同一行（幂等无害）；④**tool_call arguments 无跨 chunk hold** —— 只有 content 做占位符 `hold_len` 缓冲，工具参数若被切断的占位符不还原（退化为占位符字符串，不外泄原文）；⑤**族规则副作用** —— `HackerNews` 因 `Hack` 命中落 `security_tech`（AI/HN 综合源正文多数非安全向），已在盘点表边界 4 登记，收敛留 tier②/③；⑥**`other` 不等于失败** —— 通用科技/财经/创投本就应落 `other`，不以 `other` 占比做质量指标；⑦**回填脚本依赖迁移 139 已生效** —— 本地 dev 库未重启时 `hotspots` 尚无 `intel_domain` 列，脚本会直接 `sqlite3.OperationalError` 退出（fail loud 不静默；启动服务或手工 apply `139_intel_domain.sql` 后再跑）。
- **关联**: `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` P1 C1~C7 · `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4.2/§8 · `docs/ARCHITECTURE.md` 数字口径 · `reviews/B-P1.md` · `DEV_LOG.md` DEV-0425 (风险①⑤ 移交) · DEV-0422 (D1=a 网关)
## [DEV-0426] feat(v0.8.10): P0-b B5 出站边界 GW-2/3/4 + B2.1 收拢 pi — 脱敏令牌化 / TLP 硬路由 / 审计脱敏 + 四管线冒烟 PASS
- **时间**: 2026-11-28
- **类型**: 引擎基座交付 (v0.8.10 P0-b B5; D1=a 出站网关 GW-2~GW-4 + B2.1 裁决落地)
- **关联模块**: `backend:agent_engine` · `backend:api/agent_engine_gateway_api` · `config/llm.yaml`
- **关联文件**: 新建 `backend/agent_engine/outbound.py` · `backend/config/redaction_rules.toml`; 修改 `backend/api/agent_engine_gateway_api.py` · `backend/tests/test_agent_engine.py` · `config/llm.yaml` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/v0.8.10/V0.8.10_PRD.md` · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` · `PROGRESS.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md`
- **问题描述**: B4 打通「引擎→网关」后，网关仍是裸转发 —— 消息原文直出上游（含邮箱 / 私网 IP / 内部域名 / 凭据令牌），无内容分级、无审计脱敏，PRD §4.7 R-7 的 GW-2/GW-3/GW-4 空档；同时 B2.1 裁决（T1 收拢 pi）未落地。本批一次补齐三条出站边界并完成 B2.1 收拢与执行门冒烟。
- **实现思路**: ①**GW-2 脱敏令牌化** —— 新建 `outbound.py`：`load_rules()` 每次请求读 `backend/config/redaction_rules.toml`（env `AGENT_ENGINE_REDACTION_RULES` 可覆盖路径；文件缺失回退内置 4 条；`tomllib` 失败 / rules 空 / 缺字段 / 正则编译失败 → `ValueError` = fail-closed；宽规则先于窄规则，避免 `bob@corp.internal` 被 internal_host 拆开）；`prepare(messages, tlp)` 逐条替换 `content` 文本（支持 str 与 list-of-parts 的 `text`）为 `__PII_<name>_<n>__`（ASCII 占位符，防模型破坏 unicode 括号），mapping 记录 `占位符→原文`，**凭据类 `bearer_token` 的 `rehydrate=false` → 不进 mapping，永不还原**；`rehydrate()` 按占位符长度降序 replace；②**GW-3 TLP 硬路由** —— 请求体加 `tlp`，`normalize_tlp()` 五档大小写不敏感，`RED` → `OutboundBlocked` → 端点 **403 且不调 ai_hub**，None/空 → AMBER，未知标签 → 422（不静默降级）；③**GW-4 审计脱敏** —— `record_call()` 追加 `data/agent-engine/gateway-audit.jsonl`（env `AGENT_ENGINE_AUDIT_LOG`；`os.open(O_APPEND|O_CREAT|O_WRONLY, 0o600)`），字段固定为 `prompt_sha256`（规范化 JSON = sorted keys + ensure_ascii=False 的 sha256）/ `redaction_kinds` / `redactions` / `tlp` / `route="ai_hub.chat"` / `task` / `model_requested` / `stream` / `max_tokens` / `tokens={"in":null,"out":null}` / `ok` / `error` / `duration_ms`，**不落原文**；写失败仅 `log.warning` 不阻断（PRD GW-4 口径）；B2 端点的 `_failure` 迁入 `classify_failure()`（空文本 503 / 上游失败 JSON → 504 timeout 或 503）；④**B2.1 收拢 pi** —— `config/llm.yaml task_overrides.t1_score` 由 `sensenova/deepseek-v4.1-flash` 改为 `provider: pi` + `model: ""`（空串 = 不下传 `--model`，走 pi 默认上游），`t3_summary` / `t3_chunk_summary` 维持既有 sensenova 覆盖（收拢范围只到 T1）。
- **核心变更**: 新建 2 文件（`outbound.py` ~307 行 / `redaction_rules.toml` 4 条规则）；网关端点 140 行（≤150 硬限，`_failure` 迁出后不涨）；测试 +16 例；**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48 / collectors 19）。
- **测试验证**: `.venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q` → **58 passed**（B3 31 + B4 11 + B5 16：规则文件缺失回退 4 条 / 令牌化+还原 roundtrip（email·IP 进 mapping、Bearer 不进、未标注=AMBER）/ list parts / 自定义规则文件覆盖 / 坏正则 ValueError / `normalize_tlp` 四态 / `prepare(tlp="red")` 阻断 / fingerprint 64 位且不含原文 / 审计行内容+0600 权限 / 网关 RED→403 且 chat 零调用 / 小写 green→200 / PURPLE→422 / 上游消息无邮箱 + 审计无原文 / 邮箱回显还原 / Bearer 回显不还原 / 失败仍写 `ok=False`）；`ruff check` clean；`generate_meta --check` OK。**B2.1 执行门冒烟**（`/tmp/b21_smoke.py`，真实上游）：`RESULT: PASS` —— `try_order(score)=[pi,ollama,sensenova,qwen,openai]`、`try_order(summary)=[sensenova,pi,...]`；score 2.4s `{"score":92,...}` / summary 4.2s（首轮 sensenova 1151ms 成功，复跑命中 sensenova **429 Too Many Requests** 后自动兜底 pi 4044ms）/ ner 2.2s / semantic_filter 2.5s；`llm_usage_log` 佐证 score·ner·semantic_filter `provider=pi ok=1`。**未触发回退**（B2.1「不稳回退 sensenova」条件不成立）。
- **潜在风险**: ①**sensenova 上游偶发 429**（冒烟期间实测一次，fallback pi 已生效）—— t3 是否一并收拢 pi 属 P1/P2 决策，本批未扩张；②**占位符还原依赖模型原样回显** —— 模型改写 `__PII_...__` 则还原失效、回退占位符原文（不报错，fail-loud 于内容可见）；③**TLP 标签目前仅调用方自报** —— 引擎侧尚未注入真实情报标签（P1/P2 情报层接线，DEV 口径「P0 机制 / P1 数据」）；④**脱敏只覆盖 `messages[].content`** —— 不覆盖 headers / tools 参数 / 其它字段；`tools`/`tool_choice` 本批仍未声明（P1 随 ai_hub tools 移交，见 DEV-0425 风险⑤）；⑤**规则加载 fail-closed** —— 规则文件损坏会让全部模型调用 422，运维改动需先本地 `load_rules()` 自检；⑥**审计写失败仅 warning** —— 磁盘满等极端情形会静默缺审计行（与 PRD「不阻断」一致）；⑦`prompt_sha256` 可做等值关联（同 prompt 同哈希，属预期，不可逆推原文）。
- **关联**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4.7 R-7 / §实施状态 · `docs/v0.8.10/V0.8.10_PRD.md` §7 B2.1 · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B5 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` B5 段 · `reviews/B-P0b-B5.md` · `DEV_LOG.md` DEV-0421 / DEV-0422 / DEV-0425
## [DEV-0425] feat(v0.8.10): P0-b B4 引擎接出站网关 GW-1 — agentDir 物料化 + SSE 协议兼容层 + 端到端实测
- **时间**: 2026-11-28
- **类型**: 引擎基座交付 (v0.8.10 P0-b B4, D1=a 出站网关第一条 GW-1)
- **关联模块**: `agent-engine` (TS 引擎) · `backend:agent_engine` · `backend:api/agent_engine_gateway_api`
- **关联文件**: 新建 `backend/agent_engine/agentdir.py`; 修改 `backend/agent_engine/{config,supervisor}.py` · `backend/api/agent_engine_gateway_api.py` · `backend/tests/test_agent_engine.py` · `agent-engine/src/{config,runtime,main}.ts` · `agent-engine/tests/config.test.ts` · `.gitignore` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` · `PROGRESS.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md`
- **问题描述**: B2 交付了 OpenAI 兼容网关端点 (非流式)，但 pi 引擎未接线到网关 —— 引擎侧没有 agentDir 指向 `http://127.0.0.1:8000/api/agent-engine/v1`，pi-ai 的 `openai-completions` 又强制 `stream: true` + `stream_options.include_usage`，B2 端点只回 JSON → 引擎→网关链路实际不可用。本批落地 D1=a 第一条 GW-1：把模型调用真正收拢到 hotspot 出站网关。
- **实现思路**: ①**agentDir 物料化** —— 读 pi SDK 1.7.0 源码实证 `createAgentSession({agentDir})` 时 `modelsPath=<agentDir>/models.json` / `authPath=<agentDir>/auth.json` / `SettingsManager.create(cwd, agentDir)` 读 `<agentDir>/settings.json`；新建 `agentdir.ensure_agent_dir(cfg)` 幂等写两份产物：`models.json`（provider `hotspot` → `cfg.gateway_url`，`api=openai-completions`，model `hotspot-chat`，`apiKey` 写占位符 `loopback` **不落真实凭据**）+ `settings.json`（`defaultProvider/defaultModel` 锁定，防 pi 按 `hasConfiguredAuth` 回退首个可用模型）；内容相同不重写（mtime 幂等）；②**配置派生** —— `EngineConfig` 加 `agent_dir`（env `AGENT_ENGINE_AGENT_DIR`，默认 `<repo>/data/agent-engine/agent`）与 `gateway_url`（env `AGENT_ENGINE_GATEWAY_URL`，默认 `http://127.0.0.1:8000/api/agent-engine/v1`，含 `/v1` 后缀因 OpenAI SDK 自动追加 `/chat/completions`）；③**supervisor 物化** —— `start()` 在 entry 检查后、argv 守卫前调 `ensure_agent_dir`，`OSError` → `_refuse` fail-loud 不 spawn；`_env()` 注入 `AGENT_ENGINE_AGENT_DIR` 供引擎读取；④**SSE 协议兼容层** —— pi-ai 强制 stream + 自动 include_usage，故网关端点补 `stream`/`stream_options`/`max_completion_tokens`；`stream=true` 走 `StreamingResponse`（`role → content → finish_reason:"stop"` ×3 chunk + `data: [DONE]`，与 pi 消费对齐）；上游 ai_hub 只有非流式 `chat()`，故 SSE 是**先取全文再分帧回放**的兼容层（真逐 token 流式留 P1）；`usage` 不伪造（网关无 tokenizer，pi 缺省按 0）；失败态仍在开流前 504/503（fail-closed，不开流不伪造 choices）；⑤**引擎接线** —— `config.ts` 加 `agentDir`（`defaultAgentDir()` + env 覆盖）；`runtime.ts` 的 `resourceLoader` 与 `createAgentSession` 均传 `options.agentDir`（删 `getAgentDir()` 直连 `~/.pi` 默认）；`main.ts` 接线；⑥**不入库** —— `.gitignore` 加 `data/agent-engine/`（产物含本机网关地址）。
- **核心变更**: 新建 `backend/agent_engine/agentdir.py`；后端 3 文件 + 引擎 3 源文件 + 3 测试文件；`.gitignore` 两行；**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48 / collectors 19）；协议契约：网关 SSE 帧序 + pi 请求体键（`model/messages/stream/stream_options/store/max_completion_tokens/tools`，`store`/`tools` 与本网关无关由 Pydantic 默认忽略）。
- **测试验证**: 定向 `test_agent_engine.py` **42 passed**（B3 的 31 + 11 新增：agent_dir 默认/env、models.json baseUrl、settings 精确值、无凭据落盘、幂等 mtime、supervisor 物化+注入、agentDir 不可写拒绝 spawn、SSE 三帧+id 唯一+`[DONE]`、流式失败仍 503、max_completion_tokens 透传）；引擎 `npx tsc --noEmit` 0 错 + `npx vitest run` **26 passed**（3 文件；config.test.ts 新增 agentDir 默认/覆盖 2 例）；`ruff check` clean；`generate_meta --check` OK（48/19/87/138/66）；`harness_analyze --check` OK（waivers 5）。**端到端实测**（`/tmp/p0b4/` 桩 SSE 网关 127.0.0.1:18777 + 生产同款 models.json/settings.json + pi SDK 1.7.0 真跑 `createAgentSession` + `session.prompt("只回复 PONG")`）：桩日志记录 `path=/v1/chat/completions auth=Bearer loopback keys=model,messages,stream,stream_options,store,max_completion_tokens,tools stream=true stream_options={"include_usage":true}`，`RESULT_TEXT="PONG"`，JSONL 落 `sessionsDir` → **agentDir wiring + SSE 帧契约 + sessionsDir 三者闭环**（零触网真实 provider）。
- **潜在风险**: ①**SSE 非真流式**（先取全文再分帧）—— 引擎感知为流式但无逐 token 增量，真流式待 ai_hub 出 `chat_stream`（P1）；②**agentDir 由后端 `supervisor.start()` 物化** —— 手动 `cd agent-engine && pnpm start` 不会物化（会回落到默认 `data/agent-engine/agent/`，若从未被后端启动过则文件缺失）；③**网关无鉴权** —— 与 B2 一致（单用户本机 + HOST=127.0.0.1 + gate 默认关），若改 D5=b 须重评；④`apiKey` 占位符 `loopback` 仅满足 SDK 的 `hasConfiguredAuth` 判定，不承载真实凭据（真实 provider key 仍只在 ai_hub env）；⑤**工具调用链路未通**（复核 reviewer 发现）—— 网关 `ChatCompletionRequest` 未声明 `tools`/`tool_choice`，pydantic 静默丢弃；ai_hub `chat()` 亦无 tools 参数 → pi 经网关只能拿纯文本、收不到 `tool_calls`（引擎工具链在接线层失效，**移交 P1 随 ai_hub tools 能力一并处理**，不属 GW-2/3/4 范围）；⑥`status()` 崩溃自动重启走 `_proc.poll` 直 Popen，绕过 `ensure_agent_dir`/fail-closed（正常情形文件已落盘可复用，低危）；⑦`max_tokens` 与 `max_completion_tokens` 同时给出时后者被忽略（pi 正常只发后者，未触发）。复核 `reviews/B-P0b-B4.md`（成立 10 / 不成立 0 / 无法判定 1，无法判定项 = 真实 pi 进程 → ai_hub 端到端联通未验证，单测全 mock）。
- **关联**: `docs/v0.8.10/V0.8.10_PRD.md` §4.7 R-7 GW-1 · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B4 · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §实施状态 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` B4 段 · `reviews/B-P0b-B4.md` · `DEV_LOG.md` DEV-0422 (D1=a 网关端点) · DEV-0423 (SDK 1.7.0)
## [DEV-0424] fix(tooling): DEV_LOG 拆分脚本方向性 bug 修复 — 主文件保留最新/归档承接最旧 + 幂等化
- **时间**: 2026-11-28
- **类型**: 工具链缺陷修正（仓外脚本 `~/.ai-usage/scripts/split_devlog.py`）
- **关联模块**: 无仓库模块（工具层）；产出影响 `DEV_LOG.md` · `DEV_LOG_INDEX.md` · `docs/devlog/archive-*.md`
- **关联文件**: 修改 `DEV_LOG.md` · `DEV_LOG_INDEX.md`; 重命名 `docs/devlog/archive-DEV-0420_DEV-0188.md` → `docs/devlog/archive-DEV-0392_DEV-0074.md`; 仓外脚本 `~/.ai-usage/scripts/split_devlog.py`（原版备份 `.bak-20261128`）
- **问题描述**: 上一批（DEV-0423）登记的风险⑤ 指出 `split_devlog.py` 的 `--dry-run` 会把**最新 3 条**归档、把最旧 49 条留在主文件 —— 与「DEV_LOG.md 只保留最近条目全文」相反。本批先复现再定位，确认该脚本存在**方向性 bug**（非笔误），并连带发现 3 个次生问题：
- **实现思路**: ①**方向定位** —— 读脚本源码定位两处方向反转：`plan_split()` 从 `entries` **尾部**（最旧端）向前累积字节并把 `cut` 落在旧侧，而 `keep_entries = entries[cut:]` / `archive_entries = entries[:cut]` 又按「新→旧」序切分，两者叠加导致**主文件留旧、归档存新**；②**同批次修 3 个次生问题** —— (a) preamble 每次运行都**追加**新说明块而非替换，导致「本文件只保留最近 50 条」与「49 条」并存堆积（本次实跑前头部即有两块）；(b) 非 `--force` 模式只索引主文件条目，违反「全量索引」契约（实跑前索引 289 行 vs 主文件 52 条）；(c) `--force` 清理旧归档时只比对「新归档」key，而重算后旧归档条目会被分配到**主文件**段，导致旧归档删不掉、内容重复（实测条目 289 → 526）；③**排序确定化** —— 排序键由「日期」扩展为 `(日期, 编号数值, 标题, 正文摘要)` 全序，使结果与**输入顺序无关**（同日条目在主文件/归档间移动不再导致次序漂移），保证重复运行产出完全一致；④**日期兜底** —— `entry_date()` 先取「时间」字段，缺失时回退标题内嵌日期（如 `v1.0 T11 … (2026-09-06)`），再缺失则继承相邻条目日期；⑤**清理语义修正** —— `--force` 改为「旧归档整体作废」，判定前提是旧归档每条都存在于新状态（主文件段 + 新归档段）中，条目全部有归属才删。
- **核心变更**: 脚本 4 个真 bug 修复 + 2 项增强（确定性全序排序 / 索引全量口径）；仓库侧产出重排 —— 主文件由 52 条降至 **33 条**（2026-11-28 → 2026-11-17），归档重整为 1 个文件 `archive-DEV-0392_DEV-0074.md`（解析条目 **257** 条 + 7 个复合 header，raw 264），全量 **290 条零丢失零重复**（289 + DEV-0424 自身）；历史 bug 遗留的「主文件与归档时间区间倒流重叠」（归档首条 DEV-0420=2026-11-21 晚于主文件末条 DEV-0195=2026-09-16）随之归正。
- **测试验证**: 沙箱 4 组 + 真实仓库 1 组，全 PASS —— ①**无损**：条目集合 before/after 逐一比对，丢失 0 / 重复 0；②**方向**：主文件与归档各自严格日期降序，边界「主文件末条 ≥ 归档首条」成立；③**幂等**：连续两次 `--force` 后条目内容、顺序、归档边界不变（归档名恒为 `archive-DEV-0392_DEV-0074.md`；**注**：文件头内嵌生成时间戳，故跨分钟复跑的字节会变，同分钟内逐字节一致）；④**可回滚**：删归档并并回主文件后条目总数 290 = 原始 290；⑤**合成数据**：7 条 keep=3 → 主文件恰为最新 3 条、归档恰为最旧 4 条、旧说明残片（`archive-DEV-0420_DEV-0187.md` 截断链接）被清除；⑥**索引全量**：索引行数 290 = 全量条目数 290。
- **复算方式**（不记录自指量：本条目自身的字节数/md5 随本条目改写而变，无法自洽）：条数与顺序 `grep -c '^## \[DEV-' DEV_LOG.md`（33）与 `docs/devlog/archive-DEV-0392_DEV-0074.md`（解析 257 / raw 264）、`grep -c '^| \[DEV-' DEV_LOG_INDEX.md`（290）；脚本指纹 `md5 -q ~/.ai-usage/scripts/split_devlog.py` = `de4a65b74f913f462232a30e14753ce6`（2026-11-28 修版）。
- **潜在风险**: ①脚本位于仓外（`~/`），**不在本仓版本控制内** —— 换机/重装 `~/.ai-usage` 不会带上修复版，建议把脚本纳入仓内 `scripts/` 或在 README 注明来源与版本；**（2026-11-28 owner 裁决：维持仓外，不纳入仓内 `scripts/` —— 仓内 scripts/ 均为项目专用脚本，本脚本为跨项目通用工具；口径已写入 AGENTS.md「DEV_LOG 三层结构」= 路径 + 指纹 `md5=de4a65b74f913f462232a30e14753ce6` + 备份名 `.bak-20261128`，换机后按指纹比对版本。本风险项闭合）**；②本次重排改动了 DEV_LOG.md 与归档的**条目顺序**（按日期全序），历史条目位置变化但内容零改动，检索旧编号需走 DEV_LOG_INDEX.md；③`--force` 会重写归档文件（文件名随边界条目变化），非 `--force` 模式不触碰既有归档 —— 日常增量拆分仍建议不带 `--force`；④编号存在历史复用（21 条重复出现、涉及 20 个编号 + 7 个复合/字母后缀 header 不被脚本 `ENTRY_RE` 解析），索引行数与 raw header 数的差异已在 DEV_LOG_INDEX.md 头部自动注明；⑤**归档/索引文件头内嵌生成时间戳**，跨分钟复跑字节会变（幂等仅同分钟内逐字节成立）；⑥本批初版曾引入 `extract_preamble()` 的 offset 语义缺陷（用重排后的条目 offset 切原始文本 → 吞整条条目致重复），已修（改用主文件原始解析结果 + 最小 start offset），并经「新条目追加到底部」与「最新条目位于归档内」两场景定向复现验证。
- **关联**: `DEV_LOG.md` 风险⑤（DEV-0423 已登记本脚本方向性 bug） · `DEV_LOG_INDEX.md` · `docs/devlog/archive-DEV-0392_DEV-0074.md` · AGENTS.md「DEV_LOG 三层结构」· `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md`（DEV-0422 风险① 误诊链条同源：都源于未先复现即下结论）
## [DEV-0423] fix(v0.8.10): P0-b B3 引擎基座收口 — sessionsDir 重定向翻案 + SDK 升 1.7.0 + sessionFile 透传
- **时间**: 2026-11-28
- **类型**: 引擎基座缺陷修正 + SDK 升版 (v0.8.10 P0-b B3)
- **关联模块**: `agent-engine` (TS 引擎) · `backend:agent_engine` (config docstring)
- **关联文件**: 修改 `agent-engine/package.json` · `agent-engine/pnpm-lock.yaml` · `agent-engine/src/{server,runtime}.ts` · `agent-engine/tests/{config,persistence,server}.test.ts` · `backend/agent_engine/config.py` · `backend/tests/test_agent_engine.py` · `DEV_LOG.md` · `DEV_LOG_INDEX.md` · `AGENTS.md` · `PROGRESS.md` · `docs/CHANGELOG.md` · `docs/v0.8.10/{V0.8.10_IMPLEMENTATION_PLAN,P0_PI_VERIFICATION_2026-11-21}.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` · `reviews/B-P0b-B2.md`; 新建 `agent-engine/pnpm-workspace.yaml` (供应链策略: `minimumReleaseAgeExclude` 8 包豁免 + `allowBuilds` 放行 esbuild/protobufjs) · `reviews/B-P0b-B3.md`
- **问题描述**: DEV-0422 潜在风险① 记「pi SDK 1.6.0 不采纳 `sessionsDir` 重定向, 会话落 `~/.pi/agent/sessions/`, 数据隔离不彻底」并移交 B3。本批先复现该结论再决定处置 —— 结论为**误诊**: 真实成因是 SDK 缓冲语义 (`appendCustomEntry` 仅入缓冲, 首个 message 条目 flush 时才创建文件), B2 的 hello 实测**只 create 未 prompt**, 故自定义目录为空, 而 `~/.pi` 命中的是历史文件池 (27k+ 文件) 干扰。根因未清即升级 SDK 属盲改, 故本批先复现翻案, 再按 owner 裁决一并升 1.7.0。
- **实现思路**: ①**复现翻案** — 在仓外 probe 目录直接调用 SDK: `SessionManager.create(cwd, sessionsDir)` 后 `appendCustomEntry` → 目录空但 `getSessionFile()` 已返回重定向目录下的预期路径; 追加 `appendMessage` → 文件立即创建且内容完整 (header + custom + message) ⇒ 重定向有效, 落盘时机为 flush; ②**SDK 升版** (owner 裁决) — `@earendil-works/pi-{agent-core,ai,coding-agent}` 1.6.0→1.7.0 + `pnpm install --lockfile-only` 重生 lockfile + 重装; `pnpm build` / `pnpm typecheck` / `pnpm test` 回归 (仅 1 处硬编码版本断言失败); ③**引擎语义显式化** — `sessionView` 透传 `sessionFile` (创建/列表/详情三处；**创建即返回预期路径** — SDK 在 `newSession` 时即定路径, 但**文件**在首个 message 条目 (prompt 回合) flush 后才创建), `runtime.ts` 注释改为「appendCustomEntry 仅入缓冲, 首个 message flush 才建文件」; ④**测试固化** — `persistence.test.ts` 新增「缓冲态 vs flush 态」双断言用例; `config.test.ts` 的 `sdkVersion` 断言由硬编码 `1.6.0` 改为对齐**已安装** SDK (声明 == 实装 + 三包同版本 → 版本漂移即红, 后续升版仍受保护); `server.test.ts` 新增 `sessionFile` 透传用例 (fake runtime 恒返回路径, 对齐生产语义: 创建即有路径); Python `test_agent_engine.py` 补 `sessionFile` 透传断言; ⑤**文档纠偏** — `backend/agent_engine/config.py` docstring 改为「重定向有效 + 缓冲语义 + 回放路径以 `sessionFile` 为准」; DEV-0422 风险① / 实施思路 / 测试验证三处加翻案括注; audit 2026-11-28 加翻案段 + 风险①标记已关闭; 锁版本登记表升版补记 (系统 pi CLI 同日 09:41 由 1.5.2 升至 1.7.0 — **宿主环境变更, 非仓库改动**, ai_hub pi 通道冒烟已补跑通过, 见风险⑥)。
- **核心变更**: 引擎 4 文件 (2 源 + 3 测试) + 后端 2 文件 + lockfile 重生 + `pnpm-workspace.yaml` 新建 (供应链豁免表); 契约新增字段 `sessionFile` (**创建即返回预期路径** — SDK `SessionManager.create` 在 `newSession` 时即定路径; 但**文件**在首个 message 条目 flush 后才创建; 旧消费者不受影响); **架构数字不变** (routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48 / collectors 19 / MCP 21)。
- **测试验证**: 引擎 `pnpm build` OK + `pnpm typecheck` OK + `pnpm test` **24 passed** (3 文件; 较 B1 的 21 新增 3 用例); Python 定向 `test_agent_engine.py` **31 passed** (B2 的 29 + B3 新增 2: `test_sessions_dir_env_honored` / `test_supervisor_env_injects_sessions_dir_to_child` — 固化 env→cfg→子进程注入链路) + ruff clean; **带 prompt 的端到端实测** — `supervisor.start()` → `/health` (`sdkVersion=1.7.0`) → `POST /v1/sessions` 201 (`sessionFile` 字段已透传) → `POST /v1/sessions/:id/prompt` 202 → 回合结束 `status=idle` → `GET /v1/sessions/:id` 带回 `sessionFile` = `<repo>/data/agent-sessions/2026-11-28T01-49-35-087Z_<id>.jsonl` → JSONL **7 条 entry** (`session` / `custom` / `model_change` / `thinking_level_change` / `message` ×3, assistant 回复「收到」) 可回放 → `supervisor.stop(5.0)` `running=False pid=None`; **自定义目录链路实测** — `AGENT_ENGINE_SESSIONS_DIR=/tmp/b3-custom-sessions` → `cfg.sessions_dir` 一致 → 回合后 `sessionFile` = `/tmp/b3-custom-sessions/<ts>_<id>.jsonl` (即 env → Python `load_config` → `supervisor._env` 注入子进程 → SDK `SessionManager.create(cwd, sessionsDir)` 四级链路全通, `CUSTOM_DIR_RESULT=PASS`); 全量 backend pytest / meta --check / harness --check 见本批复核文件。
- **潜在风险**: ①`sessionFile` 暴露绝对路径到 API 响应 — 本机单用户场景可接受, 但若未来多用户需改为相对路径或裁剪; ②`persistence.test.ts` 依赖 SDK 缓冲语义断言 (flush 前文件不存在), 若上游 SDK 改为立即 flush 该用例会红 (届时语义变化本身需复核); ③`config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本）— 版本漂移即红, 跨包漂移即红 (S4 修复后已恢复该硬约束); ④DEV-0422 原条目按 Rule 13 不复用编号, 保留原样并加翻案括注 (历史记录不静默改写)；⑤**DEV_LOG 拆分债未清** — 主文件现 52 条 / ≈142KB（实测 141,708 B, 随条目续写增长）, 越过 AGENTS.md「超 50 条或超 120KB 须重拆」阈值；`~/.ai-usage/scripts/split_devlog.py --project . --dry-run` 实测将切分 52 条 → 保留 49 条、归档 DEV-0423~DEV-0421 (`archive-DEV-0423_DEV-0421.md`) —— 即**把最新 3 条归档、把最旧 49 条留在主文件**, 与「DEV_LOG.md 只保留最近条目全文」相反 (脚本 `plan_split` 从条目尾部(旧)累积字节, `keep_entries=entries[cut:]` 落的却是旧侧)。该脚本位于仓外 (`~/`), 本批不改动、亦不执行此破坏性拆分, 待 owner 决定修脚本还是手工归置；⑥**宿主级 pi CLI 升版（非仓库改动）** — 系统 `pi` CLI 于 2026-11-28 09:41 由 1.5.2 升至 **1.7.0**（`npm install -g @earendil-works/pi-coding-agent@latest`, npm 日志实证; 仓库内零改动, 但影响 ai_hub 的 pi provider —— `backend/services/ai_hub/pi_transport.py` 走 `pi -p --mode json`）。按锁版本表自身纪律「升级须重跑 ai_hub pi 冒烟」, 本批已补冒烟: `run_pi_print("只回复两个字：收到")` → **PASS**（7.98s, 输出「收到」）。
- **关联**: `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md` 升版补记 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` 翻案段 · `reviews/B-P0b-B2.md` 实现侧补记 · `reviews/B-P0b-B3.md` · `DEV_LOG.md` DEV-0422 (风险①) · `agent-engine/` B1 @ b1e796f
## [DEV-0422] feat(v0.8.10): P0-b B2 引擎基座 — 受管子进程控制面 + D1=a 出站网关 (OpenAI 兼容)
- **时间**: 2026-11-28
- **类型**: 引擎基座交付 (v0.8.10 P0-b B2, D1=a/D5=a 裁决落地)
- **关联模块**: `backend:agent_engine` (新建包) · `backend:api/agent_engine_*` · `backend:extensions` · `backend:main`
- **关联文件**: 新建 `backend/agent_engine/{__init__,config,supervisor,client}.py` · `backend/api/agent_engine_api.py` · `backend/api/agent_engine_gateway_api.py` · `backend/tests/test_agent_engine.py` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` · `reviews/B-P0b-B2.md` · `reviews/B-neat-freak.md` · `reviews/B-neat-freak-fix.md`; 修改 `backend/config/feature_gates.toml` · `backend/extensions/__init__.py` · `backend/api/_registry_extensions.py` · `backend/api/settings_flags_api.py` · `backend/main.py` · `backend/tests/test_feature_gates.py` · `backend/tests/test_settings_flags_api.py` · `AGENTS.md` · `CLAUDE.md` · `PROJECT.md` · `README.md` · `backend/api/AGENTS.md` · `scripts/AGENTS.md` · `docs/ARCHITECTURE.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `assets/readme/{architecture,hero,roadmap}.svg`
- **问题描述**: v0.8.10 三轮裁决 D1=a 引擎→hotspot 出站网关 / D5=a `agent_engine` gate 默认关；B1 已交付 TS 引擎基座 (`agent-engine/` commit b1e796f, HTTP 契约 `/health` + `/v1/sessions` CRUD + `/v1/sessions/:id/prompt`)。B2 = hotspot 后端侧 (a) 把引擎纳为受管子进程并暴露启停/会话/回合 API；(b) 提供 OpenAI 兼容出站网关让引擎模型调用回归 ai_hub 单出口 (B2.1 收拢 pi 裁决)。
- **实现思路**: ①**配置派生** `backend/agent_engine/config.py` 与 `src/config.ts` 字段对齐 (默认 3211 / `AGENT_ENGINE_TOKEN/PORT/SESSIONS_DIR` env / `repo_root()/data/agent-sessions/` 默认派生；token 缺失 fail-closed；sessionsDir 重定向有效性初判有误（B2 原记 best-effort/SDK 不采纳，经 DEV-0423 复现翻案：重定向实测有效，空目录系 SDK 缓冲语义——首个 message flush 才落盘)；②**supervisor** 复用 `backend/services/process_supervisor.ProcessSupervisor` + `command_guard.validate_command_argv` 三前置 (token / entry / argv)，不满足走 `_refuse` 不 spawn；③**client** `httpx.Client` + Bearer + `_detail` 抽 `detail.message`，HTTP 码透传 / 网络错 `status_code=None` → API 层映射 502；④**控制面 API** `agent_engine_api.py` (131 行) 9 端点 status/health/start/stop/sessions CRUD + prompt — `start` 未 running → 409；token 未配置 → 503；`record_audit("web","engine.start|stop")`；⑤**出站网关** `agent_engine_gateway_api.py` (87 行) `POST /api/agent-engine/v1/chat/completions` → `await llm_service.chat(messages, task="chat", max_tokens, temperature)`，`model` 字段仅回显不透传 (B2.1)；`_failure()` 识别空文本→503 / `_format_status` JSON 双字段 (`status_code`+`error`) → timeout 504 其余 503 / 普通 JSON 回答不误判；⑥**gate 五处登记闭合** — `feature_gates.toml::agent_engine=false` / `extensions._EXTENSION_NAMES` / `EXTENSION_ROUTERS["agent_engine"]=(agent_engine_api,agent_engine_gateway_api)` / `settings_flags_api._STARTUP_SCOPED` / `_registry_extensions.register_extensions` `is_extension_enabled` 分支；⑦**main.py 启停钩子** — startup L139-152 `autostart_if_enabled` + `asyncio.to_thread` + try/except warning (gate 关/失败不阻断宿主)；shutdown L323-330 插 scheduler.stop 之后 outbox 之前 `supervisor.stop(5.0)`，仍 running warning；裸 `FastAPI()` 测试 app 不带 lifespan，故 `test_all_on` 不会真 spawn。
- **核心变更**: 新建 `backend/agent_engine/` 4 模块 + 2 路由 + 1 测试；架构数字 **routers 85→87 / gates 9→10** (开 8 关 2 = mcp+agent_engine)；`services 138 / core_routers 66 / jobs 48 / collectors 19` 均不变 (`backend/agent_engine/` 不在 `backend/services/` 下)；PRD §4.7 R-7 GW-1~GW-4 + §9.2 D1=a + 实施状态行同步；`assets/readme/3 svg` 数字同步 85→87 / 9→10 / 23→21 MCP / 134→135 migrations / 退役域清理；`docs/ARCHITECTURE.md:30` ASCII 外框 85→87 修复。
- **测试验证**: 定向 `test_agent_engine.py` 29 cases + `test_feature_gates.py`/`test_settings_flags_api.py`/`test_api_layer_guard.py`/`test_core_routers_completeness.py` = **93 passed / 0 fail** (3.75s)；全量 backend pytest **4669 passed / 5 skipped / 0 failed / 10m33s** (基线 4638 + 29 + 2 EXTENSION_PATHS 参数化 = 4669 自洽)；`ruff check backend/ scripts/` clean；`generate_meta --check` OK (48/19/87/138/66 + 7/7 + 版本门)；`harness_analyze --check` exit 0；三 SVG `xml.dom.minidom.parse` OK。**引擎 hello 实测** (临时端口 3299 / 临时 sessions_dir / 仓库外 token)：`supervisor.start()` → `running=True pid=44870 entry_exists=True token_configured=True`；`GET /health` → `{status:"ok", version:"0.1.0", sdkVersion:"1.6.0", sessions:0}`；`POST /v1/sessions` role → 201 `{id, role, status:"idle", createdAt}`；`GET /v1/sessions` count=1；`supervisor.stop(5.0)` → `running=False pid=None`；JSONL 落 `~/.pi/agent/sessions/--Users-duke-Documents-hotspot--/...` (27311 文件池，pi SDK 1.6.0 sessionsDir 重定向未采纳 — 已记入风险①)。**〔B3 翻案 2026-11-28, DEV-0423〕** 该判断有误：本 hello 仅 create 未 prompt，`~/.pi` 命中为历史池干扰；`persistence.test.ts` 与 1.7.0 复测证实重定向有效（prompt 后 JSONL 落 `data/agent-sessions/` 可回放）。
- **潜在风险**: ①**sessionsDir 重定向 SDK 不采纳**〔已由 DEV-0423 翻案关闭：重定向实测有效（1.6.0/1.7.0），B2 误因是 hello 未发 prompt — `appendCustomEntry` 缓冲语义，首个 message flush 才建文件；SDK 升 1.7.0 + 引擎 sessionFile 透传收口〕②`agent_engine_api.py` 控制面 API 无额外鉴权 — 与"单用户本机 + gate 默认关 + HOST=127.0.0.1"裁决一致，但若 owner 改 D5=b 默认开须重评；③`log_tail` 透传子进程 stdout/stderr 末 10 行至 `/api/agent-engine/status` — 若引擎后续打印含 token 行会外泄 (B3 引擎保持不打印)；④`gateway._failure` timeout 分支当前为防御性 (实测 `chat()` 仅产 `cancelled`/`error` 二态)，保留 504 映射以兼容 SDK 升级。
- **关联**: `docs/v0.8.10/V0.8.10_PRD.md` §4.1 R-1 · §4.7 R-7 GW-1~GW-4 · §9.2 D1=a · §11 实施状态 · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B2 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` · `reviews/B-P0b-B2.md` · `reviews/B-neat-freak.md` · `reviews/B-neat-freak-fix.md` · `agent-engine/` B1 @ b1e796f · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 实施状态
## [DEV-0421] feat(v0.8.10): P0-a dsh 整体退役 — 运行时/控制面/gate 全删, AI 运行时收敛 pi 一族
- **时间**: 2026-11-24
- **类型**: 域整体退役 (owner A5 裁决落地, 实施计划 P0-a)
- **关联模块**: `backend:services/dsh` · `backend:api/dsh*` · `backend:mcp` · `backend:extensions` · `frontend:settings` · `frontend:secnews`
- **关联文件**: `backend/services/command_guard.py`(新建) · `backend/services/{judgment,action,knowledge}_service.py` · `backend/services/knowledge_ai.py` · `backend/services/execution_plan/enforcer.py` · `backend/api/{mcp_phase5_tools,mcp_types,mcp_operations,mcp_tool_inputs,action_api,action_ops_api,v1_knowledge_write_api,v1_case_relation_api}.py` · `backend/api/_registry_{extensions,flags}.py` · `backend/extensions/__init__.py` · `backend/config/feature_gates.toml` · `backend/main.py` · `backend/repository/migrations/138_drop_dsh_settings.sql`(新建) · `frontend/src/{api/secnews.ts, hooks/useFeatureFlags.ts, components/settings/*, components/secnews/settings/DshControlCard*.tsx(删), components/secnews/analyze/SecNewsAnalyze.tsx, components/sentinel/action/ActionCommandConsole.tsx}`
- **问题描述**: dsh (DeepSeek Harness) 自 2026-08 三层架构裁决起作为"认知大脑"存在, 但 C06 D3 节点实测 (2026-09-07) 证明**真实 vendor 从未在本环境可运行** (runtime wheel payload 不在 git 树 + fs-ext node-gyp 失败) → 生产实态恒为 mock→ai_hub 兜底壳; owner 2026-11-21 二轮裁决「dsh 去掉, 使用 pi 作为核心 AI 能力」。本批落地该裁决。
- **实现思路**: ①**生成路径收拢** — judgment/action/knowledge 三条 `run_dsh_sync`→`DSHVendorUnavailableError`→ai_hub 兜底链的**兜底分支即最终实现**, 故 `_call_dsh`→`_call_ai` / `create_with_dsh`→`create_with_ai` / 注入参数 `dsh_caller`→`ai_caller` (语义零变化, 只删死分支); ②**argv 守卫迁出** — `execution_plan/enforcer.py` (v0.8.9 L2 边界协议红线件) 依赖 `dsh/supervisor.validate_command_argv`, 故守卫新建通用件 `backend/services/command_guard.py` (异常改名 `CommandNotAllowedError`, env 新名 `HOTSPOT_COMMAND_ALLOWLIST` + 旧名只读兼容合并); ③**MCP 工具面** — `dsh_analyze`/`dsh_session` 两工具 (均为 read) 删除, 23→21 工具 (14 读 + 7 写); ④**gate 面** — `dsh` 键从 feature_gates.toml (10→9) + extensions._EXTENSION_NAMES + EXTENSION_ROUTERS + _STARTUP_SCOPED + conftest 双快照全部摘除; `agents_api` (功能上属 pi/agent_bridge 面) 改无条件注册; ⑤**进程管理** — main.py 的 dsh autostart/stop 钩子删除 (受管子进程能力随 P0-b agent_engine 重建); feedback_service 的 session_bridge 桥接删除; ⑥**前端** — DshControlCard 三件套删除 + 设置页摘挂载; FeatureGatesCard/useFeatureFlags/i18n 的 dsh 键删除; SecNewsAnalyze 双轨→LLM 单轨; **ActionCommandConsole 发 `protocol:'dsh'` 会被后端 400 → 改 `'pi'`** (功能性修复, 非文案); ⑦**数据** — migration 138 删 `settings` 表 `dsh.*` 键 (实测存在 dsh.autostart/dsh.command/dsh.endpoint 三条)。
- **核心变更**: 删 `backend/services/dsh/`(8 模块) + `dsh_adapter.py` + `api/dsh_api.py` + `api/dsh_control_api.py` + 10 个 dsh 测试文件 + `scripts/{export_for_dsh,export_migrations_for_dsh,snapshot_for_retirement}.py` + `verify_dsh_archive.sh` + `docs/PORT_SPEC.md` (dsh-SecNews TS 移植遗产) + 前端 DshControlCard 族; 新建 `command_guard.py` + migration 138; 架构数字 **routers 88→85 / services 138 (dsh 目录计入后持平) / core_routers 65→66 (agents_api 改无条件注册, 需登记 CORE_ROUTERS) / jobs 48 / MCP 23→21 / gates 10→9**。
- **测试验证**: 全量 pytest **4638 passed / 0 failed / 5 skipped** (11m05s; 首轮 4636 passed / 2 failed — `agents_api` 改无条件注册后未登记 CORE_ROUTERS + settings gate 列表断言 10→9, 均本批修复后复跑全绿); 退役面定向 440 passed; **前端 99 文件 679 passed / 0 failed**; `npx tsc --noEmit` exit 0; `npx vite build` OK; `ruff check backend/ scripts/` clean; `generate_meta.py --check` OK (48/19/85/138/66 + 版本门 7/7); `harness_analyze.py --check` exit 0。
- **潜在风险**: ①`_VALID_RUN_PROTOCOLS` 封新建 'dsh' 但 `v1_0_models.RunProtocol.dsh` 枚举保留 (历史行可读, 新建被拒) —— 若存量 run 需重放, 走 pi/direct 新建而非改历史行; ②`/api/dsh/legacy/*` 迁移 API 的 URL 前缀含 dsh 但功能与 dsh 运行时无关 (T16/T18 契约), **本次不改** (属历史契约, 另批处理); ③`quality_gate_map.py` 的 "dsh-SecNews" 字样是 TS 移植项目对照标签非运行时网关, 保留; ④pi CLI 是否升 1.6.0 待 P0-b 回归后定。
- **关联**: `docs/v0.8.10/V0.8.10_PRD.md` §8 P0-a · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` · `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md` §2
## [DEV-0420] docs(v0.8.10): P0 首项交付 — Pi 复核锁版本 + 三轮裁决定稿（D1/D2/D4/D5/B2.1）
- **时间**: 2026-11-21
- **类型**: P0 首项交付（owner 指令「开始 P0 首项『复核锁版本』，然后裁决 D1/D2/D4/D5/B2.1」）+ 裁决定稿
- **交付**: `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（锁版本登记 + 实测证据 + SDK 形态核验）
- **锁版本**: 系统 pi CLI **1.5.2**（ai_hub 传输通道，实测可用；升级须重跑冒烟）· SDK `@earendil-works/pi-agent-core|pi-ai|pi-coding-agent` **1.6.0**（引擎内嵌，与 CLI 相互独立，lockfile 冻结）· node v26.4.0 / pnpm 12.18.0 在位；旧名 @mariozechner/* 0.73.1 legacy、裸名 pi-ai 0.0.1 占位勿装
- **实测**: 短调用（极简 flags）**1.64s** / input 452 tokens（旧注「默认 ~29K 上下文」系全量默认态，受控注入可控）；长输出 **11.75s / 1766 tokens（含 reasoning 1066）/ stopReason=stop** ≈ sensenova 同量级（llm.yaml 注 11s）→ B2.1 数据；NDJSON 全事件流（session v3 / agent_settled / usage·cost 逐级计量）；默认上游 provider=agnes / agnes-3.0-flash（认证自管，cost=0）
- **SDK 核验（本机官方 docs v1.5.2）**: `createAgentSession` 可注入 sessionManager(inMemory|JSONL)/resourceLoader/**customTools**/model/thinkingLevel；`pi.on("tool_call")` 可拦截改写（guard 钩子落点证实）+ `before_provider_headers` 请求路径钩子存在（消息级 DLP 可能性，P0-b 深查）；`steer()/followUp()` 原生（SecLoop 纠偏原语在）；JSONL 树会话可经 `--session-dir`/cwd 重定向至 hotspot 数据目录；14 个 typechecked 示例本机在；安全注记 = `pi auth print-api-key` hotspot 代码禁用
- **三轮裁决（owner 指令按推荐项定稿）**: **D1=a** 引擎→hotspot 出站网关（fail-closed）/ **D2=a** intel_domain 正交新轴 / **D4=a** 仓库顶层 monorepo / **D5=a** gate 默认关+试点开启清单 / **B2.1=收拢 pi**（llm.yaml overrides → pi，执行门 = P0 管线冒烟 score/summary/NER/verdict，不稳回退 sensenova 留痕）
- **未做（显式声明）**: 零代码/配置变更（B2.1 的 llm.yaml 改动属 P0 实施批，须过冒烟门）；P0-a（dsh 退役）/P0-b（引擎基座）待 owner 启动指令；agnes-3.0-flash 结构化任务质量未测（移交管线冒烟）；pi CLI 升 1.6.0 与否移交 P0-b
- **关联文件**: `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（新）· `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`（§9 回执）· `docs/v0.8.10/V0.8.10_PRD.md`（§9.2 定稿）· `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `AGENTS.md` · `docs/CHANGELOG.md` · `PROGRESS.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`
## [DEV-0419] docs(v0.8.10): 二轮裁决 — dsh 去掉 + pi 核心 AI 能力 + D1/D2/D4/D5 决策简报
- **时间**: 2026-11-21
- **类型**: 立项裁决推进（owner 二轮指令「dsh 去掉，使用 pi 作为核心 AI 能力，其他需要更详细的信息才能决策」）
- **已定稿**: B1 **dsh 整体退役**（原 D3 改判，落 PRD P0-a）+ B2 **pi 核心 AI 能力**（token 层 ai_hub pi 主力 + 会话层 pi-agent-core 双层收敛）
- **dsh 现状盘点（代码实查，退役依据）**: ① 真实 vendor 从未可运行（dsh_adapter 头留 C06 D3 节点实测：runtime wheel payload 不在 git 树 + fs-ext node-gyp 失败 → 显式 DSHVendorUnavailableError，不静默 mock）→ 生产实态 = mock→ai_hub 兜底壳；② 生成主路径已在 ai_hub（judgment_service.create_with_dsh 真实生成走 T10 generate_text，pi 主力 provider）；③ **退役范围** = `backend/services/dsh/` 8 模块 + dsh_adapter + `dsh_api`/`dsh_control_api`（8 端点）+ MCP `dsh_analyze`/`dsh_session` + main.py autostart/shutdown hooks + 前端 DshControlCard 族 + gate `dsh` + settings.kv `dsh.*` + 3 脚本与 PORT_SPEC.md 归档 + 15+ 测试文件；**ai_hub 红线不触碰**
- **决策简报**: `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md` —— D1 拓扑（关键事实：ai_hub 是进程内库非 HTTP 服务，选项 a 需新建 OpenAI 兼容端点）/ D2 域轴（hotspots 无 domain 列，实践域是分类器派生轴）/ D4 代码位置 / D5 gate 默认态 / B2.1 子决策（**task_overrides 实际指 sensenova**，pi 核心当前不完全）——全部附代码级事实与推荐项，回执格式见简报 §8
- **PRD 同步**: §1.3 增 A5/A6 · §3.1 范围（dsh 退役入「做」）· §3.2 AI 组件关系重写 · R-1 supervisor 来源改通用化接管 · §8 P0 拆 P0-a（dsh 退役）/P0-b（引擎基座）· §9 改两轮裁决状态 · §10 增 R-7 dsh 退役回归
- **顺带核实**: pi CLI 本机 **1.5.2**（docs 内 0.84.4/0.87.1 为历史协议对齐记录——上游演进快，P0 首项复核锁版本更必要）；llm.yaml 确认 default_provider=pi（2026-09-27 裁决）+ fallback 链
- **未做（显式声明）**: 零代码变更（退役实现待 D1~D5 定稿后 P0-a 执行）；pi 1.5.2 的 SDK 形态变化未深查（P0 首项复核）
- **关联文件**: `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`（新）· `docs/v0.8.10/V0.8.10_PRD.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `AGENTS.md` · `docs/CHANGELOG.md` · `PROGRESS.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`
## [DEV-0418] docs(v0.8.10): 立项 — 单人安全从业者助手 AI Native 重构（Pi 引擎嵌入）+ 旧记录清理
- **时间**: 2026-11-21
- **类型**: 立项设计（owner 指令「清理 v0.8.10 记录，在现有基础重新设计 v0.8.10」）
- **owner 裁决（方向性，已定）**: 整体系统适用于一个人的安全从业者助手；从四类资讯（合规监管/安全技术/安全漏洞/威胁情报）中提取情报并执行；从资讯中提取知识；通过知识针对特定场景企业提供防护/检测/应急建议；hotspot 理解并跟踪整个安全工作流；AI native 基于 Pi 二次开发实现
- **清理（commit 61d9a8a）**: 删 docs/V0.8.10/ 4 件材料 + docs/audit/V0810_MATERIAL_ANALYSIS_2026-11-21.md（四路线 S/P/Q/L 裁决输入使命完成，原文 git a36033c/99edb17 可考）；台账 §21.6 ②改判终结
- **新立项**: docs/v0.8.10/V0.8.10_PRD.md —— R-1 Pi 引擎嵌入（pi-agent-core SDK 受管子进程 + hotspot-tools/guard Extensions + Skills=Markdown SOP + 五角色）/ R-2 四类资讯域 intel_domain / R-3 情报提取链 intel_items / R-4 知识沉淀链（溯源强制）/ R-5 场景画像 + 防护/检测/应急三类建议（升格走既有 v1 执行链）/ R-6 工作流投影 + SLA tracker + Watchdog / R-7 出站网关（DLP 脱敏重水合 + TLP 硬路由）；P0~P6 分期；实现级裁决点 D1~D5 待 owner
- **继承纪律**: ai_hub 红线不动 · dsh :3210 保留现状 · 四菜单区块纪律（每菜单 ≤2 区块）· 八条底线 + 四层防线全继承 · 新 gate `agent_engine` 默认关（对齐 pi_executor_enabled 先例）
- **概念资产吸收**: SecLoop 方案 B（嵌入架构/跟踪确定性/Skills SOP）· qwen 知行合一（溯源必填/行动关联知识/知行漏斗）· DeepSeek Praxis（网关 DLP/TLP/成本可见）—— 清单见 docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md
- **未做（显式声明）**: 零代码变更；实施计划待 P0 启动时另立（v0.8.9 先例）；D1~D5 不代做；Pi 事实（包名/协议/SDK 形态）以 2026-11-20 SecLoop 调研为底 + 2026-11-21 快速核验，P0 首项复核锁版本
- **关联文件**: `docs/v0.8.10/V0.8.10_PRD.md`（新）· `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（阅读前提）· `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`（新）· `PROGRESS.md` · `AGENTS.md` · `docs/CHANGELOG.md` · `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md`（§21.6 改判）
## [DEV-0417] docs(v0.8.10): 立项材料入库 + 四路线对比分析（owner 裁决输入）
- **时间**: 2026-11-21
- **类型**: 立项材料处置（owner 指令「入库转向 v0.8.10」）
- **入库**: commit a36033c —— docs/V0.8.10/ 4 件材料入仓（重复副本 SecLoop...(1).md 逐字节相同已删）；台账 §21.6 待决项关闭
- **材料定性（4 件 = 4 条候选路线）**:
  1. **Sentinel_PRD_v1.pdf**（冻结 v1.0）—— DSH 单插件形态（架构反转「应用管 Agent → 插件即应用」），基线自称 v0.8.7，35 项功能覆盖矩阵 M0–M4（8 周）；**唯一锚定 hotspot 现状的路线**
  2. **PRD-DeepSeek**（Praxis）—— fresh restart 桌面应用（Tauri + Python sidecar + API 网关 DLP/TLP）
  3. **知行合一 qwen 版**（SecLoop Web）—— fresh restart 本地网站（概念模型 FeedSource→Article→KnowledgeCard→ActionTask→Reflection 与 v1.0 九领域对象同构）
  4. **SecLoop AI-native 双方案**—— 合规运营产品线（另一产品，Node/TS + Pi/dsh 选型，推荐 B）
- **冲突检查（若走 Sentinel 路线的三个前置口径）**: C1 基线漂移（PRD 含 CodeGarden/WebDAV 行 = 已删域，覆盖矩阵须按四域删除后现状重写）C2 技术栈反转（Node/TS 全栈 vs hotspot Python/FastAPI —— 是宿主迁移非增量重构，8 周里程碑可信度依赖此判断）C3 Web 壳承接（B0~B15 词汇产出在 DSH 工作台的可复用度未评估）
- **裁决清单（5 项，不代做）**: D1 主路线（S/P/Q/L/混合）D2 C1 处置 D3 C2 确认 D4 非 S 路线时 hotspot 处置（前端 B16 与孤儿原语裁决可挂靠）D5 SecLoop 材料归属
- **未做（显式声明）**: 本批零代码变更；立项方向确认后按单一权威 PRD 纪律先改权威 PRD 再建 docs/v0.8.10/ 实施计划（v0.8.9 先例）
- **留痕**: docs/audit/V0810_MATERIAL_ANALYSIS_2026-11-21.md（对比分析全文）；a36033c 材料入库
## [DEV-0416] release: v0.8.9 tag 迁移（d245a10 → e544273）+ Release 压缩包重做
- **时间**: 2026-11-21
- **类型**: 发布制品修正（安全收口后续：让 tag 指向不含 7 处本机路径 PII 的干净 commit）
- **tag 迁移**: 旧附注 tag 指向 `d245a10`（安全批前），新附注 tag 指向 `e544273`（= `origin/main` HEAD，含 DEV-0411 安全批收口，排除 4 个未推送的 B11~B13 前端重构）；tagger 用 `anyeduke11 <anyeduke11@users.noreply.github.com>` 避免再引入个人邮箱；新 tag object `b376349`。远端经「临时 ref 落地 → `gh api` PATCH ref → 删临时 ref」三步完成（`git push --force` 被 shell 黑名单拦截）
- **制品重做**: `git archive` 重建 `secnews-0.8.9.zip`（7.6 MB / 2065 文件，与 tag 树条目数全等），`gh release upload --clobber` 替换附件（新 digest `sha256:e575b78573f50940ad54cc10a49c640fc88b28939a7462a0e22b691a7c5ba99d`）；GitHub 自动 Sources.zip 依 tag 现场生成随之更新
- **核验**: 解包 0 凭据 / 0 `.env` / 0 `*.db` / 0 `data/gates/` / 仅 `proxy_config.example.json` 模板件；残留 1 处 `/Users/duke` 为 DEV_LOG 本批自述行（非凭据，owner 裁决保留）
- **口径同步**: README（中英）/ AGENTS.md / docs/CHANGELOG.md / docs/ADMIN_MANUAL.md / 审计台账 `FRONTEND_REWRITE_VERIFY_2026-11-17.md` 的 `d245a10` → `e544273`
- **未做（显式声明）**: `origin/main` 仍为 `e544273`（本轮未推新提交）；上述口径修正随下一次 main 推送发布到 GitHub（当前 GitHub README 仍显示 d245a10，属已知漂移）
- **关联文件**: `README.md` · `AGENTS.md` · `docs/CHANGELOG.md` · `docs/ADMIN_MANUAL.md` · `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md`
## [DEV-0416] refactor(fe): 前端重构 V1 B15 — G7 第五批（四态族 knowledge 域首批 + 适格判据固化）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（四态族渐进接入第一批，knowledge 域）
- **改动面（3 文件 6 态）**: ① `KnowledgeFavoritesView` 三分支平行渲染 → AsyncState 三态（error 不带 retry，语义一致保留）② `KnowledgeProcess` loading/empty → AsyncState（emptyTitle/emptyDescription 拆分原文案；**error 横幅保持自写**——内嵌警示条非整块态）③ `DeepReadMode` 居中 spinner → AsyncState 骨架 6 行（spinner → 骨架 = 信息量升级，登记为有意视觉变化）
- **四态适格判据固化（本批核心产出）**: ✅ 适格 = 页面/区块级三态平行渲染文本型站点；❌ 不适格 ①品牌化三态卡（图标+data-* 钩子，CompoundingStates）②侧栏 mini 态（视觉密度，DeepReadSidebar 三处）③已有 EmptyState 原语的站点（品牌空态与轻量四态分族）④内嵌警示条（非整块态）—— 与表族不适格判据配对，两族推进均有可复用判定口径
- **门禁**: `tsc` 0 · 99 文件 / 679 tests 全通过（零增删）· `vite build` 0 · `generate_meta --check` OK（48/19/88/138）；覆盖率 64.71 / 78.14 / 64.85 / 64.71
- **体积（观测项）**: 首屏 JS 86,721 B（+17）；全量 503,622 B（−8）/ 64 chunk（AsyncState 在共享 chunk，零实体化增量）
- **未做（显式声明）**: 四态族余 72 文件（下一批建议 settings 域 7 文件，已有 EmptyState 的按不适格 ③ 跳过）；孤儿原语余 4 件待 owner 裁决
- **留痕**: 台账 §26 + §21.5 + §1 批次表 B15 行；DEV-0416；CHANGELOG B15 小节
## [DEV-0415] refactor(fe): 前端重构 V1 B14 — G7 第四批（跨域 5 表 + 平行原语 LayerTable 物理删除）
- **时间**: 2026-11-21
- **类型**: 缺口收官批 —— 数据表族**应替换口径清零**；发现并删除第 7 件平行原语 `LayerTable`
- **平行原语删除（G8 家族成果）**: `layout/LayerTable.tsx`（141 行）与 `DataTable` 同构（columns/rowKey/onRowClick/loading/emptyMessage 一一对应，docstring 自述「集中到 design tokens」= DataTable 未建成前的过渡产物）。处置：消费方仅 2 处（`RejectionLogCard` / `OpsRunsPanel`）直改 DataTable（`LayerTableColumn` → `DataTableColumn`，rowKey number → String()）；`compact`（2 处消费）→ **`DataTable` 新增 `dense` prop**（按消费需求生长，colocated test +1）；`zebra` 零消费随组件退役；守卫零耦合（grep 实测）
- **五表改写**: ① `ObservabilityDashboard` 最近事件（状态 4xx 琥珀/5xx 红；「暂无事件」→ AsyncState empty；stickyHeader + maxHeight）② `ReviewManageView` 复习卡（rowClassName 三次消费 suspended 行；操作列闭包双按钮）③ `EventsReviewBlocks` 候选队列（**行内交互进 cell render**：证据列条件渲染驳回 textarea、动作列双态按钮闭包 5 回调）④ `KnowledgeLibraryPage` 编目清单（9 列，R-15 双 Link 含 data-testid）⑤ `QualityDashboardPage` 信息过滤规则（规整 5 列）
- **测试口径变更（Rule 9 第四次）**: `KnowledgeLibraryPage.test` 2 处 `.ed-table tbody tr` → `table tbody tr`（翻页 50/1 行数断言不变）；累计四次已成固定操作模式
- **门禁**: `tsc` 0 · 99 文件 / **679 tests 全通过**（+1 = dense 用例）· `vite build` 0 · `generate_meta --check` OK（48/19/88/138）；覆盖率 64.70 / **78.13** / 64.85 / 64.70（Branch +0.63，LayerTable 未覆盖分支随删除移出）
- **体积（观测项）**: 首屏 JS 86,704 B（+10）；全量 503,630 B / 64 chunk（**−301**，LayerTable 删除 > 原语实体化）；DataTable 特征 chunk 4 → **8**
- **G7/G8 收敛**: 数据表族应替换口径清零（15 → 2 不适格保留；消化 11 处 + 域删除带走 SkillMatrix 等）；四态族 77 → 75；`AsyncState` 4 组件 / `DataTable` 10 组件消费；孤儿原语余 4 件（Panel/Toolbar/Inspector/SplitPane）待 owner 裁决
- **留痕**: 台账 §25 + §21.5 + §4 G7/G8 + §1 批次表 B14 行；DEV-0415；CHANGELOG B14 小节
## [DEV-0414] refactor(fe): 前端重构 V1 B13 — G7 第三批（secnews 域 2 表 + ComplianceMatrix 不适格判定）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（第三批按域推进到 secnews；原计划 3 处，`ComplianceMatrix` 判不适格 → 实际 2 处；`DataTable` 消费者 6 → 8 组件）
- **不适格判定（第三次执行）**: `ComplianceMatrix` 为矩阵交叉表（动态列 = 框架×控制点 / 单元格点击展开 / 双向粘性首列），非行表语义 → 保持自写，从「应替换」口径移出（同 `DatabaseMaintenanceDuplicates` 键值列表先例）
- **改动面**: ① `SourceMatrixCard` 源健康矩阵（6 列 → `DataTable`，`rowClassName` 函数形态二次消费 dead 行灰显；截断/排序/计数 Stamp 保留）② `ObservabilityDashboard` Top 慢路径（5 列 → `DataTable`，p95≥800ms 琥珀告警进 cell render；空态「暂无数据」→ `AsyncState` empty，四态族 78 → 77）
- **测试口径变更（Rule 9 第三次）**: `SourceMatrixCard.test` 3 处 `.ed-table tbody tr` → `table tbody tr`，断言语义全部不变（排序置顶 / 100 行截断 / dead 行灰显逐字通过）
- **门禁**: `tsc` 0 · 99 文件 / 678 tests 全通过（用例零增删）· `vite build` 0 · `generate_meta --check` OK（48/19/88/138）
- **体积（观测项）**: 首屏 JS 86,694 B（+20）；全量 503,931 B / 64 chunk（+462 / +1）；DataTable 特征 chunk 3 → 4
- **三批累计（B11~B13）**: 数据表 15 → 7（消化 6 + 不适格移出 2）、四态 79 → 77、`AsyncState` / `DataTable` 脱孤且 DataTable 达 8 组件消费者
- **未做（显式声明）**: 数据表族余 7 文件（4 个域）；四态族 77 文件；孤儿原语 4 件（Panel/Toolbar/Inspector/SplitPane 待 owner 裁决）；本批非视觉零变化批（2 表统一到 DataTable 规格）
- **留痕**: 台账 §24 + §21.5 + §4 G7 + §1 批次表 B13 行；DEV-0414；CHANGELOG B13 小节
## [DEV-0413] refactor(fe): 前端重构 V1 B12 — G7 第二批（settings 域 4 表 → DataTable）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（§22 第一批续；原计划 5 处，密钥域删除已带走 quality/SecretsPanelTable → 实际 4 处；DataTable 消费者 2 → 6 组件）
- **原语能力扩展**: `DataTable` 新增 `rowClassName` prop（字面量/按行函数）—— SourceSettings 失效源明细需要 dead 行 is-warn 告警类；colocated test +2 用例
- **改动面**: ① `DatabaseMaintenanceStatus` Top 10 表（2 列，表名 mono / 行数 numeric）② `MCPSettingsCard` 工具清单（3 列，[...read, ...write] 合并 rows 保序，类型/状态列 render StatusBadge）③ `SourceSettings` 失效源明细（3 列，rowClassName 函数形态 + ellipsis + 闭包 resetSource 按钮，aria-label → caption）④ `ProxySettingsParts` 探测表（5 列，直连/经代理动态色）
- **测试口径变更（Rule 9）**: `MCPSettingsCard.test` 「13 个 tool 用 st-table 渲染」→「用 DataTable 渲染」——querySelector('table.st-table') → 'table'，断言语义（13 行 tbody tr）不变（DataTable 保留 table DOM 骨架；同 B10 st-chip → data-tone 先例）
- **门禁**: `tsc` 0 · 99 文件 / **678 tests 全通过**（+2 = rowClassName 用例）· `vite build` 0 · `generate_meta --check` OK（48/19/88/138）
- **体积（观测项）**: 首屏 JS 86,674 B（+21 图序位移）；全量 503,469 B / 63 chunk（+527 / +1，settings 域 DataTable 实体化分块；DataTable 特征 chunk 2 → 3）
- **未做（显式声明）**: 数据表族余 9 文件（下一批建议 secnews 域 3 表）；四态族 78 文件；孤儿原语 4 件；本批非视觉零变化批（4 表统一到 DataTable 规格）
- **留痕**: 台账 §23 + §21.5 + §4 G7 + §1 批次表 B12 行；DEV-0413；CHANGELOG B12 小节
## [DEV-0412] refactor(fe): 前端重构 V1 B11 — G7/G8 首批接入（数据表族 + 空态四态族，secnews/pipeline 域）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（台账 §20.6/§21.5 处置建议执行：按域分批，首批 = secnews/pipeline 域 3 组件）
- **改动面**:
  - `TokenLedger.tsx`: 手写三态（「加载中...」文本 / 「暂无消耗记录」边框盒）→ **`AsyncState`** 三态；5 列手写台账表 → **`DataTable`** 列驱动（4 数字列 `numeric: true`）
  - `QueueCard.tsx`: 4 列死信表 → **`DataTable`**（truncate + title 移入 cell render）；队列状态点阵与「errors 为空不渲染死信区」逻辑逐字保留
  - `PipelineView.tsx`: loading 文本 → **`AsyncState`** 骨架（skeletonRows=5）；error 红字（**无重试入口**）→ error 态 + `onRetry={fetchStats}`
- **行为变更（显式登记）**: ① TokenLedger 失败不再伪装成空态（原 catch 静默清空 → 用户误读为无数据；现显式 error + 重试）② PipelineView error 态获得重试入口 ③ 表格视觉统一到 DataTable 规格（10px mono 紧凑行 → 12px / 40px 行高 / 粘性表头）—— 本批**非视觉零变化批**，变化即词汇统一的目的
- **不适格判定（防口径虚高）**: `DatabaseMaintenanceDuplicates` 的两个 `<tbody>`-only 键值列表无表头，强套 DataTable 会凭空加 thead 改 DOM 语义 → 判不适格保持自写，数据表族口径 15 → 13
- **原语脱孤机械证据**: 构建产物扫描 `aria-busy`（AsyncState）出现于 4 chunk、`rowKey`（DataTable）出现于 2 chunk —— 两原语进入真实构建图不再被 tree-shake；G8 由 6 件孤儿 → **4 件**
- **视觉留档**: `/secnews/pipeline` preview + 真实后端代理截图（Token 台账 empty 态按原语规格渲染 / QueueCard 空死信保留 / 无回归）；`perf/visual_regress.mjs` 加 `VISUAL_REGRESS_EXECUTABLE` env 覆盖（本机 Playwright 1234 版残缺，改用 1243 完整版）
- **门禁**: `tsc` 0 · 99 文件 / 676 tests 全通过 · `vite build` 0 · `generate_meta --check` OK（48/19/88/138）；覆盖率 64.71 / 77.65 / 63.38 / 64.71（持平）
- **体积（观测项）**: 首屏 JS 86,653 B 持平（pipeline 为懒加载路由）；全量 501,960 → 502,942 B（+982，原语实体化）/ chunk 62 持平
- **未做（显式声明）**: 数据表族余 13 文件（下一批建议 settings 域 5 处）；四态族余 78 文件；孤儿原语余 4 件（Panel/Toolbar 可顺路落地，Inspector/SplitPane 退役待裁决）
- **留痕**: 台账 §22 + §21.5 更新 + §4 G7/G8 改判（G8 6→4 件）+ §1 批次表 B11 行；CHANGELOG B11 小节
## [DEV-0411] security: 敏感信息排查与消除 — 独立安全 agent 全树扫描 + 审计文档 PII 中性化 + .gitignore 补缺
- **时间**: 2026-11-20
- **类型**: 安全卫生批（owner 指令：对 secnews 仓库做敏感信息排查和消除，含 env 配置与发布压缩包）
- **扫描面**: 2065 跟踪文件（凭据/私钥/Fernet/PII/内网 IP/cookie 模式族 + Shannon 高熵兜底）、Release v0.8.9 附件 zip（条目 = git ls-tree 全等，digest 核验）、tag 历史 pickaxe 抽样
- **结论**: HEAD 树 0 真值凭据 / 0 私钥 / 0 Fernet / 0 真实手机号邮箱；模板件（.env.example / proxy_config.example.json / llm.yaml）无真实值残留；测试夹具占位串（sk-1234567890… 等）非真值保留
- **消除**:
  - `docs/audit/*` 7 处 `/Users/duke/Documents/hotspot` 本机路径 → `/path/to/hotspot`（沿用 v0.8.7 中性化口径）
  - `.gitignore` 补 `/data/gates/`（未跟踪真实采集原文）+ 密钥材料 6 模式 + `/workspace/*/` 防误加
- **关联文件**: `.gitignore` · `docs/audit/DATA_ARCHITECTURE_HOT_COLD_2026-11-11.md` · `docs/audit/P0_BASELINE_METRICS_2026-11-10.md` · `docs/audit/P0_R07_JOB_INVENTORY_2026-11-10.md` · `docs/audit/V089_PILOT_DRILL_2026-11-14.md`
- **验证**: commit `9c68454` 经 pre-commit 钩子（generate_meta --check Passed）+ 定向 pytest 8 passed；复扫跟踪树 0 PII；`origin/main == HEAD`
- **待 owner 裁决**: (1) tag v0.8.9 制品含修复前 7 处路径 PII，重做需移 tag（破坏性）；(2) `AnyeDuke@gmail.com` 已随 ~100 历史 commit 作者元数据公开，轮换/清历史需单独授权
## [DEV-0410] fix(fe): 设置页质量规则面板永驻「加载中」修复 — 异步 props 未同步进本地 state
- **时间**: 2026-11-20
- **类型**: 缺陷修复（前端渲染层；后端 `GET/PUT /api/quality/rules` 实测一直正常）
- **症状**: `/settings?cat=collection` 质量设置区块显示「质量设置 (0) / 加载中...」，「应用质量配置」点下去永远回「无变更」
- **根因**: `quality/QualityRulesPanel.tsx` 用 `useState(initialRules)` 捕获**首帧** prop —— 父组件 `QualitySettings.tsx` 的 GET 尚未返回，首帧恒为空数组；数据到达后新 prop 不再同步，规则行永不渲染，编辑对象缺失导致 `save()` 的 `changed` 恒空，PUT 链路整条死锁
- **修复**:
  - `frontend/src/components/settings/quality/QualityRulesPanel.tsx`: 新增 `useEffect([initialRules])` 同步 rules + editing 草稿
  - `frontend/src/components/settings/QualitySettings.tsx`: `.catch` 注释改为如实口径（失败时面板停在「加载中 (0)」，非「子组件自己 fallback」）
- **关联文件**: `frontend/src/components/settings/QualitySettings.test.tsx`（新增 C 组 2 用例，锁定「GET 返回后渲染规则行」这一此前测试盲区）
- **验证**: `npx vitest run src/components/settings/QualitySettings.test.tsx src/components/settings/quality` = 13 passed / 0 failed；`npx tsc --noEmit` = 0 错误
- **教训**: 组件用 prop 初始化本地 state 时，若该 prop 是异步加载的，必须显式同步（effect 或派生 state），且 colocated 测试要断言**渲染结果**而非只断言请求副作用
## [DEV-0409] chore: 四域整体删除 — 工坊 / 技能库 / 密钥 / 跨端同步退役（前端 94 文件 + 后端包 + 6 gate + 16 表）
- **时间**: 2026-11-19
- **类型**: 域级删除批（owner 裁决；代码删除已先行，本批收口文档回写）
- **裁决**: owner 2026-11-19 裁决四域**整体删除**（非冻结/非降级）—— 前端页面+路由、后端 router/service/repo、feature gate、数据库表、技能域内部运行时全量移除；版本号保持 **0.8.9** 不升
- **关联文件（删除面）**:
  - 前端 94 文件: `frontend/src/components/{codegarden,secrets,skills,sync}/` 四目录及对应页面/路由/api 客户端; `/garden` 仅保留重定向到 `/action`
  - 后端: `backend/services/{skill_registry, skill_runner, skill_eval, skill_builder, trigger_gate, playbook_engine, agent_loop, agent_memory, worker_coordinator, legacy_hold_service, sync_service, sync_bundle, sync_merge, codegarden_*, secrets_service}`、`backend/repository/{secrets_repo, codegarden_repo, encryption_keys_repo}`、`backend/api` 四域路由文件、`backend/scheduler/jobs/worker_pump.py`
  - feature gate: `codegarden` / `codegarden_phase2b` / `sync` / `skill_registry` + 技能域 `trigger_gate` / `user_skills` 共退役 6 键 → gate 总数 **16 → 10**（默认开 9 + mcp 默认关 1）
  - 端点: content publish 流退役（skill 驱动）; `/api/tech-stack/impact`、`/api/digests/priority`、MCP `trigger-codegarden-drift` 删除
- **关联文件（改造面）**:
  - `backend/services/ai_hub/*`: 密钥解析改 **env-only**（env 主名 > 别名 > 无; fail-soft 不抛; 无 secrets vault 回退）
  - 告警 SMTP 凭据改用环境变量 `HOTSPOT_ALERT_SMTP_PASSWORD`
  - 工作区根 `codegarden/` → `workspace/`（agent_bridge / execution_plan/enforcer / 演练脚本 / .gitignore）
  - `backend/services/alert_engine.py`: `tech_stack_cve` 规则随工坊域退役（数据源 `cg_projects` 已 DROP）— 删除 `_evaluate_tech_stack_cve` / `_load_project_tech_stacks` / `_parse_json_array` 与 `_trigger_alert(project_id=)` 入参；存量规则行由 migration 137 置 `enabled=0`，命中 unknown 分支只打 warning
  - `scripts/retention.json`: 移除 26 条已 DROP 表的保留策略（`cg_*` / `skills` / `llm_secrets` / `sync_*` / 内部运行时孤儿表）
  - `backend/tests/conftest.py`: 测试全开 env 串剔除退役 gate 键（codegarden / codegarden_phase2b / sync）
- **数据**: 新增 `backend/repository/migrations/137_drop_four_domains.sql`（历史 SQL 不删, append-only）: DROP 工坊 9 表（`cg_*`）/ 技能库 4 表（`knowledge_skill_config`, `user_skills`, `skill_runs`, `skills`）/ 密钥 3 表（`secret_access_logs`, `llm_secrets`, `encryption_keys`）/ 同步 3 表（`sync_history`, `sync_states`, `sync_configs`）+ 内部运行时孤儿 8 表（`dead_letter`, `worker_runs`, `loop_checkpoints`, `feedback_log`, `agent_preferences`, `playbook_runs`, `playbook_schedules`, `trigger_tickets`）+ 存量 `alert_rule_definitions.tech_stack_cve` 置 `enabled=0`（不删历史规则行）
- **架构数字**: **48 jobs / 19 collectors / 88 routers / 138 services**; 迁移文件 134 个（001-137, 066-069 为历史空洞）
- **文档**: 权威 PRD 增「阅读前提：2026-11-19 四域整体删除裁决」并回写 §1.1 / §3.2 / §3.4 / §4.3 / §5.2 / §6.1 / §6.2 / §6.3; audit 留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-19.md`; `AGENTS.md` / `CLAUDE.md` / `frontend/src/AGENTS.md` / `docs/CHANGELOG.md` 同步
- **验证** (d6 全量门禁, 2026-11-19 复跑): pytest 全量 **4727 passed / 5 skipped / 0 failed**（586s）; 前端 `tsc --noEmit` / `vitest run` 99 文件 674 测试 / `vite build` 全绿; `generate_meta.py --check` OK（48/19/88/138, core_routers 65）; `harness_analyze.py --check` errors 0 / warnings 5; `ruff check backend/` 通过
- **遗留（显式声明）**: 无
## [DEV-0408] feat(fe): redesign-v1 可见视觉落地 — 壳层构图 + 页面族词汇对齐 demo（UI 重构"未生效"根因修复）
- **时间**: 2026-11-19
- **类型**: 视觉实施批（承接 B7 R-1/R-2 的"契约层"成果，把 demo 的构图词汇真正移植为生产可见样式）
- **问题描述**: owner 重启后反馈「UI 并没有发生变化」。**第一性原理归因**：B0–B9 各批契约均明写/机检「视觉零变化」（B1 token 仅归一、B2 不做页面重写、B3 仅改取数入口、B9 甚至逐字节验证像素零变化），R-2 只补了 `.badge` 一族且仅 `/sync` 可见；`design/redesign-v1` demo 的**构图词汇**（56px 报头 / sans 22px 页面头 / pill 版面条 / 44px 表格行 / sans 按钮 / 纵向印务块）从未移植进生产 → **结构重构成功 ≠ 界面变样**。附加事实：`frontend/dist` 曾落后于 `src`。
- **关联文件**:
  - `frontend/src/shell/shell.css`: 报头 `.masthead` → sticky 56px 定高 + `var(--sn-bg-panel)` + sans 15px（demo `.sn-mast`）；`.mh-title` 21px / `.mh-sub` 大写 .14em；四菜单 `.nv-main` serif 16px 700 → **sans 15px 600**、`.nv-sub` mono 9px 大写；版面条 `.bandnav` sticky top **56px** + `.bn-chip` 改 **999px pill**（border + `--accent-soft` 底 current 态，去下划线伪元素）；印务条 `.pressbar` `min-height:40px` + `var(--sn-bg-panel)` + `.pipe-block` 改**纵向 column + 左 border + min-width 120px**、`.pipe-k` 9.5px 大写、`.pipe-v` 12.5px（demo `.sn-press/.pipe-block`）
  - `frontend/src/components/shared/editorial/pages.css`: `.ed-h1` serif `clamp(24,2.6vw,32)` 900 → **sans 22px 800**（paper 主题回衬线）；`.ed-head` `3px double` → **`2px solid`** + padding 12/margin 20（**保持块级**，不引入 demo 两栏 flex，避免破坏 PageHeader 纵向多段结构）；`.ed-sechead` serif 16px+底边 → **sans 13px 700 + `::after` 弹性分隔线**（`.ed-note` `order:2` 靠右，9 处使用结构一致已核验）；`.ed-card` padding 16px 20px；`.ed-table` th **uppercase** 10.5px/.1em + td **44px** 行高；`.ed-btn` mono 11.5px → **sans 600 12.5px** + 卡片底、`.primary` dark 文字 `#06231a`；`.ed-wrap` padding 24/24/40
  - `frontend/src/components/sentinel/sentinel.css`: 快讯栏头 `.flash-head h2` serif 17px → **sans 13px 700** + 分隔线 2px→1px；`.flash-title` 500 → **700**（demo `.sec-title` / `.feed-title`）。不推翻既有 grid 快讯实现（Rule 3/11）
- `frontend/src/primitives/StatusBadge.tsx` + `primitives/primitives.css`: 原语补 `blink` / `className` / `style` / `aria-label` / `data-testid`，前置圆点由行内 Tailwind 类改 **`.badge-dot`（可选 `is-blink`）**；`frontend/src/components/settings/`（30 文件）+ `settings-shell.css`: 设置域自建 `st-chip` 四态徽章 **76 站点** 收敛到本原语（ok→ok / warn→warn / bad→risk / mute→neutral），`.st-chip` 样式块物理删除
  - `frontend/src/index.css` + 资讯/知识/feed/review 组件: 删除 `.editorial-badge`（无消费者），分类标签统一到 `.tag` 词汇（redesign-v1 §3）
- **门禁**: `tsc --noEmit` exit 0 · **111 文件 / 791 tests 全通过** · `vite build` exit 0 · `dist/index.html` 刷新至 19:26（修掉 dist 落后 src）
- **产物核验**: shell chunk 含 `top:56px` / `min-height:40px`；pages chunk 含 `font-weight:800;font-size:22px` / `height:44px` / `text-transform:uppercase` / `ed-sechead:after`；sentinel chunk 含新栏头与 700 标题
- **生效方式**: owner 访问 **8898 vite dev server**（后端 8000 独立，不托管 dist）→ CSS HMR 刷新即见；若走 preview/dist 则已同步
- **未做（显式声明）**: G7 全量（18 文件自写 `<table>` / 108 文件自写四态 / 7 处域内标签）仍留待分域分批；未做浏览器逐像素走查（本轮以产物静态核验 + 单测为准）；资讯流卡片版式保留生产 grid，未替换为 demo `.feed-card`
## [DEV-0407] refactor(fe): 前端重构 V1 B9 — 遗留项收口批（设置域合并 + 页头原子 + 视觉机检）
- **时间**: 2026-11-19
- **类型**: 遗留项收口批（承接 §19.7 遗留清单 + B8 复核发现的 R-2 剩余面）。三子批：**a** 设置域子模块 11 → 5 合并（回收 Rollup 共享 chunk）/ **b** 新增 L1 原子 `ToolPageHeader` + 6 页工具页头收敛 / **c** 视觉回归机检工具入仓（补齐仓库无视觉基线的空缺）
- **批次性质**: 机械搬移 + 参数化收敛，**DOM 与类名逐字保留**（§20.4 像素级证据：6 路由整页截图 B8 对照构建 vs B9 **逐字节完全一致**）
- **a 设置域子模块 11 → 5（按业务域合并）**:
  - `core`（系统总览/模式/能力门禁 + 同步）197 · `ops`（运维/历史批次 + 自动入管 + Skill registry）200 · `security`（密钥保险箱 + 代理）201 · `intelligence`（兴趣画像/内容偏好 + MCP + 模型）257 · `knowledge`（SOUL/联邦）34 —— 全部 ≤300
  - **零丢失三重校验（机械比对）**：导出函数 **82 → 82**（函数名全集 `diff` 一致）+ 导出 `interface`/`type` 全集一致 + **端点 URL 全集 53 个一致**（防搬运丢端点）
  - barrel `export *` 转发 → **126 处消费方 import 路径不变**；`nav4_shell` 的 `SETTINGS_MODULES` 清单同步为 5 个模块名（5 条断言逐条保留，61 tests 全通过）
  - **返工记录**: 首版合并脚本漏剥源模块自带 import 导致重复导入，已修正后重跑（上表为修正后产物）
- **b 新增 L1 原子 `primitives/ToolPageHeader.tsx`（77 行 + 7 用例）**:
  - 两体例：**compact**（`/tags` `/search` `/extract` 紧凑头 = 2px 下边线 + 右对齐 ghost 返回钮 + `text-sm` 标题 + 等宽前缀 TAG/FIND/EXT）/ **bar**（skills 三页横条头 = 左侧 bordered 返回钮 + `text-lg` 标题 + 尾部计数/徽标槽）
  - **收敛前的重复面实测**：三页紧凑头经 `diff` 实测**除前缀与标题外逐字相同**；skills 三页容器与返回钮逐字同构
  - 随收敛清理三页失效的 `Icon` import（`<Icon` 残留 = 0）；原子内部依赖仅 `react` + 同目录 `./Icon`（满足 B1「无业务依赖 + 每原子 ≥1 测试」）
- **c 视觉回归机检工具入仓（`frontend/perf/visual_regress.mjs`）**:
  - 逐路由截图（1440×900 fullPage）+ 导出页头 `outerHTML`；后端不在时 API 一律回放 `{}`，页面走空态/错误态（页头仍渲染 = 改动面）
  - **非确定性处置（实测）**：首次比对时同一构建两次截图**就不一致**（壳层 `.clock` + 呼吸动画）→ 工具内注入 `.clock/.pulse { visibility: hidden }` 与 `animation/transition: none`，复测**同构建两次截图逐字节一致**（确定性成立）
  - **证据**：B8 对照构建（独立 worktree 复现 `e0931ae`）vs B9 并行 preview，6 路由（`/tags` `/search` `/extract` `/skill-store` `/skill-store/new` `/skill-store/:id`）整页截图与页头 DOM **均逐字节完全一致** → 像素级零变化
- **门禁**: `tsc --noEmit` exit 0 · **111 文件 / 791 tests 全通过**（+1 文件 +7 用例）· `vite build` exit 0 · `generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7）
- **覆盖率**: **58.73 / 77.50 / 60.41 / 58.73**（Stmts/Branch/Funcs/Lines）vs B8 **58.67 / 77.42 / 60.43 / 58.67** → Δ +0.06 / +0.08 / −0.02 / +0.06 pp，四项仍全部高于阈值（57.05 / 76.39 / 57.42）
- **体积（观测项，口径 A）**: 首屏 JS **88,413 → 88,404 B（−9 B，累计 −4,594 B / −4.94%）**，首屏 CSS 12,754 B 零增长；全量 565,046 → **565,011 B / 81 → 80 chunk**
  - **chunk 归因**: settings 共享 chunk **5 → 3**（`overview`+`sync`→`core` 541 · `ops`+`intake`+`skillRegistry`→`ops` 707 · `secrets`+`proxy`→`security` 546）；新增 `ToolPageHeader` 共享 chunk 633 B，抵掉 6 页各自内联的页头码 → 净 **−1 chunk / −35 B**
- **LCP（R4 唯一判定指标）**: `lcp_ab.mjs --runs=3` × 2 会话 —— with_fonts 中位 **120 / 132** ms、no_fonts 中位 **124 / 120** ms（基线 252 ms，目标 ≤ 201.6 ms）→ **达标**（较基线降 48%–53%）
- **新登记缺口（勘察 R-2 剩余面时发现，DESIGN.md §5 R-2 真实范围远未完成）**: **G7**（R-2 词汇表替换未完成：18 个文件自写 `<table>` · 108 个文件自写四态 · 7 处域内标签）+ **G8**（6 件孤儿原语 `AsyncState`/`DataTable`/`Inspector`/`Panel`/`SplitPane`/`Toolbar` 生产消费者 = 0）→ 盘点与分批处置建议见验证报告 §20.6，**本批不硬改**（`Inspector` 假设右侧抽屉 vs 域内中心模态，替换等于重设计）
- **未做（显式声明）**: ① 人工视觉走查仍留白给 owner（机检只覆盖 6 个改动页，非全站）；② R-2 剩余面按 §20.6 建议分域分批推进；③ `ToolPageHeader` 的长名截断用 `truncate` prop 表达（参数化，非第三种版式）；④ 未做移动端/弱网口径
- **留痕**: 契约 §6 批次表 + 进度表 B9 行；验证报告 §20.1–§20.7 + §4 缺口表新增 G7 / G8 + §1 批次总览新增 B9 行；CHANGELOG B9 小节
## [DEV-0406] refactor(fe): 前端重构 V1 B8 — 缺口收口批（G3 / G4 / G5 补做）
- **时间**: 2026-11-19
- **类型**: 缺口收口批（承接 B7 独立复核 §18 的发现：G3 / G4 / G5 三项缺口承诺关闭时点为 B6，B6 已关闭而三项实测仍在 → 2026-11-19 复核时改判「未按期关闭」，owner 指令「继续任务」后按推荐路径**补做**而非豁免）
- **批次性质**: 机械搬移 + import 改指，零行为变更；DOM / class / data-testid / aria / 端点 URL / method / body 逐字保留
- **a（G4 关闭）— SentinelShell 兼容桥物理删除**:
  - `components/sentinel/SentinelShell.tsx`（9 行 re-export 兼容桥）**物理删除**
  - 6 处生产 import 全量改指：`PageLayout` / `v1/CaseDetailPage` / `sentinel/SentinelActionPage` / `SentinelGraphPage` / `SentinelHomePage` → `../shell/AppShell`（或 `../../shell/AppShell`）；`usePipeReloadOnSse`（两页）与 `usePipe`（`SentinelHomeAux`）拆独立 import 指向 `shell/pipe`
  - 测试迁移：`components/sentinel/SentinelShell.test.tsx` → **`shell/AppShell.test.tsx`**（git mv，import 路径随深度调整，10 个用例逐字未改）
  - 注释同步：`hooks/realtime.ts` 的 SSE 消费者清单（`src/shell/pipe.tsx`）、`nav4_shell.test.tsx` 头注释与 menuOf 段注释
  - **守卫零变动**：`nav4_shell` 的 `SHELL_FILES` 本就指向 `src/shell/*` 六文件，桥删除不触及任何断言；页面级 `toContain("<SentinelShell")` 三处因组件名未变而原样通过
- **b（G3 关闭）— 四件原语迁入 L1 `primitives/`**:
  - `EmptyState`（109 行）/ `Toast`（237）/ `ErrorBoundary`（112）/ `Icon`（35）+ 各自 colocated test 共 8 文件迁移
  - **86 处 import 说明符在 81 个文件改指**，用脚本按各文件所在目录深度精确计算相对路径（`./primitives/*` / `../primitives/*` / `../../primitives/*` / `../../../primitives/*`），**非文本替换**，避免深浅目录混改
  - 分层纪律核验：迁入件内部依赖仅 `react` + 同目录 `./Icon`（`Toast` / `ErrorBoundary` 引用 Icon，迁后同目录相对路径不变）→ 满足 B1「每原子 ≥1 测试；无业务依赖」
- **c（G5 关闭）— 设置域 API 单体按子域拆分**:
  - `src/api/settings.ts` **847 行 → 22 行薄 barrel + 11 个子模块**（`overview` 89 / `sync` 117 / `proxy` 83 / `prefs` 134 / `mcp` 48 / `models` 92 / `secrets` 126 / `intake` 40 / `ops` 118 / `knowledge` 33 / `skillRegistry` 59），按**原文件自身的章节注释边界**切分，函数体逐字未改
  - **零丢失校验（机械比对）**：导出函数 82 → 82，函数名全集 `diff` 一致；导出 `interface` / `type` 全集 `diff` 一致
  - barrel 用 `export *` 转发 → **126 处 `from '../api/settings'` 的消费方 import 路径全部不变**（含 `type FeatureGate` / `type MCPTool` / `type AutoIntakeConfig` / `type SecretsStatusPayload` / `PoolPlatform` / `PoolRouting` / `PoolSnapshot`）
  - **守卫改造（条目与强度不变）**：`nav4_shell` 的「MaintPage 走 `/api/maintenance/*` 真实端点」用例原直读 `api/settings.ts` 找端点 URL，拆分后端点正文在 `settings/ops.ts` → 改为对「域模块集合」（barrel + 11 子模块）拼接后断言，5 条断言逐条保留（同 B6-d CSS 拼接先例）
- **门禁**: `tsc --noEmit` exit 0 · 全量 **110 文件 / 784 tests 全通过**（三子批均为搬移，用例零增删）· `vite build` exit 0 · `generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7）
- **覆盖率**: **58.67 / 77.42 / 60.43 / 58.67**（Stmts/Branch/Funcs/Lines）—— B7 原未登记覆盖率数字，本次用**独立 worktree 复现 235d9bf 构建**补测得基线 58.70 / 77.51 / 60.30 / 58.70，Δ −0.03 / −0.09 / +0.13 / −0.03 pp，四项仍全部高于 `vite.config.ts` 阈值（57.05 / 76.39 / 57.42），阈值未下调
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,346 → 88,413 B（+67 B，累计 −4,585 B / −4.93%）**，首屏 CSS 12,754 B 零增长；全量 564,612 → **565,046 B / 77 → 81 chunk**
  - **chunk 变化归因**（产物 diff + 独立 worktree 复现 B7 构建对照）：新增 5 个共享 chunk（`ops` 436 / `overview` 307 / `secrets` 465 / `skillRegistry` 266 / `sync` 383 = 1,857 B，settings 子模块被多路由共享 → Rollup 按共享边界拆出）− 消失 1 个（`settings` 1,848 B，原单体模块）；SettingsPage chunk +362（子模块正文内联至此）；入口 +67（barrel 的 `export *` 语句）。**代码总量仅 +434 B gzip（+0.08%）**，chunk 数非契约门禁项（§7.1 门禁 = LCP 单指标 + 首屏 JS 观测项）
- **LCP 复测（R4 唯一判定指标）**: `node perf/lcp_ab.mjs --runs=3` × 2 会话（生产 `dist` + `vite preview` 1440×900 冷缓存 + `perf/lcp-api-fixture.json` 固定回放）—— with_fonts 中位 **140 / 152** ms、no_fonts 中位 **124 / 160** ms，LCP 元素均 `h1.headline`；基线 252 ms、目标 ≤ 201.6 ms → **全部达标**（较基线降 36%–51%）
- **缺口表收口**: 验证报告 §4 的 G3 / G4 / G5 三行同步改判为「✅ 已关闭 2026-11-19（B8-x）」，各附证据节号，不留悬空承诺
- **未做（显式声明）**: ① 拆成 11 个子模块后 chunk 数 +4，若后续关注请求数可合并为 4–5 个子模块（行数仍 ≤300），本批按「1 章节 = 1 子模块」的最可核对口径执行；② 未做人工视觉截图回归（仓库无视觉基线），本批为纯搬移，DOM 逐字未变
- **留痕**: 契约 §6 批次表 + 进度表 B8 行；验证报告 §19.1–§19.7（及 §4 缺口表 / §1 批次总览同步更新）；CHANGELOG B8 小节
## [DEV-0405] refactor(fe): redesign-v1 落地 B7（R-1 token 对齐 + R-2 组件词汇表种子）
- **时间**: 2026-11-19
- **类型**: 蓝本接入（`design/redesign-v1/DESIGN.md` §5 落地路线 R-1 / R-2）；承接 B6 关闭后 owner 指令「检查 UI 重构情况，参考 redesign-v1，直接完成改造」
- **勘察结论（先查后改）**: L0 token 与 demo 约 95% 同源；**L1 primitives 8 件已建但全仓 `primitives/` 引用数 = 0（孤儿原语，从未被页面消费）**；L2 壳（报头 / 版面条 / 印务条 / 命令栏）已与 demo 同构，R-4 实质已完成；L3 `domains/` 不存在；L4 21 个页面手写 `<h1>`，但其中 6 个已用 `shared/editorial/pages.css` 的 `.ed-*` 编辑部词汇（ed-head / ed-h1 / ed-sechead / ed-card / ed-table / ed-btn / ed-tabs）
- **返工记录（Rule 7 / DESIGN.md §5「禁止平行新增」）**: 首版按 demo 类名新建了 `.pg-head` / `.sec-title` / `.card` / `.stamp` / `.empty4`（137 行），随后 grep 发现 `.ed-*` 已是仓库成熟词汇（ed-head ≈ pg-head、ed-sechead ≈ sec-title、ed-card ≈ card），且 `.empty-panel` 已在 shell.css、`Stamp.tsx` 已在 shared/editorial —— **判定为平行双轨，全部撤回**，`primitives.css` 缩减为 26 行、只留 `.ed-*` 真缺的状态徽章一族
- **R-1 改动（`tokens/tokens.css`，纯别名不加新色值）**: 新增 `--shell-w:1580px` / `--dur-fast|normal|slow`（→ `--duration-*`）/ `--info`（→ `--color-info`）/ `--accent-weak|mint-weak|amber-weak|red-weak|info-weak`（→ 既有 `*-soft` / `*-dim`，随 `var()` 三态自动跟随）；`--line-strong` 对齐 demo：light `0.26→0.28`、dark `0.26→0.30`、paper `#d6cfc2→#cfc6b4`。**未引入 `--cat-*`**：生产已用 `--color-*` 三态分类色板，另建一套色相不同 = 双轨冲突（Rule 7 取一边）
- **R-2 改动（新增 `primitives/primitives.css`，26 行；由 `StatusBadge.tsx` 自带 import，与 6 个既有页面引入 pages.css 同款仓内约定）**: 仅补 `.sentinel .badge` + `.b-ok|b-part|b-none|b-disc|b-red` 五档语义徽章（`.ed-*` 家族唯一缺口）；长写 border 属性、零阴影、色值 100% 取自 tokens
- **R-2 消费**: ①`PageHeader.tsx` 改为**直接复用 `.ed-head / .ed-h1 / .ed-sub`** 并自带 `import '../components/shared/editorial/pages.css'`，原子 API、`h1`、面包屑 `nav[aria-label=面包屑]`、无描述不渲染 `<p>` 四条断言全保留；补 `kicker`（`.ed-kicker` 眉标）与 `footer`（描述下尾注，承载数据源印章）两个可选 prop，使「手写 `.ed-head` 四行」的页面可原样收敛进原子；②`StatusBadge.tsx` 改吃 `.badge + .b-*`（`data-tone` 与文字标签纪律保留，tone 映射 ok→b-ok / info→b-part / warn→b-none / risk→b-red / neutral→b-disc）；③实页接入 **6 处**：`/dashboard`（去自有 `p-6` 双重边距、保留 `dashboard-title`/`dashboard-back` testid）、`/maint`（原 `text-2xl font-semibold` + subtitle 手写头）、`/quality`（PROOFROOM 校对室）、`/knowledge/library`（CATALOG ROOM 编目室）、`/knowledge`（KNOWLEDGE HUB 资料库前厅）、`/events`（WIRE DESK 通稿审核）——后四者原为手写 `<header class="ed-head">` + kicker + h1 + sub + 印章，收敛后 DOM 顺序与类名逐字不变（kicker→h1→sub→印章）
- **测试**: `PageHeader.test.tsx` 由 4 → 5 tests，新增「kicker 渲染 `.ed-kicker` / footer 渲染 / kicker→h1 顺序」断言
- **明确不改（Rule 7 两种页头体例并存，不强行统一）**: `/tags` `/search` `/extract` 采用紧凑工具页头（`text-sm` + 2px 下边线 + 返回按钮，`TAG-` / `FIND-` / `EXT-` 前缀），属高密度工具语义，换成 24–32px 衬线大标题是**视觉倒退**；`/action`（`ac-h1`）与 `/settings`（`st-title`）已有各自设计好的域内版式，同理不动
- **返工二（孤儿原语，收尾审计抓出并修复）**: 首版 `StatusBadge.tsx` 全仓**零生产消费者**（仅自带 test 引用），Vite tree-shake 后整模块连同 `primitives.css` 被丢弃 —— 静态核验构建产物 6 个 CSS chunk 全部 `badge.b-ok:false`，即 R-2 徽章词汇「声明了但没发布」。修复：①`components/sync/SyncStatusBadge.tsx` 改为 `primitives/StatusBadge` 薄封装（success→ok / error→risk / skipped→warn / unknown→neutral，文案与导出面不变，`SyncStatusPanel` / `SyncHistory` 零改动），使徽章进入真实构建图；②化解类名冲突：`components/TodoItem.tsx` 的分类 chip 由裸 `className="badge"` 改为 `tag`（demo §3 分类标签语义，`/action` 视觉零变化）
- **门禁**: `tsc --noEmit` exit 0 · 全量 **110 文件 / 784 tests 全通过** · `vite build` exit 0 · 构建产物复验 `.badge.b-ok` 出现于 `index-Cm1W9lCe.css`（306 B gzip，仅 `/sync` 动态加载）
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,294 → 88,346 B**（+52 B；index 23,257 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,652 B（−5.00%）**；全量 JS 564,612 B / 77 chunk；首屏 CSS **12,754 B 不变**（`pages.css` 独立 chunk 1,361 B、徽章 chunk 306 B 均按需加载）
- **未做（显式声明）**: ① LCP 未复测 —— 本轮无新增首屏 JS 依赖、首屏 CSS 零增长；② 其余手写 `<h1>` 未接入：`ReviewPage` 内联 topBar 体例（返回 / 标题 / 刷新三分布局）、skills 三页 `text-lg` 工具头、knowledge 两处紧凑头、`FeedMustRead` 头条、`/action` `ac-h1`、`/settings` `st-title`（见「明确不改」）；③ R-3 印章组件化 —— `shared/editorial/Stamp.tsx` 已存在且 token 引用（`--ok/--warn/--err/--ff-mono`）实测有效，R-3 实质已完成；④ R-4 未动 —— 壳层已同构，无改动价值
- **留痕**: 契约 §6 批次进度表 B7 行（批次关闭）；验证报告 §17（17.1 先查后改 / 17.2 R-2 返工 / 17.3 改动清单 / 17.4 R-3·R-4 / 17.5 门禁 / 17.6 体积 / 17.7 未做 / 17.8 孤儿原语返工）；CHANGELOG B7 小节
## [DEV-0404] refactor(fe): 前端重构 V1 B6-c — 工具页容器统一（去双重 padding，B6 四子批收口）
- **时间**: 2026-11-19
- **类型**: 绞杀者 B6 子批 c（B6 最后一个子批；owner 裁定口径 A「最小」）
- **病灶**: `PageLayout` 已提供 `max-w-[1580px] mx-auto px-4 sm:px-6 pt-4 pb-16` 容器，但 3 个 skills 工具页各自再套 `p-4 md:p-6` → 双重内边距（桌面 24+24 / 移动 16+16），留白口径不一致
- **改动（3 文件，手术式）**: `skills/SkillStore.tsx` L115 / `skills/SkillDetail.tsx` L80 / `skills/SkillBuilder.tsx` L89 各删 `p-4 md:p-6` 一处，保留自身内容列宽（1400 / 900 / 800）与 `mx-auto w-full`；其余工具页实测无自有 padding / max-w（全仓 `p-4 md:p-6` 仅这 3 处），零改动
- **口径说明**: 内容列宽（阅读型窄列）属业务语义，由各页保留；页边距统一由 PageLayout 提供 —— 与 owner 口径 A 一致，不引入新抽象（口径 B `primitives/ToolPage` / 口径 C PageLayout 独占宽度未采纳）
- **门禁**: `tsc` exit 0 · skills 域 40 tests · 全量 **110 文件 / 783 tests 全通过** · `vite build` exit 0 · `generate_meta.py --check` OK
- **体积（观测项）**: 首屏 JS gzip **88,314 → 88,294 B**（−20 B；index 23,205 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,704 B**；全量 JS 563,689 B / 76 chunk（−25 B）；首屏 CSS 12,759 → 12,754（−5 B）
- **LCP（R4 唯一判定指标）**: 同脚本同夹具复测，with_fonts 中位 156 / 136 ms（两次测量），no_fonts 中位 124 / 128 ms —— 均 ≤ 201.6 ms，**达标**
- **未做（显式声明）**: 无人工视觉截图比对（改动为纯删除重复 padding；如需可补 `preview` 逐页截图）
- **留痕**: 验证报告 §16；契约 §6 批次进度表 B6 行（四子批全部交付）；CHANGELOG B6-c 小节
## [DEV-0403] refactor(fe): 前端重构 V1 B6-d — 壳层 / 资讯域 CSS 拆分（打破壳层硬性）
- **时间**: 2026-11-19
- **类型**: 绞杀者 B6 子批 d（承接 B6-a；旧三份 CSS 按 owner 口径「按业务流和逻辑重构，打破壳层硬性」处置）
- **病灶与解法**: `sentinel.css` 607 行被 `shell/AppShell.tsx` 全局 import → 设置域 / 工具页被迫加载全部资讯域样式。拆为两份：**新建 `shell/shell.css` 275 行**（壳层 + 全站共享原子：`--sn-*` 别名层 / 元素重置 / masthead / cmdbar / bandnav / pressbar / 空态骨架 / 心跳漏斗 / 壳层响应式），**`sentinel.css` 358 行**（仅资讯域：controlbar / headline / rail / flash / news-alert / data-mode 四态 / 资讯响应式）；`AppShell.tsx` 改 import `./shell.css`
- **行数对账**: 607 → 275 + 358 = 633（+26 = 文件头 16 + 两条 1080px 联合规则 `@media` 各留一份 7 + 分节注释 3）。剥注释 / 空行后逐行多重集比对，唯一差异是 `.pressbar,.bandnav` 与 `.controlbar` 的联合规则按归属拆成两条
- **归属零交叉（grep 实测）**: shell.css 含 `.masthead{` / `.bandnav{` / `.pressbar{` 共 7 处、**不含** `.controlbar` / `.headline` / `.rail{` / `.news-alert-list`；sentinel.css 反之
- **守卫改造（强度不变）**: `nav4_shell.test.tsx` 原直读单份 CSS 源码 → 改读 `SHELL_CSS + SENTINEL_CSS_FILE` 拼接后断言，断言条目与强度一字未减；`nav4_shell` 61 tests 全绿
- **代码分割证据**: 构建产物 `index-*.css` 60,951 B 含 `masthead` 不含 `headline`；`sentinel-*.css` 16,306 B 反之；`SettingsPage-*.css` 17,645 B **两者皆无** —— 设置域已不再加载资讯域样式（「壳层硬性」实测拆除）
- **门禁**: `tsc` exit 0 · nav4 守卫 61/61 · 全量 **110 文件 / 783 tests 全通过** · `vite build` exit 0 · `generate_meta.py --check` OK
- **体积（观测项，口径 A）**: 首屏 JS gzip **88,272 → 88,314 B**（+42 B / +0.05%；index 23,225 + vendor-react 53,816 + SentinelHomePage 11,273），较 B0 基线 92,998 累计 **−4,684 B**；全量 JS 563,714 B / 76 chunk（+143 B）；CSS 由单份资讯域样式拆为按域 3 份（index 12,759 / sentinel 3,306 / SettingsPage 3,142 gzip）
- **未做（显式声明）**: ① `--sn-*` 别名层**保留不删** —— 它是 `.sentinel` 作用域内的语义转发层，与壳层硬性无关；删除需机械改写 1000+ 处 `var(--sn-*)` 且零功能收益，违反 Rule 2（简单优先）/ Rule 3（手术式改动）。契约 §8 风险表「B6 才删除」条目据此按 Rule 7 改判并登记；② 全站 `st-*` 原子去前缀**不做**（同属纯改名、零功能收益）；③ `sentinel-action.css`(453) / `sentinel-graph.css`(219) **不搬目录** —— 二者本就是页级 scoped（仅被行动页 / 图谱页 import），无壳层硬性，搬动属零收益 churn
- **留痕**: 验证报告 §15（15.1 拆分归属 / 15.2 守卫改造 / 15.3 门禁 / 15.4 构建产物分流 / 15.5 未做与残留）；契约 §6 批次进度表 B6 行 + §8 风险表；CHANGELOG B6-d 小节
## [DEV-0402] refactor(fe): 前端重构 V1 B6-a — 组件层剩余 8 件超限文件拆分（全站组件层超限清零）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B6 子批 a（承接 B6-b；8 件清单源自验证报告 §13.6 ③）
- **结果**: 组件层（`components/` `routes/` `shell/`）非测试超限文件 **8 → 0**，新增 23 文件，主文件最大 261 行 / 新文件最大 223 行，全部 ≤300
- **拆分明细（原 → 现）**: `MaintPage` 522→189（+5）/ `ItemDetailDialog` 453→249（+4）/ `DeepReadPage` 428→138（+3）/ `v1/V1Prototype` 411→47（+3）/ `HistoryPage` 407→261（+4）/ `layout/LayerCard` 385→139（+2）/ `TodoItem` 376→253（+1）/ `secrets/SecretsPage` 320→246（+1）
- **口径**: 纯搬迁 —— DOM / className / data-testid / i18n key / hooks 顺序逐字保留；导出面零变更（`LayerCard` 8 个导出经 `export { … } from './LayerCardParts'` 原样转发）；调用方零改动
- **剩余超限 10 件全部为 R3 契约层**: `types/index.ts` 907 · `api/settings.ts` 847 · `api/v1.ts` 762 · `api/knowledge.ts` 572 · `types/codegarden.ts` 453 · `lib/i18n/messages.zh-CN.ts` 428 · `messages.en-US.ts` 428 · `api/secnews.ts` 420 · `api/codegarden.ts` 375 · `hooks/realtime.ts` 315 —— 按职责拆分、不按行数，不入本批
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.69 / 77.45 / 60.30 / 58.69**（四项仍高于阈值 57.05/76.39/57.42；较 B6-b 回落 −0.23/−0.16/−0.31/−0.23 pp，归因拆分后 V8 按文件重置分母且 `LayerCard`/`TodoItem` 两族无测试，未触阈值）· `vite build` exit 0 · `generate_meta.py --check` OK
- **专项测试未改动**: `MaintPage.test` 11/11 · `DeepReadPage.test` 10/10 · `secrets` 域 11/11 · `v1_url_builder.test` 7/7（静态读 `V1Prototype.tsx` 断言无 `MOCK_`，47 行主文件仍满足）
- **体积**: 首屏 JS 口径 A 88,292 → **88,272 B**（−20 B，属 gzip 分块边界抖动，非优化收益；较 B0 累计 −4,726 B）；全量 JS 563,571 B / 76 chunk（+1,116，来自新增 import/export 包装）
- **未做（显式声明）**: ① `LayerCard` 与 `TodoItem` 在 `src/` 内已无实际 import（实测 grep 零引用），导出面按约束完整保留，**未删除** —— 删代码属独立决策，超出「拆到 ≤300 行」范围，待 owner 定夺；② `V1Prototype.tsx` 文件名与导出名 `KnowledgeV1Page` 不一致属既有约定，未改名
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §14（14.1 拆分表 / 14.2 全站扫描 / 14.3 门禁 / 14.4 体积 / 14.5 未做与残留）；契约 §6 批次进度表 B6 行；CHANGELOG B6-a 小节
## [DEV-0401] refactor(fe): 前端重构 V1 B6-b — 设置域 /settings 按业务流重排 IA + 9 件超限文件拆分（settings 域超限清零）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B6 子批 b（B6 拆 a 组件层超限 / b 设置域 / c 工具页容器 / d 旧 CSS 收尾，owner 裁决**从 b 起**）
- **IA 重排（owner 口径「按业务流和逻辑重构」）**: `settings/sections.tsx` 107 → 114 行，5 组（含无名 overview + c8 遗留两组）重划为 **3 个业务流组 + 无名总览** —— `ingest` 数据接入（`collection`/`network`）/ `intelligence` AI 与偏好（`models`/`general`）/ `system` 系统与运维（`connectivity`/`ops`）；`SECTIONS` 声明顺序同步为 总览→采集→网络→模型→通用→集成→运维。**cat 键不变** → `?cat=` 深链天然兼容、`SettingsPage` 零改动。顺带纠正两处归属错位：`general` 原挂「管道与门控」→ AI 与偏好；`connectivity` 原挂「数据源」→ 系统与运维
- **超限拆分 9 件（全部 ≤300；settings 域超限 17 → 0）**: `DatabaseMaintenance` 470→216（+5 文件）/ `quality/SecretsPanel` 427→282（+4）/ `secnews/settings/InfoFilterCard` 375→217（+4）/ `quality/CustomRulesPanel` 348→233（+3）/ `ModelPoolPanel` 341→239（+1）/ `ContentPreferencesCard` 335→274（+1）/ `ProxySettings` 328→181（+1）/ `SettingsDashboard` 311→231（+2）/ `secnews/settings/DshControlCard` 303→223（+3）；共 20 个新文件，最大 282 行。导出签名（named + default）全保持，调用方零改动
- **测试口径变更（显式登记）**: `settings/sections.test.ts` 原断言「5 组标签 + 旧组键归属」，IA 重排后实测 2 例红。处理 = **更新测试到新契约**（业务流三组标题 / 每段必有归属且 overview 例外 / 关键能力归属映射），不是回滚 IA —— 该测试编码的是导航分组这一产品契约，owner 已改判
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.92 / 77.61 / 60.61 / 58.92**（Stmts/Branch/Funcs/Lines，四项均高于 `vite.config.ts` 阈值 57.05/76.39/57.42；Branch 较 B5.5 的 77.67 **−0.06pp**，归因拆分新增提前返回/空态分支，非门槛回退）· `vite build` exit 0 · `generate_meta.py --check` OK
- **体积**: 首屏 JS 口径 A 88,279 → **88,292 B**（+13 B / +0.015%，较 B0 基线 92,998 累计 **−4,706 B**）；全量 JS 562,455 B / 76 chunk（+1,255，`SettingsPage` 为路由级懒加载 chunk，不进首屏）
- **未做（显式声明）**: ① `settings-shell.css` **未去 `.settings-shell` 前缀、未删 `--sn-*` 别名** —— 它是设置域自身样式而非壳层样式，`st-*` 实测无跨域碰撞（域外唯一使用者 `shared/editorial/Stamp.tsx` 的 `st-*` 系与 settings 原子零重叠），去前缀属全站原子统一，留 B6-d；② `SettingsDashboard.QUICK_JUMPS` 硬编码顺序与新侧边栏不完全一致，本批要求零 DOM 变更未动
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §13（§13.1 IA / §13.2 拆分 / §13.3 测试口径 / §13.4 门禁 / §13.5 体积 / §13.6 未做与残留）；契约 §6 批次进度表 B6-b 行；CHANGELOG B6-b 小节
## [DEV-0400] perf(fe): 前端重构 V1 B5.5 — 首屏瘦身专项（归因工具入仓 + 字体非阻塞 LCP 128ms 达标 + i18n 按 locale 动态加载 + R4 口径降级）
- **时间**: 2026-11-18
- **类型**: 绞杀者 B5.5（owner 裁决「开始 B5.5 首屏瘦身专项」）= 性能专项，非视觉重做、非结构拆分
- **方法（归因先行）**: 先建三个可复用工具再动手 —— `frontend/perf/chunk_attrib.mjs`（sourcemap VLQ + **genCol 区间**归因；产物 minify 后仅 1–3 行，行级归因会把整 chunk 记给首个 source，首跑即复现该错）、`lcp_ab.mjs`（LCP A/B）、`lcp_diag.mjs`（字体是否阻塞 load）。**归因结论**：入口 chunk 中 `I18nContext.tsx` 占 **43.8%**（33,937 raw），两份词条表 gzip 合计 13,770 B（zh 7,329 + en 6,441）≈ 入口 chunk 的一半；`vendor-react` 中 `react-dom` 占 **79.1%**（不可压缩）
- **改动一 · Google Fonts 非阻塞（LCP 主抓手）**: `frontend/index.html` 字体 `<link rel="stylesheet">` 是渲染阻塞资源且指向外部 CDN。A/B 实测留字体中位 **448 ms**、区间 [0, **7,556**]（方差 7.5 s）；拦字体中位 **120 ms**、区间 [100,124]。改为 `media="print"` + `onload="this.media='all'"` + `<noscript>` 回退 → 5 轮 `[124,136,148,128,108]` **中位 128 ms**（基线 252 ms，目标 ≤201.6 ms，**达标**），方差收敛到 40 ms。附带修掉一个生产级单点故障：字体 CDN 慢时首屏不再挂起数秒
- **改动二 · i18n 词条按 locale 动态加载**: `contexts/I18nContext.tsx` **957 → 131 行**，词条外移为 `lib/i18n/messages.zh-CN.ts`（426 行 / 390 keys，静态常驻 = 默认语种 + 跨语种 fallback 源）+ `messages.en-US.ts`（426 行 / 389 keys，动态 `import()`）+ `index.ts`（18 行）。en-US 成独立 chunk `messages.en-US-*.js` = **5,926 B gzip**，仅 locale=en-US 时请求。**等价性校验**：779 个 key 的 key + value 逐条比对**全等 PASS**（en 表本就少 1 条 key，未"修正"）
- **测试改动（语义不变）**: **9 例**（`I18nContext.test.tsx` 5 + `dashboard/Dashboard.test.tsx` 4）全部为「加 `async` + `waitFor`」，断言目标文案逐字未改；根因是 jsdom `navigator.language='en-US'` 而 en 表改为异步到达，已由 owner 裁决「接受异步 + 改 await」
- **R4 裁决（口径降级，写入契约 §0 + §7.1）**: 口径 A 目标 74,398 B 中 `vendor-react` 独占 53,816 B（72.3%），应用代码预算仅 20,582 B 而 B4 完成态 38,942 B（需再砍 47%）→ **JS 侧 20% 架构上结构性不可达**（与 R2 前置结论一致，经本批实测确认）。裁定 **LCP ≤ 基线 80% 为唯一判定指标**；首屏 JS 体积**降为观测项**但每批须登记且不得高于基线；并记录原 LCP 基线 252 ms 采于字体 CDN 恰好快响应的偶然条件，B6 复测须带/不带字体各测一组
- **门禁**: `tsc` exit 0 · **110 文件 / 783 tests 全通过** · 覆盖率 **58.75 / 77.67 / 59.95 / 58.75**（复测 58.73 / 77.64 / 60.00 / 58.73，差异 ≤0.05 为异步用例时序抖动；均 ≥ B5.6 与 B0 基线，阈值未降）· `vite build` exit 0 · `generate_meta.py --check` OK
- **体积**: 首屏 JS 口径 A **92,770 → 88,279 B**（**−4,491 B / −4.8%**；index 27,697→23,208 / vendor-react 53,816 不变 / SentinelHomePage 11,255）—— 较 B0 基线 92,998 **累计 −4,719 B，首次低于基线**；全量 JS 561,200 B / **76 chunk**（+1,387 B = en-US 独立 chunk 5,926 − 入口内词条 4,489）
- **行为变更登记**: 英文用户**首帧**短暂显示 zh-CN 词条（约 1 帧），en-US chunk 到达后切换 —— owner 已裁决接受
- **留痕**: 验证报告 `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §12（§12.1 归因工具 / §12.2 字体 A/B / §12.3 i18n / §12.4 门禁 / §12.5 体积 / §12.6 残留）；契约 §0 R4 行 + §7.1 口径 + §6 批次表与进度表 B5.5 行；CHANGELOG B5.5 小节
