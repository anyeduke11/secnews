import { Suspense, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Badge, StatusBadge } from '../components/ui/Status'
import { Button, IconButton, RouterButton } from '../components/ui/Actions'
import { SearchInput } from '../components/ui/Inputs'
import { SelectField } from '../components/ui/Inputs'
import { DropdownMenu, Modal } from '../components/ui/Overlays'
import { DegradedBanner } from '../components/ui/Feedback'
import { EmptyState, PageSkeleton } from '../components/ui/Feedback'
import { Icon } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { SCENARIO_OPTIONS } from '../services/contracts'
import {
  MODULE_DIRECTORY, PRIMARY_MENUS, SUBNAV_DEFS, activeSubnavTo, menuOf, type ModuleDirectoryItem, type PrimaryLayer,
} from '../app/navigation'
import { useDemoContext } from '../app/useDemoContext'
import { APP_BRAND, DESIGN_SYSTEM_NAME, appPageTitle } from '../app/brand'

const STATIC_LABELS: Record<string, string> = {
  '/': '资讯雷达',
  '/work': '今日工作台',
  '/action': '行动队列',
  '/action/overview': '执行总览',
  '/action/console': '执行指挥台',
  '/knowledge/graph': '实体关系图谱',
  '/history': '采集历史',
  '/settings': '全局设置',
  '/report': '研判报告',
  '/maint': '维护诊断',
  '/knowledge': '知识总览',
  '/knowledge/imported': '收藏与导入夹',
  '/knowledge/v1': 'V1 知识目录',
  '/knowledge/pipeline': '知识加工流水线',
  '/knowledge/library': '编目室',
  '/knowledge/review': '间隔复习',
  '/quality': '质量校对室',
  '/action/events': '通稿审核',
  '/secnews/pipeline': '采集管道',
  '/secnews/analytics': '安全态势分析',
  '/secnews/observability': '系统观测',
  '/tags': '标签体系',
  '/search': '统一检索',
  '/__design': '设计系统标本',
}

function currentPageLabel(pathname: string): string {
  if (STATIC_LABELS[pathname]) return STATIC_LABELS[pathname]
  if (pathname.startsWith('/cases/')) return '案件详情'
  if (pathname.startsWith('/knowledge/deep-read/')) return '知识深读'
  if (pathname.startsWith('/deep/')) return '跨实体深读'
  return '未找到页面'
}

function ModuleDirectoryModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [query, setQuery] = useState('')
  const deferredQuery = useDeferredValue(query).trim().toLowerCase()
  const { featureGates } = useDemoContext()
  useEffect(() => {
    if (!open) setQuery('')
  }, [open])
  const filtered = useMemo(() => MODULE_DIRECTORY.filter((item) => {
    if (!deferredQuery) return true
    return `${item.label} ${item.path} ${item.description} ${item.keywords}`.toLowerCase().includes(deferredQuery)
  }), [deferredQuery])
  const groups: Array<{ layer: PrimaryLayer; label: string }> = [
    { layer: 'data', label: '资讯雷达' },
    { layer: 'work', label: '工作台与行动' },
    { layer: 'knowledge', label: '知识库' },
    { layer: 'settings', label: '设置与诊断' },
  ]
  return (
    <Modal open={open} onClose={onClose} title="全量功能模块目录" description="一级导航保持四项不变；所有业务子页与仅 URL 可达页面均可从这里一键直达。" size="lg">
      <div className="stack">
        <div className="split">
          <SearchInput value={query} onChange={(e) => setQuery(e.target.value)} onClear={() => setQuery('')} placeholder="按模块名称、路径或能力关键词搜索…" ariaLabel="搜索功能模块" containerClassName="module-search" />
          <Badge tone="accent">{filtered.length} / {MODULE_DIRECTORY.length} 个入口</Badge>
        </div>
        {filtered.length === 0 ? (
          <EmptyState compact icon="search" title="没有匹配的模块" description="换一个关键词，或清空搜索查看完整模块目录。" action={<Button size="sm" variant="outline" onClick={() => setQuery('')}>清空关键词</Button>} />
        ) : groups.map((group) => {
          const items = filtered.filter((item) => item.layer === group.layer)
          if (items.length === 0) return null
          return (
            <section key={group.layer} className="module-group">
              <h3 className="module-group__title">{group.label}<span className="mono muted"> {items.length}</span></h3>
              <div className="module-directory-grid">
                {items.map((item: ModuleDirectoryItem) => {
                  const gateOff = item.gate ? featureGates[item.gate] === false : false
                  return (
                    <Link key={item.path} to={item.path} className="module-directory-card" onClick={onClose}>
                      <div className="module-directory-card__head">
                        <strong>{item.label}</strong>
                        {gateOff ? <Badge tone="warning">开关关闭</Badge> : <Icon name="arrow-up-right" size={15} />}
                      </div>
                      <p>{item.description}</p>
                      <code className="mono">{item.path}</code>
                    </Link>
                  )
                })}
              </div>
            </section>
          )
        })}
      </div>
    </Modal>
  )
}

