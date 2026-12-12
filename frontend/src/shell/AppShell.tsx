/**
 * shell/AppShell — SentinelShell 组件本体 (NAV4 四菜单唯一壳的组装层)
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx:
 *  - 壳形态 (V9-B2, DEV-0470): `.sentinel.sn-shell` 两列网格 = MenuNav (232px 侧栏 + 主列 topbar/subtabs)
 *    → children 落在主列 `.sn-body`; 采集管道心跳 PipeBar 由壳注入侧栏底部系统卡
 *  - 2026-09-10 壳统一: 工具页 (PageLayout) 也走本壳, layer=null 表示无显式高亮层,
 *    未传 ingested 时壳自取 24h 收录数
 *  - 2026-09-13 NAV4: layer 语义为 menu key; menuOf() 判定工具页归属
 *  - 2026-12-01 B4 NAV3: 壳层接线 page_view 埋点 (spec §7)
 *  - 2026-12-02 V9-B2: 反转为 NAV4 四菜单; bandnav 折叠偏好 (bandnav-collapsed) 随功能删除
 */
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useFeatureFlags } from '../hooks/useFeatureFlags';
import { menuOf, normalizeLayer, SUBNAV_DEFS } from './menuOf';
import { fetchIngested24h, PipeProvider } from './pipe';
import { PipeBar } from './PipeBar';
import { MenuNav } from './MenuNav';
import { DegradedBanner } from './DegradedBanner';
import { OnboardingWizard } from '../components/sentinel/onboarding/OnboardingWizard';
import { trackNav } from '../lib/navTrack';
import type { SentinelLayer } from './types';
import './shell.css';

export function SentinelShell({ layer, ingested, toolbar, children }: {
  /** 四菜单高亮; null = 工具页 (由 menuOf(pathname) 自动推断归属) */
  layer: SentinelLayer | null;
  // DEV-0484: mode prop (阅读模式四档) 已退役 — 与今日闭环进度逻辑重复, 资讯流恒为全量
  /** 今日收录: 页面自算则传值 (null = 该页无此口径显示 …); 不传则壳自取 24h total */
  ingested?: number | null;
  /** DEV-0487: 页级工具组插槽 — 渲染于 topbar 面包屑与右段 meta 之间 (首页检索条收编于此) */
  toolbar?: React.ReactNode;
  children: React.ReactNode;
}) {
  const { pathname } = useLocation();
  const features = useFeatureFlags();

  const [selfIngested, setSelfIngested] = useState<number | null>(null);
  const shownIngested = ingested === undefined ? selfIngested : ingested;

  // 菜单 active 态: 优先用显式 layer, 否则按路径推断 (tool 页自动高亮归属菜单)
  const activeLayer = layer ?? menuOf(pathname);
  // 二级导航条: 当前菜单的子域入口 (gate 关闭不渲染); 未归属菜单 (如 oauth-callback) 不显示
  // V9-B2: 'action' 兼容别名归一为 work, 'knowledge' 自成一菜单
  const bandItems = activeLayer
    ? SUBNAV_DEFS[normalizeLayer(activeLayer)].filter(it => !it.gate || features[it.gate])
    : [];
  // /work 与 /knowledge 主页由页内视图 tab 承担切换；壳层二级导航只服务子路由，
  // 避免同一视口出现两条同语义 tab 行。子路由仍保留完整 SUBNAV_DEFS。
  const pageOwnsViewTabs = pathname === '/work' || pathname === '/work/'
    || pathname === '/knowledge' || pathname === '/knowledge/';

  // B4 埋点接线 (spec §7): 壳层页访问 page_view — 路径切换即上报 (navTrack 缓冲批量)
  useEffect(() => {
    trackNav('page_view', { path: pathname, layer: menuOf(pathname) ?? 'data' });
  }, [pathname]);

  useEffect(() => {
    if (ingested !== undefined) return;
    let alive = true;
    fetchIngested24h().then(n => { if (alive) setSelfIngested(n); });
    return () => { alive = false; };
  }, [ingested]);

  return (
    <PipeProvider>
      <div className="sentinel sn-shell">
        <MenuNav
          activeLayer={activeLayer}
          bandItems={bandItems}
          showSubTabs={!pageOwnsViewTabs}
          heartbeat={<PipeBar ingested={shownIngested} />}
          toolbar={toolbar}
        >
          {/* v0.11.0 FR-2: 全站降级横幅 (四菜单恒可见, 单一数据源 llm/health) */}
          <DegradedBanner />
          {children}
          {/* v0.11.0 FR-15: 首启 5 步向导 (覆盖层非新路由; 完成/跳过持久化, 可重入) */}
          <OnboardingWizard />
        </MenuNav>
      </div>
    </PipeProvider>
  );
}