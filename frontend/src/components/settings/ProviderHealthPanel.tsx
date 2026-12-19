/**
 * ProviderHealthPanel — AI provider 健康与降级可见 (v0.10.0 FR-6), 设置 → AI 分析引擎。
 *
 * 数据: GET /api/observability/llm/health（复用既有 API，不新增端点）。
 * 口径：degraded 不再由前端判定 —— 后端快照带 `routing = _route_gate(consume_probe=False)`，
 * 面板只呈现「这一次调用会不会被放行」及其命中原因（熔断 / 429 冷却 / 7 日 / 24h / 5m）。
 * 判定集单一处，杜绝面板与路由两套口径漂移。
 * 2026-12-19: 追加 429 限流计数/冷却剩余与并发占用展示（只读后端字段）。
 * 1m / 60m 失败率仅作展示，路由从不看这两个窗口。
 * pi 是兜底通道（D18，覆盖 D3=b）：7 日 degraded 仍可承接（保留兜底豁免），故
 * `routing.allowed=true` 且 `reasons=[]`；若 24h / 5m / 熔断命中则同样被排除，不留后门。
 */
import { useCallback, useEffect, useState } from 'react';
import { AsyncState } from '../../primitives/AsyncState';
import { StatusBadge, type StatusTone } from '../../primitives/StatusBadge';
import { useAbortGuard } from '../../hooks/useAbortGuard';

interface ProviderWindow {
  total: number;
  failures: number;
  failure_rate: number;
}

interface ProviderStats7d {
  total: number;
  failures: number;
  success_rate: number | null;
  p95_latency_ms: number | null;
  last_error: string | null;
  last_error_at: string | null;
  source?: string;
  /** 2026-12-19: 凭据/端点轮换后设置的评估基线时刻 (聚合只统计其后调用)。 */
  baseline_at?: string | null;
  baseline_reason?: string | null;
  excluded_pre_baseline_total?: number;
  excluded_pre_baseline_failures?: number;
}

interface ProviderStats24h extends ProviderStats7d {
  /** 近 24h 连续失败次数（后端 `_aggregate` 按 occurred_at ASC 计算）。 */
  consecutive_failures?: number;
}

interface ProviderRouting {
  allowed: boolean;
  reasons: string[];
  /** 7 日失败率是否已达降级线 —— 后端判定并透传，前端不自己算（PRD FR-6）。 */
  seven_day_degraded?: boolean;
  /** 近 24h 灾难性失败（失败率 ≥80% 样本≥4 或连败 ≥5）—— 后端判定并透传。 */
  recent_24h_degraded?: boolean;
  /**
   * 后端门禁走了异常分支（7 日聚合/快照取数失败）→ 上面两个值均为 fallback。
   * 面板据此提示「降级判定暂不可用」，避免把「不知道」显示成「一切正常」。
   */
  degraded_unknown?: boolean;
}

interface ProviderRateLimit {
  hits_429?: number;
  skipped_calls?: number;
  cooldown_remaining_s?: number;
  last_retry_after_s?: number | null;
}

interface ProviderConcurrency {
  size?: number | null;
  in_flight?: number;
  waiting?: number;
}

interface ProviderHealth {
  provider: string;
  windows: Record<string, ProviderWindow>;
  unhealthy: boolean;
  breaker: { state: string };
  thresholds?: { min_samples?: number };
  stats_7d?: ProviderStats7d | null;
  stats_24h?: ProviderStats24h | null;
  /** 2026-12-19: 429 限流观测（后端 RateLimitTracker）。 */
  rate_limit?: ProviderRateLimit;
  /** 2026-12-19: 并发预算占用（后端 concurrency_snapshot 的 llm:<provider> 组）。 */
  concurrency?: ProviderConcurrency;
  /** 后端 `gateway._route_gate(consume_probe=False)` 的现算结论（与路由同一函数）。 */
  routing?: ProviderRouting | null;
  /** 路由口径的 breaker 标签：`stale` = half_open 但探针滞留超时（会重新授予）。 */
  breaker_verdict?: string;
}

interface HealthResponse {
  ok: boolean;
  providers: Record<string, ProviderHealth>;
  error?: string;
}

const BREAKER_TONE: Record<string, StatusTone> = {
  closed: 'ok', half_open: 'warn', open: 'risk',
  // probing = open 但恢复期已过，下一次调用即探针并放行；
  // stale   = half_open 但探针滞留超时，会重新授予并放行。
  // 两者都不是「已恢复」而是「正在试探」，故用 warn 而非 ok。
  probing: 'warn',
  stale: 'warn',
};

function pct(rate: number | null | undefined): string {
  return rate == null ? '—' : `${(rate * 100).toFixed(1)}%`;
}


/**
 * 路由结论的展示标签。key 与后端 `_route_gate().reasons` 一一对应。
 */
const REASON_LABEL: Record<string, string> = {
  breaker: '熔断打开',
  '429': '429 限流冷却',
  '7d': '7 日失败 ≥20%',
  '5m': '5m 失败 ≥20%',
  '24h': '24h 灾难性失败',
};

