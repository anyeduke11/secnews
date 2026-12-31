/**
 * IntelQueuePanel colocated 测试 (v0.8.10 P2)。
 * 断言: draft 列表渲染 / 域筛选透传 / 抽屉 payload / 确认调用 / unavailable 降级。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, createMemoryRouter, RouterProvider } from 'react-router-dom';
import { IntelQueuePanel } from './IntelQueuePanel';
import type { IntelItem } from '../../../api/intel';

vi.mock('../../../api/intel', () => ({
  listItems: vi.fn(),
  confirmItem: vi.fn(),
  rejectItem: vi.fn(),
  patchItem: vi.fn(),
  batchDisposition: vi.fn(),
}));

import { listItems, confirmItem, rejectItem, batchDisposition } from '../../../api/intel';
const mockList = vi.mocked(listItems);
const mockConfirm = vi.mocked(confirmItem);
const mockReject = vi.mocked(rejectItem);
const mockBatch = vi.mocked(batchDisposition);

function item(over: Partial<IntelItem> = {}): IntelItem {
  return {
    id: 'i1',
    intel_domain: 'vulnerability',
    item_type: 'vulnerability',
    anchor_hotspot_id: 'h1',
    hotspot_ids: ['h1'],
    signal_ref: null,
    payload: { summary: 'CVE-2026-12345 RCE', cve_ids: ['CVE-2026-12345'] },
    confidence: 0.9,
    match_score: 0,
    match_reasons: ['画像未配置（P4 前无 match 依据）'],
    status: 'draft',
    created_by: 'agent',
    reject_reason: null,
    created_at: '2026-11-29T00:00:00+00:00',
    updated_at: '2026-11-29T00:00:00+00:00',
    ...over,
  };
}

const listResponse = (items: IntelItem[]) => ({
  version: 'v', items, counts: { draft: { vulnerability: items.length } },
});

beforeEach(() => vi.clearAllMocks());

describe('IntelQueuePanel', () => {
  it('渲染 draft 摘要, 域筛选透传给 listItems', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    render(<MemoryRouter><IntelQueuePanel intelDomain="vulnerability" /></MemoryRouter>);
    expect(await screen.findByText('CVE-2026-12345 RCE')).toBeTruthy();
    expect(screen.getByText(/漏洞 · 置信 0\.90/)).toBeTruthy();
    expect(mockList).toHaveBeenCalledWith({ status: 'draft', intel_domain: 'vulnerability', limit: 20 });
  });

  it('点击摘要打开抽屉并展示结构化 payload', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    fireEvent.click(await screen.findByText('CVE-2026-12345 RCE'));
    expect(screen.getByTestId('intel-drawer')).toBeTruthy();
    expect(screen.getByText('cve_ids')).toBeTruthy();
    expect(screen.getByText(/画像未配置/)).toBeTruthy();
  });

  it('确认动作调用 confirmItem 后刷新并关闭抽屉, 带上下文直达建议生成 (C-8)', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    mockConfirm.mockResolvedValue({ version: 'v', item: item({ status: 'confirmed' }) });
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    fireEvent.click(await screen.findByText('CVE-2026-12345 RCE'));
    fireEvent.click(screen.getByText('确认'));
    await waitFor(() => expect(mockConfirm).toHaveBeenCalledWith('i1'));
    await waitFor(() => expect(screen.queryByTestId('intel-drawer')).toBeNull());
    // C-8: 确认后给出带 intel_ref 的建议生成入口 (上下文带入 ID)
    const next = screen.getByTestId('intel-confirmed-next');
    expect(next.querySelector('a')?.getAttribute('href')).toBe('/action?intel_ref=i1');
  });

  it('驳回不产生「去生成建议」上下文入口 (仅确认触发)', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    mockReject.mockResolvedValue({ version: 'v', item: item({ status: 'rejected' }) });
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    fireEvent.click(await screen.findByText('CVE-2026-12345 RCE'));
    fireEvent.change(screen.getByLabelText('驳回理由'), { target: { value: '与安全无关' } });
    fireEvent.click(screen.getByText('驳回'));
    await waitFor(() => expect(mockReject).toHaveBeenCalledWith('i1', '与安全无关'));
    await waitFor(() => expect(screen.queryByTestId('intel-drawer')).toBeNull());
    expect(screen.queryByTestId('intel-confirmed-next')).toBeNull();
  });

  it('接口失败 → unavailable 降级, 不伪造数据', async () => {
    mockList.mockRejectedValue(new Error('backend down'));
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    expect(await screen.findByText(/情报接口未就绪 \(unavailable\)/)).toBeTruthy();
  });

  // ── v0.11.0 FR-4: 批量处置 + 自动确认回退 ──────────────────────────

  it('勾选后出现批量条, 批量确认调用 batchDisposition (confirm 计入循环日)', async () => {
    mockList.mockResolvedValue(listResponse([
      item(), item({ id: 'i2', payload: { summary: '第二条待确认' } }),
    ]));
    mockBatch.mockResolvedValue({
      version: 'v', action: 'confirm', ok_count: 2, fail_count: 0,
      results: [{ id: 'i1', ok: true }, { id: 'i2', ok: true }],
    });
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    await screen.findByText('CVE-2026-12345 RCE');
    expect(screen.queryByTestId('intel-batch-bar')).toBeNull();
    fireEvent.click(screen.getByTestId('intel-select-i1'));
    fireEvent.click(screen.getByTestId('intel-select-i2'));
    fireEvent.click(await screen.findByTestId('intel-batch-confirm'));
    await waitFor(() => expect(mockBatch).toHaveBeenCalledWith(['i1', 'i2'], 'confirm'));
    expect(await screen.findByText(/确认 2 条/)).toBeTruthy();
  });

  it('auto 确认行进回退区, 人工确认行不出现; 回退调 batch revert', async () => {
    mockList.mockImplementation(async (params) => {
      if (params?.status === 'confirmed') {
        return {
          version: 'v',
          items: [
            item({ id: 'a1', status: 'confirmed', status_source: 'auto' }),
            item({ id: 'a2', status: 'confirmed', status_source: 'human' }),
          ],
          counts: {},
        };
      }
      return listResponse([]);
    });
    mockBatch.mockResolvedValue({
      version: 'v', action: 'revert', ok_count: 1, fail_count: 0,
      results: [{ id: 'a1', ok: true }],
    });
    render(<MemoryRouter><IntelQueuePanel /></MemoryRouter>);
    const zone = await screen.findByTestId('intel-auto-zone');
    expect(zone.textContent).toContain('自动确认 1 条'); // a2 (human) 不在内
    fireEvent.click(screen.getByText(/查看\/回退/));
    fireEvent.click(screen.getByTestId('intel-revert-a1'));
    await waitFor(() => expect(mockBatch).toHaveBeenCalledWith(['a1'], 'revert'));
  });

  // ── item 42: 点击级导航断言 (聚类 3.1「/action 六入口」IntelQueuePanel 部分) ──
  it('点链路徽标「知识」→ 真实导航 /knowledge', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    const router = createMemoryRouter(
      [{ path: '*', element: <><IntelQueuePanel /><div data-testid="sink" /></> }],
      { initialEntries: ['/work'] },
    );
    render(<RouterProvider router={router} />);
    await screen.findByText('CVE-2026-12345 RCE');
    fireEvent.click(screen.getByText('知识'));
    expect(router.state.location.pathname).toBe('/knowledge');
  });

  it('确认抽屉后点「去生成建议」→ 真实导航 /action?intel_ref=i1 (C-8 上下文带入)', async () => {
    mockList.mockResolvedValue(listResponse([item()]));
    mockConfirm.mockResolvedValue({ version: 'v', item: item({ status: 'confirmed' }) });
    const router = createMemoryRouter(
      [{ path: '*', element: <><IntelQueuePanel /><div data-testid="sink" /></> }],
      { initialEntries: ['/work'] },
    );
    render(<RouterProvider router={router} />);
    fireEvent.click(await screen.findByText('CVE-2026-12345 RCE'));
    fireEvent.click(screen.getByText('确认'));
    await waitFor(() => expect(screen.queryByTestId('intel-drawer')).toBeNull());
    fireEvent.click(await screen.findByText(/去生成建议/));
    expect(router.state.location.pathname).toBe('/action');
    expect(router.state.location.search).toBe('?intel_ref=i1');
  });
});