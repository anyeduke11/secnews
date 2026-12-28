# hotspot v0.11.0 开发进展与实现情况检查（2026-12-28，只读）

> **来源**：owner 2026-12-28 指令「检查开发进展和实现情况，进行消融实验完成所有接口测试」。
> **角色**：开发进展与实现情况检查 worker（只读为主，只新增本文件）。
> **快照时点**：2026-12-28T05:22:48Z（13:22 +0800），活库 `backend/hotspot.db` 全程 `mode=ro`；命令输出为当日实测。
> **取数锚点声明**：本报告全部取数锚点为 `bd4fa03b`（2026-12-28T05:22:48Z）。**复核期间（2026-12-28 14:38–14:40 +0800）另一进程把 hotpot-p1-fix / hotpot-p2-fix 合入 main，HEAD 由 `bd4fa03b` 变为 `98ca5ea5`（`a8fe562a`、`a9d9c977`、`a7702611` + merge `553cbd10`、`98ca5ea5`）。** 凡涉及「非 HEAD」「`v0.11.0..HEAD`=2」「`auto:superseded` 不在 main」的语句已被合入推翻，按 `98ca5ea5` 现状理解（实测：`v0.11.0..HEAD` = **7**、`git grep auto:superseded HEAD` 命中 7 个文件）。
> **未改业务代码 / 未改既有文档 / 未 commit / 未写活库 / 未重启进程。**
> **口径纪律**：SQLite 时间比较一律 `strftime('%Y-%m-%dT%H:%M:%SZ', ...)`；推测一律标「推测」；查不出根因写「无法判定」。

---

## 1. 结论摘要（≤12 行）

1. **交付链已从 12-27 的「不成立」大幅推进**：`origin/main == HEAD`（0/0）、HEAD 有 CI success（run 52211819259，5 job success + 1 个 schedule-only skipped）、`v0.11.0` tag 已打、`APP_VERSION=0.11.0`、三门禁 `--check` 全 OK。
2. 但 FR-1 按 PRD 原文**仍不成立**（2 条字面项：`git status --porcelain` 有 **12 个 untracked** 并行产物；原文「`v0.11.0` 未打」已不满足），且 `v0.11.0` tag 指向 `2e560076`（卡 A），比 `aa88e931`（版本 bump）早 1 个 commit —— tag 内 `APP_VERSION` 仍是 `0.8.12`。
3. 活后端 `/api/health` 返回 `version=0.8.12`：进程 12-27 23:51:26 +0800 启动，早于 07:50 的版本 bump（**运行中代码 ≠ HEAD 代码**）。
4. **卡 A 已打破供给断裂**：`intel_extraction` 自重启后 13 轮（12 ok / 1 failed）`created` 合计 **28**、`confirmed` 合计 **2**、10 轮有产出；`intel_items` 582（archived 435 / confirmed 112 / draft 30 / rejected 5）。
5. **供给链卡在 advice 生成环**：`advice_auto_tick` 27 轮（05:22:48Z 截点）`attempted=2`、`generated=0`、`suppressed=6`（2 条新 `advice_suppressions` 384/385，`judged_by=ai`，4 画像均判无关）。
6. **工具回合 503 已消失**：`api_events` 自 12-27T15:40Z 后 **34 条**全 200、0 条 503；卡 A 修复生效。
7. **新异常**：01:46Z 出现 3 条 `/api/agent-engine/v1/chat/completions` 超长 200（2578s / 3588s / 1399s），同时 00:47Z `intel_extraction` 一轮 failed（TimeoutError 1500s）、01:03Z `collect_all` 一轮 failed（1500s）。现象可证实，成因**非定论**（疑为事件循环阻塞，待 profile，见 §4.1）。
8. **critical 未 ack 5 条**（1224 error_rate 重启前窗口 + 4 条 p95 延迟，最新 05:01:28Z）；`auto:superseded` 506 行全部 `acked_at=02:52:17Z`（来自并行分支 `anyeduke11/hotpot-p2-fix` 的一次性活库扫；**复核时已合入 main，见头部锚点声明**）。
9. **观察窗 Day 3 / 14**（12-28，按 +0800 自然日）：循环日 2/10、K1 0.27%、adoption 1/3、critical 新增未 ack 17（Day-3 快照口径）。
10. **文档漂移**：`docs/v0.11.0/PROGRESS.md` 顶部最新门禁仍 5,455（实 5,464）；`ASSESSMENT_2026-12-27.md` 的「领先 18 commit / 无 CI / 无 tag / 0.8.12」今日全过时，未改。
11. FR 翻转：无「不成立→成立」翻转；FR-1 字面仍不成立；FR-9 机制面成立但观察项由 503 换为 p95；其余沿用 12-27。
12. 剩余阻塞：advice generated=0（卡点已从供给端移到相关性判定）、v0.11.0 tag 内容早于版本 bump、观察窗未满、FR-17/FR-18 owner 项。

---

## 2. 交付 / 发布基线

### 2.1 Git 与版本（取数时刻 2026-12-28T04:55Z / 05:22Z）

