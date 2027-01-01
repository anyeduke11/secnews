import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Badge, ConfidenceMeter, StatusBadge, Tag } from '../components/ui/Status'
import { Button, RouterButton } from '../components/ui/Actions'
import { FilterChip, SearchInput, SegmentedControl, SelectField, Switch, TextAreaField, TextField } from '../components/ui/Inputs'
import { Card, DataTable, KeyValueList, MetricCard, PageHeader, SectionHeader, Steps, Timeline } from '../components/ui/DataDisplay'
import { Alert, EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Modal } from '../components/ui/Overlays'
import { Icon } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { EntityGraph, RadialScore, SignalTrendChart } from '../components/charts/Charts'
import { DeepReadMetaBar, EvidenceLayerBadge, KnowledgeCard, MarkdownBody } from '../components/patterns/WorkbenchPatterns'
import { ScenarioBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import { useDataSource } from '../services/useDataSource'
import type { DashboardExtras, KnowledgeItem } from '../services/contracts'
import { formatDateTime } from '../lib/format'

function KnowledgeDeepReadContent() {
  const params = useParams<{ id: string }>()
  const id = params.id ?? 'ki-1'
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [view, setView] = useState<'fulltext' | 'analysis' | 'related'>('fulltext')
  const [activeChunk, setActiveChunk] = useState<number | null>(null)
  const query = useAsyncData(() => Promise.all([
    source.getDeepRead('knowledge', id), source.listKnowledgeItems(), source.listV1Knowledge(), source.getDashboardExtras(),
  ]), [source, id, resetVersion])

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '深读内容加载失败'} onRetry={query.reload} />
  const [deep, itemsRes, v1Res, extras] = query.data
  const item = itemsRes.items.find((i) => i.id === id)
  const v1 = v1Res.items.find((k) => k.id === id)
  const title = item?.title ?? v1?.title ?? deep.title

  return (
    <div className="page-stack deep-read-page">
      <PageHeader eyebrow={`知识深读 / ${id}`} title={title} description="双栏阅读流：默认先呈现原文全文（P5），右侧同步生命周期、概念、chunks 与推荐条目。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '深读模式' }]} actions={<><RouterButton to={`/deep/knowledge/${id}`} variant="outline" leadingIcon="spark">AI 跨实体判读</RouterButton><Button variant="primary" leadingIcon="clock" onClick={() => toast({ title: '已加入复习候选（会话内）', description: '未写入 /api/reviews 队列，仅演示交互反馈。', tone: 'success' })}>加入复习</Button></>} />

      <div className="split deep-view-bar">
        <SegmentedControl ariaLabel="深读内容层级" value={view} onChange={setView} options={[
          { value: 'fulltext', label: '① 原文全文', icon: 'book' },
          { value: 'analysis', label: '② AI 深读摘要', icon: 'spark' },
          { value: 'related', label: '③ 关联知识', icon: 'network' },
        ]} />
        <span className="muted text-xs">P5 原则：先全文 → 后摘要 → 再知识</span>
      </div>

      <div className="grid grid--8-4 deep-read-columns">
        <article className="surface-panel reading-surface">
          <div className="reading-meta cluster">
            <Badge tone="info">{item?.source ?? 'secnews_archive'}</Badge>
            {item?.tags.map((t) => <Tag key={t}>{t}</Tag>)}
            <span className="mono muted text-xs">更新 {formatDateTime(item?.updated_at)}</span>
          </div>
          {view === 'fulltext' ? (
            <div className="fulltext-prose">
              <p className="reading-lead text-pretty">{item ? `本条知识围绕「${item.topic ?? '安全运营'}」整理，原始材料经过去重与全文快照归档。以下正文为静态演示全文样本，保留完整论证顺序而非截断摘要。` : deep.summary}</p>
              {extras.fulltextSections.map((section, i) => (
                <section key={section.anchor} id={section.anchor} className={`reading-section ${activeChunk === i ? 'is-highlighted' : ''}`}>
                  <h2>{section.title}</h2>
                  {section.body.split('\n\n').map((p, j) => <p key={j} className="text-pretty">{p}</p>)}
                  {item && i === 0 ? <p className="text-pretty">本条目的核心概念包括：{item.concepts.join('、')}。阅读时请区分概念本身的定义与在特定资产环境中的适用条件。</p> : null}
                </section>
              ))}
              <section className={`reading-section ${activeChunk === 3 ? 'is-highlighted' : ''}`}>
                <h2>四、实践检查清单</h2>
                <ul className="plain-list reading-checklist"><li>确认原始来源域名为权威发布者，未经过多层转载改写。</li><li>核对版本区间、配置前提与反例是否同时满足。</li><li>将外部引用绑定到 EvidenceRef（hash + offset + quote）。</li><li>执行前确认变更授权与回滚步骤已被第二人复核。</li></ul>
              </section>
            </div>
          ) : view === 'analysis' ? (
            <div className="stack">
              <DeepReadMetaBar meta={deep.meta} />
              {deep.sections.map((section) => (
                <section key={section.key} className="analysis-section-card">
                  <div className="split"><h3>{section.title}</h3><EvidenceLayerBadge layer={section.tone === 'analysis' ? 'inference' : section.tone === 'action' ? 'decision' : 'fact'} /></div>
                  <MarkdownBody text={section.body} />
                </section>
              ))}
            </div>
          ) : (
            <div className="grid grid--2">
              {itemsRes.items.filter((i) => i.id !== id).slice(0, 6).map((related) => <KnowledgeCard key={related.id} item={related} />)}
            </div>
          )}
        </article>

        <aside className="stack deep-rail">
          <Card title="原文定位 Chunks" subtitle="点击高亮对应阅读段落">
            <div className="chunk-list">
              {['公告背景与影响范围', '攻击链与版本条件', '内部资产条件映射', '实践检查清单'].map((label, i) => (
                <button key={label} type="button" className={`chunk-button ${activeChunk === i ? 'is-active' : ''}`} onClick={() => { setView('fulltext'); setActiveChunk(i); document.getElementById(['sec-bg', 'sec-condition', 'sec-map', ''][i] || '')?.scrollIntoView?.({ block: 'center' }) }}>
                  <span className="mono">CHK-{String(i + 1).padStart(2, '0')}</span><span>{label}</span>
                </button>
              ))}
            </div>
          </Card>
          <Card title="生命周期与概念" subtitle="KnowledgeItem 元数据">
            <Timeline items={[
              { id: '1', title: '收录入库', time: formatDateTime(item?.ingested_at ?? '2026-11-12T08:00:00Z'), description: `来源 ${item?.source ?? 'secnews'}`, tone: 'neutral' },
              { id: '2', title: item?.compiled ? '完成编译' : '等待编译', description: item?.compiled ? '已生成概念关联与向量索引' : '仍在待编译队列', tone: item?.compiled ? 'accent' : 'warning' },
              { id: '3', title: '最近修订', time: formatDateTime(item?.updated_at), description: '保留 append-only 历史版本', tone: 'success' },
            ]} />
            <div className="cluster mt-sm">{(item?.concepts ?? ['攻击面收敛', '证据保全']).map((c) => <Tag key={c}>{c}</Tag>)}</div>
          </Card>
          <Card title="推荐继续阅读">
            <div className="stack stack--sm">
              {itemsRes.items.filter((i) => i.id !== id).slice(0, 3).map((r) => <Link key={r.id} to={`/knowledge/deep-read/${r.id}`} className="related-read-link"><strong>{r.title}</strong><span className="muted text-xs">掌握度 {Math.round(r.mastery * 100)}%</span></Link>)}
            </div>
          </Card>
        </aside>
      </div>
    </div>
  )
}

