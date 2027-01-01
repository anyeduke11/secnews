import { useDeferredValue, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  Badge, RiskBadge, StatusBadge, Progress, Tag,
} from '../components/ui/Status'
import { Button, RouterButton } from '../components/ui/Actions'
import { FilterChip, SearchInput, SelectField, Switch, Tabs, TextAreaField, TextField } from '../components/ui/Inputs'
import { Card, DataTable, Disclosure, KeyValueList, MetricCard, PageHeader, Pagination, SectionHeader, Timeline, type Column } from '../components/ui/DataDisplay'
import { Alert, EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Drawer, Modal } from '../components/ui/Overlays'
import { Icon } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { SignalTrendChart, TechniqueHeatmap, ThreatDonut } from '../components/charts/Charts'
import { EvidenceLayerBadge, INTEL_DOMAIN_LABELS, IntelCard, MarkdownBody, MetricRiskBadge, PRACTICE_LABELS } from '../components/patterns/WorkbenchPatterns'
import { ScenarioBoundary, GateBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import { useDataSource } from '../services/useDataSource'
import type { HotspotItem, IntelCandidateSample, QualityRuleSample } from '../services/contracts'
import type { HistoryBatchSample } from '../services/contracts'
import type { ComplianceRow, RejectionLogItem } from '../mocks/secondaryFixtures'
import { TREND_SERIES } from '../mocks/intelFixtures'
import { ANALYTICS_HEATMAP } from '../mocks/domainFixtures'
import { formatDateTime, shortHash } from '../lib/format'

export function UrlImportModal({ open, onClose, onImported }: {
  open: boolean
  onClose: () => void
  onImported: (item: HotspotItem) => void
}) {
  const [url, setUrl] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | undefined>()

  useEffect(() => {
    if (!open) { setUrl(''); setNote(''); setError(undefined) }
  }, [open])

  const submit = () => {
    let parsed: URL
    try {
      parsed = new URL(url.trim())
    } catch {
      setError('请输入完整合法的 URL（例如 https://example.com/advisory/123）')
      return
    }
    if (!['http:', 'https:'].includes(parsed.protocol)) {
      setError('仅支持 http:// 或 https:// 链接，拒绝本地文件或脚本协议')
      return
    }
    const id = `manual-${Date.now().toString(36)}`
    const item: HotspotItem = {
      id,
      title: note.trim() || `手动导入：${parsed.hostname} 路径情报（标题待正式抓取）`,
      summary: '此条目由你在演示会话中手动添加，未发起网络抓取，也未伪造正文与质量评分。后续可通过数据源接口提交至 /api/kl/import/url。',
      source: `手动导入 · ${parsed.hostname}`,
      url: parsed.toString(),
      category: 'security',
      published_at: '2026-12-31T08:28:00Z',
      fetched_at: '2026-12-31T08:28:00Z',
      ingested_at: '2026-12-31T08:28:00Z',
      score: 62,
      quality_score: 60,
      quality_flags: ['manual_session_only', 'unfetched'],
      url_check_status: 'pending',
      practice_domain: 'incident_response',
      intel_domain: 'threat_intel',
    }
    onImported(item)
    onClose()
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="导入情报 URL"
      description="真实后端对应 POST /api/kl/import/url。演示版只在当前会话列表挂载该链接，明确标注未抓取正文。"
      footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" leadingIcon="plus" onClick={submit}>加入演示列表</Button></>}
    >
      <form className="stack" onSubmit={(e) => { e.preventDefault(); submit() }}>
        <TextField label="情报链接" required placeholder="https://example.com/security/advisory" value={url} onChange={(e) => { setUrl(e.target.value); setError(undefined) }} error={error} leadingIcon="link" hint="仅校验协议与格式；不会在演示环境向外部发起请求。" />
        <TextField label="备注标题（可选）" placeholder="不填则使用域名与路径生成占位标题" value={note} onChange={(e) => setNote(e.target.value)} />
      </form>
    </Modal>
  )
}

export function IntelPreviewDrawer({ item, onClose, onMarkRead, onBookmark, bookmarked = false }: {
  item: HotspotItem | null
  onClose: () => void
  onMarkRead?: (id: string) => void
  onBookmark?: (id: string) => void
  bookmarked?: boolean
}) {
  const { toast } = useToast()
  return (
    <Drawer
      open={Boolean(item)}
      onClose={onClose}
      title="情报研判预览"
      description="先读原文锚点与质量证据，再决定确认、立项或忽略。"
      size="md"
      footer={
        <>
          {item ? <RouterButton to={`/deep/hotspot/${item.id}`} variant="outline" trailingIcon="arrow-up-right">进入完整深读</RouterButton> : null}
          <Button variant="primary" leadingIcon="check" onClick={() => { if (item) onMarkRead?.(item.id); onClose() }}>标记已读</Button>
        </>
      }
    >
      {item ? (
        <div className="stack stack--lg">
          <div className="cluster">
            <Badge tone="info">{INTEL_DOMAIN_LABELS[item.intel_domain ?? 'other'] ?? item.intel_domain}</Badge>
            <MetricRiskBadge score={item.score} />
            {item.practice_domain ? <Badge tone="accent">{PRACTICE_LABELS[item.practice_domain] ?? item.practice_domain}</Badge> : null}
          </div>
          <h3 className="drawer-article-title">{item.title}</h3>
          <div className="cluster">
            <span className="secondary">{item.source}</span>
            <span className="mono muted">{formatDateTime(item.published_at)}</span>
            <code className="mono muted">id={item.id}</code>
          </div>
          <div className="quote-panel">
            <EvidenceLayerBadge layer="fact" />
            <p>{item.summary ?? '该条目尚无摘要。'}</p>
          </div>
          <Alert tone="warning" title="演示样本提示">
            该内容来自确定性静态夹具，不代表当前真实漏洞态势。外部原文链接使用保留示例域 example.com，不会在演示版跳转外网。
          </Alert>
          <div className="surface-subtle-box stack stack--sm">
            <div className="split"><strong>模型辅助研判提示</strong><EvidenceLayerBadge layer="inference" /></div>
            <p className="secondary text-sm">建议先核对受影响版本区间与内部资产可达性，并将补丁前缓解步骤与本组织变更窗口对齐。若只有单一转载源，不应直接进入紧急隔离。</p>
          </div>
          <KeyValueList
            columns={2}
            items={[
              { label: '质量评分', value: `${item.quality_score ?? '—'} / 100`, mono: true },
              { label: 'URL 标题核验', value: item.url_check_status === 'verified' ? '已核验一致' : '待核验', mono: true },
              { label: '质量标记', value: (item.quality_flags ?? []).join(', ') || '无', mono: true },
              { label: '收录时间', value: formatDateTime(item.ingested_at), mono: true },
              { label: '目标 API', value: `GET /api/hotspots/${item.id}`, mono: true },
            ]}
          />
          <div className="stack stack--sm">
            <strong>相关 ATT&CK 与标签（静态映射样本）</strong>
            <div className="cluster"><Tag>T1190 利用公开应用</Tag><Tag>T1195 供应链妥协</Tag><Tag>边界网关</Tag><Tag>证据链核验</Tag></div>
          </div>
          <div className="cluster">
            {onBookmark ? <Button variant={bookmarked ? 'soft' : 'outline'} leadingIcon="bookmark" onClick={() => onBookmark(item.id)}>{bookmarked ? '取消收藏' : '加入收藏'}</Button> : null}
            <Button variant="ghost" leadingIcon="flag" onClick={() => toast({ title: '已加入观察备注（会话内）', description: `${item.id} 已标记为重点跟踪。`, tone: 'info' })}>标记重点跟踪</Button>
          </div>
        </div>
      ) : null}
    </Drawer>
  )
}

function CandidateQueuePanel({ candidates, onConfirm, onReject }: {
  candidates: IntelCandidateSample[]
  onConfirm: (id: string) => void
  onReject: (item: IntelCandidateSample) => void
}) {
  return (
    <div className="candidate-list">
      {candidates.map((item) => {
        const allowed = item.gate_status === 'allowed'
        return (
          <article key={item.id} className={`candidate-item ${!allowed ? 'candidate-item--locked' : ''}`}>
            <div className="candidate-item__top">
              <StatusBadge status={allowed ? 'healthy' : item.gate_status === 'pending' ? 'pending' : item.gate_status === 'error' ? 'error' : 'rejected'} label={`gate_status=${item.gate_status}`} />
              <span className="mono muted">置信 {(item.confidence * 100).toFixed(0)}%</span>
            </div>
            <strong className="candidate-item__title">{item.title}</strong>
            <p className="candidate-item__reason">{item.reason}</p>
            {item.rejected_reason ? <p className="candidate-item__reason critical-text">驳回原因：{item.rejected_reason}</p> : null}
            <div className="candidate-item__actions">
              {item.confirmed ? <Badge tone="success" icon="check">已确认（演示）</Badge> : null}
              <Button size="sm" variant={allowed ? 'soft' : 'ghost'} disabled={!allowed || item.confirmed} title={!allowed ? `gate_status=${item.gate_status}，不在允许白名单` : undefined} leadingIcon={allowed ? 'check' : 'lock'} onClick={() => onConfirm(item.id)}>
                {item.confirmed ? '已确认' : '确认准入'}
              </Button>
              <Button size="sm" variant="ghost" disabled={item.confirmed} onClick={() => onReject(item)}>驳回</Button>
            </div>
          </article>
        )
      })}
    </div>
  )
}

function RadarHomeContent() {
  const source = useDataSource()
  const navigate = useNavigate()
  const { toast } = useToast()
  const { resetVersion, featureGates } = useDemoContext()
  const query = useAsyncData(() => Promise.all([
    source.listHotspots({ limit: 100 }),
    source.getDigest(),
    source.listIntelCandidates(),
    source.getDashboardExtras(),
  ]), [source, resetVersion])

  const [securityOnly, setSecurityOnly] = useState(true)
  const [search, setSearch] = useState('')
  const deferredSearch = useDeferredValue(search)
  const [channel, setChannel] = useState('all')
  const [intelDomain, setIntelDomain] = useState('all')
  const [timeRange, setTimeRange] = useState('24h')
  const [filterOpen, setFilterOpen] = useState(false)
  const [tab, setTab] = useState<'must' | 'queue' | 'read'>('must')
  const [bookmarks, setBookmarks] = useState<string[]>(['hs-1042'])
  const [readIds, setReadIds] = useState<string[]>(['hs-1053'])
  const [removedIds, setRemovedIds] = useState<string[]>([])
  const [extraItems, setExtraItems] = useState<HotspotItem[]>([])
  const [selected, setSelected] = useState<HotspotItem | null>(null)
  const [importOpen, setImportOpen] = useState(false)
  const [page, setPage] = useState(1)
  const [candidates, setCandidates] = useState<IntelCandidateSample[]>([])
  const [rejectTarget, setRejectTarget] = useState<IntelCandidateSample | null>(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejectError, setRejectError] = useState<string | undefined>()
  const [dismissedDigest, setDismissedDigest] = useState(false)

  useEffect(() => {
    if (query.data) setCandidates(query.data[2])
  }, [query.data])

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error) return <ErrorState description={query.error} onRetry={query.reload} />
  if (!query.data) return <EmptyState title="暂无可展示的情报数据" description="数据源未返回结果。" />
  const [hotspotRes, digest, , extras] = query.data

  const baseItems = [...extraItems, ...hotspotRes.items]
  const keyword = deferredSearch.trim().toLowerCase()
  const filtered = baseItems.filter((item) => {
    if (securityOnly && item.intel_domain === 'other') return false
    if (keyword && !`${item.title} ${item.summary ?? ''} ${item.source}`.toLowerCase().includes(keyword)) return false
    if (channel !== 'all' && item.category !== channel) return false
    if (intelDomain !== 'all' && item.intel_domain !== intelDomain) return false
    return true
  })
  const readItems = filtered.filter((item) => readIds.includes(item.id))
  const unread = filtered.filter((item) => !readIds.includes(item.id) && !removedIds.includes(item.id))
  const mustRead = unread.slice(0, 3)
  const queueSource = tab === 'read' ? readItems : tab === 'must' ? mustRead : unread
  const pageSize = 6
  const paged = tab === 'must' ? queueSource : queueSource.slice((page - 1) * pageSize, page * pageSize)

  const resetFilters = () => {
    setSearch(''); setChannel('all'); setIntelDomain('all'); setTimeRange('24h'); setSecurityOnly(true); setPage(1)
  }

  const toggleBookmark = (id: string) => {
    setBookmarks((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id])
  }

  const markRead = (id: string) => {
    if (readIds.includes(id)) return
    setReadIds((prev) => [...prev, id])
    toast({
      title: '已移入本次会话已读',
      description: '仅保留在当前浏览器会话内存，不写入服务器。',
      tone: 'success',
      actionLabel: '撤销',
      durationMs: 5000,
      onAction: () => setReadIds((prev) => prev.filter((x) => x !== id)),
    })
  }

  const confirmCandidate = async (id: string) => {
    const snapshot = candidates
    setCandidates((prev) => prev.map((c) => c.id === id ? { ...c, confirmed: true } : c))
    const result = await source.confirmIntelCandidate(id)
    if (!result.ok) {
      setCandidates(snapshot)
      toast({ title: `确认被拒绝：${result.code}`, description: result.message, tone: 'critical' })
      return
    }
    toast({ title: '情报准入已确认（演示会话）', description: result.message, tone: 'success' })
  }

  const submitReject = async () => {
    if (!rejectTarget) return
    if (!rejectReason.trim()) { setRejectError('请填写驳回原因，审计留痕不能为空'); return }
    const result = await source.rejectIntelCandidate(rejectTarget.id, rejectReason)
    if (!result.ok || !result.item) { setRejectError(result.message); return }
    setCandidates((prev) => prev.map((c) => c.id === result.item!.id ? result.item! : c))
    toast({ title: '已记录驳回', description: result.message, tone: 'info' })
    setRejectTarget(null)
    setRejectReason('')
    setRejectError(undefined)
  }

  return (
    <div className="page-stack">
      <section className="radar-hero" aria-labelledby="radar-hero-title">
        <div className="radar-hero__main">
          <div className="radar-hero__eyebrow">
            <Badge tone="accent" icon="radar">2026 年 12 月 31 日 · 午后研判</Badge>
            <span className="mono">演示数据时钟 16:30 CST</span>
          </div>
          <h1 id="radar-hero-title">看见信号，留存证据。</h1>
          <p className="radar-hero__lead">
            在噪声与警报之间留出清晰判断。先看全文与原文锚点，再看模型推断；每一次确认、驳回与升级都保留可审计理由。
          </p>
          <div className="radar-hero__actions cluster">
            <RouterButton to="/action" variant="primary" size="lg" trailingIcon="arrow-right">进入行动队列</RouterButton>
            <Button variant="outline" size="lg" leadingIcon="link" onClick={() => setImportOpen(true)}>导入 URL</Button>
            <Button variant="outline" size="lg" leadingIcon="fingerprint" onClick={() => navigate('/quality')}>质量校对</Button>
          </div>
        </div>
        <aside className="radar-hero__side" aria-label="官方每日简报">
          <div className="split">
            <div>
              <span className="eyebrow-sm">官方每日简报</span>
              <h2 className="card__title">昨日态势 · {digest.period}</h2>
            </div>
            <Badge tone={digest.summary_mode === 'llm' ? 'accent' : 'warning'} icon={digest.summary_mode === 'llm' ? 'spark' : 'info'}>
              {digest.summary_mode === 'llm' ? '叙事摘要' : `降级：${digest.summary_mode}`}
            </Badge>
          </div>
          <p className="digest-quote">“{digest.summary}”</p>
          <div className="markdown-compact"><MarkdownBody text={digest.summary_md} /></div>
          <div className="split digest-foot">
            <span className="muted">覆盖昨日 {digest.count} 篇 · 引用 {digest.item_ids.length} 条重点</span>
            <Button size="sm" variant="ghost" leadingIcon={dismissedDigest ? 'check-circle' : 'eye'} onClick={() => { setDismissedDigest((v) => !v); toast({ title: dismissedDigest ? '已恢复未读标记' : '简报已标记已读（会话内）', tone: 'success' }) }}>{dismissedDigest ? '已读' : '标为已读'}</Button>
          </div>
        </aside>
      </section>

      <div className="one-line-brief">
        <strong>今日一句话</strong>
        <span>跨源积极利用证据支持对 3 个未升级边界节点先收敛暴露面；对东区 2 个已升级节点不做重复变更。</span>
        <Link to="/cases/case-001" className="one-line-link">查看案件 →</Link>
      </div>

      <div className="grid grid--metrics">
        <MetricCard label="今日收录（固定口径）" value="214" delta="较昨日同时段 +12.6%" trendTone="neutral" icon="activity" note="metric=today_intake" />
        <MetricCard label="门禁放行率" value="73.3%" spark={[68, 70, 71, 69, 72, 74, 73.3]} trendTone="good" delta="去重与 L1 过滤后" onClick={() => navigate('/quality')} />
        <MetricCard label="已确认情报" value="14" icon="check-circle" tone="accent" note="仅 gate_status=allowed" />
        <MetricCard label="未读安全告警" value="6" icon="bell" tone="warning" note="2 条与在野利用相关" onClick={() => navigate('/secnews/observability')} />
      </div>

      <section className="surface-panel stack" aria-label="情报检索与筛选">
        <div className="feed-toolbar">
          <SearchInput value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} onClear={() => setSearch('')} placeholder="搜索标题、正文摘要或信源…" containerClassName="feed-search" />
          <div className="feed-toolbar__selects">
            <SelectField aria-label="时间范围" value={timeRange} onChange={(e) => setTimeRange(e.target.value)} options={[{ value: '24h', label: '最近 24 小时' }, { value: '3d', label: '最近 3 天' }, { value: '7d', label: '最近 7 天' }]} />
            <Button variant={filterOpen ? 'soft' : 'outline'} leadingIcon="filter" onClick={() => setFilterOpen((v) => !v)} aria-expanded={filterOpen}>筛选{channel !== 'all' || intelDomain !== 'all' ? ' ·' : ''}</Button>
            <UrlToggle securityOnly={securityOnly} onChange={(v) => { setSecurityOnly(v); setPage(1) }} />
          </div>
        </div>
        {filterOpen ? (
          <div className="filter-drawer-inline">
            <SelectField label="内容频道" value={channel} onChange={(e) => { setChannel(e.target.value); setPage(1) }} options={[{ value: 'all', label: '全部频道' }, { value: 'security', label: '网络安全' }, { value: 'ai_security', label: 'AI 安全' }, { value: 'github', label: '开源与代码托管' }, { value: 'tech', label: '云原生与技术' }, { value: 'finance', label: '合规与行业' }]} />
            <SelectField label="情报归域" value={intelDomain} onChange={(e) => { setIntelDomain(e.target.value); setPage(1) }} options={[{ value: 'all', label: '全部归域' }, ...Object.entries(INTEL_DOMAIN_LABELS).map(([value, label]) => ({ value, label }))]} />
            <div className="stack stack--sm">
              <span className="field__label">当前有效筛选</span>
              <div className="cluster">
                <FilterChip active={channel !== 'all'} onClick={() => setChannel('all')}>{channel === 'all' ? '全部频道' : channel}</FilterChip>
                <FilterChip active={intelDomain !== 'all'} onClick={() => setIntelDomain('all')}>{intelDomain === 'all' ? '全部归域' : INTEL_DOMAIN_LABELS[intelDomain]}</FilterChip>
                <Button size="sm" variant="ghost" onClick={resetFilters}>重置筛选</Button>
              </div>
            </div>
          </div>
        ) : null}
        {!featureGates.info_filter ? <Alert tone="warning" title="info_filter 扩展已关闭">L0–L2 规则配置接口在后端关闭 gate 时将返回 404；已入库资讯仍可读，过滤统计暂停更新。</Alert> : null}
      </section>

      <div className="grid grid--8-4 radar-main-grid">
        <section className="surface-panel surface-panel--flush" aria-label="情报流列表">
          <div className="panel-pad-b">
            <div className="split panel-tabs-row">
              <Tabs
                ariaLabel="情报流状态"
                value={tab}
                onChange={(next) => { setTab(next); setPage(1) }}
                items={[
                  { value: 'must', label: '今日必读', count: mustRead.length, icon: 'flame' },
                  { value: 'queue', label: '待读队列', count: unread.length, icon: 'list' },
                  { value: 'read', label: '本次已读', count: readItems.length, icon: 'check-circle' },
                ]}
              />
              <span className="mono muted sort-note">按综合优先级 score 排序 · 窗口 {timeRange}</span>
            </div>
            <div className="feed-list">
              {paged.length === 0 ? (
                <EmptyState
                  icon={tab === 'read' ? 'book' : 'filter'}
                  title={tab === 'read' ? '本次会话还没有标记已读' : '当前筛选条件下没有匹配情报'}
                  description={tab === 'read' ? '阅读情报并点击「标记已读」后，会在这里保留本次浏览轨迹。' : '尝试放宽频道或归域条件，或关闭「只看安全」查看非安全样本。'}
                  action={<Button variant="outline" onClick={resetFilters}>重置筛选条件</Button>}
                />
              ) : paged.map((item, index) => (
                <div key={item.id} className="feed-item-wrap">
                  <IntelCard item={item} rank={tab === 'must' ? index + 1 : undefined} compact={tab === 'queue'} onOpen={setSelected} bookmarked={bookmarks.includes(item.id)} onBookmark={toggleBookmark} />
                  <div className="feed-item-quick-actions">
                    {!readIds.includes(item.id) ? <Button size="sm" variant="ghost" leadingIcon="check" onClick={() => markRead(item.id)}>标为已读</Button> : <Badge tone="neutral">本次已读</Badge>}
                    {tab !== 'read' ? (
                      <Button size="sm" variant="ghost" onClick={() => {
                        setRemovedIds((prev) => [...prev, item.id])
                        toast({ title: '已移出待读队列', description: item.title.slice(0, 26), tone: 'info', actionLabel: '撤销（5 秒内）', durationMs: 5000, onAction: () => setRemovedIds((prev) => prev.filter((x) => x !== item.id)) })
                      }}>稍后再看</Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          </div>
          {tab !== 'must' && queueSource.length > pageSize ? (
            <Pagination page={page} pageSize={pageSize} total={queueSource.length} onPageChange={setPage} />
          ) : null}
        </section>

        <aside className="stack">
          <Card title="情报待确认" subtitle="P4 人工闸 · 白名单准入" actions={<Badge tone="warning">{candidates.filter((c) => !c.confirmed).length} 待决</Badge>} flush padding="none">
            <div className="p-sm-wrap">
              <CandidateQueuePanel candidates={candidates.slice(0, 5)} onConfirm={confirmCandidate} onReject={(item) => { setRejectTarget(item); setRejectReason(''); setRejectError(undefined) }} />
            </div>
          </Card>

          <Card title="监管雷达" subtitle="合规与政策信号聚合" actions={<Badge tone="info">5 条</Badge>}>
            <div className="stack stack--sm">
              {baseItems.filter((i) => i.intel_domain === 'compliance_regulatory' || i.practice_domain === 'compliance').slice(0, 3).map((item) => (
                <button key={item.id} type="button" className="rail-topic-item" onClick={() => { setIntelDomain('compliance_regulatory'); setTab('queue'); setPage(1) }}>
                  <span>{item.title}</span><Icon name="chevron-right" size={14} />
                </button>
              ))}
              <Button size="sm" variant="soft" onClick={() => { setIntelDomain('compliance_regulatory'); setTab('queue'); toast({ title: '已聚焦监管合规归域', tone: 'info' }) }}>查看全部监管信号</Button>
            </div>
          </Card>

          <Disclosure title="AI 推手轨 · 个性化权重" badge={<Badge tone="accent">兴趣引擎</Badge>} defaultOpen>
            <div className="stack stack--sm">
              <p className="muted">兴趣乘子仅调整排序，不删除未命中画像的情报（召回保护）。</p>
              <KeyValueList columns={1} items={[
                { label: '供应链安全', value: '权重乘子 ×1.24' },
                { label: '应急响应', value: '权重乘子 ×1.18' },
                { label: '合规通报', value: '权重乘子 ×1.06' },
              ]} />
              {featureGates.interest_engine ? <RouterButton to="/settings?cat=profile" size="sm" variant="ghost" trailingIcon="arrow-right">调整兴趣偏好</RouterButton> : <Badge tone="warning">interest_engine 已关闭</Badge>}
            </div>
          </Disclosure>

          <Card title="管道质量小卡" subtitle="与侧栏心跳同口径（示例）">
            <Progress label="全文获取完整率" value={94.6} tone="accent" />
            <div className="mt-sm"><Progress label="跨源交叉印证率" value={62.4} tone="info" /></div>
            <p className="muted mt-sm text-xs">近 30 分钟拦截低质条目 {extras.rejections.length * 19} 条（按比例抽样展示）。</p>
          </Card>
        </aside>
      </div>

      <UrlImportModal open={importOpen} onClose={() => setImportOpen(false)} onImported={(item) => {
        setExtraItems((prev) => [item, ...prev])
        setTab('queue')
        toast({ title: '链接已加入演示待读列表', description: '未抓取外部正文，条目已显式标记待核验。', tone: 'success' })
      }} />
      <IntelPreviewDrawer item={selected} onClose={() => setSelected(null)} onMarkRead={markRead} onBookmark={toggleBookmark} bookmarked={selected ? bookmarks.includes(selected.id) : false} />

      <Modal
        open={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title="驳回情报候选"
        description="驳回原因会进入审计留痕；真实接口要求非空 reason。"
        footer={<><Button variant="ghost" onClick={() => setRejectTarget(null)}>取消</Button><Button variant="danger" onClick={submitReject}>确认驳回</Button></>}
      >
        {rejectTarget ? (
          <div className="stack">
            <div className="quote-panel"><strong>{rejectTarget.title}</strong><p className="muted">当前门禁：{rejectTarget.gate_status} · {rejectTarget.reason}</p></div>
            <TextAreaField label="驳回原因" required value={rejectReason} onChange={(e) => { setRejectReason(e.target.value); setRejectError(undefined) }} error={rejectError} placeholder="例如：转载未找到原始公告锚点，或受影响版本描述与厂商不一致…" />
          </div>
        ) : null}
      </Modal>
    </div>
  )
}

function UrlToggle({ securityOnly, onChange }: { securityOnly: boolean; onChange: (value: boolean) => void }) {
  return (
    <div className="security-only-toggle">
      <Switch compact checked={securityOnly} onCheckedChange={onChange} label="只看安全" />
    </div>
  )
}

export function RadarHomePage() {
  return <ScenarioBoundary layout="detail" emptyTitle="当前场景下没有资讯样本" emptyDescription="这是全局空态预览。切换到「正常样本」或点击页面内重置筛选可恢复内容。"><RadarHomeContent /></ScenarioBoundary>
}

function HistoryContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const { toast } = useToast()
  const query = useAsyncData(() => Promise.all([source.listHistory(), source.listHotspots({ limit: 30 })]), [source, resetVersion])
  const [batches, setBatches] = useState<HistoryBatchSample[]>([])
  const [favorites, setFavorites] = useState<string[]>(['hs-1041', 'hs-1043'])
  const [view, setView] = useState<'all' | 'archived' | 'favorites'>('all')
  const [selected, setSelected] = useState<HistoryBatchSample | null>(null)

  useEffect(() => { if (query.data) setBatches(query.data[0]) }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error) return <ErrorState description={query.error} onRetry={query.reload} />
  if (!query.data) return null

  const shown = batches.filter((b) => view === 'archived' ? b.archived : true)
  const favoriteItems = query.data[1].items.filter((item) => favorites.includes(item.id))

  return (
    <div className="page-stack">
      <PageHeader eyebrow="资讯雷达 / 历史" title="采集批次与阅读回看" description="按采集批次回看来源增量、归档批次与收藏条目。批次摘要来自 /api/history/batches 契约。" breadcrumbs={[{ label: '资讯雷达', to: '/' }, { label: '采集历史' }]} actions={<RouterButton to="/" variant="outline" leadingIcon="radar">返回情报雷达</RouterButton>} />
      <div className="grid grid--4">
        <MetricCard label="今日批次数" value={batches.filter((b) => !b.archived).length + 29} icon="layers" note="15 分钟一轮" />
        <MetricCard label="本轮平均增量" value={(batches.reduce((s, b) => s + b.new_count, 0) / batches.length).toFixed(1)} unit="条/批" icon="activity" trendTone="good" delta="去重后入库" />
        <MetricCard label="收藏条目" value={favorites.length} icon="bookmark" tone="accent" note="会话内收藏状态" />
        <MetricCard label="归档批次" value={batches.filter((b) => b.archived).length} icon="archive" note="已转冷存索引" />
      </div>
      <div className="split">
        <Tabs ariaLabel="历史视图" value={view} onChange={setView} items={[{ value: 'all', label: '全部批次' }, { value: 'archived', label: '已归档', count: batches.filter((b) => b.archived).length }, { value: 'favorites', label: '我的收藏', count: favorites.length }]} />
        <span className="muted text-xs">时间均按 Asia/Shanghai 显示</span>
      </div>
      {view === 'favorites' ? (
        <div className="surface-panel">
          {favoriteItems.length === 0 ? <EmptyState icon="bookmark" title="暂无收藏情报" description="在雷达首页或情报预览抽屉中点击收藏即可加入。" action={<RouterButton to="/" variant="primary">去资讯雷达</RouterButton>} /> : (
            <div className="stack">
              {favoriteItems.map((item) => <IntelCard key={item.id} item={item} bookmarked onBookmark={(id) => setFavorites((prev) => prev.filter((x) => x !== id))} />)}
            </div>
          )}
        </div>
      ) : (
        <div className="grid grid--2">
          {shown.map((batch) => (
            <Card
              key={batch.batch_no}
              title={<span>批次 <span className="mono">#{batch.batch_no}</span></span>}
              subtitle={`${formatDateTime(batch.started_at)} — ${formatDateTime(batch.finished_at)}`}
              actions={<StatusBadge status={batch.status === 'partial' ? 'warning' : batch.status} label={batch.status === 'partial' ? '部分成功' : batch.status === 'succeeded' ? '完成' : '失败'} />}
              footer={
                <div className="split">
                  <Button size="sm" variant="outline" onClick={() => setSelected(batch)}>查看批次摘要</Button>
                  <Button size="sm" variant="ghost" leadingIcon="archive" onClick={() => {
                    setBatches((prev) => prev.map((b) => b.batch_no === batch.batch_no ? { ...b, archived: !b.archived } : b))
                    toast({ title: batch.archived ? '已移出归档视图' : '已归档批次（会话内）', description: `批次 #${batch.batch_no} 未写入服务器。`, tone: 'info' })
                  }}>{batch.archived ? '取消归档' : '归档'}</Button>
                </div>
              }
            >
              <div className="batch-stats">
                <div><span className="muted">抓取候选</span><strong className="mono">{batch.item_count}</strong></div>
                <div><span className="muted">新增入库</span><strong className="mono accent-text">+{batch.new_count}</strong></div>
                <div><span className="muted">耗时</span><strong className="mono">{Math.max(9, Math.round((new Date(batch.finished_at).getTime() - new Date(batch.started_at).getTime()) / 1000))}s</strong></div>
              </div>
            </Card>
          ))}
        </div>
      )}
      <Drawer open={Boolean(selected)} onClose={() => setSelected(null)} title={selected ? `批次 #${selected.batch_no} 摘要` : '批次摘要'} description="对应 GET /api/history/batches/{n}/summary 与 /items">
        {selected ? (
          <div className="stack">
            <Timeline items={[
              { id: '1', title: '调度触发采集', time: formatDateTime(selected.started_at), description: '并发请求已启用信源并执行 URL 规范化', tone: 'accent' },
              { id: '2', title: 'L0–L2 质量门禁', time: formatDateTime(selected.finished_at), description: '执行去重、营销噪声过滤与正文抽取', tone: 'success' },
              { id: '3', title: '写入情报候选', time: formatDateTime(selected.finished_at), description: `新增 ${selected.new_count} 条，剩余进入拒收或更新日志`, tone: 'neutral' },
            ]} />
            <SectionHeader title="批次代表性条目" subtitle="静态样本用于预览条目卡片排布" level={3} />
            {query.data[1].items.slice(0, 3).map((item) => <IntelCard key={item.id} item={item} compact bookmarked={favorites.includes(item.id)} onBookmark={(id) => setFavorites((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id])} />)}
          </div>
        ) : null}
      </Drawer>
    </div>
  )
}

export function HistoryPage() {
  return <ScenarioBoundary layout="cards"><HistoryContent /></ScenarioBoundary>
}

function QualityContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { featureGates, resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listQualityRules(), source.listSources(), source.getDashboardExtras()]), [source, resetVersion])
  const [rules, setRules] = useState<QualityRuleSample[]>([])
  const [rejections, setRejections] = useState<RejectionLogItem[]>([])
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [stageFilter, setStageFilter] = useState('all')
  const [ruleSearch, setRuleSearch] = useState('')
  const [dryRunOpen, setDryRunOpen] = useState(false)
  const [dryText, setDryText] = useState('震惊！这个漏洞让全网崩溃，立即点击购买我们的安全加固课程，限时五折！')
  const [dryResult, setDryResult] = useState<{ verdict: string; score: number; reasons: string[] } | null>(null)

  useEffect(() => {
    if (query.data) { setRules(query.data[0]); setRejections(query.data[2].rejections) }
  }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error) return <ErrorState description={query.error} onRetry={query.reload} />
  if (!query.data) return <EmptyState title="暂无质量样本" description="数据源未返回质量统计。" />

  const filteredRules = rules.filter((r) => (stageFilter === 'all' || r.stage === stageFilter) && (!ruleSearch || `${r.name} ${r.id}`.toLowerCase().includes(ruleSearch.toLowerCase())))

  const runDry = () => {
    const promo = /课程|优惠|促销|点击购买|限时/.test(dryText)
    const sensational = /震惊|全网崩溃|紧急扩散/.test(dryText)
    const noSource = !/https?:\/\//.test(dryText)
    const score = (promo ? 0.62 : 0) + (sensational ? 0.28 : 0) + (noSource ? 0.1 : 0)
    const reasons: string[] = []
    if (promo) reasons.push('命中营销导流词特征（课程/优惠/限时）')
    if (sensational) reasons.push('命中夸张情绪词特征')
    if (noSource) reasons.push('未包含可核验外部来源链接')
    setDryResult({ verdict: score >= 0.7 ? '拦截（L1 block）' : score >= 0.4 ? '转人工复核（L1 review）' : '放行', score, reasons: reasons.length ? reasons : ['未发现高置信营销或标题党特征'] })
  }

  const columns: Column<QualityRuleSample>[] = [
    { key: 'name', header: '规则名称', render: (r) => <div><strong>{r.name}</strong><div className="mono muted text-2xs">{r.id}</div></div>, sortValue: (r) => r.name },
    { key: 'stage', header: '阶段', render: (r) => <Badge tone={r.stage === 'L0' ? 'critical' : r.stage === 'L1' ? 'warning' : 'info'}>{r.stage}</Badge>, sortValue: (r) => r.stage },
    { key: 'mode', header: '处置动作', render: (r) => <span>{r.mode === 'block' ? '直接拦截' : r.mode === 'review' ? '转复核' : '打标降权'}</span> },
    { key: 'hits', header: '24h 命中', render: (r) => <strong className="mono">{r.hits_24h}</strong>, sortValue: (r) => r.hits_24h, align: 'right' },
    { key: 'enabled', header: '启用', render: (r) => <Switch compact checked={r.enabled} onCheckedChange={(checked) => { setRules((prev) => prev.map((item) => item.id === r.id ? { ...item, enabled: checked } : item)); toast({ title: `${checked ? '已启用' : '已停用'}「${r.name}」（会话内）`, tone: 'info' }) }} label={`启用 ${r.name}`} /> },
  ]

  const rejCols: Column<RejectionLogItem>[] = [
    { key: 'title', header: '拒收标题', render: (r) => <div><strong>{r.title}</strong><div className="muted text-2xs">{r.source} · {formatDateTime(r.rejected_at)}</div></div> },
    { key: 'rule', header: '命中规则', render: (r) => <Badge tone="warning">{r.stage} · {r.rule}</Badge> },
    { key: 'reason', header: '拒收原因', render: (r) => <span className="text-xs secondary">{r.reason}</span> },
    { key: 'replay', header: '回放', render: (r) => r.replayable ? <Badge tone="accent">可回放</Badge> : <Badge tone="neutral">不可回放</Badge> },
  ]

  return (
    <GateBoundary gate="info_filter" title="信息过滤规则">
      <div className="page-stack">
        <PageHeader eyebrow="资讯雷达 / 质量门禁" title="质量校对室" description="区分被拦截的低质噪声与等待人工判断的灰色地带。所有统计均为静态演示样本。" breadcrumbs={[{ label: '资讯雷达', to: '/' }, { label: '质量校对' }]} actions={<Button variant="primary" leadingIcon="sliders" onClick={() => { setDryResult(null); setDryRunOpen(true) }}>规则 Dry-run</Button>} />
        <div className="grid grid--4">
          <MetricCard label="24h 处理候选" value="1,482" icon="layers" note="来自 38 个启用信源" />
          <MetricCard label="门禁拦截" value="541" icon="filter" tone="warning" note="L0 去重 318 · L1 拦截 223" />
          <MetricCard label="转人工复核" value="113" icon="user" tone="accent" note="当前已处理 71 条" />
          <MetricCard label="信息过滤开关" value={featureGates.info_filter ? '已开启' : '已关闭'} tone={featureGates.info_filter ? 'accent' : 'critical'} note="gate = info_filter" />
        </div>
        <div className="grid grid--7-5">
          <Card title="拒收原因分布" subtitle="24 小时 L0–L2 拦截样本构成">
            <SignalTrendChart data={TREND_SERIES.map((d) => ({ label: d.label, volume: Math.round(d.volume * 0.26), verified: Math.round(d.verified * 0.42), actions: 0 }))} height={210} />
          </Card>
          <Card title="信源声誉与健康" subtitle="结合历史误报率与正文完整率计算">
            <div className="stack stack--sm">
              {query.data[1].slice(0, 6).map((s) => <Progress key={s.id} label={`${s.name} · ${s.success_rate}%`} value={s.success_rate} tone={s.status === 'degraded' ? 'warning' : 'accent'} size="sm" />)}
            </div>
          </Card>
        </div>
        <Card title="过滤规则配置" subtitle="对应 /api/info-filter/rules（gate=info_filter）；切换仅改会话状态" flush>
          <div className="table-filter-bar">
            <SearchInput value={ruleSearch} onChange={(e) => setRuleSearch(e.target.value)} onClear={() => setRuleSearch('')} placeholder="搜索规则名称…" containerClassName="table-filter-search" />
            <SelectField aria-label="按阶段筛选规则" value={stageFilter} onChange={(e) => setStageFilter(e.target.value)} options={[{ value: 'all', label: '全部阶段' }, { value: 'L0', label: 'L0 基础去重/安全' }, { value: 'L1', label: 'L1 噪声与营销' }, { value: 'L2', label: 'L2 质量加权' }]} />
          </div>
          <DataTable columns={columns} rows={filteredRules} rowKey="id" caption="信息过滤规则表" emptyTitle="没有匹配的规则" />
        </Card>
        <Card title="拒收日志与回放" subtitle={`已选择 ${selectedIds.length} 条；回放仅做本地预览，不重新触发采集`} flush actions={<Button size="sm" variant="outline" disabled={selectedIds.length === 0} leadingIcon="play" onClick={() => { toast({ title: '回放预览已就绪', description: `选中的 ${selectedIds.length} 条拒收样本在本地标记为「待复核」。（未调用后端）`, tone: 'success' }); setRejections((prev) => prev.map((r) => selectedIds.includes(r.id) ? { ...r, reason: `${r.reason}（回放复核通过，演示）` } : r)); setSelectedIds([]) }}>回放所选</Button>}>
          <DataTable columns={rejCols} rows={rejections} rowKey="id" caption="拒收日志" selectedKeys={selectedIds} onSelectionChange={setSelectedIds} />
        </Card>

        <Modal open={dryRunOpen} onClose={() => setDryRunOpen(false)} title="规则 Dry-run 预览" description="使用前端确定性关键词规则预检文本，不调用 LLM 或后端接口。" footer={<><Button variant="ghost" onClick={() => setDryRunOpen(false)}>关闭</Button><Button variant="primary" leadingIcon="play" onClick={runDry}>运行预检</Button></>}>
          <div className="stack">
            <TextAreaField label="待检测文本样本" value={dryText} onChange={(e) => setDryText(e.target.value)} rows={5} hint="可以直接编辑这段样本文本观察命中变化。" />
            {dryResult ? (
              <Alert tone={dryResult.verdict.startsWith('拦截') ? 'critical' : dryResult.verdict.startsWith('转') ? 'warning' : 'success'} title={`${dryResult.verdict} · 风险分 ${dryResult.score.toFixed(2)}`}>
                <ul className="plain-list">{dryResult.reasons.map((r) => <li key={r}>· {r}</li>)}</ul>
              </Alert>
            ) : <p className="muted text-xs">点击「运行预检」查看规则命中解释。正式过滤结果以服务端 /api/info-filter/preview 为准。</p>}
          </div>
        </Modal>
      </div>
    </GateBoundary>
  )
}

export function QualityPage() {
  return <ScenarioBoundary layout="table"><QualityContent /></ScenarioBoundary>
}

function PipelineContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion, featureGates } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.getDashboardExtras(), source.listJobs()]), [source, resetVersion])
  const [deadLetters, setDeadLetters] = useState(query.data?.[0].deadLetters ?? [])
  useEffect(() => { if (query.data) setDeadLetters(query.data[0].deadLetters) }, [query.data])
  const [sweeping, setSweeping] = useState(false)
  const [stage, setStage] = useState('all')

  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '无管道数据'} onRetry={query.reload} />
  const extras = query.data[0]
  const shownDead = stage === 'all' ? deadLetters : deadLetters.filter((d) => d.stage === stage)

  const deadCols: Column<(typeof deadLetters)[number]>[] = [
    { key: 'url', header: '失败 URL / 来源', render: (d) => <div><strong className="mono text-xs">{d.url}</strong><div className="muted text-2xs">{d.source} · {d.stage}</div></div> },
    { key: 'error', header: '错误码', render: (d) => <Badge tone="critical">{d.error_code}</Badge> },
    { key: 'attempts', header: '重试次数', render: (d) => <span className="mono">{d.attempts}</span>, sortValue: (d) => d.attempts, align: 'center' },
    { key: 'last', header: '最近失败', render: (d) => <span className="mono text-xs">{formatDateTime(d.last_failed_at)}</span> },
    { key: 'op', header: '操作', render: (d) => <Button size="sm" variant="outline" onClick={() => { setDeadLetters((prev) => prev.filter((x) => x.id !== d.id)); toast({ title: '已重新排入演示队列', description: `${d.id} 已从死信列表移除（仅内存状态，未请求后端）`, tone: 'success', actionLabel: '撤销', onAction: () => setDeadLetters((prev) => [...prev, d]) }) }}>重新入队</Button> },
  ]

  return (
    <GateBoundary gate="secnews" title="采集管道">
      <div className="page-stack">
        <PageHeader eyebrow="资讯雷达 / SecNews 管道" title="采集与知识流水线" description="追踪 URL 从进入队列到全文抽取、质量门禁与知识入库的五阶段流动，以及死信与 token 成本。" breadcrumbs={[{ label: '资讯雷达', to: '/' }, { label: '采集管道' }]} actions={<Button variant="primary" leadingIcon="refresh" loading={sweeping} loadingLabel="正在提交巡检…" onClick={() => { setSweeping(true); window.setTimeout(() => { setSweeping(false); toast({ title: '书签存活巡检请求已预览', description: '演示环境未向外部站点发送探活请求（POST /api/kl/liveness/sweep 未调用）。', tone: 'info' }) }, 600) }}>书签存活巡检</Button>} />
        {!featureGates.secnews ? <Alert tone="critical" title="secnews 扩展关闭">后端冷启动将不会注册 /api/kl 路由（404）。</Alert> : null}
        <div className="grid grid--5 pipeline-funnel-cards">
          {extras.pipelineStages.map((s, index) => (
            <Card key={s.key} tone={index === 4 ? 'accent' : 'default'} padding="sm">
              <div className="stack stack--sm">
                <div className="split"><span className="muted text-xs">0{index + 1} · {s.label}</span><Icon name="arrow-right" size={14} className="muted" /></div>
                <strong className="pipeline-big-num mono">{s.count.toLocaleString()}</strong>
                <Progress value={s.rate} showValue={false} size="sm" tone={index >= 3 ? 'accent' : 'info'} />
                <div className="split text-2xs muted"><span>留存 {s.rate}%</span><span className="mono">均值 {s.avg_ms}ms</span></div>
                <p className="text-2xs secondary">{s.note}</p>
              </div>
            </Card>
          ))}
        </div>
        <div className="grid grid--3">
          <Card title="书签与链接存活" subtitle="最近一轮巡检样本">
            <ThreatDonut centerLabel="链接样本" totalLabel="1,240" segments={[{ label: '正常可达', value: 1098, tone: 'accent' }, { label: '跳转迁移', value: 74, tone: 'info' }, { label: '失效死链', value: 46, tone: 'critical' }, { label: '超时待复检', value: 22, tone: 'warning' }]} />
          </Card>
          <Card title="调度与队列" subtitle="相关任务最近状态" flush>
            <div className="job-mini-list">
              {query.data[1].filter((j) => ['job-collect', 'job-quality', 'job-ner', 'job-intel-gate'].includes(j.id)).map((j) => (
                <div key={j.id} className="job-mini-row"><div><strong>{j.name}</strong><span className="mono muted">{j.schedule}</span></div><StatusBadge status={j.last_status} /></div>
              ))}
            </div>
          </Card>
          <Card title="Token 预算台账" subtitle="按模型场景统计今日消耗">
            <div className="stack stack--sm">
              {extras.tokenLedger.map((t) => <Progress key={t.id} label={`${t.scope} · ¥${t.cost_cny}`} value={(t.used_tokens / t.budget_tokens) * 100} tone={t.status === 'warning' ? 'warning' : 'accent'} size="sm" />)}
            </div>
          </Card>
        </div>
        <Card title="死信队列" subtitle="超过最大重试次数后进入隔离区，人工确认原因后再决定是否重放" flush actions={<SelectField aria-label="按失败阶段筛选" value={stage} onChange={(e) => setStage(e.target.value)} options={[{ value: 'all', label: '全部阶段' }, { value: 'fulltext_extract', label: '正文抽取' }, { value: 'pdf_parse', label: 'PDF 解析' }, { value: 'http_fetch', label: 'HTTP 抓取' }, { value: 'quality_l1', label: '质量适配' }]} />}>
          <DataTable columns={deadCols} rows={shownDead} rowKey="id" caption="死信队列" />
        </Card>
      </div>
    </GateBoundary>
  )
}

