/**
 * api/settings/core.ts — 设置域 API 子模块 (前端重构 V1 · B9-a, 2026-11-19)
 *
 * 由原 api/settings.ts (847 行) 按章节边界拆分 (B8-c), 本批按业务域合并为 5 个模块;
 * 函数体 / 接口体 / 端点 URL / method / body 逐字保留, 零改写。
 * 聚合出口仍为 ../api/settings (薄 barrel)。
 *
 * 合并来源: overview (2026-11-19: 密钥状态 / 跨端同步段已随四域删除)
 */
import { apiFetch, getJSON } from '../../lib/api';

// ---------------------------------------------------------------------------
// 系统总览
// ---------------------------------------------------------------------------

/** GET /api/health */
export function getHealth<T = unknown>(): Promise<T> {
  return getJSON<T>('/api/health');
}

/** GET /api/stats */
export function getStats<T = unknown>(): Promise<T> {
  return getJSON<T>('/api/stats');
}

/** GET /api/sources/health */
export function getSourcesHealth<T = unknown>(): Promise<T> {
  return getJSON<T>('/api/sources/health');
}

// ---------------------------------------------------------------------------
// 模式 (brief / scan / deep / organize)
// ---------------------------------------------------------------------------

/** GET /api/mode/current */
export function getCurrentMode(): Promise<{ mode?: string | null }> {
  return getJSON<{ mode?: string | null }>('/api/mode/current');
}

/** GET /api/mode/modes */
export function getModes(): Promise<{ modes?: string[] }> {
  return getJSON<{ modes?: string[] }>('/api/mode/modes');
}

/** PUT /api/mode/switch?mode= */
export function switchMode(mode: string): Promise<{ mode?: string }> {
  return apiFetch<{ mode?: string }>(`/api/mode/switch?mode=${encodeURIComponent(mode)}`, {
    method: 'PUT',
  });
}

// ---------------------------------------------------------------------------
// 能力门禁 (feature gates)
// ---------------------------------------------------------------------------

export interface FeatureGate {
  name: string;
  enabled: boolean;
  source: 'default' | 'toml' | 'env';
  effective_scope: 'runtime' | 'startup';
}

/** GET /api/settings/feature-gates */
export function getFeatureGates(): Promise<{ items?: FeatureGate[] }> {
  return getJSON<{ items?: FeatureGate[] }>('/api/settings/feature-gates');
}

/** PUT /api/settings/feature-gates/{name} */
export function putFeatureGate(name: string, enabled: boolean): Promise<{ note?: string }> {
  return apiFetch<{ note?: string }>(`/api/settings/feature-gates/${encodeURIComponent(name)}`, {
    method: 'PUT',
    body: JSON.stringify({ enabled }),
  });
}

// ---------------------------------------------------------------------------
// 引擎运行态 (v0.9.0 V4-2: PRD §3.6 静默失败 #1/#2 的界面出口)
// ---------------------------------------------------------------------------

export interface AgentEngineStatus {
  running?: boolean;
  ok?: boolean;
  pid?: number | null;
  last_error?: string | null;
  token_configured?: boolean;
  entry_exists?: boolean;
  base_url?: string;
  /** feature gate `agent_engine` (控制面: 路由注册 + autostart + job) */
  gate_enabled?: boolean;
  /** config.pi_executor_enabled (执行体二次确认: execution_runner 真实执行) */
  pi_executor_enabled?: boolean;
}

/** GET /api/agent-engine/status */
export function getAgentEngineStatus(): Promise<AgentEngineStatus> {
  return getJSON<AgentEngineStatus>('/api/agent-engine/status');
}
