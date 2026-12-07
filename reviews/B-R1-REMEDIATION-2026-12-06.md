# B-R1 独立复核 — v0.9.0 R1 可信批（批次 B-1~B-7）收口

- **复核日期**: 2026-12-06（复核时点 15:10 CST / 07:10 UTC）
- **复核人**: 无上下文只读 reviewer（F5 门禁）
- **执行依据（原文）**: `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §3 R1 / §6.1；`docs/audit/FULLSITE_AUDIT_2026-12-05.md` §7 批次 B 原表
- **被复核声明**: `DEV_LOG.md` `[DEV-0500]`（第 7–24 行）、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md`
- **复核方式**: 只凭仓库文件原文 + 自身复算（git / AST / 只读 SQLite / pytest / ruff / tsc / vitest / vite）。除本文件外未创建、修改、删除任何文件。
- **结论口径**: 仅 `成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`

> 复核顺序纪律：第 1–5、7 项先做独立验证，第 6 项才读 `[DEV-0500]` 与偏差留痕做声明比对，避免先入为主。

---

## 1. 范围与方法

工作树状态：本批全部改动**均未提交**（`git status --porcelain` 计 140+ 项，含 `M` / `D` / `??`）；HEAD 为改动前基线，因此 `git show HEAD:<path>` 即「修复前」原文，可直接对比。

复算工具箱：

| 目的 | 手段 |
|---|---|
| 改动面 | `git status --porcelain`、`git diff --stat`、`git diff -U0 <file>` |
| 数据验收 | `.venv/bin/python3` + `sqlite3.connect("file:...?mode=ro", uri=True)`（main / warm / 两份 `.bak-B3-20261206` 各开只读连接，零写入） |
| 端点计数 | `ast.walk` 取装饰器 `Attribute.attr ∈ {get,post,put,delete,patch(,api_route,route,websocket)}`，worktree 与 `git ls-tree HEAD` 逐 blob 对比；另用正则交叉验证口径 |
| 门禁 | 子集 pytest、全量 pytest、`generate_meta.py --check`、`generate_agent_docs.py --check`、`ruff check`、`tsc --noEmit`、`vitest run`、`vite build` |

---

## 2. 逐项结论

### 2.1 B-1 统计口径注册表扩展 — 交付物 **成立**；出口 **无法判定**

- `backend/config/metric_registry.py` 的 `METRICS` 实测 **11 条目**（正则 `^\s{4}"([a-z0-9_]+)":`），满足原表「注册表条目 ≥11」（恰在下限）。
- 守卫测试 `backend/tests/test_metric_registry.py` 实存并随子集通过（见 2.5）。
- 出口「首页/侧栏/工作台同一时刻数值一致（差异 = 0）」需运行期三处同刻读数对比；本复核为只读静态 + DB 复算，未启动服务 → **无法判定**。缺口：需一次带后端实例的三面板同刻截图/JSON 对比。

### 2.2 B-2 失败落账 — 代码改动 **成立**；两项出口 **无法判定 / 部分不成立**

复算到的实存改动：

- `backend/scheduler/jobs/_runtime.py`：新增 `asyncio.TimeoutError` → `job_runs.status=failed`；`result.get("errors")` 非零 → `error_msg = f"{errors} sub-errors"`（此前 `ok=True` 恒绿）。
- `backend/scheduler/scheduler.py:681-682`：`from backend.observability_records import reconcile_interrupted_job_runs` + 启动调用 → 「启动对账残留 running」**成立**。
- `backend/main.py` 日志已为 `{}` 占位风格（L147 `log.info("agent engine autostart: running={} last_error={}", ...)`）。

出口复算：

1. **「job_runs.failed 能反映注入的故障」**——需要故障注入实验，只读复核无法在不写库的前提下触发 → **无法判定**。缺口：注入一次 job 异常后查 `job_runs.status`。
2. **「账本 tokens_estimated 占比 <20%」**——**不成立（以现库数据衡量）**：

```
$ .venv/bin/python3 -c "... SELECT COUNT(*), SUM(tokens_estimated) FROM llm_usage_log ..."
total= 26489  est= 26489 (100.0%)
max occurred_at: 2026-12-05T02:38:12.423898+00:00
since 2026-12-06: total=0 est=None
```
   生产账本最后一条记录停在 12-05（早于本批），**没有任何修复后新数据**可证伪/证实 20% 口径。判定：出口指标本身 **无法判定**（缺口 = 无修复后真实用量记录）；若按现库存量衡量则为 100%，须待后端重启并跑过 gate/采集后复测。
