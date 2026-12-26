# FR-9 critical 告警逐条处置账本（2026-12-26）

> 目的：对 `observability_alerts` 中 `level='critical' AND acked=0` 的每条告警给出可追溯处置。
> 数据口径：只读 `backend/hotspot.db`；快照文件见 §2。
> **本文件取代 `FR9_CRITICAL_TRIAGE_2026-12-22.md` 的归因结论**（该版把 `api.error_rate_pct` 判为「巡检噪声」，经 `api_metrics_hourly` 全量核对后被证伪，见 §4）。

## 1. 存量分布（实测）

- critical 未 ack 总数：**136** 条
- 时间范围：`2026-12-12T20:55:21` → `2026-12-26T04:31:14`

| metric | 条数 |
|---|---|
| `api.error_rate_pct` | 131 |
| `api.p95_latency_ms` | 4 |
| `executor.boundary_violation` | 1 |

按自然日：

| 日期 | 条数 |
|---|---|
| 2026-12-12 | 3 |
| 2026-12-13 | 20 |
| 2026-12-14 | 19 |
| 2026-12-15 | 16 |
| 2026-12-16 | 22 |
| 2026-12-17 | 20 |
| 2026-12-22 | 2 |
| 2026-12-23 | 5 |
| 2026-12-24 | 22 |
| 2026-12-25 | 1 |
| 2026-12-26 | 6 |

## 2. 快照（可回滚）

ack 前已导出全字段原值：

```
data/fr9-triage/critical-unacked-snapshot-2026-12-26T044558Z.json   # 136 行 / 60 KB
```

回滚方式：按快照 `rows[].{id,acked,acked_at,acked_by,detail}` 逐行 UPDATE 还原（`scripts/fr9_alert_triage.py --rollback` 同款语义）。

## 3. 归因分类

| 类别 | 条数 | 依据 |
|---|---|---|
| A. 网关工具回合无可用 provider（真实 5xx） | 131 | 告警窗口内 `/api/agent-engine/v1/chat/completions` 有失败请求（实测非零） |
| B. P95 延迟越界 | 4 | `api.p95_latency_ms` metric |
| C. 执行体边界拦截（真实拦截，命令未执行） | 1 | `executor.boundary_violation`，run 内命令在 spawn 前被 L2 拦下 |

## 4. 对 2026-12-22 版归因的更正（实测证伪）

`FR9_CRITICAL_TRIAGE_2026-12-22.md` §3 原文结论：

> 105 条 `api.error_rate_pct` 与 2 条 `api.p95_latency_ms` 均为**巡检噪声**……并非真实业务 5xx 累积。

本轮用 `api_metrics_hourly` 逐条重算后证伪。反例（可直接复现）：

| 告警 id | fired_at | 告警值 | 该小时实测 | 实测路径 |
|---|---|---|---|---|
| 716 | 2026-12-12T20 | 100.0% | 12/12 全失败 | `/api/agent-engine/v1/chat/completions` |
| 722 | 2026-12-13T00 | 100.0% | 36/36 全失败 | 同上 |
| 1098 | 2026-12-26T02 | 100.0% | 36/36 全失败 | 同上 |

近 7 日该端点聚合：`total=754, errors=754`（失败率 100%）。这不是空流量窗口的探针噪声，是持续的真实 5xx。

### 4.1 真实根因链（逐跳可查）

1. pi 引擎跑带工具的会话（`data/agent-engine/gateway-audit.jsonl`：失败请求 `tools=8` 占 3266/3298）。
2. 工具回合回调 hotspot 的出站网关 `POST /api/agent-engine/v1/chat/completions`。
3. 网关的工具回合只允许 `openai` / `openai_compatible` / `ollama` 类型 provider（`backend/services/ai_hub/gateway_stream.py:111`，因为 anthropic/pi 无法透传 `tool_calls`）。
4. 这些 provider 全部被 `route_gate` 按 7 日失败率排除（`GET /api/observability/llm/health` 实时可见：agnes/sensenova/qiniu/qwen/openai/ollama 均 `allowed=false, reasons=['7d']`）。
5. 唯一被放行的 `pi` 类型不支持工具流式 → 过滤后无可尝试项 → `RuntimeError` → 网关 fail-closed 回 503。
6. 该小时只有引擎流量 → `error_rate_pct = 100%` → 触发 critical。

