/**
 * shell/MenuNav — V9 左侧栏 (sn-sidebar) + 主列顶栏 (sn-topbar) + 二级导航条 (sn-subtabs)
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx。
 * 2026-12-02 V9-B2 (DEV-0470) 壳层重构: masthead 顶部报头 + bandnav 吸顶圆条 →
 *  - aside.sn-sidebar: brandmark + 「工作空间 / WORKSPACE」三项 + 「系统 / SYSTEM」设置项 + 底部采集管道心跳卡
 *      (demo index.html L64-73 实测侧栏仅 4 个一级 navitem, 不含任何二级项)
 *  - header.sn-topbar: 窄屏抽屉开关 + 面包屑 + 页级工具组插槽 (DEV-0487) + 主题切换 + 时钟 (60px sticky; DEV-0485 起 CommandBar 已移除)
 *  - nav.sn-subtabs : 当前一级菜单的二级域 (V9 tab 语言); gate 关闭不渲染; **不可折叠** (demo 无折叠, 偏好键随之退役)
 * 不变量: aria-label="主导航" / trackNav('tab_click'|'chip_click') / cycleTheme 四态链 / Logo → /work / 品牌名 SecNews。
 */
import { Icon } from '../primitives/Icon';
import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useTheme } from '../contexts/ThemeContext';
import { usePoll } from '../hooks/usePoll';
import { chipIsCurrent, LAYER_DEFS, normalizeLayer } from './menuOf';
import { trackNav } from '../lib/navTrack';
import type { BandItem, SentinelLayer } from './types';

function clockText(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} · ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** 侧栏一级入口分两组渲染: 前三项 = 工作空间, 设置 = 系统 */
const WORKSPACE_LAYERS = LAYER_DEFS.filter(d => d.layer !== 'settings');
const SYSTEM_LAYERS = LAYER_DEFS.filter(d => d.layer === 'settings');

