/** /work 真实 API 双 tab 工作台回归 (V9-B4)。 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react';
import { MemoryRouter, createMemoryRouter, RouterProvider } from 'react-router-dom';
import { WorkbenchPage } from './WorkbenchPage';

const BRIEF_BODY = [
  '## 摘要',
  '攻击者正从传统漏洞利用转向身份凭证与供应链入侵。',
  '',
  '## 链路漏斗',
  '- 资讯→情报确认率: 62.5% (5/8)',
].join('\n');

function makeFetch(opts: { advice?: unknown; briefs?: unknown; fail?: (url: string) => boolean } = {}) {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (opts.fail?.(url)) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) } as Response);
    }
    if (url.startsWith('/api/v1/workflow/briefs/generate')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'test', brief: { id: 'wb-1', brief_date: '2026-12-03', period_no: 1, body_md: BRIEF_BODY, stats: {}, status: 'published', source: 'watchdog', created_at: '2026-12-03T03:00:00Z' } }),
      } as Response);
    }
    if (url.startsWith('/api/v1/workflow/briefs')) {
      if (opts.briefs) return Promise.resolve({ ok: true, json: () => Promise.resolve(opts.briefs) } as Response);
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test',
        items: [{
          id: 'wb-1', brief_date: '2026-12-03', period_no: 1, body_md: BRIEF_BODY,
          stats: { funnel: { stages: [{ rate: 0.625, numerator: 5, denominator: 8 }] }, trunk_span_24h: 14 },
          status: 'published', source: 'watchdog', created_at: '2026-12-03T03:00:00Z',
        }],
      }) } as Response);
    }
    if (url.startsWith('/api/v1/workflow/slas')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test', summary: {},
        items: [{ id: 's1', tracked_ref: 'case-1', ref_type: 'case', sla_type: 'first_response', title: '钓鱼告警首响', due_at: '2026-12-05T00:00:00Z', status: 'open', remind_policy: {}, last_reminded_at: null, created_at: '', updated_at: '' }],
      }) } as Response);
    }
    if (url.startsWith('/api/v1/workbench/kpi')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test', days: 7, window: { start: '2026-11-27', end: '2026-12-03' }, items: [],
      }) } as Response);
    }
    if (url.startsWith('/api/v1/advice/suppressions')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ date: '2026-12-03', items: [] }) } as Response);
    }
    if (url.startsWith('/api/v1/advice')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(opts.advice ?? {
          items: [{
            id: 'a1', intel_ref: 'i1', advice_type: 'detection',
            body: { items: ['新增钓鱼域名检测规则', '同步更新 WAF 规则集'] },
            status: 'draft', match_score: 0.77, created_at: '2026-12-02T00:00:00Z',
          }],
          total: 1, counts: { 'draft:detection': 1 },
        }),
      } as Response);
    }
    if (url.startsWith('/api/knowledge/items')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 42 }) } as Response);
    }
    if (url.startsWith('/api/reviews/due')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [{}, {}, {}] }) } as Response);
    }
    if (url.startsWith('/api/metrics/rolling_24h')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ metric_id: 'rolling_24h', value: 7 }) } as Response);
    }
    if (url.startsWith('/api/hotspots')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test', total: 5, time_range: '24h', category: 'all', keyword: '',
        items: [{
          id: 'h1', title: '企业自建大模型网关曝出未授权访问风险', summary: '', source: 'FreeBuf',
          url: '', category: 'security', published_at: '2026-12-03T01:00:00Z',
        }],
        next_cursor: null, category_counts: {}, fetched_at: '',
      }) } as Response);
    }
    // DEV-0532: 准入流水线卡 (计数 + 成型样例)
    if (url.startsWith('/api/intel-gate/status')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test',
        gate: { pending: 4, allowed: 12, rejected: 30, error: 1 },
        enrich: { pending: 2, processing: 1, ready: 8, partial: 1, failed: 0 },
      }) } as Response);
    }
    if (url.startsWith('/api/intel-gate/items')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test', count: 1,
        items: [{
          id: 'h9', title: 'EDK II 固件高危漏洞', source: 'FreeBuf', url: '', published_at: '',
          gate_status: 'allowed', gate_verdict: 'allow', gate_reason: '漏洞情报',
          gate_role_fit: 5, gate_topic: '安全', enrich_status: 'ready',
          enrich_payload: { title_zh: 'EDK II 固件漏洞', summary: '可在启动前接管服务器' },
          enrich_brief: '该漏洞允许攻击者在系统启动前接管服务器。', enrich_errors: null,
        }],
      }) } as Response);
    }
    if (url.startsWith('/api/sources/health')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          sources: [{ category: 'security', source_name: 'FreeBuf', status: 'active' }],
          registered_total: 19, registered_active: 18, registered_stale: 0, registered_dead: 1,
        }),
      } as Response);
    }
    if (url.startsWith('/api/kl/pipeline/stats')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        funnel: [
          { stage: 'kl:raw', count: 12 }, { stage: 'kl:deduped', count: 9 },
          { stage: 'kl:refine', count: 0 }, { stage: 'kl:link', count: 0 },
          { stage: 'kl:structure', count: 0 }, { stage: 'kl:publish', count: 0 },
        ],
        queue: { pending: 0, running: 0, error: 0 },
      }) } as Response);
    }
    void init;
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

const renderPage = () => render(<MemoryRouter><WorkbenchPage /></MemoryRouter>);

describe('WorkbenchPage — /work 真实 V9 双 tab 工作台', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', makeFetch());
    try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  });
  afterEach(() => vi.unstubAllGlobals());

  it('默认今日简报: 真实简报正文 + 期号 + 四步工作流 + 上下文头条', async () => {
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    expect(screen.getByText('攻击者正从传统漏洞利用转向身份凭证与供应链入侵。')).toBeInTheDocument();
    expect(screen.getByText('资讯→情报确认率: 62.5% (5/8)')).toBeInTheDocument();
    const stages = container.querySelectorAll('.sn-stage');
    expect(stages).toHaveLength(4);
    expect(stages[0].className).toContain('done');
    expect(stages[1].className).toContain('active');
    expect(container.querySelector('.sn-context-info strong')).toHaveTextContent('企业自建大模型网关曝出未授权访问风险');
  });

  it('「运行分析」= POST /api/v1/workflow/briefs/generate', async () => {
    const fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    const before = fetchMock.mock.calls.filter(c => String(c[0]).includes('/briefs/generate')).length;
    expect(before).toBe(0);
    fireEvent.click(screen.getByRole('button', { name: '运行分析' }));
    await waitFor(() => expect(fetchMock.mock.calls.filter(c => String(c[0]).includes('/briefs/generate')).length).toBe(1));
  });

  it('本周行动: 能力区块 + KPI + 已挡条目 + 能力验证四格', async () => {
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));
    await waitFor(() => expect(screen.getByText('行动队列')).toBeInTheDocument());
    const cards = container.querySelectorAll('.wb-card');
    expect(cards.length).toBeGreaterThanOrEqual(8);
    const hrefs = [...cards].map(c => c.getAttribute('href'));
    for (const to of ['/knowledge', '/action', '/report']) expect(hrefs).toContain(to);
    await waitFor(() => expect(screen.getByTestId('suppressed-panel')).toBeInTheDocument());
    expect(screen.getByTestId('kpi-panel')).toBeInTheDocument();
    expect(screen.getByText('今日情报')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('待确认建议')).toBeInTheDocument();
    expect(screen.getByText('到期复习')).toBeInTheDocument();
    expect(screen.getByText('钓鱼告警首响')).toBeInTheDocument();
    expect(screen.getByText(/知识库条目 42 条/)).toBeInTheDocument();
  });

  it('行动清单渲染真实 advice headline 与确认进度', async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText('新增钓鱼域名检测规则')).toBeInTheDocument());
    expect(screen.getByText(/0 \/ 1 已确认/)).toBeInTheDocument();
  });

  it('四步工作流第 4 步按 draft 复合键聚合行动计数', async () => {
    vi.stubGlobal('fetch', makeFetch({
      advice: {
        items: [], total: 9,
        counts: { 'draft:detection': 3, 'draft:emergency': 3, 'draft:protection': 3 },
      },
    }));
    const { container } = renderPage();
    await waitFor(() => expect(container.querySelectorAll('.sn-stage')).toHaveLength(4));
    const count = container.querySelectorAll('.sn-stage')[3].querySelector('.sn-stage-count');
    expect(count).toHaveTextContent('9');
  });

  it('advice 为空 → 空态文案, 不渲染假建议', async () => {
    vi.stubGlobal('fetch', makeFetch({ advice: { items: [], total: 0, counts: {} } }));
    renderPage();
    await waitFor(() => expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument());
  });

  it('简报为空 → 明确空态 + 指向「运行分析」', async () => {
    vi.stubGlobal('fetch', makeFetch({ briefs: { version: 'test', items: [] } }));
    renderPage();
    await waitFor(() => expect(screen.getByText('今日简报尚未生成')).toBeInTheDocument());
    expect(screen.getByRole('button', { name: '运行分析' })).toBeInTheDocument();
    expect(screen.getByText(/还没有今日简报/)).toBeInTheDocument();
  });

  it('接口失败 → 简报显式错误 + 重试, 能力区块仍在', async () => {
    vi.stubGlobal('fetch', makeFetch({ fail: url => url.startsWith('/api/v1/advice') || url.startsWith('/api/v1/workflow') }));
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByText('今日简报加载失败')).toBeInTheDocument());
    // 简报 + 行动清单各自给出「重试」, 不把失败伪装成空态
    await waitFor(() => expect(screen.getAllByRole('button', { name: /^重试加载/ }).length).toBeGreaterThanOrEqual(2));
    expect(screen.queryByText('今日简报尚未生成')).toBeNull();
    expect(screen.getByText(/行动清单加载失败/)).toBeInTheDocument();
    expect(screen.queryByText(/暂无待确认建议/)).toBeNull();
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));
    await waitFor(() => expect(container.querySelectorAll('.wb-card').length).toBeGreaterThanOrEqual(8));
    expect(screen.getByText(/本周行动加载失败/)).toBeInTheDocument();
    expect(screen.getByText(/行动建议加载失败/)).toBeInTheDocument();
    expect(screen.queryByText(/SLA 队列为空/)).toBeNull();
    expect(screen.queryByText(/暂无待确认建议/)).toBeNull();
  });

  it('部分失败可单独重试: 行动清单重试后恢复, 不重拉简报', async () => {
    let adviceAttempts = 0;
    const base = makeFetch();
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      // 只打挂工作台自己的草稿列表 (status=draft&limit=5); 审批一屏的 ?limit=8 不受影响
      if (url.startsWith('/api/v1/advice?') && url.includes('status=draft')) {
        adviceAttempts += 1;
        if (adviceAttempts === 1) {
          return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ message: 'synthetic advice failure' }) } as Response);
        }
      }
      return base(input, init);
    }));
    renderPage();
    await waitFor(() => expect(screen.getByText(/行动清单加载失败/)).toBeInTheDocument());
    expect(screen.getByRole('alert')).toHaveTextContent('synthetic advice failure');
    const retry = screen.getByRole('alert').querySelector('button');
    expect(retry).toBeTruthy();
    fireEvent.click(retry as HTMLButtonElement);
    await waitFor(() => expect(screen.getByText('新增钓鱼域名检测规则')).toBeInTheDocument());
    expect(screen.queryByText(/行动清单加载失败/)).toBeNull();
    expect(adviceAttempts).toBe(2);
  });

  it('管道状态加载失败 → 可见错误 + 重试, 不显示假零计数; 重试成功恢复阶段计数与 runlog', async () => {
    const base = makeFetch();
    let failPipe = true;
    let pipeAttempts = 0;
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/sources/health')) {
        pipeAttempts += 1;
        if (failPipe) {
          return Promise.resolve({
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: () => Promise.resolve({ message: 'sources health down' }),
          } as Response);
        }
      }
      return base(input, init);
    }));
    const { container } = renderPage();
    const alert = await screen.findByTestId('work-pipe-error');
    expect(alert).toHaveTextContent('分析工作流状态加载失败');
    expect(alert).toHaveTextContent('sources health down');
    const stages = () => container.querySelectorAll('.sn-stage');
    await waitFor(() => expect(stages()).toHaveLength(4));
    // funnel 未知: 前 3 步不渲染计数(不画 0), runlog 不出现 "0 sources registered"
    expect(stages()[0].querySelector('.sn-stage-count')).toBeNull();
    expect(stages()[1].querySelector('.sn-stage-count')).toBeNull();
    expect(stages()[2].querySelector('.sn-stage-count')).toBeNull();
    expect(screen.queryByText(/sources registered/)).toBeNull();
    const attemptsBeforeRetry = pipeAttempts;
    failPipe = false;
    fireEvent.click(within(alert).getByRole('button', { name: '重试加载分析工作流状态' }));
    await waitFor(() => expect(screen.queryByTestId('work-pipe-error')).toBeNull());
    await waitFor(() => expect(stages()[0].querySelector('.sn-stage-count')).toHaveTextContent('12'));
    expect(screen.getByText(/19 sources registered/)).toBeInTheDocument();
    expect(pipeAttempts).toBeGreaterThan(attemptsBeforeRetry);
  });

  it('管道失败 (真实 500 六键信封) → 错误态展示「错误参考 trace_id」', async () => {
    const base = makeFetch();
    const trace = '0123456789abcdef0123456789abcdef';
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/sources/health')) {
        return Promise.resolve({
          ok: false, status: 500, statusText: 'Internal Server Error',
          json: () => Promise.resolve({
            code: 'INTERNAL', error_code: 'INTERNAL', retryable: true,
            message: 'Internal server error', trace_id: trace, version: 'x',
          }),
        } as Response);
      }
      return base(input, init);
    }));
    renderPage();
    const alert = await screen.findByTestId('work-pipe-error');
    expect(alert).toHaveTextContent('Internal server error');
    const traceRef = within(alert).getByTestId('error-trace-ref');
    expect(traceRef.querySelector('code')).toHaveTextContent(trace);
  });

  it('hotspots 加载中 → 显示加载占位, 不误显「暂无资讯输入」; 到达后渲染列表', async () => {
    const base = makeFetch();
    let resolveHotspots: ((r: Response) => void) | undefined;
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/hotspots')) {
        return new Promise<Response>(resolve => { resolveHotspots = resolve; });
      }
      return base(input, init);
    }));
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByTestId('work-hotspots-loading')).toBeInTheDocument());
    expect(screen.queryByText(/暂无资讯输入/)).toBeNull();
    expect(screen.queryByText('暂无上下文 — 先运行一次分析')).toBeNull();
    expect(resolveHotspots).toBeTruthy();
    resolveHotspots!({
      ok: true,
      json: () => Promise.resolve({
        version: 'test',
        items: [{ id: 'h1', title: '热点头条加载完成', source: 'FreeBuf', url: '', category: 'security', published_at: '' }],
      }),
    } as Response);
    await waitFor(() =>
      expect(container.querySelector('.sn-context-info strong')).toHaveTextContent('热点头条加载完成'));
    expect(container.querySelectorAll('.sn-source-item')).toHaveLength(1);
    expect(screen.queryByTestId('work-hotspots-loading')).toBeNull();
  });

  it('hotspots 加载失败 → 可见错误 + 重试; 重试成功恢复列表并清除错误', async () => {
    const base = makeFetch();
    let attempts = 0;
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/hotspots')) {
        attempts += 1;
        if (attempts === 1) {
          return Promise.resolve({
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: () => Promise.resolve({ message: 'hotspots down' }),
          } as Response);
        }
      }
      return base(input, init);
    }));
    const { container } = renderPage();
    const alert = await waitFor(() => {
      const el = screen.getByText(/分析输入加载失败/).closest('[role="alert"]');
      if (!el) throw new Error('no hotspot alert');
      return el as HTMLElement;
    });
    expect(alert).toHaveTextContent('hotspots down');
    expect(screen.queryByText(/暂无资讯输入/)).toBeNull();
    fireEvent.click(within(alert).getByRole('button', { name: '重试加载分析输入' }));
    await waitFor(() =>
      expect(container.querySelector('.sn-context-info strong'))
        .toHaveTextContent('企业自建大模型网关曝出未授权访问风险'));
    expect(container.querySelectorAll('.sn-source-item')).toHaveLength(1);
    expect(screen.queryByText(/分析输入加载失败/)).toBeNull();
    expect(attempts).toBe(2);
  });

  it('context 加载失败 → 能力格显示错误 + 重试且不显示假零; 按项重试只重拉该能力项', async () => {
    const base = makeFetch();
    let knowledgeAttempts = 0;
    let intelAttempts = 0;
    let reviewsAttempts = 0;
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/knowledge/items')) {
        knowledgeAttempts += 1;
        if (knowledgeAttempts === 1) {
          return Promise.resolve({
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: () => Promise.resolve({ message: 'knowledge down' }),
          } as Response);
        }
      }
      if (url.startsWith('/api/metrics/rolling_24h')) {
        intelAttempts += 1;
        if (intelAttempts === 1) {
          return Promise.resolve({
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: () => Promise.resolve({ message: 'rolling metric down' }),
          } as Response);
        }
      }
      if (url.startsWith('/api/reviews/due')) reviewsAttempts += 1;
      return base(input, init);
    }));
    renderPage();
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));
    const knowledgeCell = () => document.querySelector('[data-ability-label="知识库条目"]') as HTMLElement;
    const intelCell = () => document.querySelector('[data-ability-label="今日情报"]') as HTMLElement;
    await waitFor(() => expect(knowledgeCell()).toHaveTextContent('加载失败：knowledge down'));
    await waitFor(() => expect(intelCell()).toHaveTextContent('加载失败：rolling metric down'));
    expect(knowledgeCell().querySelector('strong')?.textContent).toBe('—');
    expect(intelCell().querySelector('strong')?.textContent).toBe('—');
    await waitFor(() =>
      expect(document.querySelector('[data-ability-label="到期复习"] strong')?.textContent).toBe('3'));
    const retry = knowledgeCell().querySelector('[data-testid="ability-retry-知识库条目"]') as HTMLButtonElement;
    expect(retry).toBeTruthy();
    fireEvent.click(retry);
    await waitFor(() => expect(knowledgeCell().querySelector('strong')?.textContent).toBe('42'));
    expect(knowledgeCell()).not.toHaveTextContent('加载失败');
    // 最小粒度重试: 只重拉知识库, 情报仍保持失败态, 到期复习不重复请求
    expect(intelCell()).toHaveTextContent('加载失败：rolling metric down');
    expect(intelCell().querySelector('strong')?.textContent).toBe('—');
    expect(knowledgeAttempts).toBe(2);
    expect(intelAttempts).toBe(1);
    expect(reviewsAttempts).toBe(1);
    const intelRetry = intelCell().querySelector('[data-testid="ability-retry-今日情报"]') as HTMLButtonElement;
    expect(intelRetry).toBeTruthy();
    fireEvent.click(intelRetry);
    await waitFor(() => expect(intelCell().querySelector('strong')?.textContent).toBe('7'));
    expect(intelCell()).not.toHaveTextContent('加载失败');
    expect(intelAttempts).toBe(2);
    expect(knowledgeCell().querySelector('strong')?.textContent).toBe('42');
    expect(knowledgeAttempts).toBe(2);
    expect(reviewsAttempts).toBe(1);
  });

  it('URL 深链 ?tab=action 直接打开「本周行动」; 切 tab 同步 URL', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><WorkbenchPage /><div data-testid="sink" /></> }],
      { initialEntries: ['/work?tab=action'] },
    );
    vi.stubGlobal('fetch', makeFetch());
    render(<RouterProvider router={router} />);
    const actions = await screen.findByRole('tab', { name: '本周行动' });
    expect(actions).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: '今日简报' })).toHaveAttribute('aria-selected', 'false');
    fireEvent.click(screen.getByRole('tab', { name: '今日简报' }));
    await waitFor(() => expect(router.state.location.search).toBe(''));
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));
    await waitFor(() => expect(router.state.location.search).toBe('?tab=action'));
  });

  it('行动清单「去行动」→ /action?advice_id=… 带上下文 (交互闭环)', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><WorkbenchPage /><div data-testid="sink" /></> }],
      { initialEntries: ['/work'] },
    );
    vi.stubGlobal('fetch', makeFetch());
    render(<RouterProvider router={router} />);
    await waitFor(() => expect(screen.getByText('新增钓鱼域名检测规则')).toBeInTheDocument());
    fireEvent.click(screen.getAllByRole('button', { name: '去行动' })[0]);
    await waitFor(() => expect(router.state.location.pathname).toBe('/action'));
    expect(router.state.location.search).toBe('?advice_id=a1');
  });

  it('NAV4 壳: 工作台菜单高亮', async () => {
    const { container } = renderPage();
    await waitFor(() => expect(container.querySelector('.navitem.active')).not.toBeNull());
    expect(container.querySelector('.navitem.active')).toHaveTextContent('工作台');
  });

  // ── item 42: 头部入口点击级断言 (聚类 3.7「运行分析/生成日报」+ 3.3「报告三入口」) ──
  it('「报告」→ 真实导航 /report; 「返回资讯」→ 真实导航 /', async () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><WorkbenchPage /><div data-testid="sink" /></> }],
      { initialEntries: ['/work'] },
    );
    vi.stubGlobal('fetch', makeFetch());
    render(<RouterProvider router={router} />);
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: '报告' }));
    expect(router.state.location.pathname).toBe('/report');
    fireEvent.click(screen.getByRole('button', { name: '返回资讯' }));
    expect(router.state.location.pathname).toBe('/');
  });

  it('tab 按钮 aria-selected 随切换翻转 (今日简报 ↔ 本周行动)', async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    const brief = screen.getByRole('tab', { name: '今日简报' });
    const actions = screen.getByRole('tab', { name: '本周行动' });
    expect(brief).toHaveAttribute('aria-selected', 'true');
    expect(actions).toHaveAttribute('aria-selected', 'false');
    fireEvent.click(actions);
    expect(brief).toHaveAttribute('aria-selected', 'false');
    expect(actions).toHaveAttribute('aria-selected', 'true');
  });

  it('「运行分析」生成失败 → role=alert 错误提示 + 该按钮入口不白屏', async () => {
    vi.stubGlobal('fetch', makeFetch({ fail: u => u.includes('/briefs/generate') }));
    renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: '运行分析' }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '运行分析' })).toBeInTheDocument();
  });

  // ── 增强项: /work 首载管道只拉一次 (壳宽容 fetchPipe 与页面严格 fetchPipeStrict 共用) ──
  it('/work 首载管道只请求一次: sources/health 与 kl/pipeline/stats 各 1 次', async () => {
    const fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    renderPage();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(/19 sources registered/)).toBeInTheDocument());
    const count = (prefix: string) => fetchMock.mock.calls.filter(c => String(c[0]).startsWith(prefix)).length;
    expect(count('/api/sources/health')).toBe(1);
    expect(count('/api/kl/pipeline/stats')).toBe(1);
  });

  it('管道状态首载加载中 → 加载占位且不画假零计数; 到达后渲染真实阶段', async () => {
    const base = makeFetch();
    let resolveHealth: ((r: Response) => void) | undefined;
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/sources/health')) {
        return new Promise<Response>(resolve => { resolveHealth = resolve; });
      }
      return base(input, init);
    }));
    const { container } = renderPage();
    await waitFor(() => expect(screen.getByTestId('work-pipe-loading')).toBeInTheDocument());
    expect(screen.getByTestId('work-pipe-loading')).toHaveTextContent('正在加载工作流状态');
    const stages = container.querySelectorAll('.sn-stage');
    await waitFor(() => expect(stages).toHaveLength(4));
    expect(stages[0].querySelector('.sn-stage-count')).toBeNull();
    expect(stages[1].querySelector('.sn-stage-count')).toBeNull();
    expect(screen.queryByText(/sources registered/)).toBeNull();
    expect(resolveHealth).toBeTruthy();
    resolveHealth!({
      ok: true,
      json: () => Promise.resolve({
        sources: [], registered_total: 19, registered_active: 18, registered_stale: 0, registered_dead: 1,
      }),
    } as Response);
    await waitFor(() => expect(screen.queryByTestId('work-pipe-loading')).toBeNull());
    await waitFor(() => expect(stages[0].querySelector('.sn-stage-count')).toHaveTextContent('12'));
    expect(screen.getByText(/19 sources registered/)).toBeInTheDocument();
  });

  it('管道重拉竞态 → 过期响应不覆盖最新快照', async () => {
    const base = makeFetch();
    const pendingHealth: Array<(r: Response) => void> = [];
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/sources/health')) {
        return new Promise<Response>(resolve => { pendingHealth.push(resolve); });
      }
      return base(input, init);
    }));
    const health = (total: number, active: number) => ({
      ok: true,
      json: () => Promise.resolve({
        sources: [], registered_total: total, registered_active: active,
        registered_stale: 0, registered_dead: total - active,
      }),
    } as Response);
    renderPage();
    await waitFor(() => expect(pendingHealth).toHaveLength(1));
    // 「运行分析」成功后 reloadPipe() 触发第二次管道拉取
    fireEvent.click(screen.getByRole('button', { name: '运行分析' }));
    await waitFor(() => expect(pendingHealth).toHaveLength(2));
    pendingHealth[1](health(19, 18));
    await waitFor(() => expect(screen.getByText(/19 sources registered/)).toBeInTheDocument());
    // 过期 #1 迟到: 不得把界面改回旧快照
    pendingHealth[0](health(7, 1));
    await waitFor(() => expect(screen.queryByTestId('work-pipe-loading')).toBeNull());
    expect(screen.getByText(/19 sources registered/)).toBeInTheDocument();
    expect(screen.queryByText(/7 sources registered/)).toBeNull();
  });
});
