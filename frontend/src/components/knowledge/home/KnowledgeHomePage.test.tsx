/**
 * KnowledgeHomePage 测试 (V9-B5 / DEV-0473) — Rule 9: 锁真实接线与交互语义
 *  - 统计 6 格与对象总览 = hub-stats / concepts / reviews 真实值 (不是硬编码)
 *  - 图谱节点点击 → 概念详情端点 → 关联条目渲染
 *  - 四视图切换: 体系(领域云+概念表) / Wiki(主线占比) / 卡片(复习横幅)
 *  - 复习卡: 空格翻面显示 excerpt; 按 2 → POST grade=3 (记得)
 *  - 空态不渲染假卡片; 接口失败页面不崩
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { KnowledgeHomePage } from './KnowledgeHomePage';

function makeFetch(opts: { due?: unknown[]; fail?: (url: string) => boolean } = {}) {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    void init;
    if (opts.fail?.(url)) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) } as Response);
    }
    if (url.startsWith('/api/knowledge/hub-stats')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        wiki_items: 42, wiki_chunks: 180, review_total: 9, review_due: 2,
        funnel_total: 128, queue_pending: 3, quality_checked_24h: 17,
        knowledge_mainline_md: 4, wiki_md_total: 25, mainline_ratio: 0.16,
        content_tiers: { full: 5, summary: 30, stub: 7, total: 42, full_ratio: 0.119 },
        generated_at: '2026-12-03T06:00:00Z',
      }) } as Response);
    }
    if (url.startsWith('/api/knowledge/graph')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        nodes: [
          { id: 'mfa-bypass', label: 'MFA 绕过', domain: 'identity', count: 7, wiki: 'local', type: 'concept' },
          { id: 'supply-chain', label: '供应链投毒', domain: 'supply', count: 4, wiki: 'local', type: 'concept' },
        ],
        edges: [{ source: 'mfa-bypass', target: 'supply-chain', weight: 2, type: 'related' }],
      }) } as Response);
    }
    if (url.startsWith('/api/knowledge/concepts/mfa-bypass')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        slug: 'mfa-bypass', name: 'MFA 绕过', item_count: 7, title: 'MFA 绕过',
        domain: 'identity', items: [{ id: 'i1', title: '推送轰炸攻击分析' }], local_wiki_ref: 'concepts/mfa.md',
      }) } as Response);
    }
    if (url.startsWith('/api/knowledge/concepts')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        concepts: [
          // 真实契约: slug + title + source_items[] (无 name/item_count)
          { slug: 'mfa-bypass', title: 'MFA 绕过', domain: 'identity', source_items: ['i1', 'i2', 'i3'] },
          { slug: 'supply-chain', title: '供应链投毒', domain: 'supply', source_items: [] },
        ],
      }) } as Response);
    }
    if (url.startsWith('/api/reviews/stats')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ stats: { total: 9, due: 2, avg_easiness: 2.4 } }) } as Response);
    }
    if (url.startsWith('/api/reviews/due')) {
      const items = opts.due ?? [{
        id: 'r1', entity_type: 'hotspot', entity_id: 'h9', easiness: 2.5, interval: 1,
        repetitions: 0, due_at: '2026-12-03T01:00:00', last_grade: null,
        last_reviewed_at: null, created_at: '', updated_at: '',
        title: '企业自建大模型网关曝出未授权访问风险', excerpt: '攻击者可绕过鉴权直接调用模型接口。',
        url: 'https://example.com/a', category: 'security',
      }];
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items }) } as Response);
    }
    if (/^\/api\/reviews\/[^/]+\/[^/]+\/grade/.test(url)) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true }) } as Response);
    }
    if (url.startsWith('/api/knowledge/health')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ total_items: 42 }) } as Response);
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

const render_ = () => render(<MemoryRouter><KnowledgeHomePage /></MemoryRouter>);

describe('KnowledgeHomePage — /knowledge 主页 (V9-B5)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', makeFetch());
    try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  });
  afterEach(() => vi.unstubAllGlobals());

  it('pagehead + 统计 6 格 + 对象总览 = 真实 hub-stats 值', async () => {
    const { container } = render_();
    await waitFor(() => expect(screen.getByText('编目条目')).toBeInTheDocument());
    const statTexts = [...container.querySelectorAll('.sn-kb-stat strong')].map(el => el.textContent);
    expect(statTexts).toEqual(['42', '180', '9', '2', '3', '17']); // hub-stats 六源
    // 对象总览: 概念数来自 concepts 列表, 复习来自 reviews/stats
    await waitFor(() => expect(screen.getByText('MFA 绕过')).toBeInTheDocument());
    expect(screen.getByText('个人安全知识库')).toBeInTheDocument();
  });

  it('C-3: 内容完整性三级占比来自 hub-stats (全文率 + 三档计数)', async () => {
    render_();
    await waitFor(() => expect(screen.getByTestId('content-full-ratio').textContent).toBe('11.9%'));
    const bar = screen.getByTestId('content-tier-bar');
    expect(bar.textContent).toContain('全文');
    expect(bar.textContent).toContain('5');
    expect(bar.textContent).toContain('摘要');
    expect(bar.textContent).toContain('30');
    expect(bar.textContent).toContain('仅元数据');
    expect(bar.textContent).toContain('7');
  });

  it('默认图谱视图: SVG 节点渲染真实概念, 点击节点拉概念详情', async () => {
    const fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    render_();
    await waitFor(() => expect(document.querySelectorAll('.sn-kb-graph-canvas circle')).toHaveLength(2));
    // 对象模型说明 (demo .map)
    expect(screen.getByText('个人安全知识库 · 知识图谱')).toBeInTheDocument();

    fireEvent.click(document.querySelectorAll('.sn-kb-graph-canvas g')[0]);
    await waitFor(() => expect(screen.getByText('推送轰炸攻击分析')).toBeInTheDocument());
    expect(fetchMock.mock.calls.some(c => String(c[0]).includes('/api/knowledge/concepts/mfa-bypass'))).toBe(true);
  });

  it('切知识体系: 领域云按真实 domain 聚合 + 概念表', async () => {
    render_();
    await waitFor(() => expect(screen.getByText('MFA 绕过')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '知识体系' }));
    await waitFor(() => expect(screen.getByText('领域体系')).toBeInTheDocument());
    expect(screen.getByText('identity')).toBeInTheDocument();
    expect(screen.getByText('supply')).toBeInTheDocument();
    expect(screen.getByText('supply-chain')).toBeInTheDocument(); // 概念表 slug 列
  });

  it('切 LLM-Wiki: 主线占比来自 hub-stats (null 显示 —)', async () => {
    render_();
    await waitFor(() => expect(screen.getByText('编目条目')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: 'LLM-Wiki' }));
    await waitFor(() => expect(screen.getByText('知识主线占比')).toBeInTheDocument());
    expect(screen.getByText('16.00%')).toBeInTheDocument();
    expect(screen.getByText('Ingest 原始资料')).toBeInTheDocument();
  });

  it('切知识卡片: 复习横幅 + 空格翻面显示 excerpt + 按 2 提交 grade=3', async () => {
    const fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    render_();
    await waitFor(() => expect(screen.getByRole('tab', { name: '知识卡片' })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '知识卡片' }));

    await waitFor(() => expect(screen.getByText('今天有 1 张知识卡等待复习')).toBeInTheDocument());
    // 正面 = title
    expect(screen.getByText('企业自建大模型网关曝出未授权访问风险')).toBeInTheDocument();
    expect(screen.queryByText(/绕过鉴权直接调用/)).toBeNull();

    // 空格翻面 → excerpt
    fireEvent.keyDown(window, { code: 'Space' });
    await waitFor(() => expect(screen.getByText(/绕过鉴权直接调用/)).toBeInTheDocument());

    // 按 2 = 记得 → POST grade 3
    fireEvent.keyDown(window, { key: '2' });
    await waitFor(() => {
      const grades = fetchMock.mock.calls.filter(c => /\/api\/reviews\/hotspot\/h9\/grade/.test(String(c[0])));
      expect(grades).toHaveLength(1);
      expect(String((grades[0] as unknown as [string, RequestInit?])[1]?.body)).toContain('"grade":3');
    });
  });

  it('无到期卡片 → 空态文案, 不渲染假卡片', async () => {
    vi.stubGlobal('fetch', makeFetch({ due: [] }));
    render_();
    await waitFor(() => expect(screen.getByRole('tab', { name: '知识卡片' })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: '知识卡片' }));
    await waitFor(() => expect(screen.getByText(/今天没有到期卡片/)).toBeInTheDocument());
  });

  it('接口失败 → 图谱显式错误 + 重试, 不伪装空态', async () => {
    vi.stubGlobal('fetch', makeFetch({ fail: () => true }));
    render_();
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('知识库'));
    expect(screen.getByRole('tab', { name: '知识图谱' })).toBeInTheDocument();
    expect(screen.getAllByRole('alert').length).toBeGreaterThan(0);
    // FR-13 后全量失败时学习回路面板也带一个重试按钮 → 断言存在而非唯一
    expect(screen.getAllByRole('button', { name: '重试' }).length).toBeGreaterThan(0);
    expect(screen.queryByText(/图谱暂无数据/)).toBeNull();
  });
});
