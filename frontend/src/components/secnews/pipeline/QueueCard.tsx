/**
 * QueueCard — 队列状态 + 死信表 (S1-4)
 *
 * B11 (2026-11-21): 死信表收敛到 L1 原语 DataTable (列驱动 / 粘性表头 / 数字右对齐);
 * 队列状态点阵与空态逻辑 (errors 为空不渲染死信区) 逐字保留。
 */
import { DataTable, type DataTableColumn } from '../../../primitives/DataTable';

interface DeadLetterRow {
  id: number;
  item_id: string;
  stage: string;
  attempts: number;
  last_error: string;
  updated_at: string;
}

interface QueueCardProps {
  queue: { pending: number; running: number; error: number };
  errors: Array<DeadLetterRow>;
}

const DEAD_LETTER_COLUMNS: DataTableColumn<DeadLetterRow>[] = [
  {
    key: 'stage',
    header: '阶段',
    align: 'left',
    render: e => <span style={{ color: 'var(--color-error)' }}>{e.stage.replace('kl:', '')}</span>,
  },
  {
    key: 'item',
    header: '条目',
    align: 'left',
    render: e => (
      <span className="block max-w-[120px] truncate" title={e.item_id} style={{ color: 'var(--text-secondary)' }}>
        {e.item_id}
      </span>
    ),
  },
  {
    key: 'error',
    header: '错误',
    align: 'left',
    render: e => (
      <span className="block max-w-[220px] truncate" title={e.last_error} style={{ color: 'var(--text-muted)' }}>
        {e.last_error}
      </span>
    ),
  },
  {
    key: 'attempts',
    header: '重试',
    align: 'right',
    numeric: true,
    render: e => <span style={{ color: 'var(--text-secondary)' }}>{e.attempts}</span>,
  },
];

export function QueueCard({ queue, errors }: QueueCardProps) {
  return (
    <div className="p-3 rounded-[var(--radius-sm)]" style={{ border: '1px solid var(--border-color)' }}>
      <h3 className="text-xs font-mono font-medium mb-2" style={{ color: 'var(--text-primary)' }}>
        队列状态
      </h3>
      <div className="flex items-center gap-4 mb-3">
        {[
          { label: '待处理', value: queue.pending, color: 'var(--color-info)' },
          { label: '运行中', value: queue.running, color: 'var(--color-warning)' },
          { label: '失败', value: queue.error, color: 'var(--color-error)' },
        ].map(s => (
          <div key={s.label} className="flex items-center gap-1.5">
            <div className="w-2 h-2 rounded-full" style={{ backgroundColor: s.color }} />
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>{s.label}</span>
            <span className="text-xs font-mono font-medium tabular-nums" style={{ color: 'var(--text-primary)' }}>
              {s.value}
            </span>
          </div>
        ))}
      </div>
      {errors.length > 0 && (
        <div className="border-t pt-2" style={{ borderColor: 'var(--border-color)' }}>
          <h4 className="text-[10px] font-mono mb-1.5" style={{ color: 'var(--color-error)' }}>
            死信队列 ({errors.length})
          </h4>
          <DataTable columns={DEAD_LETTER_COLUMNS} rows={errors} rowKey={e => String(e.id)} stickyHeader={false} />
        </div>
      )}
    </div>
  );
}
