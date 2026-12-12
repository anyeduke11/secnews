/**
 * api/settings/security.ts — 设置域 API 子模块 (前端重构 V1 · B9-a, 2026-11-19)
 *
 * 由原 api/settings.ts (847 行) 按章节边界拆分 (B8-c), 本批按业务域合并为 5 个模块;
 * 函数体 / 接口体 / 端点 URL / method / body 逐字保留, 零改写。
 * 聚合出口仍为 ../api/settings (薄 barrel)。
 *
 * 合并来源: proxy (2026-11-19 密钥域退役, secrets 段已删除)
 */
import { apiFetch, getJSON, postJSON } from '../../lib/api';

// ---------------------------------------------------------------------------
// 代理
// ---------------------------------------------------------------------------

export interface ProxyProbeResult {
  ok: boolean;
  status?: number;
  error?: string;
  ms?: number;
}

export interface ProxyTestResult {
  name: string;
  host: string;
  url: string;
  policy: 'proxy' | 'direct';
  direct: ProxyProbeResult;
  proxy: ProxyProbeResult | null;
  ok: boolean;
}

export interface ProxyHealth {
  circuit_open: boolean;
  open_remaining_seconds: number;
  consecutive_failures: number;
  fail_threshold: number;
  open_seconds: number;
  opened_count: number;
  total_failures: number;
  total_successes: number;
  last_error: string;
}

/** GET/PUT /api/proxy/settings 响应 */
export interface ProxySettingsResponse {
  status?: string;
  message?: string;
  settings?: { mode?: string; no_proxy?: string };
  /** 后端内置默认模式 (DEV-0532: 代理默认开启, 前端不再硬编码兜底值) */
  default_mode?: string;
  /** 后端的 AI 出口 (LLM httpx 调用) 是否也纳入代理 (DEV-0532) */
  proxy_covers_ai_egress?: boolean;
  effective_proxy?: string;
  builtin?: { proxy_url?: string };
  health?: ProxyHealth | null;
  detected_system_proxy?: Record<string, string> | null;
}

/** GET /api/proxy/settings */
export function getProxySettings(): Promise<ProxySettingsResponse> {
  return getJSON<ProxySettingsResponse>('/api/proxy/settings');
}

/** PUT /api/proxy/settings */
export function putProxySettings(mode: string, noProxy: string): Promise<ProxySettingsResponse> {
  return apiFetch<ProxySettingsResponse>('/api/proxy/settings', {
    method: 'PUT',
    body: JSON.stringify({ mode, no_proxy: noProxy }),
  });
}

export interface ProxyTestResponse {
  results?: ProxyTestResult[];
  status?: string;
  health?: ProxyHealth;
  summary?: string;
}

/** GET /api/proxy/test */
export function getProxyTest(): Promise<ProxyTestResponse> {
  return getJSON<ProxyTestResponse>('/api/proxy/test');
}

/** POST /api/proxy/health/reset */
export function resetProxyHealth(): Promise<{ health?: ProxyHealth }> {
  return postJSON<{ health?: ProxyHealth }>('/api/proxy/health/reset', undefined);
}
