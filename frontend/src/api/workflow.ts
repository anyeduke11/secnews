/**
 * v0.8.10 P5 跟踪与理解 API 客户端 — 对齐 backend/api/workflow_api.py。
 *
 * 路径前缀 /api/v1/workflow; 全部返回 {version, ...} 信封。
 * 复用 lib/api 统一封装, 错误透传后端 message。
 */

import { getJSON, postJSON } from '../lib/api';

/** 一个链路阶段节点 (hotspot → … → knowledge_return 共 8 段) */
export interface WorkflowStageNode {
  stage: string;
  label: string;
  id: string | null;
  title: string;
  status: string;
  created_at: string | null;
  present: boolean;
  extra: Record<string, unknown>;
}

export interface WorkflowProjection {
  version: string;
  ref: string;
  stage: string;
  focus_id: string;
  chain: WorkflowStageNode[];
  next_hint: string;
}

export interface FunnelStage {
  from: string;
  to: string;
  label: string;
  numerator: number;
  denominator: number;
  rate: number | null;
  note: string;
}

export interface WorkflowFunnel {
  version: string;
  window_days: number;
  stages: FunnelStage[];
  intel_total: number;
  triage_latency: unknown;
}

export interface BacklogGroup {
  key: string;
  count: number;
  oldest_ref: string | null;
  oldest_age_hours: number | null;
}

export interface WorkflowBacklog {
  version: string;
  generated_at: string;
  total_in_flight: number;
  items: BacklogGroup[];
}

export type SlaType = 'vuln_fix' | 'obligation_deadline' | 'advice_due';
export type SlaStatus = 'active' | 'reminded' | 'overdue' | 'closed';

export interface SlaRow {
  id: string;
  tracked_ref: string;
  ref_type: string;
  sla_type: SlaType;
  title: string;
  due_at: string;
  status: SlaStatus;
  remind_policy: { lead_hours?: number };
  last_reminded_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SlaListResponse {
  version: string;
  items: SlaRow[];
  summary: Record<string, number>;
}

export interface SlaSyncResult {
  version: string;
  desired: number;
  created: number;
  updated: number;
  reopened: number;
  closed: number;
}

export interface SlaEvaluateResult {
  version: string;
  scanned: number;
  overdue: number;
  reminded: number;
  alerts: number;
  sse: number;
}

export interface WorkflowBrief {
  id: string;
  brief_date: string;
  period_no: number;
  body_md: string;
  stats: Record<string, unknown>;
  status: string;
  source: string;
  created_at: string;
  /** 仅 generate 返回: 当日是否新建 (false = 幂等命中既有) */
  created?: boolean;
}

function buildQuery(params: Record<string, string | number | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') qs.set(key, String(value));
  }
  const text = qs.toString();
  return text ? `?${text}` : '';
}

export function getWorkflowProjection(
  ref: string,
  refType?: string,
): Promise<WorkflowProjection> {
  return getJSON<WorkflowProjection>(
    `/api/v1/workflow/projection${buildQuery({ ref, ref_type: refType })}`,
  );
}

export function getWorkflowFunnel(windowDays = 30): Promise<WorkflowFunnel> {
  return getJSON<WorkflowFunnel>(
    `/api/v1/workflow/funnel${buildQuery({ window_days: windowDays })}`,
  );
}

export function getWorkflowBacklog(): Promise<WorkflowBacklog> {
  return getJSON<WorkflowBacklog>('/api/v1/workflow/backlog');
}

export function listWorkflowSlas(params: {
  status?: SlaStatus;
  sla_type?: SlaType;
  limit?: number;
} = {}): Promise<SlaListResponse> {
  return getJSON<SlaListResponse>(`/api/v1/workflow/slas${buildQuery({ ...params })}`);
}

export function syncWorkflowSlas(): Promise<SlaSyncResult> {
  return postJSON<SlaSyncResult>('/api/v1/workflow/slas/sync', {});
}

export function evaluateWorkflowSlas(): Promise<SlaEvaluateResult> {
  return postJSON<SlaEvaluateResult>('/api/v1/workflow/slas/evaluate', {});
}

export function listWorkflowBriefs(limit = 10): Promise<{ version: string; items: WorkflowBrief[] }> {
  return getJSON(`/api/v1/workflow/briefs${buildQuery({ limit })}`);
}

export function getWorkflowBrief(id: string): Promise<{ version: string; brief: WorkflowBrief }> {
  return getJSON(`/api/v1/workflow/briefs/${encodeURIComponent(id)}`);
}

export function generateWorkflowBrief(briefDate?: string): Promise<{ version: string; brief: WorkflowBrief }> {
  return postJSON('/api/v1/workflow/briefs/generate', { brief_date: briefDate });
}

export function backfillWorkflowBriefs(
  days = 5,
  endDate?: string,
): Promise<{ version: string; items: WorkflowBrief[] }> {
  return postJSON('/api/v1/workflow/briefs/backfill', { days, end_date: endDate });
}