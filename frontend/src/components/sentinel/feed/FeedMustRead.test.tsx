/**
 * FeedMustRead colocated 测试 (item 42 — Top 10 聚类 3.4「头条双入口」现状钉死)。
 *
 * 契约 (消融分析 §6 #4): 头条有两个同文案「进入深度阅读」入口 —
 * ① DeepReadChip (meta-row, label='进入深度阅读', aria-label 带标题)
 * ② .readmore 按钮 (head-foot, 无 aria-label)
 * 两入口点击均 navigate 到 /deep/hotspot/{id}; 合并删除其一前先用测试钉住现状行为。
 * mock 仅 router; 深度阅读跳转是客户端导航, 不发网络请求。
 */
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>();
  return { ...actual, useNavigate: () => mockNavigate };
});

import { FeedMustRead } from './FeedMustRead';
import type { HotspotItem } from '../../../types';
import type { FeedRowBinding } from './FeedAtoms';

const item = (id: string, over: Partial<HotspotItem> = {}): HotspotItem => ({
  id,
  title: `热点 ${id} 的标题`,
  summary: '摘要正文',
  source: 'SecWiki',
  url: 'https://example.com/a',
  category: 'security',
  published_at: '2026-12-31T00:00:00+00:00',
  score: 88,
  ...over,
});

const binding: FeedRowBinding = {
  interestDomains: [],
  isFavorite: () => false,
  onStar: () => {},
  reactionOf: () => undefined,
  onReact: () => {},
  showReactions: false,
};

const render_ = (lead: HotspotItem | null = item('lead1')) =>
  render(
    <MemoryRouter>
      <FeedMustRead lead={lead} secondaries={[]} itemsCount={1} binding={binding} />
    </MemoryRouter>,
  );

describe('FeedMustRead — 头条双「进入深度阅读」入口 (聚类 3.4)', () => {
  it('渲染两个深度阅读入口: DeepReadChip (带标题 aria-label) 与 readmore 按钮', () => {
    render_();
    const chip = screen.getByRole('button', { name: '对「热点 lead1 的标题」进入深度阅读' });
    const readmore = document.querySelector('.readmore') as HTMLButtonElement;
    expect(chip).not.toBe(readmore); // 双入口 = 两个独立节点, 合并前钉住
    expect(chip).toHaveTextContent('进入深度阅读');
    expect(readmore).toBeTruthy();
    // 全区块共 2 个「进入深度阅读」按钮 (chip + readmore)
    expect(screen.getAllByRole('button', { name: /进入深度阅读/ })).toHaveLength(2);
  });

  it('点 DeepReadChip → navigate /deep/hotspot/{id}', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByRole('button', { name: '对「热点 lead1 的标题」进入深度阅读' }));
    expect(mockNavigate).toHaveBeenCalledWith('/deep/hotspot/lead1');
  });

  it('点 readmore 按钮 → navigate /deep/hotspot/{id} (与 chip 同目标)', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(document.querySelector('.readmore') as HTMLElement);
    expect(mockNavigate).toHaveBeenCalledWith('/deep/hotspot/lead1');
  });

  it('无头条 (lead=null) → 无深度阅读入口, 区块仍渲染', () => {
    render_(null);
    expect(screen.getByTestId('feed-must-read')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /进入深度阅读/ })).toBeNull();
  });
});
