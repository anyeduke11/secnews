# FR-14 工程债与数据卫生 — 处置口径与实测（v0.11.0 B5）

> 依据：`docs/v0.11.0/V0.11.0_PRD.md` §5 FR-14 验收「未解释立即 pass=0；
> `up→down→up` 回归 0 fail；dead_letters 处置率 100%；失败率 <10%；
> `_now_iso` 本地定义=0」+ v0.10.0 FR-10/D6=a（v1_signals 只读投影）。
> 全部数字为 2026-12-13 实测复跑（FR-13 教训：问题描述快照当日必须复测）。

## ① 立即 pass（S110）：65 → 0

- 口径：`ruff check backend --select S110`，2026-12-13 实测 **65 处**（PRD 快照 63，
  FR-12 新增 1 处 advice_qa_service + 历史漂移）。
- 处置方式：逐条上下文审查后**全部属「带原因标注」**——65 处均为有意 fail-soft
  设计（SSE 推送/审计留痕/ROLLBACK 兜底/缓存写/停机收尾等），无一处是掩盖错误
  的裸吞；「修复」或「降级为日志」会改变行为或给热路径加日志噪音，收益为负。
- 落点：每处 `except` 行加 `# noqa: S110  # <原因>`；`ruff.toml` 将 S110 纳入
  select（删除 ignore 项）——**新增裸吞异常 CI `ruff check backend/ scripts/` 直接红**。
  scripts/ 17 处（演练/chaos/压测脚本）走 per-file-ignores 显式豁免。
- 守卫：`backend/tests/test_fr14_silent_pass.py`（3 用例：S110 清零复跑口径、
  每条 noqa 必须带原因——ruff 本身不强制原因、ruff.toml 配置防回退）。

## ② 迁移 down：151–160 补齐 + up→down→up 回归

- 156 up / 1 down（046）→ 现 **157 up / 12 down（合计 169 文件）**。151–160 各补 `*_down.sql`
  （runner 以 `_down` 后缀排除自动执行，db.py:415 既有规约）；161 = E2E D2
  活库 collection_runs 缺失的**幂等自愈重立**（001/041 已录而表不在，漂移成因
  未证实；健康库重放 no-op，down 带「表已有数据禁盲跑」边界注记，157_down 先例同型）。
  测试口径从 `test_all_ten_down_files_exist` 改为全 151–161 存在性 + roundtrip。
- **手工回滚用法注记（R1 复核 F7）**：down 脚本不经 runner，执行后必须同步
  `DELETE FROM schema_version WHERE version='<up 文件名 stem>';`，否则重启时
  runner 视该迁移已应用、静默跳过重放 → 缺列后炸。10 个 down 文件头已注。
- 原则：schema 变更（151/153/154/158/159/160）真实可逆，断言到列/表/索引级；
  数据变更（152/155/156/157）按 notes 标记尽力回滚——**152 是纯数据删除不可逆**
  （回滚靠 DEV-0500 快照，down 文件如实注明）；156 单独回滚=重演 155 误杀，
  设计为仅摘标记。
- 守卫：`backend/tests/test_fr14_migration_down.py` 4 用例——10 down 存在性、
  空库全链 `up→逆序 down→再 up` schema 快照复原 0 fail、152 数据语义
  （重复 URL 三行→up 留 quality_score 最高→down no-op→再 up 幂等）、
  155/156/157 链标记摘净。SQLite 3.54（DROP COLUMN 需 ≥3.35，已验）。

## ③ kl_dead_letters 处置率：319/319 = 100%

- 快照记录「319 条三月未动 / 未处置 317」**方向反了**：实测 2026-12-13 处置前
  resolved=1 已有 **317 条**（t4 批量，此前重试链处理），未处置仅 **2 条**。
- 2 条按「修复重试 / 标注原因 / 退役」裁决走**标注原因+退役**：
  - id=1（t1，database is locked，2026-08-03）：item `e98cf9d2a6fc` 在
    hotspots/knowledge_items 实测 0 行，重试前提不存在。
  - id=319（t4，UnicodeDecodeError 0x91，attempts=319）：item `664775643243`
    在 v1_knowledge 实测 0 行；源字节损坏恒失败。
- 执行：`scripts/fr14_data_hygiene.py --apply`（幂等，复跑 0 变化）；error_msg
  原文保留、处置原因追加；回执见本文 §③/§⑤ 与 DEV_LOG。

## ④ v1_signals 只读化守卫（D6=a）

- 现状口径：v0.9.0 V3-2 已停 v1 自动写桥（`run_intake_tick` /
  `run_hotspot_signal_bridge` 删除，collect.py:491 docstring 为证）；活库
  v1_signals 9,305 行，最后写入 **2026-12-02**（非零写入的死表语义——
  C05 R01 用户授意取证链 `entity_type='signal'` 仍可写）。