3. **「62 处日志占位符改 {}」**——**部分成立**：本批 diff 中删除含 `%s` 风格日志的行 46 条、新增 `{}` 风格 48 条；但仓内（排除 `backend/tests/`）**仍余 75 处** `%`-风格日志调用：

```
$ grep -rnE "log(ger)?\.(info|warning|error|exception|debug)\([^)]*%[sdf]" backend --include="*.py" | grep -v "/tests/" | wc -l
      75
```
   即「清零」未达成；`[DEV-0500]` 未声称全清（列于 B-2 动作），故不计为虚假声明，计为**未完成项**。

### 2.3 B-3 保留策略 / URL 去重 / 存量合并 — **成立**（数字全部复现）

只读 SQL 实测（main = `backend/hotspot.db`，warm = `backend/hotspot-warm.db`，均 `?mode=ro`）：

| 验收项 | 计划/声明 | 我的实测 | 判定 |
|---|---|---|---|
| hotspots 总行数 | 11,386 → 10,511（删 875） | 现 **10,511**；快照 `bak-B3-20261206` **11,386**；差额 **875** | 成立 |
| 同 URL 重复组 | 821 → 0 | 现 **0**；快照 **821** | 成立 |
| main `quality_check_logs_archive` | 155,313 | **155,313** | 成立 |
| 超窗口行 | 155,313 → 0（<1 万） | warm `quality_check_logs` 总 98,017；按 `days=21` cutoff 现 **811** 行超窗，且**全部**落在 `2026-11-15T01:49:49 ~ 07:07:50Z` 带内 | 成立（审计口径 <1 万）；字面「0」见下注 |
| 快照文件 | 两份存在 | `backend/hotspot.db.bak-B3-20261206`(142,938,112B)、`backend/hotspot-warm.db.bak-B3-20261206`(132,050,944B)，mtime 12-06 09:44 | 成立 |
| favorites 孤儿 | 0 | **0** | 成立 |
| hotspot_tags 孤儿 | 0 | **0** | 成立 |
| `ai_scores` 既存孤儿（登记不清理） | 29,455 | main **29,455** | 成立（与留痕一致） |

**超窗口「0」的时间性说明（非缺陷，但须在台账写明）**：`archive_quality_logs` 用 `checked_at < now(UTC) - days` 滑窗。快照 mtime 09:44 CST = 01:44 UTC，当时 cutoff = `2026-11-15T01:44Z`，而现存最小 `checked_at` = `01:49:49Z` → 运行时刻超窗确为 **0**。至本复核 07:10 UTC，cutoff 前滚 5h26m，把 01:49–07:07 之间的 **811 行**纳入「超窗」：

```
$ .venv/bin/python3 - <<'PY'   # days=21 / 21.3 / 22 三档
days=21   cutoff=2026-11-15T07:10:36 over=811
days=21.3 cutoff=2026-11-14T23:58:36 over=0
days=22   cutoff=2026-11-14T07:10:36 over=0
band of over-window rows: ('2026-11-15T01:49:49+00:00', '2026-11-15T07:07:50+00:00', 811)
PY
```
→ 审计原表出口是「超窗口行 **<1 万**」，811 远优于该线，**成立**；`[DEV-0500]` / 留痕写的「实测 0」是**运行时刻真、复核时刻已漂移**的自然滑窗结果，建议在台账注明「0 @ 2026-12-06T01:44Z（归档时刻）」以免后续复算者误判为造假。

另注：main 库**不存在** `quality_check_logs` 表（仅 `quality_check_logs_archive`），warm 库**不存在** `ai_scores` 表——与留痕 §2 偏差表 #3「表已迁 warm / 151 在 main 补建归档表」一致。

### 2.4 B-4 安全第一轮 — 已落子项 **成立**；未落子项 **登记在案（DEVIATION）**

