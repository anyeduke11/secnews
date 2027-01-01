/**
 * shell/pipe — 管道心跳数据层 (fetch / Context / hooks)
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx, 逐字搬出:
 *  - fetchPipe: /api/sources/health + /api/kl/pipeline/stats 合并口径
 *  - PipeContext + PipeProvider + usePipe: 子页消费心跳数据 (避免重复拉取)
 *  - mountedReload 登记 + usePipeReloadOnSse: SSE 事件 10s 节流重拉
 *  - fetchIngested24h: 壳未收到 ingested 时的 24h 收录自取口径
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { getMetric, type MetricPayload } from '../api/shared';
import { getSourceHealth, type SourceHealthPayload } from '../api/sources';
import { getKlPipelineStats } from '../api/pipeline';
import { errorTraceId } from '../lib/api';
import type { PipeSnapshot, SourceHealthRow } from './types';

interface PipelineStats {
  funnel?: { stage: string; count: number }[];
  queue?: { pending?: number; running?: number; error?: number };
}

async function fetchPipelineStatsStrict(): Promise<Pick<PipeSnapshot, 'funnel' | 'queue'>> {
  // apiFetch 非 ok / 网络失败抛错 — 严格口径直接上抛, 由调用方显示可重试错误
  const data = await getKlPipelineStats<PipelineStats>();
  return {
    funnel: Array.isArray(data.funnel) ? data.funnel : null,
    queue: data.queue
      ? { pending: data.queue.pending ?? 0, running: data.queue.running ?? 0, error: data.queue.error ?? 0 }
      : null,
  };
}

/** 今日收录兜底口径：注册表 Asia/Shanghai 自然日。 */
export async function fetchIngested24h(): Promise<number | null> {
  try {
    const data = await getMetric<MetricPayload>('today_intake');
    return typeof data.value === 'number' ? data.value : null;
  } catch {
    return null;
  }
}

/** 工作台能力验证口径：注册表滚动 24 小时。失败向上抛出, 由工作台显示错误+重试。 */
export async function fetchRolling24h(): Promise<number | null> {
  const data = await getMetric<MetricPayload>('rolling_24h');
  return typeof data.value === 'number' ? data.value : null;
}

type SourceHealthFull = SourceHealthPayload & {
  sources?: SourceHealthRow[];
  registered_total: number;
  registered_active: number;
  registered_stale: number;
  registered_dead: number;
};

function buildPipeSnapshot(
  res: SourceHealthFull | null,
  stats: Pick<PipeSnapshot, 'funnel' | 'queue'>,
): PipeSnapshot {
  const rows: SourceHealthRow[] = res?.sources || [];
  // 优先用后端"注册且启用"口径: source_stats 历史行含已无 collector 抓取的孤儿源
  // (旧分母 152 含 22 个孤儿行, 若干还显示 active), 拿它当分母会让"源在线 x/y"
  // 与管道状态一起失真。后端未升级缺字段时回落逐行统计, 保持兼容。
  const registered = typeof res?.registered_total === 'number' ? res : null;
  const active = registered ? registered.registered_active : rows.filter(s => s.status === 'active').length;
  const stale = registered ? registered.registered_stale : rows.filter(s => s.status === 'stale').length;
  const dead = registered ? registered.registered_dead : rows.filter(s => s.status === 'dead').length;
  const total = registered ? registered.registered_total : rows.length;
  const ratio = total > 0 ? active / total : 0;
  return {
    active, stale, dead, total, sources: rows, ...stats,
    health: total === 0 ? '--' : ratio >= 0.9 ? '良好' : ratio >= 0.7 ? '一般' : '告警',
  };
}

interface PipeFetchOutcome {
  /** 宽容快照: 任一子请求失败时以 null 降级该部分, 供壳心跳保持降级展示 */
  snapshot: PipeSnapshot;
  /** 严格口径失败原因: 两个子请求都成功时为 null */
  strictFailure: unknown;
}

/**
 * 单次并发拉取源健康 + 管线统计: 同一组请求同时产出
 *  - 壳心跳用的宽容快照 (部分失败仍保留可用部分)
 *  - 工作台用的严格失败原因 (任一失败即非 null)
 * 这样 /work 首载只需一次请求, 不再出现壳宽容 fetchPipe 与页面严格 fetchPipeStrict 各拉一遍。
 */
