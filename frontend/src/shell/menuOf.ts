/**
 * shell/menuOf — NAV4 四菜单定义 + 二级导航条数据源 + 路径归属判定
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx。
 * 2026-12-01 B4 (NAV3, owner 裁决 R4 / DEV-0445): 四菜单合并为三菜单。
 * 2026-12-02 V9-B2 (owner 裁决 / DEV-0470): **反转 R4 → NAV4 四菜单 + V9 左侧栏壳** —
 * 仍然只动导航层, 不动路由树: /action /deep /report /cases /judge 等旧路径全部保留直达,
 * /knowledge 系列页 (含 /deep /reviews /reader /tags /extract /search) 归属由 work 迁回 knowledge。
 * 守卫 = routes/__tests__/nav4_shell.test.tsx (NAV4 口径) + shell/AppShell.test.tsx (运行时)。
 */
import type { BandItem, SentinelLayer } from './types';
import type { IconName } from '../components/icons/iconNames';

/** NAV4 主层 id (LAYER_DEFS / SUBNAV_DEFS 的唯一键集) — 一级入口恒为 4, 第 5 个需 owner 裁决 */
export type PrimaryLayer = 'data' | 'work' | 'knowledge' | 'settings';

/**
 * NAV4 四菜单 (V9-B2): 资讯雷达 / 工作台 / 知识库 / 设置
 *  - 资讯雷达 → / (情报流 + 采集管道 + 历史)
 *  - 工作台   → /work (AI 简报 + 本周行动 + 报告产出)
 *  - 知识库   → /knowledge (知识总览 / 图谱 / 检索 / 标签 / 复习)
 *  - 设置     → /settings (全局配置 + 维护诊断 + 扩展域)
 * 侧栏渲染顺序 = 数组顺序 ('系统 / SYSTEM' 分组标签前为前三项, 设置单独成组)。
 */
export const LAYER_DEFS: { layer: PrimaryLayer; label: string; sub: string; to: string; icon: IconName }[] = [
  { layer: 'data', label: '资讯雷达', sub: '看什么 — 情报流、质量筛选、采集管道', to: '/', icon: 'radar' },
  { layer: 'work', label: '工作台', sub: 'AI 解读 — 今日简报、本周行动、报告', to: '/work', icon: 'briefcase-business' },
  { layer: 'knowledge', label: '知识库', sub: '沉淀 — 总览、图谱、检索、复习', to: '/knowledge', icon: 'library' },
  { layer: 'settings', label: '设置', sub: '怎么配 — 全局配置、维护诊断、扩展域', to: '/settings', icon: 'settings' },
];

/** 兼容别名 → 主层归一 ('action' 仍归工作台; 'judge' 属资讯域遗留) */
export function normalizeLayer(layer: SentinelLayer): PrimaryLayer {
  if (layer === 'settings') return 'settings';
  if (layer === 'knowledge') return 'knowledge';
  if (layer === 'action' || layer === 'work') return 'work';
  return 'data';
}

/** 二级导航条 (SUBNAV) — 活动一级菜单的子域入口, 渲染在主列 topbar 之下。
 *  V9-B2: 原 bandnav 吸顶圆条退役为 V9 tab 语言 (.sn-subtab); 折叠偏好 (bandnav-collapsed) 随功能删除。
 *  数据源沿用 BANDNAV 定义口径: gate 项与 routes/index.tsx 的 features.* 条件注册同源,
 *  gate 关闭的条目不渲染; 条目出口必须命中真实路由。 */
export const SUBNAV_DEFS: Record<PrimaryLayer, BandItem[]> = {
  data: [
    { label: '情报流', to: '/' },
    { label: '采集管道', to: '/secnews/pipeline', gate: 'secnews' },
    { label: '历史', to: '/history' },
  ],
  work: [
    { label: '行动', to: '/action' },
    { label: '通稿审核', to: '/action/events' },
    { label: '报告', to: '/report' },
  ],
  knowledge: [
    { label: '知识总览', to: '/knowledge' },
    { label: '图谱', to: '/knowledge/graph' },
    { label: '检索', to: '/search' },
    { label: '标签', to: '/tags' },
    { label: '复习', to: '/knowledge/review' },
  ],
  settings: [
    { label: '全局配置', to: '/settings' },
    { label: '维护诊断', to: '/maint' },
    // C-1 (v0.9.0 R2 / D5「挂 1」): 系统观测从仅 URL 直达挂回设置二级导航
    { label: '系统观测', to: '/secnews/observability', gate: 'secnews' },
  ],
};

/** 子项 current 判定: '/' 只精确匹配, 其余前缀匹配 (到下一段为止) */
export function chipIsCurrent(pathname: string, to: string): boolean {
  if (to === '/') return pathname === '/';
  return pathname === to || pathname.startsWith(`${to}/`);
}

/**
 * 路径 → 菜单归属 (NAV4: 四菜单壳 active 态判定, V9-B2 口径)。
 * 优先级: 精确匹配 > 前缀匹配; 未命中返回 null.
 */
export function menuOf(pathname: string): PrimaryLayer | null {
  // 资讯雷达域: '/' 首页 + 兼容 redirect 源路径 (/judge → /) + 质量/历史工具页
  if (pathname === '/' || pathname.startsWith('/judge')) return 'data';
  if (pathname.startsWith('/quality') || pathname.startsWith('/history')) return 'data';
  // 设置域先判 (含 secnews/observability 之前的精确前缀)
  if (pathname.startsWith('/settings') || pathname.startsWith('/maint')) return 'settings';
  // 知识库域 (V9-B2 恢复一级入口): 域路由 + 深读/复习/阅读 + 标签/抽取/检索
  if (pathname.startsWith('/knowledge')) return 'knowledge';
  if (pathname.startsWith('/deep') || pathname.startsWith('/reviews') || pathname.startsWith('/reader')) return 'knowledge';
  if (pathname.startsWith('/tags') || pathname.startsWith('/extract') || pathname.startsWith('/search')) return 'knowledge';
  // 工作台域: 落地页 + 原行动域 (/cases 深链 redirect → /action)
  if (pathname.startsWith('/work') || pathname.startsWith('/cases')) return 'work';
  if (pathname.startsWith('/action')) return 'work';
  if (pathname.startsWith('/report')) return 'work';
  if (pathname.startsWith('/secnews')) {
    // secnews 子视图按内容归属: feed/pipeline/analytics→data, knowledge/analyze→knowledge, observability→settings
    const sub = pathname.replace(/^\/secnews\/?/, '') || 'feed';
    if (sub === 'knowledge' || sub === 'analyze') return 'knowledge';
    if (sub === 'observability') return 'settings';
    return 'data';
  }
  return null;
}
