# B-V3 独立复核（F5）

- **复核对象**：v0.9.0 V3 批次（K1 知识转化率）— `scripts/drill_v3.py`、`backend/scheduler`、`backend/services/knowledge_intake_service.py`、`backend/repository/migrations/147_drop_dead_tables.sql`、`backend/tests/test_knowledge_intake_tick.py`、PRD §1.2/§2.2/§4 V3、DEV_LOG `[DEV-0464]`、`docs/CHANGELOG.md` V3 段
- **复核时间**：2026-12-02（Asia/Shanghai）
- **复核视角**：只看仓库原文与只读 DB 复算，不采信文档结论；对照「转化率口径/周增量来源/溯源/台账/四轴停写/死表/测试门」七项。

## 复核方法（只读命令）

```bash
.venv/bin/python3 scripts/drill_v3.py --json
sqlite3 -readonly backend/hotspot.db "<各类 COUNT / GROUP BY / MAX>"
.venv/bin/python3 - <<'PY'  # 复刻 drill 的 since=UTC-7d 口径 + evidence_refs 解析
PY
ls llm-wiki-2.0/items/knowledge_*.md | wc -l
.venv/bin/python3 -m pytest backend/tests/test_knowledge_intake_tick.py -q
.venv/bin/python3 scripts/generate_meta.py --check
# Grep: v1_signal_bridge / v1_ingest_bridge / v1_signal_intake_tick / intel_item /
#        INSERT INTO v1_signals|v1_subjects / get_taxonomy / taxonomy
```

---

## 逐项结论

### 1. 转化率口径与数值

**结论：成立**

**证据：**
- `scripts/drill_v3.py:58-66` 计算口径为：
  - 分母 `hotspots_7d`：`SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?`，`since = datetime.now(timezone.utc) - timedelta(days=7)`（第 58-61 行）
  - 分子 `new_7d`：`SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ?`（第 62-64 行）
  - `rate_7d = new_7d / hotspots_7d`（第 66 行）
  与 PRD §1.2「近 7 日新增知识 ÷ 近 7 日新增资讯」一致（PRD 未点名时间字段，drill 用 `v1_knowledge.created_at` / `hotspots.ingested_at`，语义上等价于「新增」）。
- 独立复算（复刻 drill 的 UTC-7d isoformat 窗口）：
  ```
  since 2026-11-25T...+00:00  hotspots_7d 1139  knowledge_7d 79  rate 6.9359%
  ingested_at 样例: 2026-12-02T09:22:xx... / 存储为带 T 与 +00:00 的 ISO（与 since 同格式，字符串比较有效）
  ```
- drill 输出：`conversion_rate_7d: 79/1139 = 6.9359%`，与自算一致，≥ 1%。

### 2. 周增量由 job 产生

**结论：无法判定**

**证据（能证明到哪一步）：**
- job 存在：`backend/scheduler/jobs/maintenance.py:190` `async def knowledge_intake_job()`，`asyncio.to_thread(knowledge_intake_service.run_publish_tick, limit=batch)`（第 202-204 行）。
- 已注册：`backend/scheduler/scheduler.py:451-457`
  ```python
  self.scheduler.add_job(jobs.knowledge_intake_job,
      trigger=IntervalTrigger(hours=1, start_date=_now_utc),
      id="knowledge_intake", replace_existing=True)
  ```
- 调用链会 publish：`knowledge_intake_service.py:469` `svc.publish(str(knowledge["id"]), expected_revision=...)`。
- **但不能证明「增量由 job 产生」**：
  - drill 的 `weekly_increment` 判据（`scripts/drill_v3.py:75-84`）只做 `"knowledge_intake" in SCHEDULER.read_text()` + `new_7d > 0`，**既不验证 scheduler 注册，也不验证执行**；即便 job 从未运行，只要 maintenance.py 含该字符串且有任意 7 日行即 PASS。
  - DB 无 provenance 字段；DEV_LOG `[DEV-0464]` 第 35 行自述「运行中后端仍是旧代码（migration 147 未应用、knowledge_intake job 未装载），79 条为离线实跑产出」。故增量来源无法从仓库/DB 证实，只能证到「job 代码存在、已注册、链路可 publish」。

### 3. 溯源率 100%

**结论：成立**

**证据：**
- drill 判据（`scripts/drill_v3.py:86-101`）：取 `v1_knowledge WHERE source_intel_id IS NOT NULL` 全集，要求 `evidence_refs_json` 解析出的 `material_id` 非空且全部存在于 `v1_materials`，`trace_rate == 1.0`。
- 自写只读复算（Python 复刻同一解析逻辑）：
  ```
  drill-scope (all source_intel_id): 79 / 79
  7d knowledge: 79  bad_trace: 0
  7d∩intel: 79   7d total 79   intel total 79
  ```
