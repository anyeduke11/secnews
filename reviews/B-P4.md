# B-P4 独立复核（v0.8.10 P4 画像与建议）

## 最终结论（第二轮 · 修复轮后换视角）

**成立 · P4 可收口**

首轮判「不成立」的 7 项已逐项修复，第二轮由另一位无上下文的只读 reviewer（视角：契约逐项实证 + 用例可失败性）复核，7/7 均判 **成立**，证据见文末「第二轮复核」。以下首轮原记录保留作审计留痕。

---

## 首轮复核记录（2026-11-29，判不成立）

- 复核日期：2026-11-29
- 批次：P4（org_profile 画像 + 三类场景化建议）
- 视角：spec 契约 / 失败语义（只读代码原文复算 + 真实库 `backend/hotspot.db` 只读 SELECT）
- 复核人：无本批次开发上下文的只读 reviewer；除本文件外未修改任何文件，未执行任何写库/生成端点
- 权威 spec：`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` P4（第 248~262 行）+ `docs/v0.8.10/V0.8.10_PRD.md` §4.5（第 152~160 行）+ owner 裁决 Q1=A / Q2=A / Q3=A / Q4=A
- 本轮改动：`git status` 显示 P2/P3/P4 文件均未 commit；本复核只覆盖 P4 范围内文件

---

## 复核结论

**不成立**

理由（一条）：P4 spec 与随批文档多次明确要求「建议正文强制标注（检测=「AI 草稿，需验证」/ 应急=「仅限授权环境」）」，但代码（`advice_service._normalize_body`）、提示词模板（`backend/config/advice_skills/advisor.md`）、前端区块（`AdviceQueuePanel.tsx`）与真实库 3 条记录均无任何此类标注；`docs/CHANGELOG.md`、`PROGRESS.md`、`DEV_LOG.md` 却宣称「每条建议正文强制标注」已交付 → 文档结论与代码事实相反。另有一条「插入异常被静默吞掉导致落半截且 failed=false」的可复现缺陷（与 spec「不落半截」冲突）。

除上述项外，数据层/幂等锚/服务主链路/API 形状/前端挂载/登记/架构数字门均成立（详见逐项）。

---

## 逐项核对

