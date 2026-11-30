/**
 * AdviceQueuePanel 测试 — 覆盖列表渲染 / 生成入口 / 确认 → 升格 Case 动作链。
 * mock global.fetch, 用可变内存台账模拟后端状态迁移 (对齐 v1 panels 测试范式)。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { AdviceQueuePanel } from './AdviceQueuePanel';

const mockFetch = vi.fn();
global.fetch = mockFetch as unknown as typeof fetch;

type AdviceType = 'protection' | 'detection' | 'emergency';
type AdviceStatus = 'draft' | 'confirmed' | 'dismissed';

function draft(id: string, adviceType: AdviceType, status: AdviceStatus, caseId: string | null = null) {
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
    match_score: 0.75,
    status,
    case_id: caseId,
    created_at: '2026-11-29T00:00:00+00:00',
    updated_at: '2026-11-29T00:00:00+00:00',
    allowed_actions: [],
  };
}

function mockStore(initial: any[] = []) {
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
    const m = url.match(/^\/api\/v1\/advice\/([^/?]+)\/(confirm|dismiss|escalate)$/);
    if (m && method === 'POST') {
      const [, id, action] = m;
      advice = advice.map(d => (d.id === id ? {
        ...d,
        status: action === 'dismiss' ? 'dismissed' : 'confirmed',
        case_id: action === 'escalate' ? 'CASE-9' : d.case_id,
      } : d));
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ version: 'v1', advice: advice.find(d => d.id === id) }),
      });
    }
    if (url.startsWith('/api/v1/advice') && method === 'GET') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: advice, counts: {} }) });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
  });
}

describe('AdviceQueuePanel', () => {
  beforeEach(() => { mockFetch.mockReset(); });

  it('渲染三类建议中的草稿 (类型 / 状态 / 条目 / 动作)', async () => {
    mockStore([draft('A1', 'protection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));
    expect(screen.getByText('防护')).toBeInTheDocument();
    expect(screen.getByText('草稿', { selector: 'span' })).toBeInTheDocument();
    expect(screen.getByText('protection 建议条目')).toBeInTheDocument();
    expect(screen.getByTestId('advice-confirm')).toBeInTheDocument();
  });

  it('空列表展示引导文案', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
  });

  it('未填情报 ID 时生成按钮给出提示, 不发 POST', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('advice-generate-btn'));
    expect(await screen.findByRole('alert')).toHaveTextContent('请填写已确认的情报 ID');
    const posts = mockFetch.mock.calls.filter(([, init]) => init?.method === 'POST');
    expect(posts).toHaveLength(0);
  });

  it('生成建议: POST /generate 并刷新出新草稿', async () => {
    mockStore([]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getByText(/暂无建议/)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('情报 ID'), { target: { value: 'INTEL1' } });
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

  it('确认 → 升格 Case 动作链: 状态迁移 + 回填 case_id', async () => {
    mockStore([draft('A1', 'detection', 'draft')]);
    render(<AdviceQueuePanel />);
    await waitFor(() => expect(screen.getAllByTestId('advice-row')).toHaveLength(1));

    fireEvent.click(screen.getByTestId('advice-confirm'));
    await waitFor(() => expect(screen.getByText('已确认')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('advice-escalate'));
    await waitFor(() => expect(screen.getByText(/已升格 Case CASE-9/)).toBeInTheDocument());
  });
});