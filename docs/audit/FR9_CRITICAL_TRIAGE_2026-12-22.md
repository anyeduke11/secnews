# FR-9 告警存量 triage 账本（P1-4 · 2026-12-23）

> 目的：为 `observability_alerts` 中 `level='critical' AND acked=0` 的每条告警给出可追溯处置（不写活库）。
> 数据口径：只读 `backend/hotspot.db`，快照时间 2026-12-23T23:5x+08:00（UTC 2026-12-23T15:5x）。

## 1. 当前库存（实测）

| 指标 | 值 |
|---|---|
| `observability_alerts` 总数 | 549 |
| 其中 critical | 176 |
| critical 已 ack (`acked=1`) | 69 |
| critical 未 ack (`acked=0`) | **107** |
| warn（全部未 ack） | 373 |

> 与审计日（2026-12-22）的 102 未 ack 相比，新增 5 条（12-23 05:47~06:47 的 `api.error_rate_pct` 巡检，自增即达 100%）。

## 2. 未 ack critical 按 metric 分组

| metric | 总数 | 未 ack | 处置类别 | 依据 |
|---|---|---|---|---|
| `api.error_rate_pct` | 134 | 105 | **E1 事实性巡检告警（非业务失败）** | 单机实例无前端流量时，回环探针每小时 1 次失败 → 1/1=100% 触发；无用户请求失败。 |
| `api.p95_latency_ms` | 41 | 2 | **E1 同因（含 1 条带 triage=test_load 的历史转档）** | 空流量窗口 p95 噪声；非用户请求 SLO 违约。 |
| `executor.boundary_violation` | 1 | 0 | 已 ack（安全事件，已处置） | 无需 triage。 |
| **合计** | **176** | **107** | — | — |

## 3. 逐条处置口径（方案 B：不 ack 活库，登记）

- 105 条 `api.error_rate_pct` 与 2 条 `api.p95_latency_ms` 均为**巡检噪声**（`detail` 为空或仅含 `escalated_at`/`triage=test_load`；`fired_at` 每小时整点、`value=100.0`、`threshold=15.0`），并非真实业务 5xx 累积。
- 因此**不在活库执行 ack**（owner 专属写操作，且不应把噪声当“已处理业务告警”掩盖）；登记为 **E1**：等 owner 决定是否对 `observability_alerts` 加“无流量窗口不告警”门控（另立任务）。
- 安全红线：`executor.boundary_violation` 若再有新增未 ack，必须人工处置（唯一 1 条已 ack，证据 `acked=1`）。

## 4. 复现命令

```bash
python3 - <<'PY'
import sqlite3
c = sqlite3.connect("file:backend/hotspot.db?mode=ro", uri=True)
print(c.execute("select count(*), sum(acked=1), sum(acked=0) from observability_alerts where level='critical'").fetchone())
print(c.execute("select metric, count(*), sum(acked=0) from observability_alerts where level='critical' group by metric").fetchall())
PY
```

## 5. PRD FR-9 口径对齐

- 审计结论「FR-9 不成立」= 告警闭环未清零（102 条未 ack）。
- 新增观察窗口径：后续只统计 `fired_at >= 观察窗起点` 的新增 critical ack 率，存量以本账本 disposition=noise 登记，不再混算。
