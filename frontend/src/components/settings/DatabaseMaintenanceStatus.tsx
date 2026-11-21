/**
 * settings/DatabaseMaintenance — 只读状态展示区 (4 格状态卡 + 大表 Top 10)。
 *
 * 拆分自 DatabaseMaintenance.tsx, 纯展示子组件, 不含请求与状态.
 * B12 (2026-11-21): Top 10 表收敛到 L1 原语 DataTable (列驱动 / mono 表名列 / 行数右对齐)。
 */
import { DataTable, type DataTableColumn } from '../../primitives/DataTable';

type DbHealth = { size_mb?: number; fragmentation_pct?: number; journal_mode?: string } | null;
type Tone = 'mint' | 'amber' | 'red';

type StatusCardsProps = {
  dbHealth: DbHealth;
  sizeMB: number;
  sizeTone: Tone;
  fragTone: Tone;
  cleanableLogs: number;
  dirtyTone: Tone;
  dupCount: number;
  kiDupCount: number;
  invalidUrls: number;
};

/** 状态卡 — 4 格 */
export function StatusCards({
  dbHealth,
  sizeMB,
  sizeTone,
  fragTone,
  cleanableLogs,
  dirtyTone,
  dupCount,
  kiDupCount,
  invalidUrls,
}: StatusCardsProps) {
  return (
    <div className="st-cellgrid">
      <div className="st-cell">
        <span className="st-cellk">SIZE</span>
        <span className={`st-cellv ${sizeTone === 'mint' ? '' : sizeTone}`}>
          {sizeMB ? `${sizeMB.toFixed(1)} MB` : '—'}
        </span>
        <span className="st-cellnote">{dbHealth?.journal_mode || 'journal'} · {sizeTone === 'red' ? '过大' : sizeTone === 'amber' ? '关注' : '健康'}</span>
      </div>
      <div className="st-cell">
        <span className="st-cellk">FRAGMENTATION</span>
        <span className={`st-cellv ${fragTone === 'mint' ? '' : fragTone}`}>
          {dbHealth?.fragmentation_pct != null ? `${dbHealth.fragmentation_pct.toFixed(1)}%` : '—'}
        </span>
        <span className="st-cellnote">{fragTone === 'red' ? '建议 VACUUM' : fragTone === 'amber' ? '可压缩' : 'OK'}</span>
      </div>
      <div className="st-cell">
        <span className="st-cellk">CLEANABLE LOGS</span>
        <span className={`st-cellv ${cleanableLogs > 1000 ? 'red' : cleanableLogs > 100 ? 'amber' : ''}`}>
          {cleanableLogs.toLocaleString()}
        </span>
        <span className="st-cellnote">超过 7 天可清理</span>
      </div>
      <div className="st-cell">
        <span className="st-cellk">DIRTY DATA</span>
        <span className={`st-cellv ${dirtyTone === 'mint' ? '' : dirtyTone}`}>
          {dupCount + kiDupCount + invalidUrls || '—'}
        </span>
        <span className="st-cellnote">
          {dupCount} 重复URL + {kiDupCount} 重复标题 + {invalidUrls} 无效URL
        </span>
      </div>
    </div>
  );
}

type TopTablesProps = { topTables: any[] };

const TOP_TABLES_COLUMNS: DataTableColumn<{ table: string; rows: number }>[] = [
  {
    key: 'table',
    header: '表名',
    align: 'left',
    render: t => <span style={{ fontFamily: 'var(--sn-mono)', fontSize: 12 }}>{t.table}</span>,
  },
  {
    key: 'rows',
    header: '行数',
    align: 'right',
    numeric: true,
    width: 120,
    render: t => (
      <span style={{ fontFamily: 'var(--sn-mono)', color: 'var(--sn-ink-2)' }}>{t.rows.toLocaleString()}</span>
    ),
  },
];

/** 大表 Top 10 */
export function TopTables({ topTables }: TopTablesProps) {
  if (!(topTables.length > 0)) return null;
  return (
    <div className="st-section">
      <div className="st-section-body" style={{ padding: 0 }}>
        <DataTable columns={TOP_TABLES_COLUMNS} rows={topTables} rowKey={t => t.table} stickyHeader={false} />
      </div>
    </div>
  );
}