import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  buildNavPayload,
  sendNavEvents,
  trackNav,
  NAV_ENDPOINT,
} from './navTrack';

describe('buildNavPayload (纯函数归一)', () => {
  it('保留 event 与显式字段', () => {
    const p = buildNavPayload('card_click', {
      path: '/knowledge',
      ref_path: '/',
      layer: 'knowledge',
      target: 'card:a',
      meta: { intel_id: 'i1', relevance_score: 0.8 },
    });
    expect(p).toEqual({
      event: 'card_click',
      path: '/knowledge',
      ref_path: '/',
      layer: 'knowledge',
      target: 'card:a',
      meta: { intel_id: 'i1', relevance_score: 0.8 },
    });
  });

  it('缺省 path 取当前路由, 不下发 undefined 字段', () => {
    const p = buildNavPayload('page_view');
    expect(p.event).toBe('page_view');
    expect(p.path).toBe('/'); // jsdom location.pathname
    expect('layer' in p).toBe(false);
    expect('meta' in p).toBe(false);
  });
});

describe('sendNavEvents (fire-and-forget 网络)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('sendBeacon 可用时优先, 携带 application/json Blob', () => {
    const beacon = vi.fn((_url: string, _blob: Blob) => true);
    Object.defineProperty(navigator, 'sendBeacon', { value: beacon, configurable: true });
    const fetchSpy = vi.fn((_url: string, _init: RequestInit) => Promise.resolve({ ok: true } as Response));
    vi.stubGlobal('fetch', fetchSpy);

    sendNavEvents([buildNavPayload('page_view', { path: '/', layer: 'home' })]);

    expect(beacon).toHaveBeenCalledTimes(1);
    const [url, blob] = beacon.mock.calls[0];
    expect(url).toBe(NAV_ENDPOINT);
    expect((blob as Blob).type).toBe('application/json');
    // 未回落到 fetch
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('sendBeacon 缺失时回落 fetch keepalive', () => {
    Object.defineProperty(navigator, 'sendBeacon', { value: undefined, configurable: true });
    const fetchSpy = vi.fn((_url: string, _init: RequestInit) => Promise.resolve({ ok: true } as Response));
    vi.stubGlobal('fetch', fetchSpy);

    sendNavEvents([buildNavPayload('chip_click', { path: '/', target: 'chip:x' })]);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe(NAV_ENDPOINT);
    expect(init.method).toBe('POST');
    expect(init.keepalive).toBe(true);
  });

  it('sendBeacon 返回 false 时仍回落 fetch', () => {
    Object.defineProperty(navigator, 'sendBeacon', { value: () => false, configurable: true });
    const fetchSpy = vi.fn(() => Promise.resolve({ ok: true }));
    vi.stubGlobal('fetch', fetchSpy);

    sendNavEvents([buildNavPayload('page_view')]);

    expect(fetchSpy).toHaveBeenCalledTimes(1);
  });

  it('两条通道都失败时静默 (不抛错)', () => {
    Object.defineProperty(navigator, 'sendBeacon', {
      value: () => {
        throw new Error('beacon down');
      },
      configurable: true,
    });
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('net down'))));

    expect(() => sendNavEvents([buildNavPayload('page_view')])).not.toThrow();
  });

  it('空批次不发网络', () => {
    const beacon = vi.fn(() => true);
    Object.defineProperty(navigator, 'sendBeacon', { value: beacon, configurable: true });
    sendNavEvents([]);
    expect(beacon).not.toHaveBeenCalled();
  });
});

describe('trackNav (生产入口)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('测试环境 (MODE=test) 禁发: 不触碰任何网络', () => {
    const beacon = vi.fn(() => true);
    Object.defineProperty(navigator, 'sendBeacon', { value: beacon, configurable: true });
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);

    trackNav('page_view', { path: '/knowledge' });

    // spec §7: 测试环境禁发 —— 这是导航埋点不污染单测的契约
    expect(beacon).not.toHaveBeenCalled();
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
