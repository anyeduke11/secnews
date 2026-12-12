/**
 * 告警 API 客户端 — v0.10.0 FR-7
 *
 * GET  /api/observability/alerts/active  活跃告警 (acked=0, 24h)
 * POST /api/observability/alerts/{id}/ack
 *
 * `detail` 为 JSON 文本（后端原样返回），drill 标记在 detail.drill。
 */

export interface AlertRow {
  id: number;
  level: 'critical' | 'warn' | string;
  metric: string;
  value: number;
  threshold: number;
  window_minutes: number;
  detail: string;
  fired_at: string;
  cooldown_until: string;
}

export interface AlertsResponse {
  items: AlertRow[];
  as_of: string;
}

export function parseAlertDetail(detail: string): Record<string, unknown> {
  try {
    const parsed = JSON.parse(detail || '{}');
    return parsed && typeof parsed === 'object' ? parsed as Record<string, unknown> : {};
  } catch {
    return {};
  }
}

export function isDrillAlert(row: AlertRow): boolean {
  return parseAlertDetail(row.detail).drill === true;
}

export async function listActiveAlerts(signal?: AbortSignal): Promise<AlertsResponse> {
  const res = await fetch('/api/observability/alerts/active', {
    signal: signal ?? AbortSignal.timeout(10000),
  });
  if (!res.ok) throw new Error(`告警读取失败 HTTP ${res.status}`);
  return res.json() as Promise<AlertsResponse>;
}

export async function ackAlert(id: number): Promise<void> {
  const res = await fetch(`/api/observability/alerts/${id}/ack`, { method: 'POST' });
  if (!res.ok) throw new Error(`告警 ack 失败 HTTP ${res.status}`);
}