- 复算到：`backend/main.py` 新增 `_SECURITY_CSP` + `@app.middleware("http") security_headers_middleware`（`X-Frame-Options=DENY`、`Content-Security-Policy` 仅对 html）；`backend/services/alert_channels.py` 新增 `_mask_url` / `mask_config` / `mask_channels`（L367/375/395）；守卫测试 `backend/tests/test_alert_channels.py::test_channels_response_masks_credentials` 断言 `api_key=="***"`、`url.endswith("/***")`、`headers.Authorization=="***"`（L364-366）→ 「告警 API 响应中 token 命中 = 0」有可执行断言支撑，**成立**。
- `backend/tests/test_security_headers.py`（1,005B，新增）随子集通过。
- 「默认 token + TrustedHostMiddleware + Origin/Sec-Fetch-Site 校验 + 引擎降权」**未落**：`grep -i TrustedHost backend/main.py` 无命中；卡 1 / D1 未拍板，已在 `PRD_ALIGNMENT_AUDIT_2026-12-06.md` §2 偏差表 #2 显式登记 → 不属静默漂移，判定为**合规的部分交付**。
- 「越界读写用例 ≥12 个全拒」属 R0/B-1 安全线出口，本批未新增该清单 → 本批范围外，不计入 R1 判定。

### 2.5 B-5 用户话术清理 — 交付物 **成立**；出口「命中 = 0」**不成立**

`frontend/src/hooks/useDevMode.ts`、`frontend/src/primitives/DevOnly.tsx` 实存（`git status` 为 `??` 新文件）；`DeepReaderPage.tsx:161` 已把 `/api/annotations` 包进 `<DevOnly>`。但按原表出口「常规模式正则扫描 `/api/`、ULID、SK-、kl: 命中 = 0」复算，仍有 **4 个未门控源文件**在常规渲染路径直接展示端点路径：

```
$ grep -rlE "(>[^<]*)(/api/[a-z_]+|ULID|SK-[A-Za-z0-9]|kl:[a-z_]+)" \
      frontend/src/components frontend/src/pages | grep -v "\.test\." | while read f; do
      grep -q "DevOnly\|useDevMode" "$f" || echo "UNGATED $f"; done
UNGATED frontend/src/components/settings/CollectionScheduleInfo.tsx
UNGATED frontend/src/components/quality/QualityDashboardPage.tsx
UNGATED frontend/src/components/sentinel/graph/GraphSide.tsx
UNGATED frontend/src/components/sentinel/graph/GraphCanvas.tsx
（命中总数 12，其中含 1 处 .mimosa hook-state 缓存伪文件）
```
样本：`QualityDashboardPage.tsx:104` `<span className="ed-note">/api/quality/summary</span>`、`CollectionScheduleInfo.tsx:25` `... (来自 /api/health)`、`GraphSide.tsx:86/116`。→ **B-5 出口不成立**；`[DEV-0500]` 亦未宣称 B-5 出口达标（仅列动作），属**未完成项而非虚假声明**。

### 2.6 B-6 signals 下线 — **成立**

- `frontend/src/components/v1/panels/SignalPanel.tsx`、`SignalPanelCompact.tsx` 及其测试在 `git status` 中为 `D`（已删），磁盘无残留。
- 全仓前端检索 `v1/signals` / `SignalPanel` / `signalsToday`：命中仅为注释与 `SentinelHomePage.test.tsx` 中「不再请求 /api/v1/signals」的反向守卫断言 → 「前端零调用」**成立**。
- 冷启动四项真检查（`ExecOverviewPanel` 改动）为前端运行期表现，静态只能确认依赖已摘除；红绿可见性 **无法判定**（需实例走查）。

### 2.7 B-7 文档与指令收口 — **成立**

```
$ .venv/bin/python3 scripts/generate_agent_docs.py --check
OK: AGENTS.md 与 CLAUDE.md 共享规则块一致
exit=0
```
- `AGENTS.md` / `CLAUDE.md` 各含 2 个 `SHARED-RULES` 标记（master 块 + 生成块同源）；`docs/AGENTS_HISTORY.md` 实存；`scripts/generate_agent_docs.py` 为新增并已挂进 CI（`.github/workflows/ci.yml` 新增 step `Agent docs single-source check`）。
- `scripts/generate_meta.py` 以 `ARCHITECTURE.md:7` 为槽位文档并纳入 `--check` → 「门禁覆盖架构数字」**成立**。

### 2.8 三条横切约束各一条证据