/** SecNews工作台浅色唯一壳：四一级入口 + 面包屑 + 二级条 + 心跳卡；无主题切换器。 */
export function DemoShell() {
  const location = useLocation()
  const navigate = useNavigate()
  const { toast } = useToast()
  const { scenario, setScenario, featureGates, resetDemo } = useDemoContext()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [directoryOpen, setDirectoryOpen] = useState(false)
  const menuButtonRef = useRef<HTMLDivElement>(null)

  const activeLayer = menuOf(location.pathname)
  const subnavItems = useMemo(() => {
    if (!activeLayer) return []
    return SUBNAV_DEFS[activeLayer].filter((item) => !item.gate || featureGates[item.gate] !== false)
  }, [activeLayer, featureGates])
  const activeSub = activeSubnavTo(location.pathname, subnavItems)
  const pageLabel = currentPageLabel(location.pathname)
  const layerLabel = PRIMARY_MENUS.find((m) => m.layer === activeLayer)?.label

  useEffect(() => {
    setSidebarOpen(false)
    window.scrollTo({ top: 0, behavior: 'auto' })
    document.title = appPageTitle(pageLabel)
  }, [location.pathname, pageLabel])

  useEffect(() => {
    if (!sidebarOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSidebarOpen(false)
        menuButtonRef.current?.querySelector('button')?.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [sidebarOpen])

  const workspaceMenus = PRIMARY_MENUS.filter((m) => m.group === 'workspace')
  const systemMenus = PRIMARY_MENUS.filter((m) => m.group === 'system')

  const renderMenuItem = (item: (typeof PRIMARY_MENUS)[number]) => {
    const active = activeLayer === item.layer
    return (
      <Link
        key={item.layer}
        to={item.to}
        aria-current={active ? 'page' : undefined}
        className={`primary-nav__item ${active ? 'is-active' : ''}`}
        title={item.sub}
      >
        <span className="primary-nav__icon"><Icon name={item.icon} size={19} /></span>
        <span className="primary-nav__text"><strong>{item.label}</strong><small>{item.sub}</small></span>
        {active ? <span className="primary-nav__marker" aria-hidden="true" /> : null}
      </Link>
    )
  }

  return (
    <div className="demo-shell">
      <a className="skip-link" href="#main-content">跳到主要内容</a>
      <div className="sr-only" aria-live="polite">当前页面：{pageLabel}</div>

      {sidebarOpen ? <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} aria-hidden="true" /> : null}

      <aside id="primary-sidebar" className={`sidebar ${sidebarOpen ? 'is-open' : ''}`} aria-label="主导航侧栏">
        <div className="brand-block">
          <Link to="/" className="brand-link" aria-label={`${APP_BRAND}首页`}>
            <span className="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 32 32" width="30" height="30">
                <path d="M16 3.5 27 10v12L16 28.5 5 22V10Z" fill="none" stroke="currentColor" strokeWidth="1.8" />
                <path d="M9.5 17h4l2-5 2.5 8 2-3h2.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
            <span className="brand-copy"><strong>{APP_BRAND}</strong><small>安全情报与研判工作台</small></span>
          </Link>
          <IconButton icon="x" label="关闭导航菜单" className="sidebar-close-btn" onClick={() => setSidebarOpen(false)} />
        </div>

        <div className="sidebar-preview-note">
          <Badge tone="accent" icon="palette">{DESIGN_SYSTEM_NAME}</Badge>
          <span>浅色唯一主题 · 静态预览</span>
        </div>

        <nav className="primary-nav" aria-label="一级菜单（固定四项）">
          <div className="primary-nav__group">
            <p className="nav-group-label">工作空间</p>
            {workspaceMenus.map(renderMenuItem)}
          </div>
          <div className="primary-nav__group">
            <p className="nav-group-label">系统</p>
            {systemMenus.map(renderMenuItem)}
          </div>
        </nav>

        <div className="sidebar-bottom">
          <section className="heartbeat-card" aria-label="系统管道心跳（静态样本）">
            <div className="heartbeat-card__head">
              <span className="heartbeat-title"><span className="live-dot" />管道心跳</span>
              <span className="mono heartbeat-time">16:30</span>
            </div>
            <div className="heartbeat-rows">
              <div className="heartbeat-row"><span>管道状态</span><StatusBadge status="healthy" label="运行正常" /></div>
              <div className="heartbeat-row"><span>源在线</span><strong className="mono">8/10</strong></div>
              <div className="heartbeat-row"><span>今日收录</span><strong className="mono">214</strong></div>
              <div className="heartbeat-row"><span>管线漏斗</span><strong className="mono">73.3%</strong></div>
              <div className="heartbeat-row"><span>队列</span><strong className="mono">17</strong></div>
            </div>
            <div className="heartbeat-foot"><span>知识转化 3.9%</span><span className="mono">SSE · mock</span></div>
          </section>
          <RouterButton to="/__design" variant="soft" size="sm" leadingIcon="palette" className="btn--block" aria-current={location.pathname === '/__design' ? 'page' : undefined}>设计系统与组件标本</RouterButton>
        </div>
      </aside>

      <div className="shell-main">
        <header className="topbar">
          <div className="topbar__left">
            <div ref={menuButtonRef} className="mobile-menu-wrap">
              <IconButton icon="menu" label={sidebarOpen ? '关闭主导航' : '打开主导航'} aria-expanded={sidebarOpen} aria-controls="primary-sidebar" variant="outline" onClick={() => setSidebarOpen((v) => !v)} />
            </div>
            <nav className="topbar-breadcrumb" aria-label="当前位置">
              <Link to="/">{APP_BRAND}</Link>
              {layerLabel && location.pathname !== '/' ? <><Icon name="chevron-right" size={12} /><Link to={PRIMARY_MENUS.find((m) => m.layer === activeLayer)?.to ?? '/'}>{layerLabel}</Link></> : null}
              <Icon name="chevron-right" size={12} />
              <strong aria-current="page">{pageLabel}</strong>
            </nav>
          </div>

          <div className="topbar__right">
            <div className="mock-status-pill" role="status" aria-label="设计演示，示例数据，未连接后端">
              <span className="mock-status-pill__dot" aria-hidden="true" />
              <span className="mock-status-pill__full">设计演示 · 示例数据 · 未连接后端</span>
              <span className="mock-status-pill__short">示例数据 · 未连接</span>
            </div>
            <div className="scenario-control">
              <SelectField
                aria-label="切换演示状态场景"
                value={scenario}
                onChange={(event) => setScenario(event.target.value as (typeof SCENARIO_OPTIONS)[number]['value'])}
                options={SCENARIO_OPTIONS.map((item) => ({ value: item.value, label: item.label }))}
              />
            </div>
            <Button variant="outline" size="sm" leadingIcon="grid" className="directory-trigger" onClick={() => setDirectoryOpen(true)}>模块目录</Button>
            <DropdownMenu
              label="演示会话菜单"
              buttonIcon="more"
              items={[
                { label: '重置全部演示状态', icon: 'refresh', onSelect: () => { resetDemo(); toast({ title: '已重置演示会话', description: '所有内存内状态与门禁开关已恢复初始样本。', tone: 'success' }) } },
                { label: '打开设计系统标本', icon: 'palette', onSelect: () => navigate('/__design') },
                { label: '查看路由覆盖矩阵', icon: 'layers', onSelect: () => navigate('/__design?tab=routes') },
              ]}
            />
          </div>
        </header>

        {scenario === 'degraded' ? (
          <div className="degraded-slot">
            <DegradedBanner
              reason="叙事模型主通道超时率升高（演示降级注入）"
              impact="已自动回退抽取式摘要；全文阅读、规则门禁与人工审批不受影响"
              action="恢复正常样本"
              onAction={() => setScenario('normal')}
            />
          </div>
        ) : null}

        {activeLayer && subnavItems.length > 0 ? (
          <div className="subnav-bar">
            <nav className="subnav-links" aria-label={`${layerLabel ?? ''}二级导航`}>
              {subnavItems.map((item) => {
                const current = activeSub === item.to
                return (
                  <Link key={item.to} to={item.to} title={item.hint} className={`subnav-link ${current ? 'is-current' : ''}`} aria-current={current ? 'page' : undefined}>
                    <span>{item.label}</span>
                  </Link>
                )
              })}
            </nav>
            <button type="button" className="subnav-all-link" onClick={() => setDirectoryOpen(true)}>
              <Icon name="columns" size={14} /><span>全部模块</span>
            </button>
          </div>
        ) : null}

        <main id="main-content" className="content-canvas" tabIndex={-1}>
          <Suspense fallback={<PageSkeleton />}><Outlet /></Suspense>
        </main>

        <footer className="content-footer">
          <span>{`${APP_BRAND}设计演示 · 浅色唯一主题 · 所有写操作仅驻当前内存`}</span>
          <div className="cluster cluster--tight">
            <Link to="/__design">组件与 Token</Link>
            <Link to="/__design?tab=routes">后端接口映射</Link>
          </div>
        </footer>
      </div>

      <ModuleDirectoryModal open={directoryOpen} onClose={() => setDirectoryOpen(false)} />
    </div>
  )
}
