/**
 * LearningLoopPanel 测试 (FR-13 / v0.11.0 B5) — 面板三态组件测试 ≥3:
 *  - loading: 请求未返回前渲染骨架 (data-learning-loop="loading")
 *  - error:   加载失败渲染错误态, 点重试重新拉数并恢复
 *  - empty:   0 事件 + 0 adoption → 诚实空态 (未落账徽标 + 埋点已接文案)
 *  - ready:   回流趋势/adoption 历史/boost 数字真实渲染 + demo 诚实披露
 *  - shape:   后端缺字段 (返回 {}) 不崩, 归一化为空态
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { LearningLoopPanel } from './LearningLoopPanel';
import { getLearningLoop } from '../../api/knowledge';

vi.mock('../../api/knowledge', () => ({
  getLearningLoop: vi.fn(),
}));

const mockedGet = vi.mocked(getLearningLoop);

const snap = (over: Record<string, unknown> = {}) => ({
  window_days: 30,
  attention: {
    window_days: 30, total_events: 0, active_days: 0, first_event_at: null,
    last_event_at: null, by_type: {}, daily: [],
  },
  k3: {
    state: 'not_recorded', state_label: '未落账',
    adoptions: { total: 0, real: 0, demo: 0, by_decision: {} },
    recent: [],
    boost: { latest_boost_applied: null, sum_boost_applied: 0, runs_with_meta: 0, last_run_at: null, source: 'job_runs.meta_json (job_type=advice_auto_tick)' },
  },
  dead_letters: { total: 319, unresolved: 317, last_created_at: '2026-09-13 23:50:44' },
  output_dirs: {
    digest: { exists: true, files: 0, newest: null },
    sources: { exists: true, files: 0, newest: null },
    summaries: { exists: true, files: 22, newest: 'weekly-2026-W50.md' },
    feed: { exists: true, files: 5, newest: '2026-11.md' },
  },
  ...over,
} as never);

beforeEach(() => {
  mockedGet.mockReset();
});

describe('LearningLoopPanel — 三态与真实渲染', () => {
  it('loading: 请求未返回时渲染加载骨架', () => {
    mockedGet.mockReturnValue(new Promise(() => {}));
    render(<LearningLoopPanel />);
    expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'loading');
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('error: 加载失败显示错误态, 点重试重新拉数并恢复', async () => {
    mockedGet.mockRejectedValueOnce(new Error('boom'));
    render(<LearningLoopPanel />);
    await waitFor(() =>
      expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'error'),
    );
    expect(screen.getByText('学习回路加载失败')).toBeInTheDocument();
    mockedGet.mockResolvedValueOnce(snap());
    fireEvent.click(screen.getByTestId('learning-loop-retry'));
    await waitFor(() =>
      expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'empty'),
    );
    expect(mockedGet).toHaveBeenCalledTimes(2);
  });

  it('empty: 0 事件 + 0 adoption → K3 未落账徽标 + 诚实空态文案', async () => {
    mockedGet.mockResolvedValue(snap());
    render(<LearningLoopPanel />);
    await waitFor(() =>
      expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'empty'),
    );
    expect(screen.getByTestId('learning-loop-k3-state')).toHaveTextContent('K3 · 未落账');
    expect(screen.getByTestId('learning-loop-trend-empty')).toHaveTextContent('回流尚未发生');
    // 死信与目录数字如实呈现 (不是隐藏)
    expect(screen.getByTestId('learning-loop-statusbar')).toHaveTextContent('317/319');
    expect(screen.getByTestId('learning-loop-statusbar')).toHaveTextContent('22');
  });

  it('ready: 回流趋势/adoption/boost 数字真实渲染 + demo 诚实披露', async () => {
    mockedGet.mockResolvedValue(snap({
      attention: {
        window_days: 30, total_events: 12, active_days: 2,
        first_event_at: '2026-12-12T01:00:00', last_event_at: '2026-12-13T02:00:00',
        by_type: { view: 7, dwell: 5 },
        daily: [{ date: '2026-12-12', count: 7 }, { date: '2026-12-13', count: 5 }],
      },
      k3: {
        state: 'normal', state_label: '正常',
        adoptions: { total: 4, real: 3, demo: 1, by_decision: { adopted: 3, skipped: 1 } },
        recent: [{
          knowledge_id: 'K1', case_id: 'C1', decision: 'adopted', outcome: 'success',
          adopted_at: '2026-12-12T10:00:00Z', decided_by: 'owner', knowledge_title: 'MFA 绕过处置模式',
        }],
        boost: { latest_boost_applied: 2, sum_boost_applied: 5, runs_with_meta: 3, last_run_at: '2026-12-13T00:00:00Z', source: 'job_runs.meta_json (job_type=advice_auto_tick)' },
      },
    }));
    render(<LearningLoopPanel />);
    await waitFor(() =>
      expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'ready'),
    );
    expect(screen.getByTestId('learning-loop-k3-state')).toHaveTextContent('K3 · 正常');
    expect(screen.getByText(/含 1 条演示数据/)).toBeInTheDocument();
    expect(screen.getByTestId('learning-loop-trend')).toHaveTextContent('12 事件 · 2 活跃日');
    expect(screen.getByTestId('learning-loop-adoptions')).toHaveTextContent('MFA 绕过处置模式');
    expect(screen.getByTestId('learning-loop-adoptions')).toHaveTextContent('3 条真实 / 4 条在册');
    expect(screen.getByTestId('learning-loop-statusbar')).toHaveTextContent('窗口 boost 落账 5');
  });

  it('shape: 后端返回缺字段 ({} 桩) 不崩, 归一化为空态', async () => {
    mockedGet.mockResolvedValue({} as never);
    render(<LearningLoopPanel />);
    await waitFor(() =>
      expect(screen.getByTestId('learning-loop-panel')).toHaveAttribute('data-learning-loop', 'empty'),
    );
    expect(screen.getByTestId('learning-loop-k3-state')).toHaveTextContent('未落账');
  });
});
