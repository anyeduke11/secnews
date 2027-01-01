export const PAGE_ROUTE_PATHS = [
  '/',
  '/work',
  '/action',
  '/action/overview',
  '/action/console',
  '/cases/:caseId',
  '/knowledge/graph',
  '/history',
  '/settings',
  '/report',
  '/maint',
  '/knowledge',
  '/knowledge/imported',
  '/knowledge/v1',
  '/knowledge/deep-read/:id',
  '/knowledge/pipeline',
  '/knowledge/library',
  '/knowledge/review',
  '/deep/:type/:id',
  '/quality',
  '/action/events',
  '/secnews/pipeline',
  '/secnews/analytics',
  '/secnews/observability',
  '/tags',
  '/search',
] as const

export type PageRoutePath = (typeof PAGE_ROUTE_PATHS)[number]

export interface RedirectSpec {
  path: string
  to?: string
  preserveQuery?: boolean
  kind?: 'query' | 'static' | 'category' | 'legacyKnowledge' | 'reader'
}

/** 23 个具名重定向与生产 src/routes/index.tsx 逐条对齐。 */
export const REDIRECT_SPECS: RedirectSpec[] = [
  { path: '/sentinel/settings', to: '/settings?cat=general', kind: 'static' },
  { path: '/judge', to: '/', preserveQuery: true, kind: 'query' },
  { path: '/cases', to: '/action', preserveQuery: true, kind: 'query' },
  { path: '/judge/graph', to: '/knowledge/graph', kind: 'static' },
  { path: '/garden', to: '/action', preserveQuery: true, kind: 'query' },
  { path: '/workbench', to: '/', preserveQuery: true, kind: 'query' },
  { path: '/intel', to: '/', preserveQuery: true, kind: 'query' },
  { path: '/category/:cat', kind: 'category' },
  { path: '/todos', to: '/action', preserveQuery: true, kind: 'query' },
  { path: '/knowledge/:legacyStep', kind: 'legacyKnowledge' },
  { path: '/knowledge/canvas', to: '/knowledge/graph', preserveQuery: true, kind: 'query' },
  { path: '/knowledge/heatmap', to: '/knowledge', kind: 'static' },
  { path: '/knowledge/khub', to: '/knowledge', kind: 'static' },
  { path: '/reviews', to: '/knowledge/review', preserveQuery: true, kind: 'query' },
  { path: '/reader/:id', kind: 'reader' },
  { path: '/quality/rejection', to: '/settings?cat=ops', kind: 'static' },
  { path: '/secnews', to: '/', kind: 'static' },
  { path: '/secnews/feed', to: '/', kind: 'static' },
  { path: '/secnews/knowledge', to: '/knowledge', preserveQuery: true, kind: 'query' },
  { path: '/secnews/analyze', to: '/action', preserveQuery: true, kind: 'query' },
  { path: '/secnews/image', to: '/settings?cat=models', kind: 'static' },
  { path: '/secnews/settings', to: '/settings?cat=collection', kind: 'static' },
  { path: '/extract', to: '/tags', preserveQuery: true, kind: 'query' },
]


