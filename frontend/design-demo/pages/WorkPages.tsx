import { useDeferredValue, useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Badge, Progress, StatusBadge, Tag, ConfidenceMeter } from '../components/ui/Status'
import { Button, RouterButton } from '../components/ui/Actions'
import { SearchInput, SelectField, Tabs, TextAreaField, TextField } from '../components/ui/Inputs'
import { Card, DataTable, Disclosure, KeyValueList, MetricCard, PageHeader, SectionHeader, Steps, Timeline, type Column } from '../components/ui/DataDisplay'
import { Alert, EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Modal } from '../components/ui/Overlays'
import { Icon } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { SignalTrendChart, ThreatDonut } from '../components/charts/Charts'
import {
  ApiEnvelopeInspector, CaseSummaryCard, EvidenceLayerBadge, EvidenceQuoteList,
  FlowStepper, MarkdownBody, PermissionHint,
} from '../components/patterns/WorkbenchPatterns'
import { ScenarioBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import { useDataSource } from '../services/useDataSource'
import type {
  Action, AdviceDraft, Artifact, Case, CaseAggregate, DashboardExtras, Judgment, Run, SlaRow,
} from '../services/contracts'
import { TREND_SERIES } from '../mocks/intelFixtures'
import { formatDateTime, shortHash } from '../lib/format'

type SectionKey = 'overview' | 'evidence' | 'knowledge' | 'judgments' | 'actions'

function WorkbenchContent() {
  const source = useDataSource()
  const navigate = useNavigate()
  const { toast } = useToast()
  const { resetVersion, featureGates } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const tabParam = searchParams.get('tab')
  const tab: 'brief' | 'action' = tabParam === 'action' ? 'action' : 'brief'
  const setTab = (next: 'brief' | 'action') => {
    const nextParams = new URLSearchParams(searchParams)
    nextParams.set('tab', next)
    setSearchParams(nextParams, { replace: false })
  }

  const query = useAsyncData(async () => {
    const [brief, funnel, sla, advice, runs, cases, artifacts, kpiItems] = await Promise.all([
      source.getWorkflowBrief(),
      source.getWorkflowFunnel(),
      source.getSlaRows(),
      source.listAdvice(),
      source.listRuns(),
      source.listCases(),
      source.listArtifacts(),
      source.listKnowledgeItems(),
    ])
    const flows = await Promise.all(advice.items.map((item) => source.getAdviceFlow(item.id)))
    return { brief, funnel, sla, advice, runs, cases, artifacts, knowledge: kpiItems, flows }
  }, [source, resetVersion])

  const [selectedAdviceId, setSelectedAdviceId] = useState('adv-101')
  const [flowOverrides, setFlowOverrides] = useState<Record<string, NonNullable<Awaited<ReturnType<typeof source.getAdviceFlow>>>['steps']>>({})
  const [adviceStatusOverrides, setAdviceStatusOverrides] = useState<Record<string, AdviceDraft['status']>>({})
  const [flowBusy, setFlowBusy] = useState(false)
  const [runningBrief, setRunningBrief] = useState(false)

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '工作台数据缺失'} onRetry={query.reload} />
  const data = query.data
  const selectedAdvice = data.advice.items.find((a) => a.id === selectedAdviceId) ?? data.advice.items[0]
  const flowSteps = flowOverrides[selectedAdvice.id]
    ?? data.flows.find((f) => f?.advice_id === selectedAdvice.id)?.steps
    ?? [
      { n: 1, key: 'adopt' as const, label: '采纳建议', status: 'ready' as const, detail: '等待人工采纳' },
      { n: 2, key: 'case' as const, label: '立项', status: 'pending' as const, detail: '前置完成后开放' },
      { n: 3, key: 'judgment' as const, label: '判断', status: 'pending' as const, detail: '前置完成后开放' },
      { n: 4, key: 'action' as const, label: '行动', status: 'pending' as const, detail: '前置完成后开放' },
      { n: 5, key: 'run' as const, label: 'Run', status: 'pending' as const, detail: '需真实执行器' },
      { n: 6, key: 'plan' as const, label: '计划', status: 'pending' as const, detail: '前置完成后开放' },
    ]

  const effectiveAdvice = data.advice.items.map((item) => adviceStatusOverrides[item.id] ? { ...item, status: adviceStatusOverrides[item.id] } : item)
  const pendingAdvice = effectiveAdvice.filter((a) => a.status === 'draft')

  const advanceFlow = async () => {
    setFlowBusy(true)
    const result = await source.advanceAdviceFlow(selectedAdvice.id)
    setFlowBusy(false)
    if (!result) { toast({ title: '流程不存在', tone: 'critical' }); return }
    setFlowOverrides((prev) => ({ ...prev, [selectedAdvice.id]: result.flow.steps }))
    toast({ title: result.advanced ? '步骤已在演示会话推进' : '停在安全闸前', description: result.message, tone: result.advanced ? 'success' : 'warning', durationMs: 5200 })
  }

  const changeAdviceStatus = async (item: AdviceDraft, status: AdviceDraft['status']) => {
    const previous = item.status
    const updated = await source.setAdviceStatus(item.id, status)
    if (!updated) { toast({ title: '状态更新失败（演示）', description: '数据源未找到该建议。', tone: 'critical' }); return }
    setAdviceStatusOverrides((prev) => ({ ...prev, [item.id]: status }))
    toast({
      title: status === 'confirmed' ? '建议已确认（会话内）' : status === 'dismissed' ? '建议已忽略（会话内）' : '状态已恢复',
      description: '未写入后端 advice 表。',
      tone: status === 'confirmed' ? 'success' : 'info',
      actionLabel: '撤销',
      durationMs: 5000,
      onAction: () => {
        void source.setAdviceStatus(item.id, previous).then(() => {
          setAdviceStatusOverrides((prev) => ({ ...prev, [item.id]: previous }))
        })
      },
    })
  }

  const slaCols: Column<SlaRow>[] = [
    { key: 'title', header: 'SLA 事项', render: (s) => <Link to={`/cases/${s.tracked_ref}`} className="strong-link">{s.title}</Link>, sortValue: (s) => s.title },
    { key: 'type', header: '类型', render: (s) => <Badge tone={s.sla_type === 'vuln_fix' ? 'critical' : 'info'}>{s.sla_type === 'vuln_fix' ? '漏洞修复' : s.sla_type === 'obligation_deadline' ? '合规期限' : '建议到期'}</Badge> },
    { key: 'due', header: '截止时间', render: (s) => <span className="mono text-xs">{formatDateTime(s.due_at)}</span>, sortValue: (s) => s.due_at },
    { key: 'status', header: '状态', render: (s) => <StatusBadge status={s.status === 'active' ? 'active' : s.status} /> },
  ]

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="工作台 / 三内核协同"
        title="把今天的信号，推进成有回执的行动"
        description="知识与行动共用一条可追溯链：采纳建议 → 立项 → 发布判断 → 审批行动 → 执行 Run → 核验产物。每一步都有人工闸。"
        breadcrumbs={[{ label: '工作台', to: '/work' }]}
        actions={<><Button variant="primary" leadingIcon="spark" loading={runningBrief} loadingLabel="正在汇总静态样本…" onClick={() => { setRunningBrief(true); window.setTimeout(() => { setRunningBrief(false); toast({ title: '今日简报汇总预览完成', description: '演示使用静态简报样本，未调用 LLM 或生成接口。', tone: 'success' }) }, 650) }}>运行分析</Button><RouterButton to="/action/console" variant="outline" trailingIcon="arrow-right">进入指挥台</RouterButton></>}
        meta={<><Badge tone="accent">三内核口径 K1 · K2 · K3</Badge><span>简报日期 {data.brief.brief_date} · 第 {data.brief.period_no} 期</span></>}
      />

      <div className="grid grid--3 today-priorities">
        <Link to="/action?status=open" className="priority-tile">
          <span className="priority-tile__num mono">01</span><div><span className="eyebrow-sm">待研判</span><strong>{data.cases.items.filter((c) => c.status === 'open').length} 个开放案件</strong><p>优先处理 2 个 P0 边界与身份信号</p></div><Icon name="arrow-up-right" size={18} />
        </Link>
        <Link to="/action" className="priority-tile priority-tile--accent">
          <span className="priority-tile__num mono">02</span><div><span className="eyebrow-sm">待审批</span><strong>{pendingAdvice.length} 份行动建议草稿</strong><p>高匹配建议已备好证据引用</p></div><Icon name="arrow-up-right" size={18} />
        </Link>
        <Link to="/knowledge/v1" className="priority-tile">
          <span className="priority-tile__num mono">03</span><div><span className="eyebrow-sm">待复用</span><strong>3 份匹配处置手册</strong><p>最高匹配度 0.91，含前置条件差异</p></div><Icon name="arrow-up-right" size={18} />
        </Link>
      </div>

      <div className="grid grid--4">
        <MetricCard label="K1 · 情报到知识转化" value="21.6%" delta="本周已发布 76 条" trendTone="good" tone="accent" note="published / confirmed_intel" onClick={() => navigate('/knowledge')} />
        <MetricCard label="K2 · 有回执的行动" value="78.4%" delta="Run 产物三件套齐全" trendTone="good" note="receipt_complete / runs" onClick={() => navigate('/action/overview')} />
        <MetricCard label="K3 · 知识采用回流" value="6" unit="次" delta="30 天内明确采纳" trendTone="neutral" note="v1_knowledge_adoptions" onClick={() => navigate('/knowledge/v1')} />
        <MetricCard label="逾期 SLA" value="1" unit="项" tone="critical" delta="CI/CD 令牌轮换已超时" trendTone="bad" onClick={() => navigate('/action/overview')} />
      </div>

      <div className="split work-tabs-row">
        <Tabs ariaLabel="工作台视图" value={tab} onChange={setTab} items={[{ value: 'brief', label: '今日简报', icon: 'file', count: 1 }, { value: 'action', label: '本周行动', icon: 'briefcase', count: data.sla.length }]} />
        <span className="muted text-xs">URL 状态同步：?tab={tab}</span>
      </div>

      {tab === 'brief' ? (
        <div className="stack stack--lg">
          <Card title="今日 AI 简报（静态样本）" subtitle="来源 WorkflowBrief.body_md · 仅作信息组织，不替代原文证据" actions={<EvidenceLayerBadge layer="inference" />}>
            <MarkdownBody text={data.brief.body_md} />
            <div className="brief-stat-strip">
              {Object.entries(data.brief.stats).map(([k, v]) => <div key={k}><span className="mono muted">{k}</span><strong className="mono">{String(v)}</strong></div>)}
            </div>
          </Card>

          <Card title="四步工作流漏斗" subtitle={`统计窗口 ${data.funnel.window_days} 天 · intel_total = ${data.funnel.intel_total}`} flush>
            <div className="funnel-grid">
              {data.funnel.stages.map((stage, i) => (
                <div key={stage.to} className="funnel-step-card">
                  <div className="split"><Badge tone={i === 3 ? 'accent' : 'neutral'}>0{i + 1}</Badge><span className="mono text-xs muted">{(stage.rate ?? 0) * 100 < 0 ? 0 : ((stage.rate ?? 0) * 100).toFixed(1)}%</span></div>
                  <strong className="funnel-step-label">{stage.label}</strong>
                  <div className="funnel-numbers mono"><span>{stage.numerator}</span><small>/ {stage.denominator}</small></div>
                  <Progress value={(stage.rate ?? 0) * 100} showValue={false} size="sm" tone={i === 3 ? 'accent' : 'info'} />
                  <p className="muted text-2xs">{stage.note}</p>
                </div>
              ))}
            </div>
          </Card>

          <div className="grid grid--4-8">
            <Card title="选择一份建议走六步审批" subtitle="切换建议查看各自 FlowState" flush>
              <div className="advice-select-list" role="listbox" aria-label="建议草稿列表">
                {data.advice.items.map((advice) => (
                  <button key={advice.id} type="button" role="option" aria-selected={selectedAdvice.id === advice.id} className={`advice-select-item ${selectedAdvice.id === advice.id ? 'is-selected' : ''}`} onClick={() => setSelectedAdviceId(advice.id)}>
                    <div className="split"><Badge tone={advice.advice_type === 'emergency' ? 'critical' : advice.advice_type === 'protection' ? 'accent' : 'info'}>{advice.advice_type}</Badge><span className="mono text-xs">{(advice.match_score * 100).toFixed(0)}%</span></div>
                    <strong>{advice.body.items[0]}</strong>
                    <span className="muted text-2xs">{advice.provider ?? '旁路未标注 provider'} · {advice.id}</span>
                  </button>
                ))}
              </div>
            </Card>
            <div className="stack">
              <Card title="一屏六步审批" subtitle={`advice_id=${selectedAdvice.id} · case_id=${selectedAdvice.case_id ?? '未创建'}`} actions={<EvidenceLayerBadge layer="decision" />}>
                <FlowStepper steps={flowSteps} busy={flowBusy} onAdvance={advanceFlow} />
              </Card>
              <Card title={selectedAdvice.body.items[0]} subtitle="建议正文 items / rationale / notice（与 AdviceDraft.body 同形状）" footer={<PermissionHint allowed={selectedAdvice.allowed_actions} />}>
                <ul className="plain-list action-bullets">{selectedAdvice.body.items.map((text) => <li key={text}><Icon name="check-circle" size={15} /><span>{text}</span></li>)}</ul>
                {selectedAdvice.body.rationale ? <p className="secondary text-xs mt-sm"><strong>理由：</strong>{selectedAdvice.body.rationale}</p> : null}
                {selectedAdvice.body.notice ? <Alert tone="warning" title="风险标注" >{selectedAdvice.body.notice}</Alert> : null}
                {selectedAdvice.low_relevance ? <Badge tone="warning">低相关 · low_relevance=1</Badge> : null}
                <div className="cluster mt-sm">
                  {selectedAdvice.allowed_actions.includes('confirm') ? <Button size="sm" variant="primary" onClick={() => changeAdviceStatus(selectedAdvice, 'confirmed')}>确认建议</Button> : null}
                  {selectedAdvice.allowed_actions.includes('dismiss') ? <Button size="sm" variant="ghost" onClick={() => changeAdviceStatus(selectedAdvice, 'dismissed')}>忽略</Button> : null}
                  {selectedAdvice.case_id ? <RouterButton to={`/cases/${selectedAdvice.case_id}`} size="sm" variant="outline" trailingIcon="arrow-right">打开关联案件</RouterButton> : null}
                </div>
              </Card>
            </div>
          </div>
          {!featureGates.agent_engine ? <Alert tone="critical" title="agent_engine 已关闭">执行链 Run 派发功能不可用；此处仅展示已有回执与人工审批流。</Alert> : null}
        </div>
      ) : (
        <div className="page-stack">
          <div className="grid grid--4">
            {[
              { label: '证据完整性', value: '94.2%', note: '引用带 hash + quote' },
              { label: '审批前拦截', value: '17 次', note: '计划未批准不进入 Run' },
              { label: '回执完整率', value: '78.4%', note: 'Run / Artifact / Receipt' },
              { label: 'K3 复用命中', value: '63.6%', note: '采用候选后给出决策' },
            ].map((item, i) => <MetricCard key={item.label} label={`能力验证 · ${item.label}`} value={item.value} note={item.note} icon={i === 0 ? 'file-check' : i === 1 ? 'lock' : i === 2 ? 'check-circle' : 'layers'} tone={i === 2 ? 'accent' : 'neutral'} />)}
          </div>
          <Card title="SLA 队列" subtitle="跨案件期限统一排序；状态与 /api/v1/workflow/slas 对齐" flush><DataTable columns={slaCols} rows={data.sla} rowKey="id" caption="本周 SLA 队列" /></Card>
          <Card title="本周建议队列" subtitle="确认、忽略操作带 5 秒撤销；全部仅驻会话内存" flush>
            <div className="p-md">
              <div className="grid grid--2">
                {effectiveAdvice.map((advice) => (
                  <div key={advice.id} className="advice-mini-card">
                    <div className="split"><Badge tone={advice.advice_type === 'emergency' ? 'critical' : 'accent'}>{advice.advice_type}</Badge><StatusBadge status={advice.status} /></div>
                    <strong>{advice.body.items[0]}</strong>
                    <p className="muted text-xs">{advice.body.rationale}</p>
                    <ConfidenceMeter value={Math.round(advice.match_score * 100)} />
                    <div className="cluster">
                      {advice.allowed_actions.includes('confirm') ? <Button size="sm" variant="soft" onClick={() => changeAdviceStatus(advice, 'confirmed')}>确认</Button> : null}
                      {advice.allowed_actions.includes('dismiss') ? <Button size="sm" variant="ghost" onClick={() => changeAdviceStatus(advice, 'dismissed')}>忽略</Button> : null}
                      <Button size="sm" variant="outline" onClick={() => { setSelectedAdviceId(advice.id); setTab('brief') }}>查看六步流</Button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Card>
          <Card title="已挡条目与抑制规则" subtitle="低匹配 / 主动忽略后命中 suppression 的样本" flush>
            <div className="p-md stack stack--sm">
              <div className="suppression-row"><div><strong>低相关词面匹配（match_score 0.42）</strong><p className="muted text-xs">0.3 ≤ score &lt; 0.5 区间允许生成草稿但标记 low_relevance=1，不自动升级。</p></div><Badge tone="warning">压制自动升级</Badge></div>
              <div className="suppression-row"><div><strong>用户点击「我不同意」后的同类推送抑制</strong><p className="muted text-xs">suppression 在生成前回读；支持回转且保留历史审计行。</p></div><Button size="sm" variant="ghost" onClick={() => toast({ title: '抑制回转预览', description: '演示中未写入 advice_suppressions 表。', tone: 'info' })}>预览回转</Button></div>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}

export function WorkbenchPage() {
  return <ScenarioBoundary layout="detail" emptyTitle="当前工作台没有待办样本"><WorkbenchContent /></ScenarioBoundary>
}

function ActionQueueContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialStatus = searchParams.get('status') ?? 'all'
  const [statusFilter, setStatusFilter] = useState(initialStatus)
  const [priority, setPriority] = useState('all')
  const [search, setSearch] = useState('')
  const deferredSearch = useDeferredValue(search)
  const query = useAsyncData(() => Promise.all([source.listCases(), source.listActions(), source.listAdvice(), source.listIntelCandidates()]), [source, resetVersion])
  const [caseList, setCaseList] = useState<Case[]>([])
  const [adviceList, setAdviceList] = useState<AdviceDraft[]>([])
  const [closeTarget, setCloseTarget] = useState<Case | null>(null)
  const [closeReason, setCloseReason] = useState('')
  const [closeError, setCloseError] = useState<string | undefined>()
  const [inboxTab, setInboxTab] = useState<'advice' | 'candidates'>('advice')

  useEffect(() => {
    if (query.data) { setCaseList(query.data[0].items); setAdviceList(query.data[2].items) }
  }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '行动队列加载失败'} onRetry={query.reload} />

  const filteredCases = caseList.filter((c) => {
    if (statusFilter !== 'all' && c.status !== statusFilter) return false
    if (priority !== 'all' && c.priority !== priority) return false
    if (deferredSearch && !`${c.title} ${c.question}`.toLowerCase().includes(deferredSearch.toLowerCase())) return false
    return true
  })

  const submitClose = async () => {
    if (!closeTarget) return
    if (!closeReason.trim()) { setCloseError('关闭案件必须填写原因（reason 为必填审计字段）'); return }
    const updated = await source.transitionCase(closeTarget.id, 'close')
    if (!updated) { setCloseError('当前 Case 的 allowed_actions 不允许 close'); return }
    updated.reason = closeReason.trim()
    setCaseList((prev) => prev.map((c) => c.id === updated.id ? updated : c))
    toast({ title: '案件已在会话内关闭', description: `${updated.id} · ${closeReason.trim()}`, tone: 'success' })
    setCloseTarget(null)
  }

  return (
    <div className="page-stack">
      <PageHeader eyebrow="工作台 / 行动域" title="今日行动队列" description="所有开放、进行中和已阻塞案件在同一队列可见；审批收件箱与情报准入并列，写操作遵循 allowed_actions。" breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '行动队列' }]} actions={<><RouterButton to="/action/overview" variant="outline">执行总览</RouterButton><RouterButton to="/action/console" variant="primary" trailingIcon="arrow-right">进入指挥台</RouterButton></>} />

      <div className="grid grid--4">
        <MetricCard label="开放案件" value={caseList.filter((c) => c.status === 'open').length} icon="flag" note="含 P0 / P1 优先级" />
        <MetricCard label="进行中" value={caseList.filter((c) => c.status === 'in_progress').length} icon="activity" tone="accent" note="正在收集与核验证据" />
        <MetricCard label="已阻塞（含在总览）" value={caseList.filter((c) => c.status === 'blocked').length} icon="lock" tone="warning" note="授权闸未过不伪造推进" />
        <MetricCard label="待审建议" value={adviceList.filter((a) => a.status === 'draft').length} icon="file-search" note={`计划行动 ${query.data[1].items.filter((a) => a.status === 'planned').length} 条`} />
      </div>

      <section className="surface-panel stack" aria-label="案件筛选">
        <div className="filter-toolbar">
          <div className="cluster">
            <SearchInput value={search} onChange={(e) => setSearch(e.target.value)} onClear={() => setSearch('')} placeholder="搜索案件问题、目标或标签…" containerClassName="case-filter-search" />
            <SelectField aria-label="优先级筛选" value={priority} onChange={(e) => setPriority(e.target.value)} options={[{ value: 'all', label: '全部优先级' }, { value: 'p0', label: 'P0 紧急' }, { value: 'p1', label: 'P1 高' }, { value: 'p2', label: 'P2 常规' }]} />
          </div>
          <div className="tabs-inline-compact">
            <Tabs ariaLabel="案件状态筛选" value={statusFilter} onChange={(v) => { setStatusFilter(v); const p = new URLSearchParams(searchParams); if (v === 'all') p.delete('status'); else p.set('status', v); setSearchParams(p, { replace: true }) }} items={[{ value: 'all', label: '全部' }, { value: 'open', label: '开放' }, { value: 'in_progress', label: '进行中' }, { value: 'blocked', label: '阻塞' }, { value: 'closed', label: '已关闭' }]} />
          </div>
        </div>
      </section>

      <div className="grid grid--7-5">
        <section className="stack" aria-label="案件列表">
          <SectionHeader title="案件队列" subtitle="CaseQueuePanel 已常驻挂载，不再只显示前 8 条而漏掉 blocked" count={filteredCases.length} />
          {filteredCases.length === 0 ? (
            <div className="surface-panel"><EmptyState icon="filter" title="没有符合筛选条件的案件" description="清除状态或关键词筛选以查看完整队列。" action={<Button variant="outline" onClick={() => { setStatusFilter('all'); setPriority('all'); setSearch('') }}>清除筛选</Button>} /></div>
          ) : filteredCases.map((c) => (
            <CaseSummaryCard
              key={c.id}
              item={c}
              extraAction={(c.allowed_actions ?? []).includes('close') ? <Button size="sm" variant="ghost" onClick={() => { setCloseTarget(c); setCloseReason(''); setCloseError(undefined) }}>关闭</Button> : (c.allowed_actions ?? []).includes('reopen') ? <Button size="sm" variant="soft" onClick={async () => { const u = await source.transitionCase(c.id, 'reopen'); if (u) { setCaseList((prev) => prev.map((x) => x.id === u.id ? u : x)); toast({ title: '案件已重新打开（会话内）', tone: 'success' }) } }}>重开</Button> : undefined}
            />
          ))}
        </section>

        <aside className="stack">
          <Card title="审批收件箱" subtitle="建议草稿与情报准入统一收件" flush actions={<Badge tone="warning">{adviceList.filter((a) => a.status === 'draft').length}</Badge>}>
            <div className="p-md stack">
              <Tabs ariaLabel="收件箱类型" value={inboxTab} onChange={setInboxTab} items={[{ value: 'advice', label: '行动建议' }, { value: 'candidates', label: '情报准入' }]} />
              {inboxTab === 'advice' ? adviceList.map((advice) => (
                <div key={advice.id} className="inbox-card">
                  <div className="split"><StatusBadge status={advice.status} /><span className="mono muted">匹配 {Math.round(advice.match_score * 100)}%</span></div>
                  <strong>{advice.body.items[0]}</strong>
                  <p className="muted text-xs">{advice.body.rationale}</p>
                  <div className="cluster">
                    {advice.allowed_actions.includes('confirm') ? <Button size="sm" variant="primary" onClick={async () => { const u = await source.setAdviceStatus(advice.id, 'confirmed'); if (u) setAdviceList((prev) => prev.map((x) => x.id === u.id ? u : x)) }}>确认</Button> : null}
                    {advice.allowed_actions.includes('adopt') ? <RouterButton to="/work?tab=brief" size="sm" variant="soft">六步采纳</RouterButton> : null}
                    {advice.allowed_actions.includes('dismiss') ? <Button size="sm" variant="ghost" onClick={async () => { const u = await source.setAdviceStatus(advice.id, 'dismissed'); if (u) setAdviceList((prev) => prev.map((x) => x.id === u.id ? u : x)); toast({ title: '已忽略该建议（会话内）', tone: 'info' }) }}>忽略</Button> : null}
                  </div>
                </div>
              )) : (
                <div className="stack stack--sm">
                  {query.data[3].slice(0, 4).map((item) => <div key={item.id} className="inbox-card"><StatusBadge status={item.gate_status === 'allowed' ? 'healthy' : 'warning'} label={item.gate_status} /><strong>{item.title}</strong><RouterButton to="/" size="sm" variant="outline" trailingIcon="arrow-right">去雷达准入</RouterButton></div>)}
                </div>
              )}
            </div>
          </Card>
          <Card title="判读待办两步链" subtitle="planning_actions · 静态样本">
            <Steps current={1} items={[{ key: 's1', label: '确认研判摘要', status: 'done', detail: '已由 2 名分析员复核' }, { key: 's2', label: '确认行动草案', status: 'current', detail: '等待负责人批准' }, { key: 's3', label: '生成执行计划', status: 'pending', detail: '需绑定 success_criteria' }]} />
          </Card>
        </aside>
      </div>

      <Modal open={Boolean(closeTarget)} onClose={() => setCloseTarget(null)} title="关闭案件" description="关闭理由会写入 Case.reason 与审计记录；演示仅修改会话内对象。" footer={<><Button variant="ghost" onClick={() => setCloseTarget(null)}>取消</Button><Button variant="primary" onClick={submitClose}>确认关闭</Button></>}>
        {closeTarget ? <div className="stack"><strong>{closeTarget.title}</strong><TextAreaField label="关闭原因" required value={closeReason} onChange={(e) => { setCloseReason(e.target.value); setCloseError(undefined) }} error={closeError} placeholder="例如：已完成补丁升级并经外部探测验证不可达…" /></div> : null}
      </Modal>
    </div>
  )
}

export function ActionQueuePage() {
  return <ScenarioBoundary layout="detail"><ActionQueueContent /></ScenarioBoundary>
}

function ActionOverviewContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.getWorkflowFunnel(), source.getSlaRows(), source.listCases(), source.listRuns(), source.listArtifacts()]), [source, resetVersion])
  const [reminded, setReminded] = useState<string[]>([])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '总览数据缺失'} onRetry={query.reload} />
  const [funnel, slas, caseRes, runRes, artRes] = query.data

  const backlog = [
    { key: 'open', label: '待研判开放案件', count: caseRes.items.filter((c) => c.status === 'open').length, oldest: '14.2 小时', note: '含 2 个 P1 未分配负责人' },
    { key: 'in_progress', label: '进行中研判与处置', count: caseRes.items.filter((c) => c.status === 'in_progress').length, oldest: '6.8 小时', note: '正常推进' },
    { key: 'blocked', label: '阻塞等待授权或外部输入', count: caseRes.items.filter((c) => c.status === 'blocked').length, oldest: '9.5 小时', note: 'blocked 纳入积压口径' },
    { key: 'pending_art', label: '产物待验收', count: artRes.items.filter((a) => a.status === 'pending').length, oldest: '2.1 小时', note: '需人工验收后才计完成' },
  ]

  const backlogCols: Column<(typeof backlog)[number]>[] = [
    { key: 'label', header: '积压分组', render: (b) => <strong>{b.label}</strong> },
    { key: 'count', header: '数量', render: (b) => <strong className="mono">{b.count}</strong>, sortValue: (b) => b.count, align: 'right' },
    { key: 'oldest', header: '最久等待', render: (b) => <span className="mono">{b.oldest}</span> },
    { key: 'note', header: '口径说明', render: (b) => <span className="secondary text-xs">{b.note}</span> },
  ]

  const slaCols: Column<SlaRow>[] = [
    { key: 'title', header: '事项', render: (s) => <Link to={`/cases/${s.tracked_ref}`} className="strong-link">{s.title}</Link> },
    { key: 'due', header: '到期时间', render: (s) => <span className="mono text-xs">{formatDateTime(s.due_at)}</span>, sortValue: (s) => s.due_at },
    { key: 'status', header: '状态', render: (s) => <StatusBadge status={s.status} /> },
    { key: 'act', header: '提醒', render: (s) => <Button size="sm" variant="ghost" disabled={reminded.includes(s.id) || s.status === 'closed'} onClick={() => { setReminded((prev) => [...prev, s.id]); toast({ title: '已生成提醒预览（未外发）', description: `${s.id} 已记录会话内提醒标记。`, tone: 'info' }) }}>{reminded.includes(s.id) ? '已标记' : '发送提醒'}</Button> },
  ]

  const runsByStatus = (status: string) => runRes.items.filter((r) => r.status === status).length
  return (
    <div className="page-stack">
      <PageHeader eyebrow="行动域 / 执行总览" title="工作流漏斗与执行回执总览" description="合并 WorkflowOverviewPanel 与 ExecOverviewPanel，把供给转化、SLA 积压与 Run 回执放在同一视野。" breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '行动队列', to: '/action' }, { label: '执行总览' }]} actions={<RouterButton to="/action/console" variant="primary" trailingIcon="arrow-right">打开指挥台</RouterButton>} />

      <Card title="全链工作流漏斗（近 7 日）" subtitle={`intel_total = ${funnel.intel_total} · triage_latency.p50 = 182s`}>
        <div className="funnel-bars">
          {funnel.stages.map((s, i) => (
            <div key={s.to} className="funnel-bar-row">
              <div className="funnel-bar-label"><span className="mono muted">0{i + 1}</span><strong>{s.label}</strong><span className="muted text-2xs">{s.note}</span></div>
              <div className="funnel-bar-mid"><Progress value={(s.rate ?? 0) * 100} showValue={false} size="sm" tone={i === 3 ? 'accent' : 'info'} /></div>
              <div className="funnel-bar-value mono"><strong>{((s.rate ?? 0) * 100).toFixed(1)}%</strong><span>{s.numerator}/{s.denominator}</span></div>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid--4">
        <MetricCard label="Run 成功率（终态口径）" value="85.7%" note={`样本成功 ${runsByStatus('succeeded')} / 可判定 ${runsByStatus('succeeded') + runsByStatus('failed') + runsByStatus('timed_out')}`} tone="accent" icon="check-circle" />
        <MetricCard label="运行中 / 排队 Run" value={runsByStatus('running') + runsByStatus('queued')} unit="个" note={`claimed ${runsByStatus('claimed')}`} icon="activity" />
        <MetricCard label="产物待验收" value={artRes.items.filter((a) => a.status === 'pending').length} unit="件" tone="warning" note="pending 不计入验收完成" />
        <MetricCard label="回执三件套覆盖" value="83.3%" note="run + artifact + evidence_receipt" icon="file-check" />
      </div>

      <div className="grid grid--5-7">
        <Card title="执行产物状态分布" subtitle="Artifact.status 实时字段样本">
          <ThreatDonut centerLabel="产物" segments={[{ label: '已验收', value: artRes.items.filter((a) => a.status === 'accepted').length, tone: 'accent' }, { label: '已核验', value: artRes.items.filter((a) => a.status === 'verified').length, tone: 'info' }, { label: '待核验', value: artRes.items.filter((a) => a.status === 'pending').length, tone: 'warning' }, { label: '已拒绝', value: artRes.items.filter((a) => a.status === 'rejected').length, tone: 'critical' }]} />
        </Card>
        <Card title="积压分组" subtitle="BacklogGroup 口径包含阻塞项" flush><DataTable columns={backlogCols} rows={backlog} rowKey="key" caption="工作流积压分组" /></Card>
      </div>

      <Card title="SLA 期限与提醒" subtitle="overdue 与 reminded 状态分开展示" flush><DataTable columns={slaCols} rows={slas} rowKey="id" caption="SLA 提醒表" /></Card>

      <div className="grid grid--7-5">
        <Card title="近 7 日行动吞吐趋势" subtitle="收录核验与转行动对照"><SignalTrendChart data={TREND_SERIES} height={220} /></Card>
        <Card title="工作流阶段明细（projection）" subtitle="GET /api/v1/workflow/projection 字段映射" flush>
          <Timeline items={funnel.stages.map((s, i) => ({ id: s.to, title: `${s.label} · ${((s.rate ?? 0) * 100).toFixed(1)}%`, time: `阶段 0${i + 1}`, description: s.note, tone: i === 3 ? 'accent' : 'neutral' }))} />
        </Card>
      </div>
    </div>
  )
}

export function ActionOverviewPage() {
  return <ScenarioBoundary layout="table"><ActionOverviewContent /></ScenarioBoundary>
}

function ActionConsoleContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listCases(), source.listActions(), source.listRuns(), source.listArtifacts(), source.listReviewCards()]), [source, resetVersion])
  const [cases, setCases] = useState<Case[]>([])
  const [actions, setActions] = useState<Action[]>([])
  const [runs, setRuns] = useState<Run[]>([])
  const [artifacts, setArtifacts] = useState<Artifact[]>([])
  const [reviewCards, setReviewCards] = useState<Awaited<ReturnType<typeof source.listReviewCards>>>([])
  const [focusCase, setFocusCase] = useState<string>('all')
  const [confirmAction, setConfirmAction] = useState<{ type: 'action'; id: string; action: string; label: string } | { type: 'artifact'; id: string; action: 'verify' | 'accept' | 'reject'; label: string } | null>(null)
  const [rejectNote, setRejectNote] = useState('')
  const [lastResult, setLastResult] = useState<{ ok: boolean; code?: string; message: string } | null>(null)
  const [reviewOpen, setReviewOpen] = useState(false)
  const [flipped, setFlipped] = useState(false)
  const [sessionQueue, setSessionQueue] = useState<string[]>([])

  useEffect(() => {
    if (!query.data) return
    setCases(query.data[0].items); setActions(query.data[1].items); setRuns(query.data[2].items); setArtifacts(query.data[3].items); setReviewCards(query.data[4]); setSessionQueue(query.data[4].map((r) => r.id))
  }, [query.data])

  const currentReview = reviewCards.find((r) => r.id === sessionQueue[0])

  const gradeCurrent = (grade: number) => {
    if (!currentReview) return
    const snapshotIds = [...sessionQueue]
    const snapshotCards = [...reviewCards]
    void source.gradeReview(currentReview.id, grade).then((updated) => {
      if (updated) setReviewCards((prev) => prev.map((r) => r.id === updated.id ? updated : r))
      setSessionQueue((prev) => prev.slice(1))
      setFlipped(false)
      toast({
        title: `评分 ${grade} · 卡片已进入演示复习计划`,
        description: '下次间隔按本地 SM-2 简化预览计算；未写后端复习表。',
        tone: 'success',
        durationMs: 5000,
        actionLabel: '撤销',
        onAction: () => { setSessionQueue(snapshotIds); setReviewCards(snapshotCards); setFlipped(false) },
      })
    })
  }

  useEffect(() => {
    if (!reviewOpen) return
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement
      if (target.matches('input, textarea, select')) return
      if (e.key === ' ') { e.preventDefault(); setFlipped((f) => !f) }
      if (!flipped) return
      if (e.key === '1') gradeCurrent(1)
      else if (e.key === '3') gradeCurrent(3)
      else if (e.key === '5') gradeCurrent(5)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reviewOpen, flipped, currentReview, sessionQueue, reviewCards])

  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '指挥台加载失败'} onRetry={query.reload} />

  const visibleActions = focusCase === 'all' ? actions : actions.filter((a) => a.case_id === focusCase)
  const visibleActionIds = new Set(visibleActions.map((a) => a.id))
  const visibleRuns = runs.filter((r) => visibleActionIds.has(r.action_id))
  const visibleRunIds = new Set(visibleRuns.map((r) => r.id))
  const visibleArtifacts = artifacts.filter((a) => visibleRunIds.has(a.run_id))

  const runAction = async () => {
    if (!confirmAction) return
    if (confirmAction.type === 'action') {
      const updated = await source.transitionAction(confirmAction.id, confirmAction.action)
      if (!updated) { setLastResult({ ok: false, code: 'ACTION_NOT_ALLOWED', message: '该操作不在当前 Action.allowed_actions 内' }); setConfirmAction(null); return }
      setActions((prev) => prev.map((a) => a.id === updated.id ? updated : a))
      const msg = confirmAction.action === 'start' ? '已在会话内标记 Action 运行中（未启动真实子进程）' : `已在会话内执行 ${confirmAction.action}（未写入后端）`
      setLastResult({ ok: true, message: msg })
      toast({ title: msg, tone: 'success' })
    } else {
      if (confirmAction.action === 'reject' && !rejectNote.trim()) { toast({ title: '请填写驳回原因', tone: 'warning' }); return }
      const updated = await source.transitionArtifact(confirmAction.id, confirmAction.action)
      if (!updated) { setLastResult({ ok: false, code: 'ARTIFACT_ACTION_DENIED', message: 'Artifact 状态或 allowed_actions 不允许该操作' }); setConfirmAction(null); return }
      setArtifacts((prev) => prev.map((a) => a.id === updated.id ? updated : a))
      const msg = `已在会话内标记产物为 ${updated.status}（未读取或重算文件哈希）`
      setLastResult({ ok: true, message: msg })
      toast({ title: msg, tone: 'info' })
    }
    setRejectNote('')
    setConfirmAction(null)
  }

  const handleRunAction = async (run: Run, action: 'claim' | 'start' | 'cancel') => {
    const res = await source.transitionRun(run.id, action)
    setLastResult(res)
    if (res.ok && res.run) {
      setRuns((prev) => prev.map((r) => r.id === res.run!.id ? res.run! : r))
      toast({ title: 'Run 会话状态已更新', description: res.message, tone: 'success' })
    } else {
      toast({ title: `执行闸拒绝：${res.code ?? 'DENIED'}`, description: res.message, tone: 'warning' })
    }
  }

  return (
    <div className="page-stack">
      <PageHeader eyebrow="行动域 / 执行指挥台" title="Case → Plan → Run → Artifact 四段指挥台" description="四列并排展示上下游对象，操作严格按 allowed_actions 开放。涉及真实子进程启动时，演示执行器明确返回机器可读拒绝码。" breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '行动队列', to: '/action' }, { label: '执行指挥台' }]} actions={<><Button variant="outline" leadingIcon="book" onClick={() => setReviewOpen(true)}>打开复习栈浮层</Button><RouterButton to="/work?tab=brief" variant="primary">返回一屏审批</RouterButton></>} />

      {lastResult ? (
        <Alert tone={lastResult.ok ? 'success' : 'warning'} title={lastResult.ok ? '操作已应用到演示会话' : `操作被拒绝 · ${lastResult.code ?? 'UNKNOWN'}`} onClose={() => setLastResult(null)}>
          <span>{lastResult.message}</span>
          {lastResult.code ? <div className="mt-sm"><code className="mono">{`{ "ok": false, "code": "${lastResult.code}" }`}</code></div> : null}
        </Alert>
      ) : null}

      <div className="surface-panel console-filter-row">
        <div className="cluster">
          <span className="field__label">聚焦案件范围</span>
          <SelectField aria-label="聚焦案件" value={focusCase} onChange={(e) => setFocusCase(e.target.value)} options={[{ value: 'all', label: '全部案件（跨案指挥）' }, ...cases.map((c) => ({ value: c.id, label: `${c.id} · ${c.title.slice(0, 18)}` }))]} />
        </div>
        <div className="cluster">
          <Badge tone="accent">Action {visibleActions.length}</Badge><Badge tone="info">Run {visibleRuns.length}</Badge><Badge tone="warning">Artifact {visibleArtifacts.length}</Badge>
        </div>
      </div>

      <div className="console-grid" data-testid="action-console-grid">
        <section className="console-lane" aria-label="Case 列">
          <header className="console-lane__head"><span className="console-step mono">01</span><h2>Case 立项与证据</h2><Badge tone="neutral">{cases.length}</Badge></header>
          <div className="console-lane__body">
            {cases.map((c) => (
              <article key={c.id} className={`console-entity-card ${focusCase === c.id ? 'is-focused' : ''}`}>
                <div className="split"><Badge tone={c.priority === 'p0' ? 'critical' : 'warning'}>{c.priority?.toUpperCase()}</Badge><StatusBadge status={c.status ?? 'open'} /></div>
                <Link to={`/cases/${c.id}`} className="console-entity-title">{c.title}</Link>
                <p className="muted text-xs">{c.question}</p>
                <div className="cluster">
                  <Button size="sm" variant={focusCase === c.id ? 'soft' : 'ghost'} onClick={() => setFocusCase(focusCase === c.id ? 'all' : c.id)}>{focusCase === c.id ? '取消聚焦' : '聚焦下游链'}</Button>
                  <RouterButton to={`/cases/${c.id}?section=judgments`} size="sm" variant="outline">判断</RouterButton>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="console-lane" aria-label="Plan 列">
          <header className="console-lane__head"><span className="console-step mono">02</span><h2>Action 与计划审批</h2><Badge tone="accent">{visibleActions.length}</Badge></header>
          <div className="console-lane__body">
            {visibleActions.length === 0 ? <EmptyState compact icon="filter" title="该案件暂无行动" description="先在案件详情生成并审批行动。" /> : visibleActions.map((action) => (
              <article key={action.id} className="console-entity-card">
                <div className="split"><StatusBadge status={action.status} /><code className="mono muted text-2xs">{shortHash(action.plan_hash)}</code></div>
                <strong className="console-entity-title">{action.title}</strong>
                <p className="text-xs secondary">{action.plan}</p>
                <div className="plan-criteria"><span className="muted">验收标准：</span>{action.success_criteria}</div>
                <PermissionHint allowed={action.allowed_actions} />
                <div className="cluster">
                  {(action.allowed_actions ?? []).includes('approve') ? <Button size="sm" variant="primary" onClick={() => { setConfirmAction({ type: 'action', id: action.id, action: 'approve', label: '批准行动' }); setRejectNote('') }}>批准</Button> : null}
                  {(action.allowed_actions ?? []).includes('start') ? <Button size="sm" variant="soft" onClick={() => { setConfirmAction({ type: 'action', id: action.id, action: 'start', label: '启动行动（会话标记）' }); setRejectNote('') }}>启动</Button> : null}
                  {(action.allowed_actions ?? []).includes('cancel') ? <Button size="sm" variant="ghost" onClick={() => { setConfirmAction({ type: 'action', id: action.id, action: 'cancel', label: '取消行动' }); setRejectNote('') }}>取消</Button> : null}
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="console-lane" aria-label="Run 列">
          <header className="console-lane__head"><span className="console-step mono">03</span><h2>Run 执行实例</h2><Badge tone="info">{visibleRuns.length}</Badge></header>
          <div className="console-lane__body">
            {visibleRuns.length === 0 ? <EmptyState compact icon="activity" title="尚无 Run" description="计划批准且进入执行队列后，Run 出现在此列。" /> : visibleRuns.map((run) => (
              <article key={run.id} className="console-entity-card">
                <div className="split"><StatusBadge status={run.status} /><span className="mono text-2xs muted">attempt {run.attempt}</span></div>
                <strong className="console-entity-title mono">{run.id}</strong>
                <p className="text-2xs secondary">protocol={run.protocol} · idempotency={run.idempotency_key}</p>
                {run.result_excerpt ? <p className="quote-inline text-xs">{run.result_excerpt}</p> : null}
                {run.error ? <p className="critical-text text-xs">{run.error}</p> : null}
                <div className="cluster">
                  {(run.allowed_actions ?? []).includes('claim') ? <Button size="sm" variant="soft" onClick={() => handleRunAction(run, 'claim')}>认领</Button> : null}
                  {(run.allowed_actions ?? []).includes('start') ? <Button size="sm" variant="primary" onClick={() => handleRunAction(run, 'start')}>请求启动</Button> : null}
                  {(run.allowed_actions ?? []).includes('cancel') ? <Button size="sm" variant="ghost" onClick={() => handleRunAction(run, 'cancel')}>取消</Button> : null}
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="console-lane" aria-label="Artifact 列">
          <header className="console-lane__head"><span className="console-step mono">04</span><h2>Artifact 产物验收</h2><Badge tone="warning">{visibleArtifacts.length}</Badge></header>
          <div className="console-lane__body">
            {visibleArtifacts.length === 0 ? <EmptyState compact icon="archive" title="待产物产生" description="只有关联 Run 产出后才会登记 Artifact。" /> : visibleArtifacts.map((art) => (
              <article key={art.id} className="console-entity-card">
                <div className="split"><StatusBadge status={art.status} label={art.status} /><Badge tone="neutral">{art.format}</Badge></div>
                <strong className="console-entity-title">{art.title}</strong>
                <code className="mono text-2xs muted wrap-anywhere">{art.content_ref}</code>
                <p className="text-2xs muted">sha256: {shortHash(art.content_hash)}</p>
                <div className="cluster">
                  {(art.allowed_actions ?? []).includes('verify') ? <Button size="sm" variant="soft" onClick={() => { setConfirmAction({ type: 'artifact', id: art.id, action: 'verify', label: '标记已核验（演示）' }); setRejectNote('') }}>核验</Button> : null}
                  {(art.allowed_actions ?? []).includes('accept') ? <Button size="sm" variant="primary" onClick={() => { setConfirmAction({ type: 'artifact', id: art.id, action: 'accept', label: '验收产物（演示）' }); setRejectNote('') }}>验收</Button> : null}
                  {(art.allowed_actions ?? []).includes('reject') ? <Button size="sm" variant="ghost" onClick={() => { setConfirmAction({ type: 'artifact', id: art.id, action: 'reject', label: '驳回产物（演示）' }); setRejectNote('') }}>驳回</Button> : null}
                </div>
              </article>
            ))}
          </div>
        </section>
      </div>

      <Card title="复习栈 · ReviewStackPanel" subtitle="支持键盘 1 / 3 / 5 快速评分、空格翻面，以及 5 秒撤销回执" actions={<Button size="sm" variant="outline" leadingIcon="play" onClick={() => setReviewOpen(true)}>进入沉浸复习</Button>}>
        <div className="grid grid--3">
          {reviewCards.slice(0, 3).map((card) => (
            <div key={card.id} className="review-mini-card"><Tag>{card.tags.join(' · ')}</Tag><strong>{card.front}</strong><span className="muted text-xs">间隔 {card.interval_days} 天 · ease {card.ease}</span></div>
          ))}
        </div>
      </Card>

      <Modal open={Boolean(confirmAction)} onClose={() => setConfirmAction(null)} title={confirmAction?.label ?? '确认操作'} description="操作只作用于当前页面会话状态；不会触发后端任务、子进程或文件哈希重算。" footer={<><Button variant="ghost" onClick={() => setConfirmAction(null)}>取消</Button><Button variant={confirmAction?.action === 'reject' || confirmAction?.action === 'cancel' ? 'danger' : 'primary'} onClick={runAction}>确认执行演示变更</Button></>}>
        {confirmAction?.action === 'reject' ? <TextAreaField label="驳回原因（会话记录）" required value={rejectNote} onChange={(e) => setRejectNote(e.target.value)} placeholder="说明产物缺哪些证据或字段…" /> : (
          <Alert tone={confirmAction?.action === 'start' || confirmAction?.action === 'verify' ? 'warning' : 'info'} title="操作边界说明">
            {confirmAction?.action === 'start' ? '点击确认仅将本地 Action 对象标为 running，不会启动任何真实子进程；真实 Run 启动请见 Run 列「请求启动」，它会明确返回 EXECUTOR_UNCONNECTED。' : confirmAction?.action === 'verify' || confirmAction?.action === 'accept' ? '演示环境未挂载真实 workspace 文件，因此不会声称已完成内容哈希重算；按钮只预览状态流与按钮权限收敛。' : '确认后页面组件立即更新，刷新浏览器即可恢复初始样本。'}
          </Alert>
        )}
      </Modal>

      <Modal open={reviewOpen} onClose={() => setReviewOpen(false)} title="间隔复习浮层" description="空格翻面 · 翻开后按 1（重来）/ 3（困难）/ 5（良好），或点击下方评分按钮。" size="md">
        {currentReview ? (
          <div className="review-overlay-body">
            <div className="split"><Badge tone="accent">剩余 {sessionQueue.length} 张</Badge><span className="mono muted">{currentReview.id} · reps {currentReview.reps}</span></div>
            <button type="button" className={`review-flashcard ${flipped ? 'is-flipped' : ''}`} onClick={() => setFlipped((v) => !v)} aria-expanded={flipped}>
              <span className="eyebrow-sm">{flipped ? '背面 · 参考答案' : '正面 · 先尝试回忆，点击翻面'}</span>
              <strong className="review-flashcard__front">{flipped ? currentReview.back : currentReview.front}</strong>
              {!flipped ? <p className="muted">记忆提示：{currentReview.hint}</p> : null}
            </button>
            {flipped ? (
              <div className="review-grades" role="group" aria-label="记忆评分">
                <Button variant="outline" onClick={() => gradeCurrent(1)}><kbd className="kbd">1</kbd> 重来 (&lt;1天)</Button>
                <Button variant="outline" onClick={() => gradeCurrent(3)}><kbd className="kbd">3</kbd> 困难</Button>
                <Button variant="primary" onClick={() => gradeCurrent(5)}><kbd className="kbd">5</kbd> 良好</Button>
              </div>
            ) : <Button variant="primary" fullWidth onClick={() => setFlipped(true)}>显示答案（Space）</Button>}
          </div>
        ) : (
          <EmptyState icon="check-circle" title="本组到期卡已完成" description="所有卡片均已在当前会话完成评分。可关闭浮层后重新打开演示。" action={<Button variant="primary" onClick={() => { setSessionQueue(reviewCards.map((c) => c.id)); setFlipped(false) }}>重新练习本组</Button>} />
        )}
      </Modal>
    </div>
  )
}

export function ActionConsolePage() {
  return <ScenarioBoundary layout="table"><ActionConsoleContent /></ScenarioBoundary>
}

function CaseDetailContent() {
  const params = useParams<{ caseId: string }>()
  const caseId = params.caseId ?? 'case-001'
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const rawSection = searchParams.get('section') ?? 'overview'
  const section: SectionKey = (['overview', 'evidence', 'knowledge', 'judgments', 'actions'].includes(rawSection) ? rawSection : 'overview') as SectionKey
  const setSection = (next: SectionKey) => {
    const p = new URLSearchParams(searchParams)
    if (next === 'overview') p.delete('section'); else p.set('section', next)
    setSearchParams(p)
  }

  const query = useAsyncData(() => source.getCaseAggregate(caseId), [source, caseId, resetVersion])
  const [aggregate, setAggregate] = useState<CaseAggregate | null>(null)
  const [extraMaterials, setExtraMaterials] = useState<NonNullable<CaseAggregate['evidence_materials']>>([])
  const [extraJudgments, setExtraJudgments] = useState<Judgment[]>([])
  const [recallDecisions, setRecallDecisions] = useState<Record<string, 'adopted' | 'skipped' | 'rejected' | null>>({})
  const [closeOpen, setCloseOpen] = useState(false)
  const [closeReason, setCloseReason] = useState('')
  const [closeError, setCloseError] = useState<string | undefined>()
  const [materialOpen, setMaterialOpen] = useState(false)
  const [matUrl, setMatUrl] = useState('')
  const [matSummary, setMatSummary] = useState('')
  const [matErrors, setMatErrors] = useState<{ url?: string; summary?: string }>({})
  const [judgmentOpen, setJudgmentOpen] = useState(false)
  const [judgmentClaim, setJudgmentClaim] = useState('')
  const [runFeedback, setRunFeedback] = useState<{ ok: boolean; message: string; code?: string } | null>(null)
  const [artifactRejectId, setArtifactRejectId] = useState<string | null>(null)
  const [artifactRejectReason, setArtifactRejectReason] = useState('')

  useEffect(() => {
    setAggregate(query.data ?? null)
    setExtraMaterials([]); setExtraJudgments([]); setRecallDecisions({}); setRunFeedback(null)
  }, [query.data, caseId])

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error) return <ErrorState title="案件聚合接口失败" description={query.error} onRetry={query.reload} />
  if (!aggregate) {
    return (
      <EmptyState
        icon="file-search"
        title={`未找到案件 ${caseId}`}
        description="当前演示数据集中不存在该 caseId。可返回行动队列，或打开已有的演示案件。"
        action={<RouterButton to="/action" variant="primary">返回行动队列</RouterButton>}
        secondaryAction={<RouterButton to="/cases/case-001" variant="outline">打开演示案件 case-001</RouterButton>}
      />
    )
  }

  const c = aggregate.case
  const refresh = async () => {
    const next = await source.getCaseAggregate(caseId)
    if (next) setAggregate(next)
  }

  const doCaseTransition = async (action: string, reason?: string) => {
    if (action === 'close' && reason !== undefined && !reason.trim()) { setCloseError('关闭原因不能为空'); return }
    const updated = await source.transitionCase(caseId, action)
    if (!updated) { toast({ title: '操作被 allowed_actions 拒绝', tone: 'warning' }); return }
    setAggregate({ ...aggregate, case: updated })
    setCloseOpen(false)
    toast({ title: action === 'close' ? '案件已在会话内关闭' : '案件已重新打开', description: reason ? `原因：${reason}` : '仅会话内状态变更，未写后端。', tone: 'success' })
  }

  const doActionTransition = async (actionId: string, action: string) => {
    const updated = await source.transitionAction(actionId, action)
    if (!updated) { toast({ title: `Action ${actionId} 不允许 ${action}`, description: 'allowed_actions 守卫阻止了该操作。', tone: 'warning' }); return }
    await refresh()
    toast({ title: `已在会话内执行 ${action}`, description: action === 'start' ? '仅更新本地 Action 状态，未启动真实子进程。' : '刷新页面即可恢复初始样本。', tone: action === 'start' ? 'warning' : 'success' })
  }

  const doArtifact = async (artifactId: string, action: 'verify' | 'accept' | 'reject', reason?: string) => {
    if (action === 'reject' && !reason?.trim()) { toast({ title: '请填写驳回原因', tone: 'warning' }); return }
    const updated = await source.transitionArtifact(artifactId, action)
    if (!updated) { toast({ title: `Artifact 不允许 ${action}`, tone: 'warning' }); return }
    await refresh()
    setArtifactRejectId(null)
    setArtifactRejectReason('')
    toast({ title: `产物已在会话内标为 ${updated.status}`, description: '未读取或重算 workspace 文件，仅预览验收链交互。', tone: 'info' })
  }

  const submitMaterial = () => {
    const errors: { url?: string; summary?: string } = {}
    try { const u = new URL(matUrl); if (!['http:', 'https:'].includes(u.protocol)) throw new Error('protocol') } catch { errors.url = '请输入合法的 http(s) URL' }
    if (matSummary.trim().length < 10) errors.summary = '请填写至少 10 个字的证据摘要，便于后续人工核验'
    setMatErrors(errors)
    if (errors.url || errors.summary) return
    const item = {
      id: `local-mat-${Date.now().toString(36)}`,
      title: `人工补充证据 · ${new URL(matUrl).hostname}`,
      url: matUrl,
      content_hash: 'pending-server-sha256',
      source_kind: 'session_manual',
      summary: matSummary.trim(),
      signal_id: null,
      bound_at: '2026-12-31T08:28:00Z',
    }
    setExtraMaterials((prev) => [item, ...prev])
    setMaterialOpen(false); setMatUrl(''); setMatSummary('')
    toast({ title: '已在会话中附加证据条目', description: '服务端哈希尚未生成（pending-server-sha256），未伪造已核验状态。', tone: 'success' })
  }

  const submitJudgment = () => {
    if (judgmentClaim.trim().length < 12) { toast({ title: '判断主张至少填写 12 个字', tone: 'warning' }); return }
    const firstJud = aggregate.judgments[0]
    const item: Judgment = {
      id: `local-jud-${Date.now().toString(36)}`,
      case_id: caseId,
      claim_type: 'assessment',
      claim: judgmentClaim.trim(),
      conditions: '仅在所引用证据仍有效且资产版本条件未变化时成立（演示草稿）',
      confidence: 'medium',
      evidence_refs: (firstJud?.evidence_refs ?? []).slice(0, 2),
      counter_evidence_refs: [],
      unknowns: ['自定义插件影响尚未验证', '灾备节点版本待补充'],
      status: 'draft',
      revision: 1,
      published_at: null,
      created_at: '2026-12-31T08:28:00Z',
      updated_at: '2026-12-31T08:28:00Z',
      allowed_actions: ['publish', 'update'],
    }
    setExtraJudgments((prev) => [...prev, item])
    setJudgmentOpen(false)
    toast({ title: '草稿已创建（本地模板，未调用 LLM）', description: '状态保持 draft；发布仍需人工点击「发布判断」。', tone: 'success' })
  }

  const publishJudgment = (judgmentId: string) => {
    const update = (j: Judgment) => j.id === judgmentId ? { ...j, status: 'published' as const, published_at: '2026-12-31T08:28:00Z', allowed_actions: ['revise', 'retract'] } : j
    if (extraJudgments.some((j) => j.id === judgmentId)) setExtraJudgments((prev) => prev.map(update))
    else setAggregate({ ...aggregate, judgments: aggregate.judgments.map(update) })
    toast({ title: '判断已在会话内标记发布', description: '未写入后端 judgment_service；刷新即恢复。', tone: 'success' })
  }

  const allEvidence = [...(aggregate.evidence_materials ?? []), ...extraMaterials]
  const allJudgments = [...aggregate.judgments, ...extraJudgments]

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow={`案件详情 / ${c.id}`}
        title={c.title}
        description={c.question}
        breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '行动队列', to: '/action' }, { label: c.id }]}
        actions={
          <>
            {(c.allowed_actions ?? []).includes('close') ? <Button variant="outline" leadingIcon="archive" onClick={() => { setCloseOpen(true); setCloseReason(''); setCloseError(undefined) }}>关闭案件</Button> : null}
            {(c.allowed_actions ?? []).includes('reopen') ? <Button variant="soft" onClick={() => doCaseTransition('reopen')}>重新打开</Button> : null}
            <Button variant="primary" leadingIcon="file" onClick={() => { setJudgmentClaim(c.question + ' —— 基于现有证据的阶段性判断如下：'); setJudgmentOpen(true) }}>新建判断草稿</Button>
          </>
        }
        meta={<><Badge tone={c.priority === 'p0' ? 'critical' : c.priority === 'p1' ? 'high' : 'warning'}>{c.priority?.toUpperCase()}</Badge><StatusBadge status={c.status ?? 'open'} /><span className="mono">SLA {formatDateTime(c.due_at)}</span><span className="mono">revision r{c.revision}</span></>}
      />

      <div className="walkthrough-strip" aria-label="案件走查路径">
        {[
          { key: 'evidence' as const, label: '01 固化证据', count: allEvidence.length, note: '原文哈希与摘要' },
          { key: 'knowledge' as const, label: '02 召回知识', count: aggregate.recall_candidates?.length ?? 0, note: '前置条件对照' },
          { key: 'judgments' as const, label: '03 发布判断', count: allJudgments.length, note: '反证与未知项' },
          { key: 'actions' as const, label: '04 执行验收', count: aggregate.actions.length, note: 'Plan / Run / Artifact' },
        ].map((item, i) => (
          <button key={item.key} type="button" className={`walkthrough-card ${section === item.key ? 'is-current' : ''}`} onClick={() => setSection(item.key)}>
            <span className="mono muted">PATH 0{i + 1}</span><strong>{item.label}</strong><div className="split"><span className="muted text-2xs">{item.note}</span><Badge tone="accent">{item.count}</Badge></div>
          </button>
        ))}
      </div>

      {c.reason ? <Alert tone="warning" title={c.status === 'blocked' ? '案件处于阻塞状态（未伪装推进）' : '案件备注'}>{c.reason}</Alert> : null}

      <div className="surface-panel surface-panel--flush">
        <div className="p-md-bottom">
          <Tabs ariaLabel="案件详情分区" value={section} onChange={setSection} items={[
            { value: 'overview', label: '总览', icon: 'panel' },
            { value: 'evidence', label: '证据材料', count: allEvidence.length, icon: 'paperclip' },
            { value: 'knowledge', label: '知识采用', count: aggregate.recall_candidates?.length ?? 0, icon: 'book' },
            { value: 'judgments', label: '判断', count: allJudgments.length, icon: 'compass' },
            { value: 'actions', label: '行动与执行', count: aggregate.actions.length, icon: 'workflow' },
          ]} />
        </div>
      </div>

      {section === 'overview' ? (
        <>
          <div className="grid grid--7-5">
            <Card title="问题、目标与研判边界" subtitle="URL 真相源 ?section=overview；旧深链 ?section=knowledge|judgments|actions 直接可用" actions={<EvidenceLayerBadge layer="fact" />}>
              <KeyValueList columns={1} items={[
                { label: '核心问题 question', value: c.question },
                { label: '研判目标 goal', value: c.goal ?? '—' },
                { label: '范围 scope', value: c.scope ?? '—' },
                { label: '负责人角色 owner_role', value: c.owner_role ?? 'user' },
                { label: '更新时间 updated_at', value: formatDateTime(c.updated_at), mono: true },
              ]} />
              <div className="cluster mt-sm">{(c.tags ?? []).map((t) => <Tag key={t}>{t}</Tag>)}</div>
            </Card>
            <Card title="复用与回执摘要" subtitle="reuse_summary 仅统计真实决策口径">
              <div className="grid grid--3">
                <div className="stack-sm-center"><strong className="mono big-stat">{aggregate.reuse_summary?.adoptions_total ?? 0}</strong><span className="muted text-xs">累计采用决策</span></div>
                <div className="stack-sm-center"><strong className="mono big-stat">{aggregate.reuse_summary?.adoptions_30d ?? 0}</strong><span className="muted text-xs">近 30 天采用</span></div>
                <div className="stack-sm-center"><strong className="mono big-stat">{aggregate.reuse_summary?.distinct_knowledge ?? 0}</strong><span className="muted text-xs">不同知识条目</span></div>
              </div>
              <div className="mt-sm"><PermissionHint allowed={c.allowed_actions} /></div>
              <div className="cluster mt-sm"><RouterButton to="/knowledge/v1" size="sm" variant="soft">查看可复用知识</RouterButton></div>
            </Card>
          </div>
          <div className="grid grid--2">
            <Card title="当前判断摘要" subtitle={`${allJudgments.length} 条判断记录`} actions={<Button size="sm" variant="ghost" onClick={() => setSection('judgments')}>查看全部 →</Button>}>
              {allJudgments[0] ? <div className="stack stack--sm"><EvidenceLayerBadge layer={allJudgments[0].status === 'published' ? 'inference' : 'inference'} /><h4>{allJudgments[0].claim}</h4><p className="muted text-xs">置信度：{allJudgments[0].confidence} · 证据 {allJudgments[0].evidence_refs.length} 条 · 反证 {allJudgments[0].counter_evidence_refs?.length ?? 0} 条</p></div> : <EmptyState compact icon="file" title="尚无判断" description="可新建判断草稿并附证据锚点。" />}
            </Card>
            <Card title="最近 Run 与产物" subtitle="下钻到执行分区处理审批与验收" actions={<Button size="sm" variant="ghost" onClick={() => setSection('actions')}>处理执行 →</Button>}>
              <KeyValueList columns={2} items={[{ label: 'Action 数', value: aggregate.actions.length, mono: true }, { label: 'Run 数', value: aggregate.runs.length, mono: true }, { label: '已登记产物', value: aggregate.artifacts.length, mono: true }, { label: '待验收产物', value: aggregate.artifacts.filter((a) => a.status === 'pending').length, mono: true }]} />
            </Card>
          </div>
          <ApiEnvelopeInspector title="查看 CaseAggregate 完整 JSON（未来对接 /api/v1/cases/{id}/aggregate 的直接响应）" payload={aggregate} />
        </>
      ) : null}

      {section === 'evidence' ? (
        <div className="stack">
          <div className="split"><SectionHeader title="已绑定溯源素材" subtitle="CaseEvidenceMaterial：material_id + content_hash + summary + bound_at" count={allEvidence.length} /><Button size="sm" variant="primary" leadingIcon="plus" onClick={() => setMaterialOpen(true)}>附加证据材料</Button></div>
          <EvidenceQuoteList items={allEvidence.map((m) => ({ id: m.id, title: m.title, summary: m.summary, hash: m.content_hash, source: `${m.source_kind} · ${formatDateTime(m.bound_at)}` }))} />
          <div className="surface-panel">
            <SectionHeader title="EvidenceRef 偏移锚点（关联判断）" subtitle="字符 offset 与 sha256 是校验原文引用一致性的锚点" level={3} />
            <KeyValueList columns={2} items={(allJudgments[0]?.evidence_refs ?? []).map((ref, i) => ({ label: `引用 ${i + 1} · ${ref.material_id}`, value: `${shortHash(ref.hash)} · offset [${(ref.offset ?? []).join(', ')}]`, mono: true, hint: ref.quote ?? undefined }))} />
          </div>
        </div>
      ) : null}

      {section === 'knowledge' ? (
        <div className="page-stack">
          <Alert tone="info" title="SK-05 召回与 FR-7 复用决策">
            召回候选来自已发布知识与案件文本匹配；采用 / 跳过 / 拒绝三态决策写入 v1_knowledge_adoptions。本演示只在本地记录决策并明确标注未入库。
          </Alert>
          <div className="grid grid--3">
            {(aggregate.recall_candidates ?? []).map((item) => (
              <Card key={item.id} title={item.title} subtitle={<span className="mono">{item.kind} · r{item.revision}</span>} actions={<Badge tone="accent">匹配 {(item.score * 100).toFixed(0)}%</Badge>}>
                <div className="stack stack--sm">
                  <div className="cluster cluster--tight">{item.reasons.map((r) => <Tag key={r}>{r}</Tag>)}</div>
                  <span className="muted text-xs">本案既有决策：{recallDecisions[item.id] ?? item.my_decision ?? '未决'}</span>
                  <div className="cluster">
                    <Button size="sm" variant={recallDecisions[item.id] === 'adopted' ? 'primary' : 'soft'} onClick={() => { setRecallDecisions((prev) => ({ ...prev, [item.id]: 'adopted' })); toast({ title: '已记录「采用」决策（会话内）', description: `${item.id} 未写入 adoption 表。`, tone: 'success' }) }}>采用</Button>
                    <Button size="sm" variant={recallDecisions[item.id] === 'skipped' ? 'secondary' : 'outline'} onClick={() => setRecallDecisions((prev) => ({ ...prev, [item.id]: 'skipped' }))}>跳过</Button>
                    <Button size="sm" variant="ghost" onClick={() => setRecallDecisions((prev) => ({ ...prev, [item.id]: 'rejected' }))}>拒绝</Button>
                  </div>
                  <Link to="/knowledge/v1" className="text-link">查看知识全文 →</Link>
                </div>
              </Card>
            ))}
          </div>
          <Card title="前置条件差异对照（ConditionDiff）" subtitle="采用前必须核对条件变化，避免机械套用历史剧本" flush>
            <DataTable caption="前置条件差异表" rowKey="field" rows={[
              { field: '目标版本', expected: 'EdgeGateway 7.2.x (< 7.2.14)', actual: '3 节点 7.2.9；2 节点已升级 7.2.14', severity: 'partial' },
              { field: '管理面暴露', expected: '管理端口可从公网路由到达', actual: '3 节点仍可从公网解析并连接', severity: 'match' },
              { field: '前置鉴权插件', expected: '默认原生鉴权解析链', actual: '其中 1 节点启用自定义插件（未验证）', severity: 'mismatch' },
            ]} columns={[
              { key: 'field', header: '条件字段', render: (r) => <code className="mono">{r.field}</code> },
              { key: 'expected', header: '知识建立时预期', render: (r) => r.expected },
              { key: 'actual', header: '本案当前实际', render: (r) => r.actual },
              { key: 'severity', header: '判定', render: (r) => <Badge tone={r.severity === 'match' ? 'accent' : r.severity === 'partial' ? 'warning' : 'critical'}>{r.severity}</Badge> },
            ]} />
          </Card>
        </div>
      ) : null}

      {section === 'judgments' ? (
        <div className="page-stack">
          <div className="split"><SectionHeader title="判断与反证" subtitle="claim_type / conditions / confidence / evidence_refs / counter_evidence_refs / unknowns" count={allJudgments.length} /><Button size="sm" variant="primary" leadingIcon="plus" onClick={() => setJudgmentOpen(true)}>新建草稿</Button></div>
          {allJudgments.map((judgment) => (
            <Card key={judgment.id} title={judgment.claim_type} subtitle={<span className="mono">{judgment.id} · r{judgment.revision ?? 1} · {formatDateTime(judgment.updated_at)}</span>} actions={<StatusBadge status={judgment.status ?? 'draft'} />}>
              <div className="stack">
                <div className="split"><EvidenceLayerBadge layer="inference" /><ConfidenceMeter value={judgment.confidence === 'proved' || judgment.confidence === 'high' ? 91 : judgment.confidence === 'medium' ? 76 : 48} compact /></div>
                <h3 className="judgment-claim text-pretty">{judgment.claim}</h3>
                {judgment.conditions ? <div className="surface-subtle-box"><strong className="text-xs">成立条件 conditions</strong><p className="text-xs secondary mt-xs">{judgment.conditions}</p></div> : null}
                <div className="grid grid--2">
                  <div className="stack stack--sm">
                    <strong className="text-xs accent-text">支持证据（{judgment.evidence_refs.length}）</strong>
                    {judgment.evidence_refs.map((ref) => <blockquote key={ref.material_id + ref.hash} className="quote-inline text-xs">“{ref.quote ?? ref.material_id}”<span className="mono muted block mt-xs">{shortHash(ref.hash)}</span></blockquote>)}
                  </div>
                  <div className="stack stack--sm">
                    <strong className="text-xs critical-text">反证与限制（{judgment.counter_evidence_refs?.length ?? 0}）</strong>
                    {(judgment.counter_evidence_refs ?? []).map((ref, i) => <blockquote key={`${i}-${ref.hash}`} className="quote-inline quote-inline--warning text-xs">“{ref.quote ?? ref.material_id}”</blockquote>)}
                    {judgment.unknowns?.length ? <div className="unknowns-box"><strong className="text-xs">未知项 unknowns</strong><ul className="plain-list text-xs mt-xs">{judgment.unknowns.map((u) => <li key={u}>· {u}</li>)}</ul></div> : null}
                  </div>
                </div>
                <div className="split permission-footer-row">
                  <PermissionHint allowed={judgment.allowed_actions} />
                  {(judgment.allowed_actions ?? []).includes('publish') ? <Button size="sm" variant="primary" leadingIcon="check" onClick={() => publishJudgment(judgment.id)}>发布判断（会话内）</Button> : null}
                </div>
              </div>
            </Card>
          ))}
        </div>
      ) : null}

      {section === 'actions' ? (
        <div className="page-stack">
          <div className="split"><SectionHeader title="Action 行动链" subtitle="计划 → 审批 → 启动/取消，按钮可用性由 allowed_actions 决定" count={aggregate.actions.length} /><RouterButton to="/action/console" size="sm" variant="outline" trailingIcon="arrow-up-right">四段指挥台</RouterButton></div>
          {aggregate.actions.map((action) => (
            <Card key={action.id} title={action.title} subtitle={<span className="mono">action_id={action.id} · plan_hash={shortHash(action.plan_hash)}</span>} actions={<StatusBadge status={action.status} />}>
              <div className="stack">
                <p className="text-sm">{action.plan}</p>
                <KeyValueList columns={2} items={[{ label: '成功标准 success_criteria', value: action.success_criteria ?? '—' }, { label: '预期产物 expected_artifacts', value: (action.expected_artifacts ?? []).join(', '), mono: true }]} />
                <div className="split permission-footer-row">
                  <PermissionHint allowed={action.allowed_actions} />
                  <div className="cluster">
                    {(action.allowed_actions ?? []).includes('approve') ? <Button size="sm" variant="primary" onClick={() => doActionTransition(action.id, 'approve')}>批准计划</Button> : null}
                    {(action.allowed_actions ?? []).includes('start') ? <Button size="sm" variant="soft" onClick={() => doActionTransition(action.id, 'start')}>启动（会话标记）</Button> : null}
                    {(action.allowed_actions ?? []).includes('cancel') ? <Button size="sm" variant="ghost" onClick={() => doActionTransition(action.id, 'cancel')}>取消</Button> : null}
                  </div>
                </div>
              </div>
            </Card>
          ))}

          {runFeedback ? <Alert tone={runFeedback.ok ? 'success' : 'warning'} title={runFeedback.ok ? 'Run 会话状态已更新' : `执行请求未发出 · ${runFeedback.code}`} onClose={() => setRunFeedback(null)}>{runFeedback.message}</Alert> : null}

          <Card title="Run 执行实例" subtitle="claim / start / finish / cancel 契约展示；演示禁止伪造真实启动" flush>
            <div className="p-md stack">
              {aggregate.runs.map((run) => (
                <div key={run.id} className="run-detail-row">
                  <div className="run-detail-head">
                    <div className="cluster"><strong className="mono">{run.id}</strong><StatusBadge status={run.status} /><Badge tone="neutral">{run.protocol}</Badge></div>
                    <span className="mono text-xs muted">budget {run.budget_tokens?.toLocaleString()} tok / {run.budget_seconds}s</span>
                  </div>
                  <div className="cluster">
                    {(run.allowed_actions ?? []).includes('claim') ? <Button size="sm" variant="soft" onClick={async () => { const r = await source.transitionRun(run.id, 'claim'); setRunFeedback(r); await refresh() }}>认领</Button> : null}
                    {(run.allowed_actions ?? []).includes('start') ? <Button size="sm" variant="outline" onClick={async () => { const r = await source.transitionRun(run.id, 'start'); setRunFeedback(r) }}>请求启动（测试执行闸）</Button> : null}
                    {(run.allowed_actions ?? []).includes('cancel') ? <Button size="sm" variant="ghost" onClick={async () => { const r = await source.transitionRun(run.id, 'cancel'); setRunFeedback(r); await refresh() }}>取消</Button> : null}
                    <Disclosure title="计划与预算契约预览"><pre className="contract-json mono">{JSON.stringify({ run_id: run.id, action_id: run.action_id, idempotency_key: run.idempotency_key, budget_tokens: run.budget_tokens, budget_seconds: run.budget_seconds, artifact_ids: run.artifact_ids }, null, 2)}</pre></Disclosure>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Artifact 核验与验收" subtitle="verify → accept / reject；演示状态变更不冒充已重算文件哈希" flush>
            <div className="p-md grid grid--2">
              {aggregate.artifacts.map((art) => (
                <div key={art.id} className="artifact-card">
                  <div className="split"><strong>{art.title}</strong><StatusBadge status={art.status} label={art.status} /></div>
                  <p className="mono text-xs muted mt-xs">{art.content_ref} · {shortHash(art.content_hash)}</p>
                  <div className="cluster mt-sm">
                    {(art.allowed_actions ?? []).includes('verify') ? <Button size="sm" variant="soft" onClick={() => doArtifact(art.id, 'verify')}>标记核验</Button> : null}
                    {(art.allowed_actions ?? []).includes('accept') ? <Button size="sm" variant="primary" onClick={() => doArtifact(art.id, 'accept')}>验收通过</Button> : null}
                    {(art.allowed_actions ?? []).includes('reject') ? <Button size="sm" variant="ghost" onClick={() => { setArtifactRejectId(art.id); setArtifactRejectReason('') }}>驳回</Button> : null}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      ) : null}

      <Modal open={closeOpen} onClose={() => setCloseOpen(false)} title="关闭案件" footer={<><Button variant="ghost" onClick={() => setCloseOpen(false)}>取消</Button><Button variant="primary" onClick={() => doCaseTransition('close', closeReason)}>确认关闭</Button></>}>
        <TextAreaField label="关闭原因（必填）" value={closeReason} onChange={(e) => { setCloseReason(e.target.value); setCloseError(undefined) }} error={closeError} />
      </Modal>

      <Modal open={materialOpen} onClose={() => setMaterialOpen(false)} title="附加证据材料" description="新增条目只在当前会话可见，hash 字段明确显示待服务端生成，不伪造 sha256 校验通过。" footer={<><Button variant="ghost" onClick={() => setMaterialOpen(false)}>取消</Button><Button variant="primary" onClick={submitMaterial}>附加到本案</Button></>}>
        <div className="stack">
          <TextField label="来源 URL" required value={matUrl} onChange={(e) => setMatUrl(e.target.value)} error={matErrors.url} placeholder="https://example.com/reports/anchor-doc" />
          <TextAreaField label="证据摘要与原文要点" required value={matSummary} onChange={(e) => setMatSummary(e.target.value)} error={matErrors.summary} />
        </div>
      </Modal>

      <Modal open={judgmentOpen} onClose={() => setJudgmentOpen(false)} title="新建人工判断草稿" description="可手动撰写或基于静态演示模板编辑；点击创建不会调用 LLM，也不会自动发布。" footer={<><Button variant="ghost" onClick={() => setJudgmentOpen(false)}>取消</Button><Button variant="primary" onClick={submitJudgment}>保存为草稿</Button></>}>
        <TextAreaField label="判断主张 claim" required value={judgmentClaim} onChange={(e) => setJudgmentClaim(e.target.value)} rows={5} hint="保存后 status=draft，需在卡片上显式点击「发布判断」。" />
      </Modal>

      <Modal open={Boolean(artifactRejectId)} onClose={() => setArtifactRejectId(null)} title="驳回产物" description="驳回原因将进入产物验收审计（演示会话内记录）。" footer={<><Button variant="ghost" onClick={() => setArtifactRejectId(null)}>取消</Button><Button variant="danger" onClick={() => doArtifact(artifactRejectId ?? '', 'reject', artifactRejectReason)}>确认驳回</Button></>}>
        <TextAreaField label="驳回原因" required value={artifactRejectReason} onChange={(e) => setArtifactRejectReason(e.target.value)} placeholder="例如：缺少外部探测前后对比证据…" />
      </Modal>
    </div>
  )
}

export function CaseDetailPage() {
  return <ScenarioBoundary layout="detail" emptyTitle="该场景下暂无案件详情样本"><CaseDetailContent /></ScenarioBoundary>
}

function ReportContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const p = searchParams.get('period')
  const period: 'daily' | 'weekly' | 'monthly' = p === 'weekly' || p === 'monthly' ? p : 'daily'
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '报告样本缺失'} onRetry={query.reload} />

  const issues = query.data.reportIssues.filter((i) => i.period === period)
  const current = issues.find((i) => i.id === selectedId) ?? issues[0]
  if (!current) return <EmptyState title="该周期暂无报告" description="切换日报、周报或月报查看其他周期样本。" />

  const downloadMarkdown = () => {
    const md = `# ${current.title}\n\n> 设计演示静态样本，未连接后端\n\n${current.summary}\n\n## 关键发现\n${current.highlights.map((h) => `- ${h}`).join('\n')}\n\n## 指标摘要\n- 收录量：${current.metrics.intake}\n- 确认情报：${current.metrics.confirmed}\n- 闭环案件：${current.metrics.closed_cases}\n- 知识采用：${current.metrics.adoption}\n`
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${current.id}-demo-report.md`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    toast({ title: '演示报告已下载', description: link.download, tone: 'success' })
  }

  return (
    <div className="page-stack report-page">
      <PageHeader eyebrow="行动产出 / 周期报告" title="研判报告中心" description="日报、周报、月报三周期视图。演示支持浏览器本地生成并下载 Markdown 文件，不请求导出接口。" breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '研判报告' }]} actions={<><Button variant="outline" leadingIcon="copy" onClick={async () => { try { await navigator.clipboard.writeText(current.summary); toast({ title: '摘要已复制到剪贴板', tone: 'success' }) } catch { toast({ title: '浏览器拒绝剪贴板访问', description: '可使用下载 Markdown 获取完整文本。', tone: 'warning' }) } }}>复制摘要</Button><Button variant="primary" leadingIcon="download" onClick={downloadMarkdown}>下载 Markdown</Button></>} />

      <div className="split">
        <Tabs ariaLabel="报告周期" value={period} onChange={(next) => { const params = new URLSearchParams(searchParams); params.set('period', next); setSearchParams(params); setSelectedId(null) }} items={[{ value: 'daily', label: '日报' }, { value: 'weekly', label: '周报' }, { value: 'monthly', label: '月报' }]} />
        <Badge tone="neutral">GET /api/reports/{period}/overview</Badge>
      </div>

      <div className="grid grid--4-8 report-layout">
        <aside className="stack" aria-label="报告期次列表">
          {issues.map((issue) => (
            <button key={issue.id} type="button" className={`report-issue-item ${current.id === issue.id ? 'is-selected' : ''}`} onClick={() => setSelectedId(issue.id)}>
              <div className="split"><strong>{issue.title}</strong><StatusBadge status="published" label="可预览" /></div>
              <p className="muted text-xs mt-xs">{issue.date_label}</p>
              <p className="secondary text-xs mt-xs">{issue.summary}</p>
            </button>
          ))}
        </aside>

        <article className="report-paper" aria-label="报告正文预览">
          <header className="report-paper__head">
            <div className="split"><Badge tone="accent">SecNews Intelligence Brief</Badge><span className="mono muted">{current.id}</span></div>
            <h2>{current.title}</h2>
            <p className="muted mono">生成时间 {current.date_label} · 静态演示样本</p>
          </header>
          <section className="report-paper__section">
            <h3>执行摘要</h3>
            <p className="report-lead text-pretty">{current.summary}</p>
          </section>
          <section className="report-paper__section">
            <h3>核心指标</h3>
            <div className="grid grid--4">
              <MetricCard label="收录总量" value={current.metrics.intake} icon="layers" />
              <MetricCard label="确认情报" value={current.metrics.confirmed} icon="check-circle" tone="accent" />
              <MetricCard label="闭环案件" value={current.metrics.closed_cases} icon="briefcase" />
              <MetricCard label="知识采用" value={current.metrics.adoption} icon="book" />
            </div>
          </section>
          <section className="report-paper__section">
            <h3>关键发现与进展</h3>
            <ol className="report-highlights">{current.highlights.map((h) => <li key={h}>{h}</li>)}</ol>
          </section>
          <section className="report-paper__section">
            <h3>证据与口径脚注</h3>
            <p className="muted text-xs">所有数字均为静态示例数据，字段口径对齐 /api/reports/* 与 v1 领域聚合接口。正式生产报告需绑定数据库快照时间与查询参数。</p>
          </section>
        </article>
      </div>
    </div>
  )
}

export function ReportPage() {
  return <ScenarioBoundary layout="detail"><ReportContent /></ScenarioBoundary>
}

type EventCandidate = DashboardExtras['eventCandidates'][number]

function EventsReviewContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  const [items, setItems] = useState<EventCandidate[]>([])
  const [eventType, setEventType] = useState('all')
  const [threshold, setThreshold] = useState(0.8)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [batchOpen, setBatchOpen] = useState(false)
  const [rejectTarget, setRejectTarget] = useState<EventCandidate | null>(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejectError, setRejectError] = useState<string | undefined>()

  useEffect(() => { if (query.data) setItems(query.data.eventCandidates) }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '候选数据缺失'} onRetry={query.reload} />

  const types = Array.from(new Set(items.map((i) => i.event_type)))
  const visible = items.filter((i) => (eventType === 'all' || i.event_type === eventType))
  const scopeForBatch = selectedIds.length > 0 ? items.filter((i) => selectedIds.includes(i.id) && i.status === 'pending') : items.filter((i) => (eventType === 'all' || i.event_type === eventType) && i.status === 'pending')
  const eligible = scopeForBatch.filter((i) => i.confidence >= threshold)
  const skipped = scopeForBatch.filter((i) => i.confidence < threshold)

  const runBatchApprove = () => {
    const snapshot = [...items]
    const ids = new Set(eligible.map((i) => i.id))
    setItems((prev) => prev.map((i) => ids.has(i.id) ? { ...i, status: 'approved' } : i))
    setSelectedIds([])
    setBatchOpen(false)
    toast({
      title: `批量审定完成：批准 ${eligible.length} 条，跳过 ${skipped.length} 条`,
      description: '仅作用于当前会话；低于置信阈值的候选保持 pending，不会被静默批准。',
      tone: 'success',
      actionLabel: '撤销本批',
      durationMs: 5000,
      onAction: () => setItems(snapshot),
    })
  }

  const submitReject = () => {
    if (!rejectTarget) return
    if (rejectReason.trim().length < 4) { setRejectError('请填写至少 4 个字的明确驳回理由'); return }
    setItems((prev) => prev.map((i) => i.id === rejectTarget.id ? { ...i, status: 'rejected', reject_reason: rejectReason.trim() } : i))
    setRejectTarget(null); setRejectReason(''); setRejectError(undefined)
    toast({ title: '候选已驳回（会话内）', description: '驳回记录与理由已在表格内可见。', tone: 'info' })
  }

  const columns: Column<EventCandidate>[] = [
    { key: 'technique', header: '事件 / 技战术', render: (c) => <div><div className="cluster cluster--tight"><code className="mono accent-text">{c.technique_id}</code><Badge tone="neutral">{c.event_type}</Badge></div><div className="text-2xs muted mt-xs">{c.technique_name}</div></div> },
    { key: 'title', header: '候选证据描述', render: (c) => <div><strong>{c.title}</strong><div className="muted text-2xs mt-xs">{c.source} · {formatDateTime(c.created_at)}</div>{c.reject_reason ? <div className="critical-text text-2xs mt-xs">驳回理由：{c.reject_reason}</div> : null}</div> },
    { key: 'confidence', header: '置信度', render: (c) => <div className="confidence-cell"><strong className={`mono ${c.confidence >= threshold ? 'accent-text' : 'warning-text'}`}>{Math.round(c.confidence * 100)}%</strong><Progress value={c.confidence * 100} showValue={false} size="sm" tone={c.confidence >= threshold ? 'accent' : 'warning'} /></div>, sortValue: (c) => c.confidence },
    { key: 'status', header: '状态', render: (c) => <StatusBadge status={c.status === 'approved' ? 'approved' : c.status === 'rejected' ? 'rejected' : 'pending'} /> },
    { key: 'ops', header: '审定操作', render: (c) => c.status === 'pending' ? <div className="cluster cluster--tight"><Button size="sm" variant="soft" onClick={() => { setItems((prev) => prev.map((x) => x.id === c.id ? { ...x, status: 'approved' } : x)); toast({ title: '已通过单条候选（会话内）', tone: 'success' }) }}>通过</Button><Button size="sm" variant="ghost" onClick={() => { setRejectTarget(c); setRejectReason(''); setRejectError(undefined) }}>驳回</Button></div> : <span className="muted text-2xs">已决</span> },
  ]

  return (
    <div className="page-stack">
      <PageHeader eyebrow="行动域 / MP-2 通稿审核" title="事件与技战术候选人工审定" description="对应 /api/event-technique/candidates。低于置信阈值的候选只跳过、不自动通过，批量结果可 5 秒内撤销。" breadcrumbs={[{ label: '工作台', to: '/work' }, { label: '通稿审核' }]} actions={<Button variant="primary" leadingIcon="square-check" disabled={eligible.length === 0} onClick={() => setBatchOpen(true)}>批量通过符合项（{eligible.length}）</Button>} />

      <div className="grid grid--4">
        <MetricCard label="待审候选" value={items.filter((i) => i.status === 'pending').length} icon="file-search" tone="warning" />
        <MetricCard label="已通过" value={items.filter((i) => i.status === 'approved').length} icon="check-circle" tone="accent" />
        <MetricCard label="已驳回" value={items.filter((i) => i.status === 'rejected').length} icon="x" />
        <MetricCard label="当前置信阈值" value={`${Math.round(threshold * 100)}%`} unit="min_confidence" icon="sliders" note="低于阈值的候选保持 pending" />
      </div>

      <Card title="候选审核工作台" subtitle="支持全量按事件类型批量，或手动勾选部分行；若已勾选则只处理勾选集合" flush actions={
        <div className="cluster">
          <SelectField aria-label="事件类型" value={eventType} onChange={(e) => { setEventType(e.target.value); setSelectedIds([]) }} options={[{ value: 'all', label: '全部事件类型' }, ...types.map((t) => ({ value: t, label: t }))]} />
          <TextField className="threshold-input" aria-label="最低置信阈值" type="number" step="0.05" min="0" max="1" value={threshold} onChange={(e) => setThreshold(Math.min(1, Math.max(0, Number(e.target.value) || 0)))} />
        </div>
      }>
        <DataTable columns={columns} rows={visible} rowKey="id" caption="MP-2 事件技战术候选" selectedKeys={selectedIds} onSelectionChange={setSelectedIds} />
      </Card>

      <Modal open={batchOpen} onClose={() => setBatchOpen(false)} title="确认批量通过候选" description="本次仅批准符合阈值的候选；跳过的候选原样保留待审。" footer={<><Button variant="ghost" onClick={() => setBatchOpen(false)}>取消</Button><Button variant="primary" onClick={runBatchApprove}>确认批准 {eligible.length} 条</Button></>}>
        <div className="stack">
          <KeyValueList columns={2} items={[{ label: '处理范围', value: selectedIds.length > 0 ? `手动勾选 ${selectedIds.length} 条中的待审项` : `当前事件类型（${eventType}）全部待审项` }, { label: '最低置信阈值 min_confidence', value: threshold.toFixed(2), mono: true }, { label: '将批准', value: `${eligible.length} 条`, mono: true }, { label: '将跳过', value: `${skipped.length} 条`, mono: true }]} />
          {skipped.length > 0 ? <Alert tone="warning" title={`${skipped.length} 条因低于阈值被跳过`}>{skipped.map((s) => `${s.technique_id} (${Math.round(s.confidence * 100)}%)`).join('、')}</Alert> : null}
        </div>
      </Modal>

      <Modal open={Boolean(rejectTarget)} onClose={() => setRejectTarget(null)} title="驳回候选映射" description="与生产 rejectId 内联原因表单一致：reason 必填。" footer={<><Button variant="ghost" onClick={() => setRejectTarget(null)}>取消</Button><Button variant="danger" onClick={submitReject}>确认驳回</Button></>}>
        <TextAreaField label="驳回原因" required value={rejectReason} onChange={(e) => { setRejectReason(e.target.value); setRejectError(undefined) }} error={rejectError} placeholder="例如：该行为是已登记备份软件的合法认证…" />
      </Modal>
    </div>
  )
}

export function EventsReviewPage() {
  return <ScenarioBoundary layout="table"><EventsReviewContent /></ScenarioBoundary>
}
