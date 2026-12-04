import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { WorkbenchPage } from './WorkbenchPage';

function renderPage() {
  return render(<MemoryRouter><WorkbenchPage /></MemoryRouter>);
}

describe('WorkbenchPage — card-based Personal Agent demo', () => {
  beforeEach(() => {
    localStorage.clear(); // DEV-0483: 称呼持久化在 localStorage, 每例从「首次访问」态开始
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      json: async () => ({ items: [], total: 0, sources: [], funnel: [], queue: { pending: 0, running: 0, error: 0 } }),
    })));
  });

  afterEach(() => vi.unstubAllGlobals());

  it('renders the card-based workstation inside the V9 work shell', () => {
    const { container } = renderPage();
    // DEV-0483: 称呼改为首次打开提交, 未设置时问候语落「新朋友」并出现表单
    expect(screen.getByRole('heading', { name: /早上好，新朋友/ })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: '初次见面 · 怎么称呼你？' })).toBeInTheDocument();
    expect(screen.getByText(/先确认风险/)).toBeInTheDocument();
    expect(container.querySelector('.navitem.active')).toHaveTextContent('工作台');
    expect(container.querySelectorAll('.pa-panel')).toHaveLength(4);
    expect(container.querySelectorAll('.pa-priority-item')).toHaveLength(3);
  });

  it('称呼仅提交一次: 保存后写入 localStorage 且表单不再出现 (DEV-0483)', () => {
    const { unmount } = renderPage();
    fireEvent.change(screen.getByRole('textbox', { name: '初次见面 · 怎么称呼你？' }), { target: { value: ' Duke ' } });
    fireEvent.click(screen.getByRole('button', { name: '保存' }));
    expect(screen.getByRole('heading', { name: /早上好，Duke/ })).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: '初次见面 · 怎么称呼你？' })).not.toBeInTheDocument();
    expect(localStorage.getItem('hotspot-work-name')).toBe('Duke');
    // 重新打开 (remount 读持久化值): 直接带称呼, 无表单
    unmount();
    renderPage();
    expect(screen.getByRole('heading', { name: /早上好，Duke/ })).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: '初次见面 · 怎么称呼你？' })).not.toBeInTheDocument();
  });

  it('runs a natural-language command and opens the relevant card grid', async () => {
    renderPage();
    fireEvent.click(screen.getByRole('button', { name: '梳理今日高风险情报' }));
    expect(screen.getByText('正在检索上下文…')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('heading', { name: '情报工作区' })).toBeInTheDocument());
    expect(screen.getByText('已完成「梳理今日高风险情报」的上下文整理，并在当前工作区打开最相关的结果。')).toBeInTheDocument();
  });

  it('filters intelligence cards by severity', () => {
    const { container } = renderPage();
    fireEvent.click(screen.getByRole('button', { name: '情报' }));
    fireEvent.click(screen.getByRole('button', { name: '高风险' }));
    expect(container.querySelectorAll('.pa-intel-card')).toHaveLength(1);
    expect(container.querySelector('.pa-intel-card')).toHaveClass('featured');
    expect(screen.getByText('针对企业 VPN 的凭证填充攻击出现新变种')).toBeInTheDocument();
  });

  it('opens the card drawer and saves intelligence into knowledge', async () => {
    renderPage();
    fireEvent.click(screen.getByRole('button', { name: '情报' }));
    fireEvent.click(screen.getByText('开源依赖投毒事件波及 CI/CD 构建链'));
    const dialog = screen.getByRole('dialog');
    expect(dialog.querySelectorAll('.pa-drawer-card')).toHaveLength(2);
    fireEvent.click(within(dialog).getByRole('button', { name: '沉淀为知识' }));
    expect(await screen.findByRole('status')).toHaveTextContent('已沉淀到知识库');
    expect(within(dialog).getByRole('button', { name: '已沉淀到知识' })).toBeInTheDocument();
  });

  it('advances an action card to completion', async () => {
    renderPage();
    fireEvent.click(screen.getByRole('button', { name: /^行动/ }));
    fireEvent.click(screen.getByRole('button', { name: /轮换 CI 构建令牌/ }));
    const dialog = screen.getByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: '确认执行' }));
    await waitFor(() => expect(within(dialog).getByText('执行中')).toBeInTheDocument());
    fireEvent.click(within(dialog).getByRole('button', { name: '标记完成' }));
    expect(await within(dialog).findByText('该行动已有完成回执')).toBeInTheDocument();
  });

  it('searches knowledge cards and shows an empty state', () => {
    renderPage();
    fireEvent.click(screen.getByRole('button', { name: '知识' }));
    fireEvent.change(screen.getByRole('textbox', { name: '搜索知识条目' }), { target: { value: '不存在的条目' } });
    expect(screen.getByText('没有匹配的知识条目。试试更短的关键词。')).toBeInTheDocument();
  });
});