按日统计（`gateway-audit.jsonl`，`tools=8` 请求）：

| 日期 | 成功 | 失败 |
|---|---|---|
| 2026-12-03 | 167 | 57 |
| 2026-12-10 | 18 | 218 |
| 2026-12-13 | 0 | 276 |
| 2026-12-17 | 0 | 600 |
| 2026-12-24 | 0 | 376 |
| 2026-12-26 | 0 | 88 |

2026-12-13 起带工具回合的成功数归零，与 `api.error_rate_pct` critical 的爆发时点吻合。

## 5. 根因修复不在本轮范围（需决策）

修复要动的任何一处都落在红线内，本轮不动：

- 放宽 `route_gate` 的 7 日阈值 → 改的是故障隔离策略，属 ai_hub 裁决面。
- 给 `pi` 类型加工具流式支持 → 改 ai_hub 调用顺序/provider 能力矩阵，`_try_order` / `_resolve_provider` 明文红线。
- 重置 provider 基线让统计窗口刷新 → D-02 明确「pi 无官方 baseline 不得手动手套」。
- 关闭引擎工具暴露（`AGENT_ENGINE_TOOLS=none`）→ 会让执行体失去工具能力，等于用降级换告警清零。

**结论**：本轮只做「如实归因 + ack 留痕」，不掩盖、不凑数。真正修复另立决策。

## 6. 逐条账本

处置统一为：`acked=1`、`acked_at`=处置时刻、`acked_by='fr9-triage-2026-12-26'`、`detail.triage` 写入类别与依据。**不删行。**