export const PAGE_ROUTE_META: Record<PageRoutePath, { label: string; productionComponent: string; apiPrefixes: string[] }> = {
  '/': { label: '资讯雷达首页', productionComponent: 'SentinelHomePage', apiPrefixes: ['/api/hotspots', '/api/digests', '/api/intel', '/api/sources/health', '/api/metrics/today_intake'] },
  '/work': { label: '今日工作台', productionComponent: 'WorkbenchPage', apiPrefixes: ['/api/v1/workflow/briefs', '/api/v1/workbench/kpi', '/api/v1/advice', '/api/v1/workflow/slas', '/api/v1/advice/{id}/flow'] },
  '/action': { label: '今日行动队列', productionComponent: 'ActionQueueView', apiPrefixes: ['/api/v1/cases', '/api/v1/advice', '/api/proposals', '/api/v1/actions'] },
  '/action/overview': { label: '行动执行总览', productionComponent: 'ActionOverviewView', apiPrefixes: ['/api/v1/workflow/funnel', '/api/v1/workflow/backlog', '/api/v1/workflow/projection', '/api/v1/run-receipts'] },
  '/action/console': { label: '行动执行指挥台', productionComponent: 'ActionConsoleView', apiPrefixes: ['/api/v1/actions', '/api/v1/runs', '/api/v1/artifacts', '/api/v1/run-receipts'] },
  '/cases/:caseId': { label: '案件研判详情', productionComponent: 'CaseDetailPage', apiPrefixes: ['/api/v1/cases/{id}/aggregate', '/api/v1/judgments', '/api/v1/actions', '/api/v1/runs', '/api/v1/artifacts'] },
  '/knowledge/graph': { label: '实体关系图谱', productionComponent: 'SentinelGraphPage', apiPrefixes: ['/api/knowledge/graph', '/api/security/graph', '/api/knowledge/concepts'] },
  '/history': { label: '采集与浏览历史', productionComponent: 'HistoryPage', apiPrefixes: ['/api/history/batches', '/api/favorites'] },
  '/settings': { label: '全局设置（九分区）', productionComponent: 'SettingsPage', apiPrefixes: ['/api/settings', '/api/llm/pool', '/api/org-profiles', '/api/agent-engine/status', '/api/license', '/api/sources', '/api/ops/runs'] },
  '/report': { label: '研判报告中心', productionComponent: 'ReportPage', apiPrefixes: ['/api/reports/daily/overview', '/api/reports/weekly/overview', '/api/reports/monthly/overview'] },
  '/maint': { label: '维护与数据库诊断', productionComponent: 'MaintPage', apiPrefixes: ['/api/maintenance', '/api/health'] },
  '/knowledge': { label: '知识库总览', productionComponent: 'KnowledgeHomePage', apiPrefixes: ['/api/knowledge/hub-stats', '/api/reviews/due', '/api/v1/knowledge', '/api/knowledge/concepts'] },
  '/knowledge/imported': { label: '收藏与导入夹', productionComponent: 'KnowledgeFavoritesView', apiPrefixes: ['/api/knowledge/imported', '/api/favorites'] },
  '/knowledge/v1': { label: 'V1 知识与复用目录', productionComponent: 'KnowledgeV1Page', apiPrefixes: ['/api/v1/knowledge', '/api/v1/knowledge/reuse-receipts'] },
  '/knowledge/deep-read/:id': { label: '知识双栏深读', productionComponent: 'DeepReadMode', apiPrefixes: ['/api/knowledge/items/{id}', '/api/knowledge/chunks', '/api/deep-read'] },
  '/knowledge/pipeline': { label: '知识加工流水线', productionComponent: 'KnowledgePipeline', apiPrefixes: ['/api/knowledge/tasks', '/api/cubox', '/api/knowledge/health', '/api/content'] },
  '/knowledge/library': { label: '资料编目室', productionComponent: 'KnowledgeLibraryPage', apiPrefixes: ['/api/knowledge/items', '/api/knowledge/topics'] },
  '/knowledge/review': { label: 'SM-2 间隔复习', productionComponent: 'ReviewMode', apiPrefixes: ['/api/reviews/due', '/api/reviews/{id}/grade', '/api/reviews/forecast'] },
  '/deep/:type/:id': { label: '跨实体 AI 判读深读', productionComponent: 'DeepReadPage', apiPrefixes: ['/api/deep-read/{type}/{id}', '/api/deep-read/recent'] },
  '/quality': { label: '质量校对室', productionComponent: 'QualityDashboardPage', apiPrefixes: ['/api/quality/summary', '/api/info-filter/rules', '/api/quality/rejection-log'] },
  '/action/events': { label: '通稿与事件审核', productionComponent: 'EventsReviewPage', apiPrefixes: ['/api/event-technique/event-types', '/api/event-technique/candidates', '/api/event-technique/{id}/batch-approve'] },
  '/secnews/pipeline': { label: '采集与 KL 管道', productionComponent: 'SecNewsPipeline', apiPrefixes: ['/api/kl/pipeline/stats', '/api/kl/quarantine/list', '/api/kl/liveness/sweep', '/api/secnews/pipeline'] },
  '/secnews/analytics': { label: '安全态势分析', productionComponent: 'SecNewsAnalytics', apiPrefixes: ['/api/cve/heatmap', '/api/cve/attack-mapping', '/api/compliance/matrix'] },
  '/secnews/observability': { label: '系统观测', productionComponent: 'SecNewsObservability', apiPrefixes: ['/api/observability/thresholds', '/api/observability/channels', '/api/observability/audit', '/api/alerts/v2'] },
  '/tags': { label: '标签与实体抽取', productionComponent: 'TagsPage', apiPrefixes: ['/api/tags', '/api/extract'] },
  '/search': { label: '统一检索', productionComponent: 'UnifiedSearchPage', apiPrefixes: ['/api/search', '/api/knowledge/federation'] },
}

export const DEMO_WILDCARD_BEHAVIOR = 'designed-404' as const
