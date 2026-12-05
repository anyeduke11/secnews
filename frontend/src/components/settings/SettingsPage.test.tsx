/**
 * SettingsPage 测试 (V9-B6 / DEV-0474) — IA 契约与深链兼容
 * 断言意图:
 *  - 导航 = demo 8 项 + 总览 (9 项), 顺序固定 — 这是产品信息架构, 改动必须显式
 *  - pagehead 文案来自 demo (`CONTROL CENTER / 05` / `配置你的情报源与分析引擎…`)
 *  - 旧 ?cat= 深链 (general/models/collection/network/ops) 必须仍落到有内容的区段
 *  - 切换导航后内容区换成对应区段 (不是只有高亮变化)
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { SettingsPage } from './SettingsPage';

function makeFetch() {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/features')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ features: {} }) } as Response);
    }
    if (url.startsWith('/api/health')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: '0.8.12', status: 'ok' }) } as Response);
    }
    if (url.startsWith('/api/knowledge/health')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ total_items: 42 }) } as Response);
    }
    // 其余面板端点统一空成功, 面板自行降级 (页面不崩是本测试的底线)
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

function renderAt(pathAndQuery: string) {
  return render(
    <MemoryRouter initialEntries={[pathAndQuery]}>
      <SettingsPage />
    </MemoryRouter>,
  );
}

function QueryProbe() {
  const navigate = useNavigate();
  return <button onClick={() => navigate('/settings?cat=ai')}>go-ai</button>;
}

describe('SettingsPage — V9 八项 IA (V9-B6)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', makeFetch());
    try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  });
  afterEach(() => vi.unstubAllGlobals());

  it('pagehead 文案与 demo 一致 + CONFIGURATION 标记', () => {
    renderAt('/settings');
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('设置');
    expect(screen.getByText('CONTROL CENTER / 05')).toBeInTheDocument();
    expect(screen.getByText('配置你的情报源与分析引擎，打造专属安全雷达。')).toBeInTheDocument();
    expect(screen.getByText('CONFIGURATION')).toBeInTheDocument();
  });

  it('导航 = 总览 + demo 8 项, 顺序固定', () => {
    renderAt('/settings');
    const labels = [...document.querySelectorAll('.sn-set-navlabel')].map(el => el.textContent);
    expect(labels).toEqual([
      '总览', '个人画像', '知识管理', '情报源管理', 'AI 分析引擎',
      '轮询策略', '通知与输出', '定时任务', '数据与隐私',
    ]);
  });

  it('点击「AI 分析引擎」→ 内容区切换 (不只高亮)', async () => {
    const user = userEvent.setup();
    renderAt('/settings');
    // 总览的快捷跳转卡里也有同名文字, 限定在侧栏 nav 内点击
    const nav = document.querySelector('.sn-set-nav') as HTMLElement;
    await user.click(within(nav).getByRole('button', { name: /AI 分析引擎/ }));
    await waitFor(() => {
      expect(document.querySelector('.sn-set-navitem.active')).toHaveTextContent('AI 分析引擎');
    });
    // 总览体检区不再渲染 (Dashboard 的「快速跳转」标题消失)
    expect(screen.queryByText('快速跳转')).toBeNull();
  });

  it('同页 query 变化时 activeSection 跟随 URL', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/settings']}>
        <SettingsPage />
        <QueryProbe />
      </MemoryRouter>,
    );
    await user.click(screen.getByRole('button', { name: 'go-ai' }));
    await waitFor(() => {
      expect(document.querySelector('.sn-set-navitem.active')).toHaveTextContent('AI 分析引擎');
    });
  });

  it('旧深链 ?cat=general → 个人画像', () => {
    renderAt('/settings?cat=general');
    expect(document.querySelector('.sn-set-navitem.active')).toHaveTextContent('个人画像');
  });

  it('旧深链 ?cat=ops → 通知与输出 (拒收日志所在区段, /quality/rejection 的落点)', () => {
    renderAt('/settings?cat=ops');
    expect(document.querySelector('.sn-set-navitem.active')).toHaveTextContent('通知与输出');
  });

  it('未知 ?cat= 回落总览 (不白屏)', () => {
    renderAt('/settings?cat=nope');
    expect(document.querySelector('.sn-set-navitem.active')).toHaveTextContent('总览');
  });

  it('8 个区段全部渲染真实面板 (无空壳 — 删掉任一面板本用例必红)', async () => {
    const user = userEvent.setup();
    renderAt('/settings');
    const nav = document.querySelector('.sn-set-nav') as HTMLElement;
    const anchors: Array<[string, () => boolean]> = [
      ['个人画像', () => !!document.querySelector('[data-testid="practice-domains-card"]')],
      ['知识管理', () => !!document.querySelector('[data-testid="runtime-visibility-card"]')],
      ['情报源管理', () => !!document.querySelector('[data-testid="source-settings"]')],
      ['AI 分析引擎', () => !!document.querySelector('[data-testid="model-pool-panel"]')],
      ['轮询策略', () => !!document.querySelector('[data-testid="collection-schedule-info"]')],
      ['通知与输出', () => screen.queryByText('数据导出') !== null],
      ['定时任务', () => screen.queryByText('任务失败面板') !== null],
      ['数据与隐私', () => screen.queryByText('数据库维护') !== null],
    ];
    for (const [label, visible] of anchors) {
      await user.click(within(nav).getByRole('button', { name: new RegExp(label) }));
      await waitFor(() => expect(visible(), `${label} 区段应渲染真实面板`).toBe(true));
    }
  });
});