export function SecNewsPipelinePage() {
  return <ScenarioBoundary layout="table"><PipelineContent /></ScenarioBoundary>
}

function AnalyticsContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  const [tab, setTab] = useState<'cve' | 'attack' | 'compliance'>('cve')
  const [framework, setFramework] = useState('等保 2.0 三级')
  const [controlDetail, setControlDetail] = useState<ComplianceRow | null>(null)

  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '无分析样本'} onRetry={query.reload} />
  const extras = query.data
  const rows = extras.complianceByFramework[framework] ?? []

  const cveCols: Column<(typeof extras.cveList)[number]>[] = [
    { key: 'id', header: '编号（示例）', render: (c) => <strong className="mono">{c.id}</strong>, sortValue: (c) => c.id },
    { key: 'product', header: '受影响产品', render: (c) => c.product },
    { key: 'severity', header: '严重度', render: (c) => <RiskBadge level={c.severity} />, sortValue: (c) => c.cvss },
    { key: 'cvss', header: 'CVSS', render: (c) => <strong className="mono">{c.cvss.toFixed(1)}</strong>, sortValue: (c) => c.cvss, align: 'right' },
    { key: 'epss', header: 'EPSS', render: (c) => <span className="mono">{(c.epss * 100).toFixed(1)}%</span>, sortValue: (c) => c.epss, align: 'right' },
    { key: 'kev', header: '在野目录', render: (c) => c.kev ? <Badge tone="critical">在野样本</Badge> : <Badge tone="neutral">未列入样本</Badge> },
    { key: 'status', header: '处置参考', render: (c) => <span className="muted">{c.status}</span> },
  ]

  const complianceCols: Column<(typeof rows)[number]>[] = [
    { key: 'control_id', header: '控制项', render: (c) => <code className="mono">{c.control_id}</code>, sortValue: (c) => c.control_id },
    { key: 'title', header: '控制要求', render: (c) => <strong>{c.title}</strong> },
    { key: 'coverage', header: '符合度', render: (c) => <StatusBadge status={c.coverage === 'compliant' ? 'healthy' : c.coverage === 'partial' ? 'warning' : c.coverage === 'gap' ? 'failed' : 'paused'} label={c.coverage === 'compliant' ? '已满足' : c.coverage === 'partial' ? '部分满足' : c.coverage === 'gap' ? '存在缺口' : '不适用'} /> },
    { key: 'evidence', header: '证据数', render: (c) => <span className="mono">{c.evidence_count}</span>, align: 'right', sortValue: (c) => c.evidence_count },
    { key: 'owner', header: '责任团队', render: (c) => c.owner },
  ]

  return (
    <div className="page-stack">
      <PageHeader eyebrow="资讯雷达 / 安全分析" title="安全态势与攻击面分析" description="汇聚 CVE 热度、ATT&CK 技战术映射与合规控制矩阵。生产 API 分别为 /api/cve/*、/api/compliance/*、/api/security/*。" breadcrumbs={[{ label: '资讯雷达', to: '/' }, { label: '安全态势分析' }]} actions={<RouterButton to="/action" variant="primary" trailingIcon="arrow-right">将缺口带入行动</RouterButton>} />
      <Tabs ariaLabel="分析视图" value={tab} onChange={setTab} items={[{ value: 'cve', label: 'CVE 热度与在野利用', icon: 'flame' }, { value: 'attack', label: 'ATT&CK 技战术映射', icon: 'grid' }, { value: 'compliance', label: '合规矩阵', icon: 'file-check' }]} />

      {tab === 'cve' ? (
        <>
          <div className="grid grid--4">
            <MetricCard label="7 日新增 CVE 样本" value="184" delta="+12 较上周" trendTone="neutral" icon="layers" />
            <MetricCard label="CVSS ≥ 9.0" value="23" delta="其中 6 条在野观察" trendTone="bad" tone="critical" icon="flame" />
            <MetricCard label="EPSS ≥ 0.5" value="19" note="概率阈值演示口径" icon="activity" />
            <MetricCard label="ATT&CK 自动映射率" value="86.4%" delta="+4.2%" trendTone="good" tone="accent" icon="network" />
          </div>
          <div className="grid grid--7-5">
            <Card title="威胁信号与核验趋势" subtitle="最近 7 天采集与跨源核验对比"><SignalTrendChart data={TREND_SERIES} /></Card>
            <Card title="漏洞严重度构成" subtitle="静态风险分级分布"><ThreatDonut centerLabel="漏洞样本" segments={[{ label: '严重', value: 23, tone: 'critical' }, { label: '高危', value: 67, tone: 'high' }, { label: '中危', value: 74, tone: 'warning' }, { label: '低危', value: 20, tone: 'info' }]} /></Card>
          </div>
          <Card title="重点 CVE 观察列表" subtitle="CVE 编号与产品映射均为演示虚构，不对应真实漏洞库" flush><DataTable columns={cveCols} rows={extras.cveList} rowKey="id" caption="CVE 观察列表" /></Card>
        </>
      ) : null}

      {tab === 'attack' ? (
        <>
          <div className="grid grid--7-5">
            <Card title="ATT&CK 战术 × 时间热度矩阵" subtitle="支持悬停读数与键盘聚焦" flush padding="md"><TechniqueHeatmap rows={ANALYTICS_HEATMAP.rows} columns={ANALYTICS_HEATMAP.columns} /></Card>
            <Card title="检测规则覆盖度" subtitle="覆盖强度与盲区提示">
              <div className="stack stack--sm">
                <Progress label="T1195 供应链妥协" value={86} tone="accent" />
                <Progress label="T1190 利用公开应用" value={91} tone="accent" />
                <Progress label="T1078 有效账户" value={74} tone="warning" />
                <Progress label="T1053 计划任务" value={62} tone="warning" />
                <Progress label="T1550 凭证替代" value={41} tone="critical" />
              </div>
            </Card>
          </div>
          <Card title="高优先技战术缺口" subtitle="依据近期情报频次与内部覆盖度差值排序">
            <div className="grid grid--3">
              {[
                { id: 'T1550', name: '替代身份与凭证', gap: '覆盖率仅 41%，域内 Kerberos 异常票据缺乏稳定基线', priority: 'P1' },
                { id: 'T1053.005', name: 'Windows 计划任务', gap: '正常运维批处理误报偏高，需要补充父进程签名白名单', priority: 'P1' },
                { id: 'T1195.002', name: '供应链软件投毒', gap: '已有规则但仅覆盖 npm，尚未扩展到 PyPI 与容器基础镜像', priority: 'P2' },
              ].map((g) => (
                <div key={g.id} className="gap-card">
                  <div className="split"><code className="mono accent-text">{g.id}</code><Badge tone="warning">{g.priority}</Badge></div>
                  <h4>{g.name}</h4><p className="muted text-xs">{g.gap}</p>
                  <Button size="sm" variant="outline" onClick={() => toast({ title: `已将 ${g.id} 缺口加入行动草稿预览`, description: '未自动创建立项，仍需在工作台人工审批。', tone: 'info' })}>带入行动草稿</Button>
                </div>
              ))}
            </div>
          </Card>
        </>
      ) : null}

      {tab === 'compliance' ? (
        <Card
          title="合规控制覆盖矩阵"
          subtitle="点击任意行查看责任团队、证据数量与差距说明；正式合规结论须以正式标准文本和审计证据为准"
          flush
          actions={<SelectField aria-label="选择合规框架" value={framework} onChange={(e) => setFramework(e.target.value)} options={Object.keys(extras.complianceByFramework).map((k) => ({ value: k, label: k }))} />}
        >
          <DataTable columns={complianceCols} rows={rows} rowKey="control_id" caption={`${framework} 合规矩阵`} onRowClick={(row) => setControlDetail(row)} />
        </Card>
      ) : null}

      <Drawer open={Boolean(controlDetail)} onClose={() => setControlDetail(null)} title="控制项证据详情" description={controlDetail ? `${framework} · ${controlDetail.control_id}` : undefined} footer={<><Button variant="ghost" onClick={() => setControlDetail(null)}>关闭</Button><RouterButton to="/cases/case-004" variant="primary">查看关联合规案件</RouterButton></>}>
        {controlDetail ? (
          <div className="stack">
            <h3 className="drawer-article-title">{controlDetail.title}</h3>
            <KeyValueList columns={2} items={[{ label: '符合状态', value: controlDetail.coverage }, { label: '证据数量', value: `${controlDetail.evidence_count} 份`, mono: true }, { label: '责任团队', value: controlDetail.owner }, { label: '复核周期', value: '每季度 + 重大变更触发', mono: true }]} />
            <div className="quote-panel"><strong>当前差距说明</strong><p>{controlDetail.note}</p></div>
            <EvidenceLayerBadge layer="fact" />
            <p className="secondary text-xs">证据来源示例：集中日志平台策略快照、防火墙规则导出哈希、近季度变更审批工单 #CHG-2026-1248。</p>
            <code className="mono text-2xs muted">引用哈希：{shortHash('sha256:77a91c04de02b88931')}</code>
          </div>
        ) : null}
      </Drawer>
    </div>
  )
}

export function SecNewsAnalyticsPage() {
  return <ScenarioBoundary layout="cards"><AnalyticsContent /></ScenarioBoundary>
}
