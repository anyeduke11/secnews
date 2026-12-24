// frontend/src/shell/DegradedBanner.test.tsx
// v0.11.0 FR-2 (D17=a): 降级横幅一等状态 — 锁定四点:
//  1. degraded_mode.active=true 才渲染, false/缺省不渲染 (不臆测降级);
//  2. 全通道不可用文案 ≠ 部分受限文案 (诚实区分);
//  3. 显式注册 reason 透出 (owner 豁免可审计);
//  4. 「收起」仅本次会话, 不持久化, 新挂载后状态仍在即重现。
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { DegradedBanner } from './DegradedBanner';

const HEALTH = '/api/observability/llm/health';

function mockHealth(degraded: unknown, opts: { ok?: boolean } = {}) {
  // Vitest 4+ 的 vi.fn 返回类型不再与 typeof fetch 结构兼容, 显式断言为 fetch
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith(HEALTH)) {
      return Promise.resolve({
        ok: opts.ok ?? true,
        json: () => Promise.resolve({ ok: true, providers: {}, degraded_mode: degraded }),
      });
    }
    return Promise.resolve({ ok: false, json: () => Promise.resolve({}) });
  }) as unknown as typeof fetch;
}

const ACTIVE_ALL_DOWN = {
  active: true, available: false, usable_providers: [],
  registered: null, checked_at: '2026-12-12T00:00:00+00:00',
};

describe('DegradedBanner', () => {
  beforeEach(() => { vi.useFakeTimers({ shouldAdvanceTime: true }); });
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

  it('active=false 不渲染横幅', async () => {
    global.fetch = mockHealth({ ...ACTIVE_ALL_DOWN, active: false, available: true, usable_providers: ['pi'] });
    render(<DegradedBanner />);
    await waitFor(() => expect(global.fetch).toHaveBeenCalled());
    expect(screen.queryByTestId('ai-degraded-banner')).toBeNull();
  });

  it('degraded_mode 缺省 (旧后端) 不渲染、不报错', async () => {
    global.fetch = mockHealth(undefined);
    render(<DegradedBanner />);
    await waitFor(() => expect(global.fetch).toHaveBeenCalled());
    expect(screen.queryByTestId('ai-degraded-banner')).toBeNull();
  });

  it('全通道不可用: 渲染「无可用模型通道」文案', async () => {
    global.fetch = mockHealth(ACTIVE_ALL_DOWN);
    render(<DegradedBanner />);
    await waitFor(() => expect(screen.getByTestId('ai-degraded-banner')).toBeInTheDocument());
    expect(screen.getByTestId('ai-degraded-banner').textContent).toContain('无可用模型通道');
    expect(screen.getByTestId('ai-degraded-banner')).toHaveAttribute('role', 'status');
  });

  it('indeterminate (判定异常, 不可判得): 文案说「无法确认」不断言全断 (R1-P7)', async () => {
    global.fetch = mockHealth({
      active: true, available: false, indeterminate: true, usable_providers: [],
      registered: null, checked_at: '2026-12-12T00:00:00+00:00',
    });
    render(<DegradedBanner />);
    await waitFor(() => expect(screen.getByTestId('ai-degraded-banner')).toBeInTheDocument());
    const text = screen.getByTestId('ai-degraded-banner').textContent ?? '';
    expect(text).toContain('无法确认');
    expect(text).not.toContain('无可用模型通道');
  });

  it('显式注册 reason 透出 (豁免可审计)', async () => {
    global.fetch = mockHealth({
      ...ACTIVE_ALL_DOWN,
      registered: { reason: 'pi 7日成功率36.8%<80% · owner豁免', basis: 'D17=a', registered_at: 'x' },
    });
    render(<DegradedBanner />);
    await waitFor(() => expect(screen.getByTestId('ai-degraded-banner')).toBeInTheDocument());
    expect(screen.getByTestId('ai-degraded-banner').textContent).toContain('owner豁免');
  });

  it('「收起」本次会话内隐藏, 不持久化到 storage', async () => {
    global.fetch = mockHealth(ACTIVE_ALL_DOWN);
    const { unmount } = render(<DegradedBanner />);
    await waitFor(() => expect(screen.getByTestId('ai-degraded-banner')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('ai-degraded-dismiss'));
    expect(screen.queryByTestId('ai-degraded-banner')).toBeNull();
    expect(localStorage.length).toBe(0); // 无持久化键
    unmount();
    render(<DegradedBanner />); // 重新挂载 (换页) → 状态仍在即重现
    await waitFor(() => expect(screen.getByTestId('ai-degraded-banner')).toBeInTheDocument());
  });
});