async function fetchPipeCombined(): Promise<PipeFetchOutcome> {
  const [health, stats] = await Promise.allSettled([
    getSourceHealth().then(row => row as SourceHealthFull),
    fetchPipelineStatsStrict(),
  ]);
  const res = health.status === 'fulfilled' ? health.value : null;
  const statsValue: Pick<PipeSnapshot, 'funnel' | 'queue'> = stats.status === 'fulfilled'
    ? stats.value
    : { funnel: null, queue: null };
  const strictFailure = health.status === 'rejected'
    ? health.reason
    : stats.status === 'rejected'
      ? stats.reason
      : null;
  return { snapshot: buildPipeSnapshot(res, statsValue), strictFailure };
}

function pipeErrorMessage(e: unknown): string {
  return e instanceof Error && e.message ? e.message : '分析工作流状态加载失败';
}

/** 宽容口径 (壳心跳): 失败时退化为可用部分或空快照, 不抛错 */
export async function fetchPipe(): Promise<PipeSnapshot> {
  return (await fetchPipeCombined()).snapshot;
}

/**
 * 严格口径 (工作台专用): 源健康或管线统计任一失败即抛错, 让页面显示可重试错误,
 * 而不是把失败画成「0 sources registered」/空漏斗。壳心跳仍走宽容的 fetchPipe。
 */
export async function fetchPipeStrict(): Promise<PipeSnapshot> {
  const { snapshot, strictFailure } = await fetchPipeCombined();
  if (strictFailure) throw strictFailure;
  return snapshot;
}

export interface PipeContextValue {
  /** 宽容快照 (壳心跳始终消费它; 严格失败时仍保留可用部分) */
  pipe: PipeSnapshot | null;
  /** 重新拉取 (宽容+严格同一组请求); 壳 SSE 刷新与工作台重试共用 */
  reload: () => void;
  /** 严格口径加载中 (工作台据此显示加载占位, 不画假零) */
  loading: boolean;
  /** 严格口径失败原因 (任一子请求失败; 成功为 null) */
  error: string | null;
  /** 严格失败的 trace_id (真实 500 信封携带; 503/网络错误为 null) — 供错误态展示「错误参考」 */
  errorTrace: string | null;
}

export const PipeContext = createContext<PipeContextValue>({
  pipe: null,
  reload: () => {},
  loading: false,
  error: null,
  errorTrace: null,
});

/** 已挂载壳的 reload 登记 — 三层页是「页面渲染壳」结构, 页面组件体内的 hook 永远在 Provider 之外,
 *  经 context 只能拿到默认 no-op (2026-09-10 前 SSE 事件从未真正刷新过心跳条); usePipeReloadOnSse 优先走这里 */
let mountedReload: (() => void) | null = null;

/** 子页消费心跳数据 (避免重复拉取 /api/sources/health); 注意 pipe 只在壳的子树内可读 */
export function usePipe() {
  return useContext(PipeContext);
}

/** 壳层 Provider: 持有心跳快照 + reload, 首挂载拉一次并登记 mountedReload */
export function PipeProvider({ children }: { children: React.ReactNode }) {
  const [pipe, setPipe] = useState<PipeSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [errorTrace, setErrorTrace] = useState<string | null>(null);
  const seqRef = useRef(0);

  const reload = useCallback(() => {
    const seq = ++seqRef.current;
    setLoading(true);
    setError(null);
    setErrorTrace(null);
    void fetchPipeCombined()
      .then(({ snapshot, strictFailure }) => {
        if (seq !== seqRef.current) return;
        setPipe(snapshot);
        setError(strictFailure ? pipeErrorMessage(strictFailure) : null);
        setErrorTrace(strictFailure ? errorTraceId(strictFailure) : null);
      })
      .finally(() => {
        if (seq === seqRef.current) setLoading(false);
      });
  }, []);

  useEffect(() => { reload(); }, [reload]);
  useEffect(() => {
    mountedReload = reload;
    return () => { if (mountedReload === reload) mountedReload = null; };
  }, [reload]);

  return <PipeContext.Provider value={{ pipe, reload, loading, error, errorTrace }}>{children}</PipeContext.Provider>;
}

/** 心跳条节流刷新 hook — 由各页的 useRealtimeInvalidation (src/hooks/realtime.ts) handler
 *  在 SSE 事件到达时调用。本 hook 本身不订阅 SSE (迁移后也不是 useSSE 消费方), 只提供
 *  10s 节流 + mountedReload 优先于 context reload 的 DEV-0167 语义, 迁移时逐字保留 */
export function usePipeReloadOnSse() {
  const { reload } = usePipe();
  const lastRef = useRef(0);
  return useCallback(() => {
    const now = Date.now();
    if (now - lastRef.current < 10000) return;
    lastRef.current = now;
    (mountedReload ?? reload)();
  }, [reload]);
}
