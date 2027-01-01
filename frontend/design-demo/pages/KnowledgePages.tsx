import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Badge, Progress, StatusBadge, Tag } from '../components/ui/Status'
import { Button, RouterButton } from '../components/ui/Actions'
import { Checkbox, FilterChip, SearchInput, SegmentedControl, SelectField, Tabs, TextAreaField, TextField } from '../components/ui/Inputs'
import { Card, DataTable, KeyValueList, MetricCard, PageHeader, Pagination, type Column } from '../components/ui/DataDisplay'
import { Alert, EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Drawer, Modal } from '../components/ui/Overlays'
import { Icon } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { EntityGraph, RadialScore } from '../components/charts/Charts'
import { IntelCard, KnowledgeCard, MarkdownBody, PermissionHint } from '../components/patterns/WorkbenchPatterns'
import { ScenarioBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import { useDataSource } from '../services/useDataSource'
import type { KnowledgeEntry, KnowledgeItem } from '../services/contracts'
import type { GraphNode } from '../components/charts/Charts'
import { formatDateTime } from '../lib/format'

type V1KindFilter = 'all' | string

function KnowledgeHomeContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const viewParam = searchParams.get('view')
  const view: 'graph' | 'taxonomy' | 'wiki' | 'cards' = viewParam === 'taxonomy' || viewParam === 'wiki' || viewParam === 'cards' ? viewParam : 'graph'
  const setView = (next: string) => {
    const p = new URLSearchParams(searchParams)
    p.set('view', next)
    setSearchParams(p)
  }
  const query = useAsyncData(() => Promise.all([
    source.listKnowledgeItems(), source.listV1Knowledge(), source.listReviewCards(), source.getGraphSnapshot(),
  ]), [source, resetVersion])
  const [k3Mode, setK3Mode] = useState<'null' | 'zero' | 'active'>('active')
  const [wikiSearch, setWikiSearch] = useState('')
  const [taxonomyDomain, setTaxonomyDomain] = useState<string>('all')
  const [selectedV1, setSelectedV1] = useState<KnowledgeEntry | null>(null)

  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '知识总览数据缺失'} onRetry={query.reload} />
  const [itemsRes, v1Res, reviews, graph] = query.data
  const domains = Array.from(new Set(itemsRes.items.map((i) => i.domain ?? '未分类')))
  const filteredTaxonomy = itemsRes.items.filter((i) => taxonomyDomain === 'all' || (i.domain ?? '未分类') === taxonomyDomain)
  const filteredWiki = v1Res.items.filter((item) => !wikiSearch || `${item.title} ${item.body} ${item.kind}`.toLowerCase().includes(wikiSearch.toLowerCase()))

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 组织记忆" title="让每一次研判，成为下一次研判的起点" description="知识不是孤立笔记，而是带证据来源、前置条件、修订版本与复用回执的领域对象。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }]} actions={<><RouterButton to="/knowledge/imported" variant="outline" leadingIcon="bookmark">收藏与导入</RouterButton><RouterButton to="/knowledge/pipeline?step=import" variant="primary" leadingIcon="plus">导入与加工</RouterButton></>} />

      <div className="grid grid--3 kpi-six-grid">
        <MetricCard label="知识条目" value={itemsRes.total + 327} icon="book" note="KnowledgeItem 聚合口径" />
        <MetricCard label="概念节点" value="486" icon="network" note="concept · 含 entity_type 分类" />
        <MetricCard label="V1 已发布知识" value={v1Res.items.filter((k) => k.status === 'published').length + 71} icon="file-check" tone="accent" note="published 计数（样本）" />
        <MetricCard label="今日到期复习" value={reviews.length} icon="clock" tone="warning" note="SM-2 due 队列" />
        <MetricCard label="本月新增修订" value="34" icon="history" note="v1_knowledge_revisions 样本" />
        <MetricCard label="图谱关系边" value="1,284" icon="link" note="type=related 加权共现" />
      </div>

      <Alert tone="warning" title={`今日有 ${reviews.length} 张到期复习卡`} action={<RouterButton to="/knowledge/review" size="sm" variant="outline">立即复习 →</RouterButton>}>
        到期复习只提示队列规模，不在后台自动改写记忆掌握度。评分 0–5 后按 SM-2 间隔更新。
      </Alert>

      <Card flush title={<span>知识四视图</span>} subtitle="URL 参数 ?view= 同步 · 四视图分别对应图谱、分类体系、Wiki 与卡片" actions={<Badge tone="accent">{view}</Badge>}>
        <div className="p-md-bottom">
          <Tabs ariaLabel="知识展示视图" value={view} onChange={setView} items={[
            { value: 'graph', label: '知识图谱', icon: 'network' },
            { value: 'taxonomy', label: '知识体系', icon: 'layers' },
            { value: 'wiki', label: 'LLM-Wiki', icon: 'file' },
            { value: 'cards', label: '知识卡片', icon: 'columns' },
          ]} />
        </div>
        <div className="p-md">
          {view === 'graph' ? <EntityGraph nodes={graph.nodes.slice(0, 11)} edges={graph.edges} compact /> : null}
          {view === 'taxonomy' ? (
            <div className="grid grid--4-8">
              <div className="stack stack--sm">
                <FilterChip active={taxonomyDomain === 'all'} onClick={() => setTaxonomyDomain('all')} count={itemsRes.items.length}>全部领域</FilterChip>
                {domains.map((d) => <FilterChip key={d} active={taxonomyDomain === d} onClick={() => setTaxonomyDomain(d)} count={itemsRes.items.filter((i) => (i.domain ?? '未分类') === d).length}>{d}</FilterChip>)}
              </div>
              <div className="grid grid--2">{filteredTaxonomy.map((item) => <KnowledgeCard key={item.id} item={item} />)}</div>
            </div>
          ) : null}
          {view === 'wiki' ? (
            <div className="stack">
              <SearchInput value={wikiSearch} onChange={(e) => setWikiSearch(e.target.value)} onClear={() => setWikiSearch('')} placeholder="检索 Wiki 标题、正文与 kind…" containerClassName="wiki-search" />
              <div className="grid grid--2">
                {filteredWiki.map((item) => (
                  <button key={item.id} type="button" className="wiki-preview-card" onClick={() => setSelectedV1(item)}>
                    <div className="split"><Badge tone="accent">{item.kind}</Badge><span className="mono muted text-xs">r{item.revision}</span></div>
                    <strong>{item.title}</strong>
                    <p className="muted text-xs clamp-2">{item.body.replace(/[#*`]/g, '').slice(0, 100)}…</p>
                  </button>
                ))}
              </div>
            </div>
          ) : null}
          {view === 'cards' ? <div className="grid grid--3">{itemsRes.items.slice(0, 6).map((item) => <KnowledgeCard key={item.id} item={item} />)}</div> : null}
        </div>
      </Card>

      <div className="grid grid--7-5">
        <Card title="K3 学习回路（采用回流三态口径）" subtitle="显式区分 null（未评估）、0（已统计但零采用）与 >0，避免把缺样本画成零分" actions={
          <SegmentedControl ariaLabel="K3 样本口径" size="sm" value={k3Mode} onChange={setK3Mode} options={[{ value: 'active', label: '>0 有采用' }, { value: 'zero', label: '0 零采用' }, { value: 'null', label: 'null 未评估' }]} />
        }>
          {k3Mode === 'null' ? (
            <Alert tone="neutral" title="K3 = null · 未采集到足够窗口数据"><p>当前样本展示「未评估」而非 0。真实实现对应 adoption 事件源尚未就绪或窗口内无分母样本，应显示说明而非 0% 失败。</p></Alert>
          ) : k3Mode === 'zero' ? (
            <div className="k3-state-box k3-state-box--warning"><strong className="mono k3-big">0</strong><div><h3>统计窗口内已采集，但采用次数为 0</h3><p className="muted text-xs">建议检查召回分数阈值、前置条件匹配率与人工确认摩擦；K3 不把 derived_from 自动记作 reuse。</p></div></div>
          ) : (
            <div className="stack">
              <div className="k3-active-summary">
                <RadialScore value={67} label="成功反馈占比" />
                <div className="stack stack--sm"><div className="cluster"><Badge tone="success">K3 = 6</Badge><Badge tone="neutral">近 30 天决策 9 次</Badge></div><p className="text-xs secondary">近 30 天明确采用 6 次（adopted），跳过 2 次，拒绝 1 次；自动 derived_from 不计 reuse。</p><Progress label="决策覆盖率" value={66.7} size="sm" /></div>
              </div>
              <DataTable caption="近期知识采用决策样本" rowKey="id" rows={[
                { id: 'ad-901', knowledge: '边界设备未授权 RCE 应急处置手册', decision: 'adopted', outcome: 'success', when: '2026-12-30 17:20' },
                { id: 'ad-902', knowledge: '证据哈希校验与反证登记清单', decision: 'adopted', outcome: 'success', when: '2026-12-31 14:40' },
                { id: 'ad-903', knowledge: '设备码钓鱼跨源令牌关联检测', decision: 'skipped', outcome: 'unknown', when: '2026-12-29 11:05' },
              ]} columns={[
                { key: 'knowledge', header: '知识条目', render: (r) => r.knowledge },
                { key: 'decision', header: '决策', render: (r) => <Badge tone={r.decision === 'adopted' ? 'accent' : 'neutral'}>{r.decision}</Badge> },
                { key: 'outcome', header: '结果反馈', render: (r) => <span className="mono text-xs">{r.outcome}</span> },
                { key: 'when', header: '时间', render: (r) => <span className="mono text-2xs">{r.when}</span> },
              ]} />
            </div>
          )}
        </Card>

        <Card title="工作区快捷入口" subtitle="KnowledgeTabs 四域 + 两条高频动作">
          <div className="stack stack--sm">
            {[
              { label: '信息导入', desc: 'Cubox / 书签 / URL / Obsidian', step: 'import', icon: 'download' as const },
              { label: '处理数据', desc: '概念、SecurityGraph 与合规矩阵', step: 'process', icon: 'network' as const },
              { label: '知识编译', desc: '编译任务、SOUL 画像与健康度', step: 'compile', icon: 'cpu' as const },
              { label: '知识复利', desc: '学习路径、掌握度与创作日历', step: 'compound', icon: 'spark' as const },
            ].map((entry) => (
              <Link key={entry.step} to={`/knowledge/pipeline?step=${entry.step}`} className="workspace-link-card">
                <span className="workspace-link-card__icon"><Icon name={entry.icon} size={18} /></span>
                <span className="workspace-link-card__copy"><strong>{entry.label}</strong><small>{entry.desc}</small></span>
                <Icon name="chevron-right" size={15} />
              </Link>
            ))}
            <div className="cluster mt-xs"><RouterButton to="/knowledge/library" size="sm" variant="outline" leadingIcon="book">编目挑选</RouterButton><RouterButton to="/knowledge/review" size="sm" variant="soft" leadingIcon="clock">到期复习</RouterButton></div>
          </div>
        </Card>
      </div>

      <Drawer open={Boolean(selectedV1)} onClose={() => setSelectedV1(null)} title={selectedV1?.title ?? 'Wiki 条目'} description={selectedV1 ? `${selectedV1.kind} · revision ${selectedV1.revision} · ${selectedV1.wiki_path ?? '未投影 wiki 路径'}` : undefined} size="md" footer={<RouterButton to="/knowledge/v1" variant="primary">打开 V1 知识目录</RouterButton>}>
        {selectedV1 ? <div className="stack"><MarkdownBody text={selectedV1.body} /><PermissionHint allowed={selectedV1.allowed_actions} /></div> : null}
      </Drawer>
    </div>
  )
}

export function KnowledgeHomePage() {
  return <ScenarioBoundary layout="cards" emptyTitle="知识库当前没有样本条目"><KnowledgeHomeContent /></ScenarioBoundary>
}

function KnowledgeGraphContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getGraphSnapshot(), [source, resetVersion])
  const [enabledTypes, setEnabledTypes] = useState<string[]>([])
  const [selectedId, setSelectedId] = useState<string | null>('n-cve1')
  const [nodeQuery, setNodeQuery] = useState('')

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '图谱数据缺失'} onRetry={query.reload} />
  const types = Array.from(new Set(query.data.nodes.map((n) => n.type)))
  const keyword = nodeQuery.trim().toLowerCase()
  const filteredNodes = query.data.nodes.filter((n) => (enabledTypes.length === 0 || enabledTypes.includes(n.type)) && (!keyword || n.label.toLowerCase().includes(keyword)))
  const ids = new Set(filteredNodes.map((n) => n.id))
  const filteredEdges = query.data.edges.filter((e) => ids.has(e.source) && ids.has(e.target))
  const todayUpdated = query.data.nodes.filter((n) => (n.updated_at ?? '').includes('2026-12-31'))

  const typeLabels: Record<string, string> = { cve: '漏洞 CVE', technique: '技战术', product: '产品', concept: '概念', knowledge: '知识', case: '案件' }

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 图谱" title="实体关系图谱" description="支持画布缩放、背景拖拽平移、节点聚焦与完整文字索引。统计「本周更新」严格按节点 updated_at 口径，而非新建时间。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '实体图谱' }]} actions={<RouterButton to="/search" variant="outline" leadingIcon="search">跨源检索</RouterButton>} />
      <div className="grid grid--4">
        <MetricCard label="当前画布节点" value={filteredNodes.length} icon="network" note={`全图 ${query.data.nodes.length} 个节点`} />
        <MetricCard label="当前关系边" value={filteredEdges.length} icon="link" note={`全图 ${query.data.edges.length} 条边`} />
        <MetricCard label="今日 updated_at 更新" value={todayUpdated.length} icon="refresh" tone="accent" note="按更新时间口径（非新建）" />
        <MetricCard label="实体类型数" value={types.length} icon="layers" note={types.join(' / ')} />
      </div>
      <div className="surface-panel graph-filter-panel">
        <SearchInput value={nodeQuery} onChange={(e) => setNodeQuery(e.target.value)} onClear={() => setNodeQuery('')} placeholder="在图谱中筛选节点名称…" containerClassName="graph-node-search" />
        <div className="cluster">
          {types.map((type) => <FilterChip key={type} active={enabledTypes.includes(type)} onClick={() => setEnabledTypes((prev) => prev.includes(type) ? prev.filter((x) => x !== type) : [...prev, type])}>{typeLabels[type] ?? type}</FilterChip>)}
          {enabledTypes.length > 0 ? <Button size="sm" variant="ghost" onClick={() => setEnabledTypes([])}>清空类型筛选</Button> : null}
        </div>
      </div>
      <EntityGraph nodes={filteredNodes} edges={filteredEdges} selectedId={selectedId} onSelectNode={(node: GraphNode) => setSelectedId(node.id)} />

      <Card title="本周更新节点（按 updated_at 口径）" subtitle="与生产图谱页脚注口径一致：updated_at ≠ created_at" flush>
        <div className="p-md grid grid--3">
          {todayUpdated.map((node) => <button key={node.id} type="button" className={`node-stat-card ${selectedId === node.id ? 'is-selected' : ''}`} onClick={() => setSelectedId(node.id)}><Badge tone="neutral">{node.type}</Badge><strong>{node.label}</strong><span className="mono muted text-xs">{node.updated_at}</span></button>)}
        </div>
      </Card>
    </div>
  )
}