export function KnowledgeDeepReadPage() {
  return <ScenarioBoundary layout="detail"><KnowledgeDeepReadContent /></ScenarioBoundary>
}

type LocalTask = { id: string; name: string; type: string; status: 'queued' | 'cancelled'; detail: string }

function KnowledgePipelineContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const stepParam = searchParams.get('step')
  const step: 'import' | 'process' | 'compile' | 'compound' = stepParam === 'process' || stepParam === 'compile' || stepParam === 'compound' ? stepParam : 'import'
  const setStep = (next: string) => { const p = new URLSearchParams(searchParams); p.set('step', next); setSearchParams(p) }
  const query = useAsyncData(() => Promise.all([source.listKnowledgeItems(), source.getGraphSnapshot(), source.getDashboardExtras()]), [source, resetVersion])

  const [fileReport, setFileReport] = useState<{ name: string; size: number; links: number; error?: string } | null>(null)
  const [readingFile, setReadingFile] = useState(false)
  const [conflictChoices, setConflictChoices] = useState<Record<string, string>>({ c1: 'keep_local', c2: 'pending' })
  const [processSearch, setProcessSearch] = useState('')
  const [itemDialog, setItemDialog] = useState<KnowledgeItem | null>(null)
  const [conceptDialog, setConceptDialog] = useState<string | null>(null)
  const [tasks, setTasks] = useState<LocalTask[]>([
    { id: 'task-sample-1', name: '增量编译：12 月安全研究收藏', type: 'compile', status: 'queued', detail: '静态任务样本 · 未在真实队列运行' },
  ])
  const [compileScope, setCompileScope] = useState('uncompiled')
  const [forceRecompile, setForceRecompile] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [manualTaskOpen, setManualTaskOpen] = useState(false)
  const [manualType, setManualType] = useState('compile')
  const [manualTopic, setManualTopic] = useState('')
  const [manualError, setManualError] = useState<string | undefined>()
  const [drafts, setDrafts] = useState<DashboardExtras['contentDrafts']>([])
  const [editingDraft, setEditingDraft] = useState<DashboardExtras['contentDrafts'][number] | null>(null)
  const [draftBody, setDraftBody] = useState('')
  const [selectedDay, setSelectedDay] = useState<number | null>(null)
  const navigate = useNavigate()

  useEffect(() => { if (query.data) setDrafts(query.data[2].contentDrafts) }, [query.data])
  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '流水线数据加载失败'} onRetry={query.reload} />
  const [itemsRes, graph] = query.data

  const handleBookmarkFile = async (file: File | undefined) => {
    if (!file) return
    setReadingFile(true)
    try {
      const text = await file.text()
      if (file.name.toLowerCase().endsWith('.json')) {
        const parsed: unknown = JSON.parse(text)
        const countUrls = (value: unknown): number => {
          if (!value || typeof value !== 'object') return 0
          if (Array.isArray(value)) return value.reduce((sum, child) => sum + countUrls(child), 0)
          const record = value as Record<string, unknown>
          return (typeof record.url === 'string' ? 1 : 0) + Object.values(record).reduce<number>((sum, child) => sum + countUrls(child), 0)
        }
        setFileReport({ name: file.name, size: file.size, links: countUrls(parsed) })
      } else {
        const matches = text.match(/href\s*=\s*["'][^"']+["']/gi) ?? []
        setFileReport({ name: file.name, size: file.size, links: matches.length })
      }
      toast({ title: '本地文件语法预检完成', description: '文件仅在浏览器内读取，未上传到任何服务器。', tone: 'success' })
    } catch (error) {
      setFileReport({ name: file.name, size: file.size, links: 0, error: error instanceof Error ? error.message : 'JSON 解析失败' })
    } finally {
      setReadingFile(false)
    }
  }

  const submitCompilePreview = () => {
    const id = `task-local-${Date.now().toString(36)}`
    setTasks((prev) => [{ id, name: `${compileScope === 'uncompiled' ? '未编译增量' : '指定范围'}编译（force=${forceRecompile}）`, type: 'compile_preview', status: 'queued', detail: '仅本地任务列表预览 · 未提交调度器' }, ...prev])
    setPreviewOpen(false)
    toast({ title: '已加入演示任务监视器（未实际派发）', description: '后端对应 POST /api/knowledge/tasks；演示未创建后台进程。', tone: 'info' })
  }

  const submitManualTask = () => {
    if (manualTopic.trim().length < 2) { setManualError('请填写任务主题或目录路径'); return }
    setTasks((prev) => [{ id: `manual-${Date.now().toString(36)}`, name: manualTopic.trim(), type: manualType, status: 'queued', detail: '手动任务表单预览（未写后端）' }, ...prev])
    setManualTaskOpen(false); setManualTopic(''); setManualError(undefined)
    toast({ title: '手动任务已加入本地预览列表', description: '状态保持 queued 预览，不伪造 succeeded 执行日志。', tone: 'success' })
  }

  const calOffset = 1 // 2026-12-01 为周二，周一首列偏移 1
  const days = Array.from({ length: 31 }, (_, i) => i + 1)
  const draftDays: Record<number, string> = { 3: 'published', 12: 'review', 18: 'draft', 26: 'review', 31: 'draft' }

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 加工流水线" title="知识加工四步流水线" description="导入 → 处理数据 → 编译入库 → 复利沉淀。旧深链 /knowledge/import|process|compile|compound 均映射到对应 ?step=。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '加工流水线' }]} actions={<RouterButton to="/knowledge" variant="outline">返回总览</RouterButton>} />

      <div className="pipeline-step-tabs" role="tablist" aria-label="流水线步骤">
        {[
          { key: 'import', label: '1. 信息导入', desc: 'Cubox / 书签 / URL / Obsidian' },
          { key: 'process', label: '2. 处理数据', desc: '图谱 / 概念 / 联邦搜索' },
          { key: 'compile', label: '3. 知识编译', desc: '任务预览 / SOUL / 健康度' },
          { key: 'compound', label: '4. 知识复利', desc: '路径 / 掌握度 / 创作日历' },
        ].map((item) => (
          <button key={item.key} type="button" role="tab" aria-selected={step === item.key} className={`pipeline-step-tab ${step === item.key ? 'is-active' : ''}`} onClick={() => setStep(item.key)}>
            <strong>{item.label}</strong><span>{item.desc}</span>
          </button>
        ))}
      </div>

      {step === 'import' ? (
        <div className="page-stack">
          <div className="grid grid--4">
            {[
              { name: 'Cubox 同步', status: '已连接（样本）', desc: '增量拉取收藏夹与标签，支持进度轮询', action: '预览同步说明' },
              { name: '书签 JSON / HTML', status: '本地预检可用', desc: '浏览器内解析文件语法，不上传文件内容', action: '触发下方文件预检' },
              { name: 'Obsidian Vault', status: '目录桥接示意', desc: 'Markdown + YAML frontmatter 映射为知识条目', action: '查看路径规则' },
              { name: '手动 URL 导入', status: '入口已就绪', desc: '真实接口 POST /api/kl/import/url', action: '去雷达导入 URL' },
            ].map((card, idx) => (
              <Card key={card.name} title={card.name} actions={<Badge tone={idx === 1 ? 'accent' : 'neutral'}>{idx + 1}</Badge>} footer={<Button size="sm" variant="outline" onClick={() => {
                if (idx === 3) { navigate('/'); return }
                toast({ title: card.name, description: idx === 1 ? '请使用下方文件选择框在本地解析书签。' : card.desc, tone: 'info' })
              }}>{card.action}</Button>}>
                <Badge tone={idx === 1 ? 'success' : 'neutral'} dot>{card.status}</Badge><p className="muted text-xs mt-sm">{card.desc}</p>
              </Card>
            ))}
          </div>
          {idxLinkNotice()}

          <div className="grid grid--2">
            <Card title="书签文件本地语法预检" subtitle="支持浏览器导出的 JSON 或 HTML 书签文件；只读取本地 File API">
              <div className="stack">
                <div className="cluster">
                  <label className="btn btn--outline btn--md">
                    <Icon name="paperclip" size={16} />
                    <span>{readingFile ? '正在解析…' : '选择书签文件预检'}</span>
                    <input type="file" accept=".json,.html,.htm,application/json,text/html" className="sr-only" onChange={(e) => { void handleBookmarkFile(e.target.files?.[0]); e.currentTarget.value = '' }} />
                  </label>
                  <span className="muted text-xs">文件内容绝不离开浏览器</span>
                </div>
                {fileReport ? (
                  fileReport.error ? (
                    <Alert tone="critical" title="文件解析失败（fail loud） · FILE_PARSE_ERROR">{fileReport.name}：{fileReport.error}。请确认 JSON 格式有效或为标准 HTML 书签导出文件。</Alert>
                  ) : (
                    <div className="quote-panel">
                      <div className="split"><strong>{fileReport.name}</strong><Badge tone="accent">语法预检通过</Badge></div>
                      <KeyValueList columns={3} items={[{ label: '文件大小', value: `${(fileReport.size / 1024).toFixed(1)} KB`, mono: true }, { label: '解析到链接数', value: fileReport.links, mono: true }, { label: '服务端去重', value: '未执行（未连接后端）' }]} />
                    </div>
                  )
                ) : <p className="muted text-xs">尚未选择文件。也可在下方查看固定的同步冲突快照样本。</p>}
              </div>
            </Card>

            <Card title="同步冲突快照" subtitle="SourceCards 冲突处理预览（选择只改会话状态）">
              <DataTable caption="同步冲突列表" rowKey="id" rows={[
                { id: 'c1', title: '边界响应手册.md', local: '本地 r4（12-30 修改）', remote: 'Cubox r3（12-28 修改）' },
                { id: 'c2', title: 'ATT&CK 映射表.md', local: '本地新增段落 B', remote: '远端更新标签字段' },
              ]} columns={[
                { key: 'title', header: '条目', render: (r) => <strong>{r.title}</strong> },
                { key: 'choice', header: '处理策略', render: (r) => <SelectField aria-label={`${r.title} 冲突策略`} value={conflictChoices[r.id]} onChange={(e) => setConflictChoices((prev) => ({ ...prev, [r.id]: e.target.value }))} options={[{ value: 'keep_local', label: '保留本地快照' }, { value: 'use_remote', label: '采用远端版本' }, { value: 'pending', label: '稍后人工对比' }]} /> },
              ]} />
            </Card>
          </div>
        </div>
      ) : null}

      {step === 'process' ? (
        <div className="page-stack">
          <div className="surface-panel filter-toolbar">
            <SearchInput value={processSearch} onChange={(e) => setProcessSearch(e.target.value)} onClear={() => setProcessSearch('')} placeholder="联邦搜索：同时过滤本地条目与概念…" containerClassName="process-search" />
            <div className="cluster">
              {Array.from(new Set(itemsRes.items.flatMap((i) => i.concepts))).slice(0, 6).map((concept) => <FilterChip key={concept} active={processSearch === concept} onClick={() => setProcessSearch(concept)}>概念：{concept}</FilterChip>)}
            </div>
          </div>
          <div className="grid grid--5-7">
            <Card title="条目筛选器与联邦结果" subtitle="点击条目或概念标签打开独立详情弹窗" flush>
              <div className="p-md stack stack--sm">
                {itemsRes.items.filter((i) => !processSearch || `${i.title} ${i.tags.join(' ')} ${i.concepts.join(' ')}`.toLowerCase().includes(processSearch.toLowerCase())).map((item) => (
                  <div key={item.id} className="process-item-row">
                    <button type="button" className="link-button strong-link" onClick={() => setItemDialog(item)}>{item.title}</button>
                    <div className="cluster cluster--tight mt-xs">{item.concepts.map((c) => <button key={c} type="button" className="concept-chip" onClick={() => setConceptDialog(c)}>{c}</button>)}</div>
                  </div>
                ))}
              </div>
            </Card>
            <Card title="SecurityGraph · ATT&CK / CVE 实体投影" subtitle="security_graph gate 控制同步任务，不影响 core 图谱查询" flush>
              <div className="p-md"><EntityGraph nodes={graph.nodes.filter((n) => ['cve', 'technique', 'product'].includes(n.type)).slice(0, 9)} edges={graph.edges} compact /></div>
            </Card>
          </div>
          <Modal open={Boolean(itemDialog)} onClose={() => setItemDialog(null)} title="ItemDetailDialog · 条目详情" description="对应生产 KnowledgeProcess.tsx 的条目详情弹窗。" footer={<RouterButton to={itemDialog ? `/knowledge/deep-read/${itemDialog.id}` : '/knowledge'} variant="primary">进入双栏深读</RouterButton>}>
            {itemDialog ? <div className="stack"><KnowledgeCard item={itemDialog} /><KeyValueList columns={2} items={[{ label: 'source_url', value: itemDialog.source_url, mono: true }, { label: '来源', value: itemDialog.source }, { label: 'domain / topic', value: `${itemDialog.domain} / ${itemDialog.topic}` }, { label: 'difficulty', value: itemDialog.difficulty ?? '—' }]} /></div> : null}
          </Modal>
          <Modal open={Boolean(conceptDialog)} onClose={() => setConceptDialog(null)} title={`ConceptDetailDialog · ${conceptDialog ?? ''}`} description="概念详情弹窗展示关联条目与图谱邻接关系。">
            <div className="stack">
              <div className="cluster"><Badge tone="accent">entity_type=concept</Badge><Badge tone="neutral">slug={conceptDialog}</Badge></div>
              <p className="text-xs secondary">关联到以下知识条目（点击可在条目详情中继续查看）：</p>
              {itemsRes.items.filter((i) => i.concepts.includes(conceptDialog ?? '')).map((item) => <Button key={item.id} variant="outline" fullWidth onClick={() => { setConceptDialog(null); setItemDialog(item) }}>{item.title}</Button>)}
            </div>
          </Modal>
        </div>
      ) : null}

      {step === 'compile' ? (
        <div className="page-stack">
          <div className="grid grid--7-5">
            <Card title="编译触发预览" subtitle="先预览影响范围与规则，再二次确认提交；演示不派发后台任务">
              <div className="stack">
                <SelectField label="编译范围" value={compileScope} onChange={(e) => setCompileScope(e.target.value)} options={[{ value: 'uncompiled', label: '仅未编译条目（compiled=false）' }, { value: 'recent', label: '近 7 天更新条目' }, { value: 'all', label: '全量重新索引' }]} />
                <Switch label="强制覆盖已有概念映射" description="默认关闭；开启后可能增加 LLM token 消耗" checked={forceRecompile} onCheckedChange={setForceRecompile} />
                <div className="cluster"><Button variant="primary" leadingIcon="eye" onClick={() => setPreviewOpen(true)}>生成预览并确认</Button><Button variant="outline" leadingIcon="plus" onClick={() => setManualTaskOpen(true)}>提交手动任务</Button></div>
              </div>
            </Card>
            <Card title="SOUL 画像与健康度" subtitle="兴趣域与知识库结构健康指标">
              <div className="cluster">{['供应链安全 ×1.24', '边界应急 ×1.18', 'AI 代理安全 ×1.16', '合规通报 ×1.06'].map((t) => <Tag key={t}>{t}</Tag>)}</div>
              <div className="cluster mt-sm health-scores"><RadialScore value={94} label="元数据完整" /><RadialScore value={91} label="引用可达" /><RadialScore value={83} label="编译新鲜" tone="warning" /></div>
            </Card>
          </div>
          <Card title="任务监视器 TaskMonitor" subtitle="区分真实运行账本与本地排队预览；取消只作用于本地预览项" flush actions={<Badge tone="neutral">本地预览 {tasks.length} 项</Badge>}>
            <div className="p-md stack stack--sm">
              {tasks.map((task) => (
                <div key={task.id} className="task-monitor-row">
                  <div><strong>{task.name}</strong><p className="mono muted text-xs">{task.id} · {task.type} · {task.detail}</p></div>
                  <div className="cluster"><Badge tone={task.status === 'queued' ? 'warning' : 'neutral'}>{task.status === 'queued' ? '本地排队预览' : '已取消预览'}</Badge>{task.status === 'queued' ? <Button size="sm" variant="ghost" onClick={() => setTasks((prev) => prev.map((t) => t.id === task.id ? { ...t, status: 'cancelled' } : t))}>取消预览</Button> : null}</div>
                </div>
              ))}
            </div>
          </Card>
          <Card title="联邦编译状态" subtitle="跨 wiki 与 v1 知识存储状态">
            <div className="grid grid--3">
              <StatusLegendLine label="SQLite HOT 投影" status="healthy" note="FTS 索引同步正常" />
              <StatusLegendLine label="llm-wiki-2.0 真源" status="healthy" note="Markdown + YAML 只经 paths.py 写入" />
              <StatusLegendLine label="外部联邦搜索" status="degraded" note="远端响应 P95 偏高，结果已标记来源" />
            </div>
          </Card>

          <Modal open={previewOpen} onClose={() => setPreviewOpen(false)} title="编译预览确认 Dialog" description="生产对应 CompileTrigger 预览确认流。" footer={<><Button variant="ghost" onClick={() => setPreviewOpen(false)}>取消</Button><Button variant="primary" onClick={() => submitCompilePreview()}>加入本地任务预览</Button></>}>
            <div className="stack">
              <KeyValueList columns={2} items={[{ label: '选择范围', value: compileScope }, { label: '强制重编译', value: String(forceRecompile), mono: true }, { label: '预计扫描条目（样本）', value: compileScope === 'uncompiled' ? '3 条' : compileScope === 'recent' ? '7 条' : `${itemsRes.total} 条`, mono: true }, { label: '预计调用模型', value: 'DeepReason A（预览估值）' }]} />
              <Alert tone="warning" title="演示不会真实执行编译">确认后仅在下方 TaskMonitor 添加一条「本地排队预览」，不会向调度器或 LLM 发送请求。</Alert>
            </div>
          </Modal>

          <Modal open={manualTaskOpen} onClose={() => setManualTaskOpen(false)} title="手动任务 TaskSubmitDialog" description="生产对应 /api/knowledge/tasks 手动任务提交。" footer={<><Button variant="ghost" onClick={() => setManualTaskOpen(false)}>取消</Button><Button variant="primary" onClick={submitManualTask}>添加到本地预览</Button></>}>
            <div className="stack">
              <SelectField label="任务类型 task_type" value={manualType} onChange={(e) => setManualType(e.target.value)} options={[{ value: 'compile', label: 'compile · 知识编译' }, { value: 'extract_concepts', label: 'extract_concepts · 概念抽取' }, { value: 'reembed', label: 'reembed · 向量重建' }]} />
              <TextField label="目标主题或目录" required value={manualTopic} onChange={(e) => { setManualTopic(e.target.value); setManualError(undefined) }} error={manualError} placeholder="例如：供应链安全" />
            </div>
          </Modal>
        </div>
      ) : null}

      {step === 'compound' ? (
        <div className="page-stack">
          <div className="grid grid--7-5">
            <Card title="领域掌握度" subtitle="MasteryGauge 四维能力画像">
              <div className="grid grid--4 mastery-gauges"><RadialScore value={84} label="应急处置" /><RadialScore value={72} label="身份认证" /><RadialScore value={58} label="供应链" tone="warning" /><RadialScore value={79} label="AI 安全" /></div>
            </Card>
            <Card title="学习路径 LearningPanel" subtitle="按前置知识与掌握度缺口推荐">
              <Steps current={1} items={[
                { key: 'a', label: '证据与研判基础', status: 'done', detail: '完成 8/8 卡片' },
                { key: 'b', label: '检测规则工程', status: 'current', detail: '进度 64%' },
                { key: 'c', label: '主动威胁狩猎', status: 'pending', detail: '前置完成后解锁推荐' },
              ]} />
            </Card>
          </div>
          <div className="grid grid--5-7">
            <Card title="创作日历 · 2026 年 12 月" subtitle="点击有标记日期筛选右侧草稿">
              <div className="calendar-week-head">{['一', '二', '三', '四', '五', '六', '日'].map((d) => <span key={d}>{d}</span>)}</div>
              <div className="content-calendar">
                {Array.from({ length: calOffset }, (_, i) => <span key={`blank-${i}`} />)}
                {days.map((day) => (
                  <button key={day} type="button" className={`calendar-day ${draftDays[day] ? `has-${draftDays[day]}` : ''} ${selectedDay === day ? 'is-selected' : ''}`.trim()} onClick={() => setSelectedDay(selectedDay === day ? null : day)} aria-label={`12月${day}日${draftDays[day] ? `，有${draftDays[day]}草稿` : ''}`}>
                    <span className="mono">{day}</span>{draftDays[day] ? <i aria-hidden="true" /> : null}
                  </button>
                ))}
              </div>
              <div className="cluster mt-sm text-2xs muted"><span>● 草稿</span><span>● 审核中</span><span>● 已排期</span>{selectedDay ? <Button size="sm" variant="ghost" onClick={() => setSelectedDay(null)}>取消日期筛选 ({selectedDay}日)</Button> : null}</div>
            </Card>
            <Card title="草稿箱 ContentDraftList" subtitle="编辑后实时保存在会话内">
              <div className="stack">
                {drafts.filter((d) => selectedDay === null || d.updated_at.includes(`-12-`) && (selectedDay === 31 ? true : false)).map((draft) => (
                  <div key={draft.id} className="draft-row">
                    <div><strong>{draft.title}</strong><div className="cluster mt-xs"><Badge tone="neutral">{draft.type}</Badge><StatusBadge status={draft.status === 'draft' ? 'draft' : draft.status === 'review' ? 'review' : 'queued'} label={draft.status} /><span className="mono muted text-xs">{formatDateTime(draft.updated_at)}</span></div></div>
                    <Button size="sm" variant="outline" onClick={() => { setEditingDraftSafe(draft) }}>编辑</Button>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Modal open={Boolean(editingDraft)} onClose={() => setEditingDraftSafe(null)} title={editingDraft ? `编辑草稿：${editingDraft.title}` : '编辑草稿'} footer={<><Button variant="ghost" onClick={() => setEditingDraftSafe(null)}>取消</Button><Button variant="primary" onClick={() => { if (!editingDraft || !draftBody.trim()) return; setDrafts((prev) => prev.map((d) => d.id === editingDraft.id ? { ...d, body: d.body + '\n\n补充说明：' + draftBody.trim() } : d)); setEditingDraftSafe(null); toast({ title: '草稿已在会话内更新', tone: 'success' }) }}>保存草稿</Button></>}>
            <TextAreaField label="草稿正文（纯文本编辑）" value={draftBody} onChange={(e) => setDraftBody(e.target.value)} rows={6} />
          </Modal>
        </div>
      ) : null}
    </div>
  )

  function idxLinkNotice() {
    return <div className="inline-cta-strip"><span>想直接添加单条情报 URL？前往资讯雷达的「导入 URL」弹窗。</span><RouterButton to="/" size="sm" variant="soft" trailingIcon="arrow-right">前往雷达导入</RouterButton></div>
  }

  function setEditingDraftSafe(draft: DashboardExtras['contentDrafts'][number] | null) {
    setEditingDraft(draft)
    setDraftBody(draft?.body ?? '')
  }
}

function StatusLegendLine({ label, status, note }: { label: string; status: string; note: string }) {
  return <div className="status-line-card"><StatusBadge status={status} /><strong>{label}</strong><span className="muted text-xs">{note}</span></div>
}

export function KnowledgePipelinePage() {
  return <ScenarioBoundary layout="detail"><KnowledgePipelineContent /></ScenarioBoundary>
}


function KnowledgeReviewContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.listReviewCards(), [source, resetVersion])
  const [queue, setQueue] = useState<string[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [flipped, setFlipped] = useState(false)
  const [completed, setCompleted] = useState<Array<{ id: string; grade: number }>>([])
  const [grading, setGrading] = useState(false)

  useEffect(() => {
    if (!query.data) return
    setQueue(query.data.map((c) => c.id))
    setActiveId(query.data[0]?.id ?? null)
    setCompleted([])
    setFlipped(false)
  }, [query.data, resetVersion])

  const current = query.data?.find((c) => c.id === (activeId && queue.includes(activeId) ? activeId : queue[0]))

  const grade = async (value: number) => {
    if (!current || grading) return
    setGrading(true)
    const snapshotQueue = [...queue]
    const snapshotCompleted = [...completed]
    const updated = await source.gradeReview(current.id, value)
    setGrading(false)
    if (!updated) { toast({ title: '复习评分无效', description: '评分必须是 0–5 的整数。', tone: 'critical' }); return }
    const nextQueue = queue.filter((id) => id !== current.id)
    setQueue(nextQueue)
    setActiveId(nextQueue[0] ?? null)
    setCompleted((prev) => [...prev, { id: current.id, grade: value }])
    setFlipped(false)
    toast({
      title: `已记录评分 ${value}（会话内 SM-2 预览）`,
      description: `下次间隔预览 ${updated.interval_days} 天；未写后端 /api/reviews。`,
      tone: 'success',
      durationMs: 5000,
      actionLabel: '撤销评分',
      onAction: () => {
        setQueue(snapshotQueue)
        setActiveId(current.id)
        setCompleted(snapshotCompleted)
        setFlipped(false)
      },
    })
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement
      if (target.matches('input, textarea, select')) return
      if (e.key === ' ') { e.preventDefault(); setFlipped((v) => !v) }
      if (flipped && /^[0-5]$/.test(e.key)) void grade(Number(e.key))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [flipped, current, grading, queue, completed])

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '复习队列加载失败'} onRetry={query.reload} />
  const initialTotal = query.data.length

  return (
    <div className="page-stack">
      <PageHeader eyebrow="知识库 / 间隔复习" title="SM-2 间隔复习" description="先尝试回忆再翻面；使用 0–5 完整评分（键盘 0–5，空格翻面）。每次评分后 5 秒内可撤销。" breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '间隔复习' }]} actions={<Badge tone="accent">进度 {completed.length} / {initialTotal}</Badge>} />

      <div className="grid grid--4">
        <MetricCard label="到期剩余" value={queue.length} icon="clock" tone={queue.length > 0 ? 'warning' : 'accent'} note="当前演示队列" />
        <MetricCard label="本次已复习" value={completed.length} icon="check-circle" tone="accent" note="会话内完成计数" />
        <MetricCard label="平均历史间隔" value={query.data.length ? (query.data.reduce((s, c) => s + c.interval_days, 0) / query.data.length).toFixed(1) : '0'} unit="天" icon="calendar" />
        <MetricCard label="算法参数" value="SM-2" icon="cpu" note="grade ∈ [0, 5]" />
      </div>

      <div className="grid grid--4-8 review-layout">
        <aside className="surface-panel stack" aria-label="复习队列">
          <SectionHeader title="到期队列" subtitle="点击卡片切换练习顺序" count={queue.length} />
          {queue.length === 0 ? <p className="muted text-xs">当前队列已清空，可完成最后一张卡片后查看结算页。</p> : queue.map((id, index) => {
            const card = query.data!.find((c) => c.id === id)!
            const isActive = current?.id === id
            return (
              <button key={id} type="button" className={`review-queue-item ${isActive ? 'is-current' : ''}`} onClick={() => { setActiveId(id); setFlipped(false) }}>
                <span className="mono muted text-xs">{String(index + 1).padStart(2, '0')}</span>
                <span className="review-queue-copy"><strong>{card.front}</strong><small>{card.tags.join(' · ')}</small></span>
              </button>
            )
          })}
        </aside>

        <div className="stack">
          {current ? (
            <Card className="review-main-card" title={`当前卡片 · ${current.knowledge_id}`} actions={<Badge tone="neutral">间隔 {current.interval_days}d · reps {current.reps}</Badge>}>
              <div className="stack stack--lg">
                <div className="cluster">{(current.tags ?? []).map((tag) => <Tag key={tag}>{tag}</Tag>)}</div>
                <button type="button" className={`review-flashcard review-flashcard--large ${flipped ? 'is-flipped' : ''}`} onClick={() => setFlipped((v) => !v)} aria-expanded={flipped}>
                  <span className="eyebrow-sm">{flipped ? '参考答案 · 评估你的回忆准确度' : '问题 · 点击或按空格查看答案'}</span>
                  <strong className="review-flashcard__front">{flipped ? current.back : current.front}</strong>
                  {flipped ? <p className="muted text-xs">原正面问题：{current.front}</p> : <p className="muted">提示：{current.hint}</p>}
                </button>
                {flipped ? (
                  <div className="sm2-grades" role="group" aria-label="SM-2 0–5 评分">
                    {[
                      { v: 0, label: '0 完全遗忘', tone: 'danger' as const },
                      { v: 1, label: '1 错误有印象', tone: 'outline' as const },
                      { v: 2, label: '2 困难勉强', tone: 'outline' as const },
                      { v: 3, label: '3 困难正确', tone: 'soft' as const },
                      { v: 4, label: '4 良好', tone: 'soft' as const },
                      { v: 5, label: '5 轻松秒答', tone: 'primary' as const },
                    ].map((btn) => <Button key={btn.v} variant={btn.tone} size="sm" onClick={() => grade(btn.v)} disabled={grading}><kbd className="kbd">{btn.v}</kbd> {btn.label}</Button>)}
                  </div>
                ) : <Button variant="primary" size="lg" fullWidth onClick={() => setFlipped(true)} trailingIcon="eye">翻开答案（Space）</Button>}
              </div>
            </Card>
          ) : (
            <div className="surface-panel">
              <EmptyState icon="check-circle" title="今日到期复习已全部完成" description={`本次完成 ${completed.length} 张卡片的复习决策。撤销最后一次评分可返回队列修正。`} action={<Button variant="primary" onClick={() => { setQueue(query.data!.map((c) => c.id)); setCompleted([]); setActiveId(query.data![0]?.id ?? null); setFlipped(false) }}>重新练习本组样本</Button>} />
            </div>
          )}

          <Card title="未来 7 天到期预测" subtitle="GET /api/reviews/forecast 形状样本">
            <SignalTrendChart data={[{ label: '01-01', volume: 6, verified: 3 }, { label: '01-02', volume: 4, verified: 2 }, { label: '01-03', volume: 9, verified: 5 }, { label: '01-04', volume: 3, verified: 1 }, { label: '01-05', volume: 7, verified: 4 }, { label: '01-06', volume: 5, verified: 3 }, { label: '01-07', volume: 8, verified: 4 }]} height={180} />
          </Card>
        </div>
      </div>
    </div>
  )
}

