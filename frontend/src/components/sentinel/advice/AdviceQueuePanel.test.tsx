/**
 * AdviceQueuePanel 测试 — 覆盖列表渲染 / 生成入口 / PRD §6.3 派生四态 / adopt 动作链。
 * mock global.fetch, 用可变内存台账模拟后端状态迁移 (对齐 v1 panels 测试范式)。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { AdviceQueuePanel, deriveAdviceState } from './AdviceQueuePanel';
import type { AdviceDraft } from '../../../api/advice';

const mockFetch = vi.fn();
global.fetch = mockFetch as unknown as typeof fetch;

type AdviceType = 'protection' | 'detection' | 'emergency';
type AdviceStatus = 'draft' | 'confirmed' | 'dismissed';

function draft(
  id: string,
  adviceType: AdviceType,
  status: AdviceStatus,
  caseId: string | null = null,
  lowRelevance = 0,
) {
  return {
    id,
    profile_ref: 'P1',
    intel_ref: 'INTEL1',
    knowledge_refs: ['K1'],
    advice_type: adviceType,
    body: {
      type: adviceType,
      items: [`${adviceType} 建议条目`],
      rationale: '命中技术栈',
      notice:
        adviceType === 'detection'
          ? 'AI 草稿，需验证'
          : adviceType === 'emergency'
            ? '仅限授权环境'
            : null,
    },
    match_score: lowRelevance ? 0.33 : 0.75,
    low_relevance: lowRelevance,
    provider: lowRelevance ? 'sensenova' : 'pi',
    status,
    case_id: caseId,
    created_at: '2026-11-29T00:00:00+00:00',
    updated_at: '2026-11-29T00:00:00+00:00',
    allowed_actions: [],
  };
}

function mockStore(
  initial: AdviceDraft[] = [],
  opts: {
    adoptFails?: boolean;
    qaFails?: boolean;
    qaVerdict?: 'pass' | 'needs_fix' | 'reject';
    qaIssues?: string[];
  } = {},
) {
  let advice = [...initial];
  mockFetch.mockImplementation((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (url.startsWith('/api/org-profiles')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
    }
    if (url === '/api/v1/advice/generate' && method === 'POST') {
      const created = draft('gen-1', 'protection', 'draft');
      advice = [created, ...advice];
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [created], failed: false }) });
    }
    const qa = url.match(/^\/api\/v1\/advice\/([^/?]+)\/qa$/);
    if (qa && method === 'POST') {
      const [, id] = qa;
      if (opts.qaFails) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            version: 'v1',
            result: {
              advice_id: id, session_key: `advice:${id}`, role: 'advice', skill: 'advisor-qa',
              ok: false, verdict: null, issues: [], summary: null, error: 'engine_unavailable',
            },
          }),
        });
      }
      const result = {
        advice_id: id, session_key: `advice:${id}`, role: 'advice', skill: 'advisor-qa',
        ok: true, verdict: opts.qaVerdict ?? 'needs_fix',
        issues: opts.qaIssues ?? ['detection 类缺「需验证」标注'],
        summary: '建议可用但标注不全', error: null,
        checked_at: '2026-12-18T00:00:00+00:00',
      };
      // 对齐后端 write_qa: 成功质检合入 body_json["qa"], 刷新列表后仍可读
      advice = advice.map(d => (d.id === id
        ? { ...d, body: { ...d.body, qa: result } }
        : d));
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', result }) });
    }
    const m = url.match(/^\/api\/v1\/advice\/([^/?]+)\/(confirm|dismiss|adopt)$/);
    if (m && method === 'POST') {
      const [, id, action] = m;
      advice = advice.map(d => (d.id === id ? {
        ...d,
        status: action === 'dismiss' ? 'dismissed' : 'confirmed',
        case_id:
          action === 'adopt' ? (opts.adoptFails ? d.case_id : 'CASE-9')
            : d.case_id,
      } : d));
      const row = advice.find(d => d.id === id);
      if (action === 'adopt') {
        // AC-09 后端契约: 立项失败 = HTTP 200 + ok:false + retry:true
        return Promise.resolve(opts.adoptFails
          ? { ok: true, json: () => Promise.resolve({ version: 'v1', ok: false, phase: 'escalate', retry: true, error: 'case service unavailable', advice: row }) }
          : { ok: true, json: () => Promise.resolve({ version: 'v1', ok: true, phase: 'done', retry: false, error: null, advice: row }) });
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'v1', advice: row }),
      });
    }
    if (url.startsWith('/api/intel/items')) {
      // C-8: 已确认情报下拉数据源
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          version: 'v1',
          items: [{ id: 'INTEL1', intel_domain: 'security_tech', payload: { summary: '测试已确认情报' } }],
          counts: {},
        }),
      });
    }
    if (url.startsWith('/api/v1/advice/suppressions')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
    }
    if (url.startsWith('/api/v1/advice') && method === 'GET') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: advice, counts: {} }) });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
  });
}

describe('AdviceQueuePanel', () => {
  beforeEach(() => { mockFetch.mockReset(); });

  it('渲染三类建议中的草稿 (类型 / 派生态「待你审」/ 条目 / 采纳并立项按钮)', async () => {
    mockStore([draft('A1', 'protection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByText('防护')).toBeInTheDocument();
    expect(screen.getByText('待你审', { selector: 'span' })).toBeInTheDocument();
    expect(screen.getByText('protection 建议条目')).toBeInTheDocument();
    expect(screen.getByTestId('advice-adopt')).toBeInTheDocument();
  });

  it('空列表展示引导文案', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
  });

  it('列表加载失败 → 独占错误态 + 重试, 不出现「暂无建议」假空态; 重试成功恢复列表', async () => {
    mockStore([draft('A1', 'protection', 'draft')]);
    const base = mockFetch.getMockImplementation()!;
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      if (url.startsWith('/api/v1/advice?') && (init?.method ?? 'GET') === 'GET') {
        listCalls += 1;
        if (listCalls === 1) {
          return Promise.resolve({
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: () => Promise.resolve({ code: 'UNAVAILABLE', message: 'advice backend unavailable' }),
          });
        }
      }
      return base(url, init);
    });
    render(<AdviceQueuePanel />);
    const alert = await screen.findByTestId('advice-load-error');
    expect(alert).toHaveTextContent('建议队列加载失败');
    expect(alert).toHaveTextContent('advice backend unavailable');
    expect(screen.queryByText(/暂无建议/)).toBeNull();
    expect(screen.queryByTestId('advice-row')).toBeNull();
    const retry = screen.getByTestId('advice-load-retry');
    expect(retry).toHaveTextContent('重试');
    fireEvent.click(retry);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.queryByTestId('advice-load-error')).toBeNull();
    expect(screen.queryByText(/建议队列加载失败/)).toBeNull();
    expect(listCalls).toBe(2);
  });

  it('?advice_id= 目标行在列表加载失败 → 重试恢复后仍定位并高亮', async () => {
    window.history.replaceState({}, '', '/action?advice_id=A2');
    try {
      mockStore([draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'draft')]);
      const base = mockFetch.getMockImplementation()!;
      let listCalls = 0;
      mockFetch.mockImplementation((url: string, init?: RequestInit) => {
        if (url.startsWith('/api/v1/advice?') && (init?.method ?? 'GET') === 'GET') {
          listCalls += 1;
          if (listCalls === 1) {
            return Promise.resolve({
              ok: false,
              status: 500,
              statusText: 'Internal Server Error',
              json: () => Promise.resolve({ message: 'advice list down' }),
            });
          }
        }
        return base(url, init);
      });
      render(<AdviceQueuePanel />);
      const alert = await screen.findByTestId('advice-load-error');
      expect(alert).toHaveTextContent('advice list down');
      expect(screen.queryByText(/暂无建议/)).toBeNull();
      expect(screen.queryByTestId('advice-focus-missing')).toBeNull();
      fireEvent.click(screen.getByTestId('advice-load-retry'));
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
      expect(document.querySelector('[data-advice-id="A2"]')?.getAttribute('data-focused')).toBe('true');
      expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBeNull();
      expect(screen.queryByTestId('advice-load-error')).toBeNull();
      expect(screen.queryByTestId('advice-focus-missing')).toBeNull();
      expect(listCalls).toBe(2);
    } finally {
      window.history.replaceState({}, '', '/');
    }
  });

  it('竞态: 快速切换筛选时旧请求 (成功) 迟到不得覆盖新筛选结果', async () => {
    const allItems = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    const confirmed = [allItems[1]];
    let resolveFirst: ((r: unknown) => void) | undefined;
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], counts: {} }) });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listCalls += 1;
        if (listCalls === 1) {
          return new Promise(resolve => { resolveFirst = resolve; });
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: confirmed, counts: {} }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(listCalls).toBe(1));
    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByText('detection 建议条目')).toBeInTheDocument();
    // 旧请求 (全部状态) 迟到: 不得把列表覆盖回 2 条
    resolveFirst!({ ok: true, json: () => Promise.resolve({ version: 'v1', items: allItems, counts: {} }) });
    await waitFor(() => expect(listCalls).toBe(2));
    await new Promise(r => setTimeout(r, 0));
    expect(screen.getAllByTestId('advice-row')).toHaveLength(1);
    expect(screen.queryByText('protection 建议条目')).toBeNull();
  });

  it('竞态: 旧请求失败迟到不得把已恢复的新列表打成错误态', async () => {
    const confirmed = [draft('A2', 'detection', 'confirmed')];
    let rejectFirst: ((e: unknown) => void) | undefined;
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], counts: {} }) });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listCalls += 1;
        if (listCalls === 1) {
          return new Promise((_resolve, reject) => { rejectFirst = reject; });
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: confirmed, counts: {} }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(listCalls).toBe(1));
    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    rejectFirst!(new Error('stale request failed'));
    await new Promise(r => setTimeout(r, 0));
    expect(screen.queryByTestId('advice-load-error')).toBeNull();
    expect(screen.queryByText(/建议队列加载失败/)).toBeNull();
    expect(screen.getAllByTestId('advice-row')).toHaveLength(1);
  });

  it('竞态: 慢速生成进行中切换筛选 → 动作完成后的 GET 使用当前筛选, 列表与下拉一致', async () => {
    let advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolvePost: ((r: unknown) => void) | undefined;
    const listUrls: string[] = [];
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            version: 'v1',
            items: [{ id: 'INTEL1', intel_domain: 'security_tech', payload: { summary: '测试已确认情报' } }],
            counts: {},
          }),
        });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url === '/api/v1/advice/generate' && method === 'POST') {
        return new Promise(resolve => { resolvePost = resolve; });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listUrls.push(url);
        const filtered = url.includes('status=confirmed') ? advice.filter(d => d.status === 'confirmed') : advice;
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: filtered, counts: {} }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    fireEvent.change(screen.getByLabelText('已确认情报'), { target: { value: 'INTEL1' } });
    fireEvent.click(screen.getByTestId('advice-generate-btn'));
    await waitFor(() => expect(resolvePost).toBeTruthy());

    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect((screen.getByLabelText('建议状态筛选') as HTMLSelectElement).value).toBe('confirmed');
    expect(listUrls).toEqual([
      '/api/v1/advice?limit=100',
      '/api/v1/advice?status=confirmed&limit=100',
    ]);

    const gen = draft('GEN1', 'protection', 'draft');
    advice = [gen, ...advice];
    resolvePost!({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [gen], failed: false }) });

    // 动作完成后的重载必须带当前筛选 (status=confirmed), 不得用动作开始时的旧筛选重载
    await waitFor(() => expect(listUrls).toHaveLength(3));
    expect(listUrls[2]).toBe('/api/v1/advice?status=confirmed&limit=100');
    await waitFor(() => expect(screen.getByText(/已生成 1 条建议草稿/)).toBeInTheDocument());
    expect((screen.getByLabelText('建议状态筛选') as HTMLSelectElement).value).toBe('confirmed');
    expect(screen.getAllByTestId('advice-row')).toHaveLength(1);
    expect(screen.getByText('detection 建议条目')).toBeInTheDocument();
    expect(screen.queryByText('protection 建议条目')).toBeNull();
  });

  it('竞态: 慢速采纳并立项进行中切换筛选 → 动作完成后的 GET 同样使用当前筛选', async () => {
    let advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolveAdopt: ((r: unknown) => void) | undefined;
    const listUrls: string[] = [];
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], counts: {} }) });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url === '/api/v1/advice/A1/adopt' && method === 'POST') {
        return new Promise(resolve => { resolveAdopt = resolve; });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listUrls.push(url);
        const filtered = url.includes('status=confirmed') ? advice.filter(d => d.status === 'confirmed') : advice;
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: filtered, counts: {} }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    fireEvent.click(screen.getAllByTestId('advice-adopt')[0]!);
    await waitFor(() => expect(resolveAdopt).toBeTruthy());

    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(listUrls).toEqual([
      '/api/v1/advice?limit=100',
      '/api/v1/advice?status=confirmed&limit=100',
    ]);

    const adopted = { ...draft('A1', 'protection', 'confirmed', 'CASE-9') };
    advice = advice.map(d => (d.id === 'A1' ? adopted : d));
    resolveAdopt!({
      ok: true,
      json: () => Promise.resolve({ version: 'v1', ok: true, phase: 'done', retry: false, error: null, advice: adopted }),
    });

    await waitFor(() => expect(listUrls).toHaveLength(3));
    expect(listUrls[2]).toBe('/api/v1/advice?status=confirmed&limit=100');
    await waitFor(() => expect(screen.getByText(/已采纳并立项 CASE-9/)).toBeInTheDocument());
    expect((screen.getByLabelText('建议状态筛选') as HTMLSelectElement).value).toBe('confirmed');
    // A1 采纳后变为 confirmed, 与 A2 一起出现在当前 confirmed 列表中 (不是旧筛选的全量结果)
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    expect(document.querySelector('[data-advice-id="A1"] [data-testid="advice-state"]')).toHaveTextContent('已立项 CASE-9');
  });

  it('竞态: 动作进行中切换筛选后当前筛选加载失败 → 动作完成仍按当前筛选重载, 错误态不被清成假空态', async () => {
    const advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolvePost: ((r: unknown) => void) | undefined;
    const listUrls: string[] = [];
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            version: 'v1',
            items: [{ id: 'INTEL1', intel_domain: 'security_tech', payload: { summary: '测试已确认情报' } }],
            counts: {},
          }),
        });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url === '/api/v1/advice/generate' && method === 'POST') {
        return new Promise(resolve => { resolvePost = resolve; });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listCalls += 1;
        listUrls.push(url);
        if (listCalls === 1) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: advice, counts: {} }) });
        }
        return Promise.resolve({
          ok: false,
          status: 503,
          statusText: 'Service Unavailable',
          json: () => Promise.resolve({
            code: 'UNAVAILABLE',
            message: listCalls === 2 ? 'confirmed list down' : 'confirmed still down',
          }),
        });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    fireEvent.change(screen.getByLabelText('已确认情报'), { target: { value: 'INTEL1' } });
    fireEvent.click(screen.getByTestId('advice-generate-btn'));
    await waitFor(() => expect(resolvePost).toBeTruthy());

    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    const firstError = await screen.findByTestId('advice-load-error');
    expect(firstError).toHaveTextContent('confirmed list down');
    expect(screen.queryByTestId('advice-row')).toBeNull();
    expect(screen.queryByText(/暂无建议/)).toBeNull();

    resolvePost!({
      ok: true,
      json: () => Promise.resolve({ version: 'v1', items: [draft('GEN1', 'protection', 'draft')], failed: false }),
    });

    // 动作完成后的重载仍按当前筛选 confirmed 发起 (不是动作开始时的无筛选 GET)
    await waitFor(() => expect(listUrls).toHaveLength(3));
    expect(listUrls.slice(1)).toEqual([
      '/api/v1/advice?status=confirmed&limit=100',
      '/api/v1/advice?status=confirmed&limit=100',
    ]);
    await waitFor(() => expect(screen.getByTestId('advice-load-error')).toHaveTextContent('confirmed still down'));
    expect(screen.getByText(/已生成 1 条建议草稿/)).toBeInTheDocument();
    expect(screen.queryByTestId('advice-row')).toBeNull();
    expect(screen.queryByText(/暂无建议/)).toBeNull();
  });

  it('竞态: 动作完成后当前筛选重载失败 → 更早的在途 GET 迟到失败不覆盖当前错误态', async () => {
    const advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolvePost: ((r: unknown) => void) | undefined;
    let rejectOlderGet: ((e: unknown) => void) | undefined;
    const listUrls: string[] = [];
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            version: 'v1',
            items: [{ id: 'INTEL1', intel_domain: 'security_tech', payload: { summary: '测试已确认情报' } }],
            counts: {},
          }),
        });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url === '/api/v1/advice/generate' && method === 'POST') {
        return new Promise(resolve => { resolvePost = resolve; });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listCalls += 1;
        listUrls.push(url);
        if (listCalls === 1) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: advice, counts: {} }) });
        }
        if (listCalls === 2) {
          return new Promise((_resolve, reject) => { rejectOlderGet = reject; });
        }
        return Promise.resolve({
          ok: false,
          status: 503,
          statusText: 'Service Unavailable',
          json: () => Promise.resolve({ code: 'UNAVAILABLE', message: 'confirmed down after action' }),
        });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    fireEvent.change(screen.getByLabelText('已确认情报'), { target: { value: 'INTEL1' } });
    fireEvent.click(screen.getByTestId('advice-generate-btn'));
    await waitFor(() => expect(resolvePost).toBeTruthy());

    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(listUrls).toHaveLength(2));
    expect(rejectOlderGet).toBeTruthy();

    resolvePost!({
      ok: true,
      json: () => Promise.resolve({ version: 'v1', items: [draft('GEN1', 'protection', 'draft')], failed: false }),
    });
    await waitFor(() => expect(listUrls).toHaveLength(3));
    expect(listUrls[2]).toBe('/api/v1/advice?status=confirmed&limit=100');
    await waitFor(() => expect(screen.getByTestId('advice-load-error')).toHaveTextContent('confirmed down after action'));

    // 更早的 confirmed GET (动作完成前发出) 迟到失败: 序号已过期, 不得覆盖当前错误文案
    rejectOlderGet!(new Error('older confirmed failure'));
    await new Promise(r => setTimeout(r, 0));
    const alert = screen.getByTestId('advice-load-error');
    expect(alert).toHaveTextContent('confirmed down after action');
    expect(alert).not.toHaveTextContent('older confirmed failure');
    expect(screen.queryByTestId('advice-row')).toBeNull();
    expect(screen.queryByText(/暂无建议/)).toBeNull();
  });

  it('竞态: 旧筛选 GET 成功迟到不得清掉当前筛选的错误态', async () => {
    const advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolveOldGet: ((r: unknown) => void) | undefined;
    const listUrls: string[] = [];
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], counts: {} }) });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listUrls.push(url);
        if (listUrls.length === 1) {
          return new Promise(resolve => { resolveOldGet = resolve; });
        }
        return Promise.resolve({
          ok: false,
          status: 503,
          statusText: 'Service Unavailable',
          json: () => Promise.resolve({ code: 'UNAVAILABLE', message: 'confirmed list down' }),
        });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(listUrls).toHaveLength(1));
    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getByTestId('advice-load-error')).toHaveTextContent('confirmed list down'));
    expect(listUrls).toEqual([
      '/api/v1/advice?limit=100',
      '/api/v1/advice?status=confirmed&limit=100',
    ]);

    resolveOldGet!({ ok: true, json: () => Promise.resolve({ version: 'v1', items: advice, counts: {} }) });
    await new Promise(r => setTimeout(r, 0));
    expect(screen.getByTestId('advice-load-error')).toHaveTextContent('confirmed list down');
    expect(screen.queryByTestId('advice-row')).toBeNull();
    expect(screen.queryByText(/暂无建议/)).toBeNull();
  });

  it('FR-3 三态化: low_relevance=1 行渲染「低相关」徽标, =0 行不渲染', async () => {
    mockStore([
      draft('LOW1', 'protection', 'draft', null, 1),
      draft('NORM1', 'detection', 'draft'),
    ]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    const badges = screen.getAllByTestId('advice-low-relevance');
    expect(badges).toHaveLength(1);
    expect(badges[0]).toHaveTextContent('低相关');
    // FR-2 provider 标注: trial 行 provider=sensenova, 普通行 provider=pi, 均须渲染
    const rows = screen.getAllByTestId('advice-row');
    const texts = rows.map((r) => r.textContent ?? '');
    expect(texts.some((t) => t.includes('sensenova'))).toBe(true);
    expect(texts.some((t) => t.includes('pi'))).toBe(true);
  });

  it('C-8: 未选择情报时生成按钮禁用, 不发 POST; 页面无自由文本 ID 输入框', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
    expect(screen.queryByPlaceholderText(/ID/)).toBeNull(); // 手填 ID 输入框 = 0
    expect(screen.getByTestId('advice-intel-select')).toBeInTheDocument();
    expect(screen.getByTestId('advice-generate-btn')).toBeDisabled();
    const posts = mockFetch.mock.calls.filter(([, init]) => init?.method === 'POST');
    expect(posts).toHaveLength(0);
  });

  it('C-8: ?intel_ref= 上下文带入 → 下拉预选并可生成', async () => {
    window.history.replaceState({}, '', '/action?intel_ref=INTEL1');
    try {
      mockStore([]);
      render(<AdviceQueuePanel />);
      await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
      await waitFor(() =>
        expect((screen.getByTestId('advice-intel-select') as HTMLSelectElement).value).toBe('INTEL1'));
      fireEvent.click(screen.getByTestId('advice-generate-btn'));
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
      const post = mockFetch.mock.calls.find(([url, init]) => url === '/api/v1/advice/generate' && init?.method === 'POST');
      expect(JSON.parse(String(post?.[1]?.body ?? '{}')).intel_ref).toBe('INTEL1');
    } finally {
      window.history.replaceState({}, '', '/');
    }
  });

  it('?advice_id= 上下文带入 → 定位并高亮该条建议; 不在列表 → 显式提示', async () => {
    window.history.replaceState({}, '', '/action?advice_id=A2');
    try {
      mockStore([draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'draft')]);
      const view = render(<AdviceQueuePanel />);
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
      expect(document.querySelector('[data-advice-id="A2"]')?.getAttribute('data-focused')).toBe('true');
      expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBeNull();
      view.unmount();

      window.history.replaceState({}, '', '/action?advice_id=GONE');
      mockStore([draft('A1', 'protection', 'draft')]);
      render(<AdviceQueuePanel />);
      await waitFor(() => expect(screen.getByTestId('advice-focus-missing')).toHaveTextContent('GONE'));
    } finally {
      window.history.replaceState({}, '', '/');
    }
  });

  it('运行期 query 变化 (路由导航) → 目标行定位/高亮随之更新, 清除后恢复', async () => {
    mockStore([draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'draft')]);
    const router = createMemoryRouter(
      [{ path: '*', element: <AdviceQueuePanel /> }],
      { initialEntries: ['/action?advice_id=A1'] },
    );
    render(<RouterProvider router={router} />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBe('true');

    await router.navigate('/action?advice_id=A2');
    await waitFor(() =>
      expect(document.querySelector('[data-advice-id="A2"]')?.getAttribute('data-focused')).toBe('true'));
    expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBeNull();
    expect(screen.queryByTestId('advice-focus-missing')).toBeNull();

    await router.navigate('/action?advice_id=GONE');
    await waitFor(() => expect(screen.getByTestId('advice-focus-missing')).toHaveTextContent('GONE'));

    await router.navigate('/action');
    await waitFor(() => expect(screen.queryByTestId('advice-focus-missing')).toBeNull());
    expect(document.querySelector('[data-advice-id="A2"]')?.getAttribute('data-focused')).toBeNull();
  });

  it('脱离路由时 popstate 变化 → ?advice_id= 目标定位更新', async () => {
    window.history.replaceState({}, '', '/action?advice_id=A1');
    try {
      mockStore([draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'draft')]);
      render(<AdviceQueuePanel />);
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
      expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBe('true');
      window.history.replaceState({}, '', '/action?advice_id=A2');
      fireEvent(window, new PopStateEvent('popstate'));
      await waitFor(() =>
        expect(document.querySelector('[data-advice-id="A2"]')?.getAttribute('data-focused')).toBe('true'));
      expect(document.querySelector('[data-advice-id="A1"]')?.getAttribute('data-focused')).toBeNull();
    } finally {
      window.history.replaceState({}, '', '/');
    }
  });

  it('生成建议: 选择已确认情报后 POST /generate 并刷新出新草稿', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('已确认情报'), { target: { value: 'INTEL1' } });
    fireEvent.click(screen.getByTestId('advice-generate-btn'));
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByText(/已生成 1 条建议草稿/)).toBeInTheDocument();
    const post = mockFetch.mock.calls.find(([url, init]) => url === '/api/v1/advice/generate' && init?.method === 'POST');
    expect(JSON.parse(String(post?.[1]?.body ?? '{}')).intel_ref).toBe('INTEL1');
  });

  it('展示服务端风险标注: detection 需验证 / emergency 限授权环境', async () => {
    mockStore([draft('A1', 'detection', 'draft'), draft('A2', 'emergency', 'confirmed')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
    const notices = screen.getAllByTestId('advice-notice').map(n => n.textContent);
    expect(notices).toEqual(expect.arrayContaining(['AI 草稿，需验证', '仅限授权环境']));
  });

  // ── T1 / AC-08 派生状态四态 (R-08) ──────────────────────────────
  // WHY: escalate 只回填 case_id 不改 status (后端事实), 若 UI 只看 status,
  // 已立项建议会被误显示为「待审/可立项」→ 用户重复立项。判定必须用 case_id。
  it('派生四态定义 (PRD §6.3): draft/confirmed±case_id/dismissed', () => {
    const d = (status: AdviceStatus, caseId: string | null) =>
      draft('X', 'protection', status, caseId) as unknown as AdviceDraft;
    expect(deriveAdviceState(d('draft', null)).label).toBe('待你审');
    expect(deriveAdviceState(d('confirmed', null)).label).toBe('已采纳，可立项');
    expect(deriveAdviceState(d('confirmed', 'CASE-7')).label).toBe('已立项 CASE-7');
    expect(deriveAdviceState(d('dismissed', null)).label).toBe('已驳回（可重新生成）');
  });

  it('回归: confirmed + case_id 行显示「已立项 CASE-9」而非待审/可立项', async () => {
    mockStore([draft('A1', 'protection', 'confirmed', 'CASE-9')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByTestId('advice-state')).toHaveTextContent('已立项 CASE-9');
    expect(screen.queryByText('待你审')).not.toBeInTheDocument();
    expect(screen.queryByText('已采纳，可立项')).not.toBeInTheDocument();
    expect(screen.queryByTestId('advice-escalate')).not.toBeInTheDocument();
  });

  it('采纳并立项成功: POST /adopt → 行转「已立项 CASE-9」', async () => {
    mockStore([draft('A1', 'detection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-adopt'));
    await waitFor(() => expect(screen.getByTestId('advice-state')).toHaveTextContent('已立项 CASE-9'));
    expect(screen.getByText(/已采纳并立项 CASE-9/)).toBeInTheDocument();
    const post = mockFetch.mock.calls.find(([url, init]) => url === '/api/v1/advice/A1/adopt' && init?.method === 'POST');
    expect(post).toBeTruthy();
  });

  it('AC-09: adopt 失败 (ok:false+retry:true) → 提示「已采纳，立项失败可重试」且保留立项入口', async () => {
    mockStore([draft('A1', 'detection', 'draft')], { adoptFails: true });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-adopt'));
    await waitFor(() => expect(screen.getByText(/已采纳，立项失败可重试/)).toBeInTheDocument());
    expect(screen.getByText(/case service unavailable/)).toBeInTheDocument();
    // 行保持 confirmed 未立项态, 仍有「采纳并立项」重试按钮 (item 43: 单一入口承接重试) — 不得静默吞中间态
    expect(screen.getByTestId('advice-state')).toHaveTextContent('已采纳，可立项');
    expect(screen.getByTestId('advice-adopt')).toBeInTheDocument();
    expect(screen.getByTestId('advice-adopt')).toHaveTextContent('采纳并立项');
  });

  it('驳回引导填理由: 点驳回出现理由输入, 确认后 POST dismiss', async () => {
    mockStore([draft('A1', 'protection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-dismiss'));
    const reason = screen.getByTestId('advice-dismiss-reason');
    fireEvent.change(reason, { target: { value: '与本单位技术栈无关' } });
    fireEvent.click(screen.getByTestId('advice-dismiss-confirm'));
    await waitFor(() => expect(screen.getByTestId('advice-state')).toHaveTextContent('已驳回'));
    const post = mockFetch.mock.calls.find(([url, init]) => url === '/api/v1/advice/A1/dismiss' && init?.method === 'POST');
    expect(post).toBeTruthy();
    // B3.1/AC-07: 理由必须随请求体发出 —— 只断言 POST 不断言 body 会放过"理由被静默丢弃"的断线
    expect(JSON.parse(String(post![1].body))).toEqual({ reason: '与本单位技术栈无关' });
  });

  // ── FR-12 AI 质检 (role=advice × advisor-qa) ──────────────────────
  it('FR-12 AI 质检: 点按钮 POST /qa → 显示 verdict / issues / summary, 不改变状态', async () => {
    mockStore([draft('A1', 'detection', 'draft')], {
      qaVerdict: 'needs_fix',
      qaIssues: ['缺少风险标注'],
    });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-qa'));
    await waitFor(() => expect(screen.getByTestId('advice-qa-verdict')).toHaveTextContent('需修改'));
    expect(screen.getByTestId('advice-qa-issues')).toHaveTextContent('缺少风险标注');
    expect(screen.getByTestId('advice-qa-summary')).toHaveTextContent('建议可用但标注不全');
    expect(screen.getByTestId('advice-state')).toHaveTextContent('待你审');
    const post = mockFetch.mock.calls.find(
      ([url, init]) => url === '/api/v1/advice/A1/qa' && init?.method === 'POST',
    );
    expect(post).toBeTruthy();
  });

  it('FR-12 AI 质检 pass → 显示「通过」', async () => {
    mockStore([draft('A1', 'protection', 'draft')], {
      qaVerdict: 'pass',
      qaIssues: [],
    });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-qa'));
    await waitFor(() => expect(screen.getByTestId('advice-qa-verdict')).toHaveTextContent('通过'));
    expect(screen.queryByTestId('advice-qa-issues')).toBeNull();
  });

  it('FR-12 AI 质检失败 (ok:false) → 行内可读错误, 不改状态', async () => {
    mockStore([draft('A1', 'protection', 'draft')], { qaFails: true });
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-qa'));
    await waitFor(() => expect(screen.getByTestId('advice-qa-error')).toHaveTextContent('质检引擎不可用'));
    expect(screen.getByTestId('advice-state')).toHaveTextContent('待你审');
  });

  // ── item 43: 点击级入口收敛 (聚类 3.9「采纳/采用/立项」双按钮合并为单一「采纳并立项」) ──
  it('draft 与 confirmed 未立项行均只显「采纳并立项」单一按钮; confirmed 行点击仍 POST /adopt', async () => {
    mockStore([draft('A1', 'protection', 'draft'), draft('A2', 'protection', 'confirmed')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));

    // A1 (draft) 与 A2 (confirmed 未立项): 同一文案「采纳并立项」, 独立「立项」按钮已删
    expect(screen.getAllByText('采纳并立项').length).toBe(2);
    expect(screen.queryAllByText('立项')).toHaveLength(0);

    // A2 是第二行, 行内读法定位 (避免 getByTestId 多匹配)
    const adoptBtns = screen.getAllByTestId('advice-adopt');
    const row2 = adoptBtns[1]!.closest('[data-testid="advice-row"]')!;
    fireEvent.click(adoptBtns[1]!);
    await waitFor(() =>
      expect(row2.querySelector('[data-testid="advice-state"]')).toHaveTextContent('已立项 CASE-9'),
    );
    const post = mockFetch.mock.calls.find(([url, init]) => url === '/api/v1/advice/A2/adopt' && init?.method === 'POST');
    expect(post).toBeTruthy();
  });

  it('驳回流程点「取消」→ 不发 POST dismiss, 理由输入收起', async () => {
    mockStore([draft('A1', 'protection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('advice-dismiss'));
    expect(screen.getByTestId('advice-dismiss-reason')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('advice-dismiss-cancel'));
    expect(screen.queryByTestId('advice-dismiss-reason')).toBeNull();
    const dismissPosts = mockFetch.mock.calls.filter(
      ([url, init]) => init?.method === 'POST' && url.includes('/dismiss'),
    );
    expect(dismissPosts).toHaveLength(0);
  });

  it('FR-12 刷新后已保存的 body.qa 仍展示 (后端真实持久化形状: verdict/issues/summary + 元数据, 旧行无 ok 键)', async () => {
    const base = draft('A1', 'protection', 'draft');
    const saved = {
      ...base,
      body: {
        ...base.body,
        // 复核 A34: 使用后端 write_qa 真实写入的形状（初版漏 ok/error；此处故意
        // 不带 ok 键以钉住「旧持久化行刷新后仍按成功展示」）
        qa: {
          verdict: 'pass' as const,
          issues: [],
          summary: '无问题',
          checked_at: '2026-12-17T00:00:00+00:00',
          session_key: 'advice:A1',
          skill: 'advisor-qa',
          role: 'advice',
        },
      },
    };
    mockStore([saved as unknown as AdviceDraft]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByTestId('advice-qa-verdict')).toHaveTextContent('通过');
    expect(screen.getByTestId('advice-qa-summary')).toHaveTextContent('无问题');
    expect(screen.queryByTestId('advice-qa-error')).toBeNull();
  });

  // ── 参数化: 五条动作路径慢动作中切换筛选 (DEV-0624) ──
  // generate/generateBatch/act(dismiss)/adopt/runQa 共用同一稳定 load(); 逐路径钉住
  // 「动作完成后的 GET 必用当前筛选」, 且旧筛选结果/旧响应不覆盖当前列表。
  type SlowAction = 'generate' | 'generateBatch' | 'dismiss' | 'adopt' | 'qa';
  const ACTION_POST: Record<SlowAction, string> = {
    generate: '/api/v1/advice/generate',
    generateBatch: '/api/v1/advice/generate-batch',
    dismiss: '/api/v1/advice/A1/dismiss',
    adopt: '/api/v1/advice/A1/adopt',
    qa: '/api/v1/advice/A1/qa',
  };

  it.each<[SlowAction]>([
    ['generate'], ['generateBatch'], ['dismiss'], ['adopt'], ['qa'],
  ])('五路径竞态: 慢速 %s 进行中切换筛选 → 动作完成按当前筛选重载, 旧筛选不覆盖', async (action) => {
    let advice = [draft('A1', 'protection', 'draft'), draft('A2', 'detection', 'confirmed')];
    let resolveAction: ((r: unknown) => void) | undefined;
    const listUrls: string[] = [];
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET';
      if (url.startsWith('/api/org-profiles')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [], total: 0 }) });
      }
      if (url.startsWith('/api/intel/items')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({
          version: 'v1',
          items: [{ id: 'INTEL1', intel_domain: 'security_tech', payload: { summary: '测试已确认情报' } }],
          counts: {},
        }) });
      }
      if (url.startsWith('/api/v1/advice/suppressions')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', date: '2026-12-01', items: [] }) });
      }
      if (url === ACTION_POST[action] && method === 'POST') {
        return new Promise(resolve => { resolveAction = resolve; });
      }
      if (url.startsWith('/api/v1/advice') && method === 'GET') {
        listUrls.push(url);
        const filtered = url.includes('status=confirmed') ? advice.filter(d => d.status === 'confirmed') : advice;
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: filtered, counts: {} }) });
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
    });

    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));

    if (action === 'generate') {
      fireEvent.change(screen.getByLabelText('已确认情报'), { target: { value: 'INTEL1' } });
      fireEvent.click(screen.getByTestId('advice-generate-btn'));
    } else if (action === 'generateBatch') {
      fireEvent.click(screen.getByTestId('advice-generate-batch-btn'));
    } else if (action === 'dismiss') {
      fireEvent.click(screen.getAllByTestId('advice-dismiss')[0]!);
      fireEvent.click(screen.getByTestId('advice-dismiss-confirm'));
    } else if (action === 'adopt') {
      fireEvent.click(screen.getAllByTestId('advice-adopt')[0]!);
    } else {
      fireEvent.click(screen.getAllByTestId('advice-qa')[0]!);
    }
    await waitFor(() => expect(resolveAction).toBeTruthy());

    // 动作进行中切到「已采纳 / 已立项」筛选
    fireEvent.change(screen.getByLabelText('建议状态筛选'), { target: { value: 'confirmed' } });
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect((screen.getByLabelText('建议状态筛选') as HTMLSelectElement).value).toBe('confirmed');
    expect(listUrls).toEqual([
      '/api/v1/advice?limit=100',
      '/api/v1/advice?status=confirmed&limit=100',
    ]);

    // 同步后端状态迁移 + 构造各动作的结果信封
    const gen = draft('GEN1', 'protection', 'draft');
    if (action === 'generate') advice = [gen, ...advice];
    if (action === 'generateBatch') advice = [draft('BG1', 'detection', 'draft'), ...advice];
    if (action === 'dismiss') advice = advice.map(d => (d.id === 'A1' ? draft('A1', 'protection', 'dismissed') : d));
    if (action === 'adopt') advice = advice.map(d => (d.id === 'A1' ? draft('A1', 'protection', 'confirmed', 'CASE-9') : d));
    const responses: Record<SlowAction, unknown> = {
      generate: { ok: true, json: () => Promise.resolve({ version: 'v1', items: [gen], failed: false }) },
      generateBatch: { ok: true, json: () => Promise.resolve({ version: 'v1', processed: 1, created: 1, failed: [] }) },
      dismiss: { ok: true, json: () => Promise.resolve({ version: 'v1', advice: draft('A1', 'protection', 'dismissed') }) },
      adopt: { ok: true, json: () => Promise.resolve({ version: 'v1', ok: true, phase: 'done', retry: false, error: null, advice: draft('A1', 'protection', 'confirmed', 'CASE-9') }) },
      qa: { ok: true, json: () => Promise.resolve({ version: 'v1', result: { advice_id: 'A1', session_key: 'advice:A1', role: 'advice', skill: 'advisor-qa', ok: true, verdict: 'pass', issues: [], summary: null, error: null, checked_at: '2026-12-18T00:00:00+00:00' } }) },
    };
    resolveAction!(responses[action]);

    // 动作完成后的重载必须带当前筛选 (status=confirmed), 不得用动作开始时的旧筛选重载
    await waitFor(() => expect(listUrls).toHaveLength(3));
    expect(listUrls[2]).toBe('/api/v1/advice?status=confirmed&limit=100');
    expect((screen.getByLabelText('建议状态筛选') as HTMLSelectElement).value).toBe('confirmed');
    if (action === 'adopt') {
      // A1 采纳后变 confirmed, 与 A2 一起出现在当前 confirmed 列表
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(2));
      expect(document.querySelector('[data-advice-id="A1"] [data-testid="advice-state"]')).toHaveTextContent('已立项 CASE-9');
    } else {
      // 旧筛选下的 protection 草稿行不得覆盖当前 confirmed 列表
      await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
      expect(screen.queryByText('protection 建议条目')).toBeNull();
    }
  });

  it('列表加载失败 (真实 500 六键信封) → 错误态展示「错误参考 trace_id」; 重试成功清除', async () => {
    const trace = '0123456789abcdef0123456789abcdef';
    mockStore([draft('A1', 'protection', 'draft')]);
    const base = mockFetch.getMockImplementation()!;
    let listCalls = 0;
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      if (url.startsWith('/api/v1/advice?') && (init?.method ?? 'GET') === 'GET') {
        listCalls += 1;
        if (listCalls === 1) {
          return Promise.resolve({
            ok: false, status: 500, statusText: 'Internal Server Error',
            json: () => Promise.resolve({
              code: 'INTERNAL', error_code: 'INTERNAL', retryable: true,
              message: 'Internal server error', trace_id: trace, version: 'x',
            }),
          });
        }
      }
      return base(url, init);
    });
    render(<AdviceQueuePanel />);
    const alert = await screen.findByTestId('advice-load-error');
    expect(alert).toHaveTextContent('Internal server error');
    const traceRef = screen.getByTestId('error-trace-ref');
    expect(traceRef).toHaveTextContent('错误参考');
    expect(traceRef.querySelector('code')).toHaveTextContent(trace);
    fireEvent.click(screen.getByTestId('advice-load-retry'));
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.queryByTestId('advice-load-error')).toBeNull();
    expect(screen.queryByTestId('error-trace-ref')).toBeNull();
  });
});