| 项 | 实测 | 命令 |
|---|---|---|
| HEAD | `bd4fa03b59bc16bffe55e88a67f1101d0a65669f`（12-28 10:45 +0800）（复核时已合入 main，见头部锚点声明：HEAD 变 `98ca5ea5`） | `git rev-parse HEAD` |
| origin/main 关系 | `0 0`（==，无 ahead / behind） | `git rev-list --left-right --count origin/main...HEAD` |
| 工作树 | **12 个 untracked**（全部为并行 worker 的 `docs/audit/*2026-12-28*`、`docs/v0.11.0/ablation_results_2026-12-28/`、`docs/v0.11.0/ABLATION_2026-12-28.md`、`docs/v0.11.0/API_TESTS_2026-12-28.md`、`docs/v0.11.0/PROGRESS_CHECK_2026-12-28.md`），其余 clean | `git status --porcelain`（取数 06:56Z） |
| tag `v0.11.0` | `2e5600769a67c47c4c9b1e78e1a69e9f0a804c9d`（= 卡 A 提交，12-27 23:45 +0800） | `git rev-parse v0.11.0^{commit}` |
| tag 与 HEAD 差 | **2 commit**（`aa88e931` bump version、`bd4fa03b` 观察窗 Day-3）（复核时已合入 main，见头部锚点声明） | `git rev-list --count v0.11.0..HEAD` |
| tag 内 `APP_VERSION` | `0.8.12`（`git show v0.11.0:backend/version.py` → `APP_VERSION = "0.8.12"`） | `git show v0.11.0:backend/version.py \| grep ^APP_VERSION` |
| `backend/version.py` | `APP_VERSION = "0.11.0"` | 文件实测 |
| `frontend/package.json` | `"version": "0.11.0"` | 文件实测 |
| `AGENTS.md` 头部 | `v0.11.0` | 文件实测 |
| 活后端 `/api/health` | `version=0.8.12`，`uptime_s=48682.97`，`hotspots_count=15382` | `curl -sS http://127.0.0.1:8000/api/health` |

> **关键点**：`v0.11.0` tag 指向卡 A 提交 `2e560076`，其 `backend/version.py` 仍是 `0.8.12`；版本 bump 在 `aa88e931`（12-28 07:50 +0800）—— **tag 早于版本置位**。运行中进程 23:51:26 +0800 启动（`ps -o lstart= -p 59964` = `Sun Dec 27 23:51:26 2026`），也早于 bump，故 `/api/health` 仍报 `0.8.12`。

### 2.2 CI（取数时刻 2026-12-28T04:55Z）

| run | 提交 | 结论 | 时长 | 起 |
|---|---|---|---|---|
| 52211819259 | `bd4fa03b`（HEAD） | success | 15m0s | 2026-12-28T02:45:29Z |
| 52190728575 | `aa88e931` | success | 14m58s | 2026-12-27T23:51:13Z |
| 52133574945 | `2e560076` | success | 25m51s | 2026-12-27T15:55:22Z |
| 52120509986 | `842bf6c0` | success | 20m35s | 2026-12-27T14:09:23Z |
| 52079435220 | schedule | success | 19m54s | 2026-12-27T08:09:41Z |

`gh run view 52211819259 --json jobs`：`backend` / `backend-core-only` / `frontend` / `agent-engine` / `e2e-smoke` = success；`weekly-m2-verify` = **skipped**（`.github/workflows/ci.yml:285` 仅 `schedule` / `workflow_dispatch` 触发）。→ **HEAD 已有 CI success**；「CI 6 job 绿」字面上为 5 success + 1 skipped。

### 2.3 三门禁 `--check`（取数时刻 2026-12-28T04:55Z）

```
python scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 58, "collectors": 19, "routers": 85, "services": 158,
    "core_routers": 79, "migrations": 169, "mcp_tools": 21})
python scripts/generate_agent_docs.py --check
OK: AGENTS.md 与 CLAUDE.md 共享规则块一致
python scripts/check_prose_numbers.py --check
OK: README/PROJECT prose 数字与代码一致
```

### 2.4 FR-1 原文验收逐条对照（PRD §5，原文引用）

> **验收**：`origin/main==HEAD`；`git status --porcelain` 空；`v0.9.0`+`v0.10.0` tag 存在且 `v0.11.0` 未打；CI 6 job success；四版本号一致守卫通过；基线文件存在且含三页数字。

| # | 原文判据 | 现状 | 三态 |
|---|---|---|---|
| 1 | `origin/main==HEAD` | `0 0` | 成立 |
| 2 | `git status --porcelain` 空 | **12 个 untracked**（并行 worker 产物；非本 worker 产生） | **不成立**（字面） |
| 3 | `v0.9.0`+`v0.10.0` tag 存在 | 存在 | 成立 |
| 4 | 且 `v0.11.0` 未打 | 已打（`2e560076`） | **不成立**（字面） |
| 5 | CI 6 job success | 5 success + 1 skipped（schedule-only） | 部分成立 |
| 6 | 四版本号一致守卫通过 | `version.py` / `package.json` / `AGENTS.md` 均 `0.11.0`；`generate_agent_docs --check` OK | 成立（注：`desktop/package.json` 为 `0.9.0`，守卫明确不校验，见 `backend/tests/test_version_consistency.py:13-16`） |
| 7 | 基线文件存在且含三页数字 | `reviews/v0.11.0-observation/p95-baseline-2026-12-13.md` 存在（`/`、`/work`、`/knowledge` 三页） | 成立 |

