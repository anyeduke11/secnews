/**
 * CollectionScheduleInfo — B-5 出口守卫 (DEV-0500 独立复核补)
 * 意图: 审计 FULLSITE P1-5 验收「常规模式正则扫 /api/ 命中 = 0」——
 * 采集调度卡描述文案已改为「来自系统健康检查」(原为端点路径调试文案),
 * 有数据 / 无数据两种渲染态都不得出现 /api/ 字样。
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render } from '@testing-library/react';
import { CollectionScheduleInfo } from './CollectionScheduleInfo';

describe('CollectionScheduleInfo — B-5 出口: 常规模式文案无 /api/', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('有数据态: 渲染间隔/最近运行/任务数, 文案无 /api/ 端点', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({
      collect_interval_seconds: 900,
      components: {
        collectors: { last_run: '2026-12-06T10:00:00+00:00' },
        scheduler: { details: [{ id: 'collect' }, { id: 'trend' }] },
      },
    }), { status: 200 }))));
    const { container, findByText } = render(<CollectionScheduleInfo />);
    await findByText('2 个');
    expect(container.textContent).toContain('来自系统健康检查');
    expect(container.textContent).not.toMatch(/\/api\//);
  });

  it('无数据/失败态: 占位渲染同样无端点调试文案', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('offline'))));
    const { container } = render(<CollectionScheduleInfo />);
    expect(container.querySelector('[data-testid="collection-schedule-info"]')).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/\/api\//);
  });
});
