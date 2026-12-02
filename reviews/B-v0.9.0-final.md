# B-v0.9.0-final — v0.9.0 出口条件独立复核

- **复核视角**：无上下文的独立只读 reviewer。只信本人只读命令输出，不采信任何文档自述结论。
- **复核对象**：提交 `6737c53`（docs(v0.9.0 V2): 线上闭环 5 条真实 run + 回执 100% (DEV-0468)）及 DEV_LOG / PRD §4 中 V1~V5 出口条件声明。
- **复核时间**：2026-12-02（本机 Asia/Shanghai）。
- **约束**：仅只读命令（sqlite3 -readonly / python 只读查询 / ls / git show / grep），未修改任何仓库文件（本报告为唯一写入）。
- **数据源**：真库 `backend/hotspot.db`（136,278,016 bytes）。

---

## 逐项结论表

| 项 | 声明 | 结论 |
|----|------|------|
| A1 | 2026-12-02 创建的 5 条 run 全 status=succeeded / outcome=done / executor=pi | **成立** |
| A2 | 5 条 run 各 ≥1 artifact，content_ref 指向 `backend/data/run_artifacts/run_<id>.md` 且文件实存、非空 | **成立** |
| A3 | 5 条 run 各 1 条 receipt（outcome=done / executor=pi） | **成立** |
| A4 | KPI `run_receipt_stats(7)` = auto_run_7d=5 / receipt_rate=1.0 / queued_over_24h=0 | **成立** |
| A5 | 无 queued/claimed 且超 24h 的 run | **成立** |
| A6 | 被引用 5 个 run_id 均存在且满足 A1~A3 | **成立** |
| A7 | 5 条 live run 的 plan 为只读 print（非引擎工具写操作），AGENT_ENGINE_TOOLS 默认仍为 none | **成立**（附说明） |
| B | `intel_items` draft 积压率 <30%，且 DEV-0467 的 50/439=11.39% 与当前库一致 | **成立** |
| C | `scripts/drill_v3.py --json` → ok:true | **成立** |
| D | `RuntimeVisibilityCard.tsx` 及测试存在，6b0143c 为其最近提交 | **成立** |
| E | `desktop/release/Hotspot-0.9.0.dmg` 与解包 .app 实存，desktop/ 与 build_v5_*.sh 存在 | **成立** |
| F | 提交 6737c53 仅含文档类文件 | **成立** |

**总体结论：全部成立（12/12）。** 无「不成立」项；无「无法判定」项。存在 1 处时间推移导致的数值漂移披露（见文末）。

---

## 复现命令与实际输出摘要

### A1 — 2026-12-02 五条 run 状态
```bash
sqlite3 -readonly -header -column backend/hotspot.db \
"SELECT id, status, outcome, executor, substr(created_at,1,19) c FROM v1_runs WHERE substr(created_at,1,10)='2026-12-02' ORDER BY created_at;"
```
输出：5 行，全部 `succeeded / done / pi`，created=`2026-12-02T15:38:58`：
`run_JW6MSCHS6XMQN7WRKE5Z7KBWFK`、`run_64MWKEZ2DGZY52WLW6YPLP7G4F`、`run_IOYR67ULL6VFV6B5BNWN6KKRSN`、`run_LAMDCS27OHU4NTCTPOHICSNS4B`、`run_43PA5MR25ATZUXUS4KT72DCF4J`。

### A2 — artifact 与文件实存
```bash
sqlite3 -readonly "SELECT run_id,id,kind,format,size_bytes,content_ref FROM v1_artifacts WHERE run_id IN (...5 ids...);"
for id in <5 ids>; do f=backend/data/run_artifacts/$id.md; [ -f "$f" ] && echo "$id EXISTS size=$(wc -c <"$f")"; done
```
输出：每条 run 恰好 1 个 artifact，`kind=report / format=md / size_bytes=194`，`content_ref` 均指向 `.../backend/data/run_artifacts/run_<id>.md`；5 个文件全部 `EXISTS size=194`（非空）。示例正文含标题、案例 ID、时间、结论 4 行。