**FR-1 三态 = 不成立**（原文 7 条中 2 条字面不成立 + 1 条部分）。较 12-27 的「HEAD 领先 18 commit、无 CI run」有实质推进，但按 PRD 原文判据仍差 2 条；且 tag 内容早于版本置位（见 §2.1）。

### 2.5 O8 原文判据对照（PRD §2）

> **O8** 交付链与债：origin/main==HEAD；工作树 clean；v0.9.0+v0.10.0 tag；CI 6 job 绿；未解释立即 pass=0；迁移 down 回归 0 fail

| 判据 | 现状 | 三态 |
|---|---|---|
| origin/main==HEAD | 0/0 | 成立 |
| 工作树 clean | 12 untracked | 不成立（字面） |
| v0.9.0+v0.10.0 tag | 存在（另有 v0.11.0） | 成立 |
| CI 6 job 绿 | 5 success + 1 skipped | 部分成立 |
| 未解释立即 pass=0 | 本轮未验证 | 无法判定 |
| 迁移 down 回归 0 fail | 本轮未验证 | 无法判定 |

**O8 = fail**（阻断层；距 pass 仍差「工作树字面 clean + 6 job 中 1 skipped + 2 项未验证」）。12-27 判 fail 的两项（origin≠HEAD、无 CI run）今日已解除。

---

## 3. 卡 A 生效后运行事实

### 3.1 进程与重启时间（取数时刻 2026-12-28T04:55Z）

| 进程 | 启动时间（`ps -o lstart=`） | 换算 UTC |
|---|---|---|
| 后端 pid 59964 | `Sun Dec 27 23:51:26 2026`（+0800） | 2026-12-27T15:51:26Z |
| 引擎 pid 59994 | `Sun Dec 27 23:51:28 2026`（+0800） | 2026-12-27T15:51:28Z |

卡 A 提交 `2e560076` 时间 12-27 23:45:17 +0800 → 重启在提交后 **6 分钟**。

### 3.2 `job_runs` — `intel_extraction` 自重启后逐轮

SQL：
```sql
select id,status,strftime('%Y-%m-%dT%H:%M:%SZ',started_at),duration_ms,
       substr(coalesce(meta_json,''),1,300), substr(coalesce(error,''),1,200)
from job_runs
where job_type='intel_extraction' and started_at >= '2026-12-27T15:51:00'
order by started_at;
```

| id | started_at (UTC) | status | duration_ms | meta / error |
|---|---|---|---|---|
| 542344 | 12-27T16:37:30 | ok | 52014 | `{"candidates":7,"created":7,"confirmed":0,"outcome":"extracted"}` |
| 542756 | 12-27T17:37:30 | ok | 4 | `candidates:0, created:0, outcome:no_candidates` |
| 543170 | 12-27T18:37:30 | ok | 7178 | `candidates:1, created:1` |
| 543585 | 12-27T19:37:30 | ok | 6186 | `candidates:1, created:1` |
| 544000 | 12-27T20:37:30 | ok | 15433 | `candidates:3, created:3` |
| 544412 | 12-27T21:37:30 | ok | 6 | `candidates:0` |
| 544831 | 12-27T22:37:30 | ok | 9194 | `candidates:2, created:2` |
| 545242 | 12-27T23:37:30 | ok | 14219 | `candidates:2, created:2` |
| **545646** | **12-28T00:47:09** | **failed** | **2185386** | `TimeoutError: job exceeded 1500s` |
| 545732 | 12-28T01:40:22 | ok | 394516 | `candidates:1, created:1` |
| 546100 | 12-28T02:37:30 | ok | 15556 | `candidates:2, created:2` |
| 546512 | 12-28T03:37:30 | ok | 26684 | `candidates:5, created:5, confirmed:2` |
| 546930 | 12-28T04:37:30 | ok | 28618 | `candidates:4, created:4, confirmed:0` |

**汇总（自 15:51Z 重启后，取数 05:21Z）**：轮数 **13**（12 ok / 1 failed）；`created` 合计 **28**；`confirmed` 合计 **2**；`candidates` 合计 **28**；`created>0` 轮次 **10**；failed 轮 1（545646，00:47:09Z，`TimeoutError: job exceeded 1500s`）。

### 3.3 `intel_items` 状态计数（取数 04:55Z）

| status | 计数 | 对比 12-27 快照（561） |
|---|---|---|
| archived | 435 | 同 |
| confirmed | 112 | 110 → 112（+2） |
| draft | 30 | 11 → 30（+19） |
| rejected | 5 | 同 |
| **合计** | **582** | 561 → 582（+21） |

近 24h 新增（`created_at >= strftime('%Y-%m-%dT%H:%M:%SZ','now','-24 hours')`）：**confirmed 2 / draft 27**。

最近 10 条新 draft 的 `confidence`（`order by created_at desc limit 10`）：
`0.78`(04:37:59) / `0.25`(04:37:53) / `0.15`(04:37:45) / `0.55`(04:37:39) / `0.78`(03:37:57) / `0.35`(03:37:48) / `0.80`(03:37:42) / `0.55`(02:37:46) / `0.20`(02:37:41) / `0.82`(01:46:56)。

### 3.4 `job_runs` — `advice_auto_tick` 自重启后逐轮（关键轮）

