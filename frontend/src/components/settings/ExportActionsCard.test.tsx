/** ExportActionsCard — 导出动作卡 (原 export cat, 一次性动作归运维) */
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, createMemoryRouter, RouterProvider } from 'react-router-dom';
import { ExportActionsCard } from './ExportActionsCard';

describe('ExportActionsCard — 导出动作卡', () => {
  it('提供 HTML/XLSX 两个导出入口与报告页跳转', () => {
    render(<MemoryRouter><ExportActionsCard /></MemoryRouter>);
    expect(screen.getByRole('link', { name: /HTML 报告/ })).toHaveAttribute('href', '/api/export');
    expect(screen.getByRole('link', { name: /XLSX 导出/ })).toHaveAttribute('href', '/api/export/xlsx');
    expect(screen.getByRole('link', { name: /报告页/ })).toHaveAttribute('href', '/report');
  });

  // item 42 (聚类 3.3 报告三入口现状钉死): 点击级断言
  it('点「日报 / 周报 (报告页)」Link → 真实导航 /report', () => {
    const router = createMemoryRouter(
      [{ path: '*', element: <><ExportActionsCard /><div data-testid="sink" /></> }],
      { initialEntries: ['/settings'] },
    );
    render(<RouterProvider router={router} />);
    fireEvent.click(screen.getByRole('link', { name: /报告页/ }));
    expect(router.state.location.pathname).toBe('/report');
  });

  it('两个下载锚点均为 download 语义 (浏览器直下, 非路由跳转): 点击后 href 不变', () => {
    render(<MemoryRouter><ExportActionsCard /></MemoryRouter>);
    const html = screen.getByRole('link', { name: /HTML 报告/ }) as HTMLAnchorElement;
    const xlsx = screen.getByRole('link', { name: /XLSX 导出/ }) as HTMLAnchorElement;
    expect(html).toHaveAttribute('download');
    expect(xlsx).toHaveAttribute('download');
    fireEvent.click(html);
    fireEvent.click(xlsx);
    expect(html.getAttribute('href')).toBe('/api/export');
    expect(xlsx.getAttribute('href')).toBe('/api/export/xlsx');
  });
});
