/**
 * AiPulseCard colocated 测试 (B4 NAV3 首屏推手轨)。
 * 意图: 单行脉冲条 — 有数据 → 今日抽取数 + 最活跃概念, 链接 /knowledge;
 * 无数据形态/失败 → 整条不渲染。mock api/knowledge, 不发真实请求。
 * 契约锚点 (全站 E2E 2026-12-01): /api/knowledge/concepts 列表行是
 * title + source_items[] (无 name/item_count), 空 title 行不得渲染成「」。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AiPulseCard } from './AiPulseCard';

vi.mock('../../../api/knowledge', () => ({
  listKnowledgeItems: vi.fn(),
  listKnowledgeConcepts: vi.fn(),
}));
import { listKnowledgeItems, listKnowledgeConcepts } from '../../../api/knowledge';
const mockItems = vi.mocked(listKnowledgeItems);
const mockConcepts = vi.mocked(listKnowledgeConcepts);

const render_ = () => render(<MemoryRouter><AiPulseCard /></MemoryRouter>);

beforeEach(() => vi.clearAllMocks());
afterEach(() => vi.restoreAllMocks());

describe('AiPulseCard', () => {
  it('有数据 → 今日 N 条 + 最活跃概念 (source_items 最多且有名者), 链接 /knowledge', async () => {
    mockItems.mockResolvedValue({ items: [], total: 9 } as never);
    mockConcepts.mockResolvedValue({
      concepts: [
        { slug: 'ransomware', title: '勒索软件', source_items: [1, 2, 3] },
        { slug: 'supply-chain', title: '供应链', source_items: new Array(11) },
        // E2E 回归: 空 title 行即使关联更多也不得当选 (否则渲染「」空占位)
        { slug: 'ghost', title: '', source_items: new Array(50) },
      ],
    } as never);
    render_();
    await waitFor(() => expect(screen.getByTestId('ai-pulse-card')).toBeInTheDocument());

    expect(screen.getByText('今日 9 条')).toBeInTheDocument();
    screen.getByText(/最活跃概念「供应链」/);
    expect(screen.getByTestId('ai-pulse-card')).toHaveAttribute('href', '/knowledge');
    expect(mockItems.mock.calls[0][0]).toMatchObject({ limit: 1 });
    expect(String(mockItems.mock.calls[0][0]!.since)).toBeTruthy();
  });

  it('响应无 total 且无 concepts → 整条不渲染 (不打扰主 feed)', async () => {
    mockItems.mockResolvedValue({} as never);
    mockConcepts.mockResolvedValue({ concepts: [] } as never);
    render_();
    await waitFor(() => expect(mockItems).toHaveBeenCalled());
    expect(screen.queryByTestId('ai-pulse-card')).toBeNull();
  });

  it('接口失败 → 静默缺席', async () => {
    mockItems.mockRejectedValue(new Error('boom'));
    mockConcepts.mockRejectedValue(new Error('boom'));
    render_();
    await waitFor(() => expect(mockConcepts).toHaveBeenCalled());
    expect(screen.queryByTestId('ai-pulse-card')).toBeNull();
  });
});
