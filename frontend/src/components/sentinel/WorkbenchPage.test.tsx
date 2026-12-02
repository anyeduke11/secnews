/**
 * WorkbenchPage colocated 测试 (B4 /work 落地页, NAV3)。
 * 意图: 落地页是导航聚合而非新数据面 — 能力卡全部指向既有路由 (零新增 API);
 * 建议摘要/增量摘要消费 draft 列表与 knowledge since 投影; 接口失败页面不崩。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { WorkbenchPage } from './WorkbenchPage';

function makeFetch(opts: { advice?: unknown; fail?: (url: string) => boolean } = {}) {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (opts.fail?.(url)) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) } as Response);
    }
    if (url.startsWith('/api/v1/workbench/kpi')) {
      // B4.1 决策 KPI 区块数据源 (一日有样本, 断言渲染口径)
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
        items: [{
          date: '2026-12-01', entries_judged: 5, drafts_created: 2, suppressions_created: 3,
          k1: { value: 0.4, numerator: 2, denominator: 5, case_entries: 1, suppressed_ai_entries: 1 },
          k2: { value: 0.4, numerator: 2, denominator: 5 },
          k3: { value: 0.7, overall: 0.28, with_advice: 0.7, numerator: 1.4, denominator: 2, judged_entries: 5 },
          k4: { value: 0.2, numerator: 1, denominator: 5, auto_excluded: 1 },
          k5: { value: 1, numerator: 3, denominator: 3, reverted_rows: 0 },
        }],
        notes: { k1: 'K1 口径', harness: 'ablation_workbench' },
      }) } as Response);
    }
    if (url.startsWith('/api/v1/advice/suppressions')) {
      // B3 已挡条目区块数据源 (须先于 /api/v1/advice 泛分支匹配)
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ date: '2026-12-01', items: [] }) } as Response);
    }
    if (url.startsWith('/api/v1/advice')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(opts.advice ?? {
          items: [{
            id: 'a1', intel_ref: 'i1', advice_type: 'detection',
            body: { items: ['新增钓鱼域名检测规则'] },
            status: 'draft', match_score: 0.77, created_at: '2026-11-30T00:00:00Z',
          }],
          total: 1, counts: { draft: 1, confirmed: 0, dismissed: 0 },
        }),
      } as Response);
    }
    if (url.startsWith('/api/knowledge/items')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 42 }) } as Response);
    }
    if (url.startsWith('/api/hotspots')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ total: 5 }) } as Response);
    }
    if (url.startsWith('/api/sources/health')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ sources: [{ category: 'security', source_name: 'FreeBuf', status: 'active' }] }),
      } as Response);
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

const render_ = () => render(<MemoryRouter><WorkbenchPage /></MemoryRouter>);

describe('WorkbenchPage — /work 落地页', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', makeFetch());
    try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  });
  afterEach(() => vi.unstubAllGlobals());

  it('能力卡渲染 (全部指向既有路由, 零新增 API) + 增量摘要来自 knowledge since', async () => {
    const { container } = render_();
    await waitFor(() => expect(screen.getByText('行动队列')).toBeInTheDocument());

    const cards = container.querySelectorAll('.wb-card');
    expect(cards.length).toBeGreaterThanOrEqual(8);
    const hrefs = [...cards].map(c => c.getAttribute('href'));
    for (const to of ['/knowledge', '/action', '/action/overview', '/action/console', '/report']) {
      expect(hrefs).toContain(to);
    }
    // 增量摘要: /api/knowledge/items?since → total=42
    expect(screen.getByText(/近 7 日新增知识 42 条/)).toBeInTheDocument();
  });

  it('近期建议摘要渲染 headline + 待确认计数', async () => {
    render_();
    await waitFor(() => expect(screen.getByText('新增钓鱼域名检测规则')).toBeInTheDocument());
    expect(screen.getByText(/待确认建议 1/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /检测/ })).toHaveAttribute('href', '/action');
  });

  it('advice 为空 → 空态文案, 不渲染假建议', async () => {
    vi.stubGlobal('fetch', makeFetch({
      advice: { items: [], total: 0, counts: { draft: 0, confirmed: 0, dismissed: 0 } },
    }));
    render_();
    await waitFor(() => expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument());
    expect(screen.getByText('行动队列')).toBeInTheDocument();
  });

  it('advice 接口失败 → 页面不崩, 能力卡仍在', async () => {
    vi.stubGlobal('fetch', makeFetch({ fail: url => url.startsWith('/api/v1/advice') }));
    render_();
    await waitFor(() => expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument());
    expect(screen.getByText('行动队列')).toBeInTheDocument();
  });

  it('B3 已挡条目区块挂载于 /work (NAV3 能力区块, 非新一级菜单)', async () => {
    render_();
    await waitFor(() => expect(screen.getByTestId('suppressed-panel')).toBeInTheDocument());
    expect(screen.getByText('已挡条目')).toBeInTheDocument();
  });

  it('B4.1 决策 KPI 区块挂载于 /work 并渲染日粒度样本 (AC-15)', async () => {
    render_();
    await waitFor(() => expect(screen.getByTestId('kpi-panel')).toBeInTheDocument());
    const row = await screen.findByTestId('kpi-row');
    expect(row).toHaveTextContent('2026-12-01');
    expect(row).toHaveTextContent('40.0%'); // K1/K2 (5 判定条目分子 2)
    expect(row).toHaveTextContent('0.70');  // K3 with_advice 主列口径
    expect(row).toHaveTextContent('100.0%'); // K5
  });

  it('NAV3 壳: 工作台 tab 高亮 (R4 只并导航层)', async () => {
    const { container } = render_();
    await waitFor(() => expect(container.querySelector('.navitem.active')).not.toBeNull());
    expect(container.querySelector('.navitem.active')).toHaveTextContent('工作台');
  });
});