SQL 同 3.2，`job_type='advice_auto_tick'`，**并限定 `started_at <= '2026-12-28T05:22:48'`**。**27 轮**全 `ok`；除下列 4 轮外全部 `candidates:0, attempted:0, generated:0, pool:0, suppressed:0`：

| id | started_at (UTC) | meta |
|---|---|---|
| 546593 | 12-28T03:51:28 | `{"candidates":2,"attempted":2,"generated":0,"trial_generated":0,"fail_count":0,"pool":2,"suppressed":0,"boost_applied":2,"boost_uniform":0,"key_miss":0}` |
| 546807 | 12-28T04:21:28 | `{"candidates":2,"attempted":0,"generated":0,"pool":2,"suppressed":2,"boost_applied":2,...}` |
| 547011 | 12-28T04:51:28 | `{"candidates":2,"attempted":0,"generated":0,"pool":2,"suppressed":2,"boost_applied":2,...}` |
| 547219 | 12-28T05:21:28 | `{"candidates":2,"attempted":0,"generated":0,"pool":2,"suppressed":2,"boost_applied":2,...}` |

**汇总（27 轮，≤05:22:48Z 截点）**：`attempted` 合计 **2**；`generated` 合计 **0**；`suppressed` 合计 **6**；`fail_count` 合计 **0**（无熔断）。

> 口径说明：05:22:48Z 截点后（复核者 06:21Z 读到）为 29 轮 / suppressed 8；本报告统一按 05:22:48Z 截点。

### 3.5 `advice_suppressions` 自 12-27T15:40Z 之后逐行

| id | intel_ref | decision | judged_by | reason_summary | reverted | created_at |
|---|---|---|---|---|---|---|
| 384 | `b6794c672c804245aacb35aeb733098d` | `no_relevant_profile` | `ai` | 4 个画像经AI 语义判定 均判与本情报无关 | 0 | 2026-12-28T03:51:36.138488+00:00 |
| 385 | `d9f140a02387454386daa6ad6dce0a82` | `no_relevant_profile` | `ai` | 4 个画像经AI 语义判定 均判与本情报无关 | 0 | 2026-12-28T03:51:39.437275+00:00 |

（`advice_suppressions` 总数 385；7 日窗 4 条：382 `reverted=1`、383 `reverted=0`、384/385 `reverted=0` → 活跃 3/4 = **75%**，O1 判据「<50%」仍不达标。）

### 3.6 `knowledge_intake` 自重启后轮次

13 轮全 `ok`；其中 12 轮 `outcome:no_candidates`，1 轮有产出：

| id | started_at | meta |
|---|---|---|
| 546931 | 12-28T04:37:30 | `{"candidates":2,"generated":2,"published":0,"idempotent":0,"skipped_no_kind":0,"skipped_invalid":0,"skipped_non_security":2,"failed":0,"errors":0,"outcome":"generated"}` |

`v1_knowledge` 计数：**114**（draft 8 / published 105 / retracted 1）。自 12-27T15:40Z 后新增 2 条（均 draft，来源 = 卡 A 后 confirmed intel）：

| id | created_at | kind | source_intel_id | intel 状态 |
|---|---|---|---|---|
| `4QSP4VDCZLWGK7AU3ADU44WDYH` | 2026-12-28T04:37:46 | compliance_obligation | `b6794c672c804245aacb35aeb733098d` | confirmed（03:37:52Z） |
| `D65J5XY7YO4AWYYTEF3L5YXPNH` | 2026-12-28T04:38:00 | detection_pattern | `d9f140a02387454386daa6ad6dce0a82` | confirmed（03:37:36Z） |

> 两条新知识都来自卡 A 后 confirmed intel（03:37 两轮），但 `knowledge_intake` 在 04:37 轮把它们标为 `skipped_non_security:2` —— **未发布**（0 published）。

### 3.7 `api_events` 自 12-27T15:40Z（重启后）

| 项 | 实测（≤05:22:48Z 截点） |
|---|---|
| status 分布 | **200 × 34**（无 503） |
| path 分布 | `/api/agent-engine/v1/chat/completions` × 33 + `/api/quality/summary` × 1 |
| `status=503` | **0**（全量 503 计数 1374，最后一条 `2026-12-27T15:39:38Z`，即重启前 1 分钟） |
| 异常长耗时（>300000ms） | 3 条（见下表） |

补充行：`id 11972` · `GET /api/quality/summary` · 200 · 3ms · `2026-12-28T05:05:07Z`（由并行 API worker 的 check_endpoints 产生；复核者 06:21Z 读到 35 条，多出的是截点后新增）。

| id | trace_id | method | path | status | duration_ms | occurred_at |
|---|---|---|---|---|---|---|
| 11957 | `dc6dfa69d23b49ccb64354e10bf1eeb6` | POST | `/api/agent-engine/v1/chat/completions` | 200 | 2578319 | 2026-12-28T01:46:54 |
| 11958 | `aea26390cc9e46a0ac14f63add2c6cba` | POST | `/api/agent-engine/v1/chat/completions` | 200 | 3588601 | 2026-12-28T01:46:58 |
| 11959 | `3f6309914d2e4299a899db1b5a27c214` | POST | `/api/agent-engine/v1/chat/completions` | 200 | 1399721 | 2026-12-28T01:46:58 |

### 3.8 `llm_usage_log` 自 12-27T15:40Z

