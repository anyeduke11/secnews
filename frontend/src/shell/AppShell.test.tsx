// frontend/src/shell/AppShell.test.tsx
// 2026-09-13 NAV4 → 2026-12-01 B4 NAV3 → 2026-12-02 V9-B2 NAV4: 壳既服务一级菜单页 (页面渲染壳)
// 也服务工具页 (PageLayout 渲染壳), 锁定三点:
//  1. usePipeReloadOnSse 在 Provider 之外 (页面组件体) 也能触发心跳条重拉
//  2. layer=null: 侧栏一级项由 menuOf 自动高亮归属菜单 (工具页的"我在哪"已不需要更多菜单)
//  3. ingested 未传时壳自取 24h total 并显示 "N 篇"
//  P2 (2026-09-13): 更多菜单 (SentinelMoreMenu / UTILITY_GROUPS) 物理删除 — 工具页高亮改由 menuOf 接管
// B8-a (2026-11-19): 自 components/sentinel/SentinelShell.test.tsx 迁入 shell/ (随兼容桥物理删除)。
// B4 (2026-12-01): NAV4→NAV3 同批改写 — chips 清单/别名归一 (layer="action" 高亮工作台)。
// V9-B2 (2026-12-02, DEV-0470): 壳形态改 V9 侧栏; 「版面条 bandnav」→「二级导航 sn-subtabs」,
// 折叠偏好 (bandnav-collapsed) 随功能删除; 知识库回归一级菜单 (chips 清单按层 3/3/5/2)。
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Routes, Route, useLocation } from 'react-router-dom';
import { SentinelShell } from './AppShell';
import { usePipeReloadOnSse } from './pipe';
import { ThemeProvider } from '../contexts/ThemeContext';

const SOURCES = { sources: [{ category: 'security', source_name: 'FreeBuf', status: 'active' }], registered_total: 1, registered_active: 1, registered_stale: 0, registered_dead: 0 };

function makeFetch() {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    // DEV-0493 口径迁移: 「今日收录」不再由壳拉 /api/hotspots?limit=1 取 total,
    // 改走指标注册表 /api/metrics/today_intake 的 payload.value — 桩必须跟随契约,
    // 否则壳渲染 "…" 而用例断言 "7 篇" (2026-12-05 复跑实测)。
    const body = url.startsWith('/api/sources/health') ? SOURCES
      : url.startsWith('/api/metrics/today_intake')
        ? {
            metric_id: 'today_intake', label: '今日收录', value: 7,
            window_start: '2026-12-04T16:00:00+00:00', window_end: '2026-12-05T16:00:00+00:00',
            timezone: 'Asia/Shanghai', sample_limit: 1, source_table: 'hotspots',
            cutoff_field: 'ingested_at', exclusions: ['is_fallback = 0', 'is_hidden = 0'],
            consumers: ['shell heartbeat'],
          }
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

  it('layer=null: 侧栏一级项由 menuOf 自动高亮归属菜单 (P2 后无更多菜单)', () => {
    render(
      <MemoryRouter initialEntries={['/settings']}>
        <Routes>
          <Route path="/settings" element={<SentinelShell layer={null} ingested={null}><div>tool</div></SentinelShell>} />
        </Routes>
      </MemoryRouter>,
    );
    // NAV4: 工具页通过 menuOf(pathname) 自动高亮归属菜单 (V9 侧栏: .navitem.main-nav / 系统项)
    const mainNav = within(screen.getByRole('navigation', { name: '主导航' }));
    expect(mainNav.getByRole('link', { name: /^设置/ }).className).toContain('active');
    // V9-B2: 知识库回归一级菜单 (侧栏 4 项: 资讯雷达 / 工作台 / 知识库 / 设置), 行动仍不设一级入口
    expect(mainNav.getByRole('link', { name: /^知识库/ })).toHaveAttribute('href', '/knowledge');
    expect(mainNav.queryByRole('link', { name: /^行动$/ })).toBeNull();
    // P2: 更多菜单物理删除, 不再存在「更多」按钮
    expect(screen.queryByRole('button', { name: '更多' })).toBeNull();
  });

  it('layer 兼容别名归一: layer="action" (旧调用点) 高亮工作台一级项', () => {
    render(
      <MemoryRouter initialEntries={['/action']}>
        <SentinelShell layer="action" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(within(screen.getByRole('navigation', { name: '主导航' })).getByRole('link', { name: /^工作台/ }).className).toContain('active');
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
    // 守卫意图 (未随口径迁移改变): 显式传 ingested=null = 该页无此口径, 壳不得再自发取数;
    // 取数口 2026-12-04 起为 /api/metrics/today_intake, 故按该前缀计数。
    expect(fetchMock.mock.calls.filter(c => String(c[0]).startsWith('/api/metrics/today_intake')).length).toBe(1);
    // 心跳条其它格子无数据时也显示 "…", 只看「今日收录」这一格
    expect(screen.getByText('今日收录').nextElementSibling?.textContent).toBe('…');
  });
});

