/**
 * 资讯准入闸门 / 分阶段加工 API 客户端 — 对齐 backend/api/intel_gate_api.py (DEV-0532)。
 *
 * 路径前缀 /api/intel-gate:
 *   GET  /status           各状态计数
 *   GET  /items            按状态列条目 (结构化 payload 已解析)
 *   POST /run              手动跑一批 (开发/验收)
 *   POST /items/{id}/retry 重置单条
 *
 * 人话映射在前端做 (见 STAGE_LABEL): 后端只暴露技术状态, 界面不出现内部词。
 */

import { getJSON, postJSON } from '../lib/api';

export type GateStatus = 'pending' | 'allowed' | 'rejected' | 'error';
export type EnrichStatus = 'pending' | 'processing' | 'ready' | 'partial' | 'failed';

export interface GateCounts {
  pending: number;
  allowed: number;
  rejected: number;
  error: number;
  /** 超出自动调度窗口 (7 天) 的待判存量: 只能手动清仓, 会真实产生调用费用 */
  backlog?: number;
}

export interface EnrichCounts {
  pending: number;
  processing: number;
  ready: number;
  partial: number;
  failed: number;
}

export interface GateStatusResponse {
  version: string;
  gate: GateCounts;
  enrich: EnrichCounts;
}

export interface EnrichPayload {
  title_zh?: string;
  summary?: string;
  key_points?: string[];
  topic?: string;
  severity?: string;
  entities?: Record<string, string[]>;
  tags?: string[];
  confidence?: number;
}

export interface IntelGateItem {
  id: string;
  title: string;
  source: string;
  url: string;
  published_at: string;
  gate_status: GateStatus;
  gate_verdict: string | null;
  gate_reason: string | null;
  gate_role_fit: number | null;
  gate_topic: string | null;
  enrich_status: EnrichStatus;
  enrich_payload: EnrichPayload | null;
  enrich_brief: string | null;
  enrich_errors: Record<string, string> | null;
}

export interface IntelGateItemsResponse {
  version: string;
  items: IntelGateItem[];
  count: number;
}

export interface GateRunResponse {
  version: string;
  gate: {
    claimed: number; allowed: number; rejected: number; error: number;
    /** 1 = 有另一批次在跑, 本次让行 (区别于「队列真空」) */
    skipped?: number;
  };
  enrich: {
    claimed: number; ready: number; partial: number; failed: number;
    skipped?: number;
  };
}

/** 技术状态 → 人话 (界面只用这个) */
export const STAGE_LABEL: Record<string, string> = {
  pending: '待判别',
  error: '待判别',
  rejected: '已筛除',
  allowed: '已入选',
  processing: '加工中',
  ready: '已成型',
  partial: '已成型 (部分)',
  failed: '加工失败',
};

export function stageLabel(item: Pick<IntelGateItem, 'gate_status' | 'enrich_status'>): string {
  if (item.gate_status === 'allowed') return STAGE_LABEL[item.enrich_status] ?? '已入选';
  return STAGE_LABEL[item.gate_status] ?? '待判别';
}

export function getGateStatus(): Promise<GateStatusResponse> {
  return getJSON<GateStatusResponse>('/api/intel-gate/status');
}

export function listGateItems(params: {
  gate_status?: GateStatus;
  enrich_status?: EnrichStatus;
  limit?: number;
} = {}): Promise<IntelGateItemsResponse> {
  const q = new URLSearchParams();
  if (params.gate_status) q.set('gate_status', params.gate_status);
  if (params.enrich_status) q.set('enrich_status', params.enrich_status);
  if (params.limit) q.set('limit', String(params.limit));
  const qs = q.toString();
  return getJSON<IntelGateItemsResponse>(`/api/intel-gate/items${qs ? `?${qs}` : ''}`);
}

export function runGateBatch(
  opts: { gate_limit?: number; enrich_limit?: number; window_hours?: number } = {},
): Promise<GateRunResponse> {
  return postJSON<GateRunResponse>('/api/intel-gate/run', opts);
}

export function retryGateItem(id: string): Promise<{ version: string; status: string }> {
  return postJSON(`/api/intel-gate/items/${encodeURIComponent(id)}/retry`, {});
}