| provider | ok | 条数 | min latency_ms | median | max latency_ms |
|---|---|---|---|---|---|
| pi | 1 | 409 | 1434.3 | 5411.3 | 63010.5 |
| agnes | 1 | 324 | 530.7 | — | 2691.5 |
| agnes | 0 | 2 | 0 | — | 0 |

**超过 120s 的记录：0 条。** pi 最长 63.0s（`id 88764`，`task=chat`，`2026-12-28T01:48:41Z`，`trace cb578ac2…`）。

**`llm_usage_log` 的 engine 侧记账口径确认**：`select distinct provider from llm_usage_log` = `agnes / cloud / ollama / openai / pi / qiniu / qwen / sensenova` —— **没有 `agent-engine` 这个 provider 或 task 值**。引擎 chat 的记账落在 `provider='pi', task='chat'`（`backend/agent_engine/streaming.py:118` 调 `task="chat"`；`api_events` 的 trace_id 与 `llm_usage_log.trace_id` 对应：`dc6dfa69…` ↔ `llm_usage_log` id 88760 `task=chat` latency 38399.8ms）。→ **不存在独立的 engine 记账口径**；engine 侧调用统一记在 `provider='pi', task='chat'` 名下。

### 3.9 `observability_alerts`（取数 05:22Z）

**当前 `level='critical' AND acked=0` 逐条（5 条）**：

| id | metric | fired_at (UTC) | value | threshold |
|---|---|---|---|---|
| 1224 | `api.error_rate_pct` | 2026-12-27T16:01:28 | 94.7368 | 15.0 |
| 1243 | `api.p95_latency_ms` | 2026-12-28T02:01:28 | 3588601.0 | 2000.0 |
| 1245 | `api.p95_latency_ms` | 2026-12-28T03:01:28 | 9368.0 | 2000.0 |
| 1268 | `api.p95_latency_ms` | 2026-12-28T04:01:28 | 5918.0 | 2000.0 |
| 1270 | `api.p95_latency_ms` | 2026-12-28T05:01:28 | 7975.0 | 2000.0 |

**`auto:superseded` 是谁在什么时候 ack 的**：`acked_by='auto:superseded'` 共 **506** 行，全部 `acked_at=2026-12-28T02:52:17Z`（其中 critical 16 行）。该 `acked_by` 值在 **HEAD 代码中 0 命中**（`git grep auto:superseded HEAD` 空），只出现在分支 `anyeduke11/hotpot-p2-fix`（commit `e111c10f`，未合入 main）（**复核时已合入 main，见头部锚点声明**）—— 即一次并行分支对活库的一次性批量扫（`DEV_LOG` 记「未 ack 535→29；`auto:superseded` 506 行」，快照 `data/fr9-triage/alert-ack-rules-snapshot-2026-12-28-025217.json`）。**锚点时刻运行代码不含该规则**。

**近 24h 新增（≤05:22:48Z 截点）**：critical **23** / warn **52**（`fired_at >= '2026-12-27T05:22:48' AND fired_at <= '2026-12-28T05:22:48'`）。
**最近一条 critical（≤截点）**：id **1270**，`api.p95_latency_ms`，`2026-12-28T05:01:28Z`，value 7975.0。
**warn 未 ack（≤截点）**：**51**（总 warn 541）。

> 取数说明：05:22:48Z 截点后活库仍在变化 —— 06:50:46Z 又有 8 行 `auto:superseded`（含 1243/1245/1268/1270 四条 p95 critical），截至 07:01Z 未 ack critical 为 2 条（1224 + 新 1272）。本报告按 05:22:48Z 截点记 5 条。

### 3.10 结论：卡 A 是否打破供给断裂？

**是**——供给端已恢复：

| 环节 | 12-27 | 今日 |
|---|---|---|
| intel created | 近 24h 24 轮 created 0 | 重启后 13 轮 created 28、10 轮有产出 |
| intel confirmed | 1 | 2（03:37 轮） |
| advice tick attempted | 0（近 24h 46 轮） | 2（03:51 轮） |
| advice generated | 0 | **0** |
| advice suppressed | — | **6**（05:22:48Z 截点；2 条新阻断 384/385，`judged_by=ai`） |

**卡点移到「advice 生成」环**：`intel created > 0` ✅ → `confirmed > 0` ✅ → `advice attempted > 0` ✅ → **`generated = 0`** ❌ → 2 条新阻断（AI 语义判定 4 画像均无关）。即供给链已通到 `attempted`，但 `generate_for_intel` 因 AI 相关性判定把所有画像判为无关而阻断，未产出 advice。`supply_failed` 字段仍未实现（`grep supply_failed backend/` = 0 命中）。

---

## 4. 新异常

### 4.1 01:46Z 超长耗时（`/api/agent-engine/v1/chat/completions`）

**现象**（可证实）：3 条 POST 200，耗时 2578319ms / 3588601ms / 1399721ms，均在 `2026-12-28T01:46:54–58Z` 收尾（`api_events` id 11957/11958/11959）。

