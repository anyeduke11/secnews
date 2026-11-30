# B-P3 独立复核（v0.8.10 P3 知识沉淀链）

- 复核日期：2026-11-29
- 批次：P3（知识沉淀链）
- 视角：数据 / 不变量（真实库 `backend/hotspot.db` 只读查询 + 代码原文复算）
- 复核人：无本批次开发上下文的只读 reviewer；除本文件外未修改任何文件
- 权威 spec：`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` 第 168~223 行（P3 C1~C6 + 验收 G2 + G2 实测结果）

---

## C1 kind 扩展 + 数据层

结论：**成立**

- `backend/domain/v1_0_models.py:172-174` 有 `intel_brief` / `detection_pattern` / `compliance_obligation` 三值；`:450` `source_intel_id: str | None = None`。
- `backend/services/knowledge_common.py:66` `_VALID_KIND` 含三值（与既有 5 值并列）。
- `backend/repository/v1_knowledge_repo.py:28,40` insert 增列 `source_intel_id`；`:116` `list_intake_drafts` 条件 `status='draft' AND source_intel_id IS NOT NULL`；`:122` `get_by_source_intel`。
- 前端 `frontend/src/domain/v1_0.ts:33` `KnowledgeKind` 含三值；`:265` `source_intel_id`；`frontend/src/api/v1.ts:443` 同步。
- codegen 一致门实测 exit 0（见文末命令 #5）。

## 迁移 141

结论：**成立**

- `backend/repository/migrations/141_p3_knowledge_intake.sql`：`ALTER TABLE v1_knowledge ADD COLUMN source_intel_id TEXT` + 部分唯一索引 `ux_v1_knowledge_source_intel ... WHERE source_intel_id IS NOT NULL`。
- 真实库已应用：`PRAGMA table_info(v1_knowledge)` 第 23 列 = `source_intel_id|TEXT`；`PRAGMA index_list` 含 `ux_v1_knowledge_source_intel|unique`，`sqlite_master.sql` 原文确认带 `WHERE source_intel_id IS NOT NULL`。
- 溯源列真实名确认为 `evidence_refs_json`（`PRAGMA table_info` 第 6 列），与本复核查询口径一致。

## C2 证据桥（溯源强制）

结论：**成立**

`backend/services/knowledge_intake_service.py`：
- `ensure_intel_material`（:79-117）`INSERT OR IGNORE INTO v1_materials ... ('intel_item', ...)`，`material_id = intel_<id>`，`content_ref = intel:<id>`，`fetched_by='knowledge_intake'`；重复调用幂等（OR IGNORE）。
- hash 口径（:65-76）：`json.dumps({intel_id, intel_domain, anchor_hotspot_id, payload}, ensure_ascii=False, sort_keys=True)` → `sha256`。复算 2 条真实情报，与 `v1_materials.content_hash` **逐字匹配**（见命令 #3）。
- 证据强制（:238-239）：`parsed["evidence_refs"] = [material]`，注释与实现一致，模型自报被整体覆盖；随后 `_validate_create_payload` + `_validate_evidence_hashes` 二次校验（`backend/services/knowledge_ai.py:55-65` 为真实 DB 查 hash 比对，非空转）。
- 幂等短路在模型调用之前（:215-218 `get_by_source_intel` → 返回 `idempotent=True`），单测 `test_generate_is_idempotent_per_intel` 断言幂等命中时 `pytest.fail` 若再调模型。
- fail-open：模型/解析失败（:231-236）与校验失败（:245-259）均 `return None`，不进入 `insert_knowledge_draft`，不落半截知识。

## C3 服务层

结论：**成立**

- 非 confirmed 拒绝（:212-213）`raise InvalidParamException("仅已确认情报可沉淀为知识")`，在读/写任何知识之前；不存在情报 `NotFoundException`（:209-210）；域无映射（:220-222）。
- 四域映射（:35-40）与 owner 裁决 Q3 一致：vulnerability→detection_pattern / threat_intel→intel_brief / compliance_regulatory→compliance_obligation / security_tech→playbook；真实库 5 条记录 kind↔域全部符合（见 G2）。
- `backend/config/knowledge_skills/knowledge-editor.md` 存在，含只输出 JSON / prerequisites 非空 / review_at 必填 / 不编造 CVE 与组织等硬约束；`_build_prompt` 注入模板并替换 `{{kind}}`。
- `backend/services/knowledge_evidence_bridge.py:25,50` `insert_knowledge_draft` 增 `source_intel_id` 参数并写入 body。
- 依赖方向：服务仅 import repository / services / exceptions / logging_config，无 `backend.api` 反向依赖。