| 检查项 | 结论 | 证据 / repro 命令与关键输出 |
|---|---|---|
| 1. 迁移 142 表结构与 spec 一致 | 成立 | `backend/repository/migrations/142_p4_org_profile_advice.sql:13-45`：两表字段与 PRD §4.5 第 154/159 行一一对应；部分唯一索引 `ux_advice_drafts_anchor ON advice_drafts(intel_ref, profile_ref, advice_type) WHERE status != 'dismissed'`（:43-45）与 spec 幂等锚逐字一致；`created_at/updated_at` 默认值与 140/141 同款（:22-23,:39-40）；`advice_drafts.case_id` 无 FK，与 intel 同范式。真实库 `sqlite_master` 已应用该唯一索引（见命令 #6 输出）。 |
| 1b. 索引/NOT NULL/默认值合理性 | 部分成立（1 低问题） | `idx_advice_drafts_intel(intel_ref)`（:49-50）是唯一索引最左前缀的纯冗余索引，见问题 7。其余 NOT NULL/默认值合理。 |
| 1c. ID 26 位 Crockford 校验与既有约定一致 | 成立 | `backend/domain/v1_0_models.py` OrgProfile/AdviceDraft 的 `id` 用 `^[A-Z2-7]{26}$`；生成器 `advice_service._new_advice_id:301-308` 与 `org_profile_service._new_profile_id` 同款，与 `case_service` 生成口径一致。 |
| 2. OrgProfile / AdviceDraft / 三枚举定义 | 成立 | `backend/domain/v1_0_models.py` 三个枚举（OrgProfileStatus=active/archived、AdviceType=protection/detection/emergency、AdviceStatus=draft/confirmed/dismissed）+ 两个对象模型齐全；`created_at/updated_at` 必填，repo 均补齐。 |
| 2b. `DOMAIN_MODELS` 仍严格 9 领域对象 | 成立 | `DOMAIN_MODELS` 恰为 Signal/Intel/Knowledge/Case/Judgment/Action/Run/Artifact/Evidence（OrgProfile/AdviceDraft 未混入）；`pytest backend/tests/test_v1_0_models.py` 全绿。 |
| 2c. codegen 显式映射导出且 `--check` 一致 | 不成立 | `--check` exit 0 但无实际导出：`scripts/codegen_v1_ts.py` 的 `interface_order` 不含 OrgProfile/AdviceDraft，`frontend/src/domain/v1_0.ts` 只有三个枚举 type、无 `export interface OrgProfile/AdviceDraft`；`_MODEL_OUTPUT_ORDER` 全仓无引用。见问题 4。 |
| 3. org_profile_repo / advice_repo SQL 与行映射 | 成立 | 列名与 142 严格对应；`list/update/delete/insert/find_active_anchor/set_case_id` 参数化 SQL 正确；`_row_to_draft` 与 `row_to_model` 字段映射无错位。 |
| 4. Q1=A ai_hub 同步直调 + 模板，不依赖 agent_engine | 成立 | `advice_service._default_ai_caller:141-151` → `ai_service.generate_text(messages, task="scenario_advice", ...)`；`load_advisor_template:101-102` 读 `backend/config/advice_skills/advisor.md`；服务未 import 任何 gate/engine 模块。 |
| 4b. Q2=A 画像仅人工 CRUD，无 AI 补项 | 成立（代码），文档漂移另计 | `org_profile_service` 仅 CRUD；无限频/无 AI 补项代码。但 PRD §4.5:154 仍写「AI 可建议补充画像项」→ 见问题 5。 |
| 4c. Q3=A 升格复用 case_service.create_case，仅回填 case_id，status 维持 confirmed，重复升格幂等 | 成立 | `advice_service.escalate:381-425`：`row["case_id"]` 非空即短路返回（:392-393）；`CaseService.create_case(title/question/goal/scope/priority/tags/related_signal_ids/source="advice")`（:411-420）签名与 `backend/services/case_service.py` 实测一致；`set_case_id` 只改 case_id，不改 status；测试 `test_escalate_creates_case_and_is_idempotent` 断言两次升格 case_id 相同。 |
| 4d. Q4=A 确定性 match_score，阈值 0.5，<0.5 跳过 | 成立（含 1 低问题） | `MATCH_THRESHOLD = 0.5`；`generate_for_intel:251-253` 低于阈值 `continue`；测试 `test_low_match_is_skipped` 断言 `ai.calls == 0`。短缩写假命中见问题 3。 |
| 4e. 三类是否每画像一次调用 | 成立 | 循环内每画像仅 `caller(prompt)` 一次（:266-268），一次 JSON 同时产出三类；测试 `test_generate_creates_three_types_with_fixed_labels` 断言 3 条 + 1 次调用。 |
| 4f. 三类强制风险标注 | 不成立 | 全仓无标注实现，见问题 1（含 DB 正文复算）。 |
| 4g. AI/JSON 失败 fail-open 返回 None | 成立 | `:267-275` 调用异常 / 解析失败均 `return None`，此时尚未写库，不落半截。API `advice_api.py:57-61` 映射 `failed = created is None`，items=[]。 |
| 4h. 非 confirmed 情报拒绝生成（异常→状态码） | 成立 | `advice_service:225-226` `raise ConflictException(...)`；全局 `register_exception_handlers`（`backend/main.py:435` + `backend/exceptions.py:43-47,128`）映射 409 `E_CONFLICT`。 |
| 4i. fallback / 未使用参数 / 静默吞异常 | 不成立（1 中问题） | 插入处 `except Exception` 吞掉任意 DB 异常并静默跳过（:290-294），见问题 2。`match_score(item_type)` 参数已使用（:251,:80），`_row_to_draft` 无 fallback 值争议。 |
| 5. API 路由前缀 / 响应形状 / 错误映射 / 行数 / 无条件注册 | 成立 | `org_profile_api.py`（67 行）：prefix `/api/org-profiles`，列表 `{version,items,total}`、单条 `{version,profile}`、POST 201；`advice_api.py`（79 行）：prefix `/api/v1/advice`，列表 `{version,items,counts}`、单条 `{version,advice}`、generate `{version,items,failed}`。`backend/api/_registry_extensions.py:94-97` 无条件 include；`backend/core/routers.py:74-75` 白名单含两模块；`generate_meta --check` core_routers=70 通过。 |
| 6. 前端 api / 组件挂载 | 成立 | `frontend/src/api/orgProfile.ts`、`api/advice.ts` 走统一 `apiFetch/postJSON`（PATCH/POST 均设 JSON header）；`OrgProfileCard` 挂在 `SettingsPage.tsx` 通用区（顺序在 ContentPreferencesCard 之后），`AdviceQueuePanel` 挂在 `SentinelActionPage.tsx`（CaseQueuePanel 之后），未新增一级入口/路由。UI 无风险标注（与问题 1 同源）。 |
| 6b. 两个 colocated 测试覆盖业务意图 | 部分成立 | `OrgProfileCard.test.tsx` 覆盖 list-required / 建后刷新 / 名空阻挡；`AdviceQueuePanel.test.tsx` 覆盖生成三类、确认→升格链、failed 提示。未覆盖：dismiss、编辑、归档、以及 spec 强制标注（因该能力未实现）。 |
| 7. `scripts/retention.json` 登记 | 成立 | `org_profiles`、`advice_drafts` 均已登记为 HOT/keep；`pytest backend/tests/test_db_diet.py` 通过（无遗漏表）。 |
| 8. 文档数字与代码一致 | 成立（数字）/ 计数有误 | `generate_meta --check` 实测 `{"jobs":50,"collectors":19,"routers":91,"services":143,"core_routers":70}`，与 ARCHITECTURE.md / CLAUDE.md / PRD §6.1 / CHANGELOG:12 / PROGRESS / DEV_LOG 一致。测试计数错误见问题 6。 |
| G3 真实库证据 | 成立 | 1 条 org_profiles（「某零售支付机构安全运营中心」）；3 条 advice_drafts（protection/detection/emergency 各 1，status=confirmed，match_score=0.5）；protection.case_id=`DG2U5ZY42PQNAD7BJFWWWIOM5R` 且 `v1_cases` 该行 `status=open`；索引 `ux_advice_drafts_anchor` 存在（见命令 #6）。 |

