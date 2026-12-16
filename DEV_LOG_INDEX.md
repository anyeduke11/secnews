# DEV_LOG 全量索引

> 共 437 条（主文件 14 条 + 归档 423 条）；最后更新 2026-12-16 11:40。
> 由 `~/.ai-usage/scripts/split_devlog.py` 生成。
> `DEV_LOG.md` 保留最近 14 条全文，其余见 `docs/devlog/`。
> 口径说明：raw `## [` header 共 444 个 = 解析条目 437 + 7 个复合/字母后缀 header（形如 `DEV-0257..0262` · `DEV-0176b`），不被脚本 `ENTRY_RE` 识别，作为前一条目正文被逐字保留；另有编号复用条目（同一编号多条不同记录），编号不唯一，定位请用标题+时间。

| 编号 | 时间 | 标题 | 关联文件 | 一句话结论 |
| --- | --- | --- | --- | --- |
| [DEV-0572] | 2026-12-16 | 2026-12-16 · 后端可选路径依赖清零（5 包）+ 前端 browserslist 安全升级 | `backend/requirements-optional.txt`（追加 5 条下限约束）、`frontend/pa | 依 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1（三维判据：实际兼容性 + 爆炸半 |
| [DEV-0571] | 2026-12-16 | 2026-12-16 · API 全量实测报告的二次审计与修订（独立复核落地，零生产代码改动） | `docs/audit/API_FULLSWEEP_2026-12-16.md`（修订：§0 双口径、D4 计数、D3  | 派无上下文只读 reviewer（只给 token 接线 + 8 项断言清单 + 只读约束），逐条复算而非背书；本人再对 reviewer  |
| [DEV-0570] | 2026-12-16 | 2026-12-16 · 修 test_intel_gate_service 三条时间炸弹 + np | `backend/tests/test_intel_gate_service.py`（三条用例时间来源相对化）、`.gi | ① 复用 DEV-0565「测试与墙钟解耦」手法：文件内新增 `_now_iso(minutes_ago)` helper，用 `datet |
| [DEV-0569] | 2026-12-15 | 2026-12-15 · 深度解读第一性原理分析与自适应解读方案（设计方案 + demo，零生产代码 | `docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`（新，设计方案 | 第一性原理推出解读本质 = 把外部文档转换为读者决策所需的最小认知差分，据此提出 A1–A4 四条属性并逐条对照现状（A2/A4 违背）。方 |
| [DEV-0568] | 2026-12-14 | 2026-12-14 · v0.11.0 B6 文档收口三件（根 PROGRESS 头部对齐 + C | `PROGRESS.md`（头部）、`CHECK_LOG.md`（追加 CHECK-0007）、`DEV_LOG.md` | ① 根 PROGRESS 只改头部：现状块指向 `docs/v0.11.0/PROGRESS.md`，门禁基线取该面板头部与 DEV-056 |
| [DEV-0567] | 2026-12-13 | 2026-12-13 · v0.11.0 B6：spec 验收首跑落档 + FR-1 P95 基线补 | `reviews/v0.11.0-spec-acceptance.md`（agent 产出入册）、`reviews/v0 | P95 用副本库临时实例采集避免触活库（`HOTSPOT_DB_PATH=/tmp/p95_base.db` + 8100 后端 + vit |
| [DEV-0566] | 2026-12-13 | 2026-12-13 · v0.11.0 B6：独立 E2E 首跑落档 + D1 裁决不成立（补三面 | `reviews/v0.11.0-e2e/E2E_REPORT.md`（agent 产出，主线零改动）+ `review | E2E 报告与裁决双件入册；advice generate failed 面 3 钉测；161 自愈迁移（169 文件口径）；FR-14②  |
| [DEV-0565] | 2026-12-13 | 2026-12-13 · v0.11.0 CI 红修复：FR-13 日桶测试锚定今日时刻（跨午夜 f | `backend/tests/test_fr13_learning_loop.py`（`_attention` 拆出 ` | 日桶断言跨午夜/跨时区免疫；helper 拆分供后续 date 用例复用。 |
| [DEV-0564] | 2026-12-13 | 2026-12-13 · v0.11.0 B6 硬步骤：FR-16 keygen 正式密钥对 + 自 | `backend/license/license_service.py`（`PUBLIC_KEY_B64` 开发占位 ` | 许可签发链从占位转正式：公钥常量入册 + 本机 365 天 pro 激活码已签发待激活；轮换/保管语义写进常量注释。 |
| [DEV-0563] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 R4 复验残余处置（MCP 启动差集告警守卫 + N | `backend/services/mcp_registry_service.py`（66→112 行：`enabled | 分两层，只先做无争议的一层。① **告警层（本轮落地）**= R4 建议 (b)：差集检查放**服务层**（`mcp_registry_se |
| [DEV-0562] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 复核 R1/R2/R3 三视角回改（errors 契 | `backend/services/info_filter_gate.py`（errors 写入方 + 日志键）；`ba | errors 契约从「文档声称」变成「有写入方+有测试」；MCP 卡在默认配置下真正可用；素材页无未裁决项被写成已定。 |
| [DEV-0561] | - | 2026-12-13 · feat(v0.11.0 B5): FR-18 MCP 产品化 surfa | `backend/repository/mcp_tool_registry_repo.py`（update_enable | ① registry 现状与代码清单漂移（活库 23 行 vs MCP_TOOLS 21——dsh_analyze/dsh_session  |
| [DEV-0560] | - | 2026-12-13 · feat(v0.11.0 B5): FR-14 工程债与数据卫生 — S1 | `ruff.toml`（S110 入 select、ignore 删除、scripts 豁免）；backend 45 文 | 见关联文件；backend 生产逻辑改动仅 info_filter_gate/collect 两文件（⑥），其余全为注释行/新增文件。 |
| [DEV-0559] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 FR-12 Pi 多角色消费——advice 角色质 | 新 `backend/config/advice_skills/advisor-qa.md`、新 `backend/se | 质检面选 **draft 维度命名会话**而非 tick 隐式触发：① 新 skill `advisor-qa.md`（四维检查：相关性/证 |
| [DEV-0558] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 FR-13 学习回路面板与阅读回流复活 | `frontend/src/components/knowledge/ReviewMode.tsx`（埋点）、`Revi | ① 埋点接 ReviewMode：`currentReview` 为 `entity_type==='knowledge_item'` 时  |
| [DEV-0557] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 FR-11 llm_pi_service 旁路收敛（ | `backend/services/llm_pi_service.py`、`backend/tests/test_llm | D13=b = 旁路保留 + **等效检查** + **显式豁免登记**（c 退役编排层列 v1.0.0 后方向）：① `call()` 在 |
| [DEV-0556] | 2026-12-13 | 2026-12-13 · v0.11.0 B5 FR-10 TLP 分级实化（C6 空机制 → 服务 | `backend/agent_engine/outbound.py`、`backend/api/agent_engine | 判定放**网关服务端**（唯一全流量必经点）：① `resolve_level(explicit, kinds, rules)` 三级——显 |
| [DEV-0555] | 2026-12-13 | 2026-12-13 06:30–07:10 · v0.11.0 B4 复验轮：F-I 重做（tri | `scripts/fr9_alert_triage.py`、`backend/tests/test_fr9_writeb | 判定改两层：**detail JSON 的 `drill` 键存在时布尔真值即权威**（true→drill_test，源头 HOTSPOT |
| [DEV-0554] | 2026-12-13 | 2026-12-13 · v0.11.0 B4 复核回改（R1 锁表补全 + triage 条件化  | `backend/license/gate.py`、`backend/tests/test_fr16_license.p | ① 锁表补两前缀（proposals/artifacts 全写方法），头注释按切分表三行重排，钉值测试扩 8 前缀 + `license_i |
| [DEV-0553] | 2026-12-13 | 2026-12-13 · v0.11.0 B4 FR-17：签名降级交付（D10=b）三文档 + 豁 | `docs/v0.11.0/SIGNING_RUNBOOK.md`（新）、`docs/v0.11.0/INSTALL_U | 三件套——① 签名流程 runbook（codesign 自底向上签 PyInstaller 树 → notarytool submit → |
| [DEV-0552] | 2026-12-13 | 2026-12-13 · v0.11.0 B4 FR-9：Pi 受控写回白名单 + 告警闭环（升级  | `backend/agent_engine/write_ops_registry.py`（新）、`backend/age | (1) **第二注册面与 GET 红线完全隔离**——`write_ops_registry.py` 平行模块，不改 `add_endpoi |
| [DEV-0551] | 2026-12-13 | 2026-12-13 · v0.11.0 B4 FR-16 许可与试用机制（Ed25519 离线激活 | 新建 `backend/license/{__init__,license_service,gate}.py`、`bac | - 状态存储用 settings KV 单键 `license.v1`（先例 llm_degraded_mode：运行时可变状态不建新表不占 |
| [DEV-0550] | - | 2026-12-13 · v0.11.0 B3 复核 R1 回改（FR-7 窗口格式 + my_de | `backend/services/knowledge_reuse.py`、`backend/tests/test_fr | ① 窗口比较两侧同格式——cutoff 在 Python 侧 `(now(tz utc)-30d).isoformat()` 参数绑定，禁  |
| [DEV-0549] | 2026-12-13 | 2026-12-13 · v0.11.0 B3 复用+首印象：FR-8 读取面 3→11 + FR- | `backend/agent_engine/tools_registry.py`（白名单 3→11）、`backend/ | (1) **FR-8 只扩白名单不放松红线**——GET-only/静态路径/双保险过滤全部不动；run 详情/回执原路径是 `/{run_ |
| [DEV-0548] | 2026-12-13 | 2026-12-13 · v0.11.0 B2 复核 R1 双视角回改（sweep 保护人工回退 + | commit `bd53892d`（兼容视角 P1-P6）+ `df6e906f`（链正确性 P1-P6）+ 本批 N1 | (1) sweep 循环开头对 `status_source=='human'` 直接 continue（不确认/不归档/不计溢出）——「人 |
| [DEV-0547] | 2026-12-13 | 2026-12-13 · v0.11.0 B2-FR-5 审批一屏：六步流服务+API+steppe | `backend/services/approval_flow_service.py`（新 348 行）、`backen | (1) **状态从库中沿链派生而非新表**——`flow_state()` 沿 advice.case_id → judgment_repo |
| [DEV-0546] | 2026-12-13 | 2026-12-13 · v0.11.0 B2-FR-4 研判队列批量处置 + 自动确认留痕可回退 | `backend/repository/migrations/160_intel_status_source.sql`（ | 批量 confirm/reject/archive/revert 端点 + 队列 UI 多选批量条 + 自动确认徽标区可逐条回退；循环日口径 |
| [DEV-0545] | 2026-12-13 | 2026-12-13 · v0.11.0 B2-FR-6 机制面：run tick meta 落账  | `backend/scheduler/jobs/maintenance.py`（run_auto_execute_tic | run tick 每轮 meta 可观测（FR-6「run tick meta 100%」）；budget 两列自信封接线（FR-6「bud |
| [DEV-0544] | 2026-12-12 | 2026-12-13 · v0.11.0 B1 R2 轮复核落盘与 N1/G1 连锁修复（pilot | `reviews/v0.11.0-b1/round2-recheck.md`（新增，R2 轮原始结论存档+处置表）, ` | pilot 链 escalate 目标改为 `confirmed_ids[0]` + 全 trial 显式 skip；`res.case_i |
| [DEV-0543] | 2026-12-12 | 2026-12-12 · v0.11.0 B1 双 reviewer 独立复核与回改（trial×A | `reviews/v0.11.0-b1/round1-correctness.md`（新增）, `round2-comp | 复核 8+5 项逐条处置（表见 `reviews/v0.11.0-b1/SUMMARY.md`）；观察池 2 条（预置画像删除复活→并入 F |
| [DEV-0542] | 2026-12-12 | 2026-12-12 · v0.11.0 B1-FR-2 AI 降级一等状态 + provider  | `backend/services/llm_degraded_mode.py`（新增）, `backend/servic | 后端 5 改 2 增 + 迁移 159 + 测试 12 新用例；前端 3 改 2 增 + 测试 5 用例；数字文档 services 152 |
| [DEV-0541] | 2026-12-12 | 2026-12-12 · v0.11.0 B1-FR-3 画像供给与门禁三态化落地（D14=d，含  | `backend/repository/migrations/158_advice_trial_tier.sql`（新增 | 后端 6 文件改 + 迁移 158 新增 + 测试 3 文件（1 新增）；前端 3 文件；docs 3 文件（含 git mv 修 B0 根 |
| [DEV-0540] | 2026-12-11 | 2026-12-11 · v0.11.0「知行合一」下一代设计交付：产品设计方案 + PRD + 可 | `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（新增，323 行）, `docs/v0 | 三件新文档 + 两份复核报告；无代码改动、无迁移、无新依赖。 |
| [DEV-0539] | 2026-12-10 | 2026-12-10 · v0.10.0 R3/R4/R5/R7 回改：D3=b 七日降级路由口径落 | `backend/services/ai_hub/gateway.py`, `backend/services/ai_h | - 先改文档再改代码：把 D3=b 裁定为「外部 provider 看 7 日 + 5m；pi 作为显式主通道豁免 7 日排除，但必须 UI |
| [DEV-0538] | 2026-12-10 | 2026-12-10 · v0.10.0 R1 验收阻塞回改：时区 / 对象链接 / K3 三态 / | `backend/services/workbench_kpi_service.py`, `backend/reposi | - B1: 服务与 repo 两处改 `datetime(review_at) <= datetime(?)`，补 Z/+00:00/+08 |
| [DEV-0537] | 2026-12-09 | 2026-12-09 · v0.10.0 FR-1/5/6/7 纵切：今日三件事 / K3 落账 / | `scheduler:advice-tick` · `services:workbench-kpi` · `servic | - FR-5 最小根因修复：`advice_auto_tick_job` 返回 `_run_advice_tick()` 的 dict；熔断 |
| [DEV-0536] | 2026-12-09 | 2026-12-09 · HN 归属稳定性：写库层归属单调守卫 | `repository:hotspot-upsert` · `domain:enums` · `collectors:a | 把"归属优先级"变成**写库层不变量**而不是调用方约定。 |
| [DEV-0535] | 2026-12-09 | 2026-12-09 · B-0534 复核回改：声明池自噬 / 手工源唯一归属 / PATCH 复 | `collectors:declared-pool` · `collectors:source-index` · `se | 先把「声明池」与「抓取集」拆成两份状态（`DeclaredPoolMixin`：外部赋值刷新 `_declared_pool`，`colle |
| [DEV-0534] | 2026-12-09 | 2026-12-09 · 微信通道放弃 + 潜伏缺陷/旧问题修复 + HN 归属确定性 | `collectors:wechat` · `collectors:registry` · `collectors:at | (1) 通道放弃 = 删入口而非留桩——`fetch_source` 删 wechat/sogou 路由、删 `_fetch_wechat_ |
| [DEV-0533] | 2026-12-08 | 2026-12-08 · 信源覆盖按附件补齐 + 两条静默丢源链路修复 | `crawler_sources:seed` · `security_collector:json` · `tech_c | 以「附件信源清单 = 验收清单」为准做定向补齐，只补有实测可抓通道的源，不为凑数量硬接不可抓站点。 |
| [DEV-0532] | - | 2026-12-08 · 多模型闸门 + 分阶段录入（agnes-3.0-pro 单点判准入，通过后 | `intel_gate:verdict` · `intel_gate:enrich` · `proxy:ai_egres | - `backend/repository/migrations/154_hotspot_gate_enrich.sql`（新）: `hot |
| [DEV-0531] | - | 2026-12-08 · 双本体 KPI 口径迁移（阶段 A）· 设计先行 + 删 signals_ | `kpi:signals_ratio` · `metric:signals_today` · `v1_signals_a | - 定向: `pytest test_kpi_api test_metric_registry test_workbench_kpi_api |
| [DEV-0530] | - | 2026-12-08 · P2 治理批 · 零引用 mock 组件删除 + `_now_iso` 3 | `frontend:sentinel` · `backend:time-util` · `release:version | - 全量 pytest（排除本机容器不可用的 sandbox-exec / socket / port-probe 5 文件）: **488 |
| [DEV-0529] | - | 2026-12-07 · P1 治理批 · `cleanup_history` 表不存在静默吞没根因 | `maintenance:cleanup` · `services/maintenance/retention`。 | 按「表存在性」分流，而非一刀切吞异常：表存在 → 正常 count/delete；表不存在（`sqlite3.OperationalErro |
| [DEV-0528] | - | 2026-12-07 · v0.9.0 治理批 P0-3 · 巨型文件拆分（prompts / ma | - | - |
| [DEV-0527] | - | 2026-12-07 · v0.9.0 治理批 P0-1/P0-2 · 测试离线化（DNS fail | - | - |
| [DEV-0526] | - | 2026-12-07 · v0.9.0 收口批 · 权威 PRD 数字纠偏 + `core_rout | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（附录 B / §6.1）、`sc | - |
| [DEV-0525] | - | 2026-12-07 · v0.9.0 收口批 F5 复核落盘 + CI 绿灯终态回填 + 失实登记 | `reviews/B-R0.5-C5B2.md`、`DEV_LOG.md`（DEV-0519/0520/0523/052 | - |
| [DEV-0524] | - | 2026-12-07 · v0.9.0 G-V 收口 · CI workflow「Actions 语 | - | - |
| [DEV-0523] | - | 2026-12-07 · v0.9.0 G-V 收口 · CI backend 21 条失败密闭性修 | `backend/secnews_dashboard.py`、`backend/services/execution_r | - |
| [DEV-0522] | - | 2026-12-07 · v0.9.0 G-V 收口 · CI 0s-failure 根因闭合 +  | `.github/workflows/ci.yml`、`backend/requirements.lock`、`docs | - |
| [DEV-0521] | - | 2026-12-07 · v0.9.0 收口微缺口闭合 · workflow 解析守卫入 pre-c | `.pre-commit-config.yaml`（新增 `ci-workflows-parse` 钩）、`backen | - |
| [DEV-0520] | - | 2026-12-07 · v0.9.0 R2 / C-5 第二批退役 · 15 端点 / 6 路由文 | 删 `backend/api/tech_stack.py`、`backend/api/image.py`、`backen | - |
| [DEV-0519] | - | 2026-12-07 · v0.9.0 R0.5 量化验收闭合 · 200 条金标独立标注 + 分类 | `backend/services/intel_domain_service.py`、`backend/tests/fi | - |
| [DEV-0518] | - | 2026-12-07 · v0.9.0 R1 补记 · B-4 鉴权默认态全量落地（兑现 D1=A） | `backend/api/api_token.py`(新)、`backend/api/request_guard_mid | - |
| [DEV-0517] | - | 2026-12-07 · v0.9.0 R3 · F5 复核修复批（reviews/B-R3-ENG | `backend/api/kl_pipeline_api.py`、`DEV_LOG.md`（DEV-0512/0514  | - |
| [DEV-0516] | - | 2026-12-07 · v0.9.0 R3 · D-6 工程治理：i18n 默认恒中文（卡 7 A | `backend/config/__init__.py`、`backend/api/_registry_flags.py | - |
| [DEV-0515] | 2026-12-07 | v0.9.0 R3 · D-2 前端数据层统一（useQuery 竞态强化 + usePoll 可见 | `frontend/src/hooks/useQuery.ts(+test)` · `frontend/src/hook | - |
| [DEV-0514] | 2026-12-06 | v0.9.0 R3 · D-5 弹层原语 Dialog/Confirm + 破坏性操作确认闸收口 + | `frontend/src/primitives/Dialog.tsx`(新)、`frontend/src/primit | - |
| [DEV-0513] | 2026-12-06 | v0.9.0 R3 · D-4 守卫测试三条合入（api→仓储冻结 / 豁免有效性 / 数字门覆盖） | `backend/tests/test_api_layer_guard.py`(新) · `backend/tests/ | - |
| [DEV-0512] | 2026-12-06 | v0.9.0 R3 · D-3 async 内同步 sqlite 清零 + AST 守卫入仓 | `backend/main.py`、`backend/api/*.py`（约 20 个）、`backend/collec | - |
| [DEV-0511] | 2026-12-06 | v0.9.0 R2 F5 复核修复批（数字门同步 + 权威库 153 + 登记修正） | `docs/ARCHITECTURE.md`、`CLAUDE.md`、`DEV_LOG.md`、`frontend/sr | - |
| [DEV-0510] | 2026-12-06 | v0.9.0 R3 · D-1 CI 门补齐（timeout/concurrency/gitleak | `.github/workflows/ci.yml`、`.gitleaks.toml`、`frontend/playwr | - |
| [DEV-0509] | 2026-12-06 | v0.9.0 R2 · C-5 死接口退役第一批（alerts v1 / catchup / leg | `backend/main.py` · `backend/api/{alerts,catchup,legacy_migr | - |
| [DEV-0508] | 2026-12-06 | v0.9.0 R2 · C-4 相关性（默认只看安全：安全四域 IN + 首屏占比 + 偏好开关） | `backend/repository/hotspot_repo.py` · `backend/services/hot | - |
| [DEV-0507] | 2026-12-06 | v0.9.0 R2 · KPI 三内核面板（D7：K1 转化+溯源 / K2 回执 / K3 boo | `backend/services/kernel_kpi_service.py`(新) · `backend/api/w | - |
| [DEV-0506] | 2026-12-06 | v0.9.0 R2 · C-8 行动域可用化（上下文带入 ID + 批量审核核验） | `frontend/src/components/sentinel/advice/AdviceQueuePanel{,. | - |
| [DEV-0505] | 2026-12-06 | v0.9.0 R2 · C-6 出站统一出口（逐跳 SSRF 校验 + TLS 校验全开 + ssl | `backend/utils/url_safety.py` · `backend/quality/url_content | - |
| [DEV-0504] | 2026-12-06 | v0.9.0 R2 · C-7 引擎 L3 沙箱（bash 复用 seatbelt profile  | `backend/agent_engine/sandbox.py`(新) · `backend/agent_engine | - |
| [DEV-0503] | 2026-12-06 | v0.9.0 R2 · C-3 知识全文率三级标识（full/summary/stub + 首页占比 | `backend/services/content_tier_service.py`(新) · `services/hu | - |
| [DEV-0502] | 2026-12-06 | v0.9.0 R2 · C-2 知识流水线合并（4 加工页 → 步骤条单页，D6 裁决落地） | `frontend/src/components/knowledge/KnowledgePipeline.tsx`(新) | - |
| [DEV-0501] | 2026-12-06 | v0.9.0 R2 · C-1 IA 收口（删 5 / 并 2 / 挂 1，D5 裁决落地） | `frontend/src/routes/index.tsx` · `routes/lazy-imports.ts` · | - |
| [DEV-0500] | 2026-12-06 | v0.9.0 R1 可信批收口（B-1~B-7，含 B-3 数据卫生实跑） | `backend/repository/migrations/151_quality_logs_archive_main | - |
| [DEV-0499] | 2026-12-06 | v0.9.0 R0 止血批收口（A-1/A-3~A-8 + 独立复核） | `backend/services/ai_hub/service.py` · `backend/services/int | - |
| [DEV-0498] | 2026-12-05 | 全站审计第一性复核 + 正式改造方案与开发计划落盘 | `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`(新) · `docs | - |
| [DEV-0497] | 2026-12-05 | 全站功能走查与代码审计（走查 36 页 + 六视角独立审查 + 门禁实测） | `docs/audit/FULLSITE_AUDIT_2026-12-05.md` · `docs/audit/FULL | - |
| [DEV-0496] | 2026-12-05 | 外部批登记收口配套：指标测试改判 + gitleaks 证据豁免 | `backend/tests/test_metric_registry.py` · `frontend/src/shel | - |
| [DEV-0495] | 2026-12-05 | 资讯雷达采集核查与优化 + AI 介入抓取设计 | `backend/collectors/ai_security_collector.py` · `docs/v0.9.0 | - |
| [DEV-0494] | 2026-12-05 | 后端废弃接口退役（picked / alerts-v2 处置面 / commands） | `backend/api/hotspots.py` · `backend/api/alert_api.py` · `ba | - |
| [DEV-0493] | 2026-12-04 | P1 整站修复与五轮独立复核（R0-2～R0-5、R2-2） | `backend/api/wiki_tools.py` · `backend/services/wiki_tools_s | - |
| [DEV-0492] | 2026-12-04 | FTS5 P0 健康探测修复（R0-1） | `backend/services/maintenance_service.py` · `backend/api/mai | - |
| [DEV-0491] | 2026-12-04 | 整站评审修复 Spec：R0–R3 与量化成功标准 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/v0.9.0/V | - |
| [DEV-0490] | 2026-12-04 | Lucide 图标系统：全站行内 SVG → name 化 Icon（外部会话改动，本会话登记收口） | `frontend/src/components/icons/*`(新增) · `primitives/Icon.tsx | - |
| [DEV-0489] | 2026-12-04 | topbar meta (主题+时钟) 换行档右靠 | `frontend/src/shell/shell.css` | - |
| [DEV-0488] | 2026-12-04 | scope 计数迁入闭环行「05 输出」右侧 | `frontend/src/components/sentinel/{SentinelHomePage.tsx,sent | - |
| [DEV-0487] | 2026-12-04 | 顶栏工具组单行化：筛选+检索收编入壳 topbar | `frontend/src/shell/{AppShell.tsx,MenuNav.tsx,shell.css}` ·  | - |
| [DEV-0486] | 2026-12-04 | 采集源异常悬浮告警条删除：管道提示唯一入口 = 侧栏心跳卡 | `frontend/src/components/sentinel/{SentinelHomePage.tsx,sent | - |
| [DEV-0485] | 2026-12-04 | 命令栏 CommandBar 删除：页内搜索框为唯一搜索入口 | `frontend/src/shell/{MenuNav.tsx,shell.css}` · `styles/senti | - |
| [DEV-0484] | 2026-12-04 | 历史资讯类型清理：阅读模式四档退役，保留今日闭环进度 | `frontend/src/components/sentinel/{SentinelHomePage.tsx,Sent | - |
| [DEV-0483] | 2026-12-04 | /work 问候称呼一次性提交（localStorage 持久化） | `frontend/src/components/sentinel/{PersonalAgentWorkbench.ts | - |
| [DEV-0482] | 2026-12-04 | 遗留页宽契约收敛（--read-w 令牌 + ReportPage .ed-tabs 收纳） | `frontend/src/tokens/tokens.css` · `components/report/Report | - |
| [DEV-0481] | 2026-12-04 | design-taste-frontend 风格契约收敛批（外部遗留纳入 + 宽度/圆角/内边距令牌 | `frontend/src/components/sentinel/{sentinel-action.css,senti | - |
| [DEV-0480] | 2026-12-03 | 保留外部会话遗留并单独提交（/work Personal Agent 工作站 + 全局视觉打磨 +  | `frontend/src/main.tsx` · `frontend/src/tokens/tokens.css` · | - |
| [DEV-0479] | 2026-12-03 | 画中画双壳修复 + 复习页显示异常修复（enrich 接线 / 孤儿记录 / 路由归位） | `frontend/src/routes/index.tsx` · `shell/menuOf.ts` · `compo | - |
| [DEV-0478] | 2026-12-03 | e2e 全面实跑 + 排版一致性批（HTML 泄漏 / 侧栏溢出 / 叠字 / 脏数据 500） | `e2e/smoke.spec.ts` · `e2e/data-layer.spec.ts` · `feed/FeedR | - |
| [DEV-0477] | 2026-12-03 | 挂账测试撑活模块裁决批（oauth_provider 删 / source_pipeline 删 / | `backend/services/{oauth_provider,source_pipeline}.py`(删) ·  | - |
| [DEV-0476] | 2026-12-03 | 孤儿代码全面清理批（死文件 20 + 死导出 49 + 本地垃圾 86） | `frontend/src/types/index.ts` · `api/{secnews,commands,knowl | - |
| [DEV-0475] | 2026-12-03 | 全站设计系统一致性批（字号下限 / 色板对齐 / 令牌化 / 冷阴影 / 圆角） | `types/index.ts` · `types/index.test.ts` · `hooks/useHooks.t | - |
| [DEV-0474] | 2026-12-03 | V9-B6 前端重构：/settings 迁 V9 八项 IA（pagehead + 210px 平 | `components/settings/SettingsPage.tsx` / `.test.tsx` · `sett | - |
| [DEV-0473] | 2026-12-03 | V9-B5 前端重构：/knowledge 主页迁 V9 四视图（图谱/体系/Wiki/卡片） | `components/KnowledgePage.tsx` · `knowledge/home/KnowledgeHo | - |
| [DEV-0472] | 2026-12-03 | V9-B4 前端重构：/work 工作台迁 V9 双 tab（今日简报 / 本周行动） | `frontend/src/components/sentinel/WorkbenchPage.tsx` · `Work | - |
| [DEV-0471] | 2026-12-03 | V9-B3 前端重构：资讯雷达页（采集轮询 + 雷达带四块）+ B2 悬空 token 回归修复 | `frontend/src/components/sentinel/feed/FeedRadar.tsx`（新）· `F | - |
| [DEV-0470] | 2026-12-02 | V9-B2 前端重构：NAV3 反转为 NAV4 四菜单 + V9 232px 暗色侧栏壳（band | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§壳形态与一级导航再裁决）· ` | - |
| [DEV-0469] | 2026-12-02 | v0.9.0 工具面开放：AGENT_ENGINE_TOOLS 实名白名单生效（无代码改动） | - | - |
| [DEV-0467] | 2026-12-02 | v0.9.0 运行态核验：V1 真库 sweep + V2/V3 演练复跑（无代码改动） | - | - |
| [DEV-0466] | 2026-12-02 | v0.9.0 V5: Mac DMG 分发 — Electron 壳 + 内嵌后端（PyInstal | desktop:electron（main / preload / setup）· desktop:launcher（P | - |
| [DEV-0465] | 2026-12-02 | v0.9.0 V4: 呈现层 — 静默失败逐条可见 + feedback 死域回收（运行态卡 / s | backend:api（agent_engine_api / _registry_extensions）· backen | - |
| [DEV-0464] | 2026-12-02 | v0.9.0 V3: 知识主线调度化 + 四轴收敛 + 死表清理（knowledge_intake  | backend:services（knowledge_intake_service / source_pipeline  | - |
| [DEV-0463] | 2026-12-02 | v0.9.0 V2: 引擎边界 B1~B4 放开 + 自动执行闭环（toolguard / deny | backend:agent_engine · backend:services（command_guard / exec | - |
| [DEV-0462] | 2026-12-02 | v0.9.0 V1 收口: F5 复核 `reviews/B-V1.md` 12 条逐条回改（口径/ | docs:权威PRD · docs:CHANGELOG · DEV_LOG · backend:services（注释） | - |
| [DEV-0461] | 2026-12-02 | v0.9.0 V1: K3 学习回路真生效（boost 桥 / suppression 回读 / d | backend:scheduler/jobs · backend:services · backend:reposito | - |
| [DEV-0460] | 2026-12-02 | v0.9.0 立项: 权威 PRD 全面改写（三内核 / V1~V5 分期 / 事实基线复跑 / 九 | docs:权威PRD · docs:archived · docs:audit · reviews | - |
| [DEV-0459] | 2026-12-01 | v0.8.12 收口增强①②③: 版本真源对齐 / KPI 代理口径注记 / 路由断言约定固化 | backend.version · docs.changelog · docs.progress · frontend. | - |
| [DEV-0458] | 2026-12-01 | v0.8.12 B4: 观测与打磨收尾 (KPI 面板 K1~K5 / 降 knowledge:ai | backend.services.workbench_kpi · backend.api.workbench_kpi · | - |
| [DEV-0457] | 2026-12-01 | v0.8.12 B3: 前端 /work 收口 (派生状态四态 / 「已挡条目」区 / 采纳并立项单 | frontend.components.sentinel · frontend.api | - |
| [DEV-0456] | 2026-12-01 | v0.8.12 B2: 联动与决策动作 (FR-P0-08 驳回联动 / FR-P1-01 adop | backend.services · backend.api · backend.tests | - |
| [DEV-0455] | 2026-12-01 | v0.8.12 B1: advice_suppressions 阻断可审计 (migration 1 | backend.repository · backend.services · scripts · docs.v0.8. | - |
| [DEV-0454] | 2026-12-01 | docs(v0.8.12): V0.8.12_DEV_PLAN.md — 开发计划（B1~B4 批次 | `docs/v0.8.12/V0.8.12_DEV_PLAN.md` | - |
| [DEV-0453] | 2026-12-01 | docs(v0.8.12 PRD): v1.1→v1.2 — §13 OQ-01~05 全部闭合（o | `docs/v0.8.12/V0.8.12_PRD.md` | - |
| [DEV-0452] | 2026-12-01 | docs(v0.8.12 PRD): V0.8.12_PRD.md v1.0→v1.1 — vibe | docs:v0.8.12 | - |
| [DEV-0451] | 2026-12-01 | feat(v0.8.12 AI 原生工作台): 第一性原理剥离三个人工节点 + pi 真实 LLM  | backend.services(pi 适配层 / pilot 推进器 / advice 增量) · backend.s | - |
| [DEV-0450] | 2026-12-01 | fix(v0.8.11 遗留): Signal 摘要 HTML 泄漏 — 展示位统一过 plainS | - | - |
| [DEV-0449] | 2026-12-01 | test(v0.8.11 B5 全站 E2E): NAV3 壳/推手轨/埋点四类浏览器实测 + Ai | frontend:components/sentinel/ai-push · 验收面 shell/routes/nav  | - |
| [DEV-0448] | 2026-12-01 | docs(v0.8.11 B5 治理收尾): spec §0/§2/§3/§6 口径对齐实装 + N | docs:spec · docs:PRD · docs:audit · frontend:lib · backend:s | - |
| [DEV-0447] | 2026-12-01 | feat(v0.8.11 B3 埋点): nav_events 表 + nav API + 前端 n | backend:repository · backend:services · backend:api · fronte | - |
| [DEV-0446] | 2026-12-01 | feat(v0.8.11 B2 推手链路): gate 早退删除 + advice_auto_tic | backend:scheduler · backend:services · backend:extensions ·  | - |
| [DEV-0445] | 2026-12-01 | feat(v0.8.11 B4 前端重构): NAV4→NAV3 三菜单壳 + /work 落地页  | frontend:shell · frontend:routes · frontend:components/senti | - |
| [DEV-0444] | 2026-12-01 | feat(v0.8.11 B1 引擎活化): session_key 持久化 + skill 注入  | backend:agent_engine · agent-engine:src · backend:config · s | - |
| [DEV-0443] | 2026-11-30 | feat(frontend 视觉重做): redesign-v1 全站落地 R0-R5 — syst | frontend:contexts · frontend:shell · frontend:tokens · front | - |
| [DEV-0442] | 2026-11-30 | docs(v0.8.10 易用性): 审计报告 6 项行动清单落地 — 台账 155 项 + 三态补 | docs:v0.8.10 · docs:audit · reviews | - |
| [DEV-0441] | 2026-11-30 | fix(v0.8.10 易用性): 批量生成端点 + Run 回执提示 + 文档台账修正 — 报告  | backend:api · frontend:sentinel · frontend:v1 · frontend:api | - |
| [DEV-0440] | 2026-11-30 | fix(v0.8.10 易用性): workflow_sla_tick 移出 agent_engin | backend:scheduler/jobs · backend:extensions · backend:tests  | - |
| [DEV-0439] | 2026-11-30 | docs(audit): V0810 易用性分析方案批判性审查 — F1 八发现 + F5 断言复核 | docs:audit · docs:v0.8.10 · reviews | - |
| [DEV-0438] | 2026-11-30 | feat(v0.8.9 观测窗): 观测加固四项 — M-10 A/B 实测 + 满窗报告器 + G | scripts:v0.8.9 观测 · backend:services/workflow_brief_service  | - |
| [DEV-0437] | 2026-11-30 | feat(v0.8.10): P6 收口 — T3 红线演练归档 + 引擎 fail-closed  | backend:agent_engine/supervisor · agent-engine:config/runtim | - |
| [DEV-0436] | 2026-11-29 | docs(v0.8.10): 项目进展全面梳理 + 文档口径漂移修正 — 汇报文档 + 5 处 sp | docs:v0.8.10 · docs:HOTSPOT_SECURITY_AI_WORKBENCH_PRD · docs | - |
| [DEV-0435] | 2026-11-29 | feat(v0.8.10): P5 跟踪与理解收口 — 投影/漏斗 + 三类 SLA + Watch | backend:services/workflow_service · backend:services/sla_tra | - |
| [DEV-0434] | 2026-11-29 | feat(v0.8.10): P4 画像与建议收口 — 画像 CRUD + 三类建议 + 升格 Ca | backend:services/org_profile_service · backend:services/advi | - |
| [DEV-0433] | 2026-11-29 | test(v0.8.10): P3 G2 实测达成 — 真实情报沉淀 5 条/发布 2/幂等 + l | backend:services/knowledge_intake_service · frontend:domain/ | - |
| [DEV-0432] | 2026-11-29 | feat(v0.8.10): P3 知识沉淀链 — kind 扩展 + 情报溯源 + intake  | backend:services/knowledge_intake_service · backend:api/v1_k | 1. **kind 扩展**：`KnowledgeKind` +3（`intel_brief` / `detection_pattern`  |
| [DEV-0431] | 2026-11-29 | fix(v0.8.10): 全量门禁暴露测试漂移 — pi fallback_order 锚断言未随 | backend:tests/test_pi_primary_config | 断言改为 `order[0]=="pi" / order[1]=="agnes" / order[2]=="ollama"`, docstr |
| [DEV-0430] | 2026-11-29 | fix(v0.8.10): P1/P2 e2e 演练与缺陷修复 — 归域读取漏列 / 模板占位符校验 | backend:repository/hotspot_repo · backend:services/intel_ser | ①五条读取路径（get_by_id / query / query_in_range / search / list_by_tags and |
| [DEV-0429] | 2026-11-29 | chore(v0.8.10): agnes 转常驻 provider — egress 白名单登记  | backend:services/ai_hub/egress · config/llm.yaml | ① `egress.py` `TRUSTED_LLM_HOSTS` 登记 `apihub.agnes-ai.com`（代码侧常量，符合「白名 |
| [DEV-0428] | 2026-11-29 | feat(v0.8.10): P2 情报链 — intel_items + intel_servic | backend:repository/intel_repo · backend:services/intel_servi | 1. 迁移 140 建 `intel_items` (id/anchor_hotspot_id UNIQUE/item_type/intel |
| [DEV-0427] | 2026-11-28 | feat(v0.8.10): P1 四域定标 + 引擎移交项 — intel_domain 三级归域 | `backend:services/intel_domain_service` · `backend:repositor | ①**迁移** —— `139_intel_domain.sql` 对 `hotspots` 加 `intel_domain` 列（默认 ` |
| [DEV-0426] | 2026-11-28 | feat(v0.8.10): P0-b B5 出站边界 GW-2/3/4 + B2.1 收拢 pi  | `backend:agent_engine` · `backend:api/agent_engine_gateway_a | ①**GW-2 脱敏令牌化** —— 新建 `outbound.py`：`load_rules()` 每次请求读 `backend/conf |
| [DEV-0425] | 2026-11-28 | feat(v0.8.10): P0-b B4 引擎接出站网关 GW-1 — agentDir 物料化 | `agent-engine` (TS 引擎) · `backend:agent_engine` · `backend:a | ①**agentDir 物料化** —— 读 pi SDK 1.7.0 源码实证 `createAgentSession({agentDir |
| [DEV-0424] | 2026-11-28 | fix(tooling): DEV_LOG 拆分脚本方向性 bug 修复 — 主文件保留最新/归档承 | 无仓库模块（工具层）；产出影响 `DEV_LOG.md` · `DEV_LOG_INDEX.md` · `docs/de | ①**方向定位** —— 读脚本源码定位两处方向反转：`plan_split()` 从 `entries` **尾部**（最旧端）向前累积字 |
| [DEV-0423] | 2026-11-28 | fix(v0.8.10): P0-b B3 引擎基座收口 — sessionsDir 重定向翻案 + | `agent-engine` (TS 引擎) · `backend:agent_engine` (config docs | ①**复现翻案** — 在仓外 probe 目录直接调用 SDK: `SessionManager.create(cwd, sessions |
| [DEV-0422] | 2026-11-28 | feat(v0.8.10): P0-b B2 引擎基座 — 受管子进程控制面 + D1=a 出站网关 | `backend:agent_engine` (新建包) · `backend:api/agent_engine_*`  | ①**配置派生** `backend/agent_engine/config.py` 与 `src/config.ts` 字段对齐 (默认  |
| [DEV-0421] | 2026-11-24 | feat(v0.8.10): P0-a dsh 整体退役 — 运行时/控制面/gate 全删, AI | `backend:services/dsh` · `backend:api/dsh*` · `backend:mcp`  | ①**生成路径收拢** — judgment/action/knowledge 三条 `run_dsh_sync`→`DSHVendorUn |
| [DEV-0420] | 2026-11-21 | docs(v0.8.10): P0 首项交付 — Pi 复核锁版本 + 三轮裁决定稿（D1/D2/D | `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（新）· `docs/v0 | - |
| [DEV-0419] | 2026-11-21 | docs(v0.8.10): 二轮裁决 — dsh 去掉 + pi 核心 AI 能力 + D1/D2 | `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`（新）· `docs/v0.8.10/V | - |
| [DEV-0418] | 2026-11-21 | docs(v0.8.10): 立项 — 单人安全从业者助手 AI Native 重构（Pi 引擎嵌入 | `docs/v0.8.10/V0.8.10_PRD.md`（新）· `docs/HOTSPOT_SECURITY_AI_ | - |
| [DEV-0417] | 2026-11-21 | docs(v0.8.10): 立项材料入库 + 四路线对比分析（owner 裁决输入） | - | - |
| [DEV-0416] | 2026-11-21 | release: v0.8.9 tag 迁移（d245a10 → e544273）+ Release | `README.md` · `AGENTS.md` · `docs/CHANGELOG.md` · `docs/ADMI | - |
| [DEV-0416] | 2026-11-21 | refactor(fe): 前端重构 V1 B15 — G7 第五批（四态族 knowledge 域 | - | - |
| [DEV-0415] | 2026-11-21 | refactor(fe): 前端重构 V1 B14 — G7 第四批（跨域 5 表 + 平行原语 L | - | - |
| [DEV-0414] | 2026-11-21 | refactor(fe): 前端重构 V1 B13 — G7 第三批（secnews 域 2 表 + | - | - |
| [DEV-0413] | 2026-11-21 | refactor(fe): 前端重构 V1 B12 — G7 第二批（settings 域 4 表  | - | - |
| [DEV-0412] | 2026-11-21 | refactor(fe): 前端重构 V1 B11 — G7/G8 首批接入（数据表族 + 空态四态 | - | - |
| [DEV-0411] | 2026-11-20 | security: 敏感信息排查与消除 — 独立安全 agent 全树扫描 + 审计文档 PII 中 | `.gitignore` · `docs/audit/DATA_ARCHITECTURE_HOT_COLD_2026-1 | HEAD 树 0 真值凭据 / 0 私钥 / 0 Fernet / 0 真实手机号邮箱；模板件（.env.example / proxy_c |
| [DEV-0410] | 2026-11-20 | fix(fe): 设置页质量规则面板永驻「加载中」修复 — 异步 props 未同步进本地 stat | `frontend/src/components/settings/QualitySettings.test.tsx`（ | - |
| [DEV-0409] | 2026-11-19 | chore: 四域整体删除 — 工坊 / 技能库 / 密钥 / 跨端同步退役（前端 94 文件 +  | - | - |
| [DEV-0408] | 2026-11-19 | feat(fe): redesign-v1 可见视觉落地 — 壳层构图 + 页面族词汇对齐 demo | - `frontend/src/shell/shell.css`: 报头 `.masthead` → sticky 56 | - |
| [DEV-0407] | 2026-11-19 | refactor(fe): 前端重构 V1 B9 — 遗留项收口批（设置域合并 + 页头原子 + 视 | - | - |
| [DEV-0406] | 2026-11-19 | refactor(fe): 前端重构 V1 B8 — 缺口收口批（G3 / G4 / G5 补做） | - | - |
| [DEV-0405] | 2026-11-19 | refactor(fe): redesign-v1 落地 B7（R-1 token 对齐 + R-2 | - | - |
| [DEV-0404] | 2026-11-19 | refactor(fe): 前端重构 V1 B6-c — 工具页容器统一（去双重 padding，B | - | - |
| [DEV-0403] | 2026-11-19 | refactor(fe): 前端重构 V1 B6-d — 壳层 / 资讯域 CSS 拆分（打破壳层硬 | - | - |
| [DEV-0402] | 2026-11-18 | refactor(fe): 前端重构 V1 B6-a — 组件层剩余 8 件超限文件拆分（全站组件层 | - | - |
| [DEV-0401] | 2026-11-18 | refactor(fe): 前端重构 V1 B6-b — 设置域 /settings 按业务流重排  | - | - |
| [DEV-0400] | 2026-11-18 | perf(fe): 前端重构 V1 B5.5 — 首屏瘦身专项（归因工具入仓 + 字体非阻塞 LCP | - | - |
| [DEV-0399] | 2026-11-18 | refactor(fe): 前端重构 V1 B5.6 — 剩余 7 个超限文件拆分 + R3 契约冲 | - | - |
| [DEV-0398] | 2026-11-18 | refactor(fe): 前端重构 V1 B5 续拆 — 知识域 + 行动域剩余 9 个超限文件拆 | - | - |
| [DEV-0397] | 2026-11-18 | refactor(fe): 前端重构 V1 B5 — 知识域图谱 + 行动域拆分（三超限文件达标）+ | - | - |
| [DEV-0396] | 2026-11-18 | perf(fe): 前端重构 V1 B4 包体积修复 — 关闭偏差 D7（首屏 JS −759 B） | - | - |
| [DEV-0395] | 2026-11-18 | refactor(fe): 前端重构 V1 B4 — 资讯域 `/` 拆分为容器 + 7 区块文件， | - | - |
| [DEV-0394] | 2026-11-17 | refactor(fe): 前端重构 V1 B3 — useQuery 查询工厂 + 域 API 模 | - `frontend/src/hooks/useQuery.ts` + `useQuery.test.tsx`（新建） | - |
| [DEV-0393] | 2026-11-17 | refactor(fe): 前端重构 V1 B2 — 壳原地拆入 src/shell/ + 全局 T | - `frontend/src/shell/`（新建 6 文件）：`types.ts`（SentinelLayer /  | - |
| [DEV-0392] | 2026-11-17 | feat(fe): 前端重构 V1 B1 — tokens.css 单一源 + L1 primiti | - `frontend/src/tokens/tokens.css`（新建 379 行）：由脚本按原 `index.cs | - |
| [DEV-0391] | 2026-11-17 | chore(fe): 前端重构 V1 B0 — 覆盖率与首屏基线实测入档（零业务代码变更） | - `docs/FRONTEND_REWRITE_V1_PLAN.md`（§6 B0/B1 边界微调：`tokens.c | - |
| [DEV-0390] | 2026-11-17 | fix(fe): M-4 包体未达标修复 — echarts tree-shaking 入口（745 | - `frontend/src/components/shared/EChart.tsx`（新建：tree-shaken | - |
| [DEV-0389] | 2026-11-17 | chore(release): v0.8.9 P7 C7-1 — 版本 0.8.9 置位 + 全链版 | - `backend/version.py`（`APP_VERSION` 0.8.8 → **0.8.9** + v0. | `pytest backend/tests/` → **5,463 passed / 7 skipped / 0 failed** (105 |
| [DEV-0388] | 2026-11-17 | feat(v089): P6 C6-2 — 知识回流 glue（case_closed 事件直连 → | - `backend/services/case_service.py`（`close_case` CAS 成功后 `_ | `ruff check` clean（7 文件）; `pytest -k "outbox or case_service or run_le |
| [DEV-0387] | 2026-11-16 | v0.8.9 P6 C6-1 — 运营型 case 关闭演练⑤（四守卫正向+反向全取证）+ L3 声 | `scripts:drill`, `backend:case-service`, `backend:execution- | 演练脚本 `RESULT: PASS`（隔离 DB/数据/wiki 目录）；`test_execution_sandbox.py` 22 p |
| [DEV-0386] | 2026-11-16 | feat(exec): v0.8.9 P5 C5-1 — L3 系统层加固 (sandbox-exe | - 新建 `backend/services/execution_runner/sandbox.py`（Seatbelt | - |
| [DEV-0385] | 2026-11-16 | docs(v0.8.9): 修正 4 处文档漂移 — PRD 安全模型状态 / D3 改判回写 /  | `docs/v0.8.9/V0.8.9_PRD.md` · `docs/v0.8.9/V0.8.9_IMPLEMENTA | - |
| [DEV-0384] | 2026-11-16 | chore(scripts): P7 前补两笔债 — DEV_LOG 差集核对 + router 碎 | `scripts/check_devlog_coverage.py`（新建 120 行）· `scripts/check | - |
| [DEV-0383] | 2026-11-16 | fix: C1-2 拆分误删 action_api 视图适配函数 + CORE_ROUTERS 漏登 | - | - |
| [DEV-0382] | 2026-11-16 | v0.8.9 P4 C4-4 — 越界演练（G4 红线：plan 外 argv 在 spawn 前被 | `docs/audit/V089_PILOT_DRILL_2026-11-14.md`（追加演练②③ + 四条已知限制） | - |
| [DEV-0381] | 2026-11-16 | v0.8.9 P4 C4-3 — 终态回写 + Artifact 自动登记 + Run 段实时事件流 | - 后端: `backend/services/execution_runner/runner.py`（`Command | - |
| [DEV-0380] | 2026-11-16 | v0.8.9 P4 C4-2 — pi 派发执行体（确定性 argv，默认关） | `backend/services/execution_runner/{__init__,runner}.py`（新建） | - |
| [DEV-0379] | 2026-11-16 | v0.8.9 P4 C4-1 — enforce 编译器（审批快照 → 进程约束） | `backend/services/execution_plan/enforcer.py`（新建 165 行）+ `ba | - |
| [DEV-0378] | 2026-11-16 | v0.8.9 P3 C3-4 — ExecutionPlan 审批 API + UI（默认拒绝 →  | - 后端: `backend/api/run_plan_api.py`（新建 142 行 ≤150 硬约束；5 端点 G | - |
| [DEV-0377] | 2026-11-16 | v0.8.9 P3 C3-3 — plan 起草生成器（ai_hub 公共入口，红线不动） | `backend/services/execution_plan/generator.py`（新建 94 行）+ `ba | - |
| [DEV-0376] | 2026-11-16 | v0.8.9 P3 C3-2 — ExecutionPlan schema + service（状态 | `backend/services/execution_plan/{__init__,schema,service}.p | - |
| [DEV-0375] | 2026-11-16 | v0.8.9 P3 C3-1 — migration 136（v1_runs 三列）+ claim  | `backend/repository/migrations/136_v089_execution_plan.sql`（ | - |
| [DEV-0374] | 2026-11-15 | v0.8.9 P2 C2-1 — artifact_yield 口径修复（断点⑥/D7，活体出数验证 | `backend/services/kpi_service.py`（分母 `status='done'` → `outc | - |
| [DEV-0373] | 2026-11-14 | v0.8.9 P1 试点演练① — 人工回执全链（首个 closed case，G2 达成） | - | - |
| [DEV-0371] | 2026-11-14 | v0.8.9 P1 C1-2 — Action finish 收口端点（断点②闭合） | - `backend/services/action_service.py`（改）：`finish()` 增 R-1 一 | - |
| [DEV-0370] | 2026-11-14 | v0.8.9 P1 C1-1 — Run 人工回执 API（direct 执行体 = 人，断点①闭合 | - `backend/repository/run_repo.py`（改）：增 `transition()`（CAS ` | - |
| [DEV-0369] | 2026-11-14 | v0.8.9 P0 基线盘点 — 执行链勘察审计落档（C0-1） | - `docs/v0.8.9/EXECUTION_CHAIN_AUDIT_2026-11-14.md`（新建）：§1 六 | - |
| [DEV-0368] | 2026-11-14 | v0.8.9 裁决 D1~D8 — 按推荐项定稿，实施全解锁 | `docs/v0.8.9/V0.8.9_PRD.md` §9 裁决表（加裁决结果+理由列；头部 draft.1 → 定稿 | - |
| [DEV-0367] | 2026-11-14 | v0.8.9 立项 — 主干流量专项 PRD 草案 + 实施计划（待 owner 裁决 D1~D8） | - `docs/v0.8.9/V0.8.9_PRD.md`（新建）：背景六断点 / G1~G5 目标（runs ≥10  | - |
| [DEV-0365] | 2026-11-14 | v0.8.8 实施计划 plan.9 — 全计划一致性收口（开发进展终态对账） | `docs/v0.8.8/V0.8.8_IMPLEMENTATION_PLAN.md`（plan.8 → **plan. | - |
| [DEV-0364] | 2026-11-14 | v0.8.8 P3 验收复核 — 停写观测窗判定 + 端点行为活体实测（P3 唯一未复核验收项闭合） | `docs/v0.8.8/V0.8.8_IMPLEMENTATION_PLAN.md` §2 头部改「✅ 已关闭 + 验 | - |
| [DEV-0363] | 2026-11-14 | v0.8.8 P2.5 收口 — WARM 层边界与保留策略声明（p2.5.3④ 遗留义务闭合） | - `scripts/retention.json`（改）：顶层增 `$warm_boundary` 声明（定位 / 边 | - |
| [DEV-0362] | 2026-11-14 | v0.8.8 P5 C6-1 — 版本收口 0.8.8（version 单一真源 + 全链文档对齐） | - | - |
| [DEV-0360] | 2026-11-14 | v0.8.8 P4 C4-3 — R-12 门禁与文档联动收口（双 check 脚本 + PRD 架 | - | - |
| [DEV-0359] | 2026-11-14 | v0.8.8 P4.5 C5-5① — R-16 后端孤儿 service 清理（4 文件 + 锚点 | - | 触面 25 passed + 1 skipped；全量 **5,374 passed / 7 skipped / 0 failed**；ru |
| [DEV-0358] | 2026-11-14 | v0.8.8 P4 C4-2 — R-11 幂等/并发/错误语义（envelope retryabl | - `backend/exceptions.py`（改）：`_err_response` 增 `error_code`（ | `test_trunk_write_semantics` 8 passed；`test_api+test_exceptions+test_t |
| [DEV-0357] | 2026-11-14 | v0.8.8 P4 C4-1 — R-10 七段链路埋点（trunk stage spans）+ t | - `backend/observability_records.py`（改）：新增 `TRUNK_STAGES` /  | `pytest test_trunk_trace.py` 11 passed；定向回归 `test_api/test_feature_gat |
| [DEV-0356] | 2026-11-14 | v0.8.8 实施计划 plan.8 — 实况对齐修订（进展审查产出） | - `docs/v0.8.8/V0.8.8_IMPLEMENTATION_PLAN.md`（改）：版本 plan.7 → | - |
| [DEV-0355] | 2026-11-14 | v0.8.8 P2.5 — C2.5 台账两层化（temp 物理层保留 + layer 逻辑层） | - `scripts/retention.json`（改）：169 条各增 `layer ∈ {db, wiki}`（插 | `pytest test_db_diet.py test_migrate_temp_layers.py test_cleanup_log_t |
| [DEV-0354] | 2026-11-13 | v0.8.8 P2.5 — M2 FTS 碎片率可观测（job_runs.meta）+ M5 召回不 | - `backend/observability_records.py`（改）：`finish_job_run()` 增 | `pytest test_llm_observability.py test_scheduler_jobs_v1_7.py test_hot |
| [DEV-0353] | 2026-11-13 | v0.8.8 P2.5 — C2.6-P2 台账全量闭合（M4 可重建率落地）+ owner 两项裁 | - `scripts/retention.json`（改）：表条目 104 → **169**；每条新增 `recove | `pytest test_db_diet.py test_cleanup_log_tables.py test_scheduler_jobs |
| [DEV-0352] | 2026-11-13 | v0.8.8 P2.5 — C2.6-P0d 移除 `fts_rebuild_job`（0 行死表维 | - `backend/scheduler/jobs/maintenance.py`（删）：整函数 `fts_rebuil | `pytest test_scheduler_jobs_v1_7.py test_repo_write_guard.py test_sche |
| [DEV-0351] | 2026-11-13 | v0.8.8 P2.5 — C2.6-P0b/P0c `llm_cache` TTL 清扫 + WA | - `scripts/cleanup_log_tables.py`（改）：`admission_log` 行数上限 15 | - **每行自己的 TTL**：`datetime(cached_at,'+'//ttl_seconds//' seconds') < da |
| [DEV-0350] | 2026-11-13 | v0.8.8 P2.5 — C2.6-P0a `hotspots_fts` 碎片回收（生产实跑） | - `scripts/rebuild_fts_index.py`（新建，286 行）：`--check`(mode=ro | - **单事务原子切换**：SQLite DDL 可事务化 → `BEGIN IMMEDIATE` 内完成「DROP 3 触发器 → DRO |
| [DEV-0349] | 2026-11-13 | v0.8.8 P2.5 — 开发流程复盘与优化（需求完成情况确认） | - | - |
| [DEV-0348] | 2026-11-13 | v0.8.8 P2.5 — 修复 KPI 日期腐烂 + 时间戳格式脆弱（C2.3b 附带） | `backend/services/kpi_service.py`、`backend/tests/test_kpi_ap | - |
| [DEV-0347] | 2026-11-13 | v0.8.8 P2.5 — C2.3b 沉降删行交付 + 生产实跑完成 | - | - |
| [DEV-0346] | 2026-11-12 | v0.8.8 P2.5 — C2.2 WAL 治理缺陷修复（VACUUM 后未 checkpoint | - | - |
| [DEV-0345] | 2026-11-12 | v0.8.8 P2.5 — C2.3a 生产实跑沉降 37,255 条 + T4 真实冷层闭环复核  | - | - |
| [DEV-0344] | 2026-11-12 | v0.8.8 P2.5 — C2.2 日志环形截断 (v088-p25-c22) | - | - |
| [DEV-0343] | 2026-11-11 | v0.8.8 P2.5 — C2.1 备份链退役 (v088-p25-c21) | - | - |
| [DEV-0342] | 2026-11-11 | v0.8.8 P2.5 — C2.4 重建管道 + T4 实测通过 (v088-p25-c24) | - | - |
| [DEV-0341] | 2026-11-11 | v0.8.8 P2.5 启动 — C2.3a 沉降「只写阶段」落地 + 实施顺序二次裁决 (v088 | - | - |
| [DEV-0340] | 2026-11-11 | v0.8.8 P3 移除阶段关闭 — 六 commit 退役 trends/categories/w | - | - |
| [DEV-0339] | 2026-11-11 | v0.8.8 P2 消融阶段关闭 — 20 对象矩阵跑完 + 三条结论回写 + 逃生口还原 (v08 | - | - |
| [DEV-0338] | 2026-11-11 | v0.8.8 实施计划成文 — 逐 commit 可执行清单 + 5 处 PRD 事实偏差校正 (v | - | - |
| [DEV-0337] | 2026-11-11 | v0.8.8 R-17 数据架构热冷分层 — 设计定稿 + PRD 落账（仅设计，零运行代码） (v | - | - |
| [DEV-0335] | 2026-11-11 | v0.8.8 P1 裁决阶段关闭 — 18 项批准 + 3 项修订 + 三项补证回写 (v088-p | `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-11.md` / `docs/v0.8. | - |
| [DEV-0334] | 2026-11-10 | v0.8.8 P0 基线阶段关闭 — R-06~R-09 盘点 + M-1~M-8 基线落表 (v0 | `docs/audit/P0_BASELINE_METRICS_2026-11-10.md` / `docs/audit | - |
| [DEV-0333] | 2026-11-10 | v0.8.8 前端类型漂移修复 — api/v1.ts 枚举回归 codegen 真源 (v088- | `frontend/src/api/v1.ts` / `frontend/src/components/sentinel | - `npx tsc --noEmit`：0 error |
| [DEV-0332] | 2026-11-10 | v0.8.8 R-13 待办域退役 + R-15 四菜单前端结构优化 (v088-r13-r15-e | `frontend/src/{routes/index.tsx,components/sentinel/**,compo | - `npx tsc --noEmit`：0 error |
| [DEV-0329] | 2026-10-14 | v0.8.7 公开仓库交付收口 — PII 卫生清理 + 版本/文档/资产全链对齐 (v087-pu | `scripts/{migrate_archive_to_warm,tokenize_colors,tokenize_c | - |
| [DEV-0328] | 2026-10-13 | MP-2 事件类型实例化链路修复 — 接通采集→抽取→入池调度 job + 前端契约纠偏 (mp2- | `backend/scheduler/jobs/security.py` / `backend/scheduler/sc | - |
| [DEV-0327] | 2026-10-13 | Cubox「导入目录」支持本地化 .md — 修 NOT NULL updated_at 约束崩溃  | `backend/services/cubox_sync.py` (`_normalize_md_tags`/`_md_ | - |
| [DEV-0326] | 2026-10-13 | 放行通用赞/踩 — 非安全内容 reaction 哨兵域持久化, 不污染兴趣权重 (generic- | `backend/repository/hotspot_repo.py` (哨兵常量 + `_SQL_INTEREST_ | - |
| [DEV-0325] | 2026-10-12 | 删除 DEV-0324 残档哨兵 — 第一性原理对抗性审查判定顶冗余 (cleanup-residu | - | - |
| [DEV-0324] | 2026-10-12 | 清理 job 告警第三形态 — ok=True 却零效果的残档不变量哨兵 (cleanup-resi | - | - |
| [DEV-0323] | 2026-10-11 | 备份卡滚动保留模型 — 1 full + 3 增量 roll-forward 合成 (backup- | - | - |
| [DEV-0322] | 2026-10-11 | 清理卡三档滚动模型 — 近三档大小展示 + 每次归档最旧一档 (qcl-tier-rolling) | - | - |
| [DEV-0321] | 2026-10-11 | 清理类 job 告警全覆盖 — 实弹当轮抓获 db_diet 路径静默空转 (cleanup-ale | - | - |
| [DEV-0320] | 2026-10-11 | /maint 索引卡前置状态显示 — 重建前先看索引健康 (index-health-probe) | `backend/services/maintenance_service.py` (+`index_health(mo | - |
| [DEV-0319] | 2026-10-11 | telemetry_window job 层告警 — skip 不再静默 (cleanup-skip | `backend/scheduler/jobs/maintenance.py` (+`_skip_is_legitima | - |
| [DEV-0318] | 2026-10-11 | 清理功能验证 — 三层根因: 每周清理 job 已空转六周 (db-cleanup-live-fir | - | - |
| [DEV-0317] | 2026-10-11 | /maint 健康卡契约漂移修复 — 监控 fail-loud (maint-health-cont | - | - |
| [DEV-0316] | 2026-10-11 | 内容偏好 AI 自动化 — 统计自动学习 + LLM 建议采纳 + 手动折叠 (content-pr | - 后端: `repository/hotspot_repo.py` (+interest_signal_stats_b | - |
| [DEV-0315] | 2026-10-11 | 内容偏好 (类目/来源) 第二轴 — A+B 整合归拢设置 (content-preferences | - 后端: `services/hotspot_service.py` (`CONTENT_PREF_KEY`/`PRE | - |
| [DEV-0314] | 2026-10-10 | reaction 诚实回滚 + 首页行为埋点接线 + 非安全偏好通道设计留档 (reaction-h | - | - |
| [DEV-0313] | 2026-10-10 | interest no_domain 补归因 — 三层归因 tags→标题→category 兜底  | `backend/services/interest_engine_service.py` (_attribute_do | - |
| [DEV-0312] | 2026-10-10 | 预存漂移清零 — ruff 46 错归零 + 架构数字 services 160 同步 (drift | - | - |
| [DEV-0311] | 2026-10-10 | 资讯赞/踩 → 推荐优化 v1 — reaction 状态型信号 (feed-reaction-v1 | `backend:interest-engine`, `backend:interest-api`, `backend: | - |
| [DEV-0310] | 2026-10-10 | instance_lock mkdir fail-open 一致性 — 锁链路声明与行为对齐 (lo | `backend:instance-lock`, `backend:tests` | - |
| [DEV-0309] | 2026-10-10 | 启动失败路径关闭链 — R15 收口 (startup-failure-teardown) | `backend:main`, `backend:tests` | - |
| [DEV-0308] | 2026-10-09 | LLM/慢批循环停机协作让出 — R14 收口 (shutdown-cooperative-yiel | `backend:shutdown`, `backend:auto-classifier`, `backend:info | - |
| [DEV-0307] | 2026-10-09 | 停机链 R13/R16/R17 打包 — deadline 派生预算 + 哨兵 import 兜底  | `backend:shutdown`, `backend:main`, `backend:api-events`, `b | - |
| [DEV-0306] | 2026-10-09 | 停机链 R10/R11/R12 收口 — MCP SSE 接哨兵 + 锁产权收割 + 二次 TERM | `backend:mcp-sse-shutdown`, `backend:api-mcp-config`, `backe | - |
| [DEV-0305] | 2026-10-09 | 停机总监时器 — R8+R9 兜底 (executor join / 无界 await 穿透) (s | `backend:shutdown`, `backend:sigterm-sentinel`, `backend:mai | - |
| [DEV-0304] | 2026-10-09 | catchup 同步 SQL 全面线程化 — 启动窗口 health 超时治本 (catchup-o | `backend:catchup-service`, `backend:tests` | - |
| [DEV-0303] | 2026-10-09 | 停机链 R2/R4/R5/R7 收口 — 退出尾闸 + 孤儿自动收割 + 重启 SOP (shutd | `backend:shutdown`, `backend:instance-lock`, `backend:sigter | - |
| [DEV-0302] | 2026-10-08 | 停机链 R1+R3 修复 — SSE 停机哨兵前置 + watchdog 优雅停机 (shutdow | `backend:core-events`, `backend:api-events`, `backend:sigter | - |
| [DEV-0301] | 2026-10-08 | uvloop SIGTERM 停机盲区根因修复 — 排空超时有界化 (sigterm-shutdow | `run.py`, `backend:main`, `ops:process` | - |
| [DEV-0300] | 2026-10-08 | CVE 空壳治理 + NVD 回源 + 奇安信式漏洞模板 (cve-enrich-template) | `backend:cve-enrich`, `backend:deep-read`, `backend:search`, | - |
| [DEV-0299] | 2026-10-08 | wiki 深读空原文缺陷修复 — 原文真源切 llm-wiki-2.0 (wiki-deepread | `backend:deep-read`, `backend:wiki-fs` | - |
| [DEV-0298] | 2026-10-08 | 深读 knowledge 分支补齐 — P4-1 锚点桥接 (deep-read-knowledge | `backend:deep-read`, `frontend:search` | - |
| [DEV-0297] | 2026-10-08 | P4 检索重构生产重启 + SIGTERM 停机缺陷取证 (p4-restart-sigterm-f | `ops:process`, `backend:search`, `run.py` | - |
| [DEV-0296] | 2026-10-08 | 统一检索 P4 重构 — 四项结构性修复 (search-p4-revamp) | `backend:search-service`, `backend:command-bar`, `frontend:s | - |
| [DEV-0295] | 2026-10-08 | /knowledge/canvas 画布 demo 页退役 — 重定向 graph (p3-canv | `frontend:routes`, `frontend:sentinel`, `frontend:i18n`, `fr | - |
| [DEV-0294] | 2026-10-08 | dev即生产拓扑检查 + run.py 单实例守卫 (instance-lock) | `ops:process`, `backend:utils`, `run.py`, `backend:tests` | - |
| [DEV-0293] | 2026-10-08 | P3 生产重启 + 双实例僵尸事故处置 + 观测窗重锚 (p3-restart-incident) | `ops:process`, `backend:info-filter`, `backend:scheduler`, ` | - |
| [DEV-0292] | 2026-10-07 | v0.8.7 P3-F: 语义过滤异步化 post-ingest 化 (p3-f-semantic- | `backend:info-filter`, `backend:scheduler-collect`, `backend | - |
| [DEV-0291] | 2026-10-07 | v0.8.7 P3-B: MCP server 只读导出 v1 执行域 4 工具 (p3-b-mcp | `backend:api-mcp`, `backend:mcp-stdio`, `backend:tests-mcp` | - |
| [DEV-0290] | 2026-10-07 | v0.8.7 P3-D + P3-E: gate 限频预算调参 + HOT db 阈值校准 (p3- | `backend:config`, `backend:ai-hub`, `scripts:check-temp-db`, | - |
| [DEV-0289] | 2026-10-07 | v0.8.7 P3-C: KPI 口径切换 — 分诊时延 + artifact 产出率 (p3-c- | `backend:kpi`, `backend:api-ops`, `backend:core-routers`, `d | - |
| [DEV-0288] | 2026-10-07 | v0.8.7 P3 规划定稿: 工单池清偿 + 观测能力落地 (p3-plan) | `docs:prd`, `docs:plan` | - |
| [DEV-0287] | 2026-10-07 | v0.8.6 债务工单清偿: D1-D5 五项 + 环境项归档 (debt-sweep-d1-d5) | `backend:scheduler`, `backend:ai-hub`, `backend:observabilit | - |
| [DEV-0286] | 2026-10-07 | v0.8.6 t24 终版观测 + P2-1③ 清零确认 → P2 阶段收口 (t24-final- | `backend:ops`, `backend:v1-signals`, `docs:prd` | - |
| [DEV-0285] | 2026-10-04 | v0.8.6 P2-6: 竞品参照复盘 (p2-6-competitive-review) | `docs:prd`, `docs:review` | - |
| [DEV-0284] | 2026-10-04 | v0.8.6 P2 轨②: 桥内评分门槛落地 (p2-rail2-bridge-score-gate | `backend:v1-signals`, `backend:v1-admission`, `backend:ai-hu | - |
| [DEV-0283] | 2026-10-04 | v0.8.6 P2-3 + P2-4: 死代码尾巴 + SK-04 直写端点收编 (p2-3-p24 | `frontend:sentinel`, `backend:knowledge-service`, `backend:a | - |
| [DEV-0282] | 2026-10-04 | v0.8.6 P2-1: G2① gate-detect 显式 outcome (p2-1-gate | `backend:ai-hub`, `backend:quality`, `backend:api-llm-status | - |
| [DEV-0281] | 2026-10-04 | v0.8.6 P2-0 4 双轨处置: info_filter deny AGI Hunt + 桥内 | `backend:info-filter`, `backend:v1-signals`, `docs:prd` | - |
| [DEV-0280] | 2026-10-04 | v0.8.6 质量规则两层模型 — 专家规则 + AI 语义规则 (owner 点名立项, qual | `backend:quality-pipeline`, `backend:quality-gates`, `backen | - |
| [DEV-0279] | 2026-10-04 | v0.8.6 P2-0 观测纪要: T0 vs t24 对比 (p2-0-observation-m | `docs:prd`, `docs:plan`, `backend:ops` (纯只读观测, 零代码变更) | - |
| [DEV-0278] | 2026-10-04 | v0.8.6 P2-2: E8 真源缺列补齐 — entities 进 frontmatter +  | `backend:knowledge-sync`, `backend:knowledge-repo`, `docs:pr | - |
| [DEV-0277] | 2026-10-04 | v0.8.6 P2 收敛冻结阶段规划定稿 (p2-freeze-plan) | `docs:prd`, `docs:plan`, `backend:ai-hub-gate-detect`, `back | - |
| [DEV-0276] | 2026-10-04 | v0.8.6 P1-8: warm.X 裸引用 CI 门禁 — accessor 强制收口 (p1- | `backend:repository-db`, `backend:health-query`, `scripts:ci | - |
| [DEV-0275] | 2026-10-03 | v0.8.6 P1-7: 前端 fetch 竞态修复 — 24 风险文件统一卸载守卫 (p1-7-f | `frontend:hooks`, `frontend:secnews-feed`, `frontend:knowled | - |
| [DEV-0274] | 2026-10-03 | v0.8.6 P1-6: sync apply_bundle 事务化 + signals 消流归因报 | `backend:sync-bundle`, `backend:repository-db`, `backend:v1- | - |
| [DEV-0273] | 2026-10-03 | v0.8.6 P1-5: 质量门禁拒收回放 — item_id+raw_data+UI (p1-5- | `backend:quality-pipeline`, `backend:quality-repo`, `fronten | - |
| [DEV-0272] | 2026-10-03 | v0.8.6 P1-4: 对话式命令栏 — 四类固定意图 + 全命令 run record — M4 | `backend:command-bar`, `backend:run-ledger`, `frontend:senti | - |
| [DEV-0271] | 2026-10-03 | v0.8.6 P1-3: 副驾四卡走提案通道 + 四 kind 批准全产物化 — M3 轴③ (p1 | `backend:copilot-drafter`, `backend:run-ledger`, `frontend:a | - |
| [DEV-0270] | 2026-10-03 | v0.8.6 P1-2c: ai_classify 主流量化 — 零消费点收编 + 批级预算 (p1 | `backend:auto-classifier`, `backend:collect-jobs`, `docs:prd | - |
| [DEV-0269] | 2026-10-03 | v0.8.6 P1-2b: T4 真门 — SCORE_FALLBACK 双语义移除 + 候选殿后防 | `backend:kl-trigger-t4`, `backend:ai-hub-scores`, `docs:prd` | - |
| [DEV-0268] | 2026-10-03 | v0.8.6 P1-2a: v1_signal_bridge 主流桥落地 — hotspots→si | `backend:v1-signal-bridge`, `backend:scheduler-collect`, `do | - |
| [DEV-0267] | 2026-10-03 | v0.8.6 P1-1 收官: 旧 /api/v1/judgments/generate 退役 41 | `backend:judgment-api`, `frontend:v1-api`, `scripts:golden-w | - |
| [DEV-0266] | 2026-10-03 | v0.8.6 P1-1 收尾: failed Run 原地重试端点 — 产物化失败可凭 run_id | `backend:run-ledger`, `backend:v1-run-repo`, `docs:prd` | - |
| [DEV-0265] | 2026-10-03 | v0.8.6 P1-1 切片3: 审批收件箱前端 + Case 页 AI 起草接线 — 用例 A U | `frontend:action-page`, `frontend:v1-case`, `docs:prd` | - |
| [DEV-0264] | 2026-10-03 | v0.8.6 P1-1 切片2: AI 起草研判接线 + 研判产物 sha256 登记 — 用例 A | `backend:run-ledger`, `backend:ai-hub`, `backend:v1-evidence | - |
| [DEV-0263] | 2026-10-02 | v0.8.6 P1-1 切片1: Run 账本后端基座 — migration 131 + v1_p | `backend:repository-db`, `backend:run-ledger`, `backend:api- | - |
| [DEV-0256] | 2026-10-02 | v0.8.6 P0-6 落地: DEFAULT_SCORE 假成功删除 — 审计 E3, AI 失败 | `backend:ai-hub`, `backend:triggers` | 新增 test_p0_6_no_fake_score.py 8 用例 (验收: 超时→None+usage_log ok=0 / 垃圾响应→ |
| [DEV-0255] | 2026-10-02 | v0.8.6 P0-5 落地: E4 misfire 全量声明 + run record 统一 +  | `backend:scheduler`, `backend:observability`, `backend:api-r | 后端 test_ops_runs.py 13 passed (启动后 grace 继承 + AST 全量声明纪律 + ensure 幂等/穿 |
| [DEV-0254] | 2026-10-02 | v0.8.6 P0-4 落地: 迁移器 duplicate column 逐语句容忍重放 — 审计  | `backend:repository-db` | 新增 test_migration_s2_tolerant_replay.py 7 passed (验收用例"已存在列+后续语句生效" +  |
| [DEV-0253] | 2026-10-02 | v0.8.6 P0-3 落地: TokenAuthMiddleware 全入口覆盖 — 审计 S1, | `backend:api-middleware` | test_p0_security.py 20 passed (+TestS1NonApiEntrypoints 5 用例: mcp 无 to |
| [DEV-0252] | 2026-10-02 | v0.8.6 P0-2 落地: warm 投影索引自愈 — 审计 E19, 4,348 行表热路径  | - | 新增 test_warm_indexes.py 5 passed (SEARCH 断言 + 幂等 + 未 ATTACH no-op + 无表 |
| [DEV-0251] | 2026-10-02 | v0.8.6 P0-1 落地: gateway._resolve_model 真实消费 task_o | `backend:ai-hub-gateway`, `config:llm.yaml` | test_s4_1_model_router 10 passed (+TestResolveModelConsumesOverride 4  |
| [DEV-0250] | 2026-10-02 | v0.8.6 PRD 定稿回写: 主 PRD v0.8.6-A 条目 + 九章版路线取代横幅 + 审 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` (九章版头部横幅 + 变更记录  | - |
| [DEV-0249] | 2026-10-02 | v0.8.6 改造 PRD 起草: AI Native 证据工作台 (四轴全选) — prd-ite | `docs:prd`, 全域 | - |
| [DEV-0248] | 2026-10-02 | force 写入提示的可感知性: warn 色第三态 — "未经验证"不再淹没在成功绿里 (llm- | `frontend:settings-shell`, `frontend:model-pool` | - |
| [DEV-0247] | 2026-10-02 | force 跳过探测的提示文案补全: 写入 message/拒绝 error/前端 force 重试 | `backend:ai-hub-routing-writer`, `frontend:model-pool` | - |
| [DEV-0246] | 2026-10-02 | 路由写入 key 体检: 无 key 拒绝 + 有 key 在线探测 — 单点锚点写入前拦截必败配置 | `backend:ai-hub-routing-writer`, `backend:llm-pool-api` | test_routing_writer 17 passed (9 既有 + 8 新) / test_llm_pool 12 passed;  |
| [DEV-0245] | 2026-10-02 | 模型一键写入 yaml 路由: routing_writer 定点编辑 task_overrides | `backend:ai-hub-routing-writer`, `backend:llm-pool-api`, `fr | test_routing_writer 9 passed (定点编辑不误伤/备份/幂等 noop/补建不重复/yaml 注入拒绝/未知 pr |
| [DEV-0244] | 2026-10-01 | 模型池重构: pi 归位 Agent 通道 + 内置国产主流平台目录 (提供 key 即自动识别可用 | `backend:ai-hub-pool`, `backend:llm-pool-api`, `backend:egre | 池与路由分权 — pool.py 管"有哪些平台/key/可用模型", llm.yaml 管"哪个任务路由到哪个 provider/mode |
| [DEV-0243] | 2026-10-01 | LLM 检测假开关清退: quality.llm_enabled 无消费方 + GET 不回显致"每 | `backend:llm-status-api`, `frontend:settings-quality` | 用户意图 "一次配置长期有效" 的本质 = "配一次检测一直在" — 真实架构下配置即密钥 (SecretsPanel 加密保险箱 / en |
| [DEV-0242] | 2026-10-01 | generate_meta 文档漂移根治: 声称"自动维护"但无写入能力 — +--fix 落实契约 | `scripts:generate-meta`, `docs:agents-mirror` | 裸调用保持"JSON 到 stdout" (脚本自身 usage 契约, 与 root AGENTS.md 旧指引冲突处按 Rule 7 裁 |
| [DEV-0241] | 2026-10-01 | 知识体系 P0/P1 首批修复: kl:archived 归档终态 + 投影重建机制化 + 检索页接 | `backend:kl-state-machine`, `backend:wiki-archiver`, `backen | 定向 test_kl_state_machine + test_wiki_archiver_retention + test_knowled |
| [DEV-0240] | 2026-10-01 | wiki 投影 full_rebuild 兑现 + 纯数字 id YAML 强转扭曲根治 — war | `backend:knowledge-sync`, `backend:chunk-service`, `llm-wiki | 豁免仅限 id/slug 两键 — 最小收紧, 所有 parse_frontmatter 消费方 (history_import/cubox |
| [DEV-0239] | 2026-10-01 | 告警列表恒空根治: v1 路由 /api/alerts/{id} 抢先捕获 /api/alerts/ | `backend:api-registry`, `backend:alert-api`, `frontend:senti | 最小修复 = 交换 2 行注册序, 不动任何路由定义; v1 `GET /api/alerts/{真实id}` 不受影响 (v2 无同级 G |
| [DEV-0238] | 2026-10-01 | 拒收日志人话化: 词典兜底+LLM 批量解释双层架构 + 拒收日志页迁设置运维区 (rejectio | `backend:rejection-explain`, `backend:collect`, `backend:ai- | 双层架构 — 词典层 (前端纯函数, 零 LLM 恒可用, 10 flag 全覆盖) 兜底 + LLM 层 (批量回填 explain, 结 |
| [DEV-0237] | 2026-09-27 | 精选功能落地: pick_score 多信号合成 + Top-N 落列 + 精选/深读/全量视图 — | `backend:pick`, `backend:hotspots-api`, `frontend:sentinel` | pick_score 纯规则合成 (spec §3.1 的 boost×10 修正为 (boost-1)×25 — interest_eng |
| [DEV-0236] | 2026-09-27 | 资讯告警落地: 首页"告警"从假告警升级为 4 规则+pi 复核的真告警列表 — 词表筛+fail- | `backend:news-alert`, `backend:alert-api`, `frontend:sentine | 方案 A — 扩展告警体系思想但资讯域判定住独立服务 (alert_engine 既有 2 条 CVE 规则判定对象是 security_e |
| [DEV-0235] | 2026-09-27 | 校对室刷屏根治: F4 预去重 known_urls 被 _MAX_LIMIT=200 钳制 7d  | `backend:quality-hook`, `backend:hotspot-repo` | 预去重只需要 url 集合, 不需要完整 HotspotItem — 新增 url-only SELECT DISTINCT 轻量查询绕开  |
| [DEV-0234] | 2026-09-27 | pi 升为 ai_hub 主力引擎: 实弹验收揪出裸模型名跨 provider 歧义 → model | `backend:ai_hub` | ① 主力化走纯配置 (default_provider + fallback 链首), "取代"= 主力地位更替而非物理删除 — pi 子进 |
| [DEV-0233] | 2026-09-26 | 论文抓取能力收口: arXiv 真实拉取验证揪出 sortBy 非法值 + Fastly 限流节拍锁 | `backend:paper-collector` | ① 参数修正三处同步 (类常量为注册 URL 单一真源; 123 在本机已应用且 schema_version 无内容校验, 改文件不重跑, |
| [DEV-0232] | 2026-09-26 | 数据源体系治理: media_kind 介质维度 + 统计层空壳清理工具链 + 系统源手动管理 +  | - 计划/设计: `docs/superpowers/plans/2026-09-26-source-governanc | media_kind = 介质维度 (web/wechat/multimedia), 与 kind (采集方式 html/rss) 正交;  |
| [DEV-0231] | 2026-09-26 | 自动入管规则引擎: 高价值资讯自动进入 KL 管线 (质量阈值 + 每日上限 + 域命中 + 游标防 | - 计划/设计: `docs/superpowers/plans/2026-09-26-auto-intake.md`  | 入管判据 = quality_score ≥ 阈值 (默认 85) 且 (可选) 命中关注域 (空画像 = 不过滤, interest 系统 |
| [DEV-0230] | 2026-09-26 | KL 管线有效性治理: 死信落库 + 值域收敛 + 吞吐视图 + warm 自愈 + 入口复活 E2 | - 计划: `docs/superpowers/plans/2026-09-26-kl-pipeline-revival | md 真源哲学不变 (SQLite 仅投影), 全链不碰 ai_hub; 死信治理沿 044 CHECK 契约归组不破 schema; 值域 |
| [DEV-0229] | 2026-09-24 | 采集密度门禁: 三信号复合乘子 M_q×M_r×M_i + 拒收聚合 + 域命中 + 关注域 AI  | - 计划/设计: `docs/superpowers/plans/2026-09-24-density-gating.m | 三信号只作用于调度间隔, 静态 cadence 配置保持 base 可回退; M_i 消费只读用户勾选域, AI 推荐**不自动生效** ( |
| [DEV-0228] | 2026-09-24 | 采集闭环优化: 观测修复 + 失效源自动退役 + 僵尸清理脚本 + 质量自适应 cadence | - 计划: `docs/superpowers/plans/2026-09-24-collector-closedloo | 只动调度/健康/闭环层, 不碰 13 collector 抓取本体与 ai_hub 调用链; 退役走归档语义 (retired + 可追溯告 |
| [DEV-0227] | 2026-09-23 | 设置页 IA 重构收口 (P1-P3): 17→7 cat + settings namespace | `frontend:settings`, `backend:settings-api`, `backend:sync`, | 三期独立交付 (P1 前端 IA → P2 后端端点 → P3 表治理), 每期独立回归; sync 白名单与 settings_servi |
| [DEV-0226] | 2026-09-21 | main 采集能力异常三层根因修复: 进程残留 + main 库 schema 漂移 + lifes | - `backend/main.py` (修改: 两个图点火 hook attack_loader + mitre_at | ①schema 修复以 `scripts/retention.json` 为表温度归属唯一权威, 五相脚本 (备份→warm 建对象→迁数据 |
| [DEV-0225] | 2026-09-21 | migration 119 启动崩溃修复 + 全量回归 6 失败清零 + 全仓库接口梳理 | - `backend/repository/migrations/119_item_entities.sql` (修改: | 两条修复模式确立 — ①gate-off 测试: `monkeypatch.setenv('HOTSPOT_FEATURE_GATES',  |
| [DEV-0197] | 2026-09-19 | CVE 分析/合规矩阵路由 404 修复 + 前端加载反模式治理 | - `backend/api/cve_analytics.py` (修改, `APIRouter()` → `APIRo | 后端修根因 (prefix), 前端修共病 (吞错/渲染期副作用/无自动加载) — 失败必须可见, 数据到位即加载。全库清扫 7 处裸 `A |
| [DEV-0196] | 2026-09-19 | 管线 LLM 三 gate 开闸 + pi provider 配置接线 | - `backend/config/feature_gates.toml` (三 gate false→true: se | - 路由接线: STANDARD 档是统一锚点 — score / ner (TASK_TIER_MAP 显式) 与 semantic_fi |
| [DEV-0180] | 2026-09-19 | 管线 LLM pi 化 + 三能力补齐（方案 B） | - `backend/services/ai_hub/pi_transport.py` (新增, NDJSON 解析共享 | - 双通道统一: 管线 LLM 走 ai_hub (pi provider 子进程 `pi -p --mode json`, prompt  |
| [DEV-0195] | 2026-09-16 | Cubox 同步异常修复 + CLI 导出/本地目录导入兜底能力 | `backend:cubox-sync`, `backend:cubox-import-api`, `frontend: | - **根因修复**: `_cubox_env()` 在子进程 PATH 注入 `~/.local/bin` (argv 保持字面量——Mi |
| [DEV-0194] | 2026-09-16 | UI 微调 — PIPELINE LIVE 与队列同行 (心跳灯 40→16 + 压缩) | `frontend/src/components/sentinel/SentinelShell.tsx` (灯数 40→ | 灯数上限 40→16 (16×8px ≈128px), 灯条尺寸 7×12→6×10 + gap 2, flex-wrap nowrap;  |
| [DEV-0193] | 2026-09-16 | Bug修复 — Phase 4 五视图双壳回归 (owner 实机发现: 报头/版面条/印务条渲染两 | `frontend:phase4-views`, `frontend:page-layout` | 五页摘除自嵌壳与 import (PageLayout 单壳提供导航/版面条/心跳条, menuOf 自动归属不变); nav4_shell |
| [DEV-0192] | 2026-09-16 | UI 重构收尾批 B — 7 页编辑化收尾 (版式/源矩阵/统计条/衬线 sweep) | `frontend:settings`, `frontend:pipeline`, `frontend:analytic | - **B1**: SectionDef 增 `layout: 'form' / 'mixed'` 提示字段 (默认 form 单列全宽); |
| [DEV-0191] | 2026-09-16 | UI 重构收尾批 C3 — hub-stats 聚合端点 + khub 切换 (台账全闭环) | `backend:hub-stats`, `frontend:knowledge-hub` | - **聚合器逐源容错** (`_safe` 包装): 单源异常置 None → 前端显示 …, 不拖垮整个响应 (队列源在 pipelin |
| [DEV-0190] | 2026-09-16 | UI 重构收尾批 C2 — 批注 B+ 锚点落地 (reader 接线 + migration 11 | `frontend:deep-reader`, `backend:annotations`, `docs:unimple | - **后端最小增量**: migration 118 (ALTER ADD quote TEXT, 3 行) + `AnnotationC |
| [DEV-0189] | 2026-09-16 | UI 重构收尾批 C1 — 编目室接真实数据 (0 后端) | `frontend:knowledge-library` | - **零后端**: `knowledge_items` 表 (migration 018) 即编目事实源; 不建 knowledge_li |
| [DEV-0188] | 2026-09-16 | UI 重构收尾批 A — 快赢修整 8 项 (+ 修 InfiniteCanvas passive  | `frontend:sentinel-css`, `frontend:events-review`, `frontend | - **A1 (P0)**: `--sn-bandnav-h` 变量 (33px/收起 24px) 贯穿 sticky 链 — 第一条 co |
| [DEV-0187] | 2026-09-16 | C2 批注锚点定稿 B+ — 收尾批方案文档全面更新 | `docs/UI_REFACTOR_FOLLOWUP_PLAN_2026-09-16.md` (6 处更新), `doc | B+ 升格进 C2 主设计 (POST payload 增 quote 字段 / 锚点约定改引文+偏移 / migration 118 AL |
| [DEV-0186] | 2026-09-16 | 收尾批裁决落账 (D1/D2 关闭) + C2 锚点抗漂移补充设计 (B+ 方案) | `docs/UI_REFACTOR_FOLLOWUP_PLAN_2026-09-16.md` (D 批裁决列 + 新增  | 漂移根因 = 纯偏移锚定在 wiki-first 活文档上, 重采集/编译回写/AI write-back 经 `write_item_to |
| [DEV-0185] | 2026-09-16 | UI 重构收尾批方案设计 — 五阶段遗留项成案 (+ UNIMPLEMENTED 台账两处事实修正) | `docs:followup-plan`, `docs:unimplemented-ledger`, `product: | - 盘点五阶段全部遗留 (14 项考虑/增强 + 7 页面顺延 + 3 后端缺口), 按快赢/页面/后端/裁决分四批 (A/B/C/D) 成 |
| [DEV-0184] | 2026-09-16 | 全系统 UI 重构 — Phase 5 无限画布 paradigm 接入 (graph + kcan | `frontend:infinite-canvas`, `frontend:knowledge-canvas`, `fr | - **共享组件先行**: `InfiniteCanvas` 把方案B 的视口/世界/交互逐字移植并令牌化——拖拽空白平移（pointer  |
| [DEV-0183] | 2026-09-16 | 全系统 UI 重构 — Phase 4 新增视图 5 件套 + UNIMPLEMENTED 台账 ( | `frontend:new-views`, `frontend:routes`, `docs:unimplemented | - **逐视图数据契约核对后落地**（实现与 spec 漂移按事实回写）: events 计划表写"部分存在"→实测 6 端点全在（migr |
| [DEV-0182] | 2026-09-16 | 全系统 UI 重构 — Phase 3 第一批: P0 三页 + SecNews 栏头编辑化 | `frontend:sentinel-css`, `frontend:action-css`, `frontend:se | 按 redesign-existing-projects 技能纪律「不重写、定向升级」：三页 DOM/数据流/交互零改动，排版层级经 CSS |
| [DEV-0181] | 2026-09-16 | 全系统 UI 重构 — Phase 2 壳与布局编辑部化 (+ DEV-0180 两处 P0 修复) | `frontend:sentinel-shell`, `frontend:design-system`, `fronte | - **壳三段编辑部形态**: 按 `dev_plan §2.1` 把 appbar→masthead（衬线品牌字 + 四菜单排版式导航 n |
| [DEV-0224] | 2026-09-15 | v0.8.6 正式版 PRD 发布 | `product:v0.8.6`, `requirements:prd` | 统一资讯到成果复用路径，按岗位保留不同模板和验收标准。 |
| [DEV-0180] | 2026-09-15 | 全系统 UI 重构 — Phase 1 编辑风设计系统地基 | `frontend:design-system`, `frontend:editorial`, `frontend:th | - **Phase 1.1 Token 迁移**: 在 `index.css` 新增 `:root[data-theme="paper"]` |
| [DEV-0223] | 2026-09-14 | v0.8.6 自定义事项流程安全底线裁决 | `product:v0.8.6`, `security:workflow-policy` | 将业务流程配置权与系统安全底线分层。AI 可帮助生成和调整业务规则，但所有配置必须经过不可关闭的系统约束校验。 |
| [DEV-0222] | 2026-09-14 | 四类安全工作场景批判性 PRD 审查 | `product:prd-review`, `requirements:critical-analysis` | 逐项比较四类工作的输入、证据、完成标准、权限与风险；保留四菜单作为导航共享层，拒绝将四类工作误判为同一业务流程；提出共享事项内核 + 岗位模 |
| [DEV-0221] | 2026-09-14 | 安全人员 AI 工作台 PRD 二次复审与事实纠偏 | `product:prd-review`, `docs:authority`, `ux:workflows` | 使用 prd-iterative 三维审查与 redesign-existing-projects 现状诊断，按用户成果追踪页面/API/服 |
| [DEV-0179] | 2026-09-14 | 全仓 PRD 重新分析与收敛（单一权威 PRD 输出） | - `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` (新增，单一权威 PRD) | - Phase 1 现状审计：逐维度比对文档声称 vs 代码实测（路由/API/v1.0 域对象/B0-B7/MITRE/设计落地/飞轮诊断 |
| [DEV-0178] | 2026-09-14 | NAV4 + P3 收口 (2026-09-14) | - `frontend/src/components/MaintPage.tsx` (新增) | - P3 临时页: /maint 复用 /api/maintenance/* 10 端点; /knowledge/canvas EChart |
| [DEV-0220] | 2026-09-13 | 金融事件类型语料来源扩充 (2026-09-13) | `data/security/event_types_seed.json` | 扩充 `event_types_seed.json` 中金融三类的 `report_source_pool`，新增 FATF/ISO/GB/ |
| [DEV-0219] | 2026-09-13 | MP-2 API 层拆分修复 + 架构数字同步 (2026-09-13) | `backend/api/event_technique_api.py`, `backend/api/event_typ | - API 拆分: 原 200 行文件按端点语义拆为 `event_technique_api.py` (107 行, candidates |
| [DEV-0215] | 2026-09-13 | MP-2 安全事件类型实例化方案立项: 5 agent 并行 + 抽审编排 + 金融三阶 | docs/PLAN_MP2_EVENT_TYPE_2026-09-13.md (新建, 270+ 行), docs/FE | - |
| [DEV-0214] | 2026-09-13 | mitre v3 设计稿定稿: 4 开放问题全关 + 抽审规约 + 知识↔判断层双向关联 | docs/DISCUSSION_MITRE_KNOWLEDGE_2026-09-13.md (v3 整版重写), doc | - |
| [DEV-0213] | 2026-09-13 | 设计稿复议落账: P1-0 批准 + CodeGarden 全量识别修订 + mitre 实例化标签 | docs/DESIGN_P10_EXECUTOR_2026-09-13.md (状态→已批准), docs/DESIGN | - |
| [DEV-0212] | 2026-09-13 | 三份设计稿落地 (决策 1/4/6 的讨论交付物) | docs/DESIGN_P10_EXECUTOR_2026-09-13.md, docs/DESIGN_CODEGARD | - |
| [DEV-0211] | 2026-09-13 | 决策 2 收尾: sentinel 域 SSE 5 处迁移 realtime.ts — 失效统一完成 | frontend/src/components/sentinel/{SentinelHomePage,JudgePage | - |
| [DEV-0210] | 2026-09-13 | 决策 3 执行: knowledge_items 裸读归零 — 43 处/21 文件→0 | 23 文件 ~48 处注入 (scheduler/jobs×4, services×12, triggers t1~t5 | - |
| [DEV-0209] | 2026-09-13 | R4 收缩: skill_registry⇄skill_runner 环解开 — 环白名单归零 | backend/services/skill_registry/core.py (execute 改 runner 必填 | - |
| [DEV-0208] | 2026-09-13 | R3 收缩: 四大 api 文件拆分 — 行数豁免 36→32 | knowledge_api 352→28 聚合+4 子文件; case_api 390→31+5; sources 58 | - |
| [DEV-0207] | 2026-09-13 | CRM 业绩座舱域整体删除 (owner 裁决 4) — 含 security-cockpit 设计 | 删 backend api×4 + crm_stats_service + repo×2 + tests×3 + 前端  | - |
| [DEV-0206] | 2026-09-13 | R2 豁免收缩: collection 域四表补 repo — 豁免 46→42 | backend/repository/collection_repo.py (新 7 方法), backend/serv | - |
| [DEV-0205] | 2026-09-13 | ai_hub write_back 外移 — 知识域↔ai_hub 域级环解开 (owner 授权, | `services:ai_write_back` (新), `services:ai_hub`, `api:write_ | write_item/write_score/update_frontmatter facade 外移 backend/services/a |
| [DEV-0204] | 2026-09-13 | R2 豁免收缩: v1_admission 四表补 repo — 豁免清单 50→46 | `repository:admission_repo` (新), `services:v1-admission`, `t | AdmissionRepository 风格对齐 v1_evidence_repo (conn 注入 + _c() 回退 thread-lo |
| [DEV-0203] | 2026-09-13 | 解耦 Batch 5 收口: 裸 fetch 280→11 (网络调用归零) + 审计 P1 修复  | frontend/src/hooks/realtime.ts (P1 修复: unmount 清理读 slotsRef. | - |
| [DEV-0202] | 2026-09-13 | Batch 5 任务 D — 裸 fetch 清扫集群 1 (root components + s | 组件 54 文件 — src/components 根级 23 (BookmarkImport/CompileTrigg | 全部裸 fetch 改经 lib/api (apiFetch/getJSON/postJSON)。≥2 文件共用端点收敛进域客户端: api |
| [DEV-0201] | 2026-09-13 | 解耦 Batch 5 任务 E: 裸 fetch 清扫 (集群 2 — knowledge/secn | frontend/src/lib/api.ts, frontend/src/lib/interest.ts, front | 全部裸 fetch 改经 lib/api (apiFetch/getJSON/postJSON)。≥2 文件共用端点收敛进域客户端: 新建  |
| [DEV-0200] | 2026-09-13 | 解耦 Batch 5 任务 C: SSE 失效统一 — realtime.ts 注册器 + v1 域 | frontend/src/hooks/realtime.ts (新), frontend/src/hooks/realt | 新统一注册器 realtime.ts — SSE_EVENTS 事件常量收敛 + registerInvalidate (模块级注册/多 h |
| [DEV-0199] | 2026-09-13 | 解耦 Batch 5 任务 A: 前端域客户端 (hotspots + knowledge 簇) | `api:hotspots-client` (新), `api:knowledge-client` (新), `hook | 以 api/v1.ts 为样板新建两个域客户端 (零新依赖, 不引 react-query/SWR), 复用 lib/api (apiFet |
| [DEV-0198] | 2026-09-13 | 解耦 Batch 4: 解环 + R4 守卫 + knowledge/collection 上帝服务 | `services:run_orchestrator` (新), `services:knowledge-split`, | ①解环走"接口提取不改语义"——run_orchestrator 承载 action→run 启动桥接 (注入优先/attempt=1/三层 |
| [DEV-0197] | 2026-09-13 | 解耦 Batch 3: repo 收敛档 A — v1 五表补 repo + R2 守卫冻结增量 + | `repository:v1_evidence_repo` (新), `services:v1-evidence`, ` | 档 A 冻结增量 — R2 守卫 AST 扫全 backend/** (排除 api/tests/migrations/repository |
| [DEV-0196] | 2026-09-13 | 解耦 Batch 2: API 层收口 — knowledge.py 拆分 + api 层直连 SQ | `api:knowledge-split`, `api:sql-sink`, `services:query-servi | 4 个并行实施 agent (文件簇互不相交) + 主会话收口。拆分走"薄聚合 + 自带 prefix 子 router"模式 (本仓 in |
| [DEV-0195] | 2026-09-12 | P0-C 备份链根治: WAL 帧累积 checksum + 三库全量 + 真实恢复演练 + che | `backup:service`, `scripts:check_backup_chain`, `scheduler:m | ①WAL 头按 SQLite 规范解析 (前 3 字节 magic + 字节序标志, page_size/checkpoint_seq 4B |
| [DEV-0194] | 2026-09-12 | P0 安全三连: dsh 命令白名单 + 最小 token 鉴权 + main 回环 guard + | `dsh:supervisor`, `api:middleware`, `config:bind_host`, `fro | 纵深三层 — ①service 层 `validate_command_argv` 白名单 enforce (basename: dsh/p |
| [DEV-0193] | 2026-09-12 | P0 三连: KL 路径穿越封堵 + D13 错误响应体统一 + D12 迁移副本删除 | `backend/wiki_fs/store.py`, `backend/api/kl_pipeline_api.py` | 路径校验放 wiki_fs 层单点 (store.py, 非 api 层, 避开 150 行规则); HTTPException handl |
| [DEV-0192] | 2026-09-12 | P0-E/P0-G 修复: 证据收据死信 + codegarden 假加密 + 明文 key 清扫 | `v1_evidence:receipt`, `judgment:commit`, `codegarden:env_te | P0-E: commit_intent 增 receipt-only 分支 (judgment→v1_judgments / action→ |
| [DEV-0191] | 2026-09-12 | 解耦 Batch 1: SSE 事件总线下沉 core/events — services→api  | `core:events` (新建), `api:events`, `services:sse-publish`, `s | 基础设施下沉 — 总线 (订阅池 + publish_event + subscribe/unsubscribe) 移至 `backend/ |
| [DEV-0190] | 2026-09-12 | NAV4 demo v2 — 真实数据版 (owner 反馈适配) | `docs:demos/NAV4_IA_DEMO` (重写), `scripts:serve_nav4_demo` (新 | ①数据真实化 — demo 页面全部面板改为 fetch 真实 API 渲染 (16 个端点, 逐一 curl 核实过响应形状), CORS |
| [DEV-0189] | 2026-09-12 | NAV4 四大菜单可交互 demo | `docs:demos/NAV4_IA_DEMO` (新建) | 单文件自包含 HTML (零依赖零后端, 双击即开), 视觉令牌对齐 index.css (dark navy + mint accent  |
| [DEV-0188] | 2026-09-12 | 四大菜单 IA 重设计 — 设计方案 (待裁决, 未动代码) | `docs:NAV4_IA_REDESIGN_2026-09-12` (新建) | 全部映射基于代码事实侦察 (ROUTE_REGISTRY 第三版 / SentinelShell LAYER_DEFS+UTILITY_GR |
| [DEV-0187] | 2026-09-12 | POST-R2 设计包实施 — T1~T6 六项全部落地 | `backend:utils/url_safety`, `backend:quality/*`, `backend:wi | T1 三层漏斗实做 — vendor 147 + 故障注入工具 18 整体豁免, backend 33 条逐条核对源码: **A-修复 9* |
| [DEV-0186] | 2026-09-12 | POST-R2 收尾设计包 — 六项未实现/增强项设计 (待裁决) | `docs:POST_R2_ENHANCEMENTS_DESIGN_2026-09-12` (新建) | 设计全部落在只读事实上——①Mimosa 封存扫描透视: 270 条中 vendor 上游 147 (54%) 可整体豁免, 本仓生产代码仅 |
| [DEV-0185] | 2026-09-12 | bid 全链残留清扫 — Category 枚举删除 + quality 门 12→11 + 前后端 | `backend:domain/enums`, `backend:quality/pipeline`, `backend | 枚举成员删除为根, 全部下游引用逐一清理或适配; `from_str("bid")` 变为未知类目拒收 (生产库经 migration 11 |
| [DEV-0184] | 2026-09-12 | Interest Engine R2 — 漂移检测 × 摘要 composite × 周审计命中率代 | `backend:services/interest_engine_service`, `backend:service | 漂移=service `detect_drift()` 复用聚合缓存, 判据加严——行为域不足 3 个不构成 top3 不判 (避免"行为集 |
| [DEV-0183] | 2026-09-12 | hotfix — migration 112 生产三库 FK 解析失败修复 (PRAGMA 包裹) | `backend:repository/migrations/112_remove_bid_data` | 迁移首尾加 `PRAGMA foreign_keys = OFF/ON` 包裹 (连接级 PRAGMA, 仅影响本迁移执行); 数据销毁型迁 |
| [DEV-0182] | 2026-09-12 | Interest Engine R1 — 行为信号 × 域权重 × Feed 连续乘子 (内容门禁  | `backend:services/interest_engine_service` (新建), `backend:re | 单用户兴趣引擎四步——**归因在写入时** (classify_practice_domain(title), item 删除不影响聚合), |
| [DEV-0181] | 2026-09-12 | 实践域词表口径对齐 — owner 定义 10 域 (网络安全/渗透攻防/漏洞挖掘/应急响应/应用安 | `backend:services/auto_classifier`, `frontend:types`, `backe | 旧→新映射——enterprise_security(企业安全建设)→network_security(网络安全, 吸收 安全运营/SOC/ |
| [DEV-0180] | 2026-09-12 | 标讯数据层最终清理 — owner 裁决"不需要有意保留, 直接清理" | `backend:domain/models`, `backend:repository/hotspot_repo`,  | 数据行删除走 migration 112 (子表先删: content_fingerprints/ai_scores/hotspot_tag |
| [DEV-0179] | 2026-09-12 | T0.5/T0.2 收敛 + bid 采集链删除 + P1 落地 (owner 指令批次) | `backend:api/digests`, `backend:services/collection_service` | - 全量 pytest: **4440 passed / 9 skipped / 0 失败** (bid 删除后; 删除过程发现并修复: ① |
| [DEV-0176] | 2026-09-12 | T0.1 实践域词表 — auto_classifier 二级 8 域打标 (Workbench F | `backend:services/auto_classifier` | 纯规则、零 LLM、零 schema 变更。新增 `PRACTICE_DOMAINS` 8 域常量 (enterprise_security |
| [DEV-0175] | 2026-09-12 | T0.0 剔除工作台标讯功能 (owner 追加裁决 R2' 取代 R2) — /bid-alert | `frontend:routes`, `frontend:sentinel-shell`, `frontend:feed | 分层剔除——①UI 功能面全删 (路由+懒加载+组件+菜单入口+chip+枚举+双语 key); ②数据面用新增的 `exclude_cat |
| [DEV-0174] | 2026-09-12 | 工作台聚焦裁决落账: 双视角方案否决 + 内容相关性门禁立项 (PRD/DEV_PLAN/spec  | `docs:workbench-focus` | 方案内容整体换血——双视角(研究/标讯)的视角轴/双业务流/双画像全部否决, 标讯维持现状 (Feed `bid` 分类档 + `/bid- |
| [DEV-0173] | 2026-09-11 | 架构图重梳 v0.8.0 → v0.8.5 (archify) — 补信源采集侧 + 数字刷新 +  | `docs:architecture-diagram` | 遵守 AGENTS.md 硬约束 (viewBox 宽 ≤~1390 / 列距 ≥40 / 副标签按盒宽预算 / **加节点必先删节点**) |
| [DEV-0172] | 2026-09-11 | 全部分支收敛合入 main + 端口冲突裁决 + 设置页测试竞态修复 | `repo:branches`, `scripts:dev-environment`, `frontend:settin | 全部 `--no-ff` 保留分支拓扑证据; 冲突以后合入的终版策略 (HEAD) 为准, 唯 `dev_environment.sh` 做 |
| [DEV-0171] | 2026-09-10 | 壳窄屏适配 (三层导航不再隐藏) + 心跳条 SSE 刷新断链修复 + 设置页手机布局 | `frontend:sentinel-shell`, `frontend:settings-hub` | ①响应式改"隐藏"为"折叠": ≤820px 紧凑态 (去箭头/副标签、缩 padding、隐藏品牌副标), ≤640px 顶栏 `flex |
| [DEV-0170] | 2026-09-10 | 工具页「返回」统一为智能返回 + 工具页字号/字体复位到 body 口径 | `frontend:hooks`, `frontend:page-layout`, `frontend:routes`, | ①新 hook `useGoBack(fallback='/')`: 读 `window.history.state.idx` (Brows |
| [DEV-0169] | 2026-09-10 | GET /api/skill-registry/v1 全量列表 500 (技能商店页 "Intern | `api:skill-registry-v1`, `frontend:skill-store` | 与 legacy `skill_registry_api._json_schema` 同口径 — 类型对象 → `__name__`, 在  |
| [DEV-0168] | 2026-09-10 | 壳统一: 打散左侧 AppNav → 工具页走 SentinelShell 顶部横向导航, 左侧栏能 | `frontend:page-layout`, `frontend:sentinel-shell`, `frontend | 遵 spec "唯一壳" 与 AGENTS "SentinelShell + 心跳条全站常驻": `PageLayout` 改为 `<Sen |
| [DEV-0167] | 2026-09-10 | 首页 SSE 回调回触 POST /api/refresh 形成"采集→事件→再采集"自激循环 (3 | `frontend:sentinel-home`, `frontend:sentinel-judge`, `fronte | 把"拿新数据"与"触发采集"在 hook 层分离, SSE 路径只允许前者; 事件订阅收口到 `collect_done`; 过期文案改读后 |
| [DEV-0166] | 2026-09-10 | PageLayout 工具页内容区滑入 fixed 侧栏底下 (/settings 双侧栏叠印"乱码 | `frontend:page-layout`, `frontend:settings-hub` | 按 Tailwind 侧栏布局标准做法, "给侧栏让位"和"内容 gutter"拆到两层: 外层 `<div className="sm:p |
| [DEV-0165] | 2026-09-10 | 国际/国内源归属落库 + 国外源代理优先 + 代理子系统死代码清理 | `proxy:prefer-proxy`, `sources:network-zone`, `collectors:fe | 归属显式落库 (`crawler_sources.network_zone`, migration 110, 人工核定) 而非 TLD 猜测 |
| [DEV-0164] | 2026-09-10 | 网络代理内置可选项 (默认开启) + 代理失效自动切回直连 | `proxy:config`, `proxy:session`, `collectors:fetch-chain`, ` | 直连优先架构不变 (国内源永不出海), 代理只做国外源兜底; 默认值内置化 (`mode=builtin` = 127.0.0.1:7897 |
| [DEV-0163] | 2026-09-10 | 信源存活率 + 刷新节奏修正批 (cadence-batch): 5 分钟→30 分钟 + 死源诊断 | `collectors:fetch-chain`, `scheduler:cadence`, `sources:heal | 分流 (死源探活而非抓取) + 诚实分母 (修不好的退役) + 分离度量 (存活 ≠ 有用); 所有生产库写操作备份在前; 退役只 disa |
| [DEV-0161] | 2026-09-08 | v1.0.1 融合方案：以 v0.8 UI/UX 为基线补入 v1.0.0 功能 | `product:v1.0.1`, `ui-ux:sentinel`, `migration:v0.8-to-v1` | 保留 v1.0.0 的九个领域对象、六项能力、数据契约和 B0-B7 可靠性整改；将其映射进 v0.8 的资料 / 判断 / 行动三层。Ca |
| [DEV-0151] | - | v1.0 T15.5 全局 listKnowledge + T16 旧数据迁移 (2026-09-0 | - | - |
| [DEV-0150] | - | v1.0 T15 四入口真实工作台 (2026-09-06) | - | - |
| [DEV-0149] | - | v1.0 T14 SK-01..06 受管能力包 + 旧 20 ID 去向 (2026-09-06) | - | - |
| [DEV-0148] | - | v1.0 T13 SK-04/05/06 知识发布/复用/复查 (2026-09-06) | - | - |
| [DEV-0147] | - | v1.0 T12 SK-03 inspection-materials 行动/运行/产物/验收 (2 | - | - |
| [DEV-0146] | - | v1.0 T11 SK-02 cve-impact-brief 有证据的判断 (2026-09-06 | - | - |
| [DEV-0141] | 2026-09-06 | v1.0 T06+T07 (A 路) + 方案B 测试发量 | - `backend/services/source_pipeline.py` (SourcePipeline / Fe | - T06: FetchRequest frozen dataclass (含 submission_key 复用 T05); Source |
| [DEV-0140] | 2026-09-06 | v1.0 T04 + T05 — 上游 SDK 锁 + 协议探测 (mock) + 证据提交协议 | - `runtime/upstreams.lock.json` + `upstreams.lock.schema.jso | - T04-A: 锁文件 (d347e70 + 6f11c31) + JSON Schema 校验 commit_sha 长度/必填字段;  |
| [DEV-0138] | 2026-09-06 | v1.0 T02 — 备份、恢复与开发副本演练 | `v1.0:T02`, `quality:backup-restore`, `quality:dev-environme | - **T02-A 备份演练**: 默认 --dry-run, 产物入 `backend/backups/_drill/<ts>/` (不入 |
| [DEV-0139] | 2026-09-05 | v1.0 T03 — 领域契约、TS 漂移检查、脱敏样本与四入口原型 | - `docs/v1.0/contracts.md`（领域契约, 新增） | - T03-A: 盘点旧表, 确认 9 域对象全部新建 (crm_*/todos 为空或仅作 T16 迁移源)。 |
| [DEV-0137] | 2026-09-05 | v1.0 T01 — 测试隔离与虚假成功证据修复 (F13) | `v1.0:T01`, `quality:test-isolation` | 四层隔离 — L1 conftest 导入前强制 HOTSPOT_* 数据路径 env → 会话临时根 (tempfile.mkdtemp, |
| [DEV-0136] | 2026-09-05 | v1.0 T00 基线核对 — 只读盘点 + 任务台账 | `v1.0:T00`, `baseline:inventory` | 全程只读 (未跑测试/未出网/未写库与 Wiki/未读密钥内容); 数据库数字走 sqlite `mode=ro + query_only= |
| [DEV-0135] | 2026-09-05 | v1.0 开发迁移任务书与六顶思考帽设计审查 | `product:v1.0`, `migration:workstation`, `quality:design-rev | 区分当前软件 v0.8.2、旧 v0.8.3 方案与新目标 v1.0.0；渐进迁移，以 Case 为中心保留原资产。保留现有三库物理布局、统 |
| [DEV-0134] | 2026-09-05 | 从零设计安全从业者工作台 PRD | `product:workstation-prd` | 以工作事项连接资讯、证据判断、受控执行、验收和后续经验复用；保留 dsh 大脑、pi 执行及 llm-wiki-2.0/SQLite 的技术 |
| [DEV-0133] | 2026-09-05 | v0.8.3 真实架构审查与看板型安全 Agent 重构方案 | `architecture:v0.8.3`, `ingestion:admission`, `agent:dsh-pi` | 延续 DEV-0130 的 SAG 思路与 DEV-0131/DEV-0132 的采集治理方向，重新核对真实实现。按事实/推断/目标分栏；固 |
| [DEV-0132] | 2026-08-01 | 爬虫体系 v2 正式技术方案（第一性原理驱动的批判性重构） | - `docs/crawler-v2-design.md`（原始设计稿） | - 以 5 条第一性原理（FP1-FP5）为不可违背定律，推导所有设计决策 |
| [DEV-0131] | 2026-08-01 | 爬虫体系 v2 设计架构与技术方案 | `docs/crawler-v2-design.md` | 以“真实优先、结构化优先、增量优先、健康自愈”为原则设计爬虫 v2：源注册表 + 解析器注册表 + 源级调度/退避 + 统一抓取层（http |
| [DEV-0130] | 2026-07-26 | PRD v1.7.7: 吸收 SAG 设计强化 LLM-Wiki 2.0 + OKF 架构 | `docs/hotspot_v1.7_PRD.md`, `backend/services/sag_service.py | 全面分析 Zleap-AI/SAG 核心设计思想（Event-Entity 模型、查询时动态超边、增量处理），将其设计原则吸收到 LLM-W |
| [DEV-0077] | 2026-07-22 | v1.7 PRD 完整重写 — Hotspot ↔ Agent 双向环架构 + OKF + LLM- | `docs/hotspot_v1.7_PRD.md` | - 在已有 DEV-0076 基础上，汇总全部讨论决策，完整重写 v1.7 PRD（1427 行） |
| [DEV-0076] | 2026-07-22 | v1.7 完整 PRD 设计方案（增强版） | `docs/hotspot_v1.7_PRD.md` | - 在已有 v1.7 PRD 雏形（848 行）基础上进行增强，新增以下内容： |
| [DEV-0075] | 2026-07-22 | P1 架构优化 — 路由级代码分割 + 统一测试策略 | - `frontend/src/App.tsx` | - **P1-1 路由级代码分割**: 11 个重量级页面组件（CodegardenPage/KnowledgePage/TodosPage |
| [DEV-0074] | 2026-07-22 | UI/UX — 统一科技风样式重构（第二阶段） | - `frontend/src/index.css` | - 组件统一使用 `.cat-pill` / `.search-box` / `.time-toggle` / `.stat-card` / |