- **与 drill 等价性说明**：drill 的作用域是「全部 intel 来源知识」（不限 7 日），任务要求的是「近 7 日新增」；因该 79 条 intel 来源知识全部落在近 7 日窗口内，两个集合数值上完全相同（79/79），故结论一致。逻辑上 drill 并非严格按 7 日过滤，但此数据集下不产生差异。

### 4. 发布台账一致

**结论：成立**

**证据：**
- drill 判据（`scripts/drill_v3.py:104-121`）：`status='published'` 行要求 `published_at` 真值、`int(revision or 0) >= 1`、`llm-wiki-2.0/items/knowledge_{id}.md` 存在；任一不满足即计入 broken。注意 drill `SELECT` 了 `wiki_path` 但**未使用**（仅按 `knowledge_{id}.md` 约定名判存在）。
- 自算：
  ```
  published 76  bad 0
  ls llm-wiki-2.0/items/knowledge_*.md | wc -l = 77
  v1_knowledge 状态: draft 3 / published 76 / retracted 1（共 80）
  ```
- 76 published 全部有 md、published_at 非空、revision≥1；md 共 77（含 1 篇 retracted 保留文件），与 76 published + 1 retracted = 77 自洽。台账 0 不一致。

### 5. 四轴收敛（停写）

**结论：不成立**

**证据：**
- 桥/注册删除成立：`v1_signal_bridge` / `v1_ingest_bridge` / `v1_signal_intake_tick` 在 `backend/`（除 tests）**仅出现在注释**——`scheduler/jobs/collect.py:491`、`scheduler/scheduler.py:206`，无生产调用点。
- `v1_materials` 的 `source_kind='intel_item'` 唯一活写成立：全仓仅 `backend/services/knowledge_intake_service.py:101` 出现该字面量（`VALUES (?, 'intel_item', ...)`）；DB `v1_materials` 9,389（`intel_item` 83 + `url` 9,306）。
- **但「v1_signals/v1_subjects 停写转只读存量」不成立**：
  - 代码仍保留非测试写入点：`backend/repository/v1_evidence_repo.py:168/177`（`insert_subject` → `INSERT INTO v1_subjects`）、`:232/241`（`insert_signal` → `INSERT INTO v1_signals`），经 `backend/services/v1_evidence_service.py:200-204` 的 `commit_intent` 分发 `_insert_subject/_insert_signal`（第 310-338 行）可达；这些写方法**未被删除**。
  - 经验事实与「停写」矛盾（只读 DB）：
    ```
    v1_signals_total 9305   (PRD 记 9,276)
    v1_signals_7d    450
    v1_signals_today 67     (substr(created_at,1,10)='2026-12-02')
    v1_signal_max    2026-12-02T09:22:40.229130+00:00
    样例行: sig358d4cc... subj-src-2c6e... mat4b63ec... <p>IT之家 12 月 2 日...
    v1_subjects_7d   1
    ```
  近 7 日写入 450 条、当日 67 条真实业务信号，且总数 9,305 > PRD 记的 9,276（+29），直接证伪「停写/零写入/只读存量」。
- 补充：DEV_LOG 第 35 行自述「运行中后端仍是旧代码」，可解释部分写入来自旧进程；但 PRD §2.2（行 175/295）与 DEV_LOG V3-2（行 19）把「停写」写成**已达成结果**，与 DB 事实不符，属「已知未解项被写成已解决」。

### 6. 死表处置

**结论：成立**

**证据：**
- `backend/repository/migrations/147_drop_dead_tables.sql:28-35` DROP 8 表：`weekly_reports`、`trend_daily_snapshots`、`security_taxonomy`、`compliance_controls`、`compliance_event_map`、`favorites_snapshot`、`proxy_health_log`、`_migration_056_placeholder`。
- 只读 DB 确认这 8 表均不存在（`SELECT name FROM sqlite_master WHERE type='table' AND name IN (...)` 返回空）。
- 路由/仓储已删：`backend/api/` 下 `taxonomy|get_taxonomy` 无匹配；`backend/repository/security_repo.py` 仅 docstring/注释提「taxonomy」，无 `get_taxonomy` 定义。
- `scripts/retention.json` 对上述 8 张死表均无引用（grep 无命中）；其中出现的 `v1_signals`/`v1_subjects` 是活表非死表，不属本项。

### 7. 测试与架构门

**结论：成立**

