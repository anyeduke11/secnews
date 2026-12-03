// frontend/src/components/KnowledgePage.test.tsx
// KnowledgePage 薄壳组件测试 (兼容 App.tsx lazy import)
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route, Navigate } from 'react-router-dom';

// Mock fetch: 根据 URL 返回不同 mock 数据
beforeEach(() => {
  globalThis.fetch = vi.fn((url: string) => {
    if (typeof url === 'string' && url.includes('/api/knowledge/graph')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ nodes: [], edges: [] }),
      }) as any;
    }
    if (typeof url === 'string' && url.includes('/api/knowledge/health')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ total_items: 123, total_concepts: 45 }),
      }) as any;
    }
    if (typeof url === 'string' && url.includes('/api/knowledge/items')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ items: [], total: 0 }),
      }) as any;
    }
    if (typeof url === 'string' && url.includes('/api/knowledge/tasks')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ items: [] }),
      }) as any;
    }
    // 默认健康度响应
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({ total_items: 0, total_concepts: 0, compiled_count: 0, compiled_ratio: 0, orphan_items: 0, stale_concepts: 0, gap_analysis: [] }),
    }) as any;
  }) as any;
});

// 同步引入子组件, 避免 lazy 在测试中需要 Suspense 解析
import { KnowledgePage } from './KnowledgePage';
import { KnowledgeImport } from './knowledge/KnowledgeImport';
import { KnowledgeProcess } from './knowledge/KnowledgeProcess';
import { KnowledgeCompile } from './knowledge/KnowledgeCompile';
import { KnowledgeCompound } from './knowledge/KnowledgeCompound';

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/knowledge" element={<KnowledgePage />}>
          <Route index element={<Navigate to="import" replace />} />
          <Route path="import" element={<KnowledgeImport />} />
          <Route path="process" element={<KnowledgeProcess />} />
          <Route path="compile" element={<KnowledgeCompile />} />
          <Route path="compound" element={<KnowledgeCompound />} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

describe('KnowledgePage (shell)', () => {
  it('renders title and 4 area cards', () => {
    renderAt('/knowledge/import');
    expect(screen.getByText('知识管理')).toBeInTheDocument();
    expect(screen.getByText('信息导入')).toBeInTheDocument();
    expect(screen.getByText('处理数据')).toBeInTheDocument();
    expect(screen.getByText('知识库编译')).toBeInTheDocument();
    expect(screen.getByText('知识复利')).toBeInTheDocument();
  });

  it('renders sub-page content for /knowledge/import', async () => {
    renderAt('/knowledge/import');
    await waitFor(() => {
      expect(screen.getByText('信息导入 · 多源采集入口')).toBeInTheDocument();
    });
  });

  it('renders sub-page content for /knowledge/process', async () => {
    renderAt('/knowledge/process');
    await waitFor(() => {
      // 知识图谱 在 tab chips 和 section header 中都存在, 用 heading 角色筛选
      const heading = screen.getByRole('heading', { name: /知识图谱/ });
      expect(heading).toBeInTheDocument();
    });
  });

  it('fetches /api/knowledge/health for area counts', async () => {
    renderAt('/knowledge/import');
    await waitFor(() => {
      // 经 lib/api apiFetch 统一封装后, fetch 会带上 headers 选项参数
      expect(globalThis.fetch).toHaveBeenCalledWith('/api/knowledge/health', expect.anything());
    });
  });

  it('V9-B5: /knowledge index 渲染四视图主页 (不再重定向 import)', () => {
    render(
      <MemoryRouter initialEntries={['/knowledge']}>
        <Routes>
          <Route path="/knowledge" element={<KnowledgePage />}>
            <Route path="import" element={<KnowledgeImport />} />
          </Route>
        </Routes>
      </MemoryRouter>
    );
    // index 分支 = KnowledgeHomePage (四视图 tab), 不是 KnowledgeLayout/import
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('知识库');
    for (const label of ['知识图谱', '知识体系', 'LLM-Wiki', '知识卡片']) {
      expect(screen.getByRole('tab', { name: label })).toBeInTheDocument();
    }
    expect(screen.queryByText('信息导入 · 多源采集入口')).toBeNull();
  });

  it('ignores onBack prop for backward compatibility (uses internal useGoBack)', () => {
    const onBack = vi.fn();
    expect(() =>
      render(
        <MemoryRouter initialEntries={['/knowledge/import']}>
          <Routes>
            <Route path="/knowledge" element={<KnowledgePage onBack={onBack} />}>
              <Route path="import" element={<KnowledgeImport />} />
            </Route>
          </Routes>
        </MemoryRouter>
      )
    ).not.toThrow();
    expect(onBack).not.toHaveBeenCalled();
  });
});
