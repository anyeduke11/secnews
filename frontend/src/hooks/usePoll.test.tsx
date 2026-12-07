/**
 * usePoll 单测 (v0.9.0 R3 D-2, DEV-0515)
 *
 * 覆盖验收口径「轮询加 visibilityState 门控」:
 *   hidden 停表零请求 / visible 恢复续表 / immediate 补跑 /
 *   intervalMs=null 暂停 / fn 闭包保鲜不换表。
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderHook } from '@testing-library/react';
import { isPollable, usePoll } from './usePoll';

/** 覆写 jsdom document.hidden 并广播 visibilitychange (与真实浏览器行为一致) */
function setHidden(hidden: boolean, dispatch = true) {
  Object.defineProperty(document, 'hidden', { value: hidden, configurable: true });
  if (dispatch) document.dispatchEvent(new Event('visibilitychange'));
}

beforeEach(() => {
  vi.useFakeTimers();
  setHidden(false, false);
});

afterEach(() => {
  vi.useRealTimers();
  Reflect.deleteProperty(document, 'hidden'); // 还原 jsdom 原型默认值
});

describe('isPollable', () => {
  it('visible 时可轮询, hidden 时不可', () => {
    expect(isPollable()).toBe(true);
    setHidden(true, false);
    expect(isPollable()).toBe(false);
  });
});

describe('usePoll', () => {
  it('默认纯定时: 挂载不立即跑, 到 intervalMs 才 tick', () => {
    const fn = vi.fn();
    renderHook(() => usePoll(fn, 1000));
    expect(fn).not.toHaveBeenCalled();
    vi.advanceTimersByTime(3000);
    expect(fn).toHaveBeenCalledTimes(3);
  });

  it('immediate=true: 挂载立即补跑一次再进定时', () => {
    const fn = vi.fn();
    renderHook(() => usePoll(fn, 1000, { immediate: true }));
    expect(fn).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(2000);
    expect(fn).toHaveBeenCalledTimes(3);
  });

  it('hidden 停表: 切到后台后不再发任何 tick', () => {
    const fn = vi.fn();
    renderHook(() => usePoll(fn, 1000));
    setHidden(true);
    vi.advanceTimersByTime(10_000);
    expect(fn).not.toHaveBeenCalled();
  });

  it('恢复 visible 续表; immediate=true 时回前台立即补跑一次', () => {
    const fn = vi.fn();
    renderHook(() => usePoll(fn, 1000, { immediate: true }));
    expect(fn).toHaveBeenCalledTimes(1); // mount

    setHidden(true);
    vi.advanceTimersByTime(5000);
    expect(fn).toHaveBeenCalledTimes(1); // 后台零请求

    setHidden(false);
    expect(fn).toHaveBeenCalledTimes(2); // 回前台补跑
    vi.advanceTimersByTime(1000);
    expect(fn).toHaveBeenCalledTimes(3); // 且定时器已重建
  });

  it('挂载时已 hidden: 不建定时器, 回前台才启动', () => {
    const fn = vi.fn();
    setHidden(true, false);
    renderHook(() => usePoll(fn, 1000));
    vi.advanceTimersByTime(5000);
    expect(fn).not.toHaveBeenCalled();
    setHidden(false);
    vi.advanceTimersByTime(1000);
    expect(fn).toHaveBeenCalledTimes(1);
  });

  it('intervalMs=null/0 表示暂停: 完全不建定时器', () => {
    const fn = vi.fn();
    renderHook(() => usePoll(fn, null));
    vi.advanceTimersByTime(30_000);
    expect(fn).not.toHaveBeenCalled();
  });

  it('intervalMs 变化时重建定时器 (换周期不叠加)', () => {
    const fn = vi.fn();
    const { rerender } = renderHook(({ ms }) => usePoll(fn, ms), {
      initialProps: { ms: 1000 as number | null },
    });
    rerender({ ms: 2000 });
    vi.advanceTimersByTime(2000);
    expect(fn).toHaveBeenCalledTimes(1); // 只有新周期在跑
    vi.advanceTimersByTime(2000);
    expect(fn).toHaveBeenCalledTimes(2);
  });

  it('fn 闭包保鲜: rerender 换新回调不换定时器、tick 用最新闭包', () => {
    const seen: string[] = [];
    let msg = 'a';
    const { rerender } = renderHook(() => usePoll(() => seen.push(msg), 1000));
    msg = 'b';
    rerender();
    vi.advanceTimersByTime(2000);
    expect(seen).toEqual(['b', 'b']); // 无旧闭包 'a' 混入
  });

  it('unmount 清理定时器, 不再触发', () => {
    const fn = vi.fn();
    const { unmount } = renderHook(() => usePoll(fn, 1000));
    unmount();
    vi.advanceTimersByTime(5000);
    expect(fn).not.toHaveBeenCalled();
  });
});
