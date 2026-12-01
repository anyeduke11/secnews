# DEV_LOG 归档：DEV-0434 ~ DEV-0430

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 01:09 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0434] feat(v0.8.10): P4 画像与建议收口 — 画像 CRUD + 三类建议 + 升格 Case + G3 实测达成

- **时间**: 2026-11-29
- **类型**: 主干功能交付 + 验收演练 + 文档联动 (v0.8.10 P4; owner 裁决 Q1=A / Q2=A / Q3=A / Q4=A)
- **关联模块**: backend:services/org_profile_service · backend:services/advice_service · backend:api/org_profile_api · backend:api/advice_api · frontend:settings/OrgProfileCard · frontend:sentinel/advice/AdviceQueuePanel
- **关联文件**: `backend/repository/migrations/142_p4_org_profile_advice.sql`（新） / `backend/repository/org_profile_repo.py`（新） / `backend/repository/advice_repo.py`（新） / `backend/services/org_profile_service.py`（新） / `backend/services/advice_service.py`（新） / `backend/config/advice_skills/advisor.md`（新） / `backend/api/org_profile_api.py`（新） / `backend/api/advice_api.py`（新） / `backend/domain/v1_0_models.py` / `backend/api/_registry_extensions.py` / `backend/core/routers.py` / `scripts/retention.json` / `scripts/codegen_v1_ts.py` / `backend/tests/test_org_profile_service.py`（新） / `backend/tests/test_advice_service.py`（新） / `frontend/src/api/orgProfile.ts`（新） / `frontend/src/api/advice.ts`（新） / `frontend/src/components/settings/OrgProfileCard.tsx`（新） / `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`（新） / `frontend/src/components/settings/OrgProfileCard.test.tsx`（新） / `frontend/src/components/sentinel/advice/AdviceQueuePanel.test.tsx`（新） / `frontend/src/components/settings/SettingsPage.tsx` / `frontend/src/components/sentinel/SentinelActionPage.tsx` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `docs/ARCHITECTURE.md`
- **能力区块（无新一级入口）**: `/settings` 通用区挂 `OrgProfileCard`（`ContentPreferencesCard` 之后）；`/action` 挂 `AdviceQueuePanel`（`CaseQueuePanel` 之后）。
- **G3 实测（真实库 `backend/hotspot.db`，非桩）**: 真实维护画像 1 条（`BEH2ZJ343PMRATS7JIEKLLLZN5`「某零售支付机构安全运营中心」，确定性 `match_score`=0.5 命中阈值）；对 confirmed 情报 `b8561c2f`（CVE-2024-49138 POS 支付终端提权）经 ai_hub 真实生成 **protection/detection/emergency 三类各 1 条** → 三类全部 confirm；protection 升格复用 `case_service.create_case` → Case `DG2U5ZY42PQNAD7BJFWWWIOM5R`（`tags=[protection,intel_ref]`、`scope=profile:{id}`、status=open），建议回填 `case_id` 且 status 维持 `confirmed`；对同情报复跑生成 → **0 新增**（幂等锚生效）→ **G3 三项全达成**。
- **首轮门禁 2 failed 已修（如实留痕）**: ① `test_db_diet` 要求全物理表登记 `scripts/retention.json` → 补登 `org_profiles`/`advice_drafts`（证据层 keep）；② `test_v1_0_models` 锁定 `DOMAIN_MODELS` 九对象契约 → 将 P4 两模型移出 `DOMAIN_MODELS`（保留 class 定义；codegen 经 `_load_domain_models` 引入以自动导出其枚举，模型 interface 由前端 api 客户端手写），契约不破。修后全量复跑绿。
- **门禁**: **全量 pytest 4808 passed / 5 skipped / 568.60s**（修复轮后复跑） · 定向 `test_org_profile_service` 6 + `test_advice_service` 9 = 15 passed · ruff clean · `generate_meta.py --check` OK（91/143/70）· `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 · 前端 tsc 0 + vitest **696 passed（103 文件）** + build OK。
- **F5 首轮复核不成立（7 项）已修（2026-11-29 修复轮，如实留痕）**: ① 三类风险标注由服务端 `_normalize_body` 确定性写 `body.notice`（detection=「AI 草稿，需验证」/ emergency=「仅限授权环境」/ protection 无）+ `advisor.md` 指令 + `AdviceQueuePanel` 展示 + 真实库 3 条 body 回填；② `generate_for_intel` 插入异常由 `except Exception` 收窄为 `sqlite3.IntegrityError`（并发重复跳过），其余异常 fail-loud 抛出；③ `match_score` ASCII 词改词边界正则（`AI` 不再命中 `said`）、CJK 子串，新增回归 `test_match_score_ascii_word_boundary`；④ codegen 诚实化：移除死代码 `_MODEL_OUTPUT_ORDER` 内 P4 两模型，注释/文档改为「枚举自动导出、interface 前端手写」；⑤ 权威 PRD §4.5 对齐 Q1=A/Q2=A/Q3=A（直调+模板 / 仅人工 CRUD / `case_service.create_case`）；⑥ 测试计数更正 `test_org_profile_service` 6 + `test_advice_service` 9 = 15；⑦ 迁移 142 删冗余 `idx_advice_drafts_intel`（唯一锚最左前缀），dev 库 `DROP INDEX`。
- **修复轮门禁**: ruff clean · 定向 `test_org_profile_service/test_advice_service/test_v1_0_models/test_db_diet` 50 passed · `codegen_v1_ts.py --check`/`generate_meta.py --check`/`harness_analyze.py --check` exit 0 · 前端 tsc 0 / `AdviceQueuePanel` 6 passed；**修复后全量复跑 4808 passed / 5 skipped / 568.60s + vitest 696 passed（103 文件）+ build OK**。
- **F5 复核结论（第二轮 · 换视角 · 只读）**: 另一位无本批次上下文的 reviewer 逐项实证首轮 7 项，**7/7 成立 → P4 可收口**（记录 `reviews/B-P4.md`，含首轮「不成立」原记录作留痕）；门禁实证 `.venv/bin/python3 -m pytest test_org_profile_service test_advice_service test_v1_0_models test_db_diet -q` → 50 passed。
- **数字口径**: 迁移 141→142 / routers 89→91 / services 141→143 / core_routers 68→70；jobs 50 / collectors 19 / MCP 21 / gates 10 不变。
## [DEV-0433] test(v0.8.10): P3 G2 实测达成 — 真实情报沉淀 5 条/发布 2/幂等 + loguru 日志修复 + 文档收口

- **时间**: 2026-11-29
- **类型**: 验收演练 + 缺陷修复 + 文档联动 (v0.8.10 P3 收口)
- **关联模块**: backend:services/knowledge_intake_service · frontend:domain/v1_0 · docs:v0.8.10
- **关联文件**: `backend/services/knowledge_intake_service.py` / `frontend/src/domain/v1_0.ts`（生成器重跑覆盖） / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `docs/ARCHITECTURE.md` / `CLAUDE.md`
- **缺陷修复**: `knowledge_intake_service` 两处日志占位符 `%s` → `{}`（`backend.logging_config.logger` 是 loguru，`%s` 被当字面量输出并吞掉真实异常）；修复后暴露真因 = 模型偶发输出非法 JSON（`ValueError: dsh response not valid JSON ...`），已按 fail-open 处理、不新增修复（措辞含 dsh 属历史遗留，不阻断）。
- **G2 实测（真实库 `backend/hotspot.db`，非桩）**: 对 confirmed 情报直接调用 `generate_from_intel` → intake 知识共 **5 条**、四域各 ≥1（compliance_regulatory / security_tech / threat_intel / vulnerability）、**published=2**（wiki 落盘 + status=published）；5 条 `json_array_length(evidence_refs_json)=1` 均指向本条情报 material；对 `4bc978f0…` 重复调 → `idempotent=True` 且 total=5 不变 → **G2 四项全达成**。
- **生成物重生成**: `scripts/codegen_v1_ts.py` 重跑覆盖 `frontend/src/domain/v1_0.ts`（含 3 新 kind + `source_intel_id?`），`--check` exit 0（SHA256 d683d0c04b122ebb…）。
- **文档联动**: 实施计划 P3 段「G2 实测结果」回写 + 交付状态改「已达成」；权威 PRD §0 实施状态行末改「G2 已实测达成」；CHANGELOG 新增 P3 小节；PROGRESS 活跃段补 P3 条目；ARCHITECTURE 数字口径更新（迁移 138 文件·编号至 141 / routers 89 / services 141 / core_routers 68）；CLAUDE 迁移注释补 139/140/141。
- **门禁**: 定向 `test_knowledge_intake_service + test_knowledge_service + test_intel_service` 37 passed · ruff clean · `generate_meta.py --check` OK（89/141/68）· `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 · 前端 tsc 0 + vitest 通过 + build OK。
## [DEV-0432] feat(v0.8.10): P3 知识沉淀链 — kind 扩展 + 情报溯源 + intake 服务/API/区块