export function KnowledgeGraphPage() {
  return <ScenarioBoundary layout="detail"><KnowledgeGraphContent /></ScenarioBoundary>
}

function KnowledgeImportedContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listKnowledgeItems(), source.listHotspots({ limit: 20 })]), [source, resetVersion])
  const [removed, setRemoved] = useState<string[]>([])
  const [favorites, setFavorites] = useState<string[]>(['hs-1041', 'hs-1044', 'hs-1052'])
  const [tab, setTab] = useState<'imported' | 'favorites'>('imported')
  const [sourceFilter, setSourceFilter] = useState('all')
  const [search, setSearch] = useState('')

  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '导入夹加载失败'} onRetry={query.reload} />
  const imported = query.data[0].items.filter((item) => !removed.includes(item.id) && (sourceFilter === 'all' || item.source === sourceFilter) && (!search || `${item.title} ${item.tags.join(' ')}`.toLowerCase().includes(search.toLowerCase())))
  const favItems = query.data[1].items.filter((item) => favorites.includes(item.id))

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 收藏与导入" title="收藏与外部导入夹" description="聚合书签收藏、Cubox 同步与外部保存条目；移除操作支持撤销，不直接删除服务端记录。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '收藏与导入夹' }]} actions={<RouterButton to="/knowledge/pipeline?step=import" variant="primary" leadingIcon="download">批量导入书签</RouterButton>} />
      <div className="split">
        <Tabs ariaLabel="收藏夹类型" value={tab} onChange={setTab} items={[{ value: 'imported', label: '知识导入条目', count: query.data[0].total - removed.length }, { value: 'favorites', label: '情报收藏', count: favorites.length }]} />
        {tab === 'imported' ? <div className="cluster"><SearchInput value={search} onChange={(e) => setSearch(e.target.value)} onClear={() => setSearch('')} placeholder="筛选导入条目…" /><SelectField aria-label="导入来源" value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value)} options={[{ value: 'all', label: '全部来源' }, { value: 'cubox', label: 'Cubox' }, { value: 'bookmark', label: '书签导入' }, { value: 'secnews', label: 'SecNews' }, { value: 'secnews_archive', label: '历史归档' }]} /></div> : null}
      </div>
      {tab === 'imported' ? (
        imported.length === 0 ? <div className="surface-panel"><EmptyState icon="bookmark" title="没有匹配的导入条目" description="可调整来源筛选或前往流水线导入新书签。" action={<Button variant="outline" onClick={() => { setSourceFilter('all'); setSearch('') }}>清除筛选</Button>} /></div> : (
          <div className="grid grid--3">{imported.map((item) => (
            <div key={item.id} className="stack stack--sm">
              <KnowledgeCard item={item} />
              <Button size="sm" variant="ghost" onClick={() => {
                const snapshot = [...removed]
                setRemoved((prev) => [...prev, item.id])
                toast({ title: '已从收藏视图移除（会话内）', description: '服务端知识条目本身不会被删除。', tone: 'info', actionLabel: '撤销', durationMs: 5000, onAction: () => setRemoved(snapshot) })
              }}>移出导入夹</Button>
            </div>
          ))}</div>
        )
      ) : favItems.length === 0 ? <div className="surface-panel"><EmptyState icon="bookmark" title="还没有收藏情报" description="去资讯雷达收藏几条情报后再回来。" action={<RouterButton to="/" variant="primary">去资讯雷达</RouterButton>} /></div> : (
        <div className="surface-panel stack">{favItems.map((item) => <IntelCard key={item.id} item={item} bookmarked onBookmark={(id) => setFavorites((prev) => prev.filter((x) => x !== id))} />)}</div>
      )}
    </div>
  )
}