**证据**：
- 对应 `llm_usage_log` 同 trace 的 pi/chat 调用耗时只有 **38.4s / 50.9s / 28.5s**（id 88760/88762/88763）—— 与 HTTP 耗时（2578s / 3588s / 1399s）差 2–3 个数量级。**HTTP 请求在 LLM 调用之外还等了约 42–58 分钟**。
- 同一分钟还有 `pi/rejection_explain` 37.2s（id 88759，`job:collect_all:1798419834`）与 `pi/intel_extraction` 25.0s（id 88761，`job:intel_extraction:1798422022`，即 01:40 那轮 ok 的 intel_extraction）。
- `api_events` 该小时（01:01:28–02:01:28）共 4 条：3 条超长 + 1 条 124668ms（01:48:41，trace `cb578ac2…`，对应 pi/chat 63.0s）。
- `backend/logs/app.log` 该时段（01:44–01:50Z）无 engine 相关 ERROR；日志里 01:46 只有 `intel_extraction: 1/1 drafts created`（09:46:56 +0800）与大量 collector SSRF DNS 失败。

**成因：无法判定（非定论）。** 推测（未证实）：3 条请求在 00:44–01:23Z 之间发起、01:46:5x 同时完成，HTTP 耗时远大于 LLM 调用耗时，像是**并发排队/串行化**（引擎网关或后端连接池在某段时间被占满），但日志与 `llm_usage_log` 没有排队字段可证实，且 `api_events` 未记录请求开始时刻，**无法判定**。另一条线索：`collect_all` 01:03:54Z 起超时 1500s（§4.2），与这段时间重叠。

**复核者旁证（疑为事件循环阻塞，待 profile）**：① 三次 chat 的起始时刻（`occurred_at - duration_ms`，实测验算）为 **01:03:55.9Z / 00:47:09.5Z / 01:23:38.9Z**，与 `collect_all` 开始（01:03:54.1Z）、`intel_extraction` 开始（00:47:09.3Z）、`intel_extraction` 超时结束（01:23:34.7Z）**相差 1.8 / 0.2 / 4.2 秒**；② `app.log` 同期有 **12.7 / 16.7 / 16.9 / 16.8 分钟无日志**（08:34:29→08:47:09、08:47:09→09:03:54、09:06:42→09:23:34、09:23:35→09:40:21 +0800），且 01:40–01:51Z 之间只有 01:40:22 / 01:46:36 / 01:48:02 / 01:48:28 / 01:49:28 / 01:50:28 / 01:51:28 七组 5 分钟级 job，**01:44 / 01:45 两轮缺失**；③ LLM 调用均集中在结束前 1 秒内（`occurred_at` 与 `api_events.occurred_at` 相差 <1s）。以上指向**事件循环被同步阻塞**（与「并发排队」推测一致，但两者均未定论）。

### 4.2 00:47Z / 01:03Z 两轮 job 超时

**现象**（可证实）：
- `job_runs` 545646 `intel_extraction`：`started 00:47:09Z → finished 01:23:34Z`，duration **2185386ms**（36.4min），`TimeoutError: job exceeded 1500s`。
- `job_runs` 545662 `collect_all`：`started 01:03:54Z → finished 01:40:21Z`，duration **2187600ms**（36.5min），`TimeoutError: job exceeded 1500s`。
- `app.log` 5349：`2026-12-28 09:23:34.692 | ERROR | _runtime:wrapper:118 - intel_extraction timed out after 1500s`（= 01:23:34Z）。
- `app.log` 5367：`2026-12-28 09:40:21.689 | ERROR | _runtime:wrapper:118 - collect_all timed out after 1500s`（= 01:40:21Z）。
- 两轮超时后：01:40:22Z `intel_extraction` 恢复正常（ok，6.6min，created 1）；01:51:28Z `collect_all` 恢复正常（ok，56s）。

**证据链**：`intel_extraction` 轮内 LLM 调用（`llm_usage_log` 01:30–01:55 窗口）只有 01:46 那几条 pi 调用，无 120s 以上记录 → **LLM 不是瓶颈**。`collect_all` 日志该时段是大量 collector 的 SSRF DNS 解析失败（`research.checkpoint.com` / `blog.checkpoint.com` / `www.secrss.com` 等 `DNS 解析失败`）—— 采集阶段在等超时。两者在 01:03–01:40 重叠。

**成因：无法判定。** 推测：同一时段出现「多个任务同时阻塞」——`collect_all` 的 SSRF DNS 失败串行等待 + `intel_extraction` 的 engine 调用排队，叠加导致两个 job 同时撞 1500s 超时；01:40 后恢复。无排队/等待字段可证实。

### 4.3 p95 critical（4 条未 ack）

| id | fired_at | value (ms) | 窗口构成（`api_events` 该 60min 窗口） |
|---|---|---|---|
| 1243 | 02:01:28Z | 3588601 | 窗口 01:01:28–02:01:28：4 条，3 条超长（§4.1） |
| 1245 | 03:01:28Z | 9368 | 窗口 02:01:28–03:01:28：2 条，max 9368 |
| 1268 | 04:01:28Z | 5918 | 窗口 03:01:28–04:01:28：5 条，max 5918 |
| 1270 | 05:01:28Z | 7975 | 窗口 04:01:28–05:01:28：4 条，max 7975 |

- 1243 的 3588601ms 由 §4.1 的 3 条超长请求直接产生。
- 1245/1268/1270 的 value（9368 / 5918 / 7975）是**正常 agent-engine chat 单次耗时**（`api_events` 该窗口 max 就是 9368ms 等），超过 `api.p95_latency_ms` 阈值 2000ms 即触发 —— 属引擎 chat 单次 5–9s 的正常长耗时被阈值捕获（**推测**：阈值 2000ms 对引擎 chat 偏严）。
- 1224（error_rate 94.74）是 **重启前 16:01Z 窗口**（窗口 15:01:28–16:01:28：38 条中 36 条 503），非重启后产生。