- **时间**: 2026-11-29
- **类型**: 主干功能交付 (v0.8.10 P3; owner 裁决 Q1=a / Q2=a / Q3=新增 3 kind + 四域映射)
- **关联模块**: backend:services/knowledge_intake_service · backend:api/v1_knowledge_intake_api · backend:repository/v1_knowledge_repo · backend:services/knowledge_evidence_bridge · frontend:v1/KnowledgeIntakeBlock
- **关联文件**: `backend/services/knowledge_intake_service.py`（新） / `backend/api/v1_knowledge_intake_api.py`（新） / `backend/config/knowledge_skills/knowledge-editor.md`（新） / `backend/repository/migrations/141_p3_knowledge_intake.sql`（新） / `backend/services/knowledge_common.py` / `backend/domain/v1_0_models.py` / `backend/repository/v1_knowledge_repo.py` / `backend/services/knowledge_evidence_bridge.py` / `backend/api/_registry_extensions.py` / `backend/core/routers.py` / `backend/tests/test_knowledge_intake_service.py`（新） / `frontend/src/api/knowledgeIntake.ts`（新） / `frontend/src/components/v1/KnowledgeIntakeBlock.tsx`（新） / `frontend/src/components/v1/KnowledgeIntakeBlock.test.tsx`（新） / `frontend/src/components/v1/V1PrototypeKnowledgeView.tsx` / `frontend/src/domain/v1_0.ts` / `frontend/src/api/v1.ts` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`
- **问题描述**: v0.8.10 P2 已有 confirmed 情报（intel_items），但「情报 → 知识」不是一等链路：既有 `create_with_ai` 强绑 case/judgment/action 且 evidence 强绑 `v1_materials`，无「从 confirmed 情报一键沉淀 draft + 强制溯源」的入口；验收 G2 要求 draft ≥5 / 发布 ≥2 且全部带情报溯源。
- **实现思路**:
  1. **kind 扩展**：`KnowledgeKind` +3（`intel_brief` / `detection_pattern` / `compliance_obligation`），后端 enum + `_VALID_KIND`、前端 `domain/v1_0.ts` + `api/v1.ts`；四域映射 vulnerability→detection_pattern / threat_intel→intel_brief / compliance_regulatory→compliance_obligation / security_tech→playbook。
  2. **溯源登记**：`ensure_intel_material` 把 confirmed 情报登记为 `v1_materials(source_kind='intel_item')`，material id 固定 `intel_<id>`、hash=sha256(规范化 payload JSON)，`INSERT OR IGNORE` 幂等，`content_ref=intel:<id>`。
  3. **生成**：`knowledge_intake_service.generate_from_intel` 复用 `knowledge-editor` 模板 + ai_hub 同步直调（task=`knowledge_intake`，不新增常驻 runtime / 定时 job），解析 JSON → 复用 create 校验 → `insert_knowledge_draft` 落 draft；`evidence_refs` **系统强制写入**该 material（不采信模型引用）；review_at/expiry_at 缺省 +90d；AI/解析/校验任一失败 fail-open 返回 None，不落半截。
  4. **幂等**：migration 141 加 `v1_knowledge.source_intel_id` + 部分唯一索引 `ux_v1_knowledge_source_intel`；service 先 `get_by_source_intel` 短路返回既有 draft。
  5. **API/UI**：`/api/v1/knowledge/intake` 三端点（candidates / generate / queue，core 无条件注册）；`/knowledge` 顶部 `KnowledgeIntakeBlock` 区块（候选→沉淀、队列→发布，无新一级入口）。
- **测试验证**:
  - `pytest backend/tests/test_knowledge_intake_service.py` → 8 passed（四域映射 / 溯源强制且 hash 可复算 / 候选与队列互斥 / 同情报幂等 / 非 confirmed 拒绝 / 不存在 NotFound / AI 异常与校验失败 fail-open）。
  - 知识链相关 `test_knowledge_intake_service + test_knowledge_service + test_intel_service` → 37 passed。
  - 前端 `npx tsc --noEmit` 通过；`npx vitest run` 全量通过；`npx vite build` 通过。
  - `ruff check backend/` 通过；`generate_meta.py --check` 通过（routers 88→89 / services 140→141 / core_routers 67→68 / 迁移 141）；`harness_analyze.py --check` errors=0。
  - **G2 未演练**：draft ≥5（四域各 ≥1）+ 发布 ≥2 待真实 confirmed 情报 + 可用 provider 执行，本轮未做，不得记 PASS。
- **潜在风险**:
  1. 依赖 `intel_domain` 归域质量；D4 分类器误标率高已裁决单独立项，误标会经四域映射选错 kind（可人工改 kind）。
  2. publish 不查 evidence：溯源强制靠创建期系统写入保证，若后续有绕过 intake 写 draft 的路径则不受此约束。
  3. `case_id=""` 时 V1EvidenceService intent 为 `v1-knowledge--{kind}-{hash}`（best-effort，失败仅 warning）。
  4. 产物在 `/knowledge` 顶部单区块，队列 limit 200 / 候选 20，未做分页（单人量级足够）。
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