---

## 发现的问题

### 问题 1（高）：spec 要求的「三类正文强制风险标注」完全未实现，但随批文档宣称已交付

- 要求原文：`docs/v0.8.10/V0.8.10_PRD.md:157-158`「检测 detection …（**强制标注"AI 草稿，需验证"**）」/「应急 emergency …（**强制标注"仅限授权环境"警示**）」；`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md:257` 同。
- 实际：
  - `backend/services/advice_service.py:154-177` `_normalize_body` 只写入 `type`（:172 注释把「写入 advice_type」称作「三类强制标注」），无任何免责文案。
  - `backend/config/advice_skills/advisor.md` 全文无「需验证 / 授权环境 / 免责」指令。
  - `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` 仅渲染「防护建议 / 检测建议 / 应急建议」类型徽标，无标注文本。
  - 真实库 `body_json` 键只有 `items / rationale / type`（见命令 #7）。
- 复现：
  ```
  rg -i "AI 草稿|仅限授权环境|需验证" backend frontend/src
  # → No matches found
  ```
- 连带：`docs/CHANGELOG.md:8`「每条建议正文强制标注「AI 草稿需验证」「仅限授权环境」」、`PROGRESS.md` P4 行、`DEV_LOG.md` DEV-0434 均为未落实的断言；`backend/tests/test_advice_service.py` 头部 docstring 把「强制标注」弱化为「每行自带 type 标注」，测试因此无法捕捉该缺口（Rule 9：测试未编码 WHY）。

### 问题 2（中）：建议插入时 `except Exception` 吞掉任意 DB 异常，导致落半截且 API 报 `failed=false`

- 位置：`backend/services/advice_service.py:290-294`
  ```python
  try:
      advice_repo.insert(draft)
  except Exception as exc:  # UNIQUE 兜底: 并发已写入, 跳过
      logger.warning("advice insert skipped ...")
      continue
  ```
- 与 spec 冲突：实施计划第 257 行「AI/解析/校验任一失败 fail-open 返回 None，**不落半截**」。此处非「并发 UNIQUE」的异常（如 `OperationalError`、schema 不一致）同样被当成跳过，前序已提交的 1~2 类留在库中，而接口返回成功。
- 复现（纯内存 fake，不写库）：
  ```
  .venv/bin/python3 - <<'PY'
  # 假 intel/repo/ai，让第 2 次 insert 抛 sqlite3.OperationalError("disk I/O error")
  ...（脚本见本文件末「复现脚本 A」）
  PY
  # 实际输出：
  # WARNING ... advice insert skipped ... type=detection: disk I/O error
  # returned items: 2 | types: ['protection', 'emergency']
  # failed flag would be: False | rows persisted: 2
  ```
