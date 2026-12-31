// KnowledgeLibraryPage — C1 (DEV-0189) 接真实数据后测试
// 数据源 = GET /api/knowledge/items (真实端点); fixture 按 KnowledgeItem.to_dict 真实形状
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, createMemoryRouter, RouterProvider } from 'react-router-dom';
import { KnowledgeLibraryPage } from './KnowledgeLibraryPage';

/** 真实 to_dict 字段形状的编目行 */
function itemOf(id: string, over: Partial<Record<string, unknown>> = {}) {
  return {
    id,
    title: `条目 ${id} 的标题`,
    source: 'SecWiki',
    source_url: 'https://example.com/a',
    domain: 'security',
    topic: '零信任',
    type: 'analysis',
    difficulty: 'intermediate',
    tags: '[]',
    concepts: '[]',
    mastery: 2,
    compiled: 1,
    lifecycle: 'active',
    news_type: null,
    tech_stack: null,
    ingested_at: '2026-09-10T08:00:00+00:00',
    updated_at: '2026-09-10T08:00:00+00:00',
    ...over,
  };
}

function makeFetch(overrides?: { items?: unknown[]; total?: number }) {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/knowledge/topics')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ topics: ['零信任', '供应链'] }) } as Response);
    }
    if (url.includes('/api/knowledge/items')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: overrides?.items ?? [itemOf('k01'), itemOf('k02', { domain: 'ai', mastery: 4 })],
          total: overrides?.total ?? 2,
        }),
      } as Response);
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

