/**
 * ProviderHealthPanel — v0.10.0 FR-6 契约测试。
 *
 * 断言编码 WHY:
 * - degraded 由后端 `routing.allowed` 决定，前端不复刻判定集（单一真相源）：
 *   前端若再自算，就会出现「面板标 degraded、路由仍放行」或反向的错位（R4 N-R4-1..3）；
 * - `routing` 缺失（旧后端 / 取数失败）时退回保守展示，只认 breaker open，不猜 5m / 7 日；
 * - 1m/5m/60m 三窗口原样呈现，前端不另算成功率；
 * - 无 provider 记录显示空态。
 */
import { it, expect, vi, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ProviderHealthPanel } from './ProviderHealthPanel';

interface Routing {
  allowed: boolean;
  reasons: string[];
  /** 后端判定并透传的 7 日降级结论；前端不算阈值（PRD FR-6 / R8）。 */
  seven_day_degraded?: boolean;
  /** 近 24h 灾难性失败（失败率 ≥80% 样本≥4 或连败 ≥5）—— 后端判定并透传。 */
  recent_24h_degraded?: boolean;
  /** 后端门禁走了异常分支 → 上述值为 fallback，面板提示「降级判定不可用」。 */
  degraded_unknown?: boolean;
}

interface Stats7d {
  total: number;
  failures: number;
  success_rate: number | null;
  p95_latency_ms: number | null;
  last_error: string | null;
  last_error_at: string | null;
  source: string;
  baseline_at?: string | null;
  baseline_reason?: string | null;
  excluded_pre_baseline_total?: number;
  excluded_pre_baseline_failures?: number;
}

function provider(name: string, rate60: number, state: string, routing: Routing | null = null) {
  return {
    provider: name,
    windows: {
      '1m': { total: 10, failures: Math.round(rate60 * 10), failure_rate: rate60 },
      '5m': { total: 100, failures: Math.round(rate60 * 100), failure_rate: rate60 },
      '60m': { total: 1000, failures: Math.round(rate60 * 1000), failure_rate: rate60 },
    },
    unhealthy: rate60 >= 0.5,
    breaker: { state },
    thresholds: { min_samples: 4 },
    stats_7d: {
      total: 100,
      failures: Math.round(rate60 * 100),
      success_rate: (1 - rate60) as number | null,
      p95_latency_ms: 321 as number | null,
      last_error: null as string | null,
      last_error_at: null as string | null,
      source: 'llm_usage_log (7d)',
    } as Stats7d,
    routing,
  };
}

function mockFetch(payload: unknown, ok = true) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
    ok, status: ok ? 200 : 500, json: () => Promise.resolve(payload),
  }));
}

afterEach(() => vi.unstubAllGlobals());

it('degrades provider with 5m failure ≥20% or open breaker', async () => {
  mockFetch({
    ok: true,
    providers: {
      agnes: provider('agnes', 0.82, 'open', { allowed: false, reasons: ['breaker'] }),
      pi: provider('pi', 0.10, 'closed', { allowed: true, reasons: [] }),
    },
  });
  render(<ProviderHealthPanel />);

  const rows = await screen.findAllByTestId('provider-row');
  expect(rows).toHaveLength(2);
  expect(rows[0]).toHaveTextContent('agnes');
  expect(rows[0]).toHaveTextContent('82.0%');
  expect(rows[0]).toHaveTextContent('degraded');
  expect(rows[1]).toHaveTextContent('pi');
  expect(rows[1]).not.toHaveTextContent('degraded');
  expect(screen.getByTestId('degraded-banner')).toHaveTextContent('外部 provider degraded 1');
});

it('外部仍有健康通道时，横幅不得宣称由 pi 承接', async () => {
  mockFetch({
    ok: true,
    providers: {
      agnes: provider('agnes', 0.82, 'open', { allowed: false, reasons: ['breaker'] }),
      qiniu: provider('qiniu', 0, 'closed', { allowed: true, reasons: [] }),
      pi: provider('pi', 0, 'closed', { allowed: true, reasons: [] }),
    },
  });
  render(<ProviderHealthPanel />);
  const banner = await screen.findByTestId('degraded-banner');
  expect(banner).toHaveTextContent('外部 provider degraded 1');
  expect(banner).toHaveTextContent('仍有健康通道承接');
  expect(banner).not.toHaveTextContent('由兜底通道 pi 承接');
});

