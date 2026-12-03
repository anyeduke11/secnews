# DEV_LOG 归档：DEV-0460 ~ DEV-0460

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-03 12:44 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0460] v0.9.0 立项: 权威 PRD 全面改写（三内核 / V1~V5 分期 / 事实基线复跑 / 九章版物理拆分归档）

- **时间**: 2026-12-02
- **类型**: 单一权威 PRD 重大变更（non-core 文档域）+ 归档拆分 + 门禁；**业务代码零改动**
- **关联模块**: docs:权威PRD · docs:archived · docs:audit · reviews
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（改写） / `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（新，物理拆分产物） / `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md`（新，裁决依据） / `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md`（新，AGENTS.md 要求的对齐留痕） / `reviews/A-2026-12-02-断言复核.md`（新，5/5 成立） / `DEV_LOG.md` / `DEV_LOG_INDEX.md` / `docs/devlog/archive-DEV-0434_DEV-0430.md`（拆分新归档） / `AGENTS.md`（DEV_LOG 计数声明同步）
- **裁决依据**: 2026-12-02 deep-audit 五框架第一性原理复诊（HEAD `a634596` / 分支 `feat/v0.9.0-agent-native`）；owner 已裁决「全部放开前期裁决限制、重构整个系统、一切以安全资讯 AI Agent 开发为方向」。**结论：原 PRD 作为方向叙述成立、作为可执行契约不成立**（事实基线失真 3 个数量级 + 飞轮仅第一环自动闭合 + 双本体未收敛）。
- **改写要点（11 处结构性 Edit）**:
  1. **状态头**: 日期 2026-12-02 / 状态 **v0.9.0 立项** / 真相源改为「每个事实性数字必须随附一条复跑命令」。
  2. **撤销 blanket 免责**: 原「行数未经复证不能当生产事实」删除线作废，§2.2/§2.3/§3.1/§3.6 全部以 `sqlite3 -readonly backend/hotspot.db` 复跑取证。
  3. **§3.1 双本体复诊**: 判定 **未收敛且比 09-14 更严重**（`v1_materials` 6→9,208 / `v1_signals` 5→9,200 / `v1_evidence_receipts` —→18,632 自动写，而主线 `v1_knowledge` 仅 6）；新增**四轴收敛裁决表**（供给 `hotspots` / 工作 `intel_items` / 经验 `v1_knowledge` / 真源 `llm-wiki-2.0/*.md`；三表降为只读投影或停写）+ 硬指标「九对象表每行三列非空，做不到 V3 不得收口」。
  4. **新增 §3.6**: 学习回路四断点（boost 轴错配恒 1.0 / `advice_suppressions` 只写不读 / draft 积压 129·83% / 相关性门实为词面压线 3/3 `match_score=0.5000`）+ **静默失败清单 5 条** + 判定纪律「只写日志不算可见」。
  5. **§4 整章改写**: F0~F5 **作废**（三条理由：研究/执行闭环混序、退出条件建在应降级的 `v1_signals` 本体上、执行器默认只读与全放开裁决冲突）→ **V1~V5** 每行给可数退出条件（V1 `boost_applied>0`+消融致排序变化+draft 积压率<30%；V2 `auto_run_7d≥5`+`run_receipt_rate=100%`+无 queued>24h；V3 转化率≥1%+周增量由 job 产生+溯源率 100%+九对象三列无空）。
  6. **详细任务三表**: F0 任务块 → V2-1~V2-8（B1~B4 落地、`pi_executor_enabled` 语义对齐、migration 146+）/ V3-1~V3-6（intake 挂调度、四轴收敛、死表处置、差值归因）/ V4-1~V4-5；保留「原 F 期来源」列做映射；**已移除任务**说明（F0-1 已有证据不重开、F0-2 非承重）。
  7. **§5.1 P1-0** 改为「已由 V2 取代」+ **Rule 7 冲突显式记录**：「workspace 外写 = 不做」被 B1 推翻，其余三条继续有效。
  8. **§7 风险**: R2 改写 + 新增 R10~R14（boost 恒 1.0 已发生 / gate 开执行体关无人报警 / 双本体稀释 KPI / 全放开与历史安全条款冲突 / DMG 内嵌后端分发面）。
  9. **附录 B 全表重写**为代码规模 + 库内事实两张表，`event_types` 旧记 5 作废改 **11**，附 ±10 行采集漂移提示。
  10. **§6.1 架构数字对齐当前权威口径**: routers 92→**94** / core_routers 71→**73** / services 146→**151** / jobs 52→**53** / Tests 4,7xx→**4,928 passed + 5 skipped**；collectors 19 / gates 10 / MCP 21 / 迁移 142 不变。**§6.2 前端如实标注为 2026-11-19 未复跑快照，禁止作验收基线**。
  11. **物理拆分（P2-2）**: PRD 803 行 → **620 行**，尾部叠加的 v0.8.6 九章版（181 行）移入 `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（`status: archived` frontmatter + `# 已废止` 横幅双满足 AGENTS.md 与本仓归档惯例）→ 「唯一权威 PRD」字面恢复成立；拆分用 `python3` 按 1-indexed 行界切分并 `assert lines[622].startswith("# v0.8.6")` + `assert not out.exists()` 双保护，非手工搬运。
- **验证（强证据优先）**: `grep -n "^# v0.8.6" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → **零命中**（拆分完成）；`grep -n "未经本轮复证"` → 命中 1 处 = 我自己新写的 L15 作废声明中对旧口径的**引述**，非残留免责条款（如实披露，Rule 12）；`sqlite3 -readonly` 逐表复跑行数与附录 B 一致；boost 交集复跑 `set(PRACTICE_DOMAINS)&{4域}` → `set()` 成立。
- **门禁**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）· `python3 scripts/harness_analyze.py --check` errors=0 / warnings=5（waived）· `.venv/bin/ruff check backend/` All checks passed。**纯文档改动未触碰代码，故未重跑 pytest/vitest**（沿用 v0.8.12 B4 终态）。
- **DEV_LOG 三层结构维护**: 本批开工前 `DEV_LOG.md` = 118,957 B / 30 条，贴近 120KB 上限 → 跑 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25`，主文件保留 **25 条 / 102,276 B**，归档 5 条 → 新文件 `docs/devlog/archive-DEV-0434_DEV-0430.md`。
- **待 owner 确认（唯一未决项）**: `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单（提议 `workspace/` + `llm-wiki-2.0/` + `backend/config/*_skills/`；`docs/` 二期；`backend/` 源码树不放）。
- **F5 复核处置（`reviews/B-PRD-2026-12-02.md`，无上下文只读 reviewer）**: 五断言结论 = P1 成立 / P2 成立但范围须收窄 / **P3 不成立** / P4 成立但措辞与结构须修正 / P5 成立但须加限定语。据此回改 PRD 11 处：
  1. **P3 必改（事实错误）**：原「`advice_suppressions` 只写不读、消费点仅 `advice_api.py`」被反证 —— `backend/services/workbench_kpi_service.py:96-98` 有裸 SQL SELECT，`suppressed_ai` 参与 **K1 分子与 K5**，经 `backend/api/workbench_kpi_api.py:30-31` 暴露；另有 `backend/services/advice_service.py:647,649` `revert_suppression` 回转写。措辞统一收窄为「**生成路径只 INSERT 不回读 → 不参与下一轮排序/判定**」，消除与 K1 口径的自相矛盾（L68/L98/L112/L188/§3.6 #2/L417/§7 R10 共 7 处）。
  2. **P2 收窄**：boost 空转**仅限 advice 排序节点**；`get_boost_map()` 另有 feed（`backend/api/hotspots.py:79`）/ digest（`digest_service.py:206-236`）/ pick（`pick_service.py:60-66`）三处 `practice_domain` 键轴正常 → 新增 §3.6 **#1b** 行明示「K3 不可整体判死」，并补 `compliance` ≠ `compliance_regulatory` 键名陷阱。
  3. **P4 措辞**：引擎降级**非「无任何信号」** —— `backend/main.py:143-149` 启动 log、`backend/api/agent_engine_api.py:64-66` status 透出 `last_error/token_configured`、L89-92 手动 start 带 detail；真实缺口 = 前端无 UI 入口。判定纪律同步改为「只写日志与控制面 API 不算可见（须界面可达）」。
  4. **P4 结构**：`pi_executor_enabled`（`execution_runner` 子系统）与 `agent_engine` gate（引擎控制面）**非同一执行体的相反语义**，§3.6 #2 与 R11 改写；并新增 **§3.6 附列 finding** —— `execution_runner` 在 api/services/scheduler 三域实测零生产调用者（仅 tests + `scripts/drill_v089_c5.py`/`c6.py`），属**未接线死代码**，V2 须显式决定接线或绕开（附复跑 grep 命令）。
  5. **P5 限定**：`legacy_promote_due_job`（`backend/scheduler/scheduler.py:592`，经 `scripts/legacy_migrate_v1.py:692` 写 `v1_knowledge`）已注册 → 在 L66/L181 补「实测库内 0 行 legacy 态、该 job 未产生实际写入，结论不变」。
  6. 数字对齐：`advice_suppressions` 30 → **39**、`v1_knowledge` 行数改标「复核复跑数」；§0 状态头与附录 A 复核登记新增 B-PRD 条目（4 成立含收窄 / 1 不成立）。
- **复核后门禁复跑**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）。
- **下一步**: 创建 v0.9.0 Goal 正式启动开发（V1 实现批另开会话，DEV-0461 起号）。
