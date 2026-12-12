/**
 * ReviewMode.test.tsx — Phase 17 间隔复习模式测试
 *
 * 覆盖:
 * - 空状态 (无到期复习)
 * - 卡片渲染
 * - 评分按钮点击
 * - 完成屏幕
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ReviewMode } from './ReviewMode';
import { postAttentionEvent } from '../../api/knowledge';

// FR-13: 复习卡埋点 (view/dwell) 走 postAttentionEvent — 本测试聚焦复习主链,
// 将其打桩为 no-op, 避免占用 mockFetch 的 mockImplementationOnce 序列位;
// getKnowledgeItem 保持真实 (fetch 驱动, calledUrls 断言依赖)。
vi.mock('../../api/knowledge', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/knowledge')>();
  return { ...actual, postAttentionEvent: vi.fn(() => Promise.resolve({})) };
});

// Mock fetch globally
const mockFetch = vi.fn();
global.fetch = mockFetch;

/** 全部请求 URL (DEV-0479: 断言 hotspot 类型不发 knowledge detail 请求) */
function calledUrls(): string[] {
  return mockFetch.mock.calls.map(c => String(c[0]));
}

function mockResponse(data: unknown) {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve(data),
  } as Response);
}

function createMockReview(entityId: string, index: number, entityType = 'knowledge_item') {
  return {
    id: index + 1,
    entity_type: entityType,
    entity_id: entityId,
    easiness: 2.5,
    interval: 1,
    repetitions: 0,
    due_at: new Date().toISOString(),
    last_grade: null,
    last_reviewed_at: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };
}

function createMockDetail(entityId: string) {
  return {
    id: entityId,
    title: `Knowledge Item ${entityId}`,
    source: 'test',
    source_url: `https://example.com/${entityId}`,
    domain: 'security',
    tags: ['security', 'ai'],
    concepts: ['concept-a'],
    mastered: 0,
    content: 'This is the detailed content of the knowledge item for review.',
  };
}

