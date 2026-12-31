/**
 * AdviceDigestCard colocated 测试 (B4 NAV3 首屏推手轨)。
 * 意图: 首屏不打扰契约 — 无 draft / 接口失败 → 整卡不渲染; 有 draft → 最新一条
 * headline + 可折叠 + CTA 指向 /action。全程 mock api 模块, 不发真实请求。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AdviceDigestCard } from './AdviceDigestCard';

vi.mock('../../../api/advice', () => ({ listAdvice: vi.fn() }));
vi.mock('../../../lib/navTrack', () => ({ trackNav: vi.fn() }));
import { listAdvice } from '../../../api/advice';
import { trackNav } from '../../../lib/navTrack';
const mockList = vi.mocked(listAdvice);
const mockTrack = vi.mocked(trackNav);

const draft = (over: Record<string, unknown> = {}) => ({
  id: 'a1', intel_ref: 'i1', advice_type: 'protection',
  body: { items: ['封堵 IOA 横向移动', '补充 EDR 检测规则'] },
  status: 'draft', match_score: 0.82, created_at: '2026-11-30T00:00:00Z',
  ...over,
});

const render_ = () => render(<MemoryRouter><AdviceDigestCard /></MemoryRouter>);

beforeEach(() => vi.clearAllMocks());
afterEach(() => vi.restoreAllMocks());

describe('AdviceDigestCard', () => {
  it('无 draft → 整卡不渲染 (不打扰主 feed)', async () => {
    mockList.mockResolvedValue({ items: [], total: 0, counts: { draft: 0, confirmed: 0, dismissed: 0 } } as never);
    render_();
    await waitFor(() => expect(mockList).toHaveBeenCalledWith({ status: 'draft', limit: 6 }));
    expect(screen.queryByTestId('advice-digest-card')).toBeNull();
  });

  it('接口失败 → 静默缺席, 不抛错不留占位', async () => {
    mockList.mockRejectedValue(new Error('boom'));
    render_();
    await waitFor(() => expect(mockList).toHaveBeenCalled());
    expect(screen.queryByTestId('advice-digest-card')).toBeNull();
  });

  it('有 draft → 显示最新一条 headline + 类型徽标, CTA 指向 /action, 可折叠', async () => {
    mockList.mockResolvedValue({
      items: [draft(), draft({ id: 'a2', advice_type: 'emergency', created_at: '2026-12-01T00:00:00Z', body: { items: ['应急: 隔离失陷网段'] } })],
      total: 2, counts: { draft: 2, confirmed: 0, dismissed: 0 },
    } as never);
    render_();
    await waitFor(() => expect(screen.getByTestId('advice-digest-card')).toBeInTheDocument());

    // created_at 最新一条 (a2 应急) 为 headline
    screen.getByText('应急: 隔离失陷网段');
    screen.getByText('应急');
    expect(screen.getByText(/另有 1 条待确认/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /去行动队列/ })).toHaveAttribute('href', '/action');

    fireEvent.click(screen.getByRole('button', { name: '收起' }));
    expect(screen.queryByText('应急: 隔离失陷网段')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '展开' }));
    screen.getByText('应急: 隔离失陷网段');
  });

  // ── item 42: 点击级入口钉死 (聚类 3.1「/action 六入口」其一) ──────────────
  it('点「去行动队列」CTA → 导航 /action 并埋点 card_click (target advice:{id})', async () => {
    mockList.mockResolvedValue({
      items: [draft({ id: 'a9' })], total: 1, counts: { draft: 1, confirmed: 0, dismissed: 0 },
    } as never);
    render_();
    await waitFor(() => expect(screen.getByTestId('advice-digest-card')).toBeInTheDocument());
    const cta = screen.getByRole('link', { name: /去行动队列/ });
    fireEvent.click(cta);
    expect(cta).toHaveAttribute('href', '/action');
    expect(mockTrack).toHaveBeenCalledWith('card_click', {
      target: 'advice:a9', path: '/action', layer: 'data', meta: { advice_type: 'protection' },
    });
  });

  it('展开态下点收起/展开按钮 → open 状态翻转 (内容与入口同步消失/恢复)', async () => {
    mockList.mockResolvedValue({
      items: [draft()], total: 1, counts: { draft: 1, confirmed: 0, dismissed: 0 },
    } as never);
    render_();
    await waitFor(() => expect(screen.getByTestId('advice-digest-card')).toBeInTheDocument());
    expect(screen.getByRole('button', { name: '收起' })).toHaveAttribute('aria-expanded', 'true');
    fireEvent.click(screen.getByRole('button', { name: '收起' }));
    expect(screen.queryByRole('link', { name: /去行动队列/ })).toBeNull();
    expect(screen.getByRole('button', { name: '展开' })).toHaveAttribute('aria-expanded', 'false');
  });
});