export function KnowledgeImportedPage() {
  return <ScenarioBoundary layout="cards"><KnowledgeImportedContent /></ScenarioBoundary>
}

function KnowledgeV1Content() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams] = useSearchParams()
  const query = useAsyncData(() => source.listV1Knowledge(), [source, resetVersion])
  const [items, setItems] = useState<KnowledgeEntry[]>([])
  const [kind, setKind] = useState<V1KindFilter>('all')
  const [status, setStatus] = useState('all')
  const [search, setSearch] = useState(searchParams.get('q') ?? '')
  const [layout, setLayout] = useState<'table' | 'cards'>('table')
  const [detail, setDetail] = useState<KnowledgeEntry | null>(null)
  const [deprecateOpen, setDeprecateOpen] = useState(false)
  const [deprecateReason, setDeprecateReason] = useState('')
  const [adoptOpen, setAdoptOpen] = useState(false)
  const [checks, setChecks] = useState([false, false, false])

  useEffect(() => { if (query.data) setItems(query.data.items) }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? 'V1 知识目录加载失败'} onRetry={query.reload} />

  const filtered = items.filter((item) => (kind === 'all' || item.kind === kind) && (status === 'all' || item.status === status) && (!search || `${item.title} ${item.body}`.toLowerCase().includes(search.toLowerCase())))
  const kinds = Array.from(new Set(items.map((i) => i.kind)))

  const updateItem = (updated: KnowledgeEntry, message: string) => {
    setItems((prev) => prev.map((i) => i.id === updated.id ? updated : i))
    setDetail(updated)
    toast({ title: message, description: '仅修改当前会话内存，刷新即恢复；未写后端 Knowledge 表。', tone: 'success' })
  }

  const columns: Column<KnowledgeEntry>[] = [
    { key: 'title', header: '知识标题', render: (k) => <div><strong>{k.title}</strong><div className="mono muted text-2xs">{k.id} · r{k.revision}</div></div>, sortValue: (k) => k.title },
    { key: 'kind', header: '类型 kind', render: (k) => <Badge tone={k.kind === 'playbook' ? 'accent' : k.kind === 'anti_pattern' ? 'warning' : 'neutral'}>{k.kind}</Badge>, sortValue: (k) => k.kind },
    { key: 'status', header: '状态', render: (k) => <StatusBadge status={k.status} /> },
    { key: 'reuse', header: '采用次数', render: (k) => <span className="mono">{k.reuse_count ?? 0}</span>, sortValue: (k) => k.reuse_count ?? 0, align: 'right' },
    { key: 'review', header: '下次复查', render: (k) => <span className="mono text-xs">{formatDateTime(k.review_at)}</span> },
  ]

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / V1 领域知识" title="知识目录、采用与复查" description="对应 /api/v1/knowledge。区分 draft、published、deprecated 生命周期，复用必须带 decision 与前置条件核对。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: 'V1 知识目录' }]} actions={<RouterButton to="/knowledge" variant="outline">返回知识总览</RouterButton>} />
      <div className="surface-panel filter-toolbar">
        <div className="cluster">
          <SearchInput value={search} onChange={(e) => setSearch(e.target.value)} onClear={() => setSearch('')} placeholder="搜索标题或正文…" />
          <SelectField aria-label="知识类型" value={kind} onChange={(e) => setKind(e.target.value)} options={[{ value: 'all', label: '全部 kind' }, ...kinds.map((k) => ({ value: k, label: k }))]} />
          <SelectField aria-label="生命周期状态" value={status} onChange={(e) => setStatus(e.target.value)} options={[{ value: 'all', label: '全部状态' }, { value: 'published', label: '已发布' }, { value: 'draft', label: '草稿' }, { value: 'deprecated', label: '已弃用' }]} />
        </div>
        <SegmentedControl ariaLabel="列表布局" size="sm" value={layout} onChange={setLayout} options={[{ value: 'table', label: '表格', icon: 'list' }, { value: 'cards', label: '卡片', icon: 'columns' }]} />
      </div>

      {layout === 'table' ? (
        <div className="surface-panel surface-panel--flush"><DataTable columns={columns} rows={filtered} rowKey="id" caption="V1 知识目录" onRowClick={setDetail} /></div>
      ) : (
        <div className="grid grid--3">{filtered.map((item) => <Card key={item.id} interactive title={item.title} subtitle={item.kind} actions={<StatusBadge status={item.status} />} onClick={() => setDetail(item)}><p className="text-xs secondary clamp-3">{item.body.replace(/[#*`]/g, '')}</p></Card>)}</div>
      )}

      <Drawer open={Boolean(detail)} onClose={() => setDetail(null)} title={detail?.title ?? '知识详情'} description={detail ? `${detail.id} · ${detail.kind} · revision ${detail.revision} · 采用 ${detail.reuse_count ?? 0} 次` : undefined} size="lg" footer={detail ? <><Button variant="ghost" onClick={() => setDetail(null)}>关闭</Button>{(detail.allowed_actions ?? []).includes('adopt') ? <Button variant="soft" onClick={() => { setAdoptOpen(true); setChecks([false, false, false]) }}>采用前核对</Button> : null}{detail.status === 'draft' ? <Button variant="primary" onClick={() => updateItem({ ...detail, status: 'published', published_at: '2026-12-31T08:28:00Z', allowed_actions: ['adopt', 'deprecate'] }, '已在会话内标记发布')} >发布知识</Button> : null}{(detail.allowed_actions ?? []).includes('deprecate') ? <Button variant="danger" onClick={() => { setDeprecateOpen(true); setDeprecateReason('') }}>弃用</Button> : null}</> : undefined}>
        {detail ? (
          <div className="stack">
            <div className="cluster"><StatusBadge status={detail.status} /><Tag>{detail.kind}</Tag><span className="mono muted text-xs">{detail.wiki_path ?? '尚未投影 wiki_path'}</span></div>
            <MarkdownBody text={detail.body} />
            {detail.prerequisites?.length ? <Alert tone="info" title="前置条件 prerequisites"><ul className="plain-list">{detail.prerequisites.map((p) => <li key={p}>· {p}</li>)}</ul></Alert> : null}
            {detail.counter_examples?.length ? <Alert tone="warning" title="反例 counter_examples"><ul className="plain-list">{detail.counter_examples.map((p) => <li key={p}>· {p}</li>)}</ul></Alert> : null}
            <KeyValueList columns={2} items={[{ label: '复查时间 review_at', value: formatDateTime(detail.review_at), mono: true }, { label: '过期时间 expiry_at', value: formatDateTime(detail.expiry_at), mono: true }, { label: '溯源情报 source_intel_id', value: detail.source_intel_id ?? '—', mono: true }, { label: '修订 revision', value: detail.revision, mono: true }]} />
            <PermissionHint allowed={detail.allowed_actions} />
          </div>
        ) : null}
      </Drawer>

      <Modal open={adoptOpen} onClose={() => setAdoptOpen(false)} title="采用前核对前置条件" description="只有全部前置条件确认后，「确认采用」按钮才会解锁。" footer={<><Button variant="ghost" onClick={() => setAdoptOpen(false)}>取消</Button><Button variant="primary" disabled={!checks.every(Boolean)} onClick={() => { if (!detail) return; updateItem({ ...detail, reuse_count: (detail.reuse_count ?? 0) + 1, last_reused_at: '2026-12-31T08:28:00Z' }, '已记录会话内采用标记（未写 adoption 表）'); setAdoptOpen(false) }}>确认采用</Button></>}>
        <div className="stack">
          <Checkbox label="已核对目标资产/系统条件与知识适用前提一致" checked={checks[0]} onChange={(e) => setChecks((p) => [e.target.checked, p[1], p[2]])} />
          <Checkbox label="已阅读反例与失效边界，确认本案不属于排除条件" checked={checks[1]} onChange={(e) => setChecks((p) => [p[0], e.target.checked, p[2]])} />
          <Checkbox label="理解本次操作仅预览前端流程，未产生服务端回执" checked={checks[2]} onChange={(e) => setChecks((p) => [p[0], p[1], e.target.checked])} />
        </div>
      </Modal>

      <Modal open={deprecateOpen} onClose={() => setDeprecateOpen(false)} title="弃用知识条目" description="真实接口需要 deprecation_reason；弃用不删除历史采用记录。" footer={<><Button variant="ghost" onClick={() => setDeprecateOpen(false)}>取消</Button><Button variant="danger" onClick={() => { if (!detail || !deprecateReason.trim()) { toast({ title: '请填写弃用原因', tone: 'warning' }); return } updateItem({ ...detail, status: 'deprecated', allowed_actions: [] }, '已在会话内标记弃用'); setDeprecateOpen(false) }}>确认弃用</Button></>}>
        <TextAreaField label="弃用原因" required value={deprecateReason} onChange={(e) => setDeprecateReason(e.target.value)} />
      </Modal>
    </div>
  )
}

export function KnowledgeV1Page() {
  return <ScenarioBoundary layout="table"><KnowledgeV1Content /></ScenarioBoundary>
}


function KnowledgeLibraryContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const query = useAsyncData(() => source.listKnowledgeItems(), [source, resetVersion])
  const [detail, setDetail] = useState<KnowledgeItem | null>(null)
  const [view, setView] = useState<'cards' | 'table'>('cards')
  const page = Math.max(1, Number(searchParams.get('page') ?? '1') || 1)
  const pageSize = 4

  const updateParam = (key: string, value: string) => {
    const p = new URLSearchParams(searchParams)
    if (!value || value === 'all') p.delete(key); else p.set(key, value)
    if (key !== 'page') p.delete('page')
    setSearchParams(p)
  }

  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '编目数据加载失败'} onRetry={query.reload} />
  const items = query.data.items
  const uniq = (key: 'domain' | 'topic' | 'type' | 'difficulty') => Array.from(new Set(items.map((i) => i[key]).filter((v): v is string => Boolean(v))))

  const filtered = items.filter((item) => {
    const domain = searchParams.get('domain')
    const topic = searchParams.get('topic')
    const type = searchParams.get('type')
    const difficulty = searchParams.get('difficulty')
    const q = (searchParams.get('q') ?? '').toLowerCase()
    if (domain && item.domain !== domain) return false
    if (topic && item.topic !== topic) return false
    if (type && item.type !== type) return false
    if (difficulty && item.difficulty !== difficulty) return false
    if (q && !`${item.title} ${item.tags.join(' ')}`.toLowerCase().includes(q)) return false
    return true
  })
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize))
  const safePage = Math.min(page, pageCount)
  const shown = filtered.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 编目室" title="编目室" description="按领域、主题、类型与难度组合编目。所有筛选与分页参数写入 URL，可直接分享与前进/后退。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '编目室' }]} actions={<SegmentedControl ariaLabel="编目布局" size="sm" value={view} onChange={setView} options={[{ value: 'cards', label: '卡片' }, { value: 'table', label: '表格' }]} />} />

      <Card title="组合筛选" subtitle="前端样本内组合过滤；服务端分页参数支持范围见下方口径说明">
        <div className="library-filters">
          <TextField label="关键词" placeholder="标题或标签…" value={searchParams.get('q') ?? ''} onChange={(e) => updateParam('q', e.target.value)} />
          <SelectField label="领域 domain" value={searchParams.get('domain') ?? 'all'} onChange={(e) => updateParam('domain', e.target.value)} options={[{ value: 'all', label: '全部领域' }, ...uniq('domain').map((v) => ({ value: v, label: v }))]} />
          <SelectField label="主题 topic" value={searchParams.get('topic') ?? 'all'} onChange={(e) => updateParam('topic', e.target.value)} options={[{ value: 'all', label: '全部主题' }, ...uniq('topic').map((v) => ({ value: v, label: v }))]} />
          <SelectField label="类型 type" value={searchParams.get('type') ?? 'all'} onChange={(e) => updateParam('type', e.target.value)} options={[{ value: 'all', label: '全部类型' }, ...uniq('type').map((v) => ({ value: v, label: v }))]} />
          <SelectField label="难度 difficulty" value={searchParams.get('difficulty') ?? 'all'} onChange={(e) => updateParam('difficulty', e.target.value)} options={[{ value: 'all', label: '全部难度' }, ...uniq('difficulty').map((v) => ({ value: v, label: v }))]} />
        </div>
      </Card>

      {shown.length === 0 ? <div className="surface-panel"><EmptyState icon="filter" title="无符合组合筛选的条目" description="放宽领域或难度条件后再试。" action={<Button variant="outline" onClick={() => setSearchParams({})}>清空全部筛选</Button>} /></div> : view === 'cards' ? (
        <div className="grid grid--2">{shown.map((item) => <KnowledgeCard key={item.id} item={item} onOpen={setDetail} />)}</div>
      ) : (
        <div className="surface-panel surface-panel--flush"><DataTable caption="编目表格" rowKey="id" onRowClick={setDetail} rows={shown} columns={[
          { key: 'title', header: '标题', render: (i) => <strong>{i.title}</strong> },
          { key: 'domain', header: '领域 / 主题', render: (i) => `${i.domain} / ${i.topic}` },
          { key: 'type', header: '类型', render: (i) => <Badge tone="neutral">{i.type}</Badge> },
          { key: 'mastery', header: '掌握度', render: (i) => <span className="mono">{Math.round(i.mastery * 100)}%</span>, sortValue: (i) => i.mastery },
        ]} /></div>
      )}

      <div className="surface-panel surface-panel--flush">
        <Pagination page={safePage} pageSize={pageSize} total={filtered.length} onPageChange={(next) => updateParam('page', String(next))} />
        <p className="table-footnote">口径说明：当前演示在本地样本内执行组合过滤，total={filtered.length} 为过滤后的匹配数。生产编目清单端点的参数支持范围需以服务端实现为准（文档曾注明部分端点未实现）。</p>
      </div>

      <Drawer open={Boolean(detail)} onClose={() => setDetail(null)} title={detail?.title ?? '编目条目'} footer={detail ? <RouterButton to={`/knowledge/deep-read/${detail.id}`} variant="primary">进入双栏深读</RouterButton> : null}>
        {detail ? <div className="stack"><KnowledgeCard item={detail} /><KeyValueList columns={2} items={[{ label: 'source_url', value: detail.source_url, mono: true }, { label: 'tags', value: detail.tags.join(', ') }, { label: 'ingested_at', value: formatDateTime(detail.ingested_at), mono: true }, { label: 'sources', value: (detail.sources ?? [detail.source]).join(', '), mono: true }]} /></div> : null}
      </Drawer>
    </div>
  )
}

export function KnowledgeLibraryPage() {
  return <ScenarioBoundary layout="cards"><KnowledgeLibraryContent /></ScenarioBoundary>
}

