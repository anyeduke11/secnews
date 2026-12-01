import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { DataTable, type DataTableColumn } from './DataTable';

interface Row {
  id: string;
  name: string;
  count: number;
}

const columns: DataTableColumn<Row>[] = [
  { key: 'name', header: '名称', render: (r) => r.name },
  { key: 'count', header: '数量', numeric: true, render: (r) => r.count },
];

const rows: Row[] = [
  { id: 'a', name: '甲', count: 3 },
  { id: 'b', name: '乙', count: 12 },
];

describe('DataTable', () => {
  it('渲染表头与单元格', () => {
    render(<DataTable columns={columns} rows={rows} rowKey={(r) => r.id} />);
    expect(screen.getByRole('columnheader', { name: '名称' })).toBeInTheDocument();
    expect(screen.getByText('甲')).toBeInTheDocument();
    expect(screen.getByText('12')).toBeInTheDocument();
  });

  it('numeric 列右对齐 (数字可纵向比较)', () => {
    render(<DataTable columns={columns} rows={rows} rowKey={(r) => r.id} />);
    expect(screen.getByRole('columnheader', { name: '数量' })).toHaveClass('text-right');
  });

  it('rows 为空且给 empty 时渲染空态, 不渲染表头', () => {
    render(
      <DataTable columns={columns} rows={[]} rowKey={(r) => r.id} empty={<span>无数据</span>} />
    );
    expect(screen.getByText('无数据')).toBeInTheDocument();
    expect(screen.queryByRole('columnheader')).not.toBeInTheDocument();
  });

  it('onRowClick 回调整行数据与下标', () => {
    const onRowClick = vi.fn();
    render(<DataTable columns={columns} rows={rows} rowKey={(r) => r.id} onRowClick={onRowClick} />);
    fireEvent.click(screen.getByText('乙'));
    expect(onRowClick).toHaveBeenCalledWith(rows[1], 1);
  });

  it('rowClassName 字面量: 每行附加同一 class', () => {
    const { container } = render(
      <DataTable columns={columns} rows={rows} rowKey={(r) => r.id} rowClassName="is-marked" />
    );
    const trs = container.querySelectorAll('tbody tr');
    expect(trs.length).toBe(2);
    trs.forEach((tr) => expect(tr.className).toContain('is-marked'));
  });

  it('rowClassName 函数形态: 按行计算 (B12 SourceSettings 告警行场景)', () => {
    const { container } = render(
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(r) => r.id}
        rowClassName={(r) => (r.count > 10 ? 'is-warn' : '')}
      />
    );
    const trs = container.querySelectorAll('tbody tr');
    expect(trs[0].className).not.toContain('is-warn');
    expect(trs[1].className).toContain('is-warn');
  });

  it('dense 紧凑行: 单元格 py-1 替代默认 py-[11px] (R2 demo .tbl 密度契约: 默认 44px 行, dense 收紧)', () => {
    const { container } = render(
      <DataTable columns={columns} rows={rows} rowKey={(r) => r.id} dense />
    );
    expect(container.querySelector('tbody td')).toHaveClass('py-1');
    const normal = render(
      <DataTable columns={columns} rows={rows} rowKey={(r) => r.id} />
    );
    expect(normal.container.querySelector('tbody td')).toHaveClass('py-[11px]');
  });
});