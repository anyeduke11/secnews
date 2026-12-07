/**
 * DeepReadMode — C-3 (v0.9.0 R2) 深读入口门控守卫
 *
 * 意图: 「仅元数据」条目 (content_tier=stub, md <200B) 不得进入深读 —
 * 页面显式阻断并给出补全路径, 不把空壳喂给后续研判。
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';

const h = vi.hoisted(() => ({ getItem: vi.fn() }));

vi.mock('../../api/knowledge', () => ({
  getKnowledgeItem: h.getItem,
  getKnowledgeItemChunks: vi.fn(() => Promise.resolve({ chunks: [] })),
  getRecommendedKnowledge: vi.fn(() => Promise.resolve({ items: [] })),
  postAttentionEvent: vi.fn(() => Promise.resolve({})),
  KnowledgeApiError: class KnowledgeApiError extends Error {
    status = 0;
  },
}));

import { DeepReadMode } from './DeepReadMode';
import { ToastProvider } from '../../primitives/Toast';

function renderAt(id: string) {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={[`/knowledge/deep-read/${id}`]}>
        <Routes>
          <Route path="/knowledge/deep-read/:id" element={<DeepReadMode />} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  );
}

const baseItem = (over: Record<string, unknown>) => ({
  id: 'k1', title: '条目标题', domain: 'security', topic: '零信任',
  source: 'unittest', lifecycle: 'kl:publish', content: '', ...over,
});

describe('DeepReadMode — C-3 仅元数据不进深读', () => {
  afterEach(() => { h.getItem.mockReset(); });

  it('content_tier=stub: 显式阻断 + 不再渲染正文栏', async () => {
    h.getItem.mockResolvedValue(baseItem({ id: 'k-stub', content_tier: 'stub' }));
    const { container } = renderAt('k-stub');
    await waitFor(() => expect(screen.getByTestId('deep-read-stub-blocked')).toBeInTheDocument());
    expect(screen.getByText('该条目仅含元数据，不进入深读')).toBeInTheDocument();
    // 正文栏 (左栏 article) 未渲染 — 阻断态独占主体
    expect(container.querySelector('article')).toBeNull();
  });

  it('content_tier=full: 正常渲染双栏主体, 无阻断态', async () => {
    h.getItem.mockResolvedValue(baseItem({ id: 'k-full', content: '# 标题\n\n正文内容', content_tier: 'full' }));
    renderAt('k-full');
    await waitFor(() => expect(screen.queryByTestId('deep-read-stub-blocked')).toBeNull());
    expect(screen.getByText('条目标题')).toBeInTheDocument();
  });
});
