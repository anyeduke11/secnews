/**
 * WorkbenchKpiPanel — AC-15 日粒度渲染契约 (v0.8.12 B4.1)
 *
 * 断言编码 WHY:
 * - 面板原样渲染后端分子/分母: K1 分子含「AI 判无关阻断」(2/5), 若前端自行
 *   只数 case 格与 harness「(case+suppressed)/n」口径断裂;
 * - value=null (0 分母) 渲染「—」而非 0% — 「无样本」与「完成率为零」语义不同;
 * - K3 主列 = with_advice (harness 主列口径), overall 只进 title;
 * - 空态给「无判定数据」引导, 错误态 role=alert 不白屏。
 */
import { it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { WorkbenchKpiPanel } from './WorkbenchKpiPanel';

function day(over: Record<string, unknown> = {}) {
  return {
    date: '2026-12-01',
    entries_judged: 5,
    drafts_created: 2,
    suppressions_created: 3,
    k1: { value: 0.4, numerator: 2, denominator: 5, case_entries: 1, suppressed_ai_entries: 1 },
    k2: { value: 0.4, numerator: 2, denominator: 5 },
    k3: { value: 0.7, overall: 0.28, with_advice: 0.7, numerator: 1.4, denominator: 2, judged_entries: 5 },
    k4: { value: 0.2, numerator: 1, denominator: 5, auto_excluded: 1 },
    k5: { value: 1, numerator: 3, denominator: 3, reverted_rows: 0 },
    ...over,
  };
}

function mockFetch(payload: unknown) {
  const fn = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(payload) });
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

it('D7: 三内核卡片渲染 (K1 转化+溯源 / K2 回执 / K3 boost_applied), 旧 K1~K5 折叠为决策漏斗', async () => {
  mockFetch({
    version: 'v0.9.0', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
    items: [day()],
    notes: {},
    kernels: {
      window_days: 7,
      k1: { value: 0.0633, numerator: 79, denominator: 1248, trace_rate: 1, traced: 12, intel_rows: 12, source: 'scripts/drill_v3.py' },
      k2: { window_days: 7, auto_run_7d: 5, pi_executed_7d: 5, runs_7d: 5, with_artifact: 5, with_receipt: 5, receipt_rate: 1, queued_over_24h: 0, source: 'kpi_service.run_receipt_stats' },
      k3: { latest_boost_applied: 33, sum_boost_applied: 60, runs_with_meta: 2, last_run_at: '2026-12-01T00:00:00+00:00', source: 'job_runs.meta_json' },
    },
  });
  render(<WorkbenchKpiPanel />);
  await screen.findByTestId('kernel-kpis');
  expect(screen.getByTestId('kernel-k1')).toHaveTextContent('6.3%');
  expect(screen.getByTestId('kernel-k1')).toHaveTextContent('溯源率 100.0%');
  expect(screen.getByTestId('kernel-k1')).toHaveTextContent('79/1248');
  expect(screen.getByTestId('kernel-k2')).toHaveTextContent('100.0%');
  expect(screen.getByTestId('kernel-k2')).toHaveTextContent('自动执行 5');
  expect(screen.getByTestId('kernel-k3')).toHaveTextContent('33');
  expect(screen.getByTestId('kernel-k3')).toHaveTextContent('累计 60');
  // 旧 K1~K5 收进「决策漏斗」折叠区
  const funnel = screen.getByTestId('funnel-kpi');
  expect(funnel.querySelector('summary')?.textContent).toContain('决策漏斗');
  expect(funnel).toContainElement(screen.getByTestId('kpi-table'));
});

function kernelsPayload(k3: Record<string, unknown>) {
  return {
    window_days: 7,
    k1: { value: 0, numerator: 0, denominator: 1, trace_rate: 0, traced: 0, intel_rows: 0, source: 'x' },
    k2: { window_days: 7, auto_run_7d: 0, pi_executed_7d: 0, runs_7d: 0, with_artifact: 0, with_receipt: 0, receipt_rate: 0, queued_over_24h: 0, source: 'x' },
    k3: { latest_boost_applied: null, sum_boost_applied: 0, runs_with_meta: 0, last_run_at: null, source: 'x', ...k3 },
  };
}

it('K3 三态: runs_with_meta=0 显示「未落账」而不是 —', async () => {
  mockFetch({
    version: 'v0.10.0', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
    items: [day()], notes: {}, kernels: kernelsPayload({ runs_with_meta: 0 }),
  });
  render(<WorkbenchKpiPanel />);

  const state = await screen.findByTestId('kernel-k3-state');
  expect(state).toHaveTextContent('未落账');
  expect(state).not.toHaveTextContent('—');
  expect(state).toHaveAttribute('data-state', 'missing');
  expect(screen.getByTestId('kernel-k3')).toHaveTextContent('等待下一次 advice_auto_tick 落 meta');
});

