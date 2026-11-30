/**
 * OrgProfileCard 测试 — 覆盖列表渲染 / 必填校验 / 新建流程。
 * 直接 mock global.fetch (对齐 MCPSettingsCard.test.tsx 范式)。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { OrgProfileCard } from './OrgProfileCard';

const mockFetch = vi.fn();
global.fetch = mockFetch as unknown as typeof fetch;

function profile(over: Record<string, unknown> = {}) {
  return {
    id: 'P1',
    name: '某银行 SOC',
    industry: '金融',
    tech_stack: ['WAF', 'EDR'],
    compliance_obligations: ['等保2.0'],
    environment: null,
    tlp_preference: 'AMBER',
    status: 'active',
    created_at: '2026-11-29T00:00:00+00:00',
    updated_at: '2026-11-29T00:00:00+00:00',
    ...over,
  };
}

function mockStore(initial: any[] = []) {
  let items = [...initial];
  mockFetch.mockImplementation((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (url.startsWith('/api/org-profiles') && method === 'GET') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items, total: items.length }) });
    }
    if (url === '/api/org-profiles' && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}'));
      const created = profile({ id: 'P-new', name: body.name, tech_stack: body.tech_stack ?? [], compliance_obligations: body.compliance_obligations ?? [] });
      items = [created, ...items];
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', profile: created }) });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'not found' }) });
  });
  return () => items;
}

describe('OrgProfileCard', () => {
  beforeEach(() => { mockFetch.mockReset(); });

  it('渲染已有画像 (名称 / 技术栈 / 合规 / 状态)', async () => {
    mockStore([profile()]);
    render(<OrgProfileCard />);
    await waitFor(() => expect(screen.getByText('某银行 SOC')).toBeInTheDocument());
    expect(screen.getByText(/WAF, EDR/)).toBeInTheDocument();
    expect(screen.getByText(/合规: 等保2.0/)).toBeInTheDocument();
    expect(screen.getByText('启用中')).toBeInTheDocument();
  });

  it('名称为空时不发 POST, 展示校验错误', async () => {
    mockStore([]);
    render(<OrgProfileCard />);
    await waitFor(() => expect(screen.getByText(/暂无画像/)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: '新建画像' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('画像名称不能为空');
    const posts = mockFetch.mock.calls.filter(([, init]) => init?.method === 'POST');
    expect(posts).toHaveLength(0);
  });

  it('新建画像: 提交 POST 并刷新列表', async () => {
    mockStore([]);
    render(<OrgProfileCard />);
    await waitFor(() => expect(screen.getByText(/暂无画像/)).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText('画像名称'), { target: { value: '某能源集团' } });
    fireEvent.change(screen.getByLabelText('技术栈'), { target: { value: '防火墙, SIEM' } });
    fireEvent.click(screen.getByRole('button', { name: '新建画像' }));

    await waitFor(() => expect(screen.getByText('某能源集团')).toBeInTheDocument());
    const post = mockFetch.mock.calls.find(([, init]) => init?.method === 'POST');
    const body = JSON.parse(String(post?.[1]?.body ?? '{}'));
    expect(body.name).toBe('某能源集团');
    expect(body.tech_stack).toEqual(['防火墙', 'SIEM']);
  });
});