### A3 — receipt
```bash
sqlite3 -readonly "SELECT run_id,id,executor,outcome,artifact_id FROM v1_run_receipts WHERE run_id IN (...5 ids...);"
```
输出：5 行，每条 run 恰 1 条 receipt，`executor=pi / outcome=done`，artifact_id 与 A2 一一对应。

### A4 — KPI 复跑
```bash
.venv/bin/python3 -c "from backend.services.kpi_service import run_receipt_stats; print(run_receipt_stats(7))"
```
实际输出：
`{'window_days': 7, 'auto_run_7d': 5, 'pi_executed_7d': 5, 'runs_7d': 5, 'with_artifact': 5, 'with_receipt': 5, 'receipt_rate': 1.0, 'queued_over_24h': 0}`
与声明完全一致。

### A5 — 超 24h 未终态 run
```bash
sqlite3 -readonly "SELECT id,status,created_at FROM v1_runs WHERE status IN ('queued','claimed') AND created_at < datetime('now','localtime','-24 hours');"
```
输出：空。补充查询「任意 queued/claimed」亦为空。

### A6 — 被引用 5 个 run_id
```bash
sqlite3 -readonly "SELECT id,status,outcome,executor FROM v1_runs WHERE id IN (...5 ids...);"
```
输出：5 行均在表中，全部 `succeeded / done / pi`，满足 A1~A3。

### A7 — plan 内容与 AGENT_ENGINE_TOOLS 默认值
```bash
sqlite3 -readonly "SELECT id, plan_json, execution_plan_json FROM v1_runs WHERE id IN (...5 ids...);"
grep -rn "AGENT_ENGINE_TOOLS" backend/ .env.example
ls -l .env .env.example      # 不看值
```
- `plan_json` 5 条均为 `{}`；`execution_plan_json` 内 `plan.commands` 均为 `["<repo>/.venv/bin/python3","-c","print('V2 闭环验证报告 #N\\n...')"]`，`status=approved`、`source=manual`、`submitted_by/approved_by=owner`、`network=[]`。命令为只读 `print`，不触碰写操作 —— **披露属实**。
- `AGENT_ENGINE_TOOLS` 未出现在 `.env.example`（仅 `AGENT_ENGINE_TOKEN` 注释 + `AGENT_ENGINE_ALLOWED_PATHS`）；代码侧默认值经 `backend/version.py:149/159`、`backend/config/feature_gates.toml:30` 注释、`backend/tests/test_agent_engine*.py` 断言共同确认为 **`none`（fail-closed）**。
- `.env` 存在、权限 `-rw-------`（0600）；按任务要求**未读取其内容**，故运行实例的 AGENT_ENGINE_TOOLS 实际值不直接取证。结论取「代码默认=none 已证实 + 5 条 run 的 plan 为 print 不经引擎工具面」，判定披露**成立**。

### B — V1 draft 积压
```bash
sqlite3 -readonly "SELECT status,count(*) FROM intel_items GROUP BY status;"
```
输出：`archived 292 / confirmed 92 / draft 50 / rejected 5`，总 439；draft 占比 `11.39%`。
与 DEV-0467 记录 `50/439=11.39%` **一致**，`<30%` 成立。drill_v3 披露同为 `50/439 = 11.4%（在 30% 线内）`。

### C — V3 演练
先读代码确认只读：`_connect()` 使用 `sqlite3.connect("file:...?mode=ro", uri=True)`；静态扫描未发现 INSERT/UPDATE/DELETE/commit/write/unlink/rmtree 等写操作。
```bash
.venv/bin/python3 scripts/drill_v3.py --json
```
实际输出 `ok: true`，5 项 checks 全 `ok=true`（conversion 79/1248=6.3301%、weekly_increment 79、traceability 79/79、publish_ledger 76 条 0 不一致、adoption 1 条 0 悬空），`EXIT=0`。

