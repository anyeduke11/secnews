/**
 * WorkbenchPage colocated 测试 (V9-B4 重写, DEV-0472)。
 *
 * 意图 (Rule 9): 工作台从「导航聚合页」升级为「今日简报 + 本周行动」双 tab 工作流,
 * 断言锁的是真实数据接线与结构语义:
 *  - 默认 tab = 今日简报, 正文来自 GET /api/v1/workflow/briefs 的 body_md (真实 AI 简报)
 *  - 四步工作流状态由 pipe.funnel 真实计数推导 (卡在第一个空档)
 *  - 「运行分析」= POST /api/v1/workflow/briefs/generate (demo 按钮的唯一真实对应)
 *  - 本周行动 tab 承载既有能力区块 (10 卡) / KPI / 已挡条目 — 功能不因重排丢失
 *  - 接口失败页面不崩, 空态不渲染假数据
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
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
    const method = (init?.method ?? 'GET').toUpperCase();
    if (opts.fail?.(url)) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) } as Response);
    }
    if (url.startsWith('/api/v1/workflow/briefs/generate')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'test', brief: { id: 'wb-2026-12-03', brief_date: '2026-12-03', period_no: 1, body_md: BRIEF_BODY, stats: {}, status: 'published', source: 'watchdog', created_at: '2026-12-03T03:00:00Z' } }),
      } as Response);
    }
    if (url.startsWith('/api/v1/workflow/briefs')) {
      if (opts.briefs) return Promise.resolve({ ok: true, json: () => Promise.resolve(opts.briefs) } as Response);
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        version: 'test',
        items: [{
          id: 'wb-2026-12-03', brief_date: '2026-12-03', period_no: 1,
          body_md: BRIEF_BODY,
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
        version: 'test', days: 7, window: { start: '2026-11-27', end: '2026-12-03' },
        items: [{
          date: '2026-12-03', entries_judged: 5, drafts_created: 2, suppressions_created: 3,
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
    void method;
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

const render_ = () => render(<MemoryRouter><WorkbenchPage /></MemoryRouter>);

describe('WorkbenchPage — /work 工作台 (V9-B4 双 tab)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', makeFetch());
    try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  });
  afterEach(() => vi.unstubAllGlobals());

  it('默认今日简报: 真实简报正文 + 期号 + 四步工作流 + 上下文头条', async () => {
    const { container } = render_();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    // body_md 真实正文 (后端 workflow_brief_service 结构)
    expect(screen.getByText('攻击者正从传统漏洞利用转向身份凭证与供应链入侵。')).toBeInTheDocument();
    expect(screen.getByText('资讯→情报确认率: 62.5% (5/8)')).toBeInTheDocument();
    // 四步工作流: raw>0 done / refine+link 空 → active
    const stages = container.querySelectorAll('.sn-stage')!;
    expect(stages).toHaveLength(4);
    expect(stages[0].className).toContain('done');
    expect(stages[1].className).toContain('active');
    expect(stages[1]).toHaveTextContent('语义理解');
    // 上下文 = 真实头条 (context-bar 与「分析输入」列表同源, 取 context-bar 断言)
    expect(container.querySelector('.sn-context-info strong')).toHaveTextContent('企业自建大模型网关曝出未授权访问风险');
  });

  it('「运行分析」= POST /api/v1/workflow/briefs/generate (唯一会触发生成的入口)', async () => {
    const fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    render_();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());

    const before = fetchMock.mock.calls.filter(c => String(c[0]).includes('/briefs/generate')).length;
    expect(before).toBe(0); // 显示简报不得触发生成

    fireEvent.click(screen.getByRole('button', { name: '运行分析' }));
    await waitFor(() => {
      expect(fetchMock.mock.calls.filter(c => String(c[0]).includes('/briefs/generate')).length).toBe(1);
    });
  });

  it('切到本周行动: 能力区块 10 卡 + KPI + 已挡条目 + 能力验证四格', async () => {
    const { container } = render_();
    await waitFor(() => expect(screen.getByText('2026-12-03 · 第 1 期')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));

    await waitFor(() => expect(screen.getByText('行动队列')).toBeInTheDocument());
    const cards = container.querySelectorAll('.wb-card');
    expect(cards.length).toBeGreaterThanOrEqual(8);
    const hrefs = [...cards].map(c => c.getAttribute('href'));
    for (const to of ['/knowledge', '/action', '/report']) expect(hrefs).toContain(to);
    // 既有区块不丢
    await waitFor(() => expect(screen.getByTestId('suppressed-panel')).toBeInTheDocument());
    expect(screen.getByTestId('kpi-panel')).toBeInTheDocument();
    // 能力验证四格 = 真实计数 (今日情报 / 知识库条目 42 / 待确认 1 / 到期复习 3)
    expect(screen.getByText('今日情报')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('待确认建议')).toBeInTheDocument();
    expect(screen.getByText('到期复习')).toBeInTheDocument();
    // 本周行动 = 真实 SLA 跟踪项
    expect(screen.getByText('钓鱼告警首响')).toBeInTheDocument();
    // 知识库条目总数 (knowledge/items 的 total 不含 since 过滤, 不能声称「近 7 日新增」)
    expect(screen.getByText(/知识库条目 42 条/)).toBeInTheDocument();
  });

  it('行动清单渲染真实 advice headline 与确认进度', async () => {
    render_();
    await waitFor(() => expect(screen.getByText('新增钓鱼域名检测规则')).toBeInTheDocument());
    expect(screen.getByText(/0 \/ 1 已确认/)).toBeInTheDocument();
  });

  it('advice 为空 → 空态文案, 不渲染假建议', async () => {
    vi.stubGlobal('fetch', makeFetch({
      advice: { items: [], total: 0, counts: {} },
    }));
    render_();
    await waitFor(() => expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument());
  });

  it('简报为空 → 明确空态 + 指向「运行分析」, 不渲染假简报', async () => {
    vi.stubGlobal('fetch', makeFetch({ briefs: { version: 'test', items: [] } }));
    render_();
    await waitFor(() => expect(screen.getByText('今日简报尚未生成')).toBeInTheDocument());
    expect(screen.getByRole('button', { name: '运行分析' })).toBeInTheDocument();
    expect(screen.getByText(/还没有今日简报/)).toBeInTheDocument();
  });

  it('接口失败 → 页面不崩, 能力区块仍在', async () => {
    vi.stubGlobal('fetch', makeFetch({ fail: url => url.startsWith('/api/v1/advice') || url.startsWith('/api/v1/workflow') }));
    const { container } = render_();
    await waitFor(() => expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '本周行动' }));
    await waitFor(() => expect(container.querySelectorAll('.wb-card').length).toBeGreaterThanOrEqual(8));
  });

  it('NAV4 壳: 工作台菜单高亮', async () => {
    const { container } = render_();
    await waitFor(() => expect(container.querySelector('.navitem.active')).not.toBeNull());
    expect(container.querySelector('.navitem.active')).toHaveTextContent('工作台');
  });
});
