/**
 * AlertsPanel — 告警闭环 (v0.10.0 FR-7), 设置 → 定时任务区。
 *
 * 数据: GET /api/observability/alerts/active + POST .../ack（复用既有 API）。
 * 演练告警由后端 detail.drill=true 标记；本面板提供「全部 / 真实 / 演练」过滤，
 * 避免演练越界与真实越界混排（PRD FR-7）。
 */
import { useCallback, useEffect, useState } from 'react';
import { AsyncState } from '../../primitives/AsyncState';
import { StatusBadge } from '../../primitives/StatusBadge';
import {
  ackAlert,
  isDrillAlert,
  listActiveAlerts,
  type AlertRow,
} from '../../api/alerts';
import { useAbortGuard } from '../../hooks/useAbortGuard';

type Filter = 'all' | 'real' | 'drill';

const FILTERS: Array<{ key: Filter; label: string }> = [
  { key: 'all', label: '全部' },
  { key: 'real', label: '真实' },
  { key: 'drill', label: '演练' },
];

function fmtTime(iso: string): string {
  return iso ? iso.slice(0, 16).replace('T', ' ') : '—';
}

export function AlertsPanel() {
  const [rows, setRows] = useState<AlertRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [busy, setBusy] = useState(false);
  const dead = useAbortGuard();

  const reload = useCallback(async () => {
    try {
      const res = await listActiveAlerts();
      if (dead.current) return;
      setRows(Array.isArray(res.items) ? res.items : []);
      setError(null);
    } catch (e) {
      if (dead.current) return;
      setError(e instanceof Error ? e.message : '告警读取失败');
      setRows([]);
    }
  }, [dead]);

  useEffect(() => { void reload(); }, [reload]);

  const onAck = useCallback(async (id: number) => {
    setBusy(true);
    try {
      await ackAlert(id);
      await reload();
    } catch (e) {
      if (!dead.current) setError(e instanceof Error ? e.message : '告警 ack 失败');
    } finally {
      if (!dead.current) setBusy(false);
    }
  }, [reload, dead]);

  const all = rows ?? [];
  const visible = all.filter(r =>
    filter === 'all' ? true : filter === 'drill' ? isDrillAlert(r) : !isDrillAlert(r));
  const critical = all.filter(r => r.level === 'critical').length;
  const drill = all.filter(isDrillAlert).length;

  return (
    <div className="st-card" data-testid="alerts-panel">
      <h3>告警闭环</h3>
      <p className="st-raildesc">
        24h 内活跃告警 · 演练告警带「演练」标记，不与真实越界混排 · ack 后即闭环
      </p>

      <div className="flex flex-wrap items-center gap-2 mb-2">
        <StatusBadge tone="risk" dot>critical {critical}</StatusBadge>
        <StatusBadge tone="warn" dot>warn {all.length - critical}</StatusBadge>
        <StatusBadge tone="neutral" dot>演练 {drill}</StatusBadge>
        <span className="flex-1" />
        {FILTERS.map(f => (
          <button
            key={f.key}
            type="button"
            className={`st-btn ghost ${filter === f.key ? '' : 'opacity-50'}`}
            onClick={() => setFilter(f.key)}
          >
            {f.label}
          </button>
        ))}
        <button type="button" className="st-btn ghost" disabled={busy} onClick={() => void reload()}>
          刷新
        </button>
      </div>

      {error ? (
        <AsyncState status="error" errorMessage={error} onRetry={reload} />
      ) : rows === null ? (
        <p className="st-raildesc">载入中…</p>
      ) : visible.length === 0 ? (
        <AsyncState status="empty" emptyTitle="24h 内无活跃告警" />
      ) : (
        <ul className="flex flex-col gap-2" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {visible.map(row => {
            const isDrill = isDrillAlert(row);
            return (
              <li
                key={row.id}
                data-testid="alert-row"
                className="flex items-center gap-3 rounded-lg border px-3 py-2"
                style={{ borderColor: 'var(--border-color)', background: 'var(--bg-card)' }}
              >
                <StatusBadge tone={row.level === 'critical' ? 'risk' : 'warn'} dot>
                  {row.level}
                </StatusBadge>
                <div className="min-w-0 flex-1">
                  <div className="font-mono text-xs truncate" title={row.metric}>{row.metric}</div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {fmtTime(row.fired_at)} · value {row.value} / threshold {row.threshold}
                  </div>
                </div>
                {isDrill && <StatusBadge tone="neutral">演练</StatusBadge>}
                <button
                  type="button"
                  className="st-btn ghost"
                  disabled={busy}
                  onClick={() => void onAck(row.id)}
                >
                  ack
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export default AlertsPanel;