/**
 * degraded = **路由排除**，直接由后端 `routing.allowed` 决定。
 *
 * 前端不再复刻判定集：判定集只有一处（`gateway._route_gate`），面板只呈现。
 * 早期前端自己算（60m、`unhealthy`、5m），与路由三处漂移，R4 已实测出
 * 「面板标 degraded、路由仍放行」与反向的错位，此版起统一。
 *
 * `routing` 缺失（旧后端 / 取数失败）时退回保守展示：只认 breaker open，
 * 不乱猜 5m / 7 日 —— 缺数据时宁可少标，不可错标。
 */
export function isDegraded(p: ProviderHealth): boolean {
  if (p.routing) return !p.routing.allowed;
  return p.breaker?.state === 'open';
}

/**
 * breaker 的展示标签：优先用后端 `breaker_verdict`（路由口径），退回裸 `state`。
 *
 * 为什么不用裸 `state`: `half_open` + 探针滞留超时时，路由会重新授予探针并放行，
 * 裸 state 仍显示「探针在途」，与同一响应里 `routing.allowed=true` 读起来矛盾。
 * 后端把这种情况标为 `stale`（见 `_breaker_verdict`），面板直接呈现。
 */
export function breakerLabel(p: ProviderHealth): string {
  return p.breaker_verdict ?? p.breaker?.state ?? 'unknown';
}

export function degradeReasons(p: ProviderHealth): string[] {
  const reasons = p.routing?.reasons ?? [];
  return reasons.map(r => REASON_LABEL[r] ?? r);
}

/**
 * 7 日降级是否由后端判定为「已降级」。**只读后端结论，前端不算阈值。**
 *
 * 为什么需要它: pi（2026-12-19 D18 起为三云主链下的兜底通道）保留 7 日豁免，
 * 7 日 degraded 时 `routing.allowed=true` 且 `reasons=[]`，于是 `isDegraded`
 * 为假 → 行上不会出现 degraded 徽标。但 PRD 明确要求「pi degraded 时必须 UI 标注」，
 * 否则用户看到的是「一切正常」而实际兜底通道正在大面积失败。判定由 `route_gate`
 * 产出（`seven_day_degraded`），本函数只做透传 —— 前端不复刻阈值（PRD FR-6，R8 阻塞 3）。
 * 旧后端缺该字段时按「未降级」处理（少标不可错标）。
 */
export function isPiSevenDayDegraded(p: ProviderHealth): boolean {
  return p.routing?.seven_day_degraded === true;
}