- 建议最小修法（仅记录，未改）：只捕获 `sqlite3.IntegrityError`，其余异常向上抛（由 API 500/`E_INTERNAL` 暴露），或整条建议在单事务内插入。

### 问题 3（中）：`match_score` 短缩写假命中，与自身 docstring 契约矛盾

- 位置：`backend/services/advice_service.py:62-91`。docstring（:67-68）称「单字 / 短缩写不参与，避免 "ai"/"云" 假命中」，但 :89 `lowered in haystack` 对整词无条件子串匹配，短词仍会命中。
- 复现：
  ```
  .venv/bin/python3 -c '...'  # 见「复现脚本 B」
  # 输出: score(tech_stack=["AI"], payload="said email main") = 1.0
  #       score(tech_stack=["SIEM"], payload="nonsense") = 0.0
  ```
- 影响：AI 安全从业者画像常见 `AI`/`SOC` 等词，会让几乎任意英文 payload 得到 ≥0.5 命中并触发生成，弱化「阈值 0.5 精准匹配」的意图。同类假命中易在 `social`→`soc`、`email`→`ai` 上复现。

### 问题 4（中）：codegen「显式映射导出」不成立，`_MODEL_OUTPUT_ORDER` 为死代码

- `frontend/src/domain/v1_0.ts` 只有 `export type AdviceType / AdviceStatus / OrgProfileStatus`，**没有** `export interface OrgProfile` / `AdviceDraft`（`rg "^export (interface|type)" frontend/src/domain/v1_0.ts` 无这两个名字）。
- `scripts/codegen_v1_ts.py:271-283` 的 `interface_order` 不含 OrgProfile/AdviceDraft，故 `--check` 恒绿（生成物与仓库中「同样缺接口」的文件相等）。
- `backend/domain/v1_0_models.py:532-546` 的 `_MODEL_OUTPUT_ORDER` 全仓无任何引用（`rg "_MODEL_OUTPUT_ORDER"` 仅定义处）；:513-515 注释「(codegen 用)」与 :529 注释「由 codegen_v1_ts.py 显式映射导出」均与实际不符。`get_model_by_name` 只覆盖 `DOMAIN_MODELS`，无法按名取到这两个对象。
- DEV_LOG 行 15「仅保留 class 定义 + `_MODEL_OUTPUT_ORDER`/codegen 显式映射」因此是一条无法被代码支撑的结论。
- 复现：
  ```
  python scripts/codegen_v1_ts.py --check ; echo $?      # 0
  rg -n "OrgProfile|AdviceDraft" frontend/src/domain/v1_0.ts   # 仅枚举 type，无 interface
  rg -n "_MODEL_OUTPUT_ORDER" .                         # 仅 v1_0_models.py 定义
  ```

### 问题 5（中）：权威 PRD §4.5 未随 Q1=A / Q2=A / Q3=A 裁决更新（spec 漂移）

- `docs/v0.8.10/V0.8.10_PRD.md:154`「AI 可从 confirmed 情报/知识建议补充项」——与 Q2=A「画像仅人工 CRUD，无 AI 补项」及实现（无该代码）相反。
- `:155`「`/advisor` 角色会话生成」——实现为 ai_hub 同步直调 + 静态模板（Q1=A）。
- `:160`「`create_case_draft` 工具起草 + 人确认」——实现直接 `case_service.create_case`（Q3=A）；`rg "create_case_draft" backend` 无实现。
- 违反根 AGENTS「spec 漂移禁止：实现与 spec 冲突时同 commit 修正文档或代码」。实施计划已按裁决写作，PRD 未同步 → 两份权威文档相互矛盾。

### 问题 6（低）：文档测试计数与实测不符

- `docs/CHANGELOG.md:11` 与 `DEV_LOG.md:16` 写「`test_org_profile_service 7` / `test_advice_service 7` passed」。
- 实测（`pytest --collect-only`）：`test_org_profile_service.py` = **6**，`test_advice_service.py` = **8**（合计 14 与实施计划「定向 14 passed」一致，但 7/7 拆分错误）。
- 复现：`.venv/bin/python3 -m pytest backend/tests/test_org_profile_service.py --collect-only -q | tail -2`（同类命令跑 advice）。

### 问题 7（低）：迁移含冗余索引

