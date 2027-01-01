import { Fragment, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Progress, StatusBadge, Tag, ConfidenceMeter, type Tone } from '../ui/Status'
import { Button, RouterButton } from '../ui/Actions'
import { Icon, type IconName } from '../ui/Icon'
import { Card, Disclosure, KeyValueList } from '../ui/DataDisplay'
import type { Case, FlowStep, HotspotItem, KnowledgeItem } from '../../services/contracts'
import { formatDateTime, shortHash } from '../../lib/format'

export const INTEL_DOMAIN_LABELS: Record<string, string> = {
  vulnerability: '漏洞预警',
  threat_intel: '威胁情报',
  compliance_regulatory: '监管合规',
  security_tech: '安全技术',
  other: '其他资讯',
}

export const PRACTICE_LABELS: Record<string, string> = {
  network_security: '网络安全',
  pentest: '渗透攻防',
  vuln_research: '漏洞挖掘',
  incident_response: '应急响应',
  appsec: '应用安全',
  crypto_security: '密码安全',
  data_security: '数据安全',
  compliance: '合规管理',
  ai_security: 'AI 安全',
  threat_hunting: '威胁狩猎',
}

/** 「事实 / 推断 / 人工裁决」三层语义标签，是 SecNews工作台的核心识别系统。 */
export function EvidenceLayerBadge({ layer }: { layer: 'fact' | 'inference' | 'decision' }) {
  if (layer === 'fact') return <Badge tone="info" icon="file-check">事实证据</Badge>
  if (layer === 'inference') return <Badge tone="accent" icon="spark">AI 推断</Badge>
  return <Badge tone="warning" icon="user">人工裁决</Badge>
}

export function MetricRiskBadge({ score }: { score?: number }) {
  const value = score ?? 0
  if (value >= 90) return <Badge tone="critical">优先级 {value}</Badge>
  if (value >= 82) return <Badge tone="high">优先级 {value}</Badge>
  if (value >= 70) return <Badge tone="warning">优先级 {value}</Badge>
  return <Badge tone="neutral">优先级 {value}</Badge>
}

export function IntelCard({ item, onOpen, bookmarked = false, onBookmark, compact = false, rank }: {
  item: HotspotItem
  onOpen?: (item: HotspotItem) => void
  bookmarked?: boolean
  onBookmark?: (id: string) => void
  compact?: boolean
  rank?: number
}) {
  const domainLabel = INTEL_DOMAIN_LABELS[item.intel_domain ?? 'other'] ?? item.intel_domain ?? '未归域'
  return (
    <article className={`intel-card ${compact ? 'intel-card--compact' : ''}`.trim()}>
      <div className="intel-card__rail" aria-hidden="true">
        {rank !== undefined ? <span className="intel-card__rank mono">{String(rank).padStart(2, '0')}</span> : <span className="intel-card__rail-line" />}
      </div>
      <div className="intel-card__main">
        <div className="intel-card__meta cluster">
          <Badge tone={item.intel_domain === 'compliance_regulatory' ? 'info' : item.intel_domain === 'vulnerability' ? 'critical' : 'neutral'}>{domainLabel}</Badge>
          <MetricRiskBadge score={item.score} />
          <span className="muted">{item.source}</span>
          <span className="muted mono">· {formatDateTime(item.published_at)}</span>
        </div>
        <h3 className="intel-card__title text-pretty">
          {onOpen ? (
            <button type="button" className="link-button" onClick={() => onOpen(item)}>{item.title}</button>
          ) : (
            <Link to={`/deep/hotspot/${item.id}`}>{item.title}</Link>
          )}
        </h3>
        {item.summary ? <p className={`intel-card__summary text-pretty ${compact ? 'clamp-2' : 'clamp-3'}`}>{item.summary}</p> : null}
        <div className="intel-card__foot">
          <div className="cluster cluster--tight">
            {item.practice_domain ? <Tag>{PRACTICE_LABELS[item.practice_domain] ?? item.practice_domain}</Tag> : <Tag>非安全演示条目</Tag>}
            {item.url_check_status === 'verified' ? <span className="verified-label"><Icon name="check-circle" size={13} />标题已核验</span> : <Badge tone="warning">标题待核验</Badge>}
            <span className="mono muted quality-score">质量 {item.quality_score ?? '—'}</span>
          </div>
          <div className="cluster cluster--tight">
            {onBookmark ? (
              <Button size="sm" variant={bookmarked ? 'soft' : 'ghost'} leadingIcon="bookmark" aria-pressed={bookmarked} onClick={() => onBookmark(item.id)}>{bookmarked ? '已收藏' : '收藏'}</Button>
            ) : null}
            {onOpen ? <Button size="sm" variant="outline" trailingIcon="arrow-right" onClick={() => onOpen(item)}>研判预览</Button> : <RouterButton to={`/deep/hotspot/${item.id}`} size="sm" variant="outline" trailingIcon="arrow-right">深读</RouterButton>}
          </div>
        </div>
      </div>
    </article>
  )
}

