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
import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useTheme } from '../contexts/ThemeContext';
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

export function MenuNav({ activeLayer, bandItems, heartbeat, toolbar, children }: {
  /** 当前菜单归属 (null = 工具页且未命中 menuOf) */
  activeLayer: SentinelLayer | null;
  /** 二级导航条入口 (已按 gate 过滤) */
  bandItems: BandItem[];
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
  const showSubTabs = bandItems.length > 0 && pathname !== '/';

  useEffect(() => {
    const t = setInterval(() => setClock(clockText(new Date())), 30000);
    return () => clearInterval(t);
  }, []);

  // 窄屏抽屉: 路由切换后自动收起 (demo 移动端行为)
  useEffect(() => { setDrawerOpen(false); }, [pathname]);

  const go = (to: string) => { setDrawerOpen(false); navigate(to); };

  const navItem = (def: { layer: string; label: string; sub: string; to: string }, main: boolean) => (
    <a
      key={def.layer}
      className={`navitem${main ? ' main-nav' : ''}${navLayer === def.layer ? ' active' : ''}`}
      href={def.to}
      title={def.sub}
      aria-current={navLayer === def.layer ? 'page' : undefined}
      onClick={e => { e.preventDefault(); trackNav('tab_click', { target: `tab:${def.layer}`, path: def.to }); go(def.to); }}
    >
      {def.label}
    </a>
  );

  return (
    <>
      {/* ===== 侧栏: 一级导航 (4 项) + 底部系统心跳 ===== */}
      <aside className={`sn-sidebar${drawerOpen ? ' open' : ''}`} id="sn-sidebar">
        <a className="brand" href="/work" onClick={e => { e.preventDefault(); go('/work'); }}>
          <span className="brandmark" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
              <path d="M9 1.9 15 4v4.9c0 3.3-2.4 6-6 7.1-3.6-1.1-6-3.8-6-7.1V4l6-2.1Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
              <path d="M6.2 9.1l2 2 3.6-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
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
      <section className="sn-main">
        <header className="sn-topbar">
          <button
            type="button"
            className="mobile-menu"
            aria-label="菜单"
            aria-expanded={drawerOpen}
            aria-controls="sn-sidebar"
            onClick={() => setDrawerOpen(v => !v)}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>

          <div className="sn-crumb">工作空间 / <b>{crumb}</b></div>

          {/* DEV-0487: 页级工具组插槽 (首页检索/筛选收编入顶栏单行; 原 CommandBar 已于 DEV-0485 删除) */}
          {toolbar}

          <div className="sn-meta">
            <button type="button" className="iconbtn" onClick={cycleTheme} aria-label={theme === 'dark' ? '切换到纸面版' : theme === 'paper' ? '切换到跟随系统' : theme === 'system' ? '切换到晨间亮色' : '切换到夜航暗色'}>
              <svg className="tb-sun" viewBox="0 0 18 18" width="17" height="17" aria-hidden="true" focusable="false"><circle cx="9" cy="9" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M9 1.2v2.1M9 14.7v2.1M1.2 9h2.1M14.7 9h2.1M3.7 3.7l1.5 1.5M12.8 12.8l1.5 1.5M14.3 3.7l-1.5 1.5M5.2 12.8l-1.5 1.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>
              <svg className="tb-moon" viewBox="0 0 18 18" width="17" height="17" aria-hidden="true" focusable="false"><path d="M15.2 11.2A6.6 6.6 0 0 1 6.8 2.8a6.6 6.6 0 1 0 8.4 8.4Z" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" /></svg>
              <svg className="tb-paper" viewBox="0 0 18 18" width="17" height="17" aria-hidden="true" focusable="false"><rect x="3.5" y="2.5" width="11" height="13" rx="1.5" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M5.5 5.5h7M5.5 8.5h7M5.5 11.5h4" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" /></svg>
            </button>
            <span className="clock num">{clock}</span>
          </div>
        </header>

        {showSubTabs && (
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
    </>
  );
}