---

## 5. 观察窗 Day-3 摘要

**口径**：`t0_new = 2026-12-26T00:00:00+08:00`（= `2026-12-25T16:00:00Z`）；窗止（不含）`2027-01-09T00:00:00+08:00`。按 +0800 自然日计：**12-26 = Day 1、12-27 = Day 2、12-28 = Day 3**。文件 `reviews/v0.11.0-observation/day-03-2026-12-28.md` 写「Day 3 / 14」，采集时刻 `2026-12-28T00:03:17Z`（08:03 +0800），只读快照。

| 字段 | 12-28 实测 | 判据 | 状态 |
|---|---|---|---|
| 研判动作 | 今日 0（`audit_log` actor 仅 `trunk` 22 / `system` 3）；窗内 human 动作日 12-26（`web` 43 + `status_source=human` 1）、12-27（`web` 1） | 当日 ≥1 才计 1 个循环日 | ⏳ 循环日 2/10 |
| 生产 run | 今日 +0；累计 3（12-26 产生，1 成功 2 失败） | `trigger_source∈{system,user}` ∧ 非 drill | 保持 |
| 三件套 | 1 / 3（`run_6EIOIPMJBWV4QDLWGYFMAHJQDQ`） | 同 `run_id` receipt + artifact hash 非空 | 保持 |
| adoption | 窗内真实 1（`decided_by=web`）；今日 +0 | `decided_by≠demo_user`，目标 ≥3 | ⏳ 1/3 |
| attention | 2（今日 +0） | >0 且 14 天增长 | ⏳ 持平 |
| provider 状态 | 24h：pi 717/719=99.7%、agnes 459/461=99.6%；7d：pi 5721/5776=99.1%、agnes 2024/2809=72.1% | ≥80% 且 total>0 | pi 过线；agnes 7d 未达线 |
| 告警 ack | 新增观察窗 critical 未 ack **17**（10 `api.error_rate_pct` + 7 `api.p95_latency_ms`） | 新增 critical 24h ack 率 100% | ❌ 17 条未 ack |
| KPI 快照 | K1 **0.27%**（3/1,127，D-04 主口径；`ingested_at` 对照 3/1,669=0.18%）；`v1_knowledge` 112；`advice_drafts` 21（7 日 +9）；`org_profiles` 4 | PRD §7 | K1 < 1% |

**Day-3 异常（文件原记）**：① 新增 7 条 `api.p95_latency_ms` critical 未 ack（首次出现 p95 类）；② `intel_items` 今日 +16 但 `intel_extraction` job created=2（其余为系统侧建档）；③ 今日尚无 human 研判动作。

**与本 worker 快照的口径差**（快照时点不同，非冲突）：Day-3 文件采集于 00:03:17Z（`v1_knowledge` 112、critical 未 ack 17）；本 worker 采集于 04:55–05:22Z（`v1_knowledge` 114、critical 未 ack 5，因 02:52Z 一次性 `auto:superseded` 扫）。两者时点不同，不构成矛盾。

---

## 6. FR / 发布门变化（只列 12-27 之后有变化的条）

基线 = `ASSESSMENT_2026-12-27.md` §1.1 / §1.3。

| 条 | 12-27 判定 | 今日现状 | 是否翻转 | 证据 |
|---|---|---|---|---|
| **FR-1** | 不成立（领先 18 commit、无 CI run） | origin==HEAD ✅、HEAD CI success ✅、tag 已打、APP_VERSION 0.11.0、三门禁 OK；但 `status --porcelain` 有 **12 untracked**（并行产物）、「`v0.11.0` 未打」不满足、tag 早于 bump | **不成立**（字面 2 条仍不满足；较 12-27 大幅推进） | §2.1 / §2.4 |
| **O8** | fail（origin≠HEAD、无 CI run） | origin==HEAD ✅、CI success ✅；工作树 **12 untracked** ❌、6 job 中 1 skipped、2 项未验证 | **fail**（未翻转；2 项阻塞已解除） | §2.5 |
| **FR-3** | 不成立（tick 7d 99 轮仅 1 轮 gen>0；`supply_failed` 未实现） | tick 自 15:51Z 后 **27 轮** `generated=0`（attempted 2，suppressed 6）；`supply_failed` 仍 0 命中；阻断率 7 日 3/4=75% | **不成立**（未翻转） | §3.4 / §3.5 |
| **O1** | fail（tick 与阻断率两项不达标） | 同上：tick `generated=0`；阻断率 3/4=75% ≥50% | **fail**（未翻转） | §3.4 / §3.5 |
| **FR-9** | 成立（机制面）；503 复发致 critical 每小时新增 | 503 已 0（自 15:40Z 后 **34 条**全 200）；critical 未 ack 5 条（1 error_rate 重启前窗口 + 4 p95）；`auto:superseded` 506 行（02:52Z，来自 p2-fix 分支；**复核时已合入 main，见头部锚点声明**） | **成立**（机制面）；观察项由 503 换为 p95 延迟 | §3.7 / §3.9 |
| **FR-2** | 成立（pi 7d 99.0%） | pi 7d 99.08%（**5937/5992**）、24h 99.72% | 成立（无翻转） | 7d/24h SQL 见 §3.8 口径 |
| **FR-12** | 不成立（非 intel session 产出 0） | advice tick generated=0；非 intel session 产出仍 0 | 不成立（无翻转） | §3.4 |

