/**
 * TokenLedger — Token 消耗台账表
 *
 * 自获取模式：调用 /api/kl/pipeline/stats 获取 ledger 数据。
 * B11 (2026-11-21): 手写三态收敛到 L1 原语 AsyncState (loading 骨架 / empty / error+重试),
 * 台账表收敛到 L1 原语 DataTable (列驱动 / 粘性表头 / 数字右对齐 tabular-nums)。
 * 行为变更 (显式登记): 原实现网络失败静默清空并伪装成「暂无消耗记录」空态 ——
 * 现按 AsyncState 语义区分 error 态 (显式错误 + 重试按钮), 不再把失败伪装成空数据。
 */
import { useState, useEffect } from 'react';
import { getKlPipelineStats } from '../../../api/pipeline';
import { useAbortGuard } from '../../../hooks/useAbortGuard';
import { SecNewsHeader } from '../layout/SecNewsHeader';
import { AsyncState } from '../../../primitives/AsyncState';
import { DataTable, type DataTableColumn } from '../../../primitives/DataTable';

interface LedgerRow {
  model: string;
  provider?: string;
  calls?: number;
  total_tokens?: number;
  total_prompt?: number;
  total_completion?: number;
}

type LoadState = 'loading' | 'error' | 'ready';

const LEDGER_COLUMNS: DataTableColumn<LedgerRow>[] = [
  { key: 'model', header: '模型', align: 'left', render: row => row.model || 'unknown' },
  { key: 'calls', header: '调用', align: 'right', numeric: true, render: row => row.calls ?? 0 },
  { key: 'prompt', header: 'Prompt', align: 'right', numeric: true, render: row => (row.total_prompt ?? 0).toLocaleString() },
  { key: 'completion', header: 'Completion', align: 'right', numeric: true, render: row => (row.total_completion ?? 0).toLocaleString() },
  { key: 'total', header: '总计', align: 'right', numeric: true, render: row => (row.total_tokens ?? 0).toLocaleString() },
];

export function TokenLedger() {
  const [ledger, setLedger] = useState<LedgerRow[]>([]);
  const [state, setState] = useState<LoadState>('loading');
  const dead = useAbortGuard(); // P1-7 竞态守卫: 卸载后不写状态

  const fetchData = async () => {
    setState('loading');
    try {
      const data = await getKlPipelineStats<{ ledger?: LedgerRow[] }>();
      if (dead.current) return;
      setLedger(data.ledger ?? []);
      setState('ready');
    } catch {
      if (dead.current) return;
      // B11: 失败不再伪装成空态 (原: 静默清空 → 「暂无消耗记录」) —— 显式 error 态 + 重试
      setState('error');
    }
  };

  useEffect(() => { fetchData(); }, []);

  return (
    <div>
      <SecNewsHeader title="Token 台账" onRefresh={fetchData} refreshing={state === 'loading'} level={2} />
      {state === 'loading' && ledger.length === 0 ? (
        <div className="p-3 rounded-[var(--radius-sm)]" style={{ border: '1px solid var(--border-color)' }}>
          <AsyncState status="loading" skeletonRows={4} />
        </div>
      ) : state === 'error' ? (
        <div className="p-3 rounded-[var(--radius-sm)]" style={{ border: '1px solid var(--border-color)' }}>
          <AsyncState status="error" errorMessage="Token 台账请求失败" onRetry={fetchData} />
        </div>
      ) : ledger.length === 0 ? (
        <div className="p-3 rounded-[var(--radius-sm)]" style={{ border: '1px solid var(--border-color)' }}>
          <AsyncState status="empty" emptyTitle="暂无消耗记录" />
        </div>
      ) : (
        <div className="p-3 rounded-[var(--radius-sm)]" style={{ border: '1px solid var(--border-color)' }}>
          <DataTable columns={LEDGER_COLUMNS} rows={ledger} rowKey={(_, i) => String(i)} stickyHeader={false} />
        </div>
      )}
    </div>
  );
}