## C4 API

结论：**成立**

- `backend/api/v1_knowledge_intake_api.py`（63 行，≤150）三端点：`GET /candidates`、`POST /generate`（无 intel_id 400 `E_VALIDATION`；generate 返回 None → 502 `E_AI_GENERATION`）、`GET /queue`；重活走 `asyncio.to_thread`。
- 无条件注册：`backend/api/_registry_extensions.py:91-93` 直接 `app.include_router(..., tags=["v1-knowledge"])`（无 gate 守卫，与 `intel_api` 同款）；该文件即任务所述 `backend/_registry_extensions.py` 的实际路径（`backend/api/` 下）。
- `backend/core/routers.py:73` 白名单含 `"v1_knowledge_intake_api"`；`generate_meta.py --check` core_routers=68 通过，说明白名单与注册集合未漂移。

## C5 前端区块

结论：**成立**

- `frontend/src/components/v1/KnowledgeIntakeBlock.tsx` 存在（候选→「沉淀为知识」；待发布队列→「发布」带 `expected_revision = k.revision ?? 1`；幂等提示区分 `r.idempotent`）。
- 挂载点 `frontend/src/components/v1/V1PrototypeKnowledgeView.tsx:166`（`KnowledgeView` 顶部、`SectionTitle` 之下），`KnowledgeView` 即 `frontend/src/components/v1/V1Prototype.tsx:15,26` 的全页视图。
- 路由：`frontend/src/routes/index.tsx:121` 仍是既有 `/knowledge/v1` → `P.KnowledgeV1Page`；全前端 grep `intake` 在 `App.tsx` / `routes/*.tsx` 无新增路由，未新增一级入口/新壳。
- colocated 测试 `KnowledgeIntakeBlock.test.tsx` 存在（本次未执行 vitest，非本复核强制项）。

## C6 测试与收口

结论：**成立**

- `backend/tests/test_knowledge_intake_service.py` 8 个用例，实测 `8 passed`（1 warning），覆盖四域映射 / 溯源强制 / 同情报幂等 / 非 confirmed 拒绝 / NotFound / AI 失败 / 校验失败 / 候选过滤。
- ruff 两文件 `All checks passed!`（exit 0）。
- DEV-0432 在 `DEV_LOG.md:19` 与 `DEV_LOG_INDEX.md:11`；`docs/v0.8.10/V0.8.10_PRD.md:227` P3 行；权威 PRD §4.3 实施状态段含 P3 交付描述。
- `generate_meta.py --check`：routers 89 / services 141 / core_routers 68，exit 0。

## G2 实数据核对（真实库只读）

结论：**成立**

`SELECT` 结果（`v1_knowledge WHERE source_intel_id IS NOT NULL`，共 **5** 条）：

| id | kind | status | intel_domain | wiki_path |
|---|---|---|---|---|
| H4L467… | compliance_obligation | draft | compliance_regulatory | — |
| DCC6TS… | playbook | published | security_tech | items/knowledge_DCC6TS….md |
| YGTEQW… | detection_pattern | published | vulnerability | items/knowledge_YGTEQW….md |
| NOXB3E… | intel_brief | draft | threat_intel | — |
| XSWYIL… | detection_pattern | draft | vulnerability | — |

- a) 条数/四域：总数 5，域集合 {compliance_regulatory, security_tech, threat_intel, vulnerability}，四域各 ≥1（vulnerability 2 条）。kind↔域映射与 C3 映射表逐条一致。
- b) published = **2**（DCC6TS / YGTEQW），≥2 达成；两条 `wiki_path` 对应文件在 `llm-wiki-2.0/items/` 实际存在（7975B / 6336B，mtime 11-29 15:52）。
- c) 每条 `json_array_length(evidence_refs_json)=1`；5 条 material_id 均形如 `intel_<source_intel_id>`；`v1_materials` 中 5 个对应行 `source_kind='intel_item'`、`content_ref='intel:<id>'`，hash 与复算一致。
- d) 幂等锚点：`GROUP BY source_intel_id HAVING COUNT(*)>1` 返回空集；部分唯一索引在库中生效。
- 非 confirmed 不可生成：库中 rejected 5 / confirmed 12，拒绝路径为代码前置 raise（C3）+ 单测，本次未对真实库触发写操作（只读约束）。