| 约束 | 证据（我的独立复算） | 判定 |
|---|---|---|
| **CR-1 端点净增 ≤ 0** | AST 统计（排除 tests/migrations）：HEAD http 装饰器 **434** → worktree **434**，逐文件 delta 全 0；含 tests 的正则口径亦为 467 → 467 | **成立** |
| **CR-2 深读出口保留** | `backend/api/deep_read.py` 路由装饰器 HEAD **3** → worktree **3**（该文件 diff 仅为 B-2 日志占位符）；`frontend/src/routes/index.tsx:141,163` 仍保留 `deep-read/:id` 与 `/deep/:type/:id` | **成立** |
| **CR-3 路由只降不升** | `frontend/src/routes/index.tsx` 路由数 HEAD **52** → worktree **52**；`ROUTE_REGISTRY.md` 表行 41 → 41；`git status` 显示 `routes/index.tsx` 本批未改（仅 `ROUTE_REGISTRY.md` 为 `M`）→ 未上升 | **成立（持平）** |

CR-3 附注：计划 §7 承诺的「路由静态守卫测试」若指**数量上限断言**，仓库内未找到——`nav4_shell.test.tsx` 只有 NAV4 四入口结构锁（L81-91）与重复 path 锁（L114），且该文件本批未修改（`git log -1` 落在 DEV-0482~0487 批）。数值门 → **不成立（缺失守卫工件）**。

---

## 3. 门禁复跑记录

| 门 | 命令 | 实测 | 判定 |
|---|---|---|---|
| 后端子集 | `.venv/bin/python3 -m pytest backend/tests/ -k "hotspot_url_dedup or collect_validator or api_layer_guard or metric_registry or security_headers" -q --tb=short` | **36 passed, 0 failed**（4927 deselected；合计采集 4963） | 成立 |
| 后端全量 | `.venv/bin/python3 -m pytest backend/tests/ -q --tb=line` | **4958 passed / 5 skipped / 0 failed** in 607.32s | 成立（与声明逐项一致） |
| 架构数字 | `.venv/bin/python3 scripts/generate_meta.py --check` | OK：**92 routers · 56 jobs · 19 collectors · 148 services**，7/7 文档一致 | 成立 |
| 指令同源 | `.venv/bin/python3 scripts/generate_agent_docs.py --check` | OK，exit 0 | 成立 |
| **ruff** | `.venv/bin/python3 -m ruff check backend/` | **exit=1，Found 1 error**（见下） | **不成立** |
| tsc | `cd frontend && npx tsc --noEmit` | exit 0 | 成立 |
| vitest | `cd frontend && npx vitest run` | **114 files / 805 passed**，exit 0 | 成立（与声明 805 一致） |
| vite build | `cd frontend && npx vite build --logLevel error` | exit 0 | 成立 |

**ruff 复现命令与实际输出**（直接反驳 `[DEV-0500]` 验证段的「`ruff` 触碰文件全过」）：

```
$ git status --porcelain | awk '{print $NF}' | grep '\.py$' | wc -l
51
$ .venv/bin/python3 -m ruff check $(<51 个触碰文件列表>)
backend/services/alert_channels.py:382:25: C420 Unnecessary dict comprehension for a static value
382 |                 out[k] = {hk: "***" for hk in v}
    +                 out[k] = dict.fromkeys(v, "***")
Found 1 error.
$ .venv/bin/python3 -m ruff check backend/ ; echo exit=$?
Found 1 error.
exit=1
```
该文件正是本批 B-4 新增掩码逻辑所在（`mask_config` 内），属**本批自引入**的 lint 违规，非既有债。

---

## 4. 写入层不变量（第 3 项验证点）

