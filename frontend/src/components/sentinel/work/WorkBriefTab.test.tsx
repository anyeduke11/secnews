/**
 * WorkBriefTab colocated 测试 (item 42 — Top 10 聚类 3.1「/action 同屏入口」现状钉死)。
 *
 * 契约 (消融分析 §6 #1): 本 tab 的「去」入口:
 * - 「更换资讯」→ onGoIntel (context-bar + 分析输入两处)
 * - 「追问 Hotspot」→ onOpenHotspot(lead.id) (无 lead 时 disabled)
 * - 分析输入条目 → onOpenHotspot(h.id)
 * - 行动清单「去行动」→ onGoAction(a.id) (item 43: 术语统一)
 * - 「复制」→ navigator.clipboard.writeText(body_md)
 */
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { WorkBriefTab } from './WorkBriefTab';
import type { AdviceDraft } from '../../../api/advice';
import type { HotspotItem } from '../../../types';

// 同目录子组件自取数, 本测聚焦 tab 自身入口
vi.mock('./IntelPipelineCard', () => ({ IntelPipelineCard: () => <div data-testid="intel-pipe-stub" /> }));

const hotspot = (id: string): HotspotItem => ({
  id,
  title: `头条 ${id}`,
  source: 'SecWiki',
  url: 'https://example.com/a',
  category: 'security',
  published_at: '2026-12-31T00:00:00+00:00',
});

const adviceDraft = (id = 'ADV-1'): AdviceDraft => ({
  id,
  profile_ref: 'P1',
  intel_ref: 'INTEL1',
  knowledge_refs: [],
  advice_type: 'detection',
  body: { type: 'detection', items: ['补充 EDR 检测规则'], rationale: null },
  match_score: 0.7,
  low_relevance: 0,
  provider: 'pi',
  status: 'draft',
  case_id: null,
  created_at: '2026-12-30T00:00:00+00:00',
  updated_at: '2026-12-30T00:00:00+00:00',
  allowed_actions: [],
});

const defaultProps: Parameters<typeof WorkBriefTab>[0] = {
  brief: {
    brief_date: '2026-12-31', period_no: 1, body_md: '# 简报\n正文',
    stats: {}, status: 'published', source: 'deterministic', created_at: '2026-12-31T00:00:00+00:00',
  } as never,
  briefLoading: false,
  hotspots: [hotspot('H1'), hotspot('H2')],
  advice: [adviceDraft()],
  adviceCounts: { draft: 1 },
  pipe: { total: 3, dead: 0, funnel: null, queue: null },
  onOpenHotspot: () => {},
  onGoIntel: () => {},
  onGoAction: () => {},
};

const render_ = (over: Partial<Parameters<typeof WorkBriefTab>[0]> = {}) => {
  const handlers = {
    onOpenHotspot: vi.fn(),
    onGoIntel: vi.fn(),
    onGoAction: vi.fn(),
  };
  render(<MemoryRouter><WorkBriefTab {...defaultProps} {...over} {...handlers} /></MemoryRouter>);
  return handlers;
};

describe('WorkBriefTab — /action 同屏入口现状 (聚类 3.1)', () => {
  it('「复制」→ navigator.clipboard.writeText(brief.body_md)', () => {
    const writeText = vi.fn(() => Promise.resolve());
    Object.defineProperty(Navigator.prototype, 'clipboard', {
      get: () => ({ writeText }), configurable: true,
    });
    render_();
    fireEvent.click(screen.getByRole('button', { name: '复制' }));
    if (writeText.mock.calls.length === 0) {
      throw new Error('DIAG clipboard typeof=' + typeof (navigator as unknown as { clipboard?: unknown }).clipboard);
    }
    expect(writeText).toHaveBeenCalledWith('# 简报\n正文');
  });

  it('点「追问 Hotspot」→ onOpenHotspot(lead.id)', async () => {
    const h = render_();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: '追问 Hotspot' }));
    expect(h.onOpenHotspot).toHaveBeenCalledWith('H1');
  });

  it('点分析输入条目 → onOpenHotspot(条目 id); 「更换资讯」→ onGoIntel', async () => {
    const h = render_();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /头条 H2/ }));
    expect(h.onOpenHotspot).toHaveBeenCalledWith('H2');
    await user.click(screen.getAllByRole('button', { name: '更换资讯' })[0]);
    expect(h.onGoIntel).toHaveBeenCalledTimes(1);
  });

  it('行动清单「去行动」→ onGoAction(advice.id)', async () => {
    const h = render_();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: '去行动' }));
    expect(h.onGoAction).toHaveBeenCalledWith('ADV-1');
  });

  it('无 lead (hotspots 空) → 「追问 Hotspot」disabled 且不可触发', async () => {
    const h = render_({ hotspots: [] });
    const btn = screen.getByRole('button', { name: '追问 Hotspot' });
    expect(btn).toBeDisabled();
    await userEvent.setup().click(btn);
    expect(h.onOpenHotspot).not.toHaveBeenCalled();
  });

  it('简报正文 H1 剥壳为标题, 不把 `#` 原样漏给用户', () => {
    render_();
    expect(screen.getByText('简报')).toBeInTheDocument();
    expect(screen.queryByText('# 简报')).toBeNull();
    expect(screen.getByText('正文')).toBeInTheDocument();
  });

  it('行动清单失败 → role=alert + 重试按钮, 不伪装成「暂无待确认建议」', () => {
    const onRetryAdvice = vi.fn();
    render_({ advice: [], adviceError: 'synthetic advice failure', onRetryAdvice });
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('行动清单加载失败');
    expect(alert).toHaveTextContent('synthetic advice failure');
    expect(screen.queryByText(/暂无待确认建议/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '重试' }));
    expect(onRetryAdvice).toHaveBeenCalledTimes(1);
  });

  it('资讯输入失败 → role=alert + 重试按钮, 不伪装成「暂无资讯输入」', () => {
    const onRetryHotspots = vi.fn();
    render_({ hotspots: [], hotspotsError: 'synthetic hotspot failure', onRetryHotspots });
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('分析输入加载失败');
    expect(screen.queryByText(/暂无资讯输入/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '重试' }));
    expect(onRetryHotspots).toHaveBeenCalledTimes(1);
  });
});
