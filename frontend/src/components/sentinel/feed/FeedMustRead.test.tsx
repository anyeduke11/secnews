/**
 * FeedMustRead colocated 测试 (item 43 — Top 10 聚类 3.4「头条双入口」合并落地)。
 *
 * 契约 (消融分析 §6 #4 → item 43 决策表): 头条的同屏双「进入深度阅读」入口已合并 —
 * ① DeepReadChip (meta-row) 已删除; ② .readmore 按钮保留为头条唯一入口。
 * 次级重点行的 DeepReadChip 保留 (不同对象, 非同屏冗余)。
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

describe('FeedMustRead — 头条「进入深度阅读」唯一入口 (聚类 3.4, item 43 合并后)', () => {
  it('头条只保留 1 个「进入深度阅读」入口 (readmore), DeepReadChip 已删除', () => {
    render_();
    const readmore = document.querySelector('.readmore') as HTMLButtonElement;
    expect(readmore).toBeTruthy();
    expect(readmore).toHaveTextContent('进入深度阅读');
    // 全区块仅 1 个「进入深度阅读」按钮 (readmore; 次级区未传 secondaries)
    expect(screen.getAllByRole('button', { name: /进入深度阅读/ })).toHaveLength(1);
    expect(document.querySelector('.meta-row .readmore')).toBeNull();
  });

  it('点 readmore 按钮 → navigate /deep/hotspot/{id}', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByRole('button', { name: '进入深度阅读' }));
    expect(mockNavigate).toHaveBeenCalledWith('/deep/hotspot/lead1');
  });

  it('无头条 (lead=null) → 无深度阅读入口, 区块仍渲染', () => {
    render_(null);
    expect(screen.getByTestId('feed-must-read')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /进入深度阅读/ })).toBeNull();
  });
});