| 声明 | 实测 | 判定 |
|---|---|---|
| `item_builder.py` id 三分支 | L134-156：`if raw.get("id")` → 原样保留可读 id；`elif url:` → `item_id_from_url(url)`（内层再对 `item_id_from_url` 自身异常兜底 `sha256(url)[:12]`）；`else:` → `f"{self.name}_{source['name']}_{i}"` 枚举兜底 | **成立** |
| URL 规范化哈希 | `data_cleaning.py:53 url_fingerprint` 剥协议/www/尾斜杠/query/fragment；`:63 item_id_from_url` → `item_url_hash_<sha256[:12]>` | **成立** |
| `upsert_many` 按 url 复用旧 id | `hotspot_repo.py:204-268`：批内按 url 归并（保留 fetched_at 最新）→ 对归并行 `SELECT id,url FROM hotspots WHERE url IN (...)` 预查 → `if existing and existing["id"] != item_id: item_id = existing["id"]` → `ON CONFLICT(id) DO UPDATE` | **成立** |
| migration 151 | 存在；`CREATE TABLE IF NOT EXISTS main.quality_check_logs_archive`，列集与 062 一致（log_id/item_id/source/gate_name/gate_order/passed/score/details/checked_at + 3 索引） | **成立** |
| migration 152 未引用 `favorites_snapshot` | SQL 体（剔除 `--` 注释行）检索：无命中，仅第 70 行注释提及该表已于 147 退役；`147*.sql` 含 `DROP TABLE ... favorites_snapshot`，main 库 `sqlite_master` 实测该表计数 **0** | **成立** |
| migration 152 未建 url 硬唯一索引 | SQL 体无 `UNIQUE`；main 库 `PRAGMA`/`sqlite_master` 中 `hotspots` 索引仅 `hotspots_rank` / `idx_hotspots_published_at` / `idx_hotspots_category` / `sqlite_autoindex_hotspots_1`(PK) → **无 url 唯一索引** | **成立** |
| DEVIATION 已登记 | `PRD_ALIGNMENT_AUDIT_2026-12-06.md` §2 偏差表 #1 记录理由（50+ 测试 fixture 故意同 URL 多行 / 历史非哈希 id 重采撞约束）与「硬索引列 R2+ 可选」 | **成立** |

---

## 5. 守卫测试抽查（`test_hotspot_url_dedup.py`，5 用例）

逐例判定：全部为**真实不变量断言**，无占位、无恒真。

- `test_archive_table_exists_in_main` — 查 `main.sqlite_master` 断言归档表存在，migration 151 未生效即失败。
- `test_upsert_dedups_same_url` — 先插 `hn:legacy_42`，再用 `item_id_from_url(url)` 同 URL 重采，断言 `_url_count == 1` **且** `title == "V2"`（latest-wins 未被去重吞掉）。
- `test_upsert_merge_keeps_legacy_id_and_refs` — favorites 指向 `legacy-ID`，重采后断言存活行 `id == "legacy-ID"` 且 favorite JOIN 命中 1（正是「复用旧 id 保关联」的核心不变量；若删掉 pre-lookup 立即失败）。
- `test_item_id_is_canonical_url_hash` — `https://Example.com/news/1/` 与 `http://www.Example.com/news/1?utm=x` 同 id，且断言 `"_" not in a and ":" not in a`（旧格式 `collector_source_hash` 必含 `_`/`:`，故该断言可失败）。
- `test_migration_152_dedup_sql` — 真读 SQL 文件并 `executescript` 跑迁移本体，断言存活行为最高质量 `best`(90)、`low` 的 tag 被清、`best` 的 tag 保留（同时覆盖「保质量」与「清子表孤儿」两条）。

**判定：成立**。唯一可挑剔处：5 例覆盖 `favorites`/`hotspot_tags`，未对 `ai_scores`、`content_fingerprints` 的清理做断言（152 对四张子表统一 `NOT IN (SELECT id FROM keepers)`，逻辑同构，风险低）。

---

## 6. 声明 / 事实一致性（`[DEV-0500]` + 偏差留痕 vs 实测）

