# DEV_LOG 归档：DEV-0559 ~ DEV-0559

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-17 01:03 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0559] 2026-12-13 · v0.11.0 B5 FR-12 Pi 多角色消费——advice 角色质检面 + 角色×技能矩阵

- **时间**: 2026-12-13 09:30–10:10
- **类型**: 功能实现（v0.11.0 B5 第四 FR，PRODUCT_DESIGN §4 角色×技能矩阵落点）
- **关联文件**: 新 `backend/config/advice_skills/advisor-qa.md`、新 `backend/services/advice_qa_service.py`（qa_draft + 消毒三函数, 自 advice_service 拆出）、新 `backend/api/advice_qa_api.py`（POST /{id}/qa, 自 advice_api 拆出, 同前缀注册于 _registry_extensions）、`backend/repository/advice_repo.py`（write_qa）、`backend/tests/test_fr12_advice_qa.py`、`docs/v0.11.0/FR12_ROLE_SKILL_MATRIX.md`；`generate_meta --fix` 数字同步（routers 85→86 / services 154→155, ARCHITECTURE/AGENTS×3/README/PROJECT/CLAUDE）
- **问题描述**: 166 session 全 role=intel（advice/knowledge/workflow 三 skill 零消费）——引擎多角色能力面从未生产使用；PRD 建议激活 advice 角色做「画像补齐后建议质检/摘要」。
- **实现思路**: 质检面选 **draft 维度命名会话**而非 tick 隐式触发：① 新 skill `advisor-qa.md`（四维检查：相关性/证据/可执行性/风险标注；裁决规则 编造→reject、有疑→needs_fix、全过→pass）——与生成模板 advisor.md 分离，**advisor.md 是生成侧直读模板（不经 skills.py 注入面），QA 走注入面**，矩阵文档把这条区分写明防误读；② `qa_draft` 按 `advice:{draft_id}` use_session（key 落 session-keys 索引=可取证「哪次会话质检的」），用户消息只放草稿数据块（注入去重取舍与 intel_service v26 同型）；③ 结果消毒：verdict 越枚举钉成 needs_fix 并追加 issue（有疑点交人工，不静默放行）、issues 单条 ≤100 字 ×20 条、summary ≤400 字，然后**合入 body_json["qa"] 留痕**（沿用 dismiss 留痕先例，不新增列/迁移——PRD §5.4 改动边界）；④ 失败全路径 fail-soft（引擎不可达/回合 error/无 JSON/超时 → ok=False+error，**不写脏痕**）；⑤ 端点 `POST /api/v1/advice/{id}/qa`（asyncio.to_thread，get_draft 404 先于引擎触达）。
- **核心变更**: 首个非 intel 角色的引擎会话生产接线落地；角色×技能消费矩阵文档上线（intel 活跃 / advice-qa 本批激活 / advisor.md 直读路径与 knowledge-editor·reporter 零消费各自去向写明）。行数守卫处置：qa 直加使 advice_api 163>150、advice_service 938>800（api 豁免清单**单调收缩禁新增**）→ 按 R3 拆分先例落 `advice_qa_api.py`/`advice_qa_service.py`（URL 不变, 同前缀注册）, 主文件回 149/791 行, 不留新行数债（FR-14 工程债批正是要清这类账）。
- **测试验证**（实测）: 新 `test_fr12_advice_qa.py` → **11 passed**（成功留痕+调用钉值 / prompt 数据块不含生成模板 / 引擎不可达 body 不动 / 无 JSON 不落痕 / 超时 / 轮询中断 / 非法 verdict 钉值 / 消毒截断 / advisor-qa 可发现+注入 / write_qa 缺行 0 / 端点注册+404）· `-k advice` 全族 **95 passed** 无回归 · 后端全量 **5,212 passed / 5 skipped**（459.84s；5,201+11） · ruff ✓。真实非 intel 产出实测受阻于运行环境（引擎进程 401：AGENT_ENGINE_TOKEN env 不一致 + ai_hub 全 provider 熔断 R1），执行序与复跑命令落 `FR12_ROLE_SKILL_MATRIX.md`（owner 同 env 触发），计 B6 观察窗（同 FR-6/FR-7 两层制）。
- **潜在风险**: ① QA 依赖引擎回合，LLM 供应崩塌期端点恒 fail-soft ok=False——机制可用≠内容可用，B6 窗满前面板/统计勿把它读成「质检全部通过」；② qa 写在 body_json 内与生成内容同列共存，未来若加 QA 历史需换独立表（当前只保留最近一次）；③ tick 自动 QA（草稿生成后小批量自动质检）未接——列观察池，等真实回合成功率稳定再扩面，避免熔断期 job 空转刷 session-keys。
