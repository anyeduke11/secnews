import type { IconName } from '../components/ui/Icon'

export type PrimaryLayer = 'data' | 'work' | 'knowledge' | 'settings'

export interface PrimaryMenuDef {
  layer: PrimaryLayer
  label: string
  shortLabel: string
  sub: string
  to: string
  icon: IconName
  group: 'workspace' | 'system'
}

/** 一级入口恒为 4；顺序与生产 LAYER_DEFS 对齐。 */
export const PRIMARY_MENUS: PrimaryMenuDef[] = [
  { layer: 'data', label: '资讯雷达', shortLabel: '雷达', sub: '情报供给、质量门禁与采集管道', to: '/', icon: 'radar', group: 'workspace' },
  { layer: 'work', label: '工作台', shortLabel: '工作', sub: '今日简报、研判案件与行动回执', to: '/work', icon: 'briefcase', group: 'workspace' },
  { layer: 'knowledge', label: '知识库', shortLabel: '知识', sub: '图谱、编目、深读与间隔复习', to: '/knowledge', icon: 'book', group: 'workspace' },
  { layer: 'settings', label: '设置', shortLabel: '设置', sub: '模型、信源、开关与系统运行态', to: '/settings', icon: 'settings', group: 'system' },
]

export interface SubnavItem {
  label: string
  to: string
  gate?: string
  hint?: string
}

/** 二级条补齐生产仅 URL 可达的子路由，一级菜单不增项。 */
export const SUBNAV_DEFS: Record<PrimaryLayer, SubnavItem[]> = {
  data: [
    { label: '情报雷达', to: '/', hint: '每日简报与必读情报' },
    { label: '安全态势分析', to: '/secnews/analytics', hint: 'CVE、ATT&CK 与合规矩阵' },
    { label: '质量校对', to: '/quality', hint: '质量门禁与过滤规则' },
    { label: '采集管道', to: '/secnews/pipeline', gate: 'secnews', hint: 'KL 五阶段与死信队列' },
    { label: '采集历史', to: '/history', hint: '批次记录与收藏回看' },
  ],
  work: [
    { label: '行动队列', to: '/action', hint: '案件、建议与审批收件箱' },
    { label: '执行总览', to: '/action/overview', hint: '漏斗、SLA 与回执率' },
    { label: '指挥台', to: '/action/console', hint: 'Case–Claim–Run–Artifact' },
    { label: '通稿审核', to: '/action/events', hint: 'MP-2 事件类型人工审定' },
    { label: '研判报告', to: '/report', hint: '日报、周报与月报' },
  ],
  knowledge: [
    { label: '知识总览', to: '/knowledge', hint: '目录、体系与 K3 学习回路' },
    { label: '实体图谱', to: '/knowledge/graph', hint: '关系画布与文字索引' },
    { label: '加工流水线', to: '/knowledge/pipeline', hint: '导入、处理、编译、复利' },
    { label: '编目与沉淀', to: '/knowledge/library', hint: '资料编目与 v1 知识目录' },
    { label: '统一检索', to: '/search', hint: '跨资讯、知识与 Wiki 检索' },
    { label: '标签体系', to: '/tags', hint: '标签与实体抽取' },
    { label: '间隔复习', to: '/knowledge/review', hint: 'SM-2 到期卡与记忆评分' },
  ],
  settings: [
    { label: '全局设置', to: '/settings', hint: '九类配置分区' },
    { label: '系统观测', to: '/secnews/observability', gate: 'secnews', hint: '指标、阈值与审计' },
    { label: '维护诊断', to: '/maint', hint: '数据库、索引与危险区确认' },
  ],
}

export function chipIsCurrent(pathname: string, to: string): boolean {
  if (to === '/') return pathname === '/'
  return pathname === to || pathname.startsWith(`${to}/`)
}

/** 父子路径重叠时取最长匹配，未命中子路径回退父项；保证唯一 current。 */
export function activeSubnavTo(pathname: string, items: SubnavItem[]): string | null {
  const matches = items.filter((item) => chipIsCurrent(pathname, item.to)).sort((a, b) => b.to.length - a.to.length)
  return matches[0]?.to ?? items[0]?.to ?? null
}

export function menuOf(pathname: string): PrimaryLayer | null {
  if (pathname === '/' || pathname.startsWith('/quality') || pathname.startsWith('/history')) return 'data'
  if (pathname === '/secnews/analytics' || pathname === '/secnews/pipeline' || pathname === '/judge') return 'data'
  if (pathname.startsWith('/settings') || pathname.startsWith('/maint') || pathname.startsWith('/sentinel/settings')) return 'settings'
  if (pathname === '/secnews/observability') return 'settings'
  if (pathname.startsWith('/knowledge') || pathname.startsWith('/deep') || pathname.startsWith('/tags') || pathname.startsWith('/search') || pathname.startsWith('/extract') || pathname.startsWith('/reader') || pathname.startsWith('/reviews')) return 'knowledge'
  if (pathname.startsWith('/work') || pathname.startsWith('/action') || pathname.startsWith('/cases') || pathname.startsWith('/report') || pathname === '/secnews/analyze') return 'work'
  if (pathname.startsWith('/secnews')) return 'data'
  return null
}