export function ProviderHealthPanel() {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const dead = useAbortGuard();

  const reload = useCallback(async () => {
    try {
      const res = await fetch('/api/observability/llm/health', {
        signal: AbortSignal.timeout(10000),
      });
      if (!res.ok) throw new Error(`健康度读取失败 HTTP ${res.status}`);
      const body = await res.json() as HealthResponse;
      if (dead.current) return;
      setData(body);
      setError(null);
    } catch (e) {
      if (dead.current) return;
      setError(e instanceof Error ? e.message : '健康度读取失败');
    }
  }, [dead]);

  useEffect(() => { void reload(); }, [reload]);

  const providers = data ? Object.values(data.providers ?? {}) : [];
  const degraded = providers.filter(isDegraded);
  const nonPiProviders = providers.filter(p => p.provider !== 'pi');
  const externalDegraded = degraded.filter(p => p.provider !== 'pi').length;
  const allExternalDegraded = nonPiProviders.length > 0 && externalDegraded === nonPiProviders.length;
  const piProvider = providers.find(p => p.provider === 'pi');
  const piAvailable = !!piProvider && !isDegraded(piProvider);
  // 只有「外部通道全部 degraded 且 pi 自身被放行」时才说由 pi 承接；
  // 仍有健康云通道时不得承诺 pi 承接，pi 被 breaker/5m/24h 排除时如实说明。
  const degradedBanner = externalDegraded === 0
    ? null
    : allExternalDegraded && piAvailable
      ? `外部 provider degraded ${externalDegraded} 个（全部）→ 由兜底通道 pi 承接（7 日豁免）`
      : allExternalDegraded
        ? `外部 provider degraded ${externalDegraded} 个（全部），兜底通道 pi 不可用`
        : `外部 provider degraded ${externalDegraded} 个（仍有健康通道承接）`;

  return (
    <div className="st-card" data-testid="provider-health-panel">
      <h3>AI Provider 健康</h3>
      <p className="st-raildesc">
        1m / 5m / 60m 失败率 + 7 日与 24h 成功率/P95 · degraded 取自后端路由门禁结论
        （熔断 / 429 冷却 / 5m ≥20% / 24h 灾难性失败 / 外部 7 日 ≥20%；1m 与 60m 仅展示）· pi 为兜底通道
        （D18），7 日 degraded 仍承接但显式标注
      </p>
      <p className="st-raildesc" data-testid="pct-precision-note">
        百分比为四舍五入展示值；是否 degraded 由后端按整数计数判定，两者可能
        在临界点看起来不一致（如 4001 次中 800 次失败显示 20.0%，实为 19.995%，未达阈值）。
      </p>
      <div className="flex flex-wrap items-center gap-2 mb-2">
        <StatusBadge tone="risk" dot>degraded {degraded.length}</StatusBadge>
        <StatusBadge tone="neutral" dot>provider {providers.length}</StatusBadge>
        <span className="flex-1" />
        <button type="button" className="st-btn ghost" onClick={() => void reload()}>刷新</button>
      </div>
      {degradedBanner && (
        <div className="st-raildesc" data-testid="degraded-banner" style={{ color: 'var(--color-warning)' }}>
          {degradedBanner}
        </div>
      )}

      {error ? (
        <AsyncState status="error" errorMessage={error} onRetry={reload} />
      ) : data === null ? (
        <p className="st-raildesc">载入中…</p>
      ) : providers.length === 0 ? (
        <AsyncState status="empty" emptyTitle="暂无 provider 调用记录" />
      ) : (
        <ul className="flex flex-col gap-2" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {providers.map(p => {
            const bad = isDegraded(p);
            const reasons = degradeReasons(p);
            const rl = p.rate_limit;
            const cc = p.concurrency;
            const rlActive = !!rl && (
              (rl.hits_429 ?? 0) > 0
              || (rl.skipped_calls ?? 0) > 0
              || (rl.cooldown_remaining_s ?? 0) > 0
            );
            // pi 被 7 日豁免时 routing.allowed=true，上面不会标 degraded；
            // 这里单独补一条「兜底通道 7 日降级」提示，满足 D18 显式标注要求。
            const pi7dBad = p.provider === 'pi' && !bad && isPiSevenDayDegraded(p);
            return (
              <li
                key={p.provider}
                data-testid="provider-row"
                className="flex items-center gap-3 rounded-lg border px-3 py-2"
                style={{ borderColor: 'var(--border-color)', background: 'var(--bg-card)' }}
              >
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-xs">
                  {p.provider}
                  {p.provider === 'pi' && <span className="ml-2 font-normal">本地 pi 通道</span>}
                </div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    1m {pct(p.windows?.['1m']?.failure_rate)} · 5m {pct(p.windows?.['5m']?.failure_rate)} ·
                    60m {pct(p.windows?.['60m']?.failure_rate)}
                  </div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="provider-7d">
                    7 日成功率 {pct(p.stats_7d?.success_rate)} · P95 {p.stats_7d?.p95_latency_ms ?? '—'}ms
                    {p.stats_7d?.last_error ? ` · 最近错误 ${p.stats_7d.last_error}` : ''}
                    {p.stats_7d?.baseline_at ? (
                      <span data-testid="stats-baseline-note">
                        {' '}· 基线 {String(p.stats_7d.baseline_at).slice(0, 10)} 起
                        {` (近7日基线前排除 ${p.stats_7d.excluded_pre_baseline_total ?? 0} 次)`}
                      </span>
                    ) : null}
                  </div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="provider-24h">
                    24h 成功率 {pct(p.stats_24h?.success_rate)} · P95 {p.stats_24h?.p95_latency_ms ?? '—'}ms
                    {p.stats_24h?.consecutive_failures ? ` · 连续失败 ${p.stats_24h.consecutive_failures}` : ''}
                  </div>
                  {rlActive && rl && (
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="provider-rate-limit">
                      429 {rl.hits_429 ?? 0} 次 · 冷却 {Math.ceil(rl.cooldown_remaining_s ?? 0)}s
                      {(rl.skipped_calls ?? 0) > 0 ? ` · 冷却跳过 ${rl.skipped_calls}` : ''}
                      {rl.last_retry_after_s != null ? ` · Retry-After ${rl.last_retry_after_s}s` : ''}
                    </div>
                  )}
                  {cc && cc.size != null && (
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="provider-concurrency">
                      并发 {cc.in_flight ?? 0}/{cc.size}{(cc.waiting ?? 0) > 0 ? ` (等待 ${cc.waiting})` : ''}
                    </div>
                  )}
                </div>
                <StatusBadge tone={BREAKER_TONE[breakerLabel(p)] ?? 'neutral'}>
                  {breakerLabel(p)}
                </StatusBadge>
                {bad && <StatusBadge tone="warn">degraded</StatusBadge>}
                {bad && reasons.length > 0 && (
                  <span className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="provider-reasons">
                    {reasons.join(' · ')}
                  </span>
                )}
                {pi7dBad && (
                  <StatusBadge tone="warn">7 日降级 · 仍承接</StatusBadge>
                )}
                {p.routing?.degraded_unknown === true && (
                  <StatusBadge
                    tone="neutral"
                    title="后端健康门禁取数异常，上述降级判定为 fallback，不作数"
                  >
                    降级判定不可用
                  </StatusBadge>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export default ProviderHealthPanel;