- `backend/repository/migrations/142_p4_org_profile_advice.sql:49-50` `idx_advice_drafts_intel(intel_ref)` 是唯一索引 `(intel_ref, profile_ref, advice_type)` 的最左前缀，纯冗余（不改变查询计划质量，只增写放大）。
- 复现：`explain query plan SELECT * FROM advice_drafts WHERE intel_ref=?` 命中 `ux_advice_drafts_anchor`，`idx_advice_drafts_intel` 永不被选用。

---

## 缺口（无法判定）

1. 全量回归「4807 passed / vitest 695 passed（103 files）」未复跑（全量 pytest 约 566s、vitest 全量耗时更长，超出本次定向复核预算）；本复核只复跑 P4 定向用例（14 passed）、两个 colocated 前端测试、`tsc --noEmit`、ruff、harness、codegen、generate_meta 全绿。全量声明无法判定。
2. 并发升格幂等：`escalate` 的幂等依赖「读 row.case_id 再写」，无 CAS/唯一约束保护；两个并发请求可能各建一个 case。顺序重复升格已由测试覆盖（成立），并发行为无法在本轮只读条件内判定。
3. P4 未实现「强制标注」带来的 UI 呈现无参考实现，无法判定是否另有前端样式（已用全仓 grep 确认无对应文案，故判为缺失而非无法判定；此条仅记录判断依据）。

---

## 复算命令与关键输出

1. `python scripts/generate_meta.py --check` → exit 0
   ```
   OK: ARCHITECTURE.md matches code ({"jobs": 50, "collectors": 19, "routers": 91, "services": 143, "core_routers": 70})
   OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
   ```
2. `python scripts/codegen_v1_ts.py --check` → exit 0（注意：绿 ≠ 导出，见问题 4）
3. `.venv/bin/python3 -m pytest backend/tests/test_org_profile_service.py backend/tests/test_advice_service.py backend/tests/test_v1_0_models.py backend/tests/test_db_diet.py -q --tb=short` → `49 passed`
4. `.venv/bin/python3 -m ruff check backend/` → All checks passed；`python scripts/harness_analyze.py --check` → exit 0
5. `cd frontend && npx tsc --noEmit` → 无输出（exit 0）；`npx vitest run src/components/settings/OrgProfileCard.test.tsx src/components/sentinel/advice/AdviceQueuePanel.test.tsx` → 通过
6. 只读 SELECT（`file:backend/hotspot.db?mode=ro`）：
   ```
   profiles: (1, '某零售支付机构安全运营中心')
   advice: [('detection','confirmed',0.5,None),('emergency','confirmed',0.5,None),('protection','confirmed',0.5,1)]
   case:   [('DG2U5ZY42PQNAD7BJFWWWIOM5R','open')]
   indexes: ux_advice_drafts_anchor = CREATE UNIQUE INDEX ... ON advice_drafts(intel_ref, profile_ref, advice_type) WHERE status != 'dismissed'
   ```
7. `body_json` 键复算 → `['items','rationale','type']`（无任何风险标注字段/文案）

### 复现脚本 A（问题 2）
```python
import json, sqlite3
from backend.services import advice_service as svc
TS="2026-01-01T00:00:00+00:00"
INTEL={"id":"I"*26,"status":"confirmed","payload":json.dumps({"content":"SIEM 平台漏洞"}),
       "item_type":"vulnerability","intel_domain":"vulnerability","confidence":"high"}
PROFILE={"id":"P"*26,"name":"p","industry":None,"tech_stack_json":json.dumps(["SIEM"]),
         "compliance_obligations_json":"[]","environment":None,"tlp_preference":None,
         "status":"active","created_at":TS,"updated_at":TS}
class IntelRepo:
    def get(self,_id): return dict(INTEL)
class ProfileRepo:
    def list_profiles(self,status=None): return [dict(PROFILE)]
class KnowledgeRepo:
    def get_by_source_intel(self,_id): return None
class AdviceRepo:
    def __init__(self): self.rows={}; self.inserts=0
    def find_active_anchor(self,**_): return None
    def insert(self,d):
        self.inserts+=1
        if self.inserts==2: raise sqlite3.OperationalError("disk I/O error")
        r=dict(d); r["body_json"]=json.dumps(d["body"]); r["knowledge_refs_json"]=json.dumps(d["knowledge_refs"])
        r["case_id"]=""; r["created_at"]=TS; r["updated_at"]=TS; self.rows[d["id"]]=r
    def get(self,_id): return self.rows.get(_id)
out=json.dumps({t:{"items":["步骤1"]} for t in ("protection","detection","emergency")},ensure_ascii=False)
repo=AdviceRepo()
res=svc.generate_for_intel("I"*26,repo=repo,profile_repo=ProfileRepo(),intel_repo=IntelRepo(),
                           knowledge_repo=KnowledgeRepo(),ai_caller=lambda p: out)
print(len(res or []), [r["advice_type"] for r in (res or [])], res is None, len(repo.rows))
# -> 2 ['protection','emergency'] False 2
```