export function KnowledgeCard({ item, onOpen }: { item: KnowledgeItem; onOpen?: (item: KnowledgeItem) => void }) {
  const percent = Math.round((item.mastery ?? 0) * 100)
  return (
    <Card
      title={item.title}
      subtitle={<span className="cluster cluster--tight"><Badge tone="neutral">{item.topic ?? item.domain ?? '未分类'}</Badge><span className="mono">{item.type ?? '条目'}</span></span>}
      actions={item.compiled ? <Badge tone="success" dot>已编译</Badge> : <Badge tone="warning" dot>待编译</Badge>}
      footer={
        <div className="split">
          <span className="mono muted">更新 {formatDateTime(item.updated_at)}</span>
          {onOpen ? <Button size="sm" variant="ghost" trailingIcon="arrow-right" onClick={() => onOpen(item)}>查看卡片</Button> : <Link to={`/knowledge/deep-read/${item.id}`} className="text-link">进入深读 →</Link>}
        </div>
      }
    >
      <div className="stack stack--sm">
        <div className="cluster cluster--tight">{(item.tags ?? []).map((tag) => <Tag key={tag}>{tag}</Tag>)}</div>
        <div>
          <div className="split mastery-head"><span className="muted">掌握度</span><strong className="mono">{percent}%</strong></div>
          <Progress value={percent} showValue={false} tone={percent >= 80 ? 'accent' : percent >= 55 ? 'info' : 'warning'} size="sm" />
        </div>
        <p className="muted concept-line">概念：{(item.concepts ?? []).slice(0, 3).join(' · ') || '待抽取'}</p>
      </div>
    </Card>
  )
}

export function CaseSummaryCard({ item, onOpen, extraAction }: {
  item: Case
  onOpen?: (item: Case) => void
  extraAction?: ReactNode
}) {
  const statusLabel: Record<string, string> = { open: '待处理', in_progress: '进行中', blocked: '已阻塞', closed: '已关闭', archived: '已归档' }
  const tone: Tone = item.priority === 'p0' ? 'critical' : item.priority === 'p1' ? 'high' : item.priority === 'p2' ? 'warning' : 'neutral'
  return (
    <article className={`case-card ${item.status === 'blocked' ? 'case-card--blocked' : ''}`}>
      <div className="case-card__top">
        <div className="cluster cluster--tight">
          <Badge tone={tone} dot>{(item.priority ?? 'p2').toUpperCase()}</Badge>
          <StatusBadge status={item.status ?? 'open'} label={statusLabel[item.status ?? 'open']} />
          {(item.tags ?? []).slice(0, 2).map((tag) => <Tag key={tag}>{tag}</Tag>)}
        </div>
        <span className="mono muted due-label">SLA {formatDateTime(item.due_at)}</span>
      </div>
      <h3 className="case-card__title">
        <Link to={`/cases/${item.id}`}>{item.title}</Link>
      </h3>
      <p className="case-card__question text-pretty">{item.question}</p>
      {item.reason ? <div className="case-card__reason"><Icon name="lock" size={14} /><span>{item.reason}</span></div> : null}
      <div className="case-card__foot">
        <span className="mono muted">{item.id} · r{item.revision ?? 1}</span>
        <div className="cluster cluster--tight">
          {extraAction}
          {onOpen ? <Button size="sm" variant="outline" trailingIcon="arrow-right" onClick={() => onOpen(item)}>打开案件</Button> : <RouterButton to={`/cases/${item.id}`} size="sm" variant="outline" trailingIcon="arrow-right">进入研判</RouterButton>}
        </div>
      </div>
    </article>
  )
}

export function FlowStepper({ steps, busy = false, onAdvance }: {
  steps: FlowStep[]
  busy?: boolean
  onAdvance?: () => void
}) {
  const canAdvance = steps.some((s) => s.status === 'ready' || s.status === 'failed')
  return (
    <div className="flow-stepper">
      <ol className="flow-stepper__list" aria-label="一屏六步审批流">
        {steps.map((step) => (
          <li key={step.key} className={`flow-step flow-step--${step.status}`}>
            <div className="flow-step__top">
              <span className="flow-step__num mono">{step.status === 'done' ? <Icon name="check" size={12} /> : step.n}</span>
              <span className="flow-step__status">{step.status === 'done' ? '已完成' : step.status === 'ready' ? '可操作' : step.status === 'failed' ? '需处理' : '待前置'}</span>
            </div>
            <strong className="flow-step__label">{step.label}</strong>
            <p className="flow-step__detail">{step.detail}</p>
          </li>
        ))}
      </ol>
      {onAdvance ? (
        <div className="flow-stepper__foot">
          <span className="muted">遵循顺序闸：前置未完成不可跳步；Run 步骤需真实执行器。</span>
          <Button size="sm" variant="primary" leadingIcon="arrow-right" disabled={!canAdvance} loading={busy} onClick={onAdvance}>推进下一就绪步（演示）</Button>
        </div>
      ) : null}
    </div>
  )
}