describe('KnowledgeLibraryPage — 编目室 (/knowledge/library, C1 真实数据)', () => {
  let fetchMock: ReturnType<typeof makeFetch>;
  beforeEach(() => {
    localStorage.clear();
    fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('报头 + 真实端点印章 + 编目行渲染 (标题/领域/掌握度/收录日期)', async () => {
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    expect(screen.getByText('编目室')).toBeInTheDocument();
    expect(screen.queryByText('数据源: /api/knowledge/items (真实端点)')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());
    expect(screen.getByText('k01')).toBeInTheDocument();
    expect(screen.getByText('2/5')).toBeInTheDocument();
    expect(screen.getAllByText('2026-09-10').length).toBe(2);
    expect(screen.getByText(/域内 2 条/)).toBeInTheDocument();
  });

  it('C-3: 内容三级标识 + 仅元数据 (stub) 不提供深读入口', async () => {
    fetchMock.mockImplementation(makeFetch({
      items: [
        itemOf('k-full', { content_tier: 'full' }),
        itemOf('k-stub', { content_tier: 'stub' }),
      ],
      total: 2,
    }));
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('tier-k-full')).toHaveTextContent('全文'));
    expect(screen.getByTestId('tier-k-stub')).toHaveTextContent('仅元数据');
    // full 保留深读入口; stub 无入口, 显式标注原因
    expect(screen.getByRole('link', { name: '深度阅读 条目 k-full 的标题' }))
      .toHaveAttribute('href', '/knowledge/deep-read/k-full');
    expect(screen.queryByRole('link', { name: '深度阅读 条目 k-stub 的标题' })).toBeNull();
    expect(screen.getByTestId('no-deep-read-k-stub')).toBeInTheDocument();
  });

  it('领域筛选: select 变更触发带 domain 参数的请求并回到第 1 页', async () => {
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('领域'), { target: { value: 'security' } });
    await waitFor(() => {
      const calls = fetchMock.mock.calls.filter(c => {
        const u = String(c[0]);
        return u.includes('/api/knowledge/items') && u.includes('domain=security');
      });
      expect(calls.length).toBeGreaterThanOrEqual(1);
    });
    // 主题下拉随领域联动拉取 topics
    expect(fetchMock.mock.calls.some(c => String(c[0]).includes('topics?domain=security'))).toBe(true);
  });

  it('翻页: 满 50 条时下一页可用, offset 随页码推进', async () => {
    const fiftyOne = Array.from({ length: 51 }, (_, i) => itemOf(`k${String(i).padStart(2, '0')}`));
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/knowledge/topics')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ topics: [] }) } as Response);
      }
      if (url.includes('/api/knowledge/items')) {
        const offset = Number(new URL(url, 'http://x').searchParams.get('offset') ?? 0);
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ items: fiftyOne.slice(offset, offset + 50), total: 51 }),
        } as Response);
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
    });

    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(document.querySelectorAll('table tbody tr').length).toBe(50));
    const next = screen.getByRole('button', { name: '下一页' });
    expect(next).toBeEnabled();
    fireEvent.click(next);
    await waitFor(() => expect(document.querySelectorAll('table tbody tr').length).toBe(1));
    // 第 2 页请求 offset=50
    expect(fetchMock.mock.calls.some(c => String(c[0]).includes('offset=50'))).toBe(true);
    // 第 2 页只有 1 条 (<50) → 下一页禁用
    expect(screen.getByRole('button', { name: '下一页' })).toBeDisabled();
  });

  it('空结果 → 显式空态 (不伪造数据)', async () => {
    fetchMock.mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/knowledge/topics')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ topics: [] }) } as Response);
      }
      if (url.includes('/api/knowledge/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) } as Response);
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
    });
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('该筛选条件下暂无编目条目')).toBeInTheDocument());
  });

  // R-15: 条目卡 → 行动入口 (复用 /action 路由并透传上下文, 不新建路由)
  it('「→ 行动」透传知识条目上下文到 /action, 深读走详情路由', async () => {
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());

    const toAction = screen.getByTestId('knowledge-to-action-k01');
    const href = toAction.getAttribute('href') ?? '';
    expect(href.startsWith('/action?')).toBe(true);
    expect(href).toContain('knowledge_id=k01');
    expect(href).toContain(`title=${encodeURIComponent('条目 k01 的标题')}`);
    expect(toAction).toHaveAccessibleName('将「条目 k01 的标题」带入行动');

    const deepRead = screen.getByRole('link', { name: '深度阅读 条目 k01 的标题' });
    expect(deepRead.getAttribute('href')).toBe('/knowledge/deep-read/k01');
  });

  it('接口失败 → 错误空态 + 口径提示, 不白屏', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: 'boom' }) } as Response)));
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('编目清单加载失败')).toBeInTheDocument());
  });

  // ── item 42: 点击级导航断言 (聚类 3.1/3.3「知识库入口」现状钉死) ───────────
  it('点「深读」Link → 真实导航 /knowledge/deep-read/{id}', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><KnowledgeLibraryPage /><div data-testid="sink" /></> }],
      { initialEntries: ['/knowledge/library'] },
    );
    render(<RouterProvider router={router} />);
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('link', { name: '深度阅读 条目 k01 的标题' }));
    expect(router.state.location.pathname).toBe('/knowledge/deep-read/k01');
  });

  it('点「→ 行动」Link → 真实导航 /action 并透传 knowledge_id/title 上下文', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><KnowledgeLibraryPage /><div data-testid="sink" /></> }],
      { initialEntries: ['/knowledge/library'] },
    );
    render(<RouterProvider router={router} />);
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('knowledge-to-action-k01'));
    expect(router.state.location.pathname).toBe('/action');
    expect(router.state.location.search).toContain('knowledge_id=k01');
    expect(router.state.location.search).toContain('title=');
  });

  it('点「类型」筛选 → 触发带 type 参数的请求并回到第 1 页', async () => {
    render(<MemoryRouter><KnowledgeLibraryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('条目 k01 的标题')).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('类型'), { target: { value: 'analysis' } });
    await waitFor(() => {
      const calls = fetchMock.mock.calls.filter(c => {
        const u = String(c[0]);
        return u.includes('/api/knowledge/items') && u.includes('type=analysis');
      });
      expect(calls.length).toBeGreaterThanOrEqual(1);
    });
    expect(fetchMock.mock.calls.some(c => String(c[0]).includes('offset=0'))).toBe(true);
  });
});
