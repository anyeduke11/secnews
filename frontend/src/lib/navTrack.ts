/**
 * v0.8.11 B3 导航效率埋点上报 (lib/navTrack)。
 *
 * 契约 (V0.8.11_PLAN §7):
 *   - 纯 TS, **不得 import react** (frontend/src/AGENTS.md lib/ 规则)。
 *   - fire-and-forget: sendBeacon 优先 (页面卸载也能送达), 回落 fetch
 *     keepalive; 任何失败静默吞掉, 绝不抛错影响调用方。
 *   - 测试环境禁发: trackNav 在 vitest (MODE=test) 下直接 no-op;
 *     buildNavPayload / sendNavEvents 仍可在单测里直接驱动。
 *
 * 事件四类 (page_view / chip_click / tab_click / card_click) 与后端
 * nav_events CHECK 对齐; layer/menu 与 target/chip 落 meta。
 */

export type NavEventKind = 'page_view' | 'chip_click' | 'tab_click' | 'card_click';

export interface NavTrackFields {
  /** 导航层 / 菜单标识 (NAV3 三菜单 data|work|settings; knowledge/action 为 work 兼容别名)。 */
  layer?: string;
  /** 点击目标 (chip / tab / card 的稳定标识)。 */
  target?: string;
  /** 当前路由 path (默认取 location.pathname)。 */
  path?: string;
  /** 来源路由 path (默认取 document.referrer 派生)。 */
  ref_path?: string;
  /** 附加结构化字段 (card_click 带 intel_id / advice_id / relevance_score 等)。 */
  meta?: Record<string, unknown>;
}

export interface NavEventPayload {
  event: NavEventKind;
  path?: string;
  ref_path?: string;
  layer?: string;
  target?: string;
  meta?: Record<string, unknown>;
}

export const NAV_ENDPOINT = '/api/v1/nav/events';

/** 归一单条埋点 (填充默认 path / ref_path), 纯函数可测。 */
export function buildNavPayload(
  event: NavEventKind,
  fields: NavTrackFields = {},
): NavEventPayload {
  const payload: NavEventPayload = { event };
  const path = fields.path ?? currentPath();
  const ref = fields.ref_path ?? currentRef();
  if (path) payload.path = path;
  if (ref) payload.ref_path = ref;
  if (fields.layer) payload.layer = fields.layer;
  if (fields.target) payload.target = fields.target;
  if (fields.meta) payload.meta = fields.meta;
  return payload;
}

/** 实际发送一批埋点 (无环境门禁, 单测可直接驱动 sendBeacon / fetch)。 */
export function sendNavEvents(events: NavEventPayload[]): void {
  if (!events.length) return;
  const body = JSON.stringify({ events });
  if (trySendBeacon(body)) return;
  tryFetchKeepalive(body);
}

/**
 * 上报一条导航埋点 (生产入口)。测试环境直接返回, 不发网络。
 * 永不抛错。
 */
export function trackNav(event: NavEventKind, fields: NavTrackFields = {}): void {
  if (isTestEnv()) return;
  try {
    sendNavEvents([buildNavPayload(event, fields)]);
  } catch {
    /* fire-and-forget: 静默 */
  }
}

// ---------------------------------------------------------------------------
// internals
// ---------------------------------------------------------------------------

function isTestEnv(): boolean {
  try {
    const env = (import.meta as unknown as { env?: { MODE?: string } }).env;
    return env?.MODE === 'test';
  } catch {
    return false;
  }
}

function currentPath(): string {
  return typeof location !== 'undefined' ? location.pathname : '';
}

function currentRef(): string {
  if (typeof document === 'undefined' || !document.referrer) return '';
  try {
    return new URL(document.referrer).pathname;
  } catch {
    return '';
  }
}

function trySendBeacon(body: string): boolean {
  try {
    if (typeof navigator === 'undefined' || typeof navigator.sendBeacon !== 'function') {
      return false;
    }
    const blob = new Blob([body], { type: 'application/json' });
    return navigator.sendBeacon(NAV_ENDPOINT, blob);
  } catch {
    return false;
  }
}

function tryFetchKeepalive(body: string): void {
  try {
    if (typeof fetch !== 'function') return;
    void fetch(NAV_ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    }).catch(() => {
      /* 静默 */
    });
  } catch {
    /* 静默 */
  }
}