it('K3 三态: tick 已落账但 boost=0 显示 0 与「无 boost」', async () => {
  mockFetch({
    version: 'v0.10.0', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
    items: [day()], notes: {},
    kernels: kernelsPayload({ runs_with_meta: 2, latest_boost_applied: 0, sum_boost_applied: 0 }),
  });
  render(<WorkbenchKpiPanel />);

  const state = await screen.findByTestId('kernel-k3-state');
  expect(state).toHaveTextContent('0');
  expect(state).toHaveAttribute('data-state', 'zero');
  expect(screen.getByTestId('kernel-k3')).toHaveTextContent('最近一次 tick 无 boost');
});

it('K1~K5 日粒度表格渲染, 分子/分母与 notes 口径透传 (AC-15)', async () => {
  mockFetch({
    version: 'v0.8.12', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
    items: [day()],
    notes: { k1: 'K1 = 立项 ∪ AI 判无关阻断 ÷ 参与判定条目', k3: 'overall 与 with_advice 双口径' },
  });
  render(<WorkbenchKpiPanel />);
  const row = await screen.findByTestId('kpi-row');
  // K1: 分子 2 = case 1 + AI 阻断 1 (suppressed 必须计入, 后端算好前端原样显示)
  const k1 = screen.getAllByTestId('kpi-k1')[0];
  expect(row).toHaveTextContent('2026-12-01');
  expect(k1).toHaveTextContent('40.0%');
  expect(k1).toHaveTextContent('2/5');
  expect(k1.getAttribute('title')).toContain('立项 1 + AI 阻断 1');
  expect(k1.getAttribute('title')).toContain('K1 = 立项 ∪ AI 判无关阻断');
  // K3 主列 with_advice, overall 只进 title
  const k3 = screen.getAllByTestId('kpi-k3')[0];
  expect(k3).toHaveTextContent('0.70');
  expect(k3.getAttribute('title')).toContain('overall 0.28');
});

it('value=null (无样本日) 渲染「—」不得伪装成 0%', async () => {
  mockFetch({
    version: 'v0.8.12', days: 2, window: { start: '2026-11-30', end: '2026-12-01' },
    items: [day(), day({
      entries_judged: 0, drafts_created: 0, suppressions_created: 0,
      k1: { value: null, numerator: 0, denominator: 0, case_entries: 0, suppressed_ai_entries: 0 },
      k2: { value: null, numerator: 0, denominator: 0 },
      k3: { value: null, overall: null, with_advice: null, numerator: 0, denominator: 0, judged_entries: 0 },
      k4: { value: null, numerator: 0, denominator: 0, auto_excluded: 0 },
      k5: { value: null, numerator: 0, denominator: 0, reverted_rows: 0 },
    })],
    notes: {},
  });
  render(<WorkbenchKpiPanel />);
  await waitFor(() => expect(screen.getAllByTestId('kpi-row').length).toBe(2));
  const emptyDay = screen.getAllByTestId('kpi-row')[1];
  expect(emptyDay).toHaveTextContent('—');
  expect(emptyDay).not.toHaveTextContent('0.0%');
});

it('窗口内全零 → 空态引导文案 (不是报错)', async () => {
  mockFetch({
    version: 'v0.8.12', days: 7, window: { start: '2026-11-25', end: '2026-12-01' },
    items: [day({
      entries_judged: 0, drafts_created: 0, suppressions_created: 0,
      k1: { value: null, numerator: 0, denominator: 0, case_entries: 0, suppressed_ai_entries: 0 },
      k2: { value: null, numerator: 0, denominator: 0 },
      k3: { value: null, overall: null, with_advice: null, numerator: 0, denominator: 0, judged_entries: 0 },
      k4: { value: null, numerator: 0, denominator: 0, auto_excluded: 0 },
      k5: { value: null, numerator: 0, denominator: 0, reverted_rows: 0 },
    })],
    notes: {},
  });
  render(<WorkbenchKpiPanel />);
  await waitFor(() => expect(screen.getByTestId('kpi-empty')).toBeInTheDocument());
});

it('接口失败 → role=alert 提示条, 不白屏', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network down')));
  render(<WorkbenchKpiPanel />);
  await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument());
  expect(screen.getByRole('alert')).toHaveTextContent('决策 KPI 不可用: network down');
});
