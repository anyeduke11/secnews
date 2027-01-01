import { Component, lazy, type ComponentType, type ErrorInfo, type ReactNode } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import '../design-system/tokens.css'
import '../design-system/base.css'
import '../design-system/components.css'
import '../design-system/charts.css'
import '../design-system/layout.css'
import '../design-system/pages.css'

import { ToastProvider } from '../components/ui/Toast'
import { DataSourceProvider } from '../services/DataSourceContext'
import { DemoProvider } from './DemoContext'
import { DemoShell } from '../layouts/DemoShell'
import { PAGE_ROUTE_PATHS, REDIRECT_SPECS, type PageRoutePath, type RedirectSpec } from './routeManifest'
import { CategoryRedirect, DeepReadRedirect, LegacyKnowledgeRedirect, QueryRedirect } from './routeUtils'

const RadarHomePage = lazy(() => import('../pages/RadarPages').then((m) => ({ default: m.RadarHomePage })))
const HistoryPage = lazy(() => import('../pages/RadarPages').then((m) => ({ default: m.HistoryPage })))
const QualityPage = lazy(() => import('../pages/RadarPages').then((m) => ({ default: m.QualityPage })))
const SecNewsPipelinePage = lazy(() => import('../pages/RadarPages').then((m) => ({ default: m.SecNewsPipelinePage })))
const SecNewsAnalyticsPage = lazy(() => import('../pages/RadarPages').then((m) => ({ default: m.SecNewsAnalyticsPage })))
const WorkbenchPage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.WorkbenchPage })))
const ActionQueuePage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.ActionQueuePage })))
const ActionOverviewPage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.ActionOverviewPage })))
const ActionConsolePage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.ActionConsolePage })))
const CaseDetailPage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.CaseDetailPage })))
const ReportPage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.ReportPage })))
const EventsReviewPage = lazy(() => import('../pages/WorkPages').then((m) => ({ default: m.EventsReviewPage })))
const KnowledgeHomePage = lazy(() => import('../pages/KnowledgePages').then((m) => ({ default: m.KnowledgeHomePage })))
const KnowledgeGraphPage = lazy(() => import('../pages/KnowledgePages').then((m) => ({ default: m.KnowledgeGraphPage })))
const KnowledgeImportedPage = lazy(() => import('../pages/KnowledgePages').then((m) => ({ default: m.KnowledgeImportedPage })))
const KnowledgeV1Page = lazy(() => import('../pages/KnowledgePages').then((m) => ({ default: m.KnowledgeV1Page })))
const KnowledgeLibraryPage = lazy(() => import('../pages/KnowledgePages').then((m) => ({ default: m.KnowledgeLibraryPage })))
const KnowledgeDeepReadPage = lazy(() => import('../pages/KnowledgeReadingPages').then((m) => ({ default: m.KnowledgeDeepReadPage })))
const KnowledgePipelinePage = lazy(() => import('../pages/KnowledgeReadingPages').then((m) => ({ default: m.KnowledgePipelinePage })))
const KnowledgeReviewPage = lazy(() => import('../pages/KnowledgeReadingPages').then((m) => ({ default: m.KnowledgeReviewPage })))
const CrossDeepReadPage = lazy(() => import('../pages/KnowledgeReadingPages').then((m) => ({ default: m.CrossDeepReadPage })))
const TagsPage = lazy(() => import('../pages/KnowledgeTaxonomyPages').then((m) => ({ default: m.TagsPage })))
const UnifiedSearchPage = lazy(() => import('../pages/KnowledgeTaxonomyPages').then((m) => ({ default: m.UnifiedSearchPage })))
const SettingsPage = lazy(() => import('../pages/SettingsPages').then((m) => ({ default: m.SettingsPage })))
const MaintPage = lazy(() => import('../pages/SettingsPages').then((m) => ({ default: m.MaintPage })))
const ObservabilityPage = lazy(() => import('../pages/SettingsPages').then((m) => ({ default: m.ObservabilityPage })))
const DesignSystemPage = lazy(() => import('../pages/DesignSystemPage').then((m) => ({ default: m.DesignSystemPage })))
import { NotFoundPage } from '../pages/NotFoundPage'