export function KnowledgeReviewPage() {
  return <ScenarioBoundary layout="detail" emptyTitle="今日没有到期复习卡"><KnowledgeReviewContent /></ScenarioBoundary>
}

function CrossDeepReadContent() {
  const params = useParams<{ type: string; id: string }>()
  const entityType = params.type ?? 'hotspot'
  const entityId = params.id ?? 'hs-1041'
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDeepRead(entityType, entityId), [source, entityType, entityId, resetVersion])
  const [freshMode, setFreshMode] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [openMap, setOpenMap] = useState<Record<string, boolean>>({ summary: true, evidence: true, analysis: true, counter: true, actions: true })

  if (query.loading && !query.data) return <PageSkeleton layout="detail" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '深读样本加载失败'} onRetry={query.reload} />
  const deep = query.data
  const meta = freshMode ? { ...deep.meta, cached: false, latency_ms: 11240, tokens: 7192, generated_at: '2026-12-31T08:29:00Z' } : deep.meta

  const simulateGenerate = () => {
    setGenerating(true)
    toast({ title: '已进入慢速生成占位预览', description: '约 1 秒后展示另一组静态模板参数，不会调用 LLM。', tone: 'info' })
    window.setTimeout(() => {
      setGenerating(false)
      setFreshMode(true)
      toast({ title: '静态深读模板已刷新', description: 'provider/model/token/cost 为静态展示值，未发生真实模型推理或计费。', tone: 'success' })
    }, 1000)
  }

  return (
    <div className="page-stack">
      <PageHeader eyebrow={`跨实体 AI 判读 / ${entityType}:${entityId}`} title={deep.title} description={deep.summary} breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '跨实体深读' }]} actions={<><Button variant="outline" leadingIcon="refresh" loading={generating} loadingLabel="正在生成占位预览…" onClick={simulateGenerate}>{freshMode ? '再次模拟重新生成' : '模拟重新生成'}</Button><RouterButton to={`/knowledge/deep-read/${entityId}`} variant="primary" trailingIcon="book">纯阅读深读流</RouterButton></>} />

      <DeepReadMetaBar meta={meta} />
      <div className="cluster">
        <EvidenceLayerBadge layer="fact" /><span className="text-xs muted">标注「事实证据」的段落引用原文锚点</span>
        <EvidenceLayerBadge layer="inference" /><span className="text-xs muted">标注「AI 推断」的内容需结合反证阅读</span>
      </div>

      <div className="grid grid--8-4">
        <div className="stack">
          {generating ? (
            <div className="surface-panel stack" role="status" aria-live="polite">
              <div className="cluster"><span className="spinner" /><strong>正在生成静态模板预览…</strong></div>
              <div className="skeleton skeleton--title" /><div className="skeleton skeleton--block" /><div className="skeleton skeleton--block" />
            </div>
          ) : deep.sections.map((section, index) => {
            const open = openMap[section.key] !== false
            const layer = section.tone === 'analysis' ? 'inference' : section.tone === 'action' ? 'decision' : 'fact'
            return (
              <section key={section.key} className={`deep-section-card tone-${section.tone}`}>
                <button type="button" className="deep-section-head" aria-expanded={open} onClick={() => setOpenMap((prev) => ({ ...prev, [section.key]: !open }))}>
                  <span className="deep-section-title"><span className="mono muted">0{index + 1}</span><strong>{section.title}</strong></span>
                  <span className="cluster">
                    {section.tone === 'warning' ? <Badge tone="warning" icon="alert">风险与反证</Badge> : <EvidenceLayerBadge layer={layer} />}
                    <Icon name="chevron-down" size={16} className={open ? 'rotate-180' : ''} />
                  </span>
                </button>
                {open ? (
                  <div className="deep-section-body">
                    <MarkdownBody text={section.body} />
                    <div className="citations-row cluster">
                      <span className="muted text-xs">引用锚点：</span>
                      {section.citations.map((c) => <button key={c} type="button" className="citation-chip mono" onClick={() => toast({ title: `引用锚点 ${c}`, description: '真实详情页会跳转或高亮对应 Material 原文偏移区间。', tone: 'info' })}>{c}</button>)}
                    </div>
                  </div>
                ) : null}
              </section>
            )
          })}
        </div>

        <aside className="stack">
          <Card title="证据完整度分级" subtitle="P5 内容完整性分级是 AI 链路前置">
            <div className="stack stack--sm">
              <StatusBadge status="healthy" label={`evidence_level=${deep.evidence_level}`} />
              <p className="text-xs secondary">fulltext：已获取原文快照；partial：正文不完整（仅部分段落）；summary_only：仅有标题/摘要，禁止生成高置信结论。</p>
              <ConfidenceMeter value={deep.evidence_level === 'fulltext' ? 91 : 58} />
            </div>
          </Card>
          <Card title="最近深读记录" subtitle="GET /api/deep-read/recent 样本">
            <div className="stack stack--sm">
              {[
                { type: 'hotspot', id: 'hs-1041', label: '边界网关 RCE 研判' },
                { type: 'hotspot', id: 'hs-1042', label: 'npm 构建插件投毒' },
                { type: 'hotspot', id: 'hs-1044', label: 'MCP 工具描述投毒' },
                { type: 'knowledge', id: 'know-001', label: '应急处置手册 r4' },
              ].map((item) => (
                <Link key={`${item.type}-${item.id}`} to={`/deep/${item.type}/${item.id}`} className={`recent-deep-link ${item.id === entityId ? 'is-current' : ''}`}>
                  <span>{item.label}</span><code className="mono text-2xs muted">{item.type}:{item.id}</code>
                </Link>
              ))}
            </div>
          </Card>
          <Card title="关联领域对象" subtitle="兼容跨类型参数 /deep/:type/:id">
            <KeyValueList columns={1} items={[{ label: 'type 参数', value: entityType, mono: true }, { label: 'id 参数', value: entityId, mono: true }, { label: 'API 端点', value: `GET /api/deep-read/${encodeURIComponent(entityType)}/${encodeURIComponent(entityId)}`, mono: true }]} />
          </Card>
        </aside>
      </div>
    </div>
  )
}

export function CrossDeepReadPage() {
  return <ScenarioBoundary layout="detail"><CrossDeepReadContent /></ScenarioBoundary>
}

