/**
 * DataTable — L1 原子 (FRONTEND_REWRITE_V1_PLAN §4 / redesign-v1 R-2)
 *
 * 粘性表头 / 稳定列宽 / 数字右对齐 / 行 hover 仅变色 (§3: hover 不改布局尺寸)。
 * 统一替换 17 套原生 table。
 * R2 (2026-11-30 视觉重做): 密度对齐 demo `.tbl` 契约 — 44px 行高、
 * 表头 10.5px uppercase tracking .1em、水平 padding 12px (px-3)。
 */
import React from 'react';

export interface DataTableColumn<T> {
  key: string;
  header: React.ReactNode;
  align?: 'left' | 'right' | 'center';
  /** 数字/日期列: 等宽 + tabular-nums */
  numeric?: boolean;
  width?: number | string;
  render: (row: T, index: number) => React.ReactNode;
}

export interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T, index: number) => string;
  /** 空数据插槽 */
  empty?: React.ReactNode;
  onRowClick?: (row: T, index: number) => void;
  /** 行级附加 class (字面量或按行计算, 如告警行高亮) */
  rowClassName?: string | ((row: T, index: number) => string);
  /** 紧凑行 (B14: LayerTable compact 消费需求; 行内边距 px-2 py-0.5 替代默认 px-2 py-1) */
  dense?: boolean;
  caption?: string;
  stickyHeader?: boolean;
  maxHeight?: number | string;
}

const ALIGN_CLASS = {
  left: 'text-left',
  right: 'text-right',
  center: 'text-center',
} as const;

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  empty,
  onRowClick,
  rowClassName,
  dense = false,
  caption,
  stickyHeader = true,
  maxHeight,
}: DataTableProps<T>) {
  if (rows.length === 0 && empty !== undefined) {
    return <div className="py-6 text-center text-[12px]">{empty}</div>;
  }

  return (
    <div className="min-w-0 overflow-auto" style={{ maxHeight }}>
      <table className="w-full border-collapse text-[12px]" style={{ color: 'var(--text-primary)' }}>
        {caption && <caption className="sr-only">{caption}</caption>}
        <colgroup>
          {columns.map((c) => (
            <col key={c.key} style={c.width ? { width: typeof c.width === 'number' ? `${c.width}px` : c.width } : undefined} />
          ))}
        </colgroup>
        <thead>
          <tr>
            {columns.map((c) => {
              const align = c.align ?? (c.numeric ? 'right' : 'left');
              return (
                <th
                  key={c.key}
                  scope="col"
                  className={`whitespace-nowrap border-b px-3 py-2 text-[10.5px] font-semibold uppercase tracking-[0.1em] ${ALIGN_CLASS[align]} ${
                    stickyHeader ? 'sticky top-0' : ''
                  }`}
                  style={{
                    borderColor: 'var(--line-strong)',
                    backgroundColor: 'var(--bg-card)',
                    color: 'var(--text-muted)',
                    zIndex: stickyHeader ? 'var(--z-sticky)' : undefined,
                  }}
                >
                  {c.header}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const extra = typeof rowClassName === 'function' ? rowClassName(row, i) : rowClassName;
            return (
              <tr
                key={rowKey(row, i)}
                onClick={onRowClick ? () => onRowClick(row, i) : undefined}
                className={`border-b last:border-b-0 ${onRowClick ? 'cursor-pointer' : ''} ${extra ?? ''}`.trim()}
                style={{ borderColor: 'var(--line)', height: 44 }}
                onMouseEnter={(e) => {
                  (e.currentTarget as HTMLTableRowElement).style.backgroundColor = 'var(--bg-hover)';
                }}
                onMouseLeave={(e) => {
                  (e.currentTarget as HTMLTableRowElement).style.backgroundColor = '';
                }}
              >
              {columns.map((c) => {
                const align = c.align ?? (c.numeric ? 'right' : 'left');
                return (
                  <td
                    key={c.key}
                    className={`px-3 ${dense ? 'py-1' : 'py-[11px]'} align-middle ${ALIGN_CLASS[align]}`}
                    style={{
                      lineHeight: 1.65,
                      fontVariantNumeric: c.numeric ? 'tabular-nums' : undefined,
                    }}
                  >
                    {c.render(row, i)}
                  </td>
                );
              })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}