it('外部全断且 pi 自身不可用时，横幅如实说明 pi 不可用', async () => {
  mockFetch({
    ok: true,
    providers: {
      agnes: provider('agnes', 0.82, 'open', { allowed: false, reasons: ['breaker'] }),
      pi: provider('pi', 0, 'open', { allowed: false, reasons: ['breaker'] }),
    },
  });
  render(<ProviderHealthPanel />);
  const banner = await screen.findByTestId('degraded-banner');
  expect(banner).toHaveTextContent('兜底通道 pi 不可用');
  expect(banner).not.toHaveTextContent('由兜底通道 pi 承接');
});

it('60m 失败 ≥20% 但路由放行 → 不标 degraded（判定只认路由结论，N-R3-1）', async () => {
  const clean = provider('agnes', 0, 'closed', { allowed: true, reasons: [] });
  clean.windows['60m'] = { total: 30, failures: 20, failure_rate: 0.6667 };
  clean.stats_7d = {
    total: 100, failures: 5, success_rate: 0.95, p95_latency_ms: 500,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { agnes: clean } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('66.7%');       // 60m 仍展示
  expect(row).not.toHaveTextContent('degraded'); // 但不参与判定
  expect(screen.queryByTestId('degraded-banner')).toBeNull();
});

it('5m 100% 但路由仍放行（样本不足）→ 不标 degraded（判定只认路由结论）', async () => {
  const thin = provider('agnes', 0, 'closed', { allowed: true, reasons: [] });
  thin.windows['5m'] = { total: 1, failures: 1, failure_rate: 1 };
  thin.stats_7d = {
    total: 100, failures: 5, success_rate: 0.95, p95_latency_ms: 500,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { agnes: thin } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).not.toHaveTextContent('degraded');
});

it('渲染 7 日成功率 / P95 / 最近错误, pi 标注本地通道', async () => {
  const pi = provider('pi', 0.05, 'closed', { allowed: true, reasons: [] });
  pi.stats_7d = {
    total: 1000, failures: 50, success_rate: 0.95, p95_latency_ms: 1200,
    last_error: 'timeout 180s', last_error_at: '2026-12-09T16:00:00+00:00',
    source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('7 日成功率 95.0%');
  expect(row).toHaveTextContent('P95 1200ms');
  expect(row).toHaveTextContent('最近错误 timeout 180s');
  expect(row).toHaveTextContent('本地 pi 通道');
  expect(row).not.toHaveTextContent('degraded');
});

it('24h 指标与 7 日并列展示（stats_24h 成功率 / P95 / 连续失败）', async () => {
  // 复核 A29: 健康面把 24h 与 7 日并列展示（后端 llm_health_snapshot 已返回）。
  const pi = provider('pi', 0.05, 'closed', { allowed: true, reasons: [] });
  Object.assign(pi, {
    stats_24h: {
      total: 20, failures: 5, success_rate: 0.75, p95_latency_ms: 900,
      last_error: null, last_error_at: null, source: 'llm_usage_log (24h)',
      consecutive_failures: 2,
    },
  });
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  await screen.findByTestId('provider-row');
  expect(screen.getByTestId('provider-24h')).toHaveTextContent('24h 成功率 75.0%');
  expect(screen.getByTestId('provider-24h')).toHaveTextContent('P95 900ms');
  expect(screen.getByTestId('provider-24h')).toHaveTextContent('连续失败 2');
  expect(screen.getByTestId('provider-7d')).toHaveTextContent('7 日成功率');
});

it('24h 灾难性失败（reasons 含 24h）→ 标 degraded 并显示「24h 灾难性失败」', async () => {
  const pi = provider('pi', 1, 'closed', {
    allowed: false, reasons: ['24h'], recent_24h_degraded: true,
  });
  Object.assign(pi, {
    stats_24h: {
      total: 6, failures: 6, success_rate: 0, p95_latency_ms: null,
      last_error: 'timeout 100s', last_error_at: null, source: 'llm_usage_log (24h)',
      consecutive_failures: 6,
    },
  });
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('degraded');
  expect(screen.getByTestId('provider-reasons')).toHaveTextContent('24h 灾难性失败');
});

it('7 日失败 ≥20%（路由排除）→ 标 degraded 并显示原因', async () => {
  const p = provider('agnes', 0, 'closed', { allowed: false, reasons: ['7d'] });
  p.stats_7d = {
    total: 100, failures: 30, success_rate: 0.7, p95_latency_ms: 800,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { agnes: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('degraded');
  expect(screen.getByTestId('provider-reasons')).toHaveTextContent('7 日失败 ≥20%');
});

it('routing 缺失（旧后端）→ 只认 breaker open，不臆测 5m / 7 日', async () => {
  const old = provider('agnes', 0.9, 'closed');
  old.stats_7d.success_rate = 0.1;          // 7 日极差
  old.windows['5m'] = { total: 100, failures: 90, failure_rate: 0.9 };
  mockFetch({ ok: true, providers: { agnes: old } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).not.toHaveTextContent('degraded');
});

it('pi 被 7 日豁免（routing 放行）但后端标 seven_day_degraded → 显示「7 日降级 · 仍承接」', async () => {
  // D18：pi 降为三云主链下的兜底通道，保留 7 日豁免（routing.allowed=true），
  // 但 PRD 要求「pi degraded 时必须 UI 标注」。判定由后端给出，前端只呈现。
  const pi = provider('pi', 0, 'closed', {
    allowed: true, reasons: [], seven_day_degraded: true,
  });
  pi.stats_7d = {
    total: 1000, failures: 320, success_rate: 0.68, p95_latency_ms: 90045,
    last_error: 'pi timeout after 90s', last_error_at: '2026-12-10T00:00:00+00:00',
    source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('本地 pi 通道');
  expect(row).toHaveTextContent('7 日降级 · 仍承接');
  // 不能被计成「路由 excluded」，否则会误导成「默认路由已不用 pi」
  expect(row).not.toHaveTextContent('degraded');
  expect(screen.queryByTestId('degraded-banner')).toBeNull();
});

it('前端不复刻阈值：7 日 32% 失败但后端未标降级 → 不显示「7 日降级」', async () => {
  // 关键守卫（PRD FR-6 / R8 阻塞 3）：判定只有一处实现。即使 stats_7d 数字
  // 看起来够差，只要后端 routing.seven_day_degraded 为 false，前端就不得自己
  // 用 20% 阈值算出一个「降级」。这条若失败，说明前端又复刻了阈值。
  const pi = provider('pi', 0, 'closed', {
    allowed: true, reasons: [], seven_day_degraded: false,
  });
  pi.stats_7d = {
    total: 1000, failures: 320, success_rate: 0.68, p95_latency_ms: 1200,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).not.toHaveTextContent('7 日降级');
});

it('后端缺 seven_day_degraded（旧后端）→ 按未降级处理，不自己算', async () => {
  const pi = provider('pi', 0, 'closed', { allowed: true, reasons: [] });
  pi.stats_7d = {
    total: 100, failures: 90, success_rate: 0.1, p95_latency_ms: 900,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { pi } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).not.toHaveTextContent('7 日降级');
});

it('breaker_verdict=stale → 标签显示 stale，不再显示裸 half_open（与 routing 对齐）', async () => {
  // 回归背景: half_open 且探针滞留超时时，路由会重新授予探针并放行
  // （routing.allowed=true），但裸 breaker.state 仍是 half_open。若面板照抄
  // state，读者会看到「探针在途」+「允许调用」两个相反结论。
  const p = provider('pi', 0, 'half_open', { allowed: true, reasons: [] });
  (p as { breaker_verdict?: string }).breaker_verdict = 'stale';
  p.stats_7d = {
    total: 1000, failures: 600, success_rate: 0.4, p95_latency_ms: 90000,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
  };
  mockFetch({ ok: true, providers: { pi: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('stale');
  expect(row).not.toHaveTextContent('half_open');
});

it('breaker_verdict=probing → warn 语气（不是 neutral 灰）', async () => {
  // 回归背景（R9 非阻塞 6）: 加 probing tone 时没有测试覆盖，删掉那行仍全绿。
  // probing = open 但恢复期已过，下一次调用即探针并放行 —— 是「正在试探」而非
  // 「已恢复」，用 ok 会误读成健康，用 neutral 则与「未知」混淆。
  const p = provider('agnes', 0, 'open', { allowed: true, reasons: [] });
  (p as { breaker_verdict?: string }).breaker_verdict = 'probing';
  mockFetch({ ok: true, providers: { agnes: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('probing');
  // warn 档位 = b-none；neutral 档位 = b-disc
  const badge = row.querySelector('.badge.b-none');
  expect(badge).not.toBeNull();
  expect(badge).toHaveTextContent('probing');
  expect(row.querySelector('.badge.b-disc')).toBeNull();
});

it('无 breaker_verdict（旧后端）→ 退回裸 state', async () => {
  const p = provider('agnes', 0, 'half_open', { allowed: false, reasons: ['breaker'] });
  mockFetch({ ok: true, providers: { agnes: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('half_open');
});

it('degraded_unknown → 显示「降级判定不可用」，不把未知显示成正常', async () => {
  // 后端门禁走异常分支时，seven_day_degraded/allowed 都是 fallback（fail-open）。
  // 若不提示，用户会从一个降级中的 pi 行上读到「一切正常」。
  const p = provider('pi', 0, 'closed', {
    allowed: true, reasons: [], seven_day_degraded: false, degraded_unknown: true,
  });
  mockFetch({ ok: true, providers: { pi: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('降级判定不可用');
});

it('429 冷却原因 + 限流计数 + 并发占用展示（2026-12-19）', async () => {
  const p = {
    ...provider('sensenova', 0.05, 'closed', { allowed: false, reasons: ['429'] }),
    rate_limit: { hits_429: 3, skipped_calls: 2, cooldown_remaining_s: 12.4, last_retry_after_s: 4 },
    concurrency: { size: 1, in_flight: 1, waiting: 2 },
  };
  mockFetch({ ok: true, providers: { sensenova: p } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).toHaveTextContent('degraded');
  expect(screen.getByTestId('provider-reasons')).toHaveTextContent('429 限流冷却');
  const rl = screen.getByTestId('provider-rate-limit');
  expect(rl).toHaveTextContent('429 3 次');
  expect(rl).toHaveTextContent('冷却 13s');
  expect(rl).toHaveTextContent('冷却跳过 2');
  expect(rl).toHaveTextContent('Retry-After 4s');
  const cc = screen.getByTestId('provider-concurrency');
  expect(cc).toHaveTextContent('并发 1/1');
  expect(cc).toHaveTextContent('等待 2');
});

it('无限流/并发字段时不渲染对应行（2026-12-19）', async () => {
  const p = provider('agnes', 0.05, 'closed', { allowed: true, reasons: [] });
  mockFetch({ ok: true, providers: { agnes: p } });
  render(<ProviderHealthPanel />);

  await screen.findByTestId('provider-row');
  expect(screen.queryByTestId('provider-rate-limit')).toBeNull();
  expect(screen.queryByTestId('provider-concurrency')).toBeNull();
});

it('限流全零/并发 size=null 时不渲染对应行（2026-12-19）', async () => {
  const p = {
    ...provider('agnes', 0.05, 'closed', { allowed: true, reasons: [] }),
    rate_limit: { hits_429: 0, skipped_calls: 0, cooldown_remaining_s: 0, last_retry_after_s: null },
    concurrency: { size: null, in_flight: 0, waiting: 0 },
  };
  mockFetch({ ok: true, providers: { agnes: p } });
  render(<ProviderHealthPanel />);

  await screen.findByTestId('provider-row');
  expect(screen.queryByTestId('provider-rate-limit')).toBeNull();
  expect(screen.queryByTestId('provider-concurrency')).toBeNull();
});

it('空 provider 记录显示空态', async () => {
  mockFetch({ ok: true, providers: {} });
  render(<ProviderHealthPanel />);
  expect(await screen.findByText(/暂无 provider 调用记录/)).toBeInTheDocument();
});

it('接口失败显示错误与重试', async () => {
  mockFetch({}, false);
  render(<ProviderHealthPanel />);
  expect(await screen.findByText(/健康度读取失败/)).toBeInTheDocument();
});

it('显示评估基线说明 (2026-12-19 轮换后聚合只看基线后调用)', async () => {
  const agnes = provider('agnes', 0, 'closed', { allowed: true, reasons: [] });
  agnes.stats_7d = {
    total: 0, failures: 0, success_rate: null, p95_latency_ms: null,
    last_error: null, last_error_at: null, source: 'llm_usage_log (7d)',
    baseline_at: '2026-12-19T01:30:00+00:00',
    baseline_reason: 'key + endpoint rotation',
    excluded_pre_baseline_total: 871,
    excluded_pre_baseline_failures: 871,
  };
  mockFetch({ ok: true, providers: { agnes } });
  render(<ProviderHealthPanel />);

  const row = await screen.findByTestId('provider-row');
  expect(row).not.toHaveTextContent('degraded');
  expect(screen.getByTestId('stats-baseline-note')).toHaveTextContent('基线 2026-12-19 起');
  expect(screen.getByTestId('stats-baseline-note')).toHaveTextContent('近7日基线前排除 871 次');
});