| # | 声明原文 | 我的实测 | 判定 |
|---|---|---|---|
| 1 | 全量 pytest **4958 passed / 5 skipped / 0 failed** | 4958 / 5 / 0（607.32s） | **成立** |
| 2 | 五道门：tsc exit 0 / vitest 805 passed / vite build exit 0 / `generate_meta --check` OK（56·19·92·148） | 四项逐项复现 | **成立** |
| 3 | 「**`ruff` 触碰文件全过**」 | 51 个触碰文件跑 ruff → `Found 1 error`（exit 1） | **不成立** |
| 4 | CR-1 端点净增 = 0，「**AST 统计** route decorators：`git show HEAD` 467 vs worktree 467」 | delta 0 复现；但 467 只能是**正则扫全 backend（含 `backend/tests/` 夹具路由）**的结果；我的 AST 口径为 434（排除 tests）/ 计划 §CR-1 基线 433 | **结论成立、口径标注不成立**（自称 AST 与实得 467 不自洽；467 混入测试夹具路由，与计划 433 基线不同源） |
| 5 | B-3 三项验收数字：超窗 155,313→0、重复组 821→0、11,386→10,511（删 875） | 快照基线 11,386 / 821，现 10,511 / 0 / 归档 155,313，全部复现；「超窗 0」仅在归档时刻成立，复核时刻滑窗为 811（仍 <1 万） | **成立（附时间戳限定）** |
| 6 | 「migration 152 … 先清 `hotspot_tags`/`ai_scores`/`content_fingerprints`/`favorites`/**`favorites_snapshot`** 落选引用」 | 152 SQL 体只清前四张表；`favorites_snapshot` 仅出现在注释，且该表已被 147 DROP、main 库中不存在 | **不成立（DEV_LOG 事实错误）** |
| 7 | `hotspot_tags` 孤儿 0、2 条孤儿收藏归零 | 孤儿实测 favorites 0 / hotspot_tags 0 | **成立**（「2 条」为过程量，快照/现值差已含在删 875 行内，无法单独复算该 2 条，但不影响终态 0） |
| 8 | `ai_scores` 29,455 既存孤儿（非本批引入，登记不清理） | main 库实测 **29,455** | **成立** |
| 9 | 「`hotspots.url` 硬唯一索引未建」DEVIATION + Rule 7 不静默 | 索引实测不存在 + 留痕 §2 #1 已登记 | **成立** |
| 10 | api_layer_guard 豁免 296 → 280 收缩（守卫清单只许收缩） | `git diff backend/tests/test_api_layer_guard.py` L67-70 实测 296→280；`observability_llm_health.py`（1,622B）新增承接两端点，端点路径/结构不变 | **成立** |

---

## 7. 总体结论

**R1 批次（B-1~B-7）主体交付成立，但不可原样收口**：必须在收口前修正 2 处「声明与事实不符」，并承认 3 项出口未达成。

- **成立（11 项）**：B-3 数据卫生全部数字、写入层三分支、`upsert_many` url 复用、migration 151/152 内容与两条红线（不引用已 DROP 表、不建硬唯一索引）、DEVIATION 登记、CR-1 净增 0、CR-2 深读出口、CR-3 路由未上升、B-6 signals 零调用、B-7 双门（`generate_meta`/`generate_agent_docs` `--check`）、守卫测试真实断言、全量 pytest 与 4 道前端/架构门。
- **不成立（3 项）**：
  1. **`ruff` 门为红**——`backend/services/alert_channels.py:382` C420，本批 B-4 自引入，直接反驳「触碰文件全过」。
  2. **DEV-0500 称 152 清 `favorites_snapshot`**——SQL 体无此操作，该表已不存在，属登记文本事实错误。
  3. **B-5 出口「常规模式 /api/ 命中 = 0」**——4 个未门控源文件仍有 12 处（含 1 处伪文件）命中。
- **无法判定（4 项）**：B-1 面板同刻一致性（无实例）、B-2 出口①`job_runs.failed` 故障注入（需写库）、B-2 出口②`tokens_estimated <20%`（无修复后真实记录：现库 26,489/26,489 = 100%，最后记录 12-05）、B-6 冷启动四项红绿可见性（需走查）。

---

## 8. 缺口与建议（按优先级）

1. **修 ruff 后再收口**（阻断项）：`backend/services/alert_channels.py:382` 改 `dict.fromkeys(v, "***")`，并把 `[DEV-0500]` 验证段的「ruff 触碰文件全过」修正为实际结果。要么由 owner 授权本次改写，要么登记为 R1 未闭合项——**不可静默**。
2. **更正 DEV-0500 第 15 行**：把「先清 … `favorites_snapshot` 落选引用」改为「清 `hotspot_tags` / `ai_scores` / `content_fingerprints` / `favorites`；`favorites_snapshot` 已于 147 DROP，本迁移不涉及」。
3. **补 CR-3 数值守卫**：在 `frontend/src/routes/__tests__/`（或 `ROUTE_REGISTRY.md` 解析测试）加「路由数 ≤ 当前基线且只许下降」的守卫用例，兑现计划 §7 承诺的新门；现仅有结构锁与重复 path 锁。
4. **CR-1 口径统一**：把端点计数固化为脚本（建议入 `scripts/`），明确「生产路由」= 排除 `backend/tests/` 的 AST 口径（我实测 434，计划基线 433），并在台账同时记录含 tests 的 467 作参考，避免下一批继续用不可比数字自称「净增 0」。
5. **B-3 台账加时间戳**：「超窗口行 0」改写为「0 @ 2026-12-06T01:44Z（归档时刻）；12-06 15:10Z 复算 811，<1 万线内」，并说明滑窗使该指标天然随时间回涨。
6. **B-2 出口补测窗口**：后端重启并跑过一轮 gate/采集后复算 `SUM(tokens_estimated)/COUNT(*)`，才能给出 <20% 的成立/不成立；同时做一次 job 异常注入验 `job_runs.status='failed'`（二者都需要写入，须由实现侧在受控环境执行，本复核未做）。
7. **B-5 收尾**：把 `CollectionScheduleInfo.tsx:25`、`QualityDashboardPage.tsx:104/130`、`GraphSide.tsx:86/116`、`GraphCanvas.tsx` 的端点串包进 `<DevOnly>` 或改为业务话术；另注意 `frontend/src/components/sentinel/.mimosa/hook-state/…` 这类缓存伪文件不应被扫进统计（建议纳入忽略）。
8. **清理陈旧注释（文档漂移）**：`backend/repository/hotspot_repo.py:260` 写「直接 INSERT 会撞上 hotspots.url 唯一索引 (migration 152)」，但 152 有意不建该索引（留痕 §2 #1）；在无唯一索引的现状下，pre-lookup 的真实目的是「不新增重复行」而非「避开约束冲突」。注释应改述，否则后续维护者会误以为索引存在。
9. **本批全部改动仍未提交**（140+ 项 working-tree 变更、两份 `.bak-B3-20261206` 快照靠 `.gitignore` 兜住）。R1 收口须与 migration 151/152、DEV_LOG、留痕同 commit 落库，否则「先快照后清理」的可回滚性只存在于本机。

---

# 修复轮复核（Round 2 · 2026-12-06 15:40 CST）

- **复核对象**: 实现侧对上节「不成立（3 项）」的修复 + 「建议 3/5/8」的落地，声明见修复指令单 7 项。
- **方式**: 同上节——只凭仓库文件原文 + 自身复算（ruff / grep / git diff / tsc / vitest / pytest 子集）。除本节外未改动任何文件，原章节未改写。
- **结论口径**: 成立 / 不成立（附复现命令 + 实际输出）/ 无法判定（附缺口）。

## R2.1 逐修复项判定

| # | 修复声明 | 我的独立复算 | 判定 |
|---|---|---|---|
| 1 | ruff C420：`alert_channels.py:382` 改 `dict.fromkeys(v, "***")` | L382 实测 `out[k] = dict.fromkeys(v, "***")`（与原推导式键序/值语义等价）；`.venv/bin/ruff check backend/services/alert_channels.py backend/api/observability_router.py` → **All checks passed, exit 0**；扩展复算全部触碰 `.py`（git status × 存在性过滤 → xargs ruff）→ **All checks passed** | **成立**（原不成立①闭合；台账 L24① 已留痕「dict 推导式改 fromkeys」） |
| 2 | DEV-0500 L15 不实句更正 | `grep -n favorites_snapshot DEV_LOG.md` L15：「先清 `hotspot_tags`/`ai_scores`/`content_fingerprints`/`favorites` 落选引用（**不涉 147 已 DROP 的 `favorites_snapshot`**）」——与 152 SQL 体、147 DROP、main 库表不存在三重事实一致 | **成立**（原不成立②闭合） |
| 3 | B-5 出口：4 文件 /api/ 渲染文案收口 | 复跑原 UNGATED 扫描管道（§2.5 同式）：**真实源文件零命中**，唯一「UNGATED」为 `frontend/src/components/sentinel/.mimosa/hook-state/…​.source` 伪文件（`git check-ignore -v` 命中 `.gitignore:50 .*/`，非交付代码）。原始命中 8 处逐条核：DeepReaderPage:161 / QualityDashboardPage:105,131 / GraphSide:154 / KnowledgeLibraryPage:143 / KnowledgeHubPage:73 / EventsReviewBlocks:21 **全在 `<DevOnly>` 包裹内**；GraphSide:6-7 类命中为 import/文件头注释。`git diff HEAD GraphSide.tsx` 实证 L86/116 两处文案改写（去端点）+ L154 徽章包 DevOnly；GraphCanvas 空态改「知识图谱接口暂无数据」无端点；CollectionScheduleInfo L25 改「（来自系统健康检查）」。**口径注**：审计 L334「常规模式正则扫描命中 = 0」按 L200「修复方向 = 开发者模式开关」只能取「dev 关渲染输出」解释——静态源码口径与 DevOnly 机制天然互斥（门控字符串必然在源码中），该解释已由 R2.5 渲染守卫机械化，符合原则 12「守卫测试优先」 | **成立**（原不成立③闭合） |
| 4 | CR-3 静态路由守卫 ≤57 | `nav4_shell.test.tsx` 尾部新增 `describe("v0.9.0 R1 收口: CR-3 路由数量守卫")`，`ROUTES_TSX.match(/<Route/g)` 断言 `≤57`；`ROUTES_TSX` 常量 L19 确认读 `src/routes/index.tsx`。复算：worktree `grep -c '<Route'` = **57**，`git show HEAD:` 同式 = **57**，`git status` 该文件无改动 → **同口径未上升**；57 = 55 个 `<Route ` + 1 个 `<Routes` 元素，口径自洽且测试注释已声明基线来源与下调规则。随 vitest 全绿 | **成立**（原 §2.8 附注「缺失守卫工件」闭合；建议 3 兑现） |
| 5 | B-5 渲染守卫 ×3 | `QualityDashboardPage.test.tsx` L52-57 新增「dev 关渲染文案无 /api/」；`SentinelGraphPage.test.tsx` L331-346 新增同式 describe；新建 colocated `frontend/src/components/settings/CollectionScheduleInfo.test.tsx`（2 用例：有数据态断言「来自系统健康检查」+ 无 `/api/`；失败态断言 data-testid 占位 + 无 `/api/`），文件头注释写明意图与验收挂钩（符合 Rule 9）。`SettingsDashboard.test.tsx` grep `CollectionSchedule` **exit 1** → 误挂已迁回。三文件均随 vitest 810 全绿 | **成立** |
| 6 | hotspot_repo 注释纠偏 | L257-263 实测：「…会新建同 URL 重复行, 摧毁 152 存量去重结果 **(url 硬唯一索引有意未建, 见 152 头注 DEVIATION)**。这里按 url 预查已有行的 id…」——不再虚构唯一索引，与留痕 §2 #1 一致 | **成立**（建议 8 兑现） |
| 7 | DEV-0500「复核后修复」段 | L24 实存八项处置：⑦ 超窗口「0→811 回涨」时间戳口径限定（建议 5）；⑧ 4 无法判定项逐条挂账（B-1 同刻 / B-2 故障注入 / B-2 tokens_estimated 100% 现库值 / B-6 红绿），与我 §7 清单逐项对应；①②③④⑤⑥ 与 R2.1 表 #1-6 实测相符 | **成立** |

## R2.2 门禁复跑记录（修复轮）

| 门 | 命令 | 声明值 | 我的实测 | 判定 |
|---|---|---|---|---|
| tsc | `cd frontend && npx tsc --noEmit` | exit 0 | **exit 0** | 复现 |
| vitest | `cd frontend && npx vitest run` | 810 passed / 115 files | **810 passed / 115 files**（19.40s） | 复现（上轮 805/114 → +5 用例 = 守卫 ×3 文件净增，账目相符） |
| ruff（全触碰文件） | `git status --porcelain × grep '\.py$' × xargs ruff check` | 全过 | **All checks passed, exit 0** | 复现（上轮 exit 1 已闭合） |
| 后端子集 | `pytest backend/tests/ -k "alert_channels or mask or upsert or item_builder" -q` | 52 passed | **52 passed, 4911 deselected**（合计 4963，与上轮全量名单一致） | 复现 |
| 后端全量 | — | 未复跑（任务授权抽验） | 本轮后端改动 = alert_channels 一行等价重构 + 注释；上轮全量 4958/5/0 基线未被本批其余改动触碰 | 接受抽验口径 |

## R2.3 总结论

**3 项「不成立」全部闭合，修复轮复核结论：成立——R1 批（B-1~B-7）可收口。**

- 4 项「无法判定」未在本轮转成立（需运行实例/写库注入），但已按建议 6 逐条挂账 DEV-0500 L24⑧，属后续取证批义务，不阻断 R1 收口。
- **收口前置（流程项，非缺陷）**：working-tree 仍有 **125 项未提交**（`git status --porcelain | wc -l`），须按原 §8.9 与 migration 151/152、DEV_LOG、留痕同 commit 落库后才算物理收口。
- 建议 4（CR-1 端点计数固化为脚本、口径统一 433/434/467）本轮未落地，留 R2；不影响上述判定。
