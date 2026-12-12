/**
 * v0.8.10 P2 情报链 API 客户端 — 对齐 backend/api/intel_api.py。
 *
 * 路径前缀 /api/intel; 列表返回 {version, items, counts}, 变更返回 {version, item}。
 * 复用 lib/api 统一封装 (getJSON / postJSON / apiFetch), 错误透传后端 message。
 */

import { apiFetch, getJSON, postJSON } from '../lib/api';

export type IntelDomain =
  | 'compliance_regulatory'
  | 'security_tech'
  | 'vulnerability'
  | 'threat_intel'
  | 'other';

export type IntelItemStatus = 'draft' | 'confirmed' | 'rejected' | 'archived';

export interface IntelItem {
  id: string;
  intel_domain: IntelDomain;
  item_type: Exclude<IntelDomain, 'other'>;
  anchor_hotspot_id: string;
  hotspot_ids: string[];
  signal_ref: string | null;
  payload: Record<string, unknown>;
  confidence: number;
  match_score: number;
  match_reasons: string[];
  status: IntelItemStatus;
  created_by: 'agent' | 'human';
  reject_reason: string | null;
  /** v0.11.0 FR-4: 确认来源留痕 (auto=高置信自动确认 / human=人工 / null=存量行) */
  status_source?: 'auto' | 'human' | null;
  created_at: string;
  updated_at: string;
}

export interface IntelListResponse {
  version: string;
  items: IntelItem[];
  /** status → domain → count */
  counts: Record<string, Record<string, number>>;
}

export interface IntelItemResponse {
  version: string;
  item: IntelItem;
}

export interface ListIntelParams {
  status?: IntelItemStatus;
  intel_domain?: string;
  limit?: number;
  offset?: number;
}

function buildQuery(params: Record<string, string | number | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') qs.set(key, String(value));
  }
  const text = qs.toString();
  return text ? `?${text}` : '';
}

export function listItems(params: ListIntelParams = {}): Promise<IntelListResponse> {
  return getJSON<IntelListResponse>(`/api/intel/items${buildQuery({ ...params })}`);
}

export function confirmItem(id: string): Promise<IntelItemResponse> {
  return postJSON<IntelItemResponse>(`/api/intel/items/${encodeURIComponent(id)}/confirm`, {});
}

export function rejectItem(id: string, reason?: string): Promise<IntelItemResponse> {
  return postJSON<IntelItemResponse>(`/api/intel/items/${encodeURIComponent(id)}/reject`, {
    reason: reason ?? undefined,
  });
}

export type BatchDispositionAction = 'confirm' | 'reject' | 'archive' | 'revert';

export interface BatchDispositionResult {
  id: string;
  ok: boolean;
  error?: string;
}

export interface BatchDispositionResponse {
  version: string;
  action: BatchDispositionAction;
  ok_count: number;
  fail_count: number;
  results: BatchDispositionResult[];
}

/** v0.11.0 FR-4 批量研判处置 (≤50 条/次, 逐条留痕; source 恒 human)。 */
export function batchDisposition(
  ids: string[], action: BatchDispositionAction, reason?: string,
): Promise<BatchDispositionResponse> {
  return postJSON<BatchDispositionResponse>('/api/intel/items/batch', {
    ids, action, reason: reason ?? undefined,
  });
}

export function patchItem(id: string, payload: Record<string, unknown>): Promise<IntelItemResponse> {
  return apiFetch<IntelItemResponse>(`/api/intel/items/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify({ payload }),
  });
}