/** 仅以 React 文本节点构造的安全 Markdown 轻量渲染器。 */
function renderInline(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={index}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`') && part.endsWith('`')) return <code key={index} className="inline-code mono">{part.slice(1, -1)}</code>
    return <Fragment key={index}>{part}</Fragment>
  })
}

export function MarkdownBody({ text }: { text: string }) {
  const lines = text.split('\n')
  const blocks: ReactNode[] = []
  let listBuffer: string[] = []
  const flushList = (key: string) => {
    if (listBuffer.length > 0) {
      blocks.push(<ul key={key} className="markdown-list">{listBuffer.map((item, i) => <li key={i}>{renderInline(item)}</li>)}</ul>)
      listBuffer = []
    }
  }
  lines.forEach((line, index) => {
    const trimmed = line.trim()
    if (trimmed.startsWith('- ')) {
      listBuffer.push(trimmed.slice(2))
      return
    }
    flushList(`list-${index}`)
    if (!trimmed) return
    if (trimmed.startsWith('### ')) blocks.push(<h3 key={index} className="markdown-h3">{renderInline(trimmed.slice(4))}</h3>)
    else if (trimmed.startsWith('## ')) blocks.push(<h2 key={index} className="markdown-h2">{renderInline(trimmed.slice(3))}</h2>)
    else if (/^\d+\.\s/.test(trimmed)) blocks.push(<div key={index} className="markdown-numbered">{renderInline(trimmed)}</div>)
    else if (trimmed.startsWith('> ')) blocks.push(<blockquote key={index} className="markdown-quote">{renderInline(trimmed.slice(2))}</blockquote>)
    else blocks.push(<p key={index} className="markdown-p">{renderInline(trimmed)}</p>)
  })
  flushList('list-tail')
  return <div className="markdown-body">{blocks}</div>
}

export function EvidenceQuoteList({ items }: {
  items: Array<{ id: string; title: string; summary?: string | null; hash: string; source?: string }>
}) {
  return (
    <div className="evidence-quotes">
      {items.map((item) => (
        <article key={item.id} className="evidence-quote">
          <div className="evidence-quote__head">
            <EvidenceLayerBadge layer="fact" />
            <span className="mono muted">{item.id}</span>
            <span className="hash-pill mono" title={item.hash}>{shortHash(item.hash)}</span>
          </div>
          <h4>{item.title}</h4>
          {item.summary ? <blockquote className="evidence-quote__text">“{item.summary}”</blockquote> : null}
          <div className="evidence-quote__foot muted">
            <span>{item.source ?? 'Material 快照'}</span>
            <span className="mono">哈希已绑定</span>
          </div>
        </article>
      ))}
    </div>
  )
}

export function ApiEnvelopeInspector({ title, payload }: { title: string; payload: unknown }) {
  return (
    <Disclosure title={<span className="cluster cluster--tight"><Icon name="code" size={15} />{title}</span>} badge={<Badge tone="neutral">接口契约预览</Badge>}>
      <pre className="contract-json mono" tabIndex={0}>{JSON.stringify(payload, null, 2)}</pre>
    </Disclosure>
  )
}

export function PermissionHint({ allowed }: { allowed?: string[] }) {
  return (
    <div className="permission-hint">
      <Icon name="key" size={14} />
      <span>按钮可用性由后端 <code className="mono">allowed_actions</code> 决定：当前开放 [{allowed?.length ? allowed.join(', ') : '无'}]</span>
    </div>
  )
}

export function DeepReadMetaBar({ meta }: { meta: { provider: string | null; model: string | null; latency_ms: number; tokens: number; cost: number; cached: boolean; generated_at: string } }) {
  return (
    <div className="deep-meta-bar">
      <KeyValueList
        columns={3}
        items={[
          { label: '模型通道', value: meta.model ? `${meta.provider ?? ''} / ${meta.model}` : '未连接模型' },
          { label: '耗时与 Token', value: `${(meta.latency_ms / 1000).toFixed(2)}s · ${meta.tokens.toLocaleString()} tok`, mono: true },
          { label: '生成方式', value: meta.cached ? '缓存命中（样本）' : `实时生成 · $${meta.cost.toFixed(3)}` },
        ]}
      />
      <ConfidenceMeter value={meta.cached ? 91 : 86} />
    </div>
  )
}

export function StatusLegendItem({ icon, label, detail, tone }: { icon: IconName; label: string; detail: string; tone: string }) {
  return (
    <div className={`legend-info legend-info--${tone}`}>
      <Icon name={icon} size={18} />
      <div><strong>{label}</strong><span>{detail}</span></div>
    </div>
  )
}
