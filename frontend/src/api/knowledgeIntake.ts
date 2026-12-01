/**
 * v0.8.10 P3 知识沉淀链 API 客户端.
 *
 * 与 backend/api/v1_knowledge_intake_api.py 对齐:
 *   GET  /api/v1/knowledge/intake/candidates
 *   POST /api/v1/knowledge/intake/generate
 *   POST /api/v1/knowledge/intake/generate-batch
 *   GET  /api/v1/knowledge/intake/queue
 */

import type { Knowledge } from './v1';
import { getJSON, postJSON } from '../lib/api';

/** 已确认且尚未沉淀为知识的情报候选 (含四域建议 kind). */
export interface IntakeCandidate {
  id: string;
  intel_domain: string;
  item_type: string;
  anchor_hotspot_id: string;
  summary: string | null;
  confidence: number;
  suggested_kind: string;
  updated_at: string;
}

export interface GenerateIntakeResponse {
  version: string;
  knowledge: Knowledge;
  /** 同一条情报重复点击时 true (返回既有 draft). */
  idempotent: boolean;
}

export function listIntakeCandidates(limit = 20): Promise<{ version: string; items: IntakeCandidate[] }> {
  return getJSON(`/api/v1/knowledge/intake/candidates?limit=${limit}`);
}

export function generateKnowledge(
  intelId: string,
  kind?: string,
): Promise<GenerateIntakeResponse> {
  return postJSON('/api/v1/knowledge/intake/generate', {
    intel_id: intelId,
    ...(kind ? { kind } : {}),
  });
}

export function listIntakeQueue(limit = 50): Promise<{ version: string; items: Knowledge[] }> {
  return getJSON(`/api/v1/knowledge/intake/queue?limit=${limit}`);
}

/** 批量沉淀候选 (≤10 条/次, source_intel_id 幂等锚; DEV-0441)。 */
export interface GenerateIntakeBatchResponse {
  version: string;
  processed: number;
  created: number;
  idempotent: number;
  failed: string[];
}

export function generateKnowledgeBatch(limit = 10): Promise<GenerateIntakeBatchResponse> {
  return postJSON('/api/v1/knowledge/intake/generate-batch', { limit });
}