> 其余 FR（4/5/6/7/8/10/11/13/14/15/16/17/18）无新证据，**沿用 12-27 判定**：FR-4/7/13/17 无法判定（窗未满 / checklist 未勾），FR-5/6/8/10/11/14/15/16 成立，FR-18 不成立。

---

## 7. 文档冲突项（只列与现状冲突的）

| 文件:行 | 旧值 | 现值 | 是否已改 |
|---|---|---|---|
| `docs/v0.11.0/PROGRESS.md:13`（R1 段） | 后端 **5,455 passed** | **5,464 passed**（`DEV_LOG.md:29` DEV-0606 实测） | 未改 |
| `docs/v0.11.0/PROGRESS.md:6`（最新门禁行） | 最后更新 2026-12-26（R1 段） | 12-27 卡 A（DEV-0606）无对应门禁行 | 未改 |
| `docs/v0.11.0/ASSESSMENT_2026-12-27.md:29,69,78,90,140,158` | HEAD 领先 18 commit / HEAD 无 CI run / v0.11.0 未打 / APP_VERSION 0.8.12 | origin==HEAD、CI success、tag 已打、APP_VERSION 0.11.0 | 未改（历史快照，按任务边界不擅改） |
| `docs/v0.11.0/V0.11.0_PRD.md:36` | 版本 0.8.12；`v0.11.0` 未打 | 版本 0.11.0；tag 已打（指向 `2e560076`，内含 0.8.12） | 未改 |
| `docs/v0.11.0/V0.11.0_PRD.md:6` | 「`v0.9.0` / `v0.10.0` tag 已存在，`v0.11.0` 未打」 | tag 已打（指向 `2e560076`） | 未改 |
| `docs/v0.11.0/V0.11.0_PRD.md:143` | 验收：「…`v0.9.0`+`v0.10.0` tag 存在且 `v0.11.0` 未打…」 | 同上（已打） | 未改 |
| `PROGRESS.md:4` | 后端 5,238 / 前端 931 / routers 86 / services 156 / core 76 | 5,464 / 946 / 85 / 158 / 79 | 未改 |

---

## 8. 剩余阻塞与下一步（≤5 条）

1. **advice generated=0**：供给链已通到 `attempted=2`，但 `generate_for_intel` 因 AI 相关性判定把 4 个画像全判无关（阻断 384/385，`judged_by=ai`）→ 未产出 advice。下一步：核查 03:51 轮 2 条 intel 与 4 个画像的语义判定（是真实无关还是判定过严）。
2. **`v0.11.0` tag 早于版本 bump**：tag 指向 `2e560076`（内含 `APP_VERSION=0.8.12`），bump 在 `aa88e931`。需 owner 决定是否移动 tag 到 `aa88e931` 或 `bd4fa03b`（改 tag 是写操作，未授权）。
3. **运行中进程仍是 0.8.12**：后端/引擎 23:51 启动，早于 bump 07:50。需重启才加载新版本号（未授权重启）。
4. **critical 未 ack 5 条**：4 条 p95（阈值 2000ms 对引擎 chat 偏严，`api.p95_latency_ms` 单次 5–9s 即触发）+ 1 条 error_rate（重启前 16:01Z 窗口）。`auto:superseded` 规则不在锚点 HEAD（`bd4fa03b`）代码，只是并行分支的一次性扫（**复核时已合入 main，见头部锚点声明**）。
5. **观察窗未满（Day 3/14，窗止 2027-01-09）** + FR-17 干净机走查 + FR-18 五项边界待 owner。

---

## 9. 诚实声明（未验证 / 无法判定项）

- **未验证**：后端/前端全量测试基线（未重跑；引用 `DEV_LOG.md:29` 的 5,464 / 引擎 102）；`generate_meta` / `generate_agent_docs` / `check_prose_numbers` 之外的守卫；迁移 down 回归；`未解释立即 pass=0`。
- **无法判定**：§4.1 01:46Z 超长请求与 §4.2 两轮 job 超时的**成因**（日志与 `llm_usage_log` 无排队/等待字段）；p95 告警 1245/1268/1270 是否属「正常长耗时被阈值捕获」还是另有原因（推测为阈值偏严）。
- **口径说明**：`api_events` 仅记录成功请求的 10% 采样 + 慢请求 100%（`observability_sampling.py` `DEFAULT_SAMPLING`），故窗口内条数不代表全量请求数；p95 计算基于该表可见行。
- **未写活库 / 未改既有文件 / 未 commit / 未重启进程 / 未打印密钥**；`backend/data/api_token` 存在但未读取内容。
- 并行 worker 的 **12 个 untracked 文件**（`docs/audit/*2026-12-28*`、`docs/v0.11.0/ablation_results_2026-12-28/`、`docs/v0.11.0/ABLATION_2026-12-28.md`、`docs/v0.11.0/API_TESTS_2026-12-28.md`、`docs/v0.11.0/PROGRESS_CHECK_2026-12-28.md`）未触碰。
