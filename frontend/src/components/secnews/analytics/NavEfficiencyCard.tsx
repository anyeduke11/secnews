/**
 * NavEfficiencyCard — v0.8.11 B3 导航效率卡。
 *
 * 消费 GET /api/v1/nav/stats?days=N (nav_events 埋点聚合):
 *   KPI (路径数 / 浏览 PV / 点击 / CTR) + 各事件分布 + menu/chip 点击分布
 *   + 高频路径。单组件专用端点 → 在组件内常量化 (api/secnews 仅收共用端点)。
 *   无数据时空态; 非 2xx 由 apiFetch 抛错 → 呈现错误态。
 */
import { useCallback, useEffect, useState } from 'react';
import { getJSON } from '../../../lib/api';

const NAV_STATS_ENDPOINT = '/api/v1/nav/stats';
const DAY_CHOICES = [7, 30, 90] as const;

interface NavBucket {
  key: string;
  count: number;
}

interface NavPathRow {
  path: string;
  pv: number;
  clicks: number;
}

export interface NavStatsPayload {
  days: number;
  total_events: number;
  page_views: number;
  clicks: number;
  unique_paths: number;
  ctr: number;
  event_buckets: NavBucket[];
  menu_buckets: NavBucket[];
  chip_buckets: NavBucket[];
  top_paths: NavPathRow[];
}

function getNavStats(days: number): Promise<NavStatsPayload> {
  return getJSON(`${NAV_STATS_ENDPOINT}?days=${days}`);
}

export function NavEfficiencyCard() {
  const [days, setDays] = useState<number>(30);
  const [data, setData] = useState<NavStatsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    getNavStats(days)
      .then(setData)
      .catch((e) => setError(`导航埋点加载失败: ${e instanceof Error ? e.message : String(e)}`))
      .finally(() => setLoading(false));
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="rounded border p-4" style={{ borderColor: 'var(--border-color)', background: 'var(--bg-primary)' }}>
      <div className="flex items-center justify-between mb-3">
        <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
          导航效率
        </div>
        <div className="flex items-center gap-1">
          {DAY_CHOICES.map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className="px-2 py-0.5 text-xs rounded transition-colors"
              style={{
                color: days === d ? 'var(--bg-primary)' : 'var(--text-muted)',
                background: days === d ? 'var(--accent)' : 'transparent',
                border: '1px solid var(--border-color)',
              }}
            >
              {d}天
            </button>
          ))}
        </div>
      </div>

      {loading && <div className="text-xs" style={{ color: 'var(--text-muted)' }}>加载中…</div>}
      {error && <div className="text-xs" style={{ color: 'var(--color-error)' }}>{error}</div>}

      {!loading && !error && !data && (
        <div className="text-xs" style={{ color: 'var(--text-muted)' }}>暂无数据</div>
      )}

      {!loading && !error && data && data.total_events === 0 && (
        <div className="text-xs p-2 rounded" style={{ color: 'var(--text-muted)', border: '1px solid var(--border-color)' }}>
          近 {data.days} 天暂无导航埋点 — 浏览资讯/知识/行动菜单或点击卡片后回流
        </div>
      )}

      {!loading && !error && data && data.total_events > 0 && (
        <div className="space-y-4">
          <div className="grid grid-cols-4 gap-3">
            <Kpi label="路径数" value={data.unique_paths} />
            <Kpi label="浏览 PV" value={data.page_views} />
            <Kpi label="点击" value={data.clicks} />
            <Kpi label="CTR" value={`${Math.round((data.ctr ?? 0) * 100)}%`} />
          </div>
          <BarList title="事件分布" buckets={data.event_buckets} />
          {data.menu_buckets.length > 0 && <BarList title="菜单 (layer) 点击" buckets={data.menu_buckets} />}
          {data.chip_buckets.length > 0 && <BarList title="Chip/Target 点击" buckets={data.chip_buckets} />}
          {data.top_paths.length > 0 && (
            <div>
              <div className="text-xs mb-1" style={{ color: 'var(--text-muted)' }}>高频路径</div>
              <div className="space-y-1">
                {data.top_paths.map((p) => (
                  <div key={p.path} className="flex items-center justify-between text-xs">
                    <span style={{ color: 'var(--text-primary)' }}>{p.path || '/'}</span>
                    <span style={{ color: 'var(--text-muted)' }}>PV {p.pv} · 点击 {p.clicks}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Kpi({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded p-2" style={{ border: '1px solid var(--border-color)' }}>
      <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{label}</div>
      <div className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>{value}</div>
    </div>
  );
}

function BarList({ title, buckets }: { title: string; buckets: NavBucket[] }) {
  const max = Math.max(1, ...buckets.map((b) => b.count));
  return (
    <div>
      <div className="text-xs mb-1" style={{ color: 'var(--text-muted)' }}>{title}</div>
      <div className="space-y-1">
        {buckets.map((b) => (
          <div key={b.key} className="flex items-center gap-2 text-xs">
            <span className="w-28 truncate" style={{ color: 'var(--text-primary)' }} title={b.key}>{b.key}</span>
            <div className="flex-1 rounded" style={{ background: 'var(--bg-secondary, var(--border-color))' }}>
              <div
                className="rounded"
                style={{ width: `${(b.count / max) * 100}%`, height: 10, background: 'var(--accent)' }}
              />
            </div>
            <span className="w-8 text-right" style={{ color: 'var(--text-muted)' }}>{b.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
