/**
 * SuppressedItemsPanel — /work「已挡条目」能力区块 (v0.8.12 B3, FR-P0-03 / AC-06)
 *
 * 数据: GET /api/v1/advice/suppressions?date=YYYY-MM-DD (缺省今天 UTC, 后端归一回 date)。
 * 写: POST /api/v1/advice/suppressions/{id}/revert —「我不同意」回转置 reverted=1,
 *     行不删: 回转后行标「已回转」保留可见 (审计留行, OQ-03 不复用 audit_log)。
 * 空态 = 当日无阻断; 错误态 = 提示条而非白屏。
 * NAV3 硬规则 0: 只作为 /work 落地页区块挂载, 不新增一级菜单/新壳/新路由树。
 */
import { useCallback, useEffect, useState } from 'react';
import {
  listSuppressions,
  revertSuppression,
  type AdviceSuppression,
  type SuppressDecision,
  type SuppressJudgedBy,
} from '../../../api/advice';
import { PANEL_SHELL } from '../../v1/panels/panelShell';

const DECISION_LABEL: Record<SuppressDecision, string> = {
  no_relevant_profile: '画像均判无关',
  no_profile: '未配置画像',
  other: '其他',
};
const JUDGED_LABEL: Record<SuppressJudgedBy, string> = {
  ai: 'AI',
  literal_fallback: '字面兜底',
};

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function SuppressedItemsPanel() {
  const [date, setDate] = useState('');
  const [items, setItems] = useState<AdviceSuppression[] | null>(null);
  const [queriedDate, setQueriedDate] = useState('');
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await listSuppressions({ date: date || undefined });
      setItems(Array.isArray(data.items) ? data.items : []);
      setQueriedDate(data.date || date);
    } catch (e) {
      setItems([]);
      setError(errText(e));
    }
  }, [date]);

  useEffect(() => { void load(); }, [load]);

  const revert = async (row: AdviceSuppression) => {
    if (busyId) return;
    setBusyId(row.id);
    setError(null);
    try {
      const res = await revertSuppression(row.id);
      // 行不消失: 用回转后的行数据原位更新 (审计留行)
      const updated = res.suppression ?? { ...row, reverted: true };
      setItems(prev => (prev ?? []).map(it => (it.id === row.id ? updated : it)));
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusyId(null);
    }
  };

  const today = new Date().toISOString().slice(0, 10);
  const isToday = !date || queriedDate === today;

  return (
    <section aria-label="已挡条目 (v0.8.12 能力区块)" data-testid="suppressed-panel" style={PANEL_SHELL}>
      <header className="flex items-center gap-2 mb-3 flex-wrap">
        <span className="text-xs font-bold uppercase tracking-wider num" style={{ color: 'var(--sn-amber, var(--color-warning))' }}>
          已挡条目
        </span>
        <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          SUPPRESSED · AI 判定无关而未生成建议
        </span>
        <input
          type="date"
          className="text-xs ml-auto px-2 py-1 rounded border"
          style={{ borderColor: 'var(--sn-line, var(--line))', background: 'transparent', color: 'var(--sn-ink, var(--text-primary))' }}
          value={date}
          onChange={e => setDate(e.target.value)}
          aria-label="查看日期"
          data-testid="suppressed-date"
        />
      </header>

      {error && (
        <div className="text-sm p-3 rounded mb-2" role="alert" style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--text-primary)' }}>
          已挡条目不可用: {error}
        </div>
      )}

      {items === null ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>加载中…</div>
      ) : items.length === 0 ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="suppressed-empty">
          {isToday ? '今日无阻断 — 被判定与画像无关的情报会留在这里。' : `${queriedDate} 无阻断记录。`}
        </div>
      ) : (
        <ul className="space-y-2">
          {items.map(row => (
            <li
              key={row.id}
              className="p-3 rounded border flex items-center gap-2 flex-wrap"
              style={{ borderColor: 'var(--sn-line, var(--line))' }}
              data-testid="suppressed-row"
            >
              <span
                className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--color-warning)' }}
              >
                {DECISION_LABEL[row.decision] ?? row.decision}
              </span>
              <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                情报 {row.intel_ref} · {JUDGED_LABEL[row.judged_by] ?? row.judged_by}
                {row.candidate_profiles.length > 0 ? ` · 候选画像 ${row.candidate_profiles.length} 个` : ''}
                {` · ${row.created_at.replace('T', ' ').slice(0, 16)}`}
              </span>
              {row.reverted && (
                <span
                  className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                  style={{ background: 'color-mix(in srgb, var(--color-success) 14%, transparent)', color: 'var(--color-success)' }}
                  data-testid="suppressed-reverted"
                >
                  已回转
                </span>
              )}
              <button
                type="button"
                className="text-xs px-2 py-0.5 rounded border ml-auto"
                style={{ borderColor: 'var(--sn-line, var(--line))' }}
                disabled={row.reverted || busyId === row.id}
                onClick={() => { void revert(row); }}
                data-testid="suppressed-revert"
              >
                {row.reverted ? '已回转' : busyId === row.id ? '回转中…' : '我不同意'}
              </button>
              {row.reason_summary && (
                <div className="text-xs w-full" style={{ color: 'var(--sn-ink-2, var(--text-secondary))' }}>
                  理由: {row.reason_summary}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default SuppressedItemsPanel;
