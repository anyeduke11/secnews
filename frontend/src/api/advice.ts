/**
 * v0.8.10 P4 场景化建议 API 客户端 — 对齐 backend/api/advice_api.py。
 *
 * 路径前缀 /api/v1/advice; 列表返回 {version, items, counts},
 * 变更返回 {version, advice} / {version, items, failed}。
 * 复用 lib/api 统一封装, 错误透传后端 message。
 */

import { getJSON, postJSON } from '../lib/api';

export type AdviceType = 'protection' | 'detection' | 'emergency';
export type AdviceStatus = 'draft' | 'confirmed' | 'dismissed';

/** 三类建议正文 — 每类一个区块 (items + rationale + 风险标注) */
export interface AdviceBody {
  type: AdviceType;
  items: string[];
  rationale: string | null;
  /** 服务端确定性风险标注 (detection=AI 草稿需验证 / emergency=仅限授权环境) */
  notice?: string | null;
}

export interface AdviceDraft {
  id: string;
  profile_ref: string;
  intel_ref: string;
  knowledge_refs: string[];
  advice_type: AdviceType;
  body: AdviceBody;
  match_score: number;
  status: AdviceStatus;
  case_id: string | null;
  created_at: string;
  updated_at: string;
  allowed_actions: string[];
}

export interface AdviceListResponse {
  version: string;
  items: AdviceDraft[];
  /** "status:type" → count */
  counts: Record<string, number>;
}

export interface AdviceResponse {
  version: string;
  advice: AdviceDraft;
}

export interface GenerateAdviceResponse {
  version: string;
  items: AdviceDraft[];
  failed: boolean;
}

export interface ListAdviceParams {
  status?: AdviceStatus;
  advice_type?: AdviceType;
  profile_ref?: string;
  intel_ref?: string;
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

export function listAdvice(params: ListAdviceParams = {}): Promise<AdviceListResponse> {
  return getJSON<AdviceListResponse>(`/api/v1/advice${buildQuery({ ...params })}`);
}

export function generateAdvice(
  intelRef: string,
  profileRef?: string,
): Promise<GenerateAdviceResponse> {
  return postJSON<GenerateAdviceResponse>('/api/v1/advice/generate', {
    intel_ref: intelRef,
    profile_ref: profileRef,
  });
}

export function confirmAdvice(id: string): Promise<AdviceResponse> {
  return postJSON<AdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/confirm`, {});
}

export function dismissAdvice(id: string): Promise<AdviceResponse> {
  return postJSON<AdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/dismiss`, {});
}

export function escalateAdvice(id: string): Promise<AdviceResponse> {
  return postJSON<AdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/escalate`, {});
}