**证据：**
- `.venv/bin/python3 -m pytest backend/tests/test_knowledge_intake_tick.py -q`：
  ```
  ........                                                                 [100%]
  8 passed, 1 warning in 0.63s
  PYTEST_EXIT=0
  ```
- `.venv/bin/python3 scripts/generate_meta.py --check`：
  ```
  OK: ARCHITECTURE.md matches code ({"jobs": 56, "collectors": 19, "routers": 94, "services": 149, "core_routers": 73})
  OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
  OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
  META_EXIT=0
  ```
  与 DEV_LOG 声称「8 passed / exit 0」一致。
- 两个新用例非空断言：
  - `test_candidate_list_pages_past_sunk_window`（`test_knowledge_intake_tick.py:129-150`）：构造 20 条、前 15 条已沉淀，`limit=2`，断言 `== ["i16","i17"]`。若 `list_intake_candidates` 退化为不翻页（只取首个 `limit*3` 窗口），首窗全沉淀 → 返回 `[]`，用例失败。**能捕获分页回归**。
  - `test_parse_output_repairs_unescaped_quotes_and_newlines`（第 153-163 行）：输入含中英混排直引号与裸换行，断言 `obj["body"]` 保留 `"企业破产 → 资产批量转让"` 且含 `\n`。若 `_repair_loose_json` 修复逻辑移除，`json.loads` 失败 → `_parse_output` 抛错，用例失败。**能捕获直引号修复回归**。

---

## 数字对账（fail loud）

只读 DB 实测 vs PRD/CHANGELOG：

| 指标 | 文档值 | DB 实测 | 判定 |
|---|---|---|---|
| `hotspots` 总数 | 10,387（PRD §2.2/§2.3） | **10,448** | 漂移 +61（PRD 已声明「随采集漂移」，但幅度已超一般抖动，需刷新值） |
| `hotspots` 近 7 日 | —（drill 1139） | **1,139** | 一致 |
| `v1_knowledge` 总数 | 80（由 published 76+md 77 推得） | **80** | 一致 |
| `v1_knowledge` 近 7 日 | 79 | **79** | 一致 |
| `v1_knowledge` 状态 | published 76 | draft 3 / published 76 / retracted 1 | 一致 |
| `intel_items` | 439（draft 260/confirmed 92/archived 82/rejected 5，PRD §2.2 行 297） | **439（260/92/82/5）** | 一致；但 PRD 行 128 仍留「155（draft 129）」旧基线（行 640 已注为立项基线） |
| `v1_materials` | 9,389（intel_item 83 + url 9,306） | **9,389（83 / 9,306）** | 一致 |
| `v1_signals` 总数 | 9,276（PRD 行 175/295，称停写） | **9,305** | **不一致 +29** |
| `v1_signals` 近 7 日写入 | 「停写」=0 | **450**（当日 67，max 2026-12-02T09:22） | **不一致，证伪停写** |
| `v1_subjects` 总数 | 40 | **40** | 一致 |
| `knowledge_*.md` | 77 | **77** | 一致 |

## 汇总

- **成立 5 / 不成立 1 / 无法判定 1**
  - 成立：1（转化率口径与数值）、3（溯源率）、4（发布台账）、6（死表处置）、7（测试与架构门）
  - 不成立：5（四轴停写）
  - 无法判定：2（周增量是否由 job 产生）

- **必须处理的阻断项**
  1. **「v1_signals/v1_subjects 停写」与事实不符**：DB 近 7 日新增 450 条 `v1_signals`（当日 67 条，总数 9,305 > 文档 9,276），且 `backend/repository/v1_evidence_repo.py:168/232` 仍保留 `insert_subject`/`insert_signal` 写方法（经 `v1_evidence_service.commit_intent` 可达）。需二选一并在同 commit 修正文档：①真正停止写入并说明运行态旧进程来源；②修正 PRD §2.2（行 175/295）与 DEV_LOG V3-2（行 19）关于「停写/只读存量/零写入」的表述为「代码桥已删、存量仍在增长」。

- **非阻断但需披露/修正**
  1. `drill_v3.py:75-84` 的 `weekly_increment` 判据只 grep 字符串，不验证 scheduler 注册与执行；「周增量由 job 产生」这一 PRD 退出条件未被该判据真正覆盖（DEV_LOG 已自述线上 job 未装载，属如实披露，但判据强度不足）。
  2. `hotspots` 实测 10,448 对文档 10,387 漂移 +61，建议刷新 PRD §2.2/§2.3 快照值。
  3. PRD 行 128 仍显示 `intel_items 155（draft 129）`旧基线（行 297/640 已是 439/260），存在同文两值，建议合并口径避免误导。