describe('SentinelShell 二级导航 sn-subtabs (V9-B2 壳形态, DEV-0470)', () => {
  let fetchMock: ReturnType<typeof makeFetch>;
  beforeEach(() => {
    fetchMock = makeFetch();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  const chips = () => Array.from(
    screen.getByRole('navigation', { name: '二级导航' }).querySelectorAll('.sn-subtab'),
  ).map(c => c.textContent);

  it('资讯雷达 (/): 不渲染重复二级导航, 频道与归域由页内筛选面板承接', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('navigation', { name: '二级导航' })).toBeNull();
  });

  it('/work 主页由页内双 tab 承接, 不重复渲染壳层二级导航', () => {
    render(
      <MemoryRouter initialEntries={['/work']}>
        <SentinelShell layer="work" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('navigation', { name: '二级导航' })).toBeNull();
  });

  it('/knowledge 主页由页内四视图 tab 承接, 子路由仍渲染壳层二级导航', () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={['/knowledge']}>
        <SentinelShell layer="knowledge" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('navigation', { name: '二级导航' })).toBeNull();
    unmount();
    render(
      <MemoryRouter initialEntries={['/knowledge/graph']}>
        <SentinelShell layer="knowledge" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(chips()).toEqual(['知识总览', '图谱', '检索', '标签', '复习']);
  });

  it('工具页 (layer=null + /report): menuOf 自动归属工作台, 报告 chip current', () => {
    render(
      <MemoryRouter initialEntries={['/report']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(screen.getByRole('navigation', { name: '二级导航' }).querySelector('.sn-subtab.current'))
      .toHaveTextContent('报告');
  });

  it('点击 chip 走 react-router 导航', () => {
    function LocProbe() {
      const loc = useLocation();
      return <div data-testid="loc">{loc.pathname}</div>;
    }
    render(
      <MemoryRouter initialEntries={['/knowledge/graph']}>
        <SentinelShell layer="knowledge" ingested={null}><LocProbe /></SentinelShell>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByText('检索'));
    expect(screen.getByTestId('loc')).toHaveTextContent('/search');
  });

  it('work 域 (layer=null + /action): 渲染 3 个 chip, current = 行动 (行动组并入工作台)', async () => {
    render(
      <MemoryRouter initialEntries={['/action']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(chips()).toEqual(['行动', '通稿审核', '报告']);
      expect(screen.getByRole('navigation', { name: '二级导航' }).querySelector('.sn-subtab.current'))
        .toHaveTextContent('行动');
    });
  });

  it('knowledge 域 (layer=null + /knowledge/graph): 渲染 5 个 chip, 唯一 current = 图谱 (最长匹配)', () => {
    render(
      <MemoryRouter initialEntries={['/knowledge/graph']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    expect(chips()).toEqual(['知识总览', '图谱', '检索', '标签', '复习']);
    const sub = screen.getByRole('navigation', { name: '二级导航' });
    // 嵌套路径 (/knowledge ⊂ /knowledge/graph) 前缀匹配会点亮父子两项 — 只允许最具体的一项 active
    expect(sub.querySelectorAll('.sn-subtab.current')).toHaveLength(1);
    expect(sub.querySelector('.sn-subtab.current')).toHaveTextContent('图谱');
    // 面包屑同源取最具体项, 不得停留在父项「知识总览」
    expect(document.querySelector('.sn-crumb')?.textContent).toContain('图谱');
  });

  it('chip 嵌套 (layer=null + /action/events): 通稿审核 current, 父项 行动 不亮', () => {
    render(
      <MemoryRouter initialEntries={['/action/events']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const sub = screen.getByRole('navigation', { name: '二级导航' });
    expect(sub.querySelectorAll('.sn-subtab.current')).toHaveLength(1);
    expect(sub.querySelector('.sn-subtab.current')).toHaveTextContent('通稿审核');
  });

  it('未落 chip 的子路径 (/knowledge/canvas): 回退点亮父项 chip', () => {
    render(
      <MemoryRouter initialEntries={['/knowledge/canvas']}>
        <SentinelShell layer={null} ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const sub = screen.getByRole('navigation', { name: '二级导航' });
    expect(sub.querySelector('.sn-subtab.current')).toHaveTextContent('知识总览');
  });

  it('侧栏一级导航恒 4 项, 二级导航不可折叠 (demo 无折叠偏好)', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const main = screen.getByRole('navigation', { name: '主导航' });
    // DEV-0490 (外部 Icon 化批适配): navitem 现为 <Icon/><span>{label}</span>,
    // JSX 缩进使 textContent 带前导空白 — trim 后比对, 守卫意图 (4 项文本正确) 不变
    expect(Array.from(main.querySelectorAll('.navitem.main-nav')).map(n => n.textContent?.trim()))
      .toEqual(['资讯雷达', '工作台', '知识库']);
    expect(Array.from(main.querySelectorAll('.navitem')).length).toBe(4);
    expect(main.querySelectorAll('.sn-navicon')).toHaveLength(4);
    expect(screen.queryByRole('button', { name: /版面条/ })).toBeNull();
    expect(window.localStorage.getItem('bandnav-collapsed')).toBeNull();
  });

  it('移动端底部四入口与侧栏同源, 当前菜单高亮且可导航', () => {
    function LocProbe() {
      const loc = useLocation();
      return <div data-testid="loc">{loc.pathname}</div>;
    }
    render(
      <MemoryRouter initialEntries={['/work']}>
        <SentinelShell layer="work" ingested={null}><LocProbe /></SentinelShell>
      </MemoryRouter>,
    );
    const bottom = screen.getByRole('navigation', { name: '移动端导航' });
    expect(Array.from(bottom.querySelectorAll('a')).map(a => a.textContent?.trim()))
      .toEqual(['资讯雷达', '工作台', '知识库', '设置']);
    expect(bottom.querySelector('.active')).toHaveTextContent('工作台');
    fireEvent.click(within(bottom).getByText('知识库'));
    expect(screen.getByTestId('loc')).toHaveTextContent('/knowledge');
  });

  it('窄屏抽屉: 菜单键展开侧栏 (aria-expanded + .open), 点遮罩收起', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const btn = screen.getByRole('button', { name: '菜单' });
    expect(btn).toHaveAttribute('aria-expanded', 'false');
    expect(document.querySelector('.sn-sidebar.open')).toBeNull();
    fireEvent.click(btn);
    expect(btn).toHaveAttribute('aria-expanded', 'true');
    expect(document.querySelector('.sn-sidebar.open')).toBeTruthy();
    fireEvent.click(document.querySelector('.sn-scrim') as Element);
    expect(screen.getByRole('button', { name: '菜单' })).toHaveAttribute('aria-expanded', 'false');
  });

  it('窄屏抽屉: Esc 关闭并把焦点还给菜单键', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    const btn = screen.getByRole('button', { name: '菜单' });
    fireEvent.click(btn);
    await waitFor(() => expect(screen.getByRole('link', { name: /SecNews/ })).toHaveFocus());
    expect(document.querySelector('.sn-main')).toHaveAttribute('inert');
    expect(document.querySelector('.sn-mobile-bottom')).toHaveAttribute('inert');
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(btn).toHaveAttribute('aria-expanded', 'false');
    expect(document.querySelector('.sn-sidebar.open')).toBeNull();
    expect(document.querySelector('.sn-main')).not.toHaveAttribute('inert');
    expect(document.querySelector('.sn-mobile-bottom')).not.toHaveAttribute('inert');
    expect(btn).toHaveFocus();
  });

  it('窄屏抽屉: Tab / Shift+Tab 在抽屉内循环', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <SentinelShell layer="data" ingested={null}><div>x</div></SentinelShell>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole('button', { name: '菜单' }));
    const first = screen.getByRole('link', { name: /SecNews/ });
    const last = within(screen.getByRole('navigation', { name: '主导航' })).getByRole('link', { name: /^设置/ });
    await waitFor(() => expect(first).toHaveFocus());
    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true });
    expect(last).toHaveFocus();
    fireEvent.keyDown(document, { key: 'Tab' });
    expect(first).toHaveFocus();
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
