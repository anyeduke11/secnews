import { useCallback, useDeferredValue, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button, IconButton, RouterButton } from '../components/ui/Actions'
import { Card, MetricCard, PageHeader, SectionHeader } from '../components/ui/DataDisplay'
import { Alert, EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Icon } from '../components/ui/Icon'
import { Checkbox, FilterChip, SearchInput, SelectField, TextAreaField, TextField } from '../components/ui/Inputs'
import { Modal } from '../components/ui/Overlays'
import { Badge, Progress, StatusBadge, Tag, type Tone } from '../components/ui/Status'
import { useToast } from '../components/ui/Toast'
import { INTEL_DOMAIN_LABELS } from '../components/patterns/WorkbenchPatterns'
import { ScenarioBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import type { HotspotItem, KnowledgeEntry, KnowledgeItem, TagSample } from '../services/contracts'
import { useDataSource } from '../services/useDataSource'
import { formatDateTime } from '../lib/format'

interface ExtractCandidate {
  label: string
  type: string
  categoryLabel: string
  hits: number
}

type SearchSource = 'hotspots' | 'knowledge' | 'wiki'

interface RecentViewEntry {
  title: string
  to: string
  sourceLabel: string
  viewedAt: string
}

const DEFAULT_EXTRACT_TEXT =
  '安全通告：Kubernetes 边界集群网关受到 CVE-2026-43817 影响，攻击者利用 T1190 外部远程服务与 T1195.002 软件供应链投毒实施入侵；需同步核查 OpenSSL 证书校验、npm 构建脚本与 OAuth 令牌签发端点。'

const TAG_TYPE_LABELS: Record<string, string> = {
  topic: 'topic · 主题标签',
  mitre: 'mitre · ATT&CK 技战术',
  cve: 'cve · 漏洞编号',
  product: 'product · 产品组件',
  compliance: 'compliance · 合规要求',
  workflow: 'workflow · 研判流程',
  technique: 'technique · 攻击技术',
  domain: 'domain · 领域',
  category: 'category · 分类',
  framework: 'framework · 框架',
  source: 'source · 来源',
}

const CREATE_TYPE_OPTIONS = [
  { value: 'topic', label: 'topic · 主题标签' },
  { value: 'mitre', label: 'mitre · ATT&CK 技战术' },
  { value: 'cve', label: 'cve · 漏洞编号' },
  { value: 'product', label: 'product · 产品组件' },
  { value: 'technique', label: 'technique · 攻击技术' },
  { value: 'compliance', label: 'compliance · 合规要求' },
  { value: 'workflow', label: 'workflow · 研判流程' },
]

const PRODUCT_KEYWORDS = ['Kubernetes', 'OpenSSL', 'npm', 'OAuth']

const RECOMMENDED_QUERIES = ['CVE-2026', '供应链', '提示注入', '处置', '边界网关', 'OAuth', 'Kubernetes']

const ALL_SEARCH_SOURCES: SearchSource[] = ['hotspots', 'knowledge', 'wiki']

const SEED_RECENT_VIEWS: RecentViewEntry[] = [
  { title: '边界设备未授权 RCE 应急处置手册', to: '/knowledge/deep-read/ki-1', sourceLabel: '知识条目', viewedAt: '2026-12-30T09:20:00Z' },
  { title: '设备码钓鱼跨源令牌关联检测', to: `/knowledge/v1?${new URLSearchParams({ q: 'OAuth' }).toString()}`, sourceLabel: 'LLM-Wiki', viewedAt: '2026-12-30T03:05:00Z' },
]

function tagTypeLabel(type: string): string {
  return TAG_TYPE_LABELS[type] ?? type
}

function tagTypeTone(type: string): Tone {
  if (type === 'topic') return 'accent'
  if (type === 'cve') return 'critical'
  if (type === 'mitre' || type === 'technique') return 'high'
  if (type === 'product') return 'info'
  if (type === 'compliance') return 'warning'
  if (type === 'workflow') return 'success'
  return 'neutral'
}

function allocateLocalTagId(seqRef: { current: number }, existing: TagSample[]): string {
  let candidate = ''
  do {
    seqRef.current += 1
    candidate = `tag-local-${seqRef.current}`
  } while (existing.some((item) => item.id === candidate))
  return candidate
}

function upsertCandidate(map: Map<string, ExtractCandidate>, label: string, type: string, categoryLabel: string, increment = 1): void {
  const key = label.toLowerCase()
  const current = map.get(key)
  if (current) {
    map.set(key, { label: current.label, type: current.type, categoryLabel: current.categoryLabel, hits: current.hits + increment })
    return
  }
  map.set(key, { label, type, categoryLabel, hits: increment })
}

/** 确定性前端正则预抽取：CVE、ATT&CK 与固定产品关键词；结果按类别与文本出现顺序排列。 */
function extractCandidatesByRegex(text: string): ExtractCandidate[] {
  const cveMap = new Map<string, ExtractCandidate>()
  const mitreMap = new Map<string, ExtractCandidate>()
  const productMap = new Map<string, ExtractCandidate>()

  for (const match of text.matchAll(/CVE-\d{4}-\d{4,7}/gi)) {
    const canonical = match[0].toUpperCase()
    upsertCandidate(cveMap, canonical, 'cve', '漏洞编号 CVE')
  }
  for (const match of text.matchAll(/\bT\d{4}(?:\.\d{3})?\b/gi)) {
    const canonical = match[0].toUpperCase()
    upsertCandidate(mitreMap, canonical, 'mitre', 'ATT&CK 技术')
  }
  for (const keyword of PRODUCT_KEYWORDS) {
    const pattern = new RegExp(`\\b${keyword}\\b`, 'gi')
    const hits = Array.from(text.matchAll(pattern)).length
    if (hits > 0) upsertCandidate(productMap, keyword, 'product', '产品 / 组件', hits)
  }

  return Array.from(cveMap.values()).concat(Array.from(mitreMap.values()), Array.from(productMap.values()))
}

function mentionsTagLabel(textRaw: string, labelRaw: string): boolean {
  const text = textRaw.toLowerCase()
  const label = labelRaw.trim().toLowerCase()
  if (!label) return false
  if (text.includes(label)) return true
  if (/[一-龥]/.test(label) && label.length >= 4) {
    const grams = Array.from(new Set(Array.from({ length: label.length - 1 }, (_, i) => label.slice(i, i + 2))))
    return grams.filter((gram) => text.includes(gram)).length >= 2
  }
  return false
}

function relatedHotspotsForTag(item: HotspotItem, label: string): boolean {
  return mentionsTagLabel(item.title, label) || mentionsTagLabel(item.summary ?? '', label)
}

/** 仅用 React 文本节点与 mark 元素构造的安全高亮，不解析 HTML 字符串。 */
function highlightText(text: string, query: string): ReactNode {
  const needle = query.trim().toLowerCase()
  if (!needle || !text) return text
  const lower = text.toLowerCase()
  const nodes: ReactNode[] = []
  let cursor = 0
  while (cursor < text.length) {
    const hit = lower.indexOf(needle, cursor)
    if (hit < 0) {
      nodes.push(text.slice(cursor))
      break
    }
    if (hit > cursor) nodes.push(text.slice(cursor, hit))
    nodes.push(
      <mark key={`mark-${hit}`} className="search-mark">
        {text.slice(hit, hit + needle.length)}
      </mark>,
    )
    cursor = hit + needle.length
  }
  return nodes
}

function cleanInlineMarkdown(text: string): string {
  return text.replace(/[#*`]/g, '').replace(/\s+/g, ' ').trim()
}

function buildSnippet(text: string, query: string, maxLength = 170): string {
  const clean = cleanInlineMarkdown(text)
  if (clean.length <= maxLength) return clean
  const needle = query.trim().toLowerCase()
  const hit = needle ? clean.toLowerCase().indexOf(needle) : -1
  if (hit < 0) return clean.slice(0, maxLength)
  const start = Math.max(0, Math.min(hit - 40, clean.length - maxLength))
  return clean.slice(start, start + maxLength)
}

function matchedFieldLabels(fields: Array<{ label: string; value: string }>, query: string): string[] {
  const needle = query.trim().toLowerCase()
  if (!needle) return []
  return fields.filter((field) => field.value && field.value.toLowerCase().includes(needle)).map((field) => field.label)
}

function hotspotFields(item: HotspotItem): Array<{ label: string; value: string }> {
  return [
    { label: '标题', value: item.title },
    { label: '摘要', value: item.summary ?? '' },
  ]
}

function knowledgeFields(item: KnowledgeItem): Array<{ label: string; value: string }> {
  return [
    { label: '标题', value: item.title },
    { label: '标签', value: (item.tags ?? []).join(' ') },
    { label: '概念', value: (item.concepts ?? []).join(' ') },
  ]
}

function wikiFields(item: KnowledgeEntry): Array<{ label: string; value: string }> {
  return [
    { label: '标题', value: item.title },
    { label: '正文', value: item.body ?? '' },
  ]
}

function knowledgePreviewText(item: KnowledgeItem): string {
  const concepts = (item.concepts ?? []).join('、')
  const tags = (item.tags ?? []).join('、')
  if (concepts && tags) return `概念：${concepts} · 标签：${tags}`
  return concepts ? `概念：${concepts}` : tags ? `标签：${tags}` : `主题：${item.topic ?? item.domain ?? '未分类'}`
}

function domainLabelOf(item: HotspotItem): string {
  return INTEL_DOMAIN_LABELS[item.intel_domain ?? 'other'] ?? item.intel_domain ?? '未归域'
}

/* ------------------------------------------------------------------ */
/* A) 标签与实体抽取 (/tags，已合并旧 /extract)                           */
/* ------------------------------------------------------------------ */

function TagsContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listTags(), source.listHotspots({ limit: 30 })]), [source, resetVersion])

  const [localTags, setLocalTags] = useState<TagSample[] | null>(null)
  const [typeFilter, setTypeFilter] = useState('all')
  const [prefixFilter, setPrefixFilter] = useState('')
  const [selectedTagId, setSelectedTagId] = useState<string | null>(null)

  const [createOpen, setCreateOpen] = useState(false)
  const [draftLabel, setDraftLabel] = useState('')
  const [draftType, setDraftType] = useState('topic')
  const [labelError, setLabelError] = useState('')
  const [typeError, setTypeError] = useState('')
  const [deletingTag, setDeletingTag] = useState<TagSample | null>(null)

  const [extractText, setExtractText] = useState(DEFAULT_EXTRACT_TEXT)
  const [candidates, setCandidates] = useState<ExtractCandidate[]>([])
  const [checkedLabels, setCheckedLabels] = useState<string[]>([])
  const [hasExtracted, setHasExtracted] = useState(false)
  const localSeqRef = useRef(0)

  useEffect(() => {
    setLocalTags(null)
  }, [resetVersion])

  const closeCreateModal = useCallback(() => {
    setCreateOpen(false)
    setLabelError('')
    setTypeError('')
  }, [])

  const closeDeleteModal = useCallback(() => {
    setDeletingTag(null)
  }, [])

  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) {
    return <ErrorState title="标签数据载入失败" description={query.error ?? '标签接口未返回数据，请重试。'} onRetry={query.reload} />
  }

  const baseTags = query.data[0]
  const hotspots = query.data[1].items
  const tags = localTags ?? baseTags

  const updateTags = (updater: (current: TagSample[]) => TagSample[]) => {
    setLocalTags((prev) => updater(prev ?? baseTags))
  }

  const typeValues = Array.from(new Set(tags.map((item) => item.type)))
  if (typeFilter !== 'all' && !typeValues.includes(typeFilter)) typeValues.push(typeFilter)
  typeValues.sort()
  const typeOptions = [{ value: 'all', label: '全部类型' }].concat(
    typeValues.map((value) => ({ value, label: tagTypeLabel(value) })),
  )

  const prefixKey = prefixFilter.trim().toLowerCase()
  const filteredTags = tags.filter(
    (item) => (typeFilter === 'all' || item.type === typeFilter) && (!prefixKey || item.label.toLowerCase().startsWith(prefixKey)),
  )
  const activeTag = tags.find((item) => item.id === selectedTagId) ?? filteredTags[0] ?? null
  const relatedHotspots = activeTag
    ? hotspots.filter((item) => relatedHotspotsForTag(item, activeTag.label))
    : []

  const topicCount = tags.filter((item) => item.type === 'topic').length
  const mitreCount = tags.filter((item) => item.type === 'mitre').length
  const typeStats = typeValues
    .map((type) => ({ type, count: tags.filter((item) => item.type === type).length }))
    .filter((entry) => entry.count > 0)
    .sort((a, b) => b.count - a.count || a.type.localeCompare(b.type))
  const maxTypeCount = typeStats.reduce((max, entry) => Math.max(max, entry.count), 1)
  const hasActiveFilters = typeFilter !== 'all' || prefixFilter.trim() !== ''

  const openCreateModal = () => {
    setDraftLabel('')
    setDraftType('topic')
    setLabelError('')
    setTypeError('')
    setCreateOpen(true)
  }

  const handleCreateTag = () => {
    const trimmed = draftLabel.trim()
    const nextLabelError = !trimmed
      ? '标签名称不能为空，请输入显示名称'
      : tags.some((item) => item.label.trim().toLowerCase() === trimmed.toLowerCase())
        ? '已存在同名标签（忽略大小写），请更换名称'
        : ''
    const nextTypeError = draftType.trim() ? '' : '请选择标签类型'
    setLabelError(nextLabelError)
    setTypeError(nextTypeError)
    if (nextLabelError || nextTypeError) return

    const created: TagSample = {
      id: allocateLocalTagId(localSeqRef, tags),
      label: trimmed,
      type: draftType,
      count: 0,
      created_at: new Date().toISOString(),
    }
    updateTags((prev) => [created].concat(prev))
    setSelectedTagId(created.id)
    closeCreateModal()
    toast({
      title: `已在本地新建标签「${created.label}」`,
      description: '示例标签已加入当前页面内存数组（id 前缀 tag-local-），刷新后恢复示例数据，未写后端。',
      tone: 'success',
    })
  }

  const confirmDeleteTag = () => {
    if (!deletingTag) return
    const target = deletingTag
    const originalIndex = tags.findIndex((item) => item.id === target.id)
    updateTags((prev) => prev.filter((item) => item.id !== target.id))
    if (selectedTagId === target.id) setSelectedTagId(null)
    setDeletingTag(null)
    toast({
      title: `已从本地列表删除标签「${target.label}」`,
      description: '仅移除标签条目本身，知识正文与情报正文不受影响；此操作未写后端。',
      tone: 'info',
      actionLabel: '撤销',
      durationMs: 5000,
      onAction: () => {
        updateTags((prev) => {
          if (prev.some((item) => item.id === target.id)) return prev
          const restored = prev.slice()
          restored.splice(Math.min(Math.max(originalIndex, 0), restored.length), 0, target)
          return restored
        })
        toast({ title: `已撤销删除，恢复标签「${target.label}」`, tone: 'success' })
      },
    })
  }

  const runLocalExtract = () => {
    const found = extractCandidatesByRegex(extractText)
    setCandidates(found)
    setCheckedLabels(found.map((item) => item.label))
    setHasExtracted(true)
    if (found.length === 0) {
      toast({
        title: '本地规则未识别到候选实体',
        description: '请确认文本包含 CVE 编号、T 开头 ATT&CK 编号或 Kubernetes / OpenSSL / npm / OAuth。',
        tone: 'warning',
      })
      return
    }
    toast({
      title: `预抽取完成，得到 ${found.length} 个候选`,
      description: '结果仅来自前端正则预览，请人工勾选后再合并到本地标签。',
      tone: 'info',
    })
  }

  const toggleCandidate = (label: string, checked: boolean) => {
    setCheckedLabels((prev) => (checked ? (prev.includes(label) ? prev : prev.concat(label)) : prev.filter((item) => item !== label)))
  }

  const addSelectedTags = () => {
    const selected = candidates.filter((item) => checkedLabels.includes(item.label))
    if (selected.length === 0) {
      toast({ title: '请先勾选要加入的候选标签', description: '至少勾选一个候选后再执行合并。', tone: 'warning' })
      return
    }

    const known = new Set(tags.map((item) => item.label.trim().toLowerCase()))
    const additions: TagSample[] = []
    let skipped = 0
    for (const candidate of selected) {
      const key = candidate.label.trim().toLowerCase()
      if (known.has(key)) {
        skipped += 1
        continue
      }
      known.add(key)
      additions.push({
        id: allocateLocalTagId(localSeqRef, tags.concat(additions)),
        label: candidate.label,
        type: candidate.type,
        count: 0,
        created_at: new Date().toISOString(),
      })
    }

    if (additions.length > 0) updateTags((prev) => additions.concat(prev))
    toast({
      title: `新增 ${additions.length} 个标签，跳过 ${skipped} 个重复`,
      description: '已按名称去重合并到当前页面内存标签列表，未写入后端 /api/tags。',
      tone: additions.length > 0 ? 'success' : 'info',
    })
  }

  const clearTagFilters = () => {
    setTypeFilter('all')
    setPrefixFilter('')
  }

  const restoreSampleTags = () => {
    setLocalTags(null)
    clearTagFilters()
    query.reload()
  }

  return (
    <div className="page-stack tags-page">
      <PageHeader
        eyebrow="知识库 / 标签体系"
        title="标签与实体抽取"
        description="统一维护主题、漏洞、ATT&CK 与产品标签；原 /extract 抽取入口已并入本页，标签变更仅作用于当前演示会话。"
        breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '标签与实体抽取' }]}
        actions={
          <>
            <RouterButton to="/knowledge/graph" variant="outline" leadingIcon="network">实体图谱</RouterButton>
            <Button variant="primary" leadingIcon="plus" onClick={openCreateModal}>新建标签</Button>
          </>
        }
        meta={
          localTags !== null ? (
            <Badge tone="accent" icon="info">本地内存有未持久化修改</Badge>
          ) : (
            <Badge tone="neutral" dot>示例数据来自 listTags()</Badge>
          )
        }
      />

      <div className="grid grid--4 tag-stats-grid">
        <MetricCard label="标签总数" value={tags.length} icon="tag" note={`当前筛选显示 ${filteredTags.length} 个`} />
        <MetricCard label="topic 主题标签" value={topicCount} icon="layers" tone="accent" note="type = topic 的标签数量" />
        <MetricCard label="mitre 技战术标签" value={mitreCount} icon="fingerprint" tone="warning" note="type = mitre 的标签数量" />
        <MetricCard
          label="type 类型分布"
          value={typeStats.length}
          unit="类"
          icon="grid"
          note={typeStats.slice(0, 4).map((entry) => `${entry.type} ${entry.count}`).join(' · ') || '暂无类型分布'}
        />
      </div>

      <div className="surface-panel tags-filter-panel">
        <div className="grid grid--3 tags-filter-grid">
          <SelectField
            label="类型过滤"
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value)}
            options={typeOptions}
          />
          <TextField
            label="前缀过滤"
            hint="按标签名称前缀匹配（忽略大小写）"
            placeholder="例如 CVE、T119、供应"
            leadingIcon="search"
            value={prefixFilter}
            onChange={(event) => setPrefixFilter(event.target.value)}
          />
          <div className="stack stack--sm tags-filter-actions">
            <span className="field__label">筛选结果</span>
            <div className="cluster cluster--tight">
              <Badge tone={hasActiveFilters ? 'accent' : 'neutral'}>{filteredTags.length} / {tags.length}</Badge>
              {hasActiveFilters ? (
                <Button size="sm" variant="ghost" leadingIcon="x" onClick={clearTagFilters}>清除筛选</Button>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid--7-5 tags-main-grid">
        <Card
          title="标签目录"
          subtitle="点击标签名预览近 30 条资讯中的关联命中；删除仅作用于本地内存，可 5 秒内撤销"
          actions={tags.length !== baseTags.length || tags.some((item) => !baseTags.some((base) => base.id === item.id)) ? (
            <Button size="sm" variant="ghost" leadingIcon="refresh" onClick={restoreSampleTags}>恢复示例标签</Button>
          ) : undefined}
          className="tags-directory-card"
        >
          {tags.length === 0 ? (
            <EmptyState
              icon="tag"
              title="当前标签列表为空"
              description="标签样本尚未返回或已在本地全部移除。可新建标签、从下方文本预抽取候选，或恢复示例标签。"
              action={<Button variant="primary" leadingIcon="plus" onClick={openCreateModal}>新建标签</Button>}
              secondaryAction={<Button variant="outline" leadingIcon="refresh" onClick={restoreSampleTags}>恢复示例标签</Button>}
            />
          ) : filteredTags.length === 0 ? (
            <EmptyState
              icon="filter"
              title="没有符合筛选条件的标签"
              description={`当前类型为「${typeFilter === 'all' ? '全部类型' : typeFilter}」，前缀为「${prefixFilter.trim() || '未设置'}」，没有标签同时满足。`}
              action={<Button variant="primary" onClick={clearTagFilters}>清除类型与前缀筛选</Button>}
            />
          ) : (
            <div className="tag-directory-grid">
              {filteredTags.map((tag) => {
                const isSelected = activeTag?.id === tag.id
                return (
                  <div key={tag.id} className={`tag-directory-item ${isSelected ? 'is-selected' : ''}`.trim()}>
                    <div>
                      <strong>
                        <button
                          type="button"
                          className="link-button"
                          aria-pressed={isSelected}
                          onClick={() => setSelectedTagId(tag.id)}
                        >
                          {tag.label}
                        </button>
                      </strong>
                      <span className="mono">{tag.id} · 引用 {tag.count} 次</span>
                      <span className="cluster cluster--tight mt-xs">
                        <Badge tone={tagTypeTone(tag.type)}>{tag.type}</Badge>
                        {tag.id.startsWith('tag-local-') ? <Badge tone="accent">本地新增</Badge> : null}
                      </span>
                    </div>
                    <span className="cluster cluster--tight">
                      <IconButton
                        icon="x"
                        size="sm"
                        variant="ghost"
                        label={`删除标签 ${tag.label}`}
                        onClick={() => setDeletingTag(tag)}
                      />
                    </span>
                  </div>
                )
              })}
            </div>
          )}
        </Card>

        <div className="stack tags-side-stack">
          <Card title="type 分布明细" subtitle="点击类型可快速切换类型过滤">
            <div className="stack tag-distribution-list">
              {typeStats.length === 0 ? (
                <p className="muted text-xs">暂无类型统计数据。</p>
              ) : (
                typeStats.map((entry) => (
                  <div key={entry.type} className="stack tag-distribution__row">
                    <div className="split">
                      <FilterChip
                        active={typeFilter === entry.type}
                        onClick={() => setTypeFilter(typeFilter === entry.type ? 'all' : entry.type)}
                        count={entry.count}
                      >
                        {entry.type}
                      </FilterChip>
                      <span className="mono muted text-xs">{entry.count} 个</span>
                    </div>
                    <Progress value={entry.count} max={maxTypeCount} size="sm" showValue={false} tone={tagTypeTone(entry.type) === 'critical' ? 'critical' : 'accent'} />
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card
            title={activeTag ? `关联资讯预览：${activeTag.label}` : '关联资讯预览'}
            subtitle="来自 listHotspots({ limit: 30 })，按标题/摘要匹配标签名"
            actions={activeTag ? <Badge tone="info">{relatedHotspots.length} 条命中</Badge> : undefined}
            className="tag-reference-card"
          >
            {!activeTag ? (
              <p className="muted text-xs">选择一个标签后可在此查看关联的资讯样本。</p>
            ) : relatedHotspots.length === 0 ? (
              <p className="muted text-xs">
                近 {hotspots.length} 条资讯样本的标题与摘要暂未命中该标签。标签引用总次数仍以列表中的 count 字段为准。
              </p>
            ) : (
              <div className="stack stack--sm tag-reference-list">
                {relatedHotspots.slice(0, 6).map((item) => (
                  <Link key={item.id} to={`/deep/hotspot/${item.id}`} className="workspace-link-card tag-reference-link">
                    <span className="workspace-link-card__icon"><Icon name="file" size={17} /></span>
                    <span className="workspace-link-card__copy">
                      <strong>{item.title}</strong>
                      <small>{item.source} · {domainLabelOf(item)} · {formatDateTime(item.published_at)}</small>
                    </span>
                    <Icon name="chevron-right" size={15} />
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>

      <Card
        title="实体抽取与候选预览"
        subtitle="原 /extract 页面能力已合并至 /tags；前端规则预览与后端正式 NER 职责分离"
        className="extract-panel"
      >
        <div className="stack extract-panel__body">
          <Alert tone="info" title="前端正则预览 · 非正式 NER 结果">
            本面板只在浏览器内用确定性正则匹配 CVE 编号、ATT&CK 技术编号与少量常见产品关键词，不调用网络接口。
            正式 NER 实体抽取由后端 <code className="mono">pipeline_ner</code> 流水线与 <code className="mono">/api/extract</code> 接口提供。
          </Alert>

          <TextAreaField
            label="待抽取文本"
            rows={5}
            value={extractText}
            onChange={(event) => setExtractText(event.target.value)}
            hint="支持 CVE-YYYY-NNNN、TXXXX 或 TXXXX.XXX 技战术编号，以及 Kubernetes、OpenSSL、npm、OAuth 关键词"
          />

          <div className="cluster extract-actions">
            <Button variant="primary" leadingIcon="spark" onClick={runLocalExtract}>本地规则预抽取</Button>
            <Button
              variant="ghost"
              leadingIcon="refresh"
              onClick={() => {
                setExtractText(DEFAULT_EXTRACT_TEXT)
                setCandidates([])
                setCheckedLabels([])
                setHasExtracted(false)
              }}
            >
              恢复示例文本
            </Button>
          </div>

          <div className="extract-candidates">
            {!hasExtracted ? (
              <div className="surface-subtle-box extract-placeholder">
                <p className="muted text-xs">
                  点击「本地规则预抽取」后，识别出的 CVE、ATT&CK 与产品候选将带 Checkbox 显示在这里，供人工确认后合并。
                </p>
              </div>
            ) : candidates.length === 0 ? (
              <EmptyState
                compact
                icon="search"
                title="未识别到候选实体"
                description="当前文本未命中内置正则与产品词表。可换一段包含 CVE、T 编号或产品名称的文本重试。"
              />
            ) : (
              <div className="stack stack--sm">
                <div className="split extract-candidates__head">
                  <div className="cluster cluster--tight">
                    <strong className="text-sm">抽取候选</strong>
                    <Badge tone="accent">已选 {checkedLabels.length} / {candidates.length}</Badge>
                  </div>
                  <div className="cluster cluster--tight">
                    <Button size="sm" variant="ghost" onClick={() => setCheckedLabels(candidates.map((item) => item.label))}>全选</Button>
                    <Button size="sm" variant="ghost" onClick={() => setCheckedLabels([])}>全不选</Button>
                  </div>
                </div>

                <div className="extracted-list extract-candidate-list">
                  {candidates.map((candidate) => {
                    const alreadyExists = tags.some((item) => item.label.trim().toLowerCase() === candidate.label.toLowerCase())
                    return (
                      <div key={candidate.label} className="split extract-candidate-row">
                        <Checkbox
                          label={
                            <span className="cluster cluster--tight">
                              <strong>{candidate.label}</strong>
                              <Badge tone={tagTypeTone(candidate.type)}>{candidate.categoryLabel}</Badge>
                            </span>
                          }
                          description={`type=${candidate.type} · 文本命中 ${candidate.hits} 次`}
                          checked={checkedLabels.includes(candidate.label)}
                          onChange={(event) => toggleCandidate(candidate.label, event.target.checked)}
                        />
                        <Badge tone={alreadyExists ? 'warning' : 'neutral'}>
                          {alreadyExists ? '标签已存在（将跳过）' : '可新增'}
                        </Badge>
                      </div>
                    )
                  })}
                </div>

                <div className="cluster extract-merge-bar">
                  <Button variant="primary" leadingIcon="plus" onClick={addSelectedTags}>加入选中标签</Button>
                  <span className="muted text-xs">按名称忽略大小写去重，toast 会反馈新增数与跳过重复数。</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </Card>

      <Modal
        open={createOpen}
        onClose={closeCreateModal}
        title="新建标签"
        description="仅写入当前页面内存标签数组（示例 id 使用 tag-local- 前缀），不会持久化到后端。"
        size="sm"
        footer={
          <>
            <Button variant="ghost" onClick={closeCreateModal}>取消</Button>
            <Button variant="primary" leadingIcon="plus" onClick={handleCreateTag}>确认新建</Button>
          </>
        }
      >
        <div className="stack">
          <TextField
            label="标签名称 label"
            required
            placeholder="输入唯一标签名称，例如 OAuth 令牌保护"
            value={draftLabel}
            error={labelError || undefined}
            onChange={(event) => {
              setDraftLabel(event.target.value)
              if (labelError) setLabelError('')
            }}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                handleCreateTag()
              }
            }}
          />
          <SelectField
            label="标签类型 type"
            required
            value={draftType}
            error={typeError || undefined}
            options={CREATE_TYPE_OPTIONS}
            onChange={(event) => {
              setDraftType(event.target.value)
              if (typeError) setTypeError('')
            }}
          />
        </div>
      </Modal>

      <Modal
        open={deletingTag !== null}
        onClose={closeDeleteModal}
        title={deletingTag ? `删除标签「${deletingTag.label}」` : '删除标签'}
        description="删除前请确认当前标签的引用情况；本操作支持 5 秒内撤销。"
        size="sm"
        footer={
          <>
            <Button variant="ghost" onClick={closeDeleteModal}>取消</Button>
            <Button variant="danger" onClick={confirmDeleteTag}>确认删除标签</Button>
          </>
        }
      >
        {deletingTag ? (
          <div className="stack">
            <Alert tone="warning" title={`当前引用次数：${deletingTag.count} 次`}>
              删除标签只会移除标签目录中的「{deletingTag.label}」（type={deletingTag.type}），<strong>不会删除知识正文</strong>，也不会删除关联的情报或文档正文。
            </Alert>
            <p className="muted text-xs">
              演示环境下确认后仅从本地内存数组移除该标签，未调用后端 DELETE /api/tags；移除后 5 秒内可点击消息通知中的「撤销」恢复。
            </p>
          </div>
        ) : null}
      </Modal>
    </div>
  )
}

export function TagsPage() {
  return (
    <ScenarioBoundary
      layout="table"
      emptyTitle="标签体系暂无演示样本"
      emptyDescription="演示空态下标签目录与统计均不展示样本数据，可恢复正常示例数据后继续测试新建、删除与实体抽取。"
    >
      <TagsContent />
    </ScenarioBoundary>
  )
}

/* ------------------------------------------------------------------ */
/* B) 统一检索 (/search)                                                */
/* ------------------------------------------------------------------ */

function UnifiedSearchContent() {
  const source = useDataSource()
  const { toast } = useToast()
  const { resetVersion } = useDemoContext()
  const [searchParams, setSearchParams] = useSearchParams()
  const urlQuery = searchParams.get('q') ?? ''

  const [input, setInput] = useState(() => searchParams.get('q') ?? '')
  const deferred = useDeferredValue(input)
  const [activeSources, setActiveSources] = useState<SearchSource[]>(() => ALL_SEARCH_SOURCES.slice())
  const [recentViews, setRecentViews] = useState<RecentViewEntry[]>(() => SEED_RECENT_VIEWS.slice())

  const query = useAsyncData(
    () => Promise.all([source.listHotspots({ limit: 100 }), source.listKnowledgeItems(), source.listV1Knowledge()]),
    [source, resetVersion],
  )

  const inputRef = useRef(input)
  inputRef.current = input
  const searchParamsRef = useRef(searchParams)
  searchParamsRef.current = searchParams
  const setParamsRef = useRef(setSearchParams)
  setParamsRef.current = setSearchParams
  const lastWrittenQueryRef = useRef<string | null>(null)

  // 外部 URL ?q= 变化同步回输入框；若是本组件防抖写入且期间没有新击键，input 本就相等，不重复 setState。
  useEffect(() => {
    if (urlQuery === lastWrittenQueryRef.current && inputRef.current !== urlQuery) {
      lastWrittenQueryRef.current = null
      return
    }
    lastWrittenQueryRef.current = null
    setInput((prev) => (prev === urlQuery ? prev : urlQuery))
  }, [urlQuery])

  // input 经 useDeferredValue 后再做 180ms 防抖写回 URL ?q=（replace: true）；写前比较避免循环与冗余导航。
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (inputRef.current !== deferred) return
      const current = searchParamsRef.current
      const currentQ = current.get('q')
      if ((deferred === '' && currentQ === null) || currentQ === deferred) return
      const next = new URLSearchParams(current)
      if (deferred) next.set('q', deferred)
      else next.delete('q')
      lastWrittenQueryRef.current = deferred
      setParamsRef.current(next, { replace: true })
    }, 180)
    return () => window.clearTimeout(timer)
  }, [deferred])

  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) {
    return (
      <ErrorState
        title="统一检索数据源异常"
        description={query.error ?? '检索数据请求失败（接口异常与检索零结果分开处理），请重试。'}
        onRetry={query.reload}
      />
    )
  }

  const hotspots = query.data[0].items
  const knowledgeItems = query.data[1].items
  const wikiItems = query.data[2].items
  const corpusTotal = hotspots.length + knowledgeItems.length + wikiItems.length
  const queryKey = deferred.trim()
  const lowerQuery = queryKey.toLowerCase()

  const hotspotMatches = queryKey
    ? hotspots.filter((item) => matchedFieldLabels(hotspotFields(item), lowerQuery).length > 0)
    : []
  const knowledgeMatches = queryKey
    ? knowledgeItems.filter((item) => matchedFieldLabels(knowledgeFields(item), lowerQuery).length > 0)
    : []
  const wikiMatches = queryKey
    ? wikiItems.filter((item) => matchedFieldLabels(wikiFields(item), lowerQuery).length > 0)
    : []

  const visibleHotspotMatches = activeSources.includes('hotspots') ? hotspotMatches : []
  const visibleKnowledgeMatches = activeSources.includes('knowledge') ? knowledgeMatches : []
  const visibleWikiMatches = activeSources.includes('wiki') ? wikiMatches : []
  const totalVisibleMatches = visibleHotspotMatches.length + visibleKnowledgeMatches.length + visibleWikiMatches.length

  const activeSourceLabels = [
    activeSources.includes('hotspots') ? '资讯' : null,
    activeSources.includes('knowledge') ? '知识条目' : null,
    activeSources.includes('wiki') ? 'LLM-Wiki' : null,
  ].filter((label): label is string => Boolean(label))

  const countForQuery = (term: string): number => {
    const needle = term.toLowerCase()
    return (
      hotspots.filter((item) => matchedFieldLabels(hotspotFields(item), needle).length > 0).length +
      knowledgeItems.filter((item) => matchedFieldLabels(knowledgeFields(item), needle).length > 0).length +
      wikiItems.filter((item) => matchedFieldLabels(wikiFields(item), needle).length > 0).length
    )
  }

  const toggleSource = (sourceKey: SearchSource) => {
    if (!activeSources.includes(sourceKey)) {
      setActiveSources(activeSources.concat(sourceKey))
      return
    }
    if (activeSources.length <= 1) {
      toast({
        title: '至少保留一个检索来源',
        description: '请先开启其他来源，再关闭当前唯一来源。',
        tone: 'warning',
      })
      return
    }
    setActiveSources(activeSources.filter((item) => item !== sourceKey))
  }

  const resetSources = () => setActiveSources(ALL_SEARCH_SOURCES.slice())
  const clearQuery = () => setInput('')

  const recordRecent = (title: string, to: string, sourceLabel: string) => {
    const nextEntry: RecentViewEntry = { title, to, sourceLabel, viewedAt: new Date().toISOString() }
    setRecentViews((prev) => [nextEntry].concat(prev.filter((item) => item.to !== to)).slice(0, 8))
  }

  const v1SearchSuffix = new URLSearchParams({ q: queryKey }).toString()

  const renderSourceChips = () => (
    <div className="cluster unified-search-sources" role="group" aria-label="检索来源筛选">
      <span className="muted text-xs">检索来源（至少一项）：</span>
      <FilterChip active={activeSources.includes('hotspots')} onClick={() => toggleSource('hotspots')} count={queryKey ? hotspotMatches.length : hotspots.length}>
        hotspots 资讯
      </FilterChip>
      <FilterChip active={activeSources.includes('knowledge')} onClick={() => toggleSource('knowledge')} count={queryKey ? knowledgeMatches.length : knowledgeItems.length}>
        knowledge 知识条目
      </FilterChip>
      <FilterChip active={activeSources.includes('wiki')} onClick={() => toggleSource('wiki')} count={queryKey ? wikiMatches.length : wikiItems.length}>
        LLM-Wiki
      </FilterChip>
      {activeSources.length < ALL_SEARCH_SOURCES.length ? (
        <Button size="sm" variant="ghost" leadingIcon="refresh" onClick={resetSources}>重置来源</Button>
      ) : null}
    </div>
  )

  return (
    <div className="page-stack unified-search-page">
      <PageHeader
        eyebrow="知识库 / 跨源检索"
        title="统一检索"
        description="一次输入同时检索资讯 hotspots、知识条目与 LLM-Wiki（V1 知识）。输入即时响应，经 useDeferredValue 与 180ms 防抖后以 replace 方式同步到 URL ?q=。"
        breadcrumbs={[{ label: '知识库', to: '/knowledge' }, { label: '统一检索' }]}
        actions={
          <>
            <RouterButton to="/tags" variant="outline" leadingIcon="tag">标签与实体抽取</RouterButton>
            <RouterButton to="/knowledge/library" variant="outline" leadingIcon="book">资料编目</RouterButton>
          </>
        }
      />

      <section className="search-hero-panel unified-search-hero" aria-label="统一检索输入区">
        <SearchInput
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onClear={clearQuery}
          placeholder="搜索 CVE、供应链、提示注入、处置手册、产品或技战术编号"
          ariaLabel="统一检索关键词"
          containerClassName="unified-search-input"
          autoComplete="off"
          autoFocus
        />
        <div className="split unified-search-toolbar">
          {renderSourceChips()}
          {input !== deferred ? <Badge tone="neutral" dot>输入同步中</Badge> : <Badge tone="success" dot>已同步</Badge>}
        </div>
      </section>

      {corpusTotal === 0 ? (
        <div className="surface-panel">
          <EmptyState
            icon="database"
            title="检索数据源暂无样本数据"
            description="资讯、知识条目与 V1 知识三个列表接口均成功返回，但数据均为空（非接口异常）。可重新载入示例数据。"
            action={<Button variant="primary" leadingIcon="refresh" onClick={query.reload}>重新载入数据</Button>}
          />
        </div>
      ) : !queryKey ? (
        <div className="grid grid--7-5 search-discovery-grid">
          <Card
            title="推荐检索词"
            subtitle="点击词条立即填入搜索框，并按防抖规则同步到 URL ?q=；右侧数字为全来源命中数"
            className="search-recommended-card"
          >
            <div className="cluster search-recommend-list">
              {RECOMMENDED_QUERIES.map((term) => (
                <FilterChip key={term} onClick={() => setInput(term)} count={countForQuery(term)}>
                  {term}
                </FilterChip>
              ))}
            </div>
            <div className="surface-subtle-box mt-md">
              <p className="muted text-xs">
                匹配范围：资讯匹配 title 与 summary；知识条目匹配 title、tags 与 concepts；LLM-Wiki 匹配 title 与 body，全部忽略大小写。
              </p>
            </div>
          </Card>

          <Card
            title="最近查看"
            subtitle="点击检索结果后在此记录标题与目标路径，仅驻内存（最多 8 条）"
            actions={recentViews.length > 0 ? (
              <Button size="sm" variant="ghost" onClick={() => setRecentViews([])}>清空记录</Button>
            ) : undefined}
            className="search-recent-card"
          >
            {recentViews.length === 0 ? (
              <EmptyState
                compact
                icon="history"
                title="暂无最近查看记录"
                description="输入关键词并点击任一检索结果后，这里会保留最近访问路径。"
              />
            ) : (
              <div className="stack search-recent-list">
                {recentViews.map((entry) => (
                  <Link
                    key={entry.to}
                    to={entry.to}
                    className="recent-search-link"
                    onClick={() => recordRecent(entry.title, entry.to, entry.sourceLabel)}
                  >
                    <span className="wrap-anywhere">{entry.title}</span>
                    <span className="mono muted text-2xs">{entry.sourceLabel}</span>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </div>
      ) : totalVisibleMatches === 0 ? (
        <div className="surface-panel search-zero-panel">
          <EmptyState
            icon="file-search"
            title={`没有找到与「${queryKey}」匹配的检索结果`}
            description={`已检索来源：${activeSourceLabels.join('、')}。当前为正常返回后的零结果空态，并非接口异常；可清空关键词或重置来源范围后再试。`}
            action={<Button variant="primary" leadingIcon="x" onClick={clearQuery}>清空搜索</Button>}
            secondaryAction={<Button variant="outline" leadingIcon="refresh" onClick={resetSources}>重置来源</Button>}
          />
          <div className="cluster cluster--tight search-zero-suggestions">
            <span className="muted text-xs">试试推荐词：</span>
            {RECOMMENDED_QUERIES.slice(0, 4).map((term) => (
              <Button key={term} size="sm" variant="soft" onClick={() => setInput(term)}>{term}</Button>
            ))}
          </div>
        </div>
      ) : (
        <div className="stack search-results" aria-label="检索结果分组">
          <div className="split unified-search-summary">
            <p className="text-sm secondary">
              关键词「<strong>{queryKey}</strong>」在已启用来源中共命中 <strong className="mono">{totalVisibleMatches}</strong> 条
            </p>
            <div className="cluster cluster--tight">
              <Badge tone="neutral">资讯 {visibleHotspotMatches.length}</Badge>
              <Badge tone="accent">知识条目 {visibleKnowledgeMatches.length}</Badge>
              <Badge tone="info">LLM-Wiki {visibleWikiMatches.length}</Badge>
            </div>
          </div>

          {activeSources.includes('hotspots') ? (
            <section className="surface-panel search-result-group" aria-label="资讯检索结果">
              <SectionHeader
                title="资讯 hotspots"
                subtitle="标题与摘要小写包含匹配；点击结果进入热点深读并记入最近查看"
                count={visibleHotspotMatches.length}
              />
              {visibleHotspotMatches.length === 0 ? (
                <p className="muted text-xs search-group-empty">资讯来源下无命中条目（该来源当前已开启）。</p>
              ) : (
                <div className="search-result-list">
                  {visibleHotspotMatches.map((item) => {
                    const to = `/deep/hotspot/${item.id}`
                    return (
                      <Link
                        key={item.id}
                        to={to}
                        className="search-result-card"
                        onClick={() => recordRecent(item.title, to, '资讯')}
                      >
                        <div className="cluster cluster--tight search-result-item__meta">
                          <Badge tone={item.intel_domain === 'vulnerability' ? 'critical' : 'neutral'}>{domainLabelOf(item)}</Badge>
                          <span className="muted text-xs">命中字段：{matchedFieldLabels(hotspotFields(item), lowerQuery).join(' / ')}</span>
                          <span className="mono muted text-2xs">{item.source} · {formatDateTime(item.published_at)}</span>
                        </div>
                        <h3>{highlightText(item.title, queryKey)}</h3>
                        <p className="muted text-xs clamp-2">{highlightText(buildSnippet(item.summary ?? item.title, queryKey), queryKey)}</p>
                      </Link>
                    )
                  })}
                </div>
              )}
            </section>
          ) : null}

          {activeSources.includes('knowledge') ? (
            <section className="surface-panel search-result-group" aria-label="知识条目检索结果">
              <SectionHeader
                title="知识条目"
                subtitle="标题、tags 与 concepts 小写包含匹配；点击结果进入知识双栏深读"
                count={visibleKnowledgeMatches.length}
              />
              {visibleKnowledgeMatches.length === 0 ? (
                <p className="muted text-xs search-group-empty">知识条目来源下无命中条目（该来源当前已开启）。</p>
              ) : (
                <div className="search-result-list">
                  {visibleKnowledgeMatches.map((item) => {
                    const to = `/knowledge/deep-read/${item.id}`
                    return (
                      <Link
                        key={item.id}
                        to={to}
                        className="search-result-card"
                        onClick={() => recordRecent(item.title, to, '知识条目')}
                      >
                        <div className="cluster cluster--tight search-result-item__meta">
                          <Badge tone={item.compiled ? 'success' : 'warning'}>{item.compiled ? '已编译' : '待编译'}</Badge>
                          <Badge tone="neutral">{item.topic ?? item.domain ?? '未分类'}</Badge>
                          <span className="muted text-xs">命中字段：{matchedFieldLabels(knowledgeFields(item), lowerQuery).join(' / ')}</span>
                          <span className="mono muted text-2xs">掌握度 {Math.round((item.mastery ?? 0) * 100)}%</span>
                        </div>
                        <h3>{highlightText(item.title, queryKey)}</h3>
                        <p className="muted text-xs clamp-2">{highlightText(knowledgePreviewText(item), queryKey)}</p>
                        <div className="cluster cluster--tight search-result-item__tags">
                          {(item.tags ?? []).slice(0, 4).map((tag) => (
                            <Tag key={tag}>{highlightText(tag, queryKey)}</Tag>
                          ))}
                        </div>
                      </Link>
                    )
                  })}
                </div>
              )}
            </section>
          ) : null}

          {activeSources.includes('wiki') ? (
            <section className="surface-panel search-result-group" aria-label="LLM-Wiki 检索结果">
              <SectionHeader
                title="LLM-Wiki"
                subtitle="来自 listV1Knowledge() 的标题与正文匹配；点击跳转 V1 知识目录并携带 q 参数"
                count={visibleWikiMatches.length}
              />
              {visibleWikiMatches.length === 0 ? (
                <p className="muted text-xs search-group-empty">LLM-Wiki 来源下无命中条目（该来源当前已开启）。</p>
              ) : (
                <div className="search-result-list">
                  {visibleWikiMatches.map((item) => {
                    const to = `/knowledge/v1?${v1SearchSuffix}`
                    return (
                      <Link
                        key={item.id}
                        to={to}
                        className="search-result-card"
                        onClick={() => recordRecent(item.title, to, 'LLM-Wiki')}
                      >
                        <div className="cluster cluster--tight search-result-item__meta">
                          <Badge tone="accent">{item.kind}</Badge>
                          <StatusBadge status={item.status} />
                          <span className="muted text-xs">命中字段：{matchedFieldLabels(wikiFields(item), lowerQuery).join(' / ')}</span>
                          <span className="mono muted text-2xs">r{item.revision}{item.wiki_path ? ` · ${item.wiki_path}` : ''}</span>
                        </div>
                        <h3>{highlightText(item.title, queryKey)}</h3>
                        <p className="muted text-xs clamp-2">{highlightText(buildSnippet(item.body ?? '', queryKey), queryKey)}</p>
                      </Link>
                    )
                  })}
                </div>
              )}
            </section>
          ) : null}

          <div className="cluster search-results-footer">
            <Button size="sm" variant="ghost" leadingIcon="x" onClick={clearQuery}>清空搜索</Button>
            {activeSources.length < ALL_SEARCH_SOURCES.length ? (
              <Button size="sm" variant="outline" leadingIcon="refresh" onClick={resetSources}>重置来源（恢复全部 3 项）</Button>
            ) : null}
            <Link to="/knowledge" className="text-link text-xs">
              返回知识库总览 <Icon name="arrow-right" size={13} className="icon-inline" />
            </Link>
          </div>
        </div>
      )}
    </div>
  )
}

export function UnifiedSearchPage() {
  return (
    <ScenarioBoundary
      layout="cards"
      emptyTitle="统一检索场景暂无演示数据"
      emptyDescription="演示空态下不展示推荐词与检索命中，可恢复正常示例数据后测试跨资讯、知识条目与 LLM-Wiki 的统一检索。"
    >
      <UnifiedSearchContent />
    </ScenarioBoundary>
  )
}