- 守卫：`backend/tests/test_fr14_readonly_guard.py`——写语句白名单仅
  `repository/v1_evidence_repo.py`（evidence commit 链）；scheduler/ 与
  collectors/ **零** v1_signals 写 SQL（「不再新增自动写入」红线）。
- 谁写：evidence commit API（用户授意）；谁读：signal_service / kpi_service /
  case_service（只读聚合）；退役：按 D6=a 保留只读投影，物理清留 v1.0.0 门评估。

## ⑤ ai_scores 孤儿：先快照后清理

- 实测（2026-12-13，PRD 快照 29,455 → 迁移 152 去重已消 3,580）：全表 25,875 行，
  孤儿 25,865（hotspot_id 为 `kl-` 前缀 24-hex，属 kl_pipeline 旧 id 方案遗存，
  在 hotspots / v1_knowledge / knowledge_items 三域 **0 命中**；写入方
  ai_write_back 在 2026-12-02 后已改产 26-ULID id，仅存 10 行有效引用保留）。
- 执行：快照 `backups/fr14_aiscores_orphans_2026-12-13.csv`（3.0 MB / 25,865 行）
  → DELETE → 复跑孤儿=0、全表余 10 行。`scripts/fr14_data_hygiene.py` 幂等。

## ⑥ semantic_filter 失败率：口径拆分 + 结构性治理

- 口径核实：PRD「20.6%（97 次 20 failed）」= **job_runs tick 口径**（实测**近 7 日窗**
  94 ticks / 18 failed = **19.1%**，与快照吻合；当日 0 tick，最后一条 2026-12-12
  23:45——R1 复核 F6 更正原「今日」措辞）。另一 llm_usage_log
  task='semantic_filter' 调用口径 8,871 次失败率 36.7%——属 R1 LLM 供应面，
  治理归 FR-2，不在本项。
- 失败构成（18）：**TimeoutError: job exceeded 1500s ×16** + interrupted ×2。
  根因非 LLM 报错而是串行 50 条 × 慢响应（pi timeout 90s）超全局看门狗——
  纯结构性，可修。
- 修复（info_filter_gate.py + collect.py）：
  1. tick 自预算 `HOTSPOT_SEMANTIC_TICK_BUDGET_SECONDS`（默认 1200s = 看门狗
     减 300s 缓冲）：超预算温和收尾 `skipped_reason='budget_exhausted'`，
     未判别条目不打标 → 下一 tick 重扫（既有自愈设计，24h 窗口零丢失）；
  2. LLM fail-open 计数移入 `fail_open` 键，不再进 `errors`——_runtime
     「errors>0 → failed」契约（P1-3）留给真子失败；R1 供应崩塌期设计内降级
     每 tick 必红会淹没有效信号（可见性由 llm_usage_log D2 契约 + meta_json 保障）;
  3. job 透传 summary → job_runs.meta_json 落账（P2.5 M2 口），failed 率可查询复算。
- 验收：预算修复使 16/18 timeout 类失败结构性消除；R1 供应窗口内的残余失败
  按两层制留 B6 观察窗复核（复跑命令：本文末）。测试：
  test_semantic_filter_gate.py 新增 budget 用例 + fail_open 语义修订，单文件
  13 passed / FR-14 四文件集 23 passed（复核回改含 errors 真失败用例后复跑）。

## ⑦ `_now_iso` 本地定义 = 0

- 口径 = **生产代码**（v0.10.0 :89 债务面为工具函数重复 40→7→0；tests/ 内
  构造时间戳的 fixture 辅助函数不属重复工具函数）。实测 grep
  `def _now_iso` 非 tests 命中 **0**。
- 守卫：test_fr14_readonly_guard.py 第三用例（tests 外出现本地定义即红）。

## 复跑命令

```bash
# ① 立即 pass
ruff check backend --select S110 && ruff check backend/ scripts/
# ②③④⑤⑥⑦ 守卫测试
.venv/bin/python3 -m pytest backend/tests/test_fr14_silent_pass.py \
  backend/tests/test_fr14_migration_down.py backend/tests/test_fr14_readonly_guard.py \
  backend/tests/test_semantic_filter_gate.py -q
# ③⑤ 现状核验（只读）
sqlite3 backend/hotspot.db "SELECT resolved, COUNT(*) FROM kl_dead_letters GROUP BY 1;"
sqlite3 backend/hotspot.db "SELECT COUNT(*) FROM ai_scores a WHERE NOT EXISTS \
  (SELECT 1 FROM hotspots h WHERE h.id=a.hotspot_id) AND NOT EXISTS \
  (SELECT 1 FROM v1_knowledge v WHERE v.id=a.hotspot_id) AND NOT EXISTS \
  (SELECT 1 FROM knowledge_items k WHERE k.id=a.hotspot_id);"
# ⑥ tick 失败率（修复上线后滚动窗口）
sqlite3 backend/hotspot.db "SELECT status, COUNT(*) FROM job_runs \
  WHERE job_id LIKE 'post_ingest_semantic_filter%' AND started_at >= datetime('now','-7 day') GROUP BY 1;"
```