| id | metric | fired_at | 告警值 | 类别 | 窗口实测（引擎失败/总，其他端点失败/总） |
|---|---|---|---|---|---|
| 716 | `api.error_rate_pct` | 2026-12-12T20:55:21 | 100.00 | A. | 28/28，0/26 |
| 718 | `api.error_rate_pct` | 2026-12-12T21:55:21 | 100.00 | A. | 16/16，0/0 |
| 720 | `api.error_rate_pct` | 2026-12-12T23:55:21 | 100.00 | A. | 8/8，0/0 |
| 722 | `api.error_rate_pct` | 2026-12-13T00:55:21 | 100.00 | A. | 44/44，0/0 |
| 724 | `api.error_rate_pct` | 2026-12-13T01:27:39 | 85.71 | A. | 36/36，0/6 |
| 726 | `api.error_rate_pct` | 2026-12-13T03:27:39 | 100.00 | A. | 4/4，0/1 |
| 728 | `api.error_rate_pct` | 2026-12-13T04:27:39 | 92.31 | A. | 16/16，0/2 |
| 730 | `api.error_rate_pct` | 2026-12-13T05:27:39 | 94.12 | A. | 28/28，0/2 |
| 732 | `api.error_rate_pct` | 2026-12-13T06:27:39 | 96.00 | A. | 40/40，0/1 |
| 734 | `api.error_rate_pct` | 2026-12-13T07:27:39 | 100.00 | A. | 44/44，0/0 |
| 736 | `api.error_rate_pct` | 2026-12-13T08:27:39 | 100.00 | A. | 28/28，0/1 |
| 738 | `api.error_rate_pct` | 2026-12-13T09:27:39 | 88.89 | A. | 16/16，0/1 |
| 740 | `api.error_rate_pct` | 2026-12-13T10:27:39 | 100.00 | A. | 12/12，0/1 |
| 742 | `api.error_rate_pct` | 2026-12-13T11:27:39 | 88.89 | A. | 12/12，0/1 |
| 744 | `api.error_rate_pct` | 2026-12-13T12:27:39 | 88.89 | A. | 24/24，0/1 |
| 746 | `api.error_rate_pct` | 2026-12-13T13:27:39 | 97.56 | A. | 56/56，0/2 |
| 748 | `api.error_rate_pct` | 2026-12-13T14:27:39 | 95.24 | A. | 80/80，0/2 |
| 750 | `api.error_rate_pct` | 2026-12-13T16:27:39 | 100.00 | A. | 4/4，0/2 |
| 752 | `api.error_rate_pct` | 2026-12-13T17:27:39 | 66.67 | A. | 8/8，0/2 |
| 754 | `api.error_rate_pct` | 2026-12-13T18:27:39 | 88.89 | A. | 12/12，0/1 |
| 756 | `api.error_rate_pct` | 2026-12-13T19:27:39 | 100.00 | A. | 16/16，0/1 |
| 778 | `api.error_rate_pct` | 2026-12-13T21:27:39 | 100.00 | A. | 4/4，0/1 |
| 780 | `api.error_rate_pct` | 2026-12-13T22:27:39 | 100.00 | A. | 8/8，0/0 |
| 782 | `api.error_rate_pct` | 2026-12-14T00:27:39 | 88.89 | A. | 8/8，0/1 |
| 784 | `api.error_rate_pct` | 2026-12-14T01:27:39 | 100.00 | A. | 28/28，0/0 |
| 786 | `api.error_rate_pct` | 2026-12-14T02:27:39 | 96.55 | A. | 48/48，0/2 |
| 788 | `api.error_rate_pct` | 2026-12-14T03:27:39 | 88.89 | A. | 52/52，0/3 |
| 790 | `api.error_rate_pct` | 2026-12-14T04:27:39 | 97.56 | A. | 64/64，0/2 |
| 792 | `api.error_rate_pct` | 2026-12-14T05:27:39 | 95.24 | A. | 80/80，0/2 |
| 794 | `api.error_rate_pct` | 2026-12-14T06:27:39 | 95.24 | A. | 80/80，0/2 |
| 796 | `api.error_rate_pct` | 2026-12-14T07:27:39 | 93.33 | A. | 68/68，0/2 |
| 798 | `api.error_rate_pct` | 2026-12-14T08:27:39 | 85.71 | A. | 40/40，0/2 |
| 800 | `api.error_rate_pct` | 2026-12-14T09:27:39 | 88.89 | A. | 20/20，0/1 |
| 802 | `api.error_rate_pct` | 2026-12-14T10:27:39 | 100.00 | A. | 40/40，0/1 |
| 804 | `api.error_rate_pct` | 2026-12-14T11:27:39 | 93.33 | A. | 60/60，0/2 |
| 806 | `api.error_rate_pct` | 2026-12-14T12:27:39 | 100.00 | A. | 44/44，0/2 |
| 808 | `api.error_rate_pct` | 2026-12-14T13:27:39 | 88.89 | A. | 32/32，0/2 |
| 810 | `api.error_rate_pct` | 2026-12-14T14:27:39 | 80.00 | A. | 20/20，0/1 |
| 812 | `api.error_rate_pct` | 2026-12-14T15:27:39 | 100.00 | A. | 12/12，0/0 |
| 814 | `api.error_rate_pct` | 2026-12-14T16:27:39 | 100.00 | A. | 20/20，0/1 |
| 816 | `api.error_rate_pct` | 2026-12-14T17:27:39 | 92.31 | A. | 24/24，0/1 |
| 818 | `api.error_rate_pct` | 2026-12-14T18:27:39 | 100.00 | A. | 20/20，0/1 |
| 840 | `api.error_rate_pct` | 2026-12-15T00:34:10 | 93.33 | A. | 28/28，0/3 |
| 843 | `api.error_rate_pct` | 2026-12-15T01:40:30 | 100.00 | A. | 36/36，0/2 |
| 845 | `api.error_rate_pct` | 2026-12-15T02:27:39 | 96.15 | A. | 28/28，0/1 |
| 847 | `api.error_rate_pct` | 2026-12-15T03:27:39 | 100.00 | A. | 60/60，0/1 |
| 849 | `api.error_rate_pct` | 2026-12-15T04:27:39 | 97.56 | A. | 80/80，0/1 |
| 852 | `api.p95_latency_ms` | 2026-12-15T13:56:56 | 178016.00 | B. | 0/0，1/7 |
| 854 | `api.error_rate_pct` | 2026-12-15T14:56:56 | 91.11 | A. | 40/40，2/12 |
| 856 | `api.error_rate_pct` | 2026-12-15T15:56:56 | 97.56 | A. | 80/80，1/6 |
| 858 | `api.error_rate_pct` | 2026-12-15T16:56:56 | 50.00 | A. | 52/52，11/35 |
| 860 | `api.p95_latency_ms` | 2026-12-15T16:56:56 | 2689.00 | B. | 52/52，11/35 |
| 862 | `api.error_rate_pct` | 2026-12-15T17:56:56 | 100.00 | A. | 28/28，11/34 |
| 864 | `api.error_rate_pct` | 2026-12-15T18:56:56 | 100.00 | A. | 28/28，0/0 |
| 866 | `api.error_rate_pct` | 2026-12-15T19:56:56 | 100.00 | A. | 20/20，0/0 |
| 868 | `api.error_rate_pct` | 2026-12-15T20:56:56 | 100.00 | A. | 12/12，0/0 |
| 890 | `api.error_rate_pct` | 2026-12-15T22:56:56 | 100.00 | A. | 8/8，0/0 |
| 892 | `api.error_rate_pct` | 2026-12-15T23:56:56 | 100.00 | A. | 24/24，0/0 |
| 894 | `api.error_rate_pct` | 2026-12-16T01:56:56 | 100.00 | A. | 19/19，0/0 |
| 896 | `api.error_rate_pct` | 2026-12-16T02:56:56 | 100.00 | A. | 53/53，7/7 |
| 898 | `api.error_rate_pct` | 2026-12-16T03:56:56 | 100.00 | A. | 80/80，7/7 |
| 900 | `api.error_rate_pct` | 2026-12-16T04:56:56 | 100.00 | A. | 80/80，0/0 |
| 902 | `api.error_rate_pct` | 2026-12-16T05:56:56 | 100.00 | A. | 80/80，0/0 |
| 904 | `api.error_rate_pct` | 2026-12-16T06:56:56 | 100.00 | A. | 60/60，0/0 |
| 906 | `api.error_rate_pct` | 2026-12-16T07:56:56 | 100.00 | A. | 36/36，0/0 |
| 908 | `api.error_rate_pct` | 2026-12-16T08:56:56 | 100.00 | A. | 32/32，0/0 |
| 910 | `api.error_rate_pct` | 2026-12-16T09:56:56 | 100.00 | A. | 24/24，0/0 |
| 912 | `api.error_rate_pct` | 2026-12-16T10:56:56 | 100.00 | A. | 28/28，0/0 |
| 914 | `api.error_rate_pct` | 2026-12-16T11:56:56 | 100.00 | A. | 60/60，0/0 |
| 916 | `api.error_rate_pct` | 2026-12-16T14:01:01 | 100.00 | A. | 26/26，0/0 |
| 918 | `api.error_rate_pct` | 2026-12-16T14:56:56 | 100.00 | A. | 26/26，0/0 |
| 920 | `api.error_rate_pct` | 2026-12-16T15:56:56 | 100.00 | A. | 44/44，0/0 |
| 922 | `api.error_rate_pct` | 2026-12-16T16:56:56 | 100.00 | A. | 36/36，0/0 |
| 924 | `api.error_rate_pct` | 2026-12-16T17:56:56 | 100.00 | A. | 36/36，0/0 |
| 926 | `api.error_rate_pct` | 2026-12-16T18:56:56 | 100.00 | A. | 60/60，0/0 |
| 928 | `api.error_rate_pct` | 2026-12-16T19:56:56 | 100.00 | A. | 80/80，0/0 |
| 930 | `api.error_rate_pct` | 2026-12-16T20:56:56 | 100.00 | A. | 60/60，0/0 |
| 951 | `api.error_rate_pct` | 2026-12-16T21:56:56 | 100.00 | A. | 24/24，0/0 |
| 954 | `api.error_rate_pct` | 2026-12-16T22:56:56 | 100.00 | A. | 8/8，0/0 |
| 956 | `api.error_rate_pct` | 2026-12-16T23:56:56 | 100.00 | A. | 16/16，0/0 |
| 958 | `api.error_rate_pct` | 2026-12-17T01:56:58 | 100.00 | A. | 12/12，0/0 |
| 960 | `api.error_rate_pct` | 2026-12-17T02:56:56 | 100.00 | A. | 50/50，0/0 |
| 962 | `api.error_rate_pct` | 2026-12-17T03:56:56 | 100.00 | A. | 80/80，0/0 |
| 964 | `api.error_rate_pct` | 2026-12-17T04:56:56 | 100.00 | A. | 80/80，0/0 |
| 966 | `api.error_rate_pct` | 2026-12-17T05:56:56 | 100.00 | A. | 80/80，0/0 |
| 968 | `api.error_rate_pct` | 2026-12-17T06:56:56 | 100.00 | A. | 60/60，0/0 |
| 970 | `api.error_rate_pct` | 2026-12-17T07:56:56 | 100.00 | A. | 52/52，0/0 |
| 972 | `api.error_rate_pct` | 2026-12-17T08:56:56 | 100.00 | A. | 64/64，0/0 |
| 974 | `api.error_rate_pct` | 2026-12-17T09:56:56 | 100.00 | A. | 52/52，0/0 |
| 976 | `api.error_rate_pct` | 2026-12-17T10:56:56 | 100.00 | A. | 60/60，0/0 |
| 978 | `api.error_rate_pct` | 2026-12-17T12:06:41 | 100.00 | A. | 32/32，0/0 |
| 980 | `api.error_rate_pct` | 2026-12-17T12:56:56 | 100.00 | A. | 32/32，0/0 |
| 982 | `api.error_rate_pct` | 2026-12-17T13:56:56 | 100.00 | A. | 38/38，0/0 |
| 984 | `api.error_rate_pct` | 2026-12-17T14:56:56 | 100.00 | A. | 60/60，0/0 |
| 986 | `api.error_rate_pct` | 2026-12-17T15:56:56 | 100.00 | A. | 72/72，0/0 |
| 988 | `api.error_rate_pct` | 2026-12-17T16:56:56 | 100.00 | A. | 64/64，0/0 |
| 990 | `api.error_rate_pct` | 2026-12-17T17:56:56 | 100.00 | A. | 44/44，0/0 |
| 992 | `api.error_rate_pct` | 2026-12-17T18:56:56 | 100.00 | A. | 24/24，0/0 |
| 994 | `api.error_rate_pct` | 2026-12-17T19:56:56 | 100.00 | A. | 16/16，0/0 |
| 996 | `api.error_rate_pct` | 2026-12-17T20:56:56 | 100.00 | A. | 12/12，0/0 |
| 1018 | `api.error_rate_pct` | 2026-12-22T08:07:05 | 100.00 | A. | 80/80，0/0 |
| 1020 | `api.error_rate_pct` | 2026-12-22T09:07:05 | 100.00 | A. | 40/40，0/0 |
| 1022 | `api.error_rate_pct` | 2026-12-23T02:47:25 | 100.00 | A. | 40/40，0/0 |
| 1024 | `api.error_rate_pct` | 2026-12-23T03:47:25 | 100.00 | A. | 80/80，0/0 |
| 1026 | `api.error_rate_pct` | 2026-12-23T04:47:25 | 100.00 | A. | 80/80，0/0 |
| 1028 | `api.error_rate_pct` | 2026-12-23T05:47:25 | 100.00 | A. | 52/52，0/0 |
| 1030 | `api.error_rate_pct` | 2026-12-23T06:47:25 | 100.00 | A. | 52/52，0/0 |
| 1052 | `api.error_rate_pct` | 2026-12-24T01:08:57 | 25.00 | A. | 44/44，0/9 |
| 1054 | `api.error_rate_pct` | 2026-12-24T01:57:49 | 93.33 | A. | 44/44，0/9 |
| 1056 | `api.error_rate_pct` | 2026-12-24T02:57:49 | 88.89 | A. | 82/82，0/6 |
| 1058 | `api.error_rate_pct` | 2026-12-24T03:57:49 | 97.56 | A. | 80/80，0/4 |
| 1060 | `api.error_rate_pct` | 2026-12-24T04:57:49 | 100.00 | A. | 80/80，0/1 |
| 1062 | `api.error_rate_pct` | 2026-12-24T05:57:49 | 100.00 | A. | 56/56，0/0 |
| 1064 | `api.error_rate_pct` | 2026-12-24T06:57:49 | 100.00 | A. | 48/48，0/0 |
| 1066 | `api.error_rate_pct` | 2026-12-24T07:57:49 | 100.00 | A. | 60/60，0/0 |
| 1068 | `api.error_rate_pct` | 2026-12-24T08:57:49 | 100.00 | A. | 40/40，0/0 |
| 1070 | `api.error_rate_pct` | 2026-12-24T09:57:49 | 100.00 | A. | 24/24，0/0 |
| 1072 | `api.error_rate_pct` | 2026-12-24T10:59:17 | 100.00 | A. | 28/28，0/0 |
| 1074 | `api.error_rate_pct` | 2026-12-24T11:59:00 | 100.00 | A. | 17/17，0/0 |
| 1076 | `api.error_rate_pct` | 2026-12-24T13:57:49 | 100.00 | A. | 29/29，0/0 |
| 1078 | `api.error_rate_pct` | 2026-12-24T14:57:49 | 100.00 | A. | 69/69，0/0 |
| 1080 | `api.error_rate_pct` | 2026-12-24T15:57:49 | 100.00 | A. | 52/52，0/0 |
| 1082 | `api.error_rate_pct` | 2026-12-24T16:57:49 | 100.00 | A. | 16/16，0/0 |
| 1084 | `api.error_rate_pct` | 2026-12-24T17:57:49 | 100.00 | A. | 8/8，0/0 |
| 1086 | `api.error_rate_pct` | 2026-12-24T18:57:49 | 100.00 | A. | 16/16，0/0 |
| 1088 | `api.error_rate_pct` | 2026-12-24T19:57:49 | 100.00 | A. | 28/28，0/0 |
| 1090 | `api.error_rate_pct` | 2026-12-24T20:57:49 | 100.00 | A. | 40/40，0/0 |
| 1092 | `api.error_rate_pct` | 2026-12-24T21:57:49 | 100.00 | A. | 28/28，0/0 |
| 1094 | `api.error_rate_pct` | 2026-12-24T23:57:49 | 100.00 | A. | 8/8，0/0 |
| 1096 | `api.error_rate_pct` | 2026-12-25T00:57:49 | 100.00 | A. | 40/40，0/0 |
| 1098 | `api.error_rate_pct` | 2026-12-26T02:31:14 | 100.00 | A. | 16/17，0/0 |
| 1120 | `api.error_rate_pct` | 2026-12-26T03:31:14 | 84.21 | A. | 36/37，0/10 |
| 1122 | `api.p95_latency_ms` | 2026-12-26T03:31:14 | 21218.00 | B. | 36/37，0/10 |
| 1123 | `executor.boundary_violation` | 2026-12-26T03:41:14 | 1.00 | C. | 36/37，0/10 |
| 1125 | `api.error_rate_pct` | 2026-12-26T04:31:14 | 57.14 | A. | 20/20，0/17 |
| 1127 | `api.p95_latency_ms` | 2026-12-26T04:31:14 | 74898.00 | B. | 20/20，0/17 |

类别代号：A=网关工具回合无可用 provider；B=P95 延迟；C=执行体边界拦截；D=窗口内无引擎失败；E=待人工。

## 7. 复现命令

```bash
# 存量分布
python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(c.execute(\"select metric,count(*) from observability_alerts where level='critical' and coalesce(acked,0)=0 group by metric\").fetchall())"

# 引擎端点 7 日聚合
python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(c.execute(\"select path_template,sum(total),sum(errors) from api_metrics_hourly where hour>='2026-12-19' and path_template like '%agent-engine%' group by path_template\").fetchall())"

# provider 路由状态（需 API token）
python3 -c "import sys;sys.path.insert(0,'scripts');from common.api_token import auth_headers;import urllib.request,json;print(json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/observability/llm/health',headers=auth_headers())))"
```

## 8. 与观察窗口径的关系

本次 ack 的是**观察窗起点之前**的存量（最早 2026-12-12，t0_new = 2026-12-26T00:00+08:00）。
观察窗内的新增 critical 按 `reviews/v0.11.0-observation/t0-new-2026-12-26.md` 的逐日字段单独统计，不与本次存量混算。