describe('ReviewMode', () => {
  beforeEach(() => {
    mockFetch.mockReset();
  });

  it('shows empty state when no due reviews', async () => {
    mockFetch.mockImplementation(() =>
      mockResponse({ version: '1.0', count: 0, items: [] })
    );

    render(<ReviewMode />);

    await waitFor(() => {
      expect(screen.getByText('暂无到期复习')).toBeInTheDocument();
    });
  });

  it('renders review card with knowledge item', async () => {
    const review = createMockReview('k-review-1', 0);
    const detail = createMockDetail('k-review-1');

    // First call: due reviews, Second call: knowledge detail
    mockFetch
      .mockImplementationOnce(() =>
        mockResponse({ version: '1.0', count: 1, items: [review] })
      )
      .mockImplementationOnce(() => mockResponse(detail));

    render(<ReviewMode />);

    // Wait for the card title to appear (appears on front + back of card)
    await waitFor(() => {
      const elements = screen.getAllByText('Knowledge Item k-review-1');
      expect(elements.length).toBeGreaterThanOrEqual(1);
    });

    // The card should show tags (security appears as both tag and domain)
    expect(screen.getAllByText('security').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('ai')).toBeInTheDocument();

    // Progress indicator
    expect(screen.getByText('第 1 / 1 张')).toBeInTheDocument();
  });

  it('flips card and shows grade buttons', async () => {
    const review = createMockReview('k-review-2', 0);
    const detail = createMockDetail('k-review-2');

    mockFetch
      .mockImplementationOnce(() =>
        mockResponse({ version: '1.0', count: 1, items: [review] })
      )
      .mockImplementationOnce(() => mockResponse(detail));

    render(<ReviewMode />);

    // Wait for card to render
    await waitFor(() => {
      const elements = screen.getAllByText('Knowledge Item k-review-2');
      expect(elements.length).toBeGreaterThanOrEqual(1);
    });

    // Click to flip the card
    const flipButton = screen.getByRole('button', { name: /翻转卡片/ });
    fireEvent.click(flipButton);

    // After flipping, grade buttons should appear
    await waitFor(() => {
      expect(screen.getByLabelText('评分 0: 完全忘记')).toBeInTheDocument();
      expect(screen.getByLabelText('评分 5: 完全牢记')).toBeInTheDocument();
    });
  });

  it('submits grade and shows completion screen', async () => {
    const review = createMockReview('k-review-3', 0);
    const detail = createMockDetail('k-review-3');

    mockFetch
      .mockImplementationOnce(() =>
        mockResponse({ version: '1.0', count: 1, items: [review] })
      )
      .mockImplementationOnce(() => mockResponse(detail))
      .mockImplementationOnce(() =>
        mockResponse({
          version: '1.0',
          status: 'ok',
          item: { ...review, last_grade: 4, interval: 6, repetitions: 1 },
        })
      );

    render(<ReviewMode />);

    // Wait for card, flip it
    await waitFor(() => {
      const elements = screen.getAllByText('Knowledge Item k-review-3');
      expect(elements.length).toBeGreaterThanOrEqual(1);
    });

    fireEvent.click(screen.getByRole('button', { name: /翻转卡片/ }));

    // Click grade 4
    await waitFor(() => {
      expect(screen.getByLabelText('评分 4: 基本掌握')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('评分 4: 基本掌握'));

    // Should show completion screen
    await waitFor(() => {
      expect(screen.getByText('复习完成！')).toBeInTheDocument();
    });

    // Stats should be displayed
    expect(screen.getByText('本次共复习 1 张卡片')).toBeInTheDocument();
    expect(screen.getByText('通过')).toBeInTheDocument();
  });

  // DEV-0479 显示异常回归钉: 复习队列真实数据是 hotspot 类型 (sm2_reviews.entity_type),
  // 旧实现一律调 /api/knowledge/items/{id} → hotspot id 不存在 → 卡片回退裸 entity_id。
  it('hotspot 类型用 enrich 标题渲染, 且不发 knowledge detail 请求', async () => {
    const review = {
      ...createMockReview('ai_小互AI_1b8d52a1396d', 0, 'hotspot'),
      // enrich=1 后端的附加字段 (review_enrich.py 契约)
      title: '某条真实资讯标题',
      url: 'https://example.com/news/1',
      category: 'ai',
      excerpt: '这是资讯摘要原文。',
    };

    mockFetch.mockImplementationOnce(() =>
      mockResponse({ version: '1.0', count: 1, items: [review] })
    );

    render(<ReviewMode />);

    await waitFor(() => {
      expect(screen.getAllByText('某条真实资讯标题').length).toBeGreaterThanOrEqual(1);
    });
    // 主标题不得是裸 entity_id
    expect(screen.queryByText('ai_小互AI_1b8d52a1396d')).toBeNull();
    // 不得请求 knowledge detail (hotspot 不在 knowledge_items 表)
    expect(calledUrls().some(u => u.includes('/api/knowledge/items/'))).toBe(false);
    // enrich 必须开启
    expect(calledUrls().some(u => u.includes('/api/reviews/due') && u.includes('enrich=1'))).toBe(true);
    // 原文外链渲染
    expect(screen.getByText(/打开原文/)).toBeInTheDocument();
  });

  it('FR-13: knowledge_item 卡片显示 → view 埋点上报', async () => {
    vi.mocked(postAttentionEvent).mockClear();
    mockFetch
      .mockImplementationOnce(() =>
        mockResponse({ version: '1.0', count: 1, items: [createMockReview('k-attn-1', 0)] })
      )
      .mockImplementationOnce(() => mockResponse(createMockDetail('k-attn-1')));

    render(<ReviewMode />);
    await waitFor(() => {
      expect(screen.getAllByText('Knowledge Item k-attn-1').length).toBeGreaterThanOrEqual(1);
    });

    expect(postAttentionEvent).toHaveBeenCalledWith(
      expect.objectContaining({ item_id: 'k-attn-1', event_type: 'view' }),
    );
  });

  it('FR-13: hotspot 类型卡片不报 view 埋点 (后端 record_event 会拒 404)', async () => {
    vi.mocked(postAttentionEvent).mockClear();
    const review = {
      ...createMockReview('reddit_x_1b8d52a1396d', 0, 'hotspot'),
      title: '一条资讯标题',
      url: 'https://example.com/n/1',
      category: 'ai',
      excerpt: '摘要。',
    };
    mockFetch
      .mockImplementationOnce(() =>
        mockResponse({ version: '1.0', count: 1, items: [review] })
      );

    render(<ReviewMode />);
    await waitFor(() => {
      expect(screen.getAllByText('一条资讯标题').length).toBeGreaterThanOrEqual(1);
    });
    expect(postAttentionEvent).not.toHaveBeenCalled();
  });

  it('源条目已删除 → 显示孤儿标记而非裸 ID 主标题', async () => {
    const review = {
      ...createMockReview('reddit_IT之家_b05ae429e1e2', 0, 'hotspot'),
      title: null,
      url: null,
      category: null,
      excerpt: null,
    };

    mockFetch.mockImplementationOnce(() =>
      mockResponse({ version: '1.0', count: 1, items: [review] })
    );

    render(<ReviewMode />);

    await waitFor(() => {
      expect(screen.getAllByText('源条目已删除').length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText(/评分后离开队列/)).toBeInTheDocument();
    // entity_id 仅作次级信息出现, 不作 h4 主标题
    const headings = screen.getAllByRole('heading', { level: 4 });
    expect(headings.every(h => !h.textContent?.includes('reddit_IT之家'))).toBe(true);
  });
});