### D — V4 RuntimeVisibilityCard
```bash
ls -l frontend/src/components/settings/RuntimeVisibilityCard.tsx frontend/src/components/settings/RuntimeVisibilityCard.test.tsx
git log --oneline -- frontend/src/components/settings/RuntimeVisibilityCard.tsx
```
输出：`.tsx`（6201 bytes）与 `.test.tsx`（3086 bytes）均存在；git log 该文件仅有 1 条记录 `6b0143c feat(v0.9.0 V4): 静默失败逐条可见 + feedback 死域回收 (DEV-0465)`，即最近（且唯一）提交。

### E — V5 产物
```bash
ls -l desktop/release/
ls -ld desktop/release/mac-arm64/Hotspot.app
ls -l scripts/build_v5_*.sh
ls -la desktop/
```
输出：`desktop/release/Hotspot-0.9.0.dmg` 存在（267,503,912 bytes ≈ 255 MiB，与 DEV-0466「255MB」一致）；`desktop/release/mac-arm64/Hotspot.app` 存在（含 `Contents/Resources/{app.asar,backend,...}`）；`desktop/` 目录（main.js / launcher.py / package.json 等）存在；`scripts/build_v5_backend.sh`、`scripts/build_v5_dmg.sh` 均存在。构建产物未被清理。

### F — 提交类型
```bash
git show --name-only --format="" 6737c53
git show --name-only --format="" 6737c53 | grep -vE "^(AGENTS\.md|DEV_LOG.*\.md|docs/.*)$"
```
输出文件列表：`AGENTS.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/CHANGELOG.md`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/devlog/archive-DEV-0450_DEV-0450.md`。第二条过滤命令无输出 → **全部为文档类**，无代码改动声明属实。

---

## 表行数交叉核对（佐证 DEV-0468 第 5 条）

```bash
sqlite3 -readonly "SELECT 'v1_runs',count(*) FROM v1_runs UNION ALL SELECT 'v1_artifacts',count(*) FROM v1_artifacts UNION ALL SELECT 'v1_run_receipts',count(*) FROM v1_run_receipts;"
```
输出：`v1_runs|9`、`v1_artifacts|8`、`v1_run_receipts|5`。与 DEV-0468 记录「v1_runs 9（succeeded 8 / failed 1）、v1_artifacts 8、v1_run_receipts 5」一致。
（其中历史遗留 run `run_4QMMNC767QOXWEC4TAS3OK5CQL`（2026-11-14）executor 为空、`run_KXA4LCTKHF4ZGGFE6ZVOX7PZBC`（2026-11-15）failed，均为旧数据，不影响 2026-12-02 五条 run。）

---

## 文档与事实不一致 / 需留意之处

1. **V3 转化率时间漂移（非错误，如实记录）**：DEV-0467 与 PRD §4 V3 行记为 `79/1139 = 6.94%`；本次复跑 `drill_v3.py` 为 `79/1248 = 6.3301%`。分母由 1139 增至 1248 系 7 日滚动窗口随时间滑动（近 7 日新增资讯增加）所致，分子 79 不变，结论（≥1%）不受影响。属窗口漂移，非文档失真。
2. **A7 取证边界**：因遵守「不读取 .env 值」的约束，运行实例的 `AGENT_ENGINE_TOOLS` 实际环境值未直接验证；判定依据为「代码默认 none（多方交叉证实）」+「5 条 live run 的 plan 为 print 命令、不经过引擎工具面」。若需绝对确认运行实例值，需 owner 在不泄露 secret 前提下自行核对 `.env`。
3. **A2 路径口径**：`content_ref` 存的是绝对路径（`/Users/duke/Documents/hotspot/backend/data/run_artifacts/run_<id>.md`），与文档所述相对路径 `backend/data/run_artifacts/run_<id>.md` 是同一目标（前缀差异），文件确实存在且 194 bytes 非空，不影响判定。

---

## 复核结论

- 不存在「不成立」项。
- 不存在「无法判定」项。
- 仅有上述 3 条需留意的口径/漂移说明，均不影响各项出口条件的成立性。
- **判定：v0.9.0 V1~V5 出口条件在本复核视角下全部成立。**
