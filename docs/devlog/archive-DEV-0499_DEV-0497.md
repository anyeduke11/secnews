# DEV_LOG 归档：DEV-0499 ~ DEV-0497

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 16:40 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0499] v0.9.0 R0 止血批收口（A-1/A-3~A-8 + 独立复核）

- **时间**: 2026-12-06
- **类型**: 修复批（后端路由 / CI / 分类器 / 自证闸 / 测试密闭 / 统计口径；新增 1 个测试文件；无 migration、无版本 bump）
- **触发**: owner 指令「直接创建开发目标，然后覆盖所有 v0.9.0_FULLSITE_REMEDIATION_PLAN.md 方案和开发计划内容，完成相关任务开发」；执行面 = 计划 §3 R0（八项不依赖任何裁决）。
- **内容**:
  - **A-1 provider 路由 + 401 熔断**：`ai_hub/service.py` evaluate 按 provider 取 base_url / key（非 ollama 分支不再回落 sensenova 端点，agnese key 不被发往商汤域名）；不支持的 provider → `provider_unsupported` 不出站；401/403 连续 3 次熔断 600s，第 4 次 `auth_circuit_open` 且不触达 provider。新增 `backend/tests/test_ai_hub_provider_routing.py`（7 用例，类级 patch）。
  - **A-3 CI YAML**：`weekly-m2-verify` pip-audit 内嵌脚本缩进修复，`yaml.safe_load` 通过（4 jobs）且内嵌块可 compile / 执行；同批 `harness_analyze.py --check` 从 CI 移入 pre-commit（`.agents/` 被 `.gitignore` 的 `.*/` 忽略，CI 跑必红）——**覆盖度收缩，需 owner 认可**。
  - **A-4 CI 依赖**：`backend/requirements.txt` 补 `mcp>=1.12,<2` 上界；**DEVIATION**：不采纳新 lock、`backend/requirements.lock` 未重生成（mtime 8-19，本批未动）。
  - **A-5 分类器误配**：`backend/services/intel_domain_service.py` 的 `TITLE_RULES` / `SOURCE_FAMILY_RULES` 由 `\b` 改为 ASCII lookaround（`(?<![A-Za-z])…(?![A-Za-z])`）：`http request smuggling` 不再命中 TI、`resource exhaustion` 不再命中 RCE、`social engineering` 不再命中 SOC；CJK 紧邻场景由 lookaround 兜住；`test_intel_domain.py` 新增用例通过。
  - **A-6 自证循环加闸**：`knowledge_intake_service.py` 发布前类目闸 `_source_is_security`（仅 `Category.SECURITY/AI_SECURITY` 可 publish，无锚点/查不到 fail-closed 留 draft），非安全来源计入 `stats["skipped_non_security"]`；自动确认阈值默认 0.6→**0.9**（`scheduler/jobs/maintenance.py` 两处消费 + `scripts/backfill_intel_extraction.py`，env `HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 可覆盖）；新增 6 个类目闸用例。**阈值 0.9 属产品行为变更，待 owner 追认（卡 2 / D4）**；前端人审入口受 NAV4 四菜单纪律约束，本批不新增，留待 UI 批次。
  - **A-7 测试密闭**：`backend/tests/conftest.py` autouse fixture `_disable_pi_transport_in_tests` 在传输层单点 patch `pi_transport.run_pi_print` 抛错（网关是函数内 import、按模块属性调用 → 全消费点生效），堵死 pytest 子进程 spawn pi 出网。
  - **A-8 COLLECT 24h 口径**：`health_query_service.collect_stats_24h` 弃用实际不存在的 `duration_ms` 列（`PRAGMA table_info` 实测），改 `AVG(CASE WHEN finished_at … THEN (julianday(finished_at)-julianday(started_at))*86400000.0 END)` 并 `round()` 取整（julianday 浮点会落 999.99…）；`test_health_query_service` 温库 schema 去 `duration_ms`、改插 `finished_at`。
  - 附带：`test_metric_registry.py` 硬编码时间戳（2026-12-04）改 `datetime.now(timezone.utc)`（跨天后窗内无行导致恒 0）；`scripts/backfill_intel_extraction.py` docstring「默认 0.6」→ 0.9（复核发现漂移）。
- **验证**: 全量 `.venv/bin/python3 -m pytest backend/tests/` → **4931 passed / 5 skipped / 0 failed**（438.67s，5 为环境性 skip）；ruff 触碰文件 All checks passed；`yaml.safe_load(ci.yml)` exit 0；A-7 `test_t1_trigger` 连续 20 次各 `16 passed`、`sys.addaudithook` 计 `subprocess.Popen = 0`；A-8 只读 SQL 同口径复算 24h `n=380 / avg≈1168.7ms`（面板 1169ms）与 service 一致。独立只读复核 [`reviews/B-R0-REMEDIATION-2026-12-06.md`](reviews/B-R0-REMEDIATION-2026-12-06.md)：七项逐条 **成立**，总判定 **R0 可收口**；3 项非阻塞项（ci.yml harness 迁移需 owner 认可 / backfill docstring 已修 / A-7 运行期 ai_hub 直连 socket **尝试**仍在、被既有 T01 钩子拦截降级，pi 子进程出网为 0）。
- **风险/挂账**: ① **A-2 轮换 `AGNES_API_KEY` 未完成（owner 侧）**，修复后 24h 观测报告（gate_detect 失败率 <20%）待轮换后补；② A-6 阈值 0.9「待 owner 追认」，追认后按计划 §5 回写权威 PRD 并留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md`（本批不提前改写 PRD，避免未决变更入 PRD）；③ A-4 lock 未重生成 DEVIATION + CI lint 门降为 pre-commit（`--no-verify` 可绕过）；④ R1~R3 仍被 §5 九项裁决（D1~D9）与 4 项前置取证阻塞，本会话不推进。
- **关联文件**: `backend/services/ai_hub/service.py` · `backend/services/intel_domain_service.py` · `backend/services/knowledge_intake_service.py` · `backend/services/health_query_service.py` · `backend/scheduler/jobs/maintenance.py` · `backend/tests/conftest.py` · `backend/tests/test_ai_hub_provider_routing.py`(新) · `backend/tests/test_intel_domain.py` · `backend/tests/test_knowledge_intake_tick.py` · `backend/tests/test_advice_auto_tick.py` · `backend/tests/test_intel_extraction_job.py` · `backend/tests/test_health_query_service.py` · `backend/tests/test_metric_registry.py` · `backend/requirements.txt` · `.github/workflows/ci.yml` · `.pre-commit-config.yaml` · `scripts/backfill_intel_extraction.py` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`(R0 状态) · `reviews/B-R0-REMEDIATION-2026-12-06.md` · `DEV_LOG.md`
## [DEV-0498] 全站审计第一性复核 + 正式改造方案与开发计划落盘

- **时间**: 2026-12-05
- **类型**: 文档批（计划落盘；无代码改动、无 migration、权威 PRD 未动）
- **触发**: owner 在 DEV-0497 审计交付后指令「补进相关文档，输出正式的改造方案和开发计划」。
- **内容**: ① 对审计四件材料（主报告/走查日志/F5 复核/DEV-0497）完成第一性复核——42 项问题归并为信任/回路/验证三层地基破裂；识别审计内部张力（根因诊断=表面积膨胀，但 B/C 批次几乎全在做加法）；复算确认 DEV-0497 拆分声明（25 条/89,181 B/归档实存），**新发现一处口径差**：`DEV_LOG_INDEX.md` 按 `^| [DEV-` 行匹配 362 ≠ 声明 342，疑为条目数 vs 行数口径，待索引脚本口径固化。② 新建执行面唯一入口 [`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`](docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md)：R0~R3 四阶段映射审计批次 A~D（29 项全沿用原编号）、三条横切硬约束 **CR-1 端点净增≤0 / CR-2 深读出口保留 / CR-3 路由只降不升（36→≤30）**、依赖图（唯一硬阻塞=卡 1，最高杠杆=新增裁决项 D2「K2 判定标准」）、9 项待 owner 裁决清单（卡 1~8 + D2）、4 项前置取证、每批统一门禁（五道旧门 + 三道新门 + F5）、风险回滚表。③ 计划将审计 PRD-4 的 7.3（执行 DAG）/7.4（SLA）移出执行面，随卡 6 暂缓（多人协作机制与单人系统不符）。④ 审计主报告 §7 引言补收口约束段、文末加计划指针（审计原文不再改写）。
- **验证**: 纯文档批；审计事实引用均有原报告行号与 F5 复核支撑；DEV_LOG 拆分声明实数复算如上。权威 PRD 未动——按纪律待 §5 九项裁决拍板后同批回写并留痕 `PRD_ALIGNMENT_AUDIT_2026-12-XX.md`。
- **风险/挂账**: ① 本计划为草案状态，R0 八项不依赖裁决可先行，R1+ 以裁决为门；② 索引 362 vs 342 口径差待查 `split_devlog.py` 生成逻辑（低优先）；③ K2 裁决（D2）若选「暂缓」，PRD-4 与卡 6/7 连带动作已在计划 §5 预写。
- **关联文件**: `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`(新) · `docs/audit/FULLSITE_AUDIT_2026-12-05.md`(§7 约束段+文末指针) · `DEV_LOG.md`(本条)
## [DEV-0497] 全站功能走查与代码审计（走查 36 页 + 六视角独立审查 + 门禁实测）

- **时间**: 2026-12-05
- **类型**: 审计批（docs-only；无代码改动；无 migration）
- **触发**: owner 指令「针对全站进行逐个功能模拟用户访问和点击，同时对整站代码进行梳理和理解，分析其中的优缺点，要言之有理，并提供好的设计和开发方向，输出md格式审计方案和修复建议（含修复和接下来各功能的需求PRD方案）」。
- **内容**: ① 隔离实例（后端 8766 / 前端 8898 代理、数据 = 生产库只读备份副本、调度器与启动追抓关闭、引擎 allowlist/会话目录指向隔离目录）逐页模拟用户走查 **36 页全走** + 16 条重定向 + 20 余次交互 + 560px 档响应式，全程 API 非 2xx = 0、0 白屏；② 六个互不沟通的独立只读审查（安全 / 数据 / 前端 / 后端 / 测试与 CI / 信息架构，原文在本机 `dev_data/audit_20261205/evidence/`，gitignore 未入仓）；③ 交付
  [`docs/audit/FULLSITE_AUDIT_2026-12-05.md`](docs/audit/FULLSITE_AUDIT_2026-12-05.md)（约 600 行：结论先行 / 逐页走查表 / 优点 17 条 / 问题清单 P0×4·P1×14·P2·P3 / 根因与设计方向 / 修复批次 A–D / PRD 提案 ×6 / 决策卡 ×8 / 附录）+
  [`docs/audit/FULLSITE_AUDIT_2026-12-05_WALKTHROUGH.md`](docs/audit/FULLSITE_AUDIT_2026-12-05_WALKTHROUGH.md)（逐页原始日志，含 F-21~F-23 取证与自查更正）。**本文为审计与提案，未经 owner 拍板不构成需求变更**；52 张走查截图与六份审查原文保留在 `dev_data/audit_20261205/`。
- **关键发现（证据均在报告内）**: P0×4 —— ① 默认 provider 切到 Agnes 后，质量门/评估请求把 Agnes 密钥发往商汤端点（`ai_hub/service.py` 非 ollama 分支写死 sensenova 端点/模型；近 7 天 `gate_detect` 3,497 次 / 失败 3,490，401×1,838；`POST /api/llm/evaluate` 空结果报 `ok:true`；**修复后须轮换 `AGNES_API_KEY`**）；② CI 工作流 YAML 自 2026-08-30（`32895a4c`）损坏：`ScannerError line 241`，80 次运行 = 3 成功 / 77 失败，最后成功 08-19；③ 分类器正则无词边界（`TTP` 命中 URL 的 `http`，threat_intel 65% 假标签）+ 置信度 ≥0.6 自动确认并自动发布（`intel_items` 499 全 agent、已发布知识 102 条全来自情报）；④ 无鉴权控制面可驱动带 bash/写能力的引擎 + 272 个处理器可被跨域简单请求直达（含 `dry_run=false` 清理接口）。另：单测经 `pi` 真实出网调模型 —— `test_t1_trigger::test_score_fallback_when_ai_scores_empty` 间歇失败根因（临时库 `llm_usage_log` 实测 `pi|score|ok=1|3525ms`），T01 出网守卫只挂钩本进程 socket、管不到子进程。
- **验证（实测数字）**: 门禁基线 tsc exit 0 / vitest 809 passed / vite build exit 0 / ruff 0 违规 / `generate_meta --check` OK（56/19/92/147/72，7/7 文档）/ harness errors 0 / **全量 pytest 1 failed(间歇) / 4,466 passed / 5 skipped**；生产零写入证明 = 走查前后指纹比对（`hotspot.db` sha256 `ae440b34…` 与 warm `1b736d5b…` 一致、mtime 一致，目录差额均为审计开始前已存在的 `.DS_Store`/`.gitkeep`）；隔离实例用后已停（8766/8898/引擎子进程 3211 均退出），~410MB 数据副本已删。
- **风险/挂账**: ① 修复批次 A–D 与 PRD-1~6、决策卡 1–8 均为提案，待 owner 拍板后才并入权威 PRD / R0–R3 修复线；② F5 独立复核已完成：[`reviews/B-FULLSITE-AUDIT-2026-12-05.md`](reviews/B-FULLSITE-AUDIT-2026-12-05.md) 判定**成立**（9 项必查中 8 项命令/行号/数字精确复现，P1-11 以失败态复现出网机制；报告按复核意见修正 3 处：TTP 计次口径移除改用复核口径 665/6,624 行、659 条口径注记含 F5 近似 629 条、`service.py:420`→`:421`）；③ 11-23~11-28 六天零入库原因等 12 项未证实清单见报告附录 C。
- **关联文件**: `docs/audit/FULLSITE_AUDIT_2026-12-05.md` · `docs/audit/FULLSITE_AUDIT_2026-12-05_WALKTHROUGH.md` · `reviews/B-FULLSITE-AUDIT-2026-12-05.md` · `DEV_LOG.md`(本条) · `DEV_LOG_INDEX.md`