export interface ModuleDirectoryItem {
  path: string
  label: string
  layer: PrimaryLayer
  description: string
  keywords: string
  gate?: string
}

export const MODULE_DIRECTORY: ModuleDirectoryItem[] = [
  { path: '/', label: '资讯雷达首页', layer: 'data', description: '今日必读、官方简报、待读队列与情报准入闸', keywords: '首页 简报 情报流 feed digest' },
  { path: '/secnews/analytics', label: '安全态势分析', layer: 'data', description: 'CVE 热力、ATT&CK 映射与合规控制矩阵', keywords: 'cve attck 合规 热力图 analytics' },
  { path: '/quality', label: '质量校对室', layer: 'data', description: '门禁 24h 统计、L0–L2 过滤规则与拒收回放', keywords: '质量 过滤 拒收 quality filter', gate: 'info_filter' },
  { path: '/secnews/pipeline', label: '采集与 KL 管道', layer: 'data', description: '五阶段漏斗、书签存活、死信队列与 token 台账', keywords: '管道 死信 kl 书签 pipeline', gate: 'secnews' },
  { path: '/history', label: '采集与浏览历史', layer: 'data', description: '批次摘要、收藏夹与归档记录', keywords: '历史 批次 收藏 history' },
  { path: '/work', label: '今日工作台', layer: 'work', description: 'AI 简报、六步审批流、本周行动与 KPI 证据', keywords: '工作台 简报 kpi 审批 work' },
  { path: '/action', label: '今日行动队列', layer: 'work', description: '判读待办、Case 队列、建议草稿与审批收件箱', keywords: '行动 队列 case advice 审批' },
  { path: '/action/overview', label: '行动执行总览', layer: 'work', description: '工作流漏斗、SLA 积压、执行产物与回执核算', keywords: '执行 总览 漏斗 sla 回执' },
  { path: '/action/console', label: '行动执行指挥台', layer: 'work', description: 'Case → Claim → Run → Artifact 全链操作面板', keywords: '指挥台 执行 run artifact console' },
  { path: '/action/events', label: '通稿与事件审核', layer: 'work', description: '事件类型映射候选批准、驳回与批量置信阈值', keywords: '通稿 审核 事件 mp2 技术映射' },
  { path: '/report', label: '研判报告中心', layer: 'work', description: '日报、周报、月报三周期产出与导出预览', keywords: '报告 日报 周报 月报 report' },
  { path: '/knowledge', label: '知识库总览', layer: 'knowledge', description: '四视图切换、知识对象、SM-2 到期与学习回路', keywords: '知识 总览 wiki 卡片 taxonomy' },
  { path: '/knowledge/graph', label: '实体关系图谱', layer: 'knowledge', description: '概念/CVE/技战术关系画布与文字索引', keywords: '图谱 关系 画布 graph' },
  { path: '/knowledge/pipeline', label: '知识加工流水线', layer: 'knowledge', description: '导入、处理、编译、复利四步工作台', keywords: '导入 编译 cubox obsidian pipeline' },
  { path: '/knowledge/library', label: '编目室', layer: 'knowledge', description: '按领域、主题、类型与难度筛选的编目视图', keywords: '编目 资料库 筛选 library' },
  { path: '/knowledge/imported', label: '收藏与导入夹', layer: 'knowledge', description: '外部收藏夹、书签导入与已保存条目', keywords: '收藏 导入 书签 imported' },
  { path: '/knowledge/v1', label: 'V1 知识与复用目录', layer: 'knowledge', description: '已发布原则/模式/剧本、采用与复查决策', keywords: 'v1 知识 采用 复用 playbook' },
  { path: '/knowledge/review', label: '间隔复习', layer: 'knowledge', description: 'SM-2 翻转卡与 0–5 记忆评分', keywords: '复习 sm2 记忆 翻转卡 review' },
  { path: '/tags', label: '标签与实体抽取', layer: 'knowledge', description: '标签类型筛选、前缀搜索、新建与抽取候选', keywords: '标签 抽取 ner tags extract' },
  { path: '/search', label: '统一检索', layer: 'knowledge', description: '跨热点资讯、知识库与 Wiki 的分组检索', keywords: '搜索 检索 wiki 语义 search' },
  { path: '/settings', label: '全局设置', layer: 'settings', description: '画像、知识运行态、信源、AI、任务与数据隐私', keywords: '设置 模型 密钥 gate 画像 许可 settings' },
  { path: '/secnews/observability', label: '系统观测', layer: 'settings', description: '运行指标、告警阈值、通道测试与审计日志', keywords: '观测 指标 阈值 告警 observability', gate: 'secnews' },
  { path: '/maint', label: '维护与数据库诊断', layer: 'settings', description: '数据库健康、脏数据、索引、VACUUM 与危险确认', keywords: '维护 数据库 vacuum 清理 maint' },
  { path: '/__design', label: '设计系统与组件标本', layer: 'settings', description: 'Token、组件全状态、响应式与交互基准实验室', keywords: '设计 token 组件 色板 字体 design system' },
]
