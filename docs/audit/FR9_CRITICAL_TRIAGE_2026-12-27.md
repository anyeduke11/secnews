# FR-9 critical 告警逐条处置账本（2026-12-27 · 观察窗 Day-2 新增批次）

> **时点说明（2026-12-29 复核）**：本账本记录的是 2026-12-27T06:40Z 时点的处置结果；此后新增 critical 见逐日观察记录。截至 2026-12-29T09:58Z，`level='critical' AND acked=0` = **2/259**（`api.error_rate_pct` 1 + `api.p95_latency_ms` 1；24h 前未 ack 0；近 24h 新增 critical 8 条中 6 条已 auto:superseded、2 条未 ack），最新见 `reviews/v0.11.0-observation/day-04-2026-12-29.md`。
> 目的：对 `observability_alerts` 中**观察窗起点之后新增**的 `level='critical' AND acked=0` 每条告警给出可追溯处置。
> 数据口径：只读 `backend/hotspot.db`；ack 仅写 `acked`/`acked_at`/`acked_by`/`detail.triage`，不删行。
> **本文件不改动、不取代** `FR9_CRITICAL_TRIAGE_2026-12-26.md`；归因方法、根因链引用该账本 §3、§4.1。
> 与 12-26 批次（136 条存量）**分列不混算**：本批全部 `fired_at ≥ 2026-12-26T09:00Z`（t0_new = `2026-12-26T00:00+08:00` = `2026-12-25T16:00Z` 之后）。

## 1. 批次分布（实测）

- 批次条数：**22**（全部 `api.error_rate_pct`，无其他 metric）
- id：**1132…1195** 共 20 条 + **1197**（ack 期间 05:37:46Z 新触发）+ **1200**（06:37:46Z 再触发），逐步并入，见 §5
- 时间范围（`fired_at`）：`2026-12-26T09:00:22Z` → `2026-12-27T06:37:46Z`
- 全部 `window_minutes=60`、`threshold=15.0`

| metric | 条数 |
|---|---|
| `api.error_rate_pct` | 22 |

按自然日（UTC）：

| 日期 | 条数 |
|---|---|
| 2026-12-26 | 15 |
| 2026-12-27 | 7 |

## 2. 快照（可回滚）

ack 前已导出全字段原值（三次导出，因 ack 期间每小时仍在新增 1 条）：

```
data/fr9-triage/critical-unacked-snapshot-2026-12-27T052421Z.json   # 首批 20 行（id 1132…1195）/ 约 7.6 KB
data/fr9-triage/critical-unacked-snapshot-2026-12-27T055703Z.json   # 新增 1 行（id 1197）/ 约 0.5 KB
data/fr9-triage/critical-unacked-snapshot-2026-12-27T064005Z.json   # 新增 1 行（id 1200）/ 约 0.5 KB
```

回滚方式：按快照 `rows[].{id,acked,acked_at,acked_by,detail}` 逐行 UPDATE 还原（与 12-26 账本 §2 同款语义）。

## 3. 归因与根因链引用

沿用 12-26 账本口径。**本轮以告警产生器的同源数据 `api_events`（滚动 60 分钟窗口 `occurred_at > fired_at-60min`）逐条重算**——这正是 `observability_threshold_check_job._api_summary` 的取数方式（`backend/scheduler/jobs/observability.py:222`）。重算结果**逐条精确复现告警自身 `value`**（含 1136 的 5/9=55.56%），且各条失败全部集中在 `/api/agent-engine/v1/chat/completions`（引擎端点）。

> 口径说明：最初曾用 `api_metrics_hourly` 整小时桶重算，发现两处（1132/1195）因小时桶未 flush 得 0/0、其余与告警值有算术出入（整点分桶 vs 滚动窗）；改用产生器同源的 `api_events` 滚动窗后全部精确复现。下表为最终口径（`api_events`），`detail.triage.evidence` 也已按此订正。

本批 22 条全部归为：

- **A. 网关工具回合无可用 provider（真实 5xx）** —— 22 条

根因链逐跳见 `FR9_CRITICAL_TRIAGE_2026-12-26.md` §4.1（工具回合网关仅放行 openai/openai_compatible/ollama 类 provider，而这些被 route_gate 按 7 日失败率排除 → 无可用 provider → fail-closed 回 503；该小时只有引擎流量，`error_rate_pct=100%` → critical）。**本账本不重复推导，仅引用。**

## 4. 逐条账本

处置统一为：`acked=1`、`acked_at`=处置时刻、`acked_by='fr9-triage-2026-12-27'`、`detail.triage` 写入类别与依据。**不删行。**
首批 20 条（id 1132…1195）`acked_at=2026-12-27T05:26:02Z`；新增 id 1197 `acked_at=2026-12-27T05:59:09Z`；新增 id 1200 `acked_at=2026-12-27T06:40:09Z`。

