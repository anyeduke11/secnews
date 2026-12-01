/**
 * shell/menuOf — 三菜单定义 + 版面条 chip 定义 + 路径归属判定
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx。
 * 2026-12-01 B4 (v0.8.11 NAV3, owner 裁决 R4): 四菜单合并为三菜单 —
 * 只合并导航层, 不动路由树 (/knowledge /action 等旧路径全部保留直达)。
 */
import type { BandItem, SentinelLayer } from './types';

/** NAV3 主层 id (LAYER_DEFS / BANDNAV_DEFS 的唯一键集) */
export type PrimaryLayer = 'data' | 'work' | 'settings';

/** NAV3 (B4, 2026-12-01): 三菜单壳 — 资讯 / 工作台 / 设置
 *  - 资讯 → / (情报流 + 质量区 + 采集管道 + 历史)
 *  - 工作台 → /work (知识 + 行动聚合落地页: 能力区块导航卡 + 近期建议 + 增量摘要)
 *  - 设置 → /settings (全局配置 + 维护诊断 + 扩展域)
 *  守卫 = routes/__tests__/nav4_shell.test.tsx (NAV3 口径)
 *  Phase 2 编辑部形态 (DEV-0181): 导航改排版式 nv (衬线 + accent 下划线), 不再用图标
 */
export const LAYER_DEFS: { layer: PrimaryLayer; label: string; sub: string; to: string }[] = [
  { layer: 'data', label: '资讯', sub: '看什么 — 情报流、质量筛选、采集管道', to: '/' },
  { layer: 'work', label: '工作台', sub: '沉淀与做什么 — 知识库、图谱、行动、产出', to: '/work' },
  { layer: 'settings', label: '设置', sub: '怎么配 — 全局配置、维护诊断、扩展域', to: '/settings' },
];

/** 兼容别名 → 主层归一 ('judge' 属资料层遗留, 'knowledge'/'action' 归工作台) */
export function normalizeLayer(layer: SentinelLayer): PrimaryLayer {
  if (layer === 'settings') return 'settings';
  if (layer === 'knowledge' || layer === 'action' || layer === 'work') return 'work';
  return 'data';
}

/** 版面条 (bandnav, 方案A 原型) — 当前菜单的二级域 chip (NAV3: 总数 ≤10)。
 *  gate 项与 routes/index.tsx 的 features.* 条件注册同源: gate 关闭的 chip 不渲染。
 *  B4 收编: knowledge 6→3 (khub/library/review 并入 KnowledgeTabs 既有 tab);
 *  data 5→3 (quality 并入管道页口径, analytics 经 /work 落地页卡进入);
 *  action 组随 work 菜单 (通稿审核 /action/events 经 /action 子路由/落地页进入)。 */
export const BANDNAV_DEFS: Record<PrimaryLayer, BandItem[]> = {
  data: [
    { label: '情报流', to: '/' },
    { label: '采集管道', to: '/secnews/pipeline', gate: 'secnews' },
    { label: '历史', to: '/history' },
  ],
  work: [
    { label: '知识库', to: '/knowledge' },
    { label: '图谱', to: '/knowledge/graph' },
    { label: '检索', to: '/search' },
    { label: '行动', to: '/action' },
    { label: '报告', to: '/report' },
  ],
  settings: [
    { label: '全局配置', to: '/settings' },
    { label: '维护诊断', to: '/maint' },
  ],
};

/** chip current 判定: '/' 只精确匹配, 其余前缀匹配 (到下一段为止) */
export function chipIsCurrent(pathname: string, to: string): boolean {
  if (to === '/') return pathname === '/';
  return pathname === to || pathname.startsWith(`${to}/`);
}

/** A7 (DEV-0188): 版面条收起态持久化 key — jsdom/隐私模式无 localStorage 时静默降级 */
const BANDNAV_COLLAPSED_KEY = 'bandnav-collapsed';

export function readBandnavCollapsed(): boolean {
  try {
    return window.localStorage.getItem(BANDNAV_COLLAPSED_KEY) === '1';
  } catch {
    return false;
  }
}

export function writeBandnavCollapsed(v: boolean): void {
  try {
    window.localStorage.setItem(BANDNAV_COLLAPSED_KEY, v ? '1' : '0');
  } catch {
    /* 无 storage 环境 — 仅会话内生效 */
  }
}

/**
 * 路径 → 菜单归属 (NAV3: 三菜单壳 active 态判定, B4 口径).
 * 原 knowledge/action 域 (含 /knowledge /action /deep /report /tags /search 等)
 * 全部归 work; 只合并导航层, 路由树不变。
 * 优先级: 精确匹配 > 前缀匹配; 未命中返回 null.
 */
export function menuOf(pathname: string): PrimaryLayer | null {
  // 资讯域: '/' 首页 + 兼容 redirect 源路径 (/judge → /) + 资料工具页
  if (pathname === '/' || pathname.startsWith('/judge')) return 'data';
  if (pathname.startsWith('/quality') || pathname.startsWith('/history')) return 'data';
  // 设置域先判 (含 secnews/observability 之前的精确前缀)
  if (pathname.startsWith('/settings') || pathname.startsWith('/maint')) return 'settings';
  // 工作台域: 落地页 + 原知识域 + 原行动域 (/cases 深链 redirect → /action)
  if (pathname.startsWith('/work') || pathname.startsWith('/knowledge') || pathname.startsWith('/cases')) return 'work';
  if (pathname.startsWith('/deep') || pathname.startsWith('/reviews') || pathname.startsWith('/reader')) return 'work';
  if (pathname.startsWith('/action')) return 'work';
  if (pathname.startsWith('/report')) return 'work';
  if (pathname.startsWith('/tags') || pathname.startsWith('/extract') || pathname.startsWith('/search')) return 'work';
  if (pathname.startsWith('/secnews')) {
    // secnews 子视图按内容归属: feed/pipeline/analytics→data, knowledge/analyze→work, observability→settings
    const sub = pathname.replace(/^\/secnews\/?/, '') || 'feed';
    if (sub === 'knowledge' || sub === 'analyze') return 'work';
    if (sub === 'observability') return 'settings';
    return 'data'; // feed / pipeline / analytics 及默认归资讯
  }
  return null;
}