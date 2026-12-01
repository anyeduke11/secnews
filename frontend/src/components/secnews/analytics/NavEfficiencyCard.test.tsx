import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { NavEfficiencyCard } from './NavEfficiencyCard';

const ok = (payload: unknown) => ({
  ok: true,
  status: 200,
  json: () => Promise.resolve(payload),
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const fullStats = {
  days: 30,
  total_events: 7,
  page_views: 4,
  clicks: 3,
  unique_paths: 2,
  ctr: 0.75,
  event_buckets: [
    { key: 'page_view', count: 4 },
    { key: 'chip_click', count: 0 },
    { key: 'tab_click', count: 1 },
    { key: 'card_click', count: 2 },
  ],
  menu_buckets: [{ key: 'home', count: 3 }],
  chip_buckets: [{ key: 'card:a', count: 2 }],
  top_paths: [{ path: '/', pv: 3, clicks: 3 }],
};

describe('NavEfficiencyCard', () => {
  it('拉到数据后渲染 KPI / 分布 / 路径', async () => {
    const fetchSpy = vi.fn(() => Promise.resolve(ok(fullStats)));
    vi.stubGlobal('fetch', fetchSpy);

    render(<NavEfficiencyCard />);

    expect(screen.getByText('导航效率')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('路径数')).toBeInTheDocument());
    // CTR 渲染为百分比
    expect(screen.getByText('75%')).toBeInTheDocument();
    // 事件分布 / chip / 路径标题
    expect(screen.getByText('事件分布')).toBeInTheDocument();
    expect(screen.getByText('菜单 (layer) 点击')).toBeInTheDocument();
    expect(screen.getByText('card:a')).toBeInTheDocument();
    // 只请求一次默认 30 天窗口
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/nav/stats?days=30'),
      expect.anything(),
    );
  });

  it('无数据时显示空态', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(ok({ ...fullStats, total_events: 0 }))),
    );

    render(<NavEfficiencyCard />);

    await waitFor(() =>
      expect(screen.getByText(/近 30 天暂无导航埋点/)).toBeInTheDocument(),
    );
  });

  it('非 2xx 呈现错误态 (apiFetch 抛错)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: false,
          status: 500,
          statusText: 'Server Error',
          json: () => Promise.resolve({ detail: 'boom' }),
        }),
      ),
    );

    render(<NavEfficiencyCard />);

    await waitFor(() =>
      expect(screen.getByText(/导航埋点加载失败/)).toBeInTheDocument(),
    );
  });
});
