// frontend/src/shell/AppShell.test.tsx
// 2026-09-13 NAV4 → 2026-12-01 B4 NAV3: 壳既服务三菜单页 (页面渲染壳) 也服务工具页 (PageLayout 渲染壳), 锁定三点:
//  1. usePipeReloadOnSse 在 Provider 之外 (页面组件体) 也能触发心跳条重拉
//  2. layer=null: 三菜单 tab 由 menuOf 自动高亮归属菜单 (工具页的"我在哪"已不需要更多菜单)
//  3. ingested 未传时壳自取 24h total 并显示 "N 篇"
//  P2 (2026-09-13): 更多菜单 (SentinelMoreMenu / UTILITY_GROUPS) 物理删除 — 工具页高亮改由 menuOf 接管
// B8-a (2026-11-19): 自 components/sentinel/SentinelShell.test.tsx 迁入 shell/ (随兼容桥物理删除)。
// B4 (2026-12-01): NAV4→NAV3 同批改写 — chips 清单/别名归一 (layer="action" 高亮工作台)。
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom';
import { SentinelShell } from './AppShell';
import { usePipeReloadOnSse } from './pipe';
import { ThemeProvider } from '../contexts/ThemeContext';

const SOURCES = { sources: [{ category: 'security', source_name: 'FreeBuf', status: 'active' }], registered_total: 1, registered_active: 1, registered_stale: 0, registered_dead: 0 };

function makeFetch() {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    const body = url.startsWith('/api/sources/health') ? SOURCES
      : url.startsWith('/api/hotspots') ? { total: 7 }
        : {};
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) } as Response);
  });
}

/** 模拟三层页结构: 页面组件体内调 hook, 壳是它渲染出来的子节点 (hook 在 Provider 之外) */
function PageRendersShell() {
  const reloadPipe = usePipeReloadOnSse();
  return (
    <SentinelShell layer="data" ingested={null}>
      <button type="button" onClick={reloadPipe}>模拟 SSE collect_done</button>
    </SentinelShell>
  );
}

describe('SentinelShell', () => {
  let fetchMock: ReturnType<typeof makeFetch>;
  const healthCalls = () => fetchMock.mock.calls.filter(c => String(c[0]).startsWith('/api/sources/health')).length;

  beforeEach(() => {
    fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('usePipeReloadOnSse 在 Provider 之外 (页面渲染壳) 触发心跳条重拉', async () => {
    render(<MemoryRouter initialEntries={['/']}><PageRendersShell /></MemoryRouter>);
    await waitFor(() => expect(healthCalls()).toBe(1));
    fireEvent.click(screen.getByRole('button', { name: '模拟 SSE collect_done' }));
    await waitFor(() => expect(healthCalls()).toBe(2));
  });

  it('layer=null: 三菜单 tab 由 menuOf 自动高亮归属菜单 (P2 后无更多菜单)', () => {
    render(
      <MemoryRouter initialEntries={['/settings']}>
        <Routes>
          <Route path="/settings" element={<SentinelShell layer={null} ingested={null}><div>tool</div></SentinelShell>} />
        </Routes>
      </MemoryRouter>,
    );
    // NAV3: 工具页通过 menuOf(pathname) 自动高亮归属菜单 (Phase 2: .nv = 排版式三菜单)
    expect(screen.getByRole('link', { name: /^设置/ }).className).toContain('active');
    // NAV3: 四菜单残留 tab 不存在 (知识/行动不再是顶栏一级)
    expect(screen.queryByRole('link', { name: /^知识/ })).toBeNull();
    // P2: 更多菜单物理删除, 不再存在「更多」按钮
    expect(screen.queryByRole('button', { name: '更多' })).toBeNull();
  });

  it('layer 兼容别名归一: layer="action" (旧调用点) 高亮工作台 tab', () => {
    render(
      <MemoryRouter initialEntries={['/action']}>
        <SentinelShell layer="action" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /^工作台/ }).className).toContain('active');
    // P2: 更多菜单已删除, /action 不再有「更多」按钮
    expect(screen.queryByRole('button', { name: '更多' })).toBeNull();
  });

  it('NAV3 Logo 首页指向 /work 工作台 (R12)', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /SecNews/ })).toHaveAttribute('href', '/work');
  });

  it('ingested 未传 → 壳自取 24h total 显示 "7 篇"; 传 null → 保持 "…"', async () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={['/report']}>
        <SentinelShell layer={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('7 篇')).toBeInTheDocument());
    unmount();
    render(
      <MemoryRouter initialEntries={['/report']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(fetchMock.mock.calls.filter(c => String(c[0]).startsWith('/api/hotspots')).length).toBe(1);
    // 心跳条其它格子无数据时也显示 "…", 只看「今日收录」这一格
    expect(screen.getByText('今日收录').nextElementSibling?.textContent).toBe('…');
  });
});

