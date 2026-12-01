/**
 * SuppressedItemsPanel 测试 (v0.8.12 B3 / AC-06) —
 * 覆盖: 按日列表 + decision/judged_by 中文文案 / 「我不同意」回转 (行不消失, 标已回转) /
 * 空态「今日无阻断」/ 500 错误态提示而非白屏。mock global.fetch (对齐同域测试范式)。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { SuppressedItemsPanel } from './SuppressedItemsPanel';

const mockFetch = vi.fn();

function suppression(id: number, over: Partial<Record<string, unknown>> = {}) {
  return {
    id,
    intel_ref: `INTEL${id}`,
    candidate_profiles: ['P1', 'P2'],
    decision: 'no_relevant_profile',
    reason_summary: '学术论文, 与运营无关',
    judged_by: 'literal_fallback',
    reverted: false,
    created_at: '2026-12-01T03:00:00+00:00',
    ...over,
  };
}

type Row = ReturnType<typeof suppression>;

function mockList(items: Row[]) {
  mockFetch.mockImplementation((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (url.startsWith('/api/v1/advice/suppressions') && method === 'GET') {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items }),
      });
    }
    const m = url.match(/^\/api\/v1\/advice\/suppressions\/(\d+)\/revert$/);
    if (m && method === 'POST') {
      const row = items.find(it => it.id === Number(m[1])) ?? suppression(Number(m[1]));
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'v1', reverted: true, suppression: { ...row, reverted: true } }),
      });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
  });
}

describe('SuppressedItemsPanel', () => {
  beforeEach(() => {
    mockFetch.mockReset();
    vi.stubGlobal('fetch', mockFetch);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('按日列表渲染: decision 中文文案 + 字面兜底 + 理由 + 我不同意按钮', async () => {
    mockList([suppression(1)]);
    render(<SuppressedItemsPanel />);
    await waitFor(() => expect(screen.getAllByTestId('suppressed-row')).toHaveLength(1));
    expect(screen.getByText('画像均判无关')).toBeInTheDocument();
    expect(screen.getByText(/字面兜底/)).toBeInTheDocument();
    expect(screen.getByText(/学术论文, 与运营无关/)).toBeInTheDocument();
    expect(screen.getByTestId('suppressed-revert')).toHaveTextContent('我不同意');
    expect(mockFetch.mock.calls.some(([u]) => String(u).startsWith('/api/v1/advice/suppressions'))).toBe(true);
  });

  it('no_profile 决策显示「未配置画像」, judged_by=ai 显示 AI', async () => {
    mockList([suppression(2, { decision: 'no_profile', judged_by: 'ai', reason_summary: null, candidate_profiles: [] })]);
    render(<SuppressedItemsPanel />);
    await waitFor(() => expect(screen.getAllByTestId('suppressed-row')).toHaveLength(1));
    expect(screen.getByText('未配置画像')).toBeInTheDocument();
    expect(screen.getByText(/· AI ·/)).toBeInTheDocument();
  });

  it('回转: POST revert 后行标「已回转」保留 (审计留行), 不消失', async () => {
    mockList([suppression(3)]);
    render(<SuppressedItemsPanel />);
    await waitFor(() => expect(screen.getAllByTestId('suppressed-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('suppressed-revert'));
    await waitFor(() => expect(screen.getByTestId('suppressed-reverted')).toBeInTheDocument());
    expect(screen.getAllByTestId('suppressed-row')).toHaveLength(1);
    expect(screen.getByTestId('suppressed-revert')).toBeDisabled();
    const post = mockFetch.mock.calls.find(([u, init]) =>
      String(u) === '/api/v1/advice/suppressions/3/revert' && init?.method === 'POST');
    expect(post).toBeTruthy();
  });

  it('空态: 今日无阻断文案', async () => {
    mockList([]);
    render(<SuppressedItemsPanel />);
    await waitFor(() => expect(screen.getByTestId('suppressed-empty')).toHaveTextContent('今日无阻断'));
  });

  it('错误态: 500 时提示而非白屏, 页面骨架仍在', async () => {
    mockFetch.mockImplementation(() => Promise.resolve({
      ok: false, status: 500, json: () => Promise.resolve({ message: 'db locked' }),
    }));
    render(<SuppressedItemsPanel />);
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('已挡条目不可用'));
    expect(screen.getByRole('alert')).toHaveTextContent('db locked');
    expect(screen.getByTestId('suppressed-panel')).toBeInTheDocument();
  });
});