| id | fired_at | 告警值 | 窗口实测（`api_events` 滚动 60min：引擎失败/总，其他端点失败/总） | 类别 |
|---|---|---|---|---|
| 1132 | 2026-12-26T09:00:22 | 100.00 | 16/16，0/0 | A. |
| 1134 | 2026-12-26T10:37:46 | 100.00 | 12/12，0/0 | A. |
| 1136 | 2026-12-26T11:37:46 | 55.56 | 5/5，0/4（总 5/9） | A. |
| 1138 | 2026-12-26T12:37:46 | 100.00 | 12/12，0/0 | A. |
| 1141 | 2026-12-26T13:37:46 | 100.00 | 11/11，0/0 | A. |
| 1144 | 2026-12-26T14:37:46 | 100.00 | 5/5，0/0 | A. |
| 1146 | 2026-12-26T15:37:46 | 100.00 | 8/8，0/0 | A. |
| 1148 | 2026-12-26T16:37:46 | 100.00 | 8/8，0/0 | A. |
| 1150 | 2026-12-26T17:37:46 | 100.00 | 12/12，0/0 | A. |
| 1152 | 2026-12-26T18:37:46 | 100.00 | 12/12，0/0 | A. |
| 1155 | 2026-12-26T19:37:46 | 100.00 | 36/36，0/0 | A. |
| 1157 | 2026-12-26T20:37:46 | 100.00 | 40/40，0/0 | A. |
| 1159 | 2026-12-26T21:37:46 | 100.00 | 15/15，0/0 | A. |
| 1162 | 2026-12-26T22:37:46 | 100.00 | 4/4，0/0 | A. |
| 1164 | 2026-12-26T23:37:46 | 100.00 | 5/5，0/0 | A. |
| 1166 | 2026-12-27T00:37:46 | 100.00 | 12/12，0/0 | A. |
| 1168 | 2026-12-27T01:37:46 | 100.00 | 20/20，0/0 | A. |
| 1171 | 2026-12-27T02:37:46 | 100.00 | 27/27，0/0 | A. |
| 1193 | 2026-12-27T03:37:46 | 100.00 | 25/25，0/0 | A. |
| 1195 | 2026-12-27T04:37:46 | 100.00 | 40/40，0/0 | A. |
| 1197 | 2026-12-27T05:37:46 | 100.00 | 39/39，0/0 | A. |
| 1200 | 2026-12-27T06:37:46 | 100.00 | 4/4，0/0 | A. |

> 类别代号：A=网关工具回合无可用 provider（真实 5xx）；B=P95 延迟；C=执行体边界拦截（12-26 账本定义）。本批无 B/C。

## 5. 24h ack 时效（实测）

- 首批 20 条（id 1132…1195）处置时刻：`2026-12-27T05:26:02Z`
  - 最早一条 id 1132，`fired_at=2026-12-26T09:00:22Z` → **最早→ack 间隔 20.43 小时（< 24h ✓）**
  - 最新一条（首批）id 1195，`fired_at=2026-12-27T04:37:46Z` → 0.81 小时
- **ack 期间新增 id 1197**（`fired_at=2026-12-27T05:37:46Z`）：快照另导出、`acked_at=2026-12-27T05:59:09Z` → 间隔 21.4 分钟（< 24h ✓）
- **ack 期间新增 id 1200**（`fired_at=2026-12-27T06:37:46Z`）：快照另导出、`acked_at=2026-12-27T06:40:09Z` → 间隔 2.4 分钟（< 24h ✓）
- **本批 22 条最早→ack 间隔（按各自 `acked_at` 计）最大 20.43 小时（< 24h ✓）**

ack 后复算 `level='critical' AND acked=0` = **0**（2026-12-27T06:40Z 时点值）；本批 `acked_by='fr9-triage-2026-12-27'` = **22**。未为凑「100%」改动任何 `fired_at` 或补旧时间戳。

## 6. 与观察窗口径的关系

本批是**观察窗内新增** critical（t0_new = `2026-12-26T00:00+08:00` 之后，最早 `fired_at` = `2026-12-26T09:00Z`），与 12-26 账本处置的 **136 条存量**（最早 `fired_at` = `2026-12-12T20:55Z`，t0_new 之前）**分列，不混算**。两批 `acked_by` 不同（`fr9-triage-2026-12-26` / `fr9-triage-2026-12-27`），可各自按批次回滚。

## 7. 根因未修，告警仍在产生

这批 ack 不改变根因：`api.error_rate_pct` critical 仍在每小时产生（工具回合 503 旧根因，`api_events` 引擎端点错误）。根因修复落在 ai_hub 红线（`route_gate` 阈值 / `_try_order` / `_resolve_provider`），属 owner 级决策，见 `FR9_CRITICAL_TRIAGE_2026-12-26.md` §5，本轮不动。ack 期间 05:37 / 06:37 已再次触发 id 1197 / 1200 即为佐证；后续每小时新增 critical 按下一批同类账本处置。

## 8. 复现命令

```bash
# 本批未 ack 分布（处置后应为 0）
python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(c.execute(\"select metric,count(*) from observability_alerts where level='critical' and coalesce(acked,0)=0 group by metric\").fetchall())"

# 本批 ack 计数
python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(c.execute(\"select count(*) from observability_alerts where acked_by='fr9-triage-2026-12-27'\").fetchone())"

# 单条窗口实测（api_events，与产生器同源）: 以 1136 为例 → 引擎 5/5，其他 0/4，总 5/9
python3 -c "
import sqlite3; from datetime import datetime,timedelta
c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True)
fa=datetime.fromisoformat('2026-12-26T11:37:46.535149+00:00'); st=fa-timedelta(minutes=60)
print(c.execute('select count(*),coalesce(sum(case when status>=500 then 1 else 0 end),0) from api_events where occurred_at>? and occurred_at<=?',(st.isoformat(),fa.isoformat())).fetchone())
print(c.execute(\"select count(*),coalesce(sum(case when status>=500 then 1 else 0 end),0) from api_events where path_template like '%agent-engine%' and occurred_at>? and occurred_at<=?\",(st.isoformat(),fa.isoformat())).fetchone())
"
```