describe('SentinelShell 版面条 bandnav (Phase 2 编辑部形态, DEV-0181)', () => {
  let fetchMock: ReturnType<typeof makeFetch>;
  beforeEach(() => {
    fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    try { window.localStorage.removeItem('bandnav-collapsed'); } catch { /* jsdom 兜底 */ }
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    try { window.localStorage.removeItem('bandnav-collapsed'); } catch { /* jsdom 兜底 */ }
  });

  it('资讯菜单 (/): 渲染 3 个 chip (B4 收编: 发行统计/质量校对并入落地页/管道页口径), current = 情报流', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const nav = screen.getByRole('navigation', { name: '版面条' });
    const chips = Array.from(nav.querySelectorAll('.bn-chip')).map(c => c.textContent);
    expect(chips).toEqual(['情报流', '采集管道', '历史']);
    expect(nav.querySelector('.bn-chip.current')).toHaveTextContent('情报流');
  });

  it('工具页 (layer=null + /report): menuOf 自动归属工作台, 报告 chip current', () => {
    render(
      <MemoryRouter initialEntries={['/report']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const nav = screen.getByRole('navigation', { name: '版面条' });
    expect(nav.querySelector('.bn-chip.current')).toHaveTextContent('报告');
  });

  it('点击 chip 走 react-router 导航', () => {
    function LocProbe() {
      const loc = useLocation();
      return <div data-testid="loc">{loc.pathname}</div>;
    }
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><LocProbe /></SentinelShell>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByText('历史'));
    expect(screen.getByTestId('loc')).toHaveTextContent('/history');
  });

  it('work 域 (layer=null + /action): 渲染 5 个 chip, current = 行动 (B4 行动组并入工作台)', async () => {
    render(
      <MemoryRouter initialEntries={['/action']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    await waitFor(() => {
      const chips = Array.from(
        screen.getByRole('navigation', { name: '版面条' }).querySelectorAll('.bn-chip'),
      ).map(c => c.textContent);
      expect(chips).toEqual(['知识库', '图谱', '检索', '行动', '报告']);
      expect(screen.getByRole('navigation', { name: '版面条' }).querySelector('.bn-chip.current'))
        .toHaveTextContent('行动');
    });
  });

  it('A7: 收起版面条 — chips 隐藏 + localStorage 持久化 + root class 联动; 展开恢复', () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.getByText('情报流')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '收起版面条' }));
    expect(screen.queryByText('情报流')).toBeNull();
    expect(screen.getByRole('button', { name: '展开版面条' })).toBeInTheDocument();
    // 持久化 + root class 联动 sticky 偏移变量 (--sn-bandnav-h: 33px → 24px)
    expect(window.localStorage.getItem('bandnav-collapsed')).toBe('1');
    expect(document.querySelector('.sentinel')?.className).toContain('bandnav-collapsed');

    // 重挂载仍收起 (持久化生效)
    unmount();
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.queryByText('情报流')).toBeNull();

    // 展开: chips 恢复 + 持久化清除
    fireEvent.click(screen.getByRole('button', { name: '展开版面条' }));
    expect(screen.getByText('情报流')).toBeInTheDocument();
    expect(window.localStorage.getItem('bandnav-collapsed')).toBe('0');
    expect(document.querySelector('.sentinel')?.className).not.toContain('bandnav-collapsed');
  });
});

// B2 退出条件 (2026-11-17): 三态主题可切换 — 唯一驱动面是 <html data-theme>。
// 壳只负责呈现按钮与 cycleTheme 调用, 状态源仍是 contexts/ThemeContext (单一 ThemeProvider)。
describe('B2/R0: 四态主题意图 light → dark → paper → system (data-theme 只落解析值)', () => {
  let fetchMock: ReturnType<typeof makeFetch>;
  beforeEach(() => {
    fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
    try { window.localStorage.removeItem('hotspot-theme'); } catch { /* jsdom 兜底 */ }
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    try { window.localStorage.removeItem('hotspot-theme'); } catch { /* jsdom 兜底 */ }
  });

  it('按钮轮换四态; system 意图解析为 light 落 attribute, storage 存意图', async () => {
    render(
      <ThemeProvider>
        <MemoryRouter initialEntries={['/']}>
          <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
        </MemoryRouter>
      </ThemeProvider>,
    );
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('light'));

    // light → dark
    fireEvent.click(screen.getByRole('button', { name: '切换到夜航暗色' }));
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('dark'));

    // dark → paper
    fireEvent.click(screen.getByRole('button', { name: '切换到纸面版' }));
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('paper'));
    expect(window.localStorage.getItem('hotspot-theme')).toBe('paper');

    // paper → system: 意图 system, 解析值 (jsdom matchMedia matches=false) → light
    fireEvent.click(screen.getByRole('button', { name: '切换到跟随系统' }));
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('light'));
    expect(window.localStorage.getItem('hotspot-theme')).toBe('system');

    // system → light (轮换闭合)
    fireEvent.click(screen.getByRole('button', { name: '切换到晨间亮色' }));
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('light'));
    expect(window.localStorage.getItem('hotspot-theme')).toBe('light');
  });
});
