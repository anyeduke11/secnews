# FR-12 角色 × 技能消费矩阵（v0.11.0 B5，2026-12-13）

依据 PRD FR-12「角色×技能消费矩阵落文档」。实测口径：`data/agent-engine/session-keys.json`（session_key 索引）+ `backend/config/*_skills/*.md`（skill 文件）+ 当轮代码接线点。

## 矩阵

| role | skill 文件（skills.py 注入面） | 消费接线点 | 状态（2026-12-13 实测） |
|---|---|---|---|
| intel | `intel_skills/{compliance_regulatory,security_tech,threat_intel,vulnerability}.md` | `intel_service.extract_payload` → `use_session("intel:{anchor}", "intel", skill=domain)`（v0.9.0 V2/v26） | ✅ 活跃——session-keys 索引 166 条全 intel（最新 2026-12-09） |
| advice | `advice_skills/advisor-qa.md`（本批新增） | `POST /api/v1/advice/{id}/qa` → `advice_qa_service.qa_draft`（自 advice_service/advice_api 拆出，行数守卫） → `use_session("advice:{id}", "advice", skill="advisor-qa")` → 结果合入 `body_json["qa"]` 留痕 | ✅ 机制上线（本批）；真实产出见下文「运行条件」 |
| advice | `advice_skills/advisor.md` | 注意：这是**生成侧模板**，由 `advice_service.load_advisor_template()` 直读文件拼 prompt 送 ai_hub——**不经** skills.py 注入面 | ⚠️ 消费存在但走旧直读路径；迁移到注入面列观察池 |
| knowledge | `knowledge_skills/knowledge-editor.md` | 无接线点 | ⬜ 零消费（候选：知识条目编辑辅助，FR-12 余量/后续批） |
| workflow | `workflow_skills/reporter.md` | 无接线点 | ⬜ 零消费（候选：日报/周报生成走引擎会话，与 FR-14 周报链治理合并评估） |

## 验收映射（PRD FR-12）

- **≥1 非 intel session 产出真实业务数据**：代码面本批达成——`advice:{draft_id}` 命名会话是首个非 intel 生产接线（成功时 `body_json["qa"]` 即真实业务数据留痕）。**真实触达的运行条件**（2026-12-13 实测）：本地引擎进程在跑但客户端 401（`AGENT_ENGINE_TOKEN` env-only，owner 启动 server 的 token 与本 shell 不一致），叠加 ai_hub 全 provider 熔断（R1）——两条都是运行环境态而非代码缺陷。执行序 = owner 在 server 同 env 下对存量 9 条 draft 任一调 `POST /api/v1/advice/{id}/qa`；LLM 恢复窗内产出计入 B6 观察窗复核（与 FR-6 生产 run、FR-7 真实 adoption 同处置）。
- **技能消费 ≥1 并留痕**：`advisor-qa` 走 `compose_system_prompt` 注入 + `test_advisor_qa_skill_discoverable` 钉住可发现性；留痕双落点 = `session-keys.json` 的 `advice:{id}` 行（role=advice）+ 草稿 `body_json.qa`（checked_at/skill/role）。
- **预算守卫（budget 列）生效**：QA 链不创建 `v1_runs`，budget 两列守卫由 FR-6 机制面已接线并钉值（`test_execution_plan.py::test_set_execution_plan_wires_budget_columns`，信封 total_timeout_sec→budget_seconds）；advice 建议→run 立项面（adopt/flow-advance）沿用该守卫，本批无绕过路径（qa 只写 body_json 草稿面）。

## 复跑命令

```bash
# 会话索引角色分布
python3 -c "import json,collections;d=json.load(open('data/agent-engine/session-keys.json'));print(collections.Counter(v['role'] for v in d.values()))"
# QA 面单测
.venv/bin/python3 -m pytest backend/tests/test_fr12_advice_qa.py -q   # 11 passed
# 真实质检（owner, 需与 server 同 AGENT_ENGINE_TOKEN）
curl -sS -X POST http://127.0.0.1:8000/api/v1/advice/<draft_id>/qa
```