观察项（不构成本项不成立，供 owner 判断）：
1. `v1_materials` 存在 2 条无对应知识的残留：`intel_a7863e9b…`（threat_intel，confirmed）与 `intel_b8561c2f…`（vulnerability，confirmed）。二者是在 AI 调用前登记的素材，随后生成失败 fail-open 未回滚 material。无 `v1_knowledge` 行，符合「不落半截知识」，但素材侧留下孤儿。
2. 两条 published 的 wiki 文件出现 **双 frontmatter 块**（第一块 `id: knowledge_<kid>` 由 `WikiFs.write_item` 写入，第二块 `id: <kid>` 来自 `_write_wiki` 自拼 content 又内嵌一段 frontmatter）。根因在既有 `backend/services/knowledge_service.py:150-162`（P3 未改 publish 路径，spec 亦明确 publish 复用既有实现）；既有文件 `knowledge_VWUALYD7….md` 亦存在同类内嵌痕迹，判定为历史缺陷而非 P3 引入，但新发布的两条文件如实带出该缺陷，wiki 真源 frontmatter 质量受损。

---

## 实际运行命令与关键输出

1. `sqlite3 -readonly backend/hotspot.db "PRAGMA table_info(v1_knowledge);"` → 第 23 列 `source_intel_id|TEXT`；`PRAGMA index_list` → `ux_v1_knowledge_source_intel|1|c|1` 且 `sqlite_master.sql` 含 `WHERE source_intel_id IS NOT NULL`。
2. `SELECT k.id,k.kind,k.status,k.source_intel_id,i.intel_domain,k.wiki_path FROM v1_knowledge k LEFT JOIN intel_items i ON i.id=k.source_intel_id WHERE k.source_intel_id IS NOT NULL` → 5 行（表见上）。
3. Python 复算 hash（sort_keys 规范化 JSON）：`3c7024af… match= True`、`4bc978f0… match= True`。
4. `sqlite3 ... "SELECT source_intel_id,COUNT(*) ... GROUP BY ... HAVING COUNT(*)>1;"` → 空输出（无重复）。
5. `.venv/bin/python3 scripts/codegen_v1_ts.py --check` → `OK: .../domain/v1_0.ts 与 Pydantic 模型一致`，exit 0。
6. `.venv/bin/python3 scripts/generate_meta.py --check` → `OK: ... ({"jobs": 50, "collectors": 19, "routers": 89, "services": 141, "core_routers": 68})`，exit 0。
7. `.venv/bin/python3 -m pytest backend/tests/test_knowledge_intake_service.py -q` → `8 passed, 1 warning in 1.71s`。
8. `.venv/bin/python3 -m ruff check backend/services/knowledge_intake_service.py backend/api/v1_knowledge_intake_api.py` → `All checks passed!`，exit 0。
9. `ls -la llm-wiki-2.0/items/knowledge_DCC6TS….md …YGTEQW….md` → 两文件存在。
10. `grep -rn "v1_knowledge_intake" backend/` → `backend/api/_registry_extensions.py:92-93`、`backend/core/routers.py:73`。

未执行（非本复核强制项 / 不适用）：前端 vitest、vite build、`harness_analyze.py --check`、真实库写入型演练（只读约束）。

---

## 总体结论

**成立 · 可收口**

C1~C6 与 G2 全部成立：G2 四项（intake 知识 5 条且四域各 ≥1 / published=2 且 wiki 落盘 / evidence_refs 单条且指向 `intel_item` 素材且 hash 可复算 / 幂等唯一无重复 + 非 confirmed 前置拒绝）在真实库与代码两侧均可复现。

附带两条观察项（不阻断收口，建议单独登记）：素材侧孤儿 material 2 条；既有 `_write_wiki` 导致新发布 wiki 文件双 frontmatter（历史缺陷，非 P3 引入）。
