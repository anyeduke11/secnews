/**
 * shell/pipe 单测 — 共享管道拉取 (宽容壳快照 vs 严格工作台口径) 与重叠重拉竞态。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { PipeProvider, fetchPipe, fetchPipeStrict, usePipe } from './pipe';
import { getSourceHealth } from '../api/sources';
import { getKlPipelineStats } from '../api/pipeline';
import { getMetric } from '../api/shared';

vi.mock('../api/sources', () => ({ getSourceHealth: vi.fn() }));
vi.mock('../api/pipeline', () => ({ getKlPipelineStats: vi.fn() }));
vi.mock('../api/shared', () => ({ getMetric: vi.fn() }));

const mockHealth = vi.mocked(getSourceHealth);
const mockStats = vi.mocked(getKlPipelineStats);
const mockMetric = vi.mocked(getMetric);

const HEALTH_OK = {
  sources: [{ category: 'security', source_name: 'FreeBuf', status: 'active' }],
  registered_total: 19,
  registered_active: 18,
  registered_stale: 0,
  registered_dead: 1,
};
const STATS_OK = {
  funnel: [{ stage: 'kl:raw', count: 12 }],
  queue: { pending: 1, running: 0, error: 0 },
};

function Probe() {
  const { pipe, loading, error, reload } = usePipe();
  return (
    <div>
      <span data-testid="total">{pipe ? pipe.total : 'none'}</span>
      <span data-testid="funnel">{pipe?.funnel ? pipe.funnel.length : 'none'}</span>
      <span data-testid="loading">{String(loading)}</span>
      <span data-testid="error">{error ?? ''}</span>
      <button type="button" onClick={reload}>reload</button>
    </div>
  );
}

describe('shell/pipe — 单次共享拉取与严格/宽容口径', () => {
  beforeEach(() => {
    mockHealth.mockReset();
    mockStats.mockReset();
    mockMetric.mockReset();
  });

  it('两个子请求都成功: fetchPipe / fetchPipeStrict 复用同一组请求且快照一致', async () => {
    mockHealth.mockResolvedValue(HEALTH_OK as never);
    mockStats.mockResolvedValue(STATS_OK);
    const snap = await fetchPipe();
    expect(snap.total).toBe(19);
    expect(snap.health).toBe('良好');
    expect(snap.funnel).toEqual(STATS_OK.funnel);
    expect(snap.queue).toEqual(STATS_OK.queue);
    expect(mockHealth).toHaveBeenCalledTimes(1);
    expect(mockStats).toHaveBeenCalledTimes(1);

    const strict = await fetchPipeStrict();
    expect(strict.total).toBe(19);
    expect(mockHealth).toHaveBeenCalledTimes(2);
    expect(mockStats).toHaveBeenCalledTimes(2);
  });

  it('stats 失败: 壳宽容 fetchPipe 保留可用源健康快照并降级 funnel/queue, 严格口径抛错', async () => {
    mockHealth.mockResolvedValue(HEALTH_OK as never);
    mockStats.mockRejectedValue(new Error('stats down'));
    const snap = await fetchPipe();
    expect(snap.total).toBe(19);
    expect(snap.active).toBe(18);
    expect(snap.health).toBe('良好');
    expect(snap.funnel).toBeNull();
    expect(snap.queue).toBeNull();
    await expect(fetchPipeStrict()).rejects.toThrow('stats down');
  });

  it('health 失败: 壳宽容 fetchPipe 不抛错且保持空快照降级, 严格口径抛错', async () => {
    mockHealth.mockRejectedValue(new Error('health down'));
    mockStats.mockResolvedValue(STATS_OK);
    const snap = await fetchPipe();
    expect(snap.total).toBe(0);
    expect(snap.health).toBe('--');
    expect(snap.funnel).toEqual(STATS_OK.funnel);
    await expect(fetchPipeStrict()).rejects.toThrow('health down');
  });

  it('PipeProvider 重叠 reload: 乱序响应下只采用最新一次 (含错误不被旧失败覆盖)', async () => {
    const pending: Array<{ resolve: (v: unknown) => void; reject: (e: unknown) => void }> = [];
    mockHealth.mockImplementation(() => new Promise((resolve, reject) => {
      pending.push({ resolve, reject });
    }) as never);
    mockStats.mockResolvedValue(STATS_OK);
    render(<PipeProvider><Probe /></PipeProvider>);
    await waitFor(() => expect(pending).toHaveLength(1));
    fireEvent.click(screen.getByText('reload'));
    await waitFor(() => expect(pending).toHaveLength(2));
    // 最新 (#2) 先成功
    pending[1].resolve({ ...HEALTH_OK, registered_total: 19 });
    await waitFor(() => expect(screen.getByTestId('total')).toHaveTextContent('19'));
    expect(screen.getByTestId('loading')).toHaveTextContent('false');
    // 过期 (#1) 迟到且失败: 不得覆盖快照或写入错误
    pending[0].reject(new Error('stale pipe failure'));
    await new Promise(r => setTimeout(r, 0));
    expect(screen.getByTestId('total')).toHaveTextContent('19');
    expect(screen.getByTestId('error')).toHaveTextContent('');
    expect(screen.getByTestId('loading')).toHaveTextContent('false');
  });
});