export function MenuNav({ activeLayer, bandItems, showSubTabs = true, heartbeat, toolbar, children }: {
  /** 当前菜单归属 (null = 工具页且未命中 menuOf) */
  activeLayer: SentinelLayer | null;
  /** 二级导航条入口 (已按 gate 过滤) */
  bandItems: BandItem[];
  /** 页内已有视图 tab 的主页不重复渲染壳层二级导航 */
  showSubTabs?: boolean;
  /** 侧栏底部采集管道心跳卡 (由壳注入 PipeBar, 保持 PipeProvider 在同一棵树) */
  heartbeat?: React.ReactNode;
  /** DEV-0487: 页级工具组 (渲染于 topbar 内, 面包屑与 meta 之间) */
  toolbar?: React.ReactNode;
  children: React.ReactNode;
}) {
  const navigate = useNavigate();
  const { theme, cycleTheme } = useTheme();
  const { pathname } = useLocation();
  const [clock, setClock] = useState(() => clockText(new Date()));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const sidebarRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  const mobileBottomRef = useRef<HTMLElement>(null);

  // NAV4: 'action'/'judge' 兼容别名归一后再比对 active 态
  const navLayer = activeLayer ? normalizeLayer(activeLayer) : null;
  const layerLabel = LAYER_DEFS.find(d => d.layer === navLayer)?.label ?? '资讯雷达';
  // 二级导航 current 唯一化: chip 路径存在嵌套 (/knowledge ⊂ /knowledge/graph、
  // /action ⊂ /action/events), chipIsCurrent 是前缀匹配, 直接 find 会同时点亮父子两项
  // 且面包屑取到父项。取最长 (最具体) 匹配 —— demo `.work-tab.active` 只有一个。
  const activeChip = bandItems.reduce<BandItem | null>(
    (best, it) => (chipIsCurrent(pathname, it.to) && (!best || it.to.length > best.to.length) ? it : best),
    null,
  );
  const crumb = activeChip?.label ?? layerLabel;
  const shouldShowSubTabs = showSubTabs && bandItems.length > 0 && pathname !== '/';

  // D-2 (DEV-0515): 时钟改 usePoll — 隐藏页停表 (无网络请求, 纯省渲染);
  // immediate=true 使回到前台立即校准显示, 不留 30s 旧钟面
  usePoll(() => setClock(clockText(new Date())), 30_000, { immediate: true });

  // 窄屏抽屉: 路由切换后自动收起 (demo 移动端行为)
  useEffect(() => { setDrawerOpen(false); }, [pathname]);

  useEffect(() => {
    if (!drawerOpen) return;
    const sidebar = sidebarRef.current;
    if (!sidebar) return;
    mainRef.current?.setAttribute('inert', '');
    mobileBottomRef.current?.setAttribute('inert', '');
    const focusables = Array.from(
      sidebar.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    );
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    first?.focus();

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setDrawerOpen(false);
        return;
      }
      if (event.key !== 'Tab' || !first || !last) return;
      const active = document.activeElement;
      if (event.shiftKey && (active === first || !sidebar.contains(active))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (active === last || !sidebar.contains(active))) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      mainRef.current?.removeAttribute('inert');
      mobileBottomRef.current?.removeAttribute('inert');
      if (sidebar.contains(document.activeElement)) menuButtonRef.current?.focus();
    };
  }, [drawerOpen]);

  const go = (to: string) => { setDrawerOpen(false); navigate(to); };

  const navItem = (def: { layer: string; label: string; sub: string; to: string; icon: typeof LAYER_DEFS[number]['icon'] }, main: boolean) => (
    <a
      key={def.layer}
      className={`navitem${main ? ' main-nav' : ''}${navLayer === def.layer ? ' active' : ''}`}
      href={def.to}
      title={def.sub}
      aria-current={navLayer === def.layer ? 'page' : undefined}
      onClick={e => { e.preventDefault(); trackNav('tab_click', { target: `tab:${def.layer}`, path: def.to }); go(def.to); }}
      children={<><Icon name={def.icon} size={18} className="sn-navicon" /><span>{def.label}</span></>}
    />
  );

  return (
    <>
      {/* ===== 侧栏: 一级导航 (4 项) + 底部系统心跳 ===== */}
      <aside
        ref={sidebarRef}
        className={`sn-sidebar${drawerOpen ? ' open' : ''}`}
        id="sn-sidebar"
        role={drawerOpen ? 'dialog' : undefined}
        aria-modal={drawerOpen ? true : undefined}
        aria-label={drawerOpen ? '主导航抽屉' : undefined}
      >
        <a className="brand" href="/work" onClick={e => { e.preventDefault(); go('/work'); }}>
          <span className="brandmark" aria-hidden="true">
            <Icon name="shield-check" size={18} />
          </span>
          <span className="brand-text">
            <span className="brandname">SecNews</span>
            <span className="brandsub">SECURITY INTEL STATION</span>
          </span>
        </a>

        <nav className="sn-nav" aria-label="主导航">
          <div className="navlabel">工作空间 / WORKSPACE</div>
          {WORKSPACE_LAYERS.map(def => navItem(def, true))}
          <div className="navlabel system">系统 / SYSTEM</div>
          {SYSTEM_LAYERS.map(def => navItem(def, false))}
        </nav>

        <div className="sidebar-bottom">{heartbeat}</div>
      </aside>
      {drawerOpen && <div className="sn-scrim" aria-hidden="true" onClick={() => setDrawerOpen(false)} />}

      {/* ===== 主列: topbar + 二级导航条 + 内容 ===== */}
      <section ref={mainRef} className={`sn-main${toolbar ? ' has-toolbar' : ''}`}>
        <header className="sn-topbar">
          <button
            ref={menuButtonRef}
            type="button"
            className="mobile-menu"
            aria-label="菜单"
            aria-expanded={drawerOpen}
            aria-controls="sn-sidebar"
            onClick={() => setDrawerOpen(v => !v)}
          >
            <Icon name="menu" size={16} />
          </button>

          <div className="sn-crumb">工作空间 / <b>{crumb}</b></div>

          {/* DEV-0487: 页级工具组插槽 (首页检索/筛选收编入顶栏单行; 原 CommandBar 已于 DEV-0485 删除) */}
          {toolbar}

          <div className="sn-meta">
            <button type="button" className="iconbtn" onClick={cycleTheme} aria-label={theme === 'dark' ? '切换到纸面版' : theme === 'paper' ? '切换到跟随系统' : theme === 'system' ? '切换到晨间亮色' : '切换到夜航暗色'}>
              <Icon name="sun" size={17} className="tb-sun" />
              <Icon name="moon" size={17} className="tb-moon" />
              <Icon name="file-text" size={17} className="tb-paper" />
            </button>
            <span className="clock num">{clock}</span>
          </div>
        </header>

        {shouldShowSubTabs && (
          <nav className="sn-subtabs" aria-label="二级导航">
            {bandItems.map(it => (
              <a
                key={it.to}
                className={`sn-subtab${activeChip?.to === it.to ? ' current' : ''}`}
                href={it.to}
                aria-current={activeChip?.to === it.to ? 'true' : undefined}
                onClick={e => { e.preventDefault(); trackNav('chip_click', { target: `chip:${it.label}`, path: it.to, layer: navLayer ?? undefined }); go(it.to); }}
              >
                {it.label}
              </a>
            ))}
          </nav>
        )}

        <div className="sn-body">{children}</div>
      </section>

      <nav ref={mobileBottomRef} className="sn-mobile-bottom" aria-label="移动端导航">
        {LAYER_DEFS.map(def => (
          <a
            key={def.layer}
            href={def.to}
            className={`sn-mobile-bottom-item${navLayer === def.layer ? ' active' : ''}`}
            aria-current={navLayer === def.layer ? 'page' : undefined}
            onClick={e => {
              e.preventDefault();
              trackNav('tab_click', { target: `tab:${def.layer}`, path: def.to });
              go(def.to);
            }}
          >
            <Icon name={def.icon} size={18} />
            <span>{def.label}</span>
          </a>
        ))}
      </nav>
    </>
  );
}