### 复现脚本 B（问题 3）
```python
from backend.domain.v1_0_models import OrgProfile
from backend.services.advice_service import match_score
ts="2026-01-01T00:00:00Z"
p=OrgProfile(id="A"*26,name="t",tech_stack=["AI"],created_at=ts,updated_at=ts)
print(match_score(p,{"a":"said email main"}))   # -> 1.0
```

---

## 第二轮复核（修复轮后 · 换视角 · 只读）

- 复核日期：2026-11-29
- 复核人：另一位无本批次开发上下文的只读 reviewer；视角 = 契约逐项实证 + 用例可失败性；除本文件外未修改任何文件
- 约束：不信文档结论，全部自复算

### 逐项结论（对应首轮 7 项）

1. **风险标注 — 成立**：`advice_service._normalize_body` 按 `_RISK_NOTICE` 确定性写 `body.notice`（detection="AI 草稿，需验证" / emergency="仅限授权环境" / protection=None，`advice_service.py:42-45,195`）；`AdviceQueuePanel.tsx:273-279` 渲染 `body.notice`；`test_advice_service.py:91-95` 三态断言通过。
2. **插入异常收窄 — 成立**：插入块仅 `except sqlite3.IntegrityError`（`advice_service.py:311-315`）；另一处 `except Exception`（:290）为 AI 调用 fail-open，符合 spec，非插入路径。
3. **match_score 词边界 — 成立（用例可失败）**：`_term_matches`（:108-115）ASCII 用 `(?<![0-9a-z])term(?![0-9a-z])`，CJK 子串；若改回子串，`"AI"` 必命中 `"said email main"` → `test_match_score_ascii_word_boundary`（:252）`==0.0` 断言即红。
4. **codegen 诚实性 — 成立**：`_MODEL_OUTPUT_ORDER`（:533-545）仅 9 对象 + EvidenceRef/Step；`DOMAIN_MODELS` 恰 9 个；`codegen_v1_ts.py --check` exit 0（SHA256 dfba72e1…）；两模型 interface 手写于 `frontend/src/api/orgProfile.ts:13-24`、`advice.ts:23-36`。
5. **PRD §4.5 对齐 — 成立**：PRD:154-160 与代码一致（Q1 ai_hub `task="scenario_advice"`+advisor.md :161-171 / Q2 仅人工 CRUD / Q3 `case_service.create_case(source="advice")` 且 escalate 不改 status :398-443 / Q4 阈值 0.5）；`test_confirm_dismiss_conflicts_and_escalate:212` 断言升格后 `status=="confirmed"`。
6. **测试计数 — 成立（15）**：`--collect-only` → 15 collected；org_profile=6 + advice=9 与文档一致。
7. **迁移 142 索引 + retention — 成立**：142 全文无 `idx_advice_drafts_intel`，仅 `ux_advice_drafts_anchor`(部分唯一)/`idx_advice_drafts_status_type`/`idx_advice_drafts_profile`；`scripts/retention.json:793,806` 已登记两表，`test_db_diet` 通过。

### 门禁实证

```
.venv/bin/python3 -m pytest backend/tests/test_org_profile_service.py \
  backend/tests/test_advice_service.py backend/tests/test_v1_0_models.py \
  backend/tests/test_db_diet.py -q
→ 50 passed, 1 warning in 3.97s
```

首轮「未复跑全量回归」一项已关闭。注：全量回归由批次侧在修复后复跑并记录（round-2 reviewer 未自跑全量，只跑定向），`pytest backend/tests/` → **4808 passed / 5 skipped / 568.60s**；`npx vitest run` → **103 文件 / 696 passed**；`npx vite build` exit 0。

### 第二轮总判定

**P4 可收口**