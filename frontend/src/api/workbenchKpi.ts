/**
 * 工作台 KPI API 客户端 — /api/v1/workbench/kpi (v0.8.12 B4.1 FR-P1-02 / AC-15)
 *
 * 与后端 services/workbench_kpi_service.py 契约对齐:
 * K1~K5 各含 value + numerator/denominator; notes 为口径说明 (tooltip 透传)。
 */

/** 通用「率」指标: value=null 表示当日无样本 (0 分母), 与 0% 语义不同 */
export interface KpiRate {
  value: number | null;
  numerator: number;
  denominator: number;
}

export interface KpiK1 extends KpiRate {
  case_entries: number;
  suppressed_ai_entries: number;
}

export interface KpiK3 {
  /** 面板主列 = with_advice 口径 (harness 主列同款) */
  value: number | null;
  overall: number | null;
  with_advice: number | null;
  numerator: number;
  denominator: number;
  judged_entries: number;
}

export interface KpiK4 extends KpiRate {
  auto_excluded: number;
}

export interface KpiK5 extends KpiRate {
  reverted_rows: number;
}

export interface KpiDay {
  date: string;
  entries_judged: number;
  drafts_created: number;
  suppressions_created: number;
  k1: KpiK1;
  k2: KpiRate;
  k3: KpiK3;
  k4: KpiK4;
  k5: KpiK5;
}

export interface DailyCockpitObject {
  id: string;
  title: string;
  /** 对象可下钻 URL（如 /knowledge/v1?due=1#knowledge-<id>） */
  url: string;
}

export interface DailyCockpitItem {
  count: number;
  source: string;
  /** PRD FR-1: 计数之外必须给出对象链接（最多 10 条） */
  items?: DailyCockpitObject[];
}

/** v0.10.0 FR-1: 今日三件事（待研判 / 待执行 / 待复用） */
export interface DailyCockpitPayload {
  as_of: string;
  triage: DailyCockpitItem;
  execute: DailyCockpitItem;
  reuse: DailyCockpitItem;
}

export interface WorkbenchKpiResponse {
  version: string;
  days: number;
  window: { start: string; end: string };
  items: KpiDay[];
  notes: Record<string, string>;
  /** D7/W-6 (v0.9.0 R2): 三内核 — 与 drill_v3.py / run_receipt_stats 同源可复跑 */
  kernels?: KernelKpis;
  /** v0.10.0 FR-1: 今日三件事计数（一列一 SQL） */
  daily?: DailyCockpitPayload;
}

export interface KernelK1 {
  value: number | null;
  numerator: number;
  denominator: number;
  trace_rate: number | null;
  traced: number;
  intel_rows: number;
  source: string;
}

export interface KernelK2 {
  window_days: number;
  auto_run_7d: number;
  pi_executed_7d: number;
  runs_7d: number;
  with_artifact: number;
  with_receipt: number;
  receipt_rate: number | null;
  queued_over_24h: number;
  source: string;
}

export interface KernelK3 {
  latest_boost_applied: number | null;
  sum_boost_applied: number;
  runs_with_meta: number;
  last_run_at: string | null;
  source: string;
}

export interface KernelKpis {
  window_days: number;
  k1: KernelK1;
  k2: KernelK2;
  k3: KernelK3;
}

export async function getWorkbenchKpi(
  days = 7,
  signal?: AbortSignal,
): Promise<WorkbenchKpiResponse> {
  const res = await fetch(`/api/v1/workbench/kpi?days=${days}`, {
    signal: signal ?? AbortSignal.timeout(15000),
  });
  if (!res.ok) throw new Error(`工作台 KPI 读取失败 HTTP ${res.status}`);
  return res.json() as Promise<WorkbenchKpiResponse>;
}