/** 26 个生产业务页面 URL → 演示页面组件的唯一类型安全映射。 */
export const PAGE_COMPONENTS: Record<PageRoutePath, ComponentType> = {
  '/': RadarHomePage,
  '/work': WorkbenchPage,
  '/action': ActionQueuePage,
  '/action/overview': ActionOverviewPage,
  '/action/console': ActionConsolePage,
  '/cases/:caseId': CaseDetailPage,
  '/knowledge/graph': KnowledgeGraphPage,
  '/history': HistoryPage,
  '/settings': SettingsPage,
  '/report': ReportPage,
  '/maint': MaintPage,
  '/knowledge': KnowledgeHomePage,
  '/knowledge/imported': KnowledgeImportedPage,
  '/knowledge/v1': KnowledgeV1Page,
  '/knowledge/deep-read/:id': KnowledgeDeepReadPage,
  '/knowledge/pipeline': KnowledgePipelinePage,
  '/knowledge/library': KnowledgeLibraryPage,
  '/knowledge/review': KnowledgeReviewPage,
  '/deep/:type/:id': CrossDeepReadPage,
  '/quality': QualityPage,
  '/action/events': EventsReviewPage,
  '/secnews/pipeline': SecNewsPipelinePage,
  '/secnews/analytics': SecNewsAnalyticsPage,
  '/secnews/observability': ObservabilityPage,
  '/tags': TagsPage,
  '/search': UnifiedSearchPage,
}

function RedirectBySpec({ spec }: { spec: RedirectSpec }) {
  if (spec.kind === 'category') return <CategoryRedirect />
  if (spec.kind === 'legacyKnowledge') return <LegacyKnowledgeRedirect />
  if (spec.kind === 'reader') return <DeepReadRedirect />
  if (spec.preserveQuery || spec.kind === 'query') return <QueryRedirect to={spec.to ?? '/'} />
  return <Navigate to={spec.to ?? '/'} replace />
}

interface ErrorState {
  message: string | null
}

class DemoErrorBoundary extends Component<{ children: ReactNode }, ErrorState> {
  state: ErrorState = { message: null }

  static getDerivedStateFromError(error: Error): ErrorState {
    return { message: error.message || '未知渲染错误' }
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // 生产接入时可在这里发送客户端异常遥测；演示只显示明确错误面。
  }

  render() {
    if (!this.state.message) return this.props.children
    return (
      <div className="boundary-error-fallback" role="alert">
        <strong>页面渲染出现异常</strong>
        <p>{this.state.message}</p>
        <button type="button" className="btn btn--primary btn--md" onClick={() => { this.setState({ message: null }); window.location.href = '/' }}>返回资讯雷达首页</button>
      </div>
    )
  }
}

export function DemoRoutes() {
  return (
    <Routes>
      <Route element={<DemoShell />}>
        {PAGE_ROUTE_PATHS.map((path) => {
          const Page = PAGE_COMPONENTS[path]
          return <Route key={path} path={path} element={<Page />} />
        })}
        {REDIRECT_SPECS.map((spec) => (
          <Route key={spec.path} path={spec.path} element={<RedirectBySpec spec={spec} />} />
        ))}
        <Route path="/__design" element={<DesignSystemPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

export function DemoApp() {
  return (
    <DemoErrorBoundary>
      <BrowserRouter>
        <ToastProvider>
          <DataSourceProvider>
            <DemoProvider>
              <DemoRoutes />
            </DemoProvider>
          </DataSourceProvider>
        </ToastProvider>
      </BrowserRouter>
    </DemoErrorBoundary>
  )
}

if (typeof document !== 'undefined') {
  const container = document.getElementById('root')
  if (container) {
    const hotData = (import.meta as ImportMeta & { hot?: { data: Record<string, unknown> } }).hot?.data
    const existingRoot = hotData?.demoRoot as Root | undefined
    const root = existingRoot ?? createRoot(container)
    root.render(<DemoApp />)
    if (hotData) hotData.demoRoot = root
  }
}
