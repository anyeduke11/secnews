/**
 * v0.11.0 FR-2 — LLM 健康度 API 客户端 (降级模式一等状态, D17=a)。
 *
 * 单一数据源: GET /api/observability/llm/health (实现见
 * backend/services/observability_llm_health.py + llm_degraded_mode.py)。
 * 全站降级横幅 (shell/DegradedBanner) 与设置页 ProviderHealthPanel 共用本口径,
 * 禁止前端复刻后端判定集 (v0.10.0 R4 双口径教训)。
 */

import { getJSON } from '../lib/api';

export interface DegradedModeStatus {
  /** 一等降级状态: 实时全通道不可用, 或存在未撤销的显式注册 */
  active: boolean;
  available: boolean;
  /** 无确证可用且存在「不可判得」通道: 文案必须说「无法确认」而非断言全断 */
  indeterminate?: boolean;
  usable_providers: string[];
  /** 显式注册记录 (owner 豁免留痕, 可审计) */
  registered: {
    reason: string;
    basis: string;
    registered_at: string;
  } | null;
  checked_at: string;
}

export interface LlmHealthResponse {
  ok: boolean;
  providers?: Record<string, unknown>;
  degraded_mode?: DegradedModeStatus | null;
}

export function fetchLlmHealth(): Promise<LlmHealthResponse> {
  return getJSON<LlmHealthResponse>('/api/observability/llm/health');
}
