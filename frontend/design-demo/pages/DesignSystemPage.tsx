import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { COLOR_TOKENS, CONTRAST_CHECKS, MOTION_TOKENS, SPACING_TOKENS, TYPE_SCALE, type ColorToken } from '../design-system/tokens'
import { DEMO_WILDCARD_BEHAVIOR, PAGE_ROUTE_META, PAGE_ROUTE_PATHS, REDIRECT_SPECS, type PageRoutePath, type RedirectSpec } from '../app/routeManifest'
import { PRIMARY_MENUS, SUBNAV_DEFS } from '../app/navigation'
import { useDemoContext } from '../app/useDemoContext'
import { useAsyncData } from '../app/useAsyncData'
import { useDataSource } from '../services/useDataSource'
import type { Case, FlowStep, HotspotItem, KnowledgeItem } from '../services/contracts'
import { formatFullDateTime } from '../lib/format'
import { Button, ButtonGroup, IconButton, RouterButton } from '../components/ui/Actions'
import { Icon, type IconName } from '../components/ui/Icon'
import { Checkbox, FilterChip, RadioGroup, SearchInput, SegmentedControl, SelectField, Switch, Tabs, TextAreaField, TextField } from '../components/ui/Inputs'
import { Avatar, Badge, ConfidenceMeter, Divider, Kbd, Progress, RiskBadge, StatusBadge, Tag, type Tone } from '../components/ui/Status'
import { Card, CodeBlock, DataTable, Disclosure, KeyValueList, MetricCard, PageHeader, Pagination, SectionHeader, Timeline, type Column } from '../components/ui/DataDisplay'
import { Alert, DegradedBanner, EmptyState, ErrorState, PageSkeleton, Skeleton } from '../components/ui/Feedback'
import { Drawer, DropdownMenu, Modal, Tooltip } from '../components/ui/Overlays'
import { useToast } from '../components/ui/Toast'
import { EntityGraph, RadialScore, SignalTrendChart, TechniqueHeatmap, ThreatDonut, type GraphEdge, type GraphNode, type TrendPoint } from '../components/charts/Charts'
import { CaseSummaryCard, EvidenceLayerBadge, EvidenceQuoteList, FlowStepper, IntelCard, KnowledgeCard, PermissionHint } from '../components/patterns/WorkbenchPatterns'

type TabKey = 'overview' | 'tokens' | 'components' | 'patterns' | 'states' | 'motion' | 'routes' | 'accessibility'

const TAB_ITEMS: Array<{ value: TabKey; label: string; icon: IconName }> = [
  { value: 'overview', label: '设计总览', icon: 'compass' },
  { value: 'tokens', label: '设计 Token', icon: 'palette' },
  { value: 'components', label: '组件标本', icon: 'box' },
  { value: 'patterns', label: '业务与图表', icon: 'layers' },
  { value: 'states', label: '状态与守卫', icon: 'flag' },
  { value: 'motion', label: '动效与性能', icon: 'zap' },
  { value: 'routes', label: '路由映射', icon: 'network' },
  { value: 'accessibility', label: '无障碍验收', icon: 'eye' },
]

function isTabKey(value: string | null): value is TabKey {
  return value !== null && (TAB_ITEMS as Array<{ value: string }>).some((item) => item.value === value)
}

function cssVars(entries: Record<string, string | number>): CSSProperties {
  return entries as CSSProperties
}

function useTimeouts() {
  const timersRef = useRef<Set<number>>(new Set())
  useEffect(() => {
    const timers = timersRef.current
    return () => {
      timers.forEach((id) => window.clearTimeout(id))
      timers.clear()
    }
  }, [])
  return useCallback((fn: () => void, ms: number) => {
    const id = window.setTimeout(() => {
      timersRef.current.delete(id)
      fn()
    }, ms)
    timersRef.current.add(id)
    return id
  }, [])
}

async function copyText(text: string): Promise<boolean> {
  try {
    if (!navigator.clipboard) return false
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

type RgbTuple = [number, number, number]

function clampByte(value: number): number {
  return Math.max(0, Math.min(255, value))
}

/** 解析 DOM getComputedStyle 返回的 hex / rgb(a) 颜色；rgba 仅取 RGB 三通道，忽略 alpha。 */
function parseCssColor(value: string): RgbTuple | null {
  const text = value.trim()
  if (text.startsWith('#')) {
    const hex = text.slice(1)
    if (hex.length === 3 || hex.length === 4) {
      const r = Number.parseInt(`${hex[0] ?? ''}${hex[0] ?? ''}`, 16)
      const g = Number.parseInt(`${hex[1] ?? ''}${hex[1] ?? ''}`, 16)
      const b = Number.parseInt(`${hex[2] ?? ''}${hex[2] ?? ''}`, 16)
      return Number.isNaN(r) || Number.isNaN(g) || Number.isNaN(b) ? null : [r, g, b]
    }
    if (hex.length === 6 || hex.length === 8) {
      const r = Number.parseInt(hex.slice(0, 2), 16)
      const g = Number.parseInt(hex.slice(2, 4), 16)
      const b = Number.parseInt(hex.slice(4, 6), 16)
      return Number.isNaN(r) || Number.isNaN(g) || Number.isNaN(b) ? null : [r, g, b]
    }
    return null
  }
  const fnMatch = text.match(/^rgba?\((.+)\)$/i)
  if (fnMatch) {
    const withoutAlpha = (fnMatch[1] ?? '').split('/')[0] ?? ''
    const parts = withoutAlpha.replace(/,/g, ' ').trim().split(/\s+/).filter(Boolean).slice(0, 3)
    if (parts.length === 3) {
      const nums = parts.map((part) => (part.endsWith('%') ? (Number.parseFloat(part) / 100) * 255 : Number.parseFloat(part)))
      if (nums.every((n) => Number.isFinite(n))) {
        return [clampByte(Math.round(nums[0] ?? 0)), clampByte(Math.round(nums[1] ?? 0)), clampByte(Math.round(nums[2] ?? 0))]
      }
    }
  }
  return null
}

/** WCAG 2.1 相对亮度：sRGB 线性化后加权求和。 */
function relativeLuminance(rgb: RgbTuple): number {
  const linearize = (channel: number) => {
    const s = channel / 255
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * linearize(rgb[0]) + 0.7152 * linearize(rgb[1]) + 0.0722 * linearize(rgb[2])
}

function contrastRatioFromValues(fgValue: string, bgValue: string): number | null {
  const fgRgb = parseCssColor(fgValue)
  const bgRgb = parseCssColor(bgValue)
  if (!fgRgb || !bgRgb) return null
  const l1 = relativeLuminance(fgRgb)
  const l2 = relativeLuminance(bgRgb)
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)
}

interface ContrastRowResult {
  label: string
  fg: string
  bg: string
  fgResolved: string
  bgResolved: string
  min: number
  ratio: number | null
  pass: boolean
}

function auditContrastFromDom(): ContrastRowResult[] {
  const styles = window.getComputedStyle(document.documentElement)
  return CONTRAST_CHECKS.map((item) => {
    const fgResolved = styles.getPropertyValue(item.fg).trim()
    const bgResolved = styles.getPropertyValue(item.bg).trim()
    const ratio = contrastRatioFromValues(fgResolved, bgResolved)
    return {
      label: item.label,
      fg: item.fg,
      bg: item.bg,
      fgResolved,
      bgResolved,
      min: item.min,
      ratio,
      pass: ratio !== null && ratio >= item.min,
    }
  })
}

function SpecSection({ title, subtitle, action, children }: { title: string; subtitle?: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
      <SectionHeader title={title} subtitle={subtitle} action={action} />
      {children}
    </section>
  )
}

/* -------------------------------------------------------------------------- */
/* 1. 设计总览                                                                 */
/* -------------------------------------------------------------------------- */

type OverviewLens = 'overview-lens-queue' | 'overview-lens-evidence'

function OverviewTab({ onOpenRoutes }: { onOpenRoutes: () => void }) {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const [lens, setLens] = useState<OverviewLens>('overview-lens-queue')
  const [density, setDensity] = useState<'all' | 'verified'>('all')
  const [previewItem, setPreviewItem] = useState<HotspotItem | null>(null)
  const closePreview = useCallback(() => setPreviewItem(null), [])
  const hotspotQuery = useAsyncData(() => source.listHotspots({ limit: 3 }), [source, resetVersion])

  const allItems = hotspotQuery.data?.items ?? []
  const visibleItems = (density === 'verified' ? allItems.filter((item) => item.url_check_status === 'verified') : allItems).slice(0, 3)

  return (
    <div className="page-stack">
      <SpecSection title="三条核心设计原则" subtitle="视觉语言首先服务于研判可信度，其次才是信息密度。">
        <div className="grid grid--3">
          <Card title="事实优先" subtitle="先全文、后摘要、再知识" actions={<EvidenceLayerBadge layer="fact" />}>
            <div className="stack">
              <p className="secondary">每条结论都尽量回溯到全文快照、来源与时间戳锚点；模型生成内容与原文事实在版面上分层呈现，不用流畅叙述掩盖证据缺口。</p>
              <div className="cluster cluster--tight">
                <EvidenceLayerBadge layer="fact" />
                <EvidenceLayerBadge layer="inference" />
                <EvidenceLayerBadge layer="decision" />
              </div>
            </div>
          </Card>
          <Card title="浅色克制" subtitle="矿物画布 + 单一深杉绿强调" actions={<Badge tone="accent">浅色系</Badge>}>
            <div className="stack">
              <p className="secondary">矿物灰绿画布托住纸面卡片，唯一主强调色深杉绿负责主按钮、当前态与关键链接；语义色仅表达风险与状态，信号青柠仅作图形点缀。</p>
              <div className="cluster cluster--tight">
                {['--canvas', '--surface', '--accent', '--accent-soft', '--info-soft', '--warning-soft'].map((name) => (
                  <span key={name} title={name} style={{ width: 32, height: 32, borderRadius: 'var(--radius-xs)', border: '1px solid var(--border-strong)', background: `var(${name})` }} />
                ))}
              </div>
            </div>
          </Card>
          <Card title="状态诚实" subtitle="错误 ≠ 空态 · 降级可见 · 权限守卫" actions={<Badge tone="warning" dot>人工闸</Badge>}>
            <div className="stack">
              <p className="secondary">加载骨架保持布局稳定；接口错误展示错误码与重试入口，绝不伪装成零结果；模型降级公开声明原因；写操作严格读取 <code className="mono">allowed_actions</code>。</p>
              <div className="cluster cluster--tight">
                <StatusBadge status="error" />
                <StatusBadge status="draft" label="空态≠错误" />
                <StatusBadge status="degraded" />
              </div>
            </div>
          </Card>
        </div>
      </SpecSection>

      <SpecSection title="实时设计资产规模" subtitle="以下数字直接读取当前令牌与路由清单导出值，不做手写常量。">
        <div className="grid grid--metrics">
          <MetricCard label="色彩 Token 数" value={COLOR_TOKENS.length} unit="个" icon="palette" tone="accent" note="surface / ink / accent / status / border" />
          <MetricCard label="字号层级" value={TYPE_SCALE.length} unit="级" icon="list" note="Display 至 Meta Minimum 全阶梯" />
          <MetricCard label="生产页面路由映射数" value={PAGE_ROUTE_PATHS.length} unit="个" icon="network" tone="accent" note="26 个业务页面 URL 100% 覆盖" />
          <MetricCard label="具名兼容重定向数" value={REDIRECT_SPECS.length} unit="条" icon="history" note="逐条对齐生产路由重定向" />
        </div>
      </SpecSection>

      <Card
        title="微缩工作台预览"
        subtitle="同一组件体系在真实情报样本上的层级、留白与交互反馈；点击「研判预览」可打开抽屉。"
        actions={<Button size="sm" variant="primary" trailingIcon="arrow-right" onClick={onOpenRoutes}>进入路由覆盖表</Button>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-5)' })}>
          <div className="split" style={{ flexWrap: 'wrap' }}>
            <Tabs<OverviewLens>
              value={lens}
              onChange={setLens}
              ariaLabel="微缩工作台视图"
              items={[
                { value: 'overview-lens-queue', label: '紧凑队列', icon: 'list' },
                { value: 'overview-lens-evidence', label: '证据分层', icon: 'layers' },
              ]}
            />
            <div className="cluster">
              <SegmentedControl<'all' | 'verified'>
                value={density}
                onChange={setDensity}
                size="sm"
                ariaLabel="样本筛选口径"
                options={[
                  { value: 'all', label: '全部样本', count: allItems.length },
                  { value: 'verified', label: '仅标题已核验' },
                ]}
              />
              <RouterButton to="/" size="sm" variant="outline" trailingIcon="arrow-up-right">打开完整雷达首页</RouterButton>
            </div>
          </div>

          {hotspotQuery.loading ? (
            <div className="stack"><Skeleton variant="block" lines={3} /><Skeleton variant="text" lines={2} /></div>
          ) : hotspotQuery.error ? (
            <ErrorState compact description={hotspotQuery.error} onRetry={hotspotQuery.reload} retrying={hotspotQuery.loading} />
          ) : visibleItems.length === 0 ? (
            <EmptyState compact icon="search" title="当前筛选无匹配样本" description="「仅标题已核验」口径下没有样本，可切回全部样本。" action={<Button size="sm" variant="outline" onClick={() => setDensity('all')}>查看全部样本</Button>} />
          ) : (
            <div className="stack" style={cssVars({ '--stack-gap': lens === 'overview-lens-evidence' ? 'var(--space-5)' : 'var(--space-2)' })}>
              {lens === 'overview-lens-evidence' ? (
                <div className="cluster cluster--tight">
                  <span className="secondary">分层标尺：</span>
                  <EvidenceLayerBadge layer="fact" />
                  <EvidenceLayerBadge layer="inference" />
                  <EvidenceLayerBadge layer="decision" />
                </div>
              ) : null}
              {visibleItems.map((item, index) => (
                <IntelCard key={item.id} item={item} compact={lens === 'overview-lens-queue'} rank={index + 1} onOpen={(target) => setPreviewItem(target)} />
              ))}
            </div>
          )}
        </div>
      </Card>

      <Drawer
        open={Boolean(previewItem)}
        onClose={closePreview}
        title={previewItem?.title ?? '情报预览'}
        description="微缩工作台样本抽屉：事实证据与摘要锚点分离呈现。"
        footer={<Button variant="primary" onClick={closePreview}>关闭预览</Button>}
      >
        {previewItem ? (
          <div className="stack">
            <EvidenceLayerBadge layer="fact" />
            <KeyValueList
              columns={2}
              items={[
                { label: '来源', value: previewItem.source },
                { label: '发布时间', value: formatFullDateTime(previewItem.published_at), mono: true },
                { label: '优先级评分', value: previewItem.score ?? '—', mono: true },
                { label: '质量评分', value: previewItem.quality_score ?? '—', mono: true },
              ]}
            />
            <EvidenceQuoteList items={[{ id: previewItem.id, title: previewItem.title, summary: previewItem.summary ?? '该条目暂无摘要，建议回到全文快照核验。', hash: `${previewItem.id}-snapshot`, source: previewItem.source }]} />
          </div>
        ) : null}
      </Drawer>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 2. 设计 Token                                                               */
/* -------------------------------------------------------------------------- */

const COLOR_GROUPS: Array<{ group: ColorToken['group']; title: string; subtitle: string }> = [
  { group: 'accent', title: 'Accent · 深杉绿与信号色', subtitle: '深杉绿是唯一主交互强调；信号青柠严格限制在图形装饰。' },
  { group: 'status', title: 'Status · 风险与语义状态', subtitle: '文本色与浅底色成对设计，文字对比度满足 4.5:1 并配合文字标签。' },
  { group: 'ink', title: 'Ink · 文字墨色', subtitle: '四级文字墨色覆盖标题、正文、次正文与时间戳弱提示。' },
  { group: 'surface', title: 'Surface · 画布与纸面', subtitle: '矿物灰绿底层与白色内容承载面，拉开层级而不依赖重边框。' },
  { group: 'border', title: 'Border · 控件边界', subtitle: '可交互输入框与控件轮廓使用 Strong Border 以满足非文本对比度。' },
]

function TokensTab() {
  const { toast } = useToast()
  const [contrastRows, setContrastRows] = useState<ContrastRowResult[]>(() => auditContrastFromDom())
  const [checkedAt, setCheckedAt] = useState(() => new Date().toLocaleTimeString('zh-CN', { hour12: false }))
  const [motionPreview, setMotionPreview] = useState(false)

  const passCount = contrastRows.filter((row) => row.pass).length
  const allPass = contrastRows.length > 0 && passCount === contrastRows.length

  const copyToken = async (token: ColorToken, field: 'cssVar' | 'hex') => {
    const value = field === 'cssVar' ? token.cssVar : token.hex
    const ok = await copyText(value)
    toast(ok ? {
      title: `已复制 ${field === 'cssVar' ? 'CSS 变量' : '色值'}`,
      description: `${token.name} → ${value}`,
      tone: 'success',
    } : {
      title: '剪贴板写入失败',
      description: `浏览器未授予剪贴板权限，请手动复制 ${value}`,
      tone: 'warning',
    })
  }

  const copyTokenBundle = async () => {
    const bundle = {
      colors: COLOR_TOKENS,
      typography: TYPE_SCALE,
      spacing: SPACING_TOKENS,
      contrastChecks: CONTRAST_CHECKS,
      motion: MOTION_TOKENS,
    }
    const ok = await copyText(JSON.stringify(bundle, null, 2))
    toast(ok ? {
      title: 'Token JSON 已复制',
      description: `包含 ${COLOR_TOKENS.length} 个色彩、${TYPE_SCALE.length} 级字阶、间距与动效定义。`,
      tone: 'success',
    } : { title: '复制 Token JSON 失败', description: '当前环境剪贴板不可用，请检查浏览器权限。', tone: 'warning' })
  }

  const rereadDomContrast = () => {
    const next = auditContrastFromDom()
    setContrastRows(next)
    setCheckedAt(new Date().toLocaleTimeString('zh-CN', { hour12: false }))
    const passed = next.filter((row) => row.pass).length
    toast({
      title: '已重新读取 DOM 计算样式',
      description: `getComputedStyle 实时解析：${passed}/${next.length} 项达到阈值。`,
      tone: passed === next.length ? 'success' : 'warning',
    })
  }

  return (
    <div className="page-stack">
      <SpecSection
        title="色彩 Token 与实时对比度验证"
        subtitle="色卡点击复制变量或 hex；对比度不是静态抄录值，而是从 document.documentElement 实时计算。"
        action={<Button size="sm" variant="outline" leadingIcon="copy" onClick={() => void copyTokenBundle()}>复制 Token JSON</Button>}
      >
        <div className="page-stack">
          {COLOR_GROUPS.map((groupDef) => {
            const tokens = COLOR_TOKENS.filter((token) => token.group === groupDef.group)
            return (
              <div key={groupDef.group} className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
                <SectionHeader level={3} title={groupDef.title} subtitle={groupDef.subtitle} count={tokens.length} />
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 'var(--space-4)' }}>
                  {tokens.map((token) => (
                    <div key={token.cssVar} className="card" style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                      <button
                        type="button"
                        aria-label={`复制色卡 ${token.name} 的变量 ${token.cssVar}`}
                        title={`点击复制 ${token.cssVar}`}
                        onClick={() => void copyToken(token, 'cssVar')}
                        style={{
                          height: 76,
                          width: '100%',
                          border: 0,
                          borderBottom: '1px solid var(--border-subtle)',
                          backgroundColor: token.hex,
                          display: 'flex',
                          alignItems: 'flex-end',
                          justifyContent: 'flex-end',
                          padding: 'var(--space-2)',
                        }}
                      >
                        <span className="mono" style={{ fontSize: 'var(--text-xs)', padding: '2px var(--space-2)', borderRadius: 'var(--radius-xs)', background: 'var(--surface)', color: 'var(--ink)' }}>{token.cssVar}</span>
                      </button>
                      <div className="stack" style={{ padding: 'var(--space-3) var(--space-4)', flex: 1, justifyContent: 'space-between' }}>
                        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)' })}>
                          <div className="split" style={{ gap: 'var(--space-2)' }}><strong>{token.name}</strong><span className="mono muted">{token.hex}</span></div>
                          <p className="muted">{token.usage}</p>
                        </div>
                        <div className="cluster cluster--tight">
                          <Button size="sm" variant="outline" leadingIcon="copy" onClick={() => void copyToken(token, 'cssVar')}>复制 cssVar</Button>
                          <Button size="sm" variant="ghost" onClick={() => void copyToken(token, 'hex')}>复制 hex</Button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )
          })}
        </div>

        <div className="stack" style={{ marginTop: 'var(--space-4)' }}>
          {allPass ? (
            <Alert tone="success" title={`实时对比度全部通过（${passCount}/${contrastRows.length}）`}>
              已在 {checkedAt} 通过 getComputedStyle 读取真实计算值并按 WCAG 相对亮度公式核算，文本对均 ≥4.5:1，控件边界 ≥3:1。
            </Alert>
          ) : (
            <Alert tone="warning" title={`实时对比度检查：${passCount}/${contrastRows.length} 项达标`}>
              存在未达到阈值的组合，请查看下表「不足」项及其计算比值。最近读取时间 {checkedAt}。
            </Alert>
          )}
          <Card
            title="WCAG 2.1 实时对比度审计表"
            subtitle="相对亮度 L = 0.2126R + 0.7152G + 0.0722B（sRGB 线性化）；对比度 = (L亮 + 0.05) / (L暗 + 0.05)。"
            actions={<Button size="sm" variant="outline" leadingIcon="refresh" onClick={rereadDomContrast}>重新读取 DOM 计算值</Button>}
            flush
          >
            <div className="data-table-wrap">
              <div className="data-table-scroll">
                <table className="data-table">
                  <caption className="sr-only">CONTRAST_CHECKS 实时对比度计算结果</caption>
                  <thead>
                    <tr>
                      <th scope="col">检查项</th>
                      <th scope="col">样本预览</th>
                      <th scope="col">前景 / 背景 CSS 变量</th>
                      <th scope="col">计算比值</th>
                      <th scope="col">要求阈值</th>
                      <th scope="col">结论</th>
                    </tr>
                  </thead>
                  <tbody>
                    {contrastRows.map((row) => (
                      <tr key={row.label}>
                        <td><strong>{row.label}</strong></td>
                        <td>
                          <span style={{ display: 'inline-block', padding: 'var(--space-1) var(--space-3)', borderRadius: 'var(--radius-xs)', background: `var(${row.bg})`, color: `var(${row.fg})`, border: '1px solid var(--border-subtle)', fontWeight: 600 }}>Aa 研判</span>
                        </td>
                        <td className="mono">{row.fg} / {row.bg}<br /><span className="muted">{row.fgResolved} / {row.bgResolved}</span></td>
                        <td className="mono"><strong>{row.ratio !== null ? `${row.ratio.toFixed(2)}:1` : '—'}</strong></td>
                        <td className="mono">{row.min}:1</td>
                        <td>{row.ratio === null ? <Badge tone="warning">未解析</Badge> : row.pass ? <Badge tone="success" dot>达标</Badge> : <Badge tone="critical" dot>不足</Badge>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Card>
        </div>
      </SpecSection>

      <SpecSection title="字体层级、间距与形状尺度" subtitle="字号、4px 间距基线、内紧外松圆角与左上光源有色阴影。">
        <div className="grid grid--2">
          <Card title="字体层级 TYPE_SCALE" subtitle="示例文本直接使用 var(token) 渲染真实字号。">
            <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
              {TYPE_SCALE.map((item) => (
                <div key={item.token} className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)', paddingBottom: 'var(--space-3)', borderBottom: '1px solid var(--border-subtle)' })}>
                  <p style={{ fontSize: `var(${item.token})`, lineHeight: 'var(--leading-snug)', color: 'var(--ink-strong)', letterSpacing: 'var(--tracking-tight)' }}>{item.sample}</p>
                  <div className="cluster cluster--tight mono muted">
                    <Badge tone="neutral">{item.label}</Badge>
                    <span>{item.token}</span>
                    <span>· {item.size}</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>
          <div className="stack">
            <Card title="间距标尺 SPACING_TOKENS" subtitle="4px 基线网格：色条宽度直接使用 var(--space-n)。">
              <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
                {SPACING_TOKENS.map((step) => (
                  <div key={step} className="cluster" style={{ gap: 'var(--space-4)' }}>
                    <span className="mono secondary" style={{ width: 104, flexShrink: 0 }}>--space-{step}</span>
                    <div style={{ width: `var(--space-${step})`, height: 'var(--space-3)', background: 'var(--accent)', borderRadius: 'var(--radius-xs)', flexShrink: 0 }} />
                    <span className="mono muted">{step * 4}px</span>
                  </div>
                ))}
              </div>
            </Card>
            <Card title="圆角与阴影梯度" subtitle="圆角从 6px 内控件到 28px 大容器；阴影保持柔和分层。">
              <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-5)' })}>
                <div>
                  <span className="field__label">圆角梯度（--radius-xs → --radius-xl）</span>
                  <div className="cluster" style={{ marginTop: 'var(--space-3)' }}>
                    {[
                      { token: '--radius-xs', px: 6 },
                      { token: '--radius-sm', px: 10 },
                      { token: '--radius-md', px: 14 },
                      { token: '--radius-lg', px: 20 },
                      { token: '--radius-xl', px: 28 },
                    ].map((item) => (
                      <div key={item.token} className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)', alignItems: 'center' })}>
                        <div style={{ width: 84, height: 60, borderRadius: `var(${item.token})`, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)' }} />
                        <span className="mono muted">{item.px}px</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="field__label">阴影梯度（--shadow-xs → --shadow-lg）</span>
                  <div className="cluster" style={{ marginTop: 'var(--space-3)', gap: 'var(--space-5)' }}>
                    {(['xs', 'sm', 'md', 'lg'] as const).map((size) => (
                      <div key={size} style={{ width: 110, padding: 'var(--space-3)', borderRadius: 'var(--radius-md)', background: 'var(--surface)', boxShadow: `var(--shadow-${size})` }} className="mono muted">
                        --shadow-{size}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>
      </SpecSection>

      <SpecSection
        title="动效时长与缓动曲线"
        subtitle="反馈在 90ms 内可见，微交互 160ms，面板进出 220ms；位移只使用 transform 与 opacity。"
        action={<Button size="sm" variant="outline" leadingIcon="play" onClick={() => setMotionPreview((v) => !v)}>{motionPreview ? '复位动效预览块' : '播放一次微交互预览'}</Button>}
      >
        <div className="grid grid--3">
          {MOTION_TOKENS.map((item, index) => {
            const durationVar = index === 0 ? '--duration-feedback' : index === 1 ? '--duration-micro' : '--duration-panel'
            return (
              <Card key={item.name} title={item.name} subtitle={item.usage} actions={<Badge tone="accent">{item.value}</Badge>}>
                <div className="stack">
                  <div style={{ height: 8, background: 'var(--surface-muted)', borderRadius: 'var(--radius-round)', overflow: 'hidden' }}>
                    <div style={{ width: '100%', height: '100%', background: 'var(--accent)', transformOrigin: 'left center', transform: motionPreview ? 'scaleX(1)' : 'scaleX(0.12)', transition: `transform var(${durationVar}) var(--ease-out)` }} />
                  </div>
                  <p className="mono muted">{index === 0 ? '--duration-feedback: 90ms' : index === 1 ? '--duration-micro: 160ms' : '--duration-panel: 220ms'} · 只动 transform / opacity / color</p>
                </div>
              </Card>
            )
          })}
        </div>
        <div className="grid grid--2" style={{ marginTop: 'var(--space-4)' }}>
          <Card title="标准缓动 --ease-out" subtitle="cubic-bezier(0.2, 0.8, 0.2, 1) — 快速起步、柔和收尾，适合按钮底色与标签下划线。">
            <p className="mono secondary">transition: transform var(--duration-micro) var(--ease-out)</p>
          </Card>
          <Card title="弹性缓动 --ease-spring" subtitle="cubic-bezier(0.22, 1, 0.36, 1) — 轻微过冲后稳定，适合小面积选中态位移。">
            <p className="mono secondary">transition: transform var(--duration-panel) var(--ease-spring)</p>
          </Card>
        </div>
      </SpecSection>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 3. 组件标本                                                                 */
/* -------------------------------------------------------------------------- */

const BUTTON_VARIANTS = ['primary', 'secondary', 'outline', 'ghost', 'soft', 'danger'] as const
const BADGE_TONES: Tone[] = ['neutral', 'accent', 'success', 'critical', 'high', 'warning', 'info']

interface SampleRow {
  id: string
  name: string
  source: string
  status: string
  score: number
}

const SANDBOX_ROWS: SampleRow[] = [
  { id: 'SB-101', name: 'CVE-2026-48219 边界网关远程代码执行', source: 'CISA KEV', status: 'verified', score: 94 },
  { id: 'SB-102', name: '开源构建依赖混淆投毒通报', source: 'OSV 聚合源', status: 'pending', score: 88 },
  { id: 'SB-103', name: '钓鱼基础设施新注册域名簇', source: '威胁情报馈送', status: 'review', score: 76 },
  { id: 'SB-104', name: '域控异常 Kerberos 票据请求', source: '内部 SIEM 规则', status: 'blocked', score: 91 },
  { id: 'SB-105', name: '旧版 VPN 证书链弃用公告', source: '厂商安全公告', status: 'published', score: 64 },
  { id: 'SB-106', name: '未经验证的社交平台漏洞传言', source: '公开社交源', status: 'unverified', score: 42 },
  { id: 'SB-107', name: '镜像仓库基础层哈希漂移', source: '制品完整性扫描', status: 'in_progress', score: 83 },
  { id: 'SB-108', name: '季度合规控制项自评估模板更新', source: '合规知识库', status: 'closed', score: 55 },
]

const INITIAL_FILTER_CHIPS = [
  { label: '仅高危及以上', active: true },
  { label: '已核验来源', active: true },
  { label: '24 小时内', active: false },
]

const INITIAL_TAGS = ['供应链安全', 'CISA KEV', '初始访问', '横向移动']
const INITIAL_UNDO_BOOKMARKS = ['KEV 优先处置清单', '钓鱼域名封禁剧本']

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
}

function TriStateCheckboxSpec() {
  const [checks, setChecks] = useState([true, true, false])
  const rootRef = useRef<HTMLDivElement>(null)
  const allChecked = checks.every(Boolean)
  const someChecked = checks.some(Boolean)
  const indeterminate = !allChecked && someChecked

  useEffect(() => {
    const nativeInput = rootRef.current?.querySelector<HTMLInputElement>('input[type="checkbox"]')
    if (nativeInput) nativeInput.indeterminate = indeterminate
  }, [indeterminate])

  const labels = ['全文证据快照', '厂商官方公告', '威胁情报交叉源']
  return (
    <div ref={rootRef} className="stack" style={cssVars({ '--stack-gap': 'var(--space-2)' })}>
      <Checkbox
        label={`全选证据来源（${checks.filter(Boolean).length}/3）`}
        description={indeterminate ? '当前 DOM input.indeterminate = true（半选态）' : '父子勾选联动演示'}
        checked={allChecked}
        onChange={(event) => {
          const next = event.target.checked
          setChecks([next, next, next])
        }}
      />
      <div className="cluster" style={{ paddingLeft: 'var(--space-6)' }}>
        {labels.map((label, index) => (
          <Checkbox
            key={label}
            label={label}
            checked={checks[index] ?? false}
            onChange={(event) => {
              const nextValue = event.target.checked
              setChecks((prev) => prev.map((item, i) => (i === index ? nextValue : item)))
            }}
          />
        ))}
      </div>
    </div>
  )
}

function ComponentsTab() {
  const { toast } = useToast()
  const schedule = useTimeouts()

  const [email, setEmail] = useState('analyst@')
  const [emailError, setEmailError] = useState<string | undefined>(undefined)
  const [searchValue, setSearchValue] = useState('CVE-2026')
  const [noteValue, setNoteValue] = useState('已核对厂商公告受影响版本区间，建议在变更窗口前完成临时缓解。')
  const [evidenceLevel, setEvidenceLevel] = useState('fulltext')
  const [notifyEnabled, setNotifyEnabled] = useState(true)
  const [radioValue, setRadioValue] = useState('p1')
  const [segmentValue, setSegmentValue] = useState<'compact' | 'comfortable'>('comfortable')
  const [filterChips, setFilterChips] = useState(INITIAL_FILTER_CHIPS)
  const [innerTab, setInnerTab] = useState<'spec-tab-structure' | 'spec-tab-evidence' | 'spec-tab-audit'>('spec-tab-structure')
  const [tags, setTags] = useState(INITIAL_TAGS)
  const [alertVisible, setAlertVisible] = useState(true)
  const [showPageSkeleton, setShowPageSkeleton] = useState(false)
  const [skeletonLayout, setSkeletonLayout] = useState<'cards' | 'table' | 'detail'>('cards')
  const [errorRetrying, setErrorRetrying] = useState(false)
  const [emptyActionDone, setEmptyActionDone] = useState(false)
  const [undoBookmarks, setUndoBookmarks] = useState<string[]>(INITIAL_UNDO_BOOKMARKS)
  const [selectedCards, setSelectedCards] = useState<Record<string, boolean>>({ 'card-interactive-1': true })

  const [page, setPage] = useState(1)
  const pageSize = 4
  const [selectedKeys, setSelectedKeys] = useState<string[]>(['SB-101'])
  const [activeRow, setActiveRow] = useState<SampleRow | null>(null)
  const closeRowDrawer = useCallback(() => setActiveRow(null), [])

  const [modalOpen, setModalOpen] = useState(false)
  const closeModal = useCallback(() => setModalOpen(false), [])

  const sandboxColumns = useMemo<Column<SampleRow>[]>(() => [
    { key: 'name', header: '情报名称', sortValue: (row) => row.name, render: (row) => <strong>{row.name}</strong> },
    { key: 'source', header: '来源', sortValue: (row) => row.source, render: (row) => <span>{row.source}</span> },
    { key: 'status', header: '状态', sortValue: (row) => row.status, render: (row) => <StatusBadge status={row.status} /> },
    { key: 'score', header: '评分', align: 'right', sortValue: (row) => row.score, render: (row) => <span className="mono"><strong>{row.score}</strong></span> },
  ], [])

  const pagedRows = SANDBOX_ROWS.slice((page - 1) * pageSize, page * pageSize)

  const runEmailValidation = () => {
    if (isValidEmail(email)) {
      setEmailError(undefined)
      toast({ title: '邮箱格式校验通过', description: `${email.trim()} 格式合法（演示会话状态，未发送邮件）。`, tone: 'success' })
    } else {
      setEmailError('邮箱格式不正确：请输入 name@example.com 形式的完整邮箱地址。')
      toast({ title: '表单校验未通过', description: 'TextField 进入 error 受控状态并展示 role="alert" 错误文案。', tone: 'warning' })
    }
  }

  const handleRetryError = () => {
    setErrorRetrying(true)
    schedule(() => {
      setErrorRetrying(false)
      toast({ title: '错误重试已完成', description: '模拟 600ms 请求往返结束，接口恢复正常（演示会话状态）。', tone: 'success' })
    }, 600)
  }

  const triggerCriticalUndoToast = () => {
    const removed = undoBookmarks[undoBookmarks.length - 1]
    const nextList = undoBookmarks.slice(0, Math.max(0, undoBookmarks.length - 1))
    if (!removed) {
      setUndoBookmarks(INITIAL_UNDO_BOOKMARKS)
      toast({ title: '收藏样本已重新装入', description: '先恢复两条可删除的演示书签，再点击本按钮体验撤销。', tone: 'info' })
      return
    }
    const snapshot = [...undoBookmarks]
    setUndoBookmarks(nextList)
    toast({
      title: `已移除「${removed}」`,
      description: '仅修改本地演示会话状态，可立即撤销。',
      tone: 'critical',
      actionLabel: '撤销',
      durationMs: 6500,
      onAction: () => {
        setUndoBookmarks(snapshot)
        toast({ title: '已撤销删除操作', description: '书签列表已恢复（演示会话状态）。', tone: 'success' })
      },
    })
  }

  return (
    <div className="page-stack">
      <Card title="a) 按钮与操作" subtitle="6 种 variant 覆盖普通、悬停说明、加载与禁用；另有尺寸、图标、IconButton、ButtonGroup 与浮层菜单。">
        <div className="stack" style={{ gap: 'var(--space-5)' }}>
          <div className="data-table-wrap">
            <div className="data-table-scroll">
              <table className="data-table">
                <caption className="sr-only">Button 六种 variant 的状态矩阵</caption>
                <thead>
                  <tr>
                    <th scope="col">variant</th>
                    <th scope="col">普通（hover 查看 90ms 反馈）</th>
                    <th scope="col">loading（loadingLabel）</th>
                    <th scope="col">disabled</th>
                    <th scope="col">前后图标组合</th>
                  </tr>
                </thead>
                <tbody>
                  {BUTTON_VARIANTS.map((variant) => (
                    <tr key={variant}>
                      <td className="mono"><code>{variant}</code></td>
                      <td><Button variant={variant} onClick={() => toast({ title: `点击了 ${variant} 按钮`, description: '悬停与按压态由 CSS 令牌实时驱动（演示会话状态）。', tone: 'info' })}>{variant}</Button></td>
                      <td><Button variant={variant} loading loadingLabel="处理中…">处理中</Button></td>
                      <td><Button variant={variant} disabled>不可点击</Button></td>
                      <td><Button variant={variant} leadingIcon="search" trailingIcon="arrow-right">检索并进入</Button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid grid--2">
            <div className="stack">
              <span className="field__label">尺寸阶梯 sm / md / lg</span>
              <div className="cluster">
                <Button size="sm" variant="primary">Small 按钮</Button>
                <Button size="md" variant="primary">Medium 按钮</Button>
                <Button size="lg" variant="primary">Large 按钮</Button>
              </div>
              <span className="field__label">fullWidth 通栏按钮</span>
              <div style={{ maxWidth: 360 }} className="stack">
                <Button fullWidth variant="primary" leadingIcon="check">确认并留痕（fullWidth）</Button>
                <Button fullWidth variant="outline" leadingIcon="download">导出证据包（fullWidth）</Button>
              </div>
            </div>
            <div className="stack">
              <span className="field__label">IconButton 全部 6 种 variant（均带 aria-label 与 tooltip）</span>
              <div className="cluster">
                {BUTTON_VARIANTS.map((variant) => (
                  <IconButton key={variant} icon="settings" variant={variant} label={`IconButton ${variant} 样式`} onClick={() => toast({ title: `IconButton · ${variant}`, tone: 'info' })} />
                ))}
              </div>
              <div className="cluster cluster--tight">
                <IconButton icon="refresh" size="sm" label="小号刷新图标按钮" />
                <IconButton icon="bookmark" label="激活态收藏按钮" active variant="soft" />
                <IconButton icon="archive" label="禁用归档图标按钮" disabled />
              </div>
              <span className="field__label">ButtonGroup 分组操作</span>
              <div className="cluster">
                <ButtonGroup label="队列批量操作">
                  <Button variant="outline" leadingIcon="check">确认所选</Button>
                  <Button variant="outline" leadingIcon="archive">归档</Button>
                  <Button variant="outline" leadingIcon="download">导出</Button>
                </ButtonGroup>
                <DropdownMenu
                  triggerLabel="更多批量动作"
                  label="批量动作菜单"
                  items={[
                    { label: '标记为已核验', icon: 'check-circle', onSelect: () => toast({ title: '菜单动作：标记已核验（演示会话状态）', tone: 'success' }) },
                    { label: '加入观察清单', icon: 'bookmark', onSelect: () => toast({ title: '菜单动作：加入观察（演示会话状态）', tone: 'info' }) },
                    { label: '忽略所选（危险）', icon: 'x', danger: true, onSelect: () => toast({ title: '菜单危险项已触发（演示会话状态）', tone: 'warning' }) },
                  ]}
                />
              </div>
            </div>
          </div>

          <div className="cluster" style={{ gap: 'var(--space-4)' }}>
            <Button variant="primary" leadingIcon="panel" onClick={() => setModalOpen(true)}>打开 Modal 弹窗</Button>
            <Tooltip label="悬停或聚焦查看：提示信息不遮挡正文操作">
              <Button variant="outline" leadingIcon="info">悬停查看 Tooltip</Button>
            </Tooltip>
          </div>
        </div>
      </Card>

      <Card title="b) 表单与输入" subtitle="标签关联、hint/error 描述、字数计数、受控搜索与键盘漫游全部使用真实组件。">
        <div className="stack" style={{ gap: 'var(--space-5)' }}>
          <div className="grid grid--2">
            <TextField label="普通输入：研判负责人" placeholder="输入负责人姓名" leadingIcon="user" defaultValue="林研判" />
            <TextField label="必填输入：情报处置邮箱" required hint="hint：仅保存在演示会话状态，不会发送外部邮件。" placeholder="name@example.com" leadingIcon="send" />
            <div className="stack">
              <TextField
                label="受控错误校验：告警接收邮箱"
                required
                value={email}
                error={emailError}
                hint={emailError ? undefined : '初始值故意未补全域名，点击下方按钮即可看到 error 状态。'}
                leadingIcon="bell"
                onChange={(event) => {
                  setEmail(event.target.value)
                  if (emailError) setEmailError(undefined)
                }}
              />
              <div className="cluster">
                <Button size="sm" variant="danger" leadingIcon="alert" onClick={runEmailValidation}>触发校验错误</Button>
                <Button size="sm" variant="ghost" onClick={() => { setEmail('analyst@example.com'); setEmailError(undefined) }}>填入合法邮箱</Button>
              </div>
            </div>
            <div className="stack" style={{ gap: 'var(--space-4)' }}>
              <div>
                <span className="field__label">SearchInput 受控清空</span>
                <SearchInput value={searchValue} onChange={(event) => setSearchValue(event.target.value)} onClear={() => setSearchValue('')} placeholder="搜索 CVE、IOC 或厂商" shortcutHint="/" ariaLabel="受控情报搜索框" />
                <p className="mono muted" style={{ marginTop: 'var(--space-1)' }}>当前值：{searchValue || '（空）'}</p>
              </div>
              <SelectField
                label="SelectField 证据完整度"
                hint="选择结果实时写入本地 state。"
                value={evidenceLevel}
                onChange={(event) => setEvidenceLevel(event.target.value)}
                options={[
                  { value: 'fulltext', label: '全文已核验（fulltext）' },
                  { value: 'partial', label: '部分正文（partial）' },
                  { value: 'summary_only', label: '仅摘要（summary_only）' },
                ]}
              />
            </div>
          </div>

          <div className="grid grid--2">
            <TextAreaField label="TextAreaField 研判备注" value={noteValue} maxLength={120} maxLengthVisible={120} rows={3} onChange={(event) => setNoteValue(event.target.value)} hint="实时统计字符数并限制最大 120 字。" />
            <div className="stack" style={{ gap: 'var(--space-3)' }}>
              <Switch checked={notifyEnabled} onCheckedChange={(next) => { setNotifyEnabled(next); toast({ title: next ? '已开启演示提醒开关' : '已关闭演示提醒开关', description: '仅更新演示会话状态。', tone: 'info' }) }} label="Switch 高危情报即时提醒" description="role=switch + aria-checked 状态同步" />
              <RadioGroup
                label="RadioGroup inline 优先级"
                inline
                value={radioValue}
                onChange={setRadioValue}
                options={[
                  { value: 'p1', label: 'P1 紧急' },
                  { value: 'p2', label: 'P2 重要' },
                  { value: 'p3', label: 'P3 常规' },
                ]}
              />
            </div>
          </div>

          <div className="grid grid--2">
            <TriStateCheckboxSpec />
            <div className="stack" style={{ gap: 'var(--space-3)' }}>
              <div>
                <span className="field__label">SegmentedControl 分段控件</span>
                <div style={{ marginTop: 'var(--space-2)' }}>
                  <SegmentedControl<'compact' | 'comfortable'>
                    value={segmentValue}
                    onChange={setSegmentValue}
                    ariaLabel="卡片密度切换"
                    options={[
                      { value: 'compact', label: '紧凑密度', icon: 'list' },
                      { value: 'comfortable', label: '宽松密度', icon: 'columns' },
                    ]}
                  />
                </div>
              </div>
              <div>
                <div className="split">
                  <span className="field__label">FilterChip removable 真删除</span>
                  <Button size="sm" variant="ghost" onClick={() => setFilterChips(INITIAL_FILTER_CHIPS.map((c) => ({ ...c })))}>重置筛选标签</Button>
                </div>
                <div className="cluster" style={{ marginTop: 'var(--space-2)' }}>
                  {filterChips.map((chip) => (
                    <FilterChip
                      key={chip.label}
                      active={chip.active}
                      removable
                      onClick={() => setFilterChips((prev) => prev.map((item) => item.label === chip.label ? { ...item, active: !item.active } : item))}
                      onRemove={() => setFilterChips((prev) => prev.filter((item) => item.label !== chip.label))}
                    >
                      {chip.label}
                    </FilterChip>
                  ))}
                  {filterChips.length === 0 ? <span className="muted">已全部移除（演示会话状态），点击重置恢复。</span> : null}
                </div>
              </div>
            </div>
          </div>

          <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
            <div className="split" style={{ flexWrap: 'wrap' }}>
              <strong>Tabs 方向键漫游与焦点管理</strong>
              <span className="muted">聚焦任一标签后按 <Kbd>←</Kbd> <Kbd>→</Kbd> 循环切换，<Kbd>Home</Kbd> / <Kbd>End</Kbd> 跳首尾；非激活项 tabIndex=-1。</span>
            </div>
            <Tabs
              value={innerTab}
              onChange={setInnerTab}
              ariaLabel="表单区内嵌 Tabs 标本"
              items={[
                { value: 'spec-tab-structure', label: '结构标本', icon: 'layers' },
                { value: 'spec-tab-evidence', label: '证据标本', icon: 'file-check', count: 12 },
                { value: 'spec-tab-audit', label: '审计标本', icon: 'history' },
              ]}
            />
            <p className="secondary">当前内嵌标签：<code className="mono">{innerTab}</code> · 支持 roving tabindex 与方向键即时切换，与 URL 无耦合。</p>
          </div>
        </div>
      </Card>

      <Card title="c) 徽章、进度与身份" subtitle="色彩从不单独承担语义：所有状态色均配合文字、圆点或图标双编码。">
        <div className="stack" style={{ gap: 'var(--space-5)' }}>
          <div>
            <span className="field__label">Badge 全 tone（neutral / accent / success / critical / high / warning / info）· dot · icon</span>
            <div className="stack" style={{ marginTop: 'var(--space-2)' }}>
              <div className="cluster">{BADGE_TONES.map((tone) => <Badge key={tone} tone={tone}>{tone}</Badge>)}</div>
              <div className="cluster">{BADGE_TONES.map((tone) => <Badge key={tone} tone={tone} dot>{tone} 圆点</Badge>)}</div>
              <div className="cluster"><Badge tone="accent" icon="spark">带图标推断</Badge><Badge tone="info" icon="file-check">带来源事实</Badge><Badge tone="warning" icon="alert">带告警图标</Badge></div>
            </div>
          </div>

          <div className="grid grid--2">
            <div className="stack">
              <span className="field__label">RiskBadge 四档风险</span>
              <div className="cluster">
                <RiskBadge level="critical" />
                <RiskBadge level="high" />
                <RiskBadge level="medium" />
                <RiskBadge level="low" />
              </div>
            </div>
            <div className="stack">
              <span className="field__label">StatusBadge 常见业务状态（16 种映射）</span>
              <div className="cluster cluster--tight">
                {['online', 'verified', 'published', 'running', 'queued', 'in_progress', 'pending', 'degraded', 'blocked', 'overdue', 'failed', 'offline', 'rejected', 'confirmed', 'draft', 'closed'].map((status) => (
                  <StatusBadge key={status} status={status} />
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid--2">
            <div className="stack">
              <span className="field__label">Progress 三种 size / tone 规格组合（size 支持 sm / md）</span>
              <Progress value={42} size="sm" tone="info" label="sm · info 紧凑采集进度" />
              <Progress value={76} size="md" tone="accent" label="md · accent 标准研判进度" />
              <Progress value={91} size="sm" tone="critical" label="sm · critical 高危处置进度" />
              <span className="field__label">ConfidenceMeter 高 / 中 / 低三档</span>
              <div className="grid grid--3">
                <ConfidenceMeter value={93} />
                <ConfidenceMeter value={66} />
                <ConfidenceMeter value={32} />
              </div>
            </div>
            <div className="stack">
              <span className="field__label">Avatar 三尺寸 + 状态点 + toneIndex 0–4</span>
              <div className="cluster">
                <Avatar name="林研" size="sm" status="online" toneIndex={0} />
                <Avatar name="周判" size="md" status="busy" toneIndex={1} />
                <Avatar name="陈证" size="lg" status="offline" toneIndex={2} />
                <Avatar name="吴析" size="md" toneIndex={3} />
                <Avatar name="郑核" size="md" toneIndex={4} />
              </div>
              <span className="field__label">Tag 可删除 + 一键重置</span>
              <div className="cluster">
                {tags.map((tag) => (
                  <Tag key={tag} onRemove={() => setTags((prev) => prev.filter((item) => item !== tag))}>{tag}</Tag>
                ))}
                {tags.length === 0 ? <span className="muted">标签已清空</span> : null}
                <Button size="sm" variant="ghost" onClick={() => setTags(INITIAL_TAGS)}>重置标签</Button>
              </div>
              <span className="field__label">Kbd 与 Divider</span>
              <div className="cluster">
                <span className="secondary">全局检索 <Kbd>/</Kbd></span>
                <Divider vertical />
                <span className="secondary">确认 <Kbd>Enter</Kbd> 关闭 <Kbd>Esc</Kbd></span>
              </div>
              <Divider label="带文字的分隔线 Divider" />
            </div>
          </div>
        </div>
      </Card>

      <Card title="d) 反馈与加载" subtitle="Alert 五种 tone、骨架与整页骨架开关、空态、错误重试、降级横幅与四种 Toast（含撤销）。">
        <div className="stack" style={{ gap: 'var(--space-5)' }}>
          <div className="stack">
            <span className="field__label">Alert 五种 tone（info / success / warning / high / critical，其中 info 可关闭）</span>
            {alertVisible ? (
              <Alert tone="info" title="情报源结构变更提醒（可关闭）" onClose={() => setAlertVisible(false)}>
                某 RSS 源字段映射发生调整，已完成自动兼容；关闭此条后可点击下方按钮恢复显示。
              </Alert>
            ) : (
              <div className="cluster"><Button size="sm" variant="outline" leadingIcon="refresh" onClick={() => setAlertVisible(true)}>重新显示已关闭的 Alert</Button></div>
            )}
            <Alert tone="success" title="证据链完整性核验通过">全文快照哈希与入库记录一致，可进入人工裁决环节。</Alert>
            <Alert tone="warning" title="部分来源延迟到达">3 个外部源响应超过阈值，队列已按已到达证据先行生成草稿。</Alert>
            <Alert tone="high" title="受影响资产范围可能扩大" action={<Button size="sm" variant="outline" onClick={() => toast({ title: 'Alert 动作按钮已点击（演示会话状态）', tone: 'info' })}>查看范围</Button>}>攻击面测绘发现新增暴露端口，建议提高研判优先级。</Alert>
            <Alert tone="critical" title="关键准入凭证校验失败">执行器 Token 闸门拒绝未授权调用，系统 fail-closed 阻止启动 Run。</Alert>
          </div>

          <div className="grid grid--4">
            <div className="stack"><span className="field__label">Skeleton text</span><Skeleton variant="text" lines={3} /></div>
            <div className="stack"><span className="field__label">Skeleton title</span><Skeleton variant="title" /><Skeleton variant="text" lines={2} /></div>
            <div className="stack"><span className="field__label">Skeleton circle</span><div style={{ width: 48 }}><Skeleton variant="circle" /></div></div>
            <div className="stack"><span className="field__label">Skeleton block</span><Skeleton variant="block" lines={2} /></div>
          </div>

          <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
            <Switch checked={showPageSkeleton} onCheckedChange={setShowPageSkeleton} label="开启 PageSkeleton 整页骨架小预览" description="模拟路由懒加载或首屏数据拉取期间的整页占位布局。" compact />
            {showPageSkeleton ? (
              <>
                <SegmentedControl<'cards' | 'table' | 'detail'>
                  value={skeletonLayout}
                  onChange={setSkeletonLayout}
                  size="sm"
                  ariaLabel="PageSkeleton 布局"
                  options={[
                    { value: 'cards', label: '卡片布局' },
                    { value: 'table', label: '表格布局' },
                    { value: 'detail', label: '双栏详情' },
                  ]}
                />
                <div style={{ border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)', padding: 'var(--space-3)', background: 'var(--canvas)' }}>
                  <PageSkeleton layout={skeletonLayout} />
                </div>
              </>
            ) : null}
          </div>

          <div className="grid grid--2">
            <div className="surface-panel">
              {emptyActionDone ? (
                <div className="stack" style={{ alignItems: 'center', textAlign: 'center', padding: 'var(--space-4)' }}>
                  <StatusBadge status="verified" label="已加载示例筛选" />
                  <p className="secondary">已找到 2 条示例研判线索（演示会话状态）。</p>
                  <Button size="sm" variant="outline" onClick={() => setEmptyActionDone(false)}>重新查看 EmptyState</Button>
                </div>
              ) : (
                <EmptyState compact icon="search" title="没有匹配的筛选结果" description="当前时间窗与风险等级组合下暂无记录；空态不冒充接口错误。" action={<Button size="sm" variant="primary" onClick={() => { setEmptyActionDone(true); toast({ title: '空态主按钮已执行（演示会话状态）', tone: 'success' }) }}>放宽筛选条件</Button>} />
              )}
            </div>
            <div className="surface-panel">
              <ErrorState compact title="情报聚合接口异常" description="模拟 HTTP 503 上游不可用；错误态明确保留错误码与重试入口。" errorCode="HTTP 503 · DEMO_UPSTREAM_TIMEOUT" retrying={errorRetrying} onRetry={handleRetryError} />
            </div>
          </div>

          <div className="stack">
            <span className="field__label">DegradedBanner 降级运行横幅</span>
            <DegradedBanner reason="大模型推理通道超时（summary_mode=llm_unavailable）" impact="简报已降级为模板化事实摘录，结论置信度需人工复核" action="查看降级说明" onAction={() => toast({ title: '降级说明', description: '降级模式保留原始事实链接，不隐藏失败原因（演示会话状态）。', tone: 'info' })} />
          </div>

          <div className="stack">
            <div className="split" style={{ flexWrap: 'wrap' }}>
              <span className="field__label">Toast 四种反馈：success / info / warning / critical（critical 带 actionLabel 撤销）</span>
              <div className="cluster cluster--tight">
                <span className="muted">当前收藏书签：</span>
                {undoBookmarks.map((name) => <Tag key={name}>{name}</Tag>)}
              </div>
            </div>
            <div className="cluster">
              <Button variant="soft" leadingIcon="check-circle" onClick={() => toast({ title: '证据核验通过', description: '本地状态已更新（演示会话状态）。', tone: 'success' })}>触发 success Toast</Button>
              <Button variant="outline" leadingIcon="info" onClick={() => toast({ title: '已加入稍后阅读队列', description: '仅在当前演示会话中生效。', tone: 'info' })}>触发 info Toast</Button>
              <Button variant="secondary" leadingIcon="alert" onClick={() => toast({ title: '模型输出置信度偏低', description: '建议补充第二个独立信源交叉核验。', tone: 'warning' })}>触发 warning Toast</Button>
              <Button variant="danger" leadingIcon="archive" onClick={triggerCriticalUndoToast}>触发 critical + 撤销 Toast</Button>
            </div>
          </div>
        </div>
      </Card>

      <Card title="e) 数据展示容器" subtitle="Card 四种 tone 与 interactive 选中态、Timeline、Disclosure、CodeBlock 与 3 列 KeyValueList。">
        <div className="stack" style={{ gap: 'var(--space-5)' }}>
          <div className="grid grid--4">
            <Card tone="default" title="default 卡片" subtitle="默认纸面与细边框">承载常规情报摘要与元数据。</Card>
            <Card tone="accent" title="accent 强调卡片" subtitle="深杉绿边框强调">用于当前选中或推荐路径。</Card>
            <Card tone="warning" title="warning 关注卡片" subtitle="待复核与降级提示">提示人工注意待确认条件。</Card>
            <Card tone="critical" title="critical 紧急卡片" subtitle="严重风险与阻断">仅用于需要立即处理的事项。</Card>
          </div>
          <div className="cluster" style={{ alignItems: 'stretch' }}>
            <div style={{ flex: '1 1 300px' }}>
              <Card
                title="interactive 可交互选中卡片"
                subtitle="点击卡片或聚焦后按 Enter / Space 切换 selected 属性"
                interactive
                selected={Boolean(selectedCards['card-interactive-1'])}
                onClick={() => setSelectedCards((prev) => ({ ...prev, 'card-interactive-1': !prev['card-interactive-1'] }))}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    setSelectedCards((prev) => ({ ...prev, 'card-interactive-1': !prev['card-interactive-1'] }))
                  }
                }}
                role="button"
                tabIndex={0}
                aria-pressed={Boolean(selectedCards['card-interactive-1'])}
              >
                <div className="split">
                  <span className="secondary">当前选中态：{selectedCards['card-interactive-1'] ? '已选中（is-selected）' : '未选中'}</span>
                  {selectedCards['card-interactive-1'] ? <Badge tone="accent" dot>selected=true</Badge> : <Badge tone="neutral">selected=false</Badge>}
                </div>
              </Card>
            </div>
          </div>

          <div className="grid grid--2">
            <div>
              <span className="field__label">Timeline 研判留痕时间线</span>
              <div style={{ marginTop: 'var(--space-3)' }}>
                <Timeline
                  items={[
                    { id: 'tl-1', title: '事实证据入库并锁定快照', time: '09:12', description: '来源 CISA KEV，正文 SHA-256 已写入证据锚点。', tone: 'info', meta: <Badge tone="info">事实证据</Badge> },
                    { id: 'tl-2', title: 'AI 完成跨源实体对齐', time: '09:15', description: '对齐 3 个 CVE 别名与 2 个受影响版本区间，置信度 91%。', tone: 'accent', meta: <EvidenceLayerBadge layer="inference" /> },
                    { id: 'tl-3', title: '建议进入变更窗口复核', time: '09:21', description: '模型建议先隔离边缘暴露面，未直接生成执行 Run。', tone: 'warning' },
                    { id: 'tl-4', title: '人工研判确认立项', time: '09:26', description: '分析员确认内部资产受影响，开启 Case 并记录操作者。', tone: 'success', meta: <EvidenceLayerBadge layer="decision" /> },
                  ]}
                />
              </div>
            </div>
            <div className="stack">
              <span className="field__label">Disclosure 折叠披露（两个默认展开）</span>
              <Disclosure title="默认展开：受影响版本判定依据" badge={<Badge tone="info">fact</Badge>} defaultOpen>
                厂商安全公告 4.2 节明确列出 V7.0–V7.4 受影响，V7.5 起合入修复补丁；演示证据哈希与公告快照一致。
              </Disclosure>
              <Disclosure title="默认展开：模型推断与前提条件" badge={<Badge tone="accent">inference</Badge>} defaultOpen>
                假设目标网关直接暴露于不可信网络且未启用上游 WAF 规则；若已配置虚拟补丁则实际可利用性下降。
              </Disclosure>
              <Disclosure title="默认收起：点击展开原始接口信封">
                <code className="mono">{'{ "version": "v1", "ok": true, "allowed_actions": ["confirm"] }'}</code>
              </Disclosure>
            </div>
          </div>

          <div className="grid grid--2">
            <CodeBlock
              title="case-summary.sample.json"
              language="json"
              code={JSON.stringify({ case_id: 'CASE-2026-041', status: 'open', allowed_actions: ['update', 'close'], evidence_layer: 'fact' }, null, 2)}
              onCopyResult={(ok) => toast(ok ? { title: 'CodeBlock 已复制', description: '示例 JSON 已写入剪贴板。', tone: 'success' } : { title: 'CodeBlock 复制失败', description: '浏览器拒绝剪贴板写入，请手动选择代码复制。', tone: 'warning' })}
            />
            <div>
              <span className="field__label">KeyValueList 三列字段陈列</span>
              <div style={{ marginTop: 'var(--space-3)' }}>
                <KeyValueList
                  columns={3}
                  items={[
                    { label: '案件编号', value: 'CASE-2026-041', mono: true },
                    { label: '当前优先级', value: 'P1 紧急', mono: true },
                    { label: '证据锚点数', value: '14 条', mono: true },
                    { label: '来源信源', value: 'CISA KEV / 厂商公告' },
                    { label: '人工负责人', value: '林研判' },
                    { label: 'SLA 截止', value: '12-31 18:00', mono: true },
                  ]}
                />
              </div>
            </div>
          </div>
        </div>
      </Card>

      <Card
        title="f) 表格与分页沙盒"
        subtitle="共 8 条样本行、每页 4 条本地切片；支持表头排序（sortValue）、多选 selectedKeys、点击行打开 Drawer 与受控 Pagination。"
        actions={<Badge tone="accent">{selectedKeys.length} 行已选</Badge>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
          <DataTable<SampleRow>
            columns={sandboxColumns}
            rows={pagedRows}
            rowKey="id"
            caption="8 条情报样本分页沙盒表格"
            defaultSortKey="score"
            defaultSortDirection="desc"
            selectedKeys={selectedKeys}
            onSelectionChange={setSelectedKeys}
            onRowClick={(row) => setActiveRow(row)}
            toolbar={
              <div className="split" style={{ width: '100%', flexWrap: 'wrap' }}>
                <div className="cluster">
                  <Badge tone="info">点击非控件区域行打开详情 Drawer</Badge>
                  <span className="muted">已选 {selectedKeys.length} / {SANDBOX_ROWS.length} 行</span>
                </div>
                <div className="cluster cluster--tight">
                  <Button size="sm" variant="soft" disabled={selectedKeys.length === 0} onClick={() => toast({ title: `已批量标记 ${selectedKeys.length} 行`, description: '仅更新演示会话状态：' + selectedKeys.join(', '), tone: 'success' })}>批量标记已核验</Button>
                  <Button size="sm" variant="ghost" disabled={selectedKeys.length === 0} onClick={() => setSelectedKeys([])}>清除选择</Button>
                </div>
              </div>
            }
          />
          <Pagination page={page} pageSize={pageSize} total={SANDBOX_ROWS.length} onPageChange={setPage} />
        </div>
      </Card>

      <Drawer
        open={Boolean(activeRow)}
        onClose={closeRowDrawer}
        title={activeRow ? `${activeRow.id} · 行详情` : '行详情'}
        description="DataTable 行点击（onRowClick）驱动的右侧抽屉，Esc 或遮罩点击可关闭并归还焦点。"
        footer={<><Button variant="ghost" onClick={closeRowDrawer}>关闭</Button><Button variant="primary" leadingIcon="check" onClick={() => { if (activeRow) { toast({ title: `${activeRow.id} 已确认（演示会话状态）`, tone: 'success' }); closeRowDrawer() } }}>确认此条样本</Button></>}
      >
        {activeRow ? (
          <div className="stack">
            <div className="cluster"><StatusBadge status={activeRow.status} /><Badge tone="accent">评分 {activeRow.score}</Badge></div>
            <h3 className="card__title">{activeRow.name}</h3>
            <Progress value={activeRow.score} label="综合优先级评分" />
            <KeyValueList
              columns={2}
              items={[
                { label: '样本 ID', value: activeRow.id, mono: true },
                { label: '来源渠道', value: activeRow.source },
                { label: '状态枚举', value: activeRow.status, mono: true },
                { label: '数值评分', value: activeRow.score, mono: true },
              ]}
            />
            <PermissionHint allowed={['confirm', 'dismiss']} />
          </div>
        ) : null}
      </Drawer>

      <Modal
        open={modalOpen}
        onClose={closeModal}
        title="Modal 弹窗标本"
        description="焦点锁定在弹窗内部，Escape 关闭后焦点归还触发按钮。"
        size="md"
        footer={<><Button variant="ghost" onClick={closeModal}>取消</Button><Button variant="primary" onClick={() => { toast({ title: 'Modal 确认操作完成（演示会话状态）', tone: 'success' }); closeModal() }}>确认变更</Button></>}
      >
        <div className="stack">
          <p className="secondary">这是一个本地受控 Modal，不发起任何网络请求；底部遮罩点击与 Esc 均通过 <code className="mono">onClose</code> 回调关闭。</p>
          <Alert tone="info" title="无障碍细节">aria-modal=true、aria-labelledby 与 aria-describedby 均已由组件自动关联。</Alert>
        </div>
      </Modal>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 4. 业务模型与数据可视化标本                                                 */
/* -------------------------------------------------------------------------- */

type PatternDetail =
  | { kind: 'hotspot'; item: HotspotItem }
  | { kind: 'case'; item: Case }
  | { kind: 'knowledge'; item: KnowledgeItem }

function makeFlowStepsSpec(): FlowStep[] {
  return [
    { n: 1, key: 'adopt', label: '采纳建议', status: 'done', detail: '已在演示会话内确认采纳（初始标本）' },
    { n: 2, key: 'case', label: '立项', status: 'ready', detail: '前置已完成，等待人工确认立项' },
    { n: 3, key: 'judgment', label: '生成并发布判断', status: 'pending', detail: '前置步骤完成后开放' },
    { n: 4, key: 'action', label: '审批行动', status: 'pending', detail: '前置步骤完成后开放' },
    { n: 5, key: 'run', label: '执行 Run', status: 'pending', detail: '需真实执行器与 Token 闸门' },
    { n: 6, key: 'plan', label: '生成计划', status: 'pending', detail: '前置步骤完成后开放' },
  ]
}

const TREND_SPEC: TrendPoint[] = [
  { label: '2026-12-24', volume: 86, verified: 52, actions: 12 },
  { label: '2026-12-25', volume: 74, verified: 48, actions: 9 },
  { label: '2026-12-26', volume: 112, verified: 71, actions: 18 },
  { label: '2026-12-27', volume: 98, verified: 64, actions: 15 },
  { label: '2026-12-28', volume: 134, verified: 89, actions: 24 },
  { label: '2026-12-29', volume: 121, verified: 82, actions: 21 },
  { label: '2026-12-30', volume: 146, verified: 103, actions: 29 },
  { label: '2026-12-31', volume: 138, verified: 108, actions: 31 },
]

const DONUT_SPEC: Array<{ label: string; value: number; tone: 'accent' | 'critical' | 'high' | 'warning' | 'info' | 'neutral' }> = [
  { label: '严重风险', value: 14, tone: 'critical' },
  { label: '高危风险', value: 32, tone: 'high' },
  { label: '关注待复核', value: 46, tone: 'warning' },
  { label: '一般参考', value: 58, tone: 'info' },
]

const HEATMAP_ROWS_SPEC = ['初始访问', '执行持久化', '横向移动', '数据外渗']

const HEATMAP_COLUMNS_SPEC = [
  { label: 'T1566 钓鱼', cells: [14, 5, 9, 1] },
  { label: 'T1190 公开应用', cells: [11, 8, 6, 2] },
  { label: 'T1078 有效账户', cells: [6, 12, 10, 3] },
  { label: 'T1059 命令执行', cells: [2, 16, 7, 4] },
  { label: 'T1041 数据外渗', cells: [1, 3, 5, 13] },
]

const GRAPH_NODES_SPEC: GraphNode[] = [
  { id: 'n-cve', label: 'CVE-2026-48219', type: 'cve', size: 19 },
  { id: 'n-tech', label: 'T1190 利用公开应用', type: 'technique' },
  { id: 'n-prod', label: '边界网关 V7', type: 'product' },
  { id: 'n-vendor', label: '网络设备厂商', type: 'vendor' },
  { id: 'n-case', label: 'CASE-2026-041', type: 'case', size: 16 },
  { id: 'n-kb', label: '边界隔离缓解剧本', type: 'knowledge' },
]

const GRAPH_EDGES_SPEC: GraphEdge[] = [
  { source: 'n-cve', target: 'n-prod', label: '影响产品', weight: 3 },
  { source: 'n-cve', target: 'n-tech', label: '利用技战术', weight: 2 },
  { source: 'n-vendor', target: 'n-prod', label: '维护方', weight: 1 },
  { source: 'n-cve', target: 'n-case', label: '证据来源', weight: 3 },
  { source: 'n-tech', target: 'n-case', label: '告警映射', weight: 2 },
  { source: 'n-kb', target: 'n-tech', label: '缓解对策', weight: 2 },
  { source: 'n-case', target: 'n-kb', label: '沉淀复用', weight: 2 },
]

function PatternsTab() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const { toast } = useToast()
  const [detail, setDetail] = useState<PatternDetail | null>(null)
  const closeDetail = useCallback(() => setDetail(null), [])
  const [flowSteps, setFlowSteps] = useState<FlowStep[]>(() => makeFlowStepsSpec())
  const [trendReadout, setTrendReadout] = useState('2026-12-31')
  const [graphNodeLabel, setGraphNodeLabel] = useState('CVE-2026-48219')

  const bundleQuery = useAsyncData(
    () => Promise.all([source.listHotspots({ limit: 3 }), source.listCases(), source.listKnowledgeItems()]),
    [source, resetVersion],
  )

  const hotspots = bundleQuery.data?.[0].items ?? []
  const caseItems = bundleQuery.data?.[1].items ?? []
  const knowledgeItems = bundleQuery.data?.[2].items ?? []
  const nonBlockedCase = caseItems.find((item) => item.status !== 'blocked')
  const fixtureBlocked = caseItems.find((item) => item.status === 'blocked')
  const blockedCase: Case | undefined = fixtureBlocked ?? (nonBlockedCase ? {
    ...nonBlockedCase,
    status: 'blocked',
    reason: nonBlockedCase.reason ?? '等待授权窗口确认（本地补充的阻塞态标本）',
  } : undefined)

  const hasFlowReady = flowSteps.some((step) => step.status === 'ready')

  const advanceFlow = () => {
    const current = flowSteps.find((step) => step.status === 'ready')
    if (!current) {
      toast({ title: '暂无可推进的就绪步骤', description: '请重置演示步骤以重新体验顺序闸（演示会话状态）。', tone: 'info' })
      return
    }
    if (current.key === 'run') {
      setFlowSteps((prev) => prev.map((step) => step.key === 'run' ? { ...step, detail: '真实环境需执行器与 Token 闸门；演示保持 ready，不伪造成功回执' } : step))
      toast({
        title: '到达 Run 执行闸：保持 ready',
        description: '真实环境需连接执行器并校验 Token；演示环境不伪造子进程执行结果（演示会话状态）。',
        tone: 'warning',
        durationMs: 5600,
      })
      return
    }
    const nextIndex = flowSteps.findIndex((step) => step.key === current.key) + 1
    setFlowSteps((prev) => prev.map((step, index) => {
      if (step.key === current.key) return { ...step, status: 'done', detail: '已在演示会话内推进（未写入后端）' }
      if (index === nextIndex && step.status === 'pending') return { ...step, status: 'ready', detail: '前置已完成，可点击「推进一步」' }
      return step
    }))
    toast({ title: `已推进「${current.label}」`, description: '顺序闸推进已更新本地 steps state（演示会话状态）。', tone: 'success' })
  }

  const detailTitle = !detail ? '业务标本详情' : detail.kind === 'hotspot' ? detail.item.title : detail.kind === 'case' ? detail.item.title : detail.item.title

  return (
    <div className="page-stack">
      <SpecSection title="三层语义徽章：事实 / 推断 / 裁决" subtitle="EvidenceLayerBadge 是 SecNews工作台最核心的视觉语义原语，三层层级互不混淆。">
        <div className="grid grid--3">
          <Card title="事实证据（fact）" subtitle="可回溯、可核验、有来源锚点" actions={<EvidenceLayerBadge layer="fact" />}>
            <p className="secondary">来自厂商公告、CVE 记录、全文快照或内部日志原文；必须携带时间戳与哈希或来源标识，禁止由模型改写后直接充当事实。</p>
          </Card>
          <Card title="AI 推断（inference）" subtitle="模型归纳、归因与建议，附置信度" actions={<EvidenceLayerBadge layer="inference" />}>
            <p className="secondary">跨源对齐、影响面推测与处置建议属于推断层；需要展示置信度与前提条件，模型失败或不可用时显式降级。</p>
          </Card>
          <Card title="人工裁决（decision）" subtitle="责任人确认、立项与发布决定" actions={<EvidenceLayerBadge layer="decision" />}>
            <p className="secondary">确认准入、批准建议、发布判断与关闭案件均为人工决定；按钮可用性由后端 allowed_actions 授予并留存审计。</p>
          </Card>
        </div>
      </SpecSection>

      <SpecSection
        title="真实业务模型卡片标本"
        subtitle="通过 useDataSource() 调 listHotspots({limit:3}) / listCases() / listKnowledgeItems() 取真实适配器数据，不直接引夹具。"
        action={<Button size="sm" variant="outline" leadingIcon="refresh" onClick={bundleQuery.reload}>重新读取适配器</Button>}
      >
        {bundleQuery.loading ? (
          <PageSkeleton layout="cards" />
        ) : bundleQuery.error ? (
          <ErrorState title="业务标本加载失败" description={bundleQuery.error} onRetry={bundleQuery.reload} />
        ) : (
          <div className="page-stack">
            <Card title="IntelCard 情报卡片（onOpen 打开本地 Drawer）" subtitle="点击「研判预览」不离开本页，直接在当前页抽屉查看事实锚点。">
              {hotspots.length > 0 ? (
                <div className="stack">
                  {hotspots.map((item, index) => (
                    <IntelCard key={item.id} item={item} rank={index + 1} onOpen={(target) => setDetail({ kind: 'hotspot', item: target })} />
                  ))}
                </div>
              ) : <EmptyState compact title="适配器未返回情报样本" description="可在顶栏切换场景或重置演示数据后重试。" />}
            </Card>

            <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
              <SectionHeader level={3} title="CaseSummaryCard 案件摘要（blocked 与非 blocked 各一）" subtitle="阻塞案件显式展示锁图标与阻塞原因，非阻塞案件正常进入研判。" />
              <div className="grid grid--2">
                {nonBlockedCase ? (
                  <CaseSummaryCard item={nonBlockedCase} onOpen={(target) => setDetail({ kind: 'case', item: target })} />
                ) : <EmptyState compact title="无非阻塞案件样本" description="当前适配器未返回 open / in_progress 案件。" />}
                {blockedCase ? (
                  <CaseSummaryCard item={blockedCase} onOpen={(target) => setDetail({ kind: 'case', item: target })} />
                ) : <EmptyState compact title="无阻塞案件样本" description="当前适配器未返回 blocked 案件。" />}
              </div>
            </div>

            <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
              <SectionHeader level={3} title="KnowledgeCard 知识卡片（2 个）" subtitle="展示标签、概念、掌握度与编译状态；点击查看卡片打开抽屉。" />
              <div className="grid grid--2">
                {knowledgeItems.slice(0, 2).map((item) => (
                  <KnowledgeCard key={item.id} item={item} onOpen={(target) => setDetail({ kind: 'knowledge', item: target })} />
                ))}
              </div>
              {knowledgeItems.length === 0 ? <EmptyState compact title="暂无知识条目样本" description="知识库适配器返回空列表。" /> : null}
            </div>
          </div>
        )}
      </SpecSection>

      <Card
        title="六步审批流标本（FlowStepper 顺序闸）"
        subtitle="初始 adopt=done、case=ready；本地按顺序推进，到达第 5 步 Run 时保持 ready 并说明真实环境需执行器，绝不伪造执行成功。"
        actions={<Button size="sm" variant="outline" leadingIcon="refresh" onClick={() => { setFlowSteps(makeFlowStepsSpec()); toast({ title: '六步演示已重置', description: 'steps 已恢复 adopt done / case ready（演示会话状态）。', tone: 'info' }) }}>重置演示步骤</Button>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
          <FlowStepper steps={flowSteps} />
          <div className="split" style={{ flexWrap: 'wrap' }}>
            <span className="muted">顺序约束：只允许存在唯一的 ready 步骤被推进；第 5 步 Run 只验证闸门提示，不标记 done。</span>
            <div className="cluster">
              <Button variant="primary" leadingIcon="arrow-right" disabled={!hasFlowReady} onClick={advanceFlow}>推进一步</Button>
            </div>
          </div>
        </div>
      </Card>

      <SpecSection title="数据可视化标本" subtitle="趋势、构成、ATT&CK 技战术热力、实体关系图谱与径向评分均支持本地交互读数。">
        <div className="page-stack">
          <div className="grid grid--2">
            <Card title="SignalTrendChart 收录与核验趋势" subtitle="点击或键盘聚焦数据点可更新读数与外部回调。">
              <SignalTrendChart data={TREND_SPEC} height={230} onPointSelect={(point) => setTrendReadout(point.label)} />
              <p className="mono muted" style={{ marginTop: 'var(--space-2)' }}>外部回调选中日期：{trendReadout}</p>
            </Card>
            <Card title="ThreatDonut 风险构成环图" subtitle="悬停分段高亮读数，图例显示精确数量与百分比。">
              <ThreatDonut segments={DONUT_SPEC} centerLabel="风险构成" totalLabel="150" />
            </Card>
          </div>

          <Card title="TechniqueHeatmap 技战术热力（5 列 × 4 行）" subtitle="rows 为 4 个阶段，columns 为 5 个技战术列，每列 cells 含 4 个数值；点击色块查看映射次数。">
            <TechniqueHeatmap rows={HEATMAP_ROWS_SPEC} columns={HEATMAP_COLUMNS_SPEC} />
          </Card>

          <Card title="EntityGraph 实体关系图谱" subtitle="6 个节点与 7 条关系边；支持拖拽画布、缩放、切换文字索引与查看相邻实体。">
            <EntityGraph nodes={GRAPH_NODES_SPEC} edges={GRAPH_EDGES_SPEC} onSelectNode={(node) => setGraphNodeLabel(node.label)} />
            <p className="mono muted" style={{ marginTop: 'var(--space-2)' }}>当前外部回调记录节点：{graphNodeLabel}</p>
          </Card>

          <Card title="RadialScore 三档评分仪表" subtitle="tone 支持 accent / warning / critical，对应高、中、低三档评分语义。">
            <div className="cluster" style={{ justifyContent: 'space-around', gap: 'var(--space-6)' }}>
              <RadialScore value={92} label="高可信核验" tone="accent" />
              <RadialScore value={64} label="交叉核验中" tone="warning" />
              <RadialScore value={36} label="低可信待证" tone="critical" />
            </div>
          </Card>
        </div>
      </SpecSection>

      <Drawer
        open={detail !== null}
        onClose={closeDetail}
        title={detailTitle}
        description="由 IntelCard / CaseSummaryCard / KnowledgeCard 的 onOpen 回调打开的本地详情抽屉。"
        footer={<Button variant="primary" onClick={closeDetail}>返回标本页</Button>}
      >
        {detail?.kind === 'hotspot' ? (
          <div className="stack">
            <div className="cluster"><EvidenceLayerBadge layer="fact" /><Badge tone="info">质量 {detail.item.quality_score ?? '—'}</Badge></div>
            <p className="secondary">{detail.item.summary ?? '暂无摘要'}</p>
            <KeyValueList
              columns={2}
              items={[
                { label: '来源', value: detail.item.source },
                { label: '发布时间', value: formatFullDateTime(detail.item.published_at), mono: true },
                { label: '情报域', value: detail.item.intel_domain ?? 'other', mono: true },
                { label: '标题核验', value: detail.item.url_check_status ?? 'pending', mono: true },
              ]}
            />
            <EvidenceQuoteList items={[{ id: detail.item.id, title: detail.item.title, summary: detail.item.summary, hash: `${detail.item.id}-fulltext`, source: detail.item.source }]} />
          </div>
        ) : detail?.kind === 'case' ? (
          <div className="stack">
            <div className="cluster"><StatusBadge status={detail.item.status ?? 'open'} /><Badge tone="high">{(detail.item.priority ?? 'p2').toUpperCase()}</Badge></div>
            <p className="secondary">{detail.item.question}</p>
            {detail.item.reason ? <Alert tone="warning" title="案件阻塞或备注原因">{detail.item.reason}</Alert> : null}
            <KeyValueList
              columns={2}
              items={[
                { label: 'Case ID', value: detail.item.id, mono: true },
                { label: '版本 revision', value: detail.item.revision ?? 1, mono: true },
                { label: 'SLA 截止', value: formatFullDateTime(detail.item.due_at), mono: true },
                { label: '负责人角色', value: detail.item.owner_role ?? 'analyst' },
              ]}
            />
            <PermissionHint allowed={detail.item.allowed_actions} />
          </div>
        ) : detail?.kind === 'knowledge' ? (
          <div className="stack">
            <div className="cluster cluster--tight">{(detail.item.tags ?? []).map((tag) => <Tag key={tag}>{tag}</Tag>)}</div>
            <KeyValueList
              columns={2}
              items={[
                { label: '来源类型', value: detail.item.source, mono: true },
                { label: '主题', value: detail.item.topic ?? detail.item.domain ?? '未分类' },
                { label: '掌握度', value: `${Math.round((detail.item.mastery ?? 0) * 100)}%`, mono: true },
                { label: '编译状态', value: detail.item.compiled ? '已编译' : '待编译' },
              ]}
            />
            <Progress value={Math.round((detail.item.mastery ?? 0) * 100)} label="掌握度" />
            <p className="secondary">关联概念：{(detail.item.concepts ?? []).join(' · ') || '待抽取'}</p>
          </div>
        ) : null}
      </Drawer>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 5. 全状态与守卫标本                                                         */
/* -------------------------------------------------------------------------- */

const P1_PRINCIPLES_SPEC = [
  { code: 'P1', name: '诚实状态优先于更多功能', rule: '错误 ≠ 空态，降级声明原因，ok:true 必有结果', landing: 'ScenarioBoundary、ErrorState / EmptyState 分离、DegradedBanner' },
  { code: 'P2', name: '一个概念一个名字一个口径', rule: '跨页数字走统计口径注册表，同屏不出现两个「今日」', landing: '路由标题与指标单位统一注册在 routeManifest / MetricCard' },
  { code: 'P3', name: '以对象做导航', rule: '一级菜单挂情报/知识/行动/回执，每路由至少一持久入口', landing: 'PRIMARY_MENUS 恒为 4 项，二级入口走 SUBNAV_DEFS' },
  { code: 'P4', name: '自动化每一环留人工闸与审计面', rule: '确认/发布/执行默认有闸，状态可见可数', landing: 'allowed_actions 驱动按钮，FlowStepper 顺序推进' },
  { code: 'P5', name: '先全文、后摘要、再知识', rule: '内容完整性分级是 AI 链路前置', landing: 'EvidenceLayerBadge fact/inference/decision 与 evidence_level 字段' },
]

const SUMMARY_MODE_SPEC: Array<{ mode: string; tone: Tone; badge: string; condition: string; behavior: string }> = [
  { mode: 'llm', tone: 'accent', badge: '叙事摘要', condition: '模型正常返回有效摘要', behavior: '展示 LLM 摘要文本，并标注模型与生成元信息' },
  { mode: 'llm_failed', tone: 'warning', badge: '摘要生成失败', condition: '模型调用异常、超时或输出不可用', behavior: '提示失败原因，回退到事实摘录，不冒充模型叙事' },
  { mode: 'llm_unavailable', tone: 'warning', badge: '模型不可用降级', condition: '无可用 provider 或引擎未配置 Token', behavior: '显示 DegradedBanner，采用规则模板摘录原文要点' },
  { mode: 'no_input', tone: 'neutral', badge: '无输入条目', condition: '时间窗内没有可汇总的条目（正常空输入）', behavior: '明确提示无输入，不显示报错也不伪造摘要' },
]

const GATE_STATUS_SPEC: Array<{ gate: string; badgeStatus: string; confirmEnabled: boolean; rule: string }> = [
  { gate: 'allowed', badgeStatus: 'healthy', confirmEnabled: true, rule: '白名单放行：人工「确认准入」按钮可用，点击后写入 confirmed 并留痕' },
  { gate: 'pending', badgeStatus: 'pending', confirmEnabled: false, rule: '门禁评估中：确认禁用，提示等待 L0–L2 过滤与准入规则完成' },
  { gate: 'error', badgeStatus: 'error', confirmEnabled: false, rule: '门禁自身异常：确认禁用（fail-closed），暴露异常原因并提供重试评估' },
  { gate: 'rejected', badgeStatus: 'rejected', confirmEnabled: false, rule: '门禁拒绝：确认禁用，展示 rejected_reason 拒收原因供审计回看' },
]

type ActionPreset = 'confirm-only' | 'none' | 'both'

const PRESET_ACTIONS: Record<ActionPreset, string[]> = {
  'confirm-only': ['confirm'],
  none: [],
  both: ['confirm', 'dismiss'],
}

function StatesTab() {
  const { toast } = useToast()
  const schedule = useTimeouts()
  const [emptyRestored, setEmptyRestored] = useState(false)
  const [errorRetrying, setErrorRetrying] = useState(false)
  const [errorRecovered, setErrorRecovered] = useState(false)
  const [actionPreset, setActionPreset] = useState<ActionPreset>('confirm-only')
  const [decisionStatus, setDecisionStatus] = useState<'draft' | 'confirmed' | 'dismissed'>('draft')

  const currentAllowed = PRESET_ACTIONS[actionPreset]
  const canConfirm = currentAllowed.includes('confirm')
  const canDismiss = currentAllowed.includes('dismiss')

  const handleStateRetry = () => {
    setErrorRetrying(true)
    schedule(() => {
      setErrorRetrying(false)
      setErrorRecovered(true)
      toast({ title: '模拟重试成功', description: '600ms 后恢复样本视图（演示会话状态）。', tone: 'success' })
    }, 600)
  }

  return (
    <div className="page-stack">
      <SpecSection title="五种状态并排标本" subtitle="同一信息位在正常、加载骨架、空态、错误与降级之间切换时的真实视觉契约。">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: 'var(--space-4)' }}>
          <Card title="1. 正常 Normal" subtitle="数据完整返回" actions={<StatusBadge status="healthy" />}>
            <div className="stack">
              <EvidenceLayerBadge layer="fact" />
              <strong>边界网关远程执行漏洞通告</strong>
              <p className="muted">来源 CISA KEV · 标题已核验 · 质量 92</p>
              <Progress value={92} label="证据完整度" size="sm" />
            </div>
          </Card>
          <Card title="2. 加载骨架 Loading" subtitle="保持布局稳定，不闪空态" actions={<StatusBadge status="running" label="加载中" />}>
            <div className="stack" aria-busy="true" aria-label="加载骨架示例">
              <div style={{ width: 64 }}><Skeleton variant="circle" /></div>
              <Skeleton variant="title" />
              <Skeleton variant="text" lines={3} />
              <Skeleton variant="block" lines={1} />
            </div>
          </Card>
          <Card title="3. 空态 Empty" subtitle="200 OK 且 items = 0" actions={<StatusBadge status="draft" label="零结果" />}>
            {emptyRestored ? (
              <div className="stack">
                <StatusBadge status="verified" label="已恢复样本" />
                <strong>筛选已放宽，重新展示 2 条情报</strong>
                <p className="muted">空态按钮直接驱动本地 state 回到正常内容（演示会话状态）。</p>
                <Button size="sm" variant="outline" onClick={() => setEmptyRestored(false)}>再次查看空态</Button>
              </div>
            ) : (
              <EmptyState
                compact
                icon="filter"
                title="当前筛选无记录"
                description="时间窗内没有符合条件的条目，这不是接口错误。"
                action={<Button size="sm" variant="primary" onClick={() => { setEmptyRestored(true); toast({ title: '空态已切回正常视图', description: '仅更新演示会话状态。', tone: 'success' }) }}>切换回正常视图</Button>}
              />
            )}
          </Card>
          <Card title="4. 错误 Error" subtitle="非 2xx / 网络异常（≠ 空态）" actions={<StatusBadge status="error" />}>
            {errorRecovered ? (
              <div className="stack">
                <Alert tone="success" title="重试后已恢复">样本数据重新载入完成（演示会话状态）。</Alert>
                <Button size="sm" variant="outline" onClick={() => setErrorRecovered(false)}>重新查看 ErrorState</Button>
              </div>
            ) : (
              <ErrorState compact title="上游聚合失败" description="接口返回 503，保留错误码与重试入口，绝不展示成「暂无数据」。" errorCode="HTTP 503 · UPSTREAM_DOWN" retrying={errorRetrying} onRetry={handleStateRetry} />
            )}
          </Card>
          <Card title="5. 降级 Degraded" subtitle="功能可用但能力收窄" actions={<StatusBadge status="degraded" />}>
            <div className="stack">
              <DegradedBanner reason="模型网关不可用" impact="摘要改为规则摘录" />
              <Badge tone="warning">summary_mode=llm_unavailable</Badge>
              <p className="muted">事实原文链接仍然保留，AI 推断段明确标注已降级。</p>
              <Button size="sm" variant="soft" fullWidth onClick={() => toast({ title: '降级详情', description: '降级原因、影响范围与恢复条件全部对用户可见（演示会话状态）。', tone: 'info' })}>查看降级口径</Button>
            </div>
          </Card>
        </div>
      </SpecSection>

      <SpecSection title="P1 五原则与错误 / 空态语义对照" subtitle="产品五原则不是口号，而是可检查的状态、文案与组件映射。">
        <div className="data-table-wrap">
          <div className="data-table-scroll">
            <table className="data-table">
              <caption className="sr-only">P1 至 P5 产品五原则对照表</caption>
              <thead>
                <tr>
                  <th scope="col">原则编号</th>
                  <th scope="col">名称</th>
                  <th scope="col">核心约束</th>
                  <th scope="col">界面与代码落点</th>
                </tr>
              </thead>
              <tbody>
                {P1_PRINCIPLES_SPEC.map((row) => (
                  <tr key={row.code}>
                    <td><Badge tone="accent">{row.code}</Badge></td>
                    <td><strong>{row.name}</strong></td>
                    <td>{row.rule}</td>
                    <td className="secondary">{row.landing}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="data-table-wrap" style={{ marginTop: 'var(--space-4)' }}>
          <div className="data-table-scroll">
            <table className="data-table">
              <caption className="sr-only">错误与空态等基础状态语义对照</caption>
              <thead>
                <tr>
                  <th scope="col">状态类别</th>
                  <th scope="col">接口 / 数据事实</th>
                  <th scope="col">视觉与文案策略</th>
                  <th scope="col">允许的用户动作</th>
                </tr>
              </thead>
              <tbody>
                <tr><td><Badge tone="success">正常结果</Badge></td><td>2xx 且 items 非空</td><td>呈现列表与证据层级徽章</td><td>深读、确认、进入下一审批步</td></tr>
                <tr><td><Badge tone="neutral">空态</Badge></td><td>2xx 且 items 为空（业务零结果）</td><td>EmptyState 说明筛选口径，不给错误码</td><td>放宽筛选、清除关键词、返回全部</td></tr>
                <tr><td><Badge tone="critical">错误</Badge></td><td>非 2xx、超时或解析失败</td><td>ErrorState + 错误码 + role=alert，禁止渲染成空列表</td><td>主动重试、查看诊断信息</td></tr>
                <tr><td><Badge tone="warning">降级</Badge></td><td>2xx 但能力受限（如模型不可用）</td><td>DegradedBanner 公开声明原因与影响面</td><td>阅读事实原文、人工接管判断</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </SpecSection>

      <SpecSection title="summary_mode 与 gate_status 权限语义" subtitle="枚举标签与可执行权限一一对应，不用同一个「可用」掩盖后台差异。">
        <div className="grid grid--2">
          <Card title="summary_mode 四种枚举标签" subtitle="简报与摘要生成方式的诚实标签。" flush>
            <div className="data-table-wrap">
              <div className="data-table-scroll">
                <table className="data-table">
                  <caption className="sr-only">summary_mode 枚举标签对照</caption>
                  <thead>
                    <tr><th scope="col">枚举值</th><th scope="col">标签</th><th scope="col">触发条件</th><th scope="col">界面行为</th></tr>
                  </thead>
                  <tbody>
                    {SUMMARY_MODE_SPEC.map((row) => (
                      <tr key={row.mode}>
                        <td><code className="mono">{row.mode}</code></td>
                        <td><Badge tone={row.tone}>{row.badge}</Badge></td>
                        <td className="secondary">{row.condition}</td>
                        <td className="secondary">{row.behavior}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Card>

          <Card title="gate_status 确认权限差异" subtitle="情报准入闸四个状态的「确认」按钮权限。" flush>
            <div className="data-table-wrap">
              <div className="data-table-scroll">
                <table className="data-table">
                  <caption className="sr-only">gate_status 与确认按钮权限对照</caption>
                  <thead>
                    <tr><th scope="col">gate_status</th><th scope="col">状态展示</th><th scope="col">确认按钮</th><th scope="col">权限规则</th></tr>
                  </thead>
                  <tbody>
                    {GATE_STATUS_SPEC.map((row) => (
                      <tr key={row.gate}>
                        <td><code className="mono">{row.gate}</code></td>
                        <td><StatusBadge status={row.badgeStatus} label={`gate=${row.gate}`} /></td>
                        <td>{row.confirmEnabled ? <Badge tone="success">可用</Badge> : <Badge tone="neutral" icon="lock">禁用</Badge>}</td>
                        <td className="secondary">{row.rule}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Card>
        </div>
      </SpecSection>

      <Card
        title="P4 交互标本：allowed_actions 列表驱动按钮"
        subtitle="前端不自行推断用户能不能点；后端返回什么动作集合，界面就开放什么动作（演示会话状态，不写入后端）。"
        actions={<Badge tone="accent" icon="lock">P4 权限守卫</Badge>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-5)' })}>
          <PermissionHint allowed={currentAllowed} />
          <div className="split" style={{ flexWrap: 'wrap' }}>
            <SegmentedControl<ActionPreset>
              value={actionPreset}
              onChange={(next) => { setActionPreset(next); setDecisionStatus('draft') }}
              ariaLabel="切换 allowed_actions 预设"
              options={[
                { value: 'confirm-only', label: "['confirm']" },
                { value: 'none', label: '[]' },
                { value: 'both', label: "['confirm','dismiss']" },
              ]}
            />
            <div className="cluster">
              <span className="muted">当前对象状态：</span>
              <StatusBadge status={decisionStatus} />
            </div>
          </div>

          <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-3)' })}>
            <div className="split" style={{ flexWrap: 'wrap' }}>
              <strong>建议：将边缘暴露面临时收敛纳入变更窗口</strong>
              <code className="mono">allowed_actions = [{currentAllowed.map((a) => `'${a}'`).join(', ')}]</code>
            </div>
            <div className="cluster">
              <Button
                variant="primary"
                leadingIcon={canConfirm ? 'check' : 'lock'}
                disabled={!canConfirm}
                onClick={() => {
                  setDecisionStatus('confirmed')
                  toast({ title: '建议已确认', description: '按钮可用性来自 allowed_actions 包含 confirm（演示会话状态）。', tone: 'success' })
                }}
              >
                确认建议（disabled 守卫演示）
              </Button>
              {canDismiss ? (
                <Button
                  variant="ghost"
                  onClick={() => {
                    setDecisionStatus('dismissed')
                    toast({ title: '建议已忽略', description: '忽略按钮因 allowed_actions 包含 dismiss 而渲染（演示会话状态）。', tone: 'info' })
                  }}
                >
                  忽略建议（条件渲染显示）
                </Button>
              ) : (
                <span className="muted">「忽略建议」未在 allowed_actions 中开放 → 按钮不渲染</span>
              )}
            </div>
            <p className="muted">说明：「确认建议」演示 <code className="mono">disabled=&#123;!allowed.includes('confirm')&#125;</code> 禁用策略；「忽略建议」演示数组包含判断的显示/隐藏策略。</p>
          </div>
        </div>
      </Card>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 6. 动效与性能实验室                                                         */
/* -------------------------------------------------------------------------- */

interface BenchResult {
  totalFrames: number
  medianMs: number
  fps: number
  p95Ms: number
  over25Pct: number
  minMs: number
  maxMs: number
}

function medianSorted(sorted: number[]): number {
  if (sorted.length === 0) return 0
  const mid = Math.floor(sorted.length / 2)
  if (sorted.length % 2 === 1) return sorted[mid] ?? 0
  return ((sorted[mid - 1] ?? 0) + (sorted[mid] ?? 0)) / 2
}

const BENCH_SQUARE_COUNT = 12

function MotionTab({ autoStartToken }: { autoStartToken: number }) {
  const { toast } = useToast()
  const [reducedMotion, setReducedMotion] = useState(() => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches)

  const stageRef = useRef<HTMLDivElement>(null)
  const squareRefs = useRef<Array<HTMLDivElement | null>>([])
  const rafRef = useRef<number | null>(null)
  const [benchRunning, setBenchRunning] = useState(false)
  const [benchResult, setBenchResult] = useState<BenchResult | null>(null)

  const latencyTargetRef = useRef<HTMLButtonElement>(null)
  const latencyRunRef = useRef(0)
  const [latencyClicks, setLatencyClicks] = useState(0)
  const [latencySamples, setLatencySamples] = useState<number[]>([])
  const [latencyRunning, setLatencyRunning] = useState(false)

  useEffect(() => {
    const mql = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = (event: MediaQueryListEvent) => setReducedMotion(event.matches)
    setReducedMotion(mql.matches)
    mql.addEventListener('change', onChange)
    return () => mql.removeEventListener('change', onChange)
  }, [])

  const resetSquares = useCallback(() => {
    squareRefs.current.forEach((el) => {
      if (!el) return
      el.style.setProperty('--bench-x', '0px')
      el.style.setProperty('--bench-scale', '1')
      el.style.setProperty('--bench-opacity', '1')
    })
  }, [])

  const runBenchmark = useCallback(() => {
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    resetSquares()
    setBenchResult(null)
    setBenchRunning(true)

    const stageWidth = stageRef.current?.clientWidth ?? 720
    const maxTravel = Math.max(120, stageWidth - 88)
    const stamps: number[] = []
    const startedAt = performance.now()

    const finish = () => {
      rafRef.current = null
      resetSquares()
      const intervals = stamps.slice(1).map((stamp, i) => stamp - (stamps[i] ?? stamp)).filter((delta) => delta > 0)
      setBenchRunning(false)
      if (intervals.length === 0) {
        toast({ title: '基准采样帧不足', description: 'requestAnimationFrame 未产生有效帧间隔，请保持页面前台后重试。', tone: 'warning' })
        return
      }
      const sorted = [...intervals].sort((a, b) => a - b)
      const medianMs = medianSorted(sorted)
      const p95Index = Math.min(sorted.length - 1, Math.max(0, Math.ceil(sorted.length * 0.95) - 1))
      const over25Count = intervals.filter((delta) => delta > 25).length
      setBenchResult({
        totalFrames: stamps.length,
        medianMs,
        fps: medianMs > 0 ? 1000 / medianMs : 0,
        p95Ms: sorted[p95Index] ?? medianMs,
        over25Pct: (over25Count / intervals.length) * 100,
        minMs: sorted[0] ?? medianMs,
        maxMs: sorted[sorted.length - 1] ?? medianMs,
      })
    }

    const tick = (now: number) => {
      stamps.push(now)
      const elapsed = now - startedAt
      const progress = Math.min(1, Math.max(0, elapsed / 1200))
      const travel = (1 - Math.cos(progress * Math.PI * 2)) / 2
      const arc = Math.sin(progress * Math.PI)
      squareRefs.current.forEach((el, index) => {
        if (!el) return
        const laneFactor = 0.68 + (index % 4) * 0.1
        el.style.setProperty('--bench-x', `${(travel * maxTravel * laneFactor).toFixed(2)}px`)
        el.style.setProperty('--bench-scale', (1 + arc * (index % 2 === 0 ? 0.42 : 0.24)).toFixed(3))
        el.style.setProperty('--bench-opacity', (0.58 + 0.42 * arc).toFixed(3))
      })
      if (elapsed < 1200) {
        rafRef.current = window.requestAnimationFrame(tick)
      } else {
        finish()
      }
    }

    rafRef.current = window.requestAnimationFrame(tick)
  }, [resetSquares, toast])

  useEffect(() => {
    if (autoStartToken <= 0) return undefined
    runBenchmark()
    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
    }
  }, [autoStartToken, runBenchmark])

  useEffect(() => () => {
    if (rafRef.current !== null) window.cancelAnimationFrame(rafRef.current)
    latencyRunRef.current += 1
  }, [])

  const runLatencyBenchmark = useCallback(async () => {
    const target = latencyTargetRef.current
    if (!target || latencyRunning) return
    const runId = ++latencyRunRef.current
    setLatencyRunning(true)
    setLatencySamples([])
    const samples: number[] = []
    for (let i = 0; i < 20; i += 1) {
      if (latencyRunRef.current !== runId) return
      const before = performance.now()
      target.click()
      await new Promise<void>((resolve) => {
        window.requestAnimationFrame(() => resolve())
      })
      const delta = performance.now() - before
      samples.push(delta)
      setLatencySamples([...samples])
    }
    if (latencyRunRef.current !== runId) return
    setLatencyRunning(false)
    const sorted = [...samples].sort((a, b) => a - b)
    const median = medianSorted(sorted)
    const under100 = samples.filter((value) => value < 100).length
    toast({
      title: '交互响应延迟基准完成',
      description: `20 次中 ${under100} 次 <100ms；最小 ${Math.min(...samples).toFixed(1)}ms / 中位 ${median.toFixed(1)}ms / 最大 ${Math.max(...samples).toFixed(1)}ms。`,
      tone: under100 === samples.length ? 'success' : 'warning',
    })
  }, [latencyRunning, toast])

  const latencyStats = useMemo(() => {
    if (latencySamples.length === 0) return null
    const sorted = [...latencySamples].sort((a, b) => a - b)
    return {
      min: sorted[0] ?? 0,
      max: sorted[sorted.length - 1] ?? 0,
      median: medianSorted(sorted),
      under100: latencySamples.filter((value) => value < 100).length,
    }
  }, [latencySamples])

  return (
    <div className="page-stack">
      <SpecSection title="动效规范与减少动态效果实时状态" subtitle="快反馈、短位移、只动合成层友好属性，并尊重操作系统的减少动态效果偏好。">
        <div className="grid grid--4">
          <Card title="90ms 内反馈" subtitle="按压、悬停底色、开关拨动"><p className="secondary">使用 <code className="mono">--duration-feedback</code>，让用户操作后立即看到响应。</p></Card>
          <Card title="160ms 微交互" subtitle="下划线、徽标、选中态位移"><p className="secondary">使用 <code className="mono">--duration-micro</code> 搭配 <code className="mono">--ease-out</code>。</p></Card>
          <Card title="220ms 面板进出" subtitle="抽屉、弹窗、Toast"><p className="secondary">使用 <code className="mono">--duration-panel</code> 完成位移与透明度收敛。</p></Card>
          <Card
            title="prefers-reduced-motion 实时状态"
            subtitle="监听 matchMedia change 实时更新"
            actions={reducedMotion ? <Badge tone="warning" icon="pause">已开启减少动效</Badge> : <Badge tone="success" icon="check">标准动效偏好</Badge>}
          >
            <p className="mono secondary">{'window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches'} = <strong>{String(reducedMotion)}</strong></p>
          </Card>
        </div>
        <Alert tone="info" title="只动 transform / opacity / color 属性族">
          位移与缩放只改 <code className="mono">transform</code>（translate3d / scale），显隐只改 <code className="mono">opacity</code>，反馈色只改 <code className="mono">color / background-color / border-color</code>，避免触发布局回流（layout）与大面积重绘。
        </Alert>
      </SpecSection>

      <Card
        title="GPU 合成层基准测试台（12 方块 · 1.2s）"
        subtitle="rAF 直接写入 DOM CSS 自定义属性驱动 transform / opacity，不触发 React 每帧重渲染；同时记录真实帧间隔数组。"
        actions={<Button variant="primary" leadingIcon="play" loading={benchRunning} loadingLabel="基准运行中…" onClick={runBenchmark}>播放合成层基准（1.2s）</Button>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
          <div
            ref={stageRef}
            aria-label="12 个合成层基准运动方块舞台"
            style={{ position: 'relative', height: 328, background: 'var(--surface-subtle)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', overflow: 'hidden' }}
          >
            {Array.from({ length: BENCH_SQUARE_COUNT }, (_, index) => (
              <div
                key={`track-${index}`}
                aria-hidden="true"
                style={{ position: 'absolute', left: 'var(--space-4)', right: 'var(--space-4)', top: `${34 + index * 25}px`, height: 1, background: 'var(--border-subtle)', pointerEvents: 'none' }}
              />
            ))}
            {Array.from({ length: BENCH_SQUARE_COUNT }, (_, index) => (
              <div
                key={`square-${index}`}
                ref={(node) => { squareRefs.current[index] = node }}
                style={{
                  position: 'absolute',
                  left: 'var(--space-4)',
                  top: `${12 + index * 25}px`,
                  width: 38,
                  height: 21,
                  borderRadius: 'var(--radius-xs)',
                  background: index % 3 === 0 ? 'var(--accent)' : index % 3 === 1 ? 'var(--info)' : 'var(--ink-strong)',
                  color: 'var(--ink-on-accent)',
                  display: 'grid',
                  placeItems: 'center',
                  fontSize: 11,
                  fontFamily: 'var(--font-mono)',
                  transform: 'translate3d(var(--bench-x, 0px), 0, 0) scale(var(--bench-scale, 1))',
                  opacity: 'var(--bench-opacity, 1)',
                  willChange: benchRunning ? 'transform, opacity' : 'auto',
                  ...cssVars({ '--bench-x': '0px', '--bench-scale': 1, '--bench-opacity': 1 }),
                }}
              >
                {index + 1}
              </div>
            ))}
          </div>

          {benchResult ? (
            <div className="stack">
              <div className="split" style={{ flexWrap: 'wrap' }}>
                <div className="cluster">
                  {benchResult.medianMs <= 20 ? (
                    <Badge tone="success" icon="check-circle">达到 60fps 帧预算</Badge>
                  ) : (
                    <Badge tone="warning" icon="alert">低于目标，查看实测值</Badge>
                  )}
                  <span className="muted">判定口径：中位帧间隔 ≤ 20ms（60fps 理论预算 16.67ms，预留调度容差）</span>
                </div>
                <span className="mono muted">区间 {benchResult.minMs.toFixed(2)}–{benchResult.maxMs.toFixed(2)} ms</span>
              </div>
              <div className="grid grid--metrics">
                <MetricCard label="总帧数（时间戳采样）" value={benchResult.totalFrames} unit="帧" icon="activity" note="1.2s 内 rAF 回调次数" />
                <MetricCard label="中位帧间隔" value={benchResult.medianMs.toFixed(2)} unit="ms" icon="clock" note={`≈ ${benchResult.fps.toFixed(1)} FPS（1000 / median）`} tone={benchResult.medianMs <= 20 ? 'accent' : 'warning'} />
                <MetricCard label="P95 帧间隔" value={benchResult.p95Ms.toFixed(2)} unit="ms" icon="zap" note="95% 的帧间隔不超过此值" />
                <MetricCard label=">25ms 慢帧占比" value={benchResult.over25Pct.toFixed(1)} unit="%" icon="alert" tone={benchResult.over25Pct <= 5 ? 'neutral' : 'warning'} note="掉帧风险参考阈值 25ms" />
              </div>
            </div>
          ) : (
            <p className="muted">{benchRunning ? '正在采集 1.2 秒真实 rAF 时间戳，结束后自动计算分位数与慢帧占比…' : '尚未运行或结果已清空。点击右上角「播放合成层基准（1.2s）」开始实测（结果不预填假值）。'}</p>
          )}
        </div>
      </Card>

      <Card
        title="交互响应延迟测量（点击 → 下一次绘制帧）"
        subtitle="对专用目标按钮程序派发 20 次 .click()，记录派发前 performance.now() 到下一次 requestAnimationFrame 回调的耗时。"
        actions={<Button variant="primary" leadingIcon="zap" loading={latencyRunning} loadingLabel="正在派发 20 次点击…" onClick={() => void runLatencyBenchmark()}>测量 20 次点击响应</Button>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
          <div className="surface-panel split" style={{ flexWrap: 'wrap', background: 'var(--accent-soft)' }}>
            <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)' })}>
              <strong>专用「基准点击目标」按钮（每次点击提交一次 React state 计数）</strong>
              <span className="muted">也可手动鼠标点击或键盘聚焦后按 Enter 测试；已累计点击 <strong className="mono">{latencyClicks}</strong> 次。</span>
            </div>
            <button
              ref={latencyTargetRef}
              type="button"
              className="btn btn--primary btn--lg"
              onClick={(event) => {
                setLatencyClicks((count) => count + 1)
                if (event.nativeEvent.isTrusted) {
                  toast({ title: `手动点击基准目标 #${latencyClicks + 1}`, description: '真实指针/键盘触发（isTrusted=true），演示会话状态。', tone: 'info' })
                }
              }}
            >
              <span>基准点击目标（{latencyClicks}）</span>
            </button>
          </div>

          {latencyStats ? (
            <>
              <div className="split" style={{ flexWrap: 'wrap' }}>
                <div className="cluster">
                  {latencyStats.under100 === latencySamples.length ? (
                    <Badge tone="success" icon="check-circle">全部 {latencySamples.length} 次均 &lt;100ms</Badge>
                  ) : (
                    <Badge tone="warning" icon="alert">{latencyStats.under100}/{latencySamples.length} 次 &lt;100ms</Badge>
                  )}
                  <span className="muted">判定标准：单次耗时 &lt;100ms（每次独立打 Badge 见下方样本明细）</span>
                </div>
                <span className="mono muted">样本数 {latencySamples.length}</span>
              </div>
              <div className="grid grid--3">
                <MetricCard label="最小耗时" value={latencyStats.min.toFixed(2)} unit="ms" note="performance.now() 差值" tone="accent" />
                <MetricCard label="中位耗时" value={latencyStats.median.toFixed(2)} unit="ms" note="20 次样本中位数" />
                <MetricCard label="最大耗时" value={latencyStats.max.toFixed(2)} unit="ms" note="含最长一次帧调度等待" tone={latencyStats.max < 100 ? 'neutral' : 'warning'} />
              </div>
              <div className="cluster cluster--tight" aria-label="20 次延迟样本明细">
                {latencySamples.map((sample, index) => (
                  <span key={index} style={{ display: 'inline-flex', alignItems: 'center', gap: 'var(--space-2)', padding: 'var(--space-1) var(--space-2)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-xs)', background: 'var(--surface-subtle)' }}>
                    <span className="mono">#{index + 1} {sample.toFixed(1)}ms</span>
                    <Badge tone={sample < 100 ? 'success' : 'critical'}>{sample < 100 ? '<100ms' : '≥100ms'}</Badge>
                  </span>
                ))}
              </div>
            </>
          ) : (
            <p className="muted">{latencyRunning ? `正在逐次点击并等待下一帧绘制（已完成 ${latencySamples.length}/20 次）…` : '尚未测量。点击「测量 20 次点击响应」查看真实最小 / 中位 / 最大耗时。'}</p>
          )}
          <Alert tone="info" title="测量口径说明">
            本指标从 JS 调用 <code className="mono">element.click()</code> 前一刻计时到下一次 <code className="mono">requestAnimationFrame</code> 回调执行，包含 React 同步提交、样式计算以及浏览器帧调度等待时间；后台标签页 rAF 节流会显著抬高读数，请在页面前台运行。
          </Alert>
        </div>
      </Card>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 7. 路由与后端对接映射                                                       */
/* -------------------------------------------------------------------------- */

interface RouteTableRow {
  path: PageRoutePath
  label: string
  productionComponent: string
  apiPrefixes: string[]
}

function redirectKindTone(kind: RedirectSpec['kind']): Tone {
  if (kind === 'query') return 'info'
  if (kind === 'category') return 'accent'
  if (kind === 'legacyKnowledge') return 'warning'
  if (kind === 'reader') return 'high'
  return 'neutral'
}

function redirectTargetText(spec: RedirectSpec): string {
  if (spec.to) return spec.to
  if (spec.kind === 'category') return '参数动态映射：/category/:cat → /（CategoryRedirect 将分类参数归并至雷达首页）'
  if (spec.kind === 'legacyKnowledge') return '参数动态映射：import / process / compile / compound → /knowledge/pipeline?step=<对应 key>；其余旧步参 → /knowledge'
  if (spec.kind === 'reader') return '参数动态映射：/reader/:id → /knowledge/deep-read/:id（参数经 encodeURIComponent 编码保留）'
  return '由重定向组件按当前 URL 参数动态计算目标地址'
}

function RoutesTab() {
  const [routeQuery, setRouteQuery] = useState('')

  const allRouteRows = useMemo<RouteTableRow[]>(() => PAGE_ROUTE_PATHS.map((path) => ({
    path,
    label: PAGE_ROUTE_META[path].label,
    productionComponent: PAGE_ROUTE_META[path].productionComponent,
    apiPrefixes: PAGE_ROUTE_META[path].apiPrefixes,
  })), [])

  const filteredRoutes = useMemo(() => {
    const q = routeQuery.trim().toLowerCase()
    if (!q) return allRouteRows
    return allRouteRows.filter((row) => (
      row.path.toLowerCase().includes(q)
      || row.label.toLowerCase().includes(q)
      || row.productionComponent.toLowerCase().includes(q)
      || row.apiPrefixes.some((api) => api.toLowerCase().includes(q))
    ))
  }, [allRouteRows, routeQuery])

  const routeColumns = useMemo<Column<RouteTableRow>[]>(() => [
    {
      key: 'path',
      header: '演示 / 生产路径',
      sortValue: (row) => row.path,
      render: (row) => <Link to={row.path} className="mono text-link">{row.path}</Link>,
    },
    {
      key: 'label',
      header: '中文标题',
      sortValue: (row) => row.label,
      render: (row) => <strong>{row.label}</strong>,
    },
    {
      key: 'productionComponent',
      header: '生产组件名 productionComponent',
      sortValue: (row) => row.productionComponent,
      render: (row) => <code className="mono">{row.productionComponent}</code>,
      hideOnMobile: true,
    },
    {
      key: 'apiPrefixes',
      header: '后端 API 前缀 apiPrefixes',
      render: (row) => (
        <div className="cluster cluster--tight">
          {row.apiPrefixes.slice(0, 3).map((api) => <code key={api} className="mono muted" style={{ fontSize: '11px' }}>{api}</code>)}
          {row.apiPrefixes.length > 3 ? <Badge tone="neutral">+{row.apiPrefixes.length - 3} 个接口</Badge> : null}
        </div>
      ),
      hideOnMobile: true,
    },
    {
      key: 'open',
      header: '操作',
      render: (row) => <Link to={row.path} className="text-link">打开页面</Link>,
    },
  ], [])

  const redirectColumns = useMemo<Column<RedirectSpec>[]>(() => [
    {
      key: 'path',
      header: 'source path（源路径）',
      sortValue: (row) => row.path,
      render: (row) => <code className="mono"><strong>{row.path}</strong></code>,
    },
    {
      key: 'kind',
      header: 'kind',
      sortValue: (row) => row.kind ?? 'static',
      render: (row) => <Badge tone={redirectKindTone(row.kind)}>{row.kind ?? 'static'}</Badge>,
    },
    {
      key: 'target',
      header: '目标 to / 参数动态映射规则',
      render: (row) => (
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)' })}>
          {row.to ? <span className="mono">{row.to}</span> : <span className="secondary">{redirectTargetText(row)}</span>}
          {row.preserveQuery ? <span><Badge tone="info">preserveQuery：透传原查询参数</Badge></span> : null}
        </div>
      ),
    },
    {
      key: 'test',
      header: '跳转测试',
      render: (row) => (
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-1)' })}>
          <Link to={row.path} className="text-link">测试源路径跳转</Link>
          <span className="muted" style={{ fontSize: '11px' }}>触发真实重定向，可用浏览器后退返回</span>
        </div>
      ),
    },
  ], [])

  return (
    <div className="page-stack">
      <SpecSection title="路由映射总览与壳层纪律" subtitle="26 个业务页面 URL 与 23 个具名重定向逐条对齐生产 src/routes/index.tsx。">
        <Alert tone="success" title={`100% 映射：${PAGE_ROUTE_PATHS.length} 个页面路由 + ${REDIRECT_SPECS.length} 个具名重定向`}>
          生产 <code className="mono">src/routes/index.tsx</code> 共 53 个 <code className="mono">&lt;Route&gt;</code> 声明：主体为 26 个业务页面 URL（含 <code className="mono">/action</code> 的 index 子路由承载）、23 个具名重定向与 1 个通配 <code className="mono">*</code> 兜底，外加 2 个壳层布局包裹路由（SentinelLayout / PageLayout）。演示完整保留 26 + 23 映射，唯一显式差异是未知路径 <code className="mono">*</code> 展示友好设计的 404 页（<code className="mono">DEMO_WILDCARD_BEHAVIOR = {DEMO_WILDCARD_BEHAVIOR}</code>），而非生产中的静默跳回首页。
        </Alert>

        <div className="grid grid--4" style={{ marginTop: 'var(--space-4)' }}>
          {PRIMARY_MENUS.map((menu) => (
            <Card
              key={menu.layer}
              title={menu.label}
              subtitle={menu.sub}
              actions={<Badge tone="accent">{menu.to}</Badge>}
            >
              <div className="cluster cluster--tight">
                <Icon name={menu.icon} size={16} />
                <span className="secondary">一级入口（NAV4）</span>
                <Badge tone="neutral">{SUBNAV_DEFS[menu.layer].length} 个二级项</Badge>
              </div>
            </Card>
          ))}
        </div>
        <p className="muted" style={{ marginTop: 'var(--space-2)' }}>一级菜单仍为 <code className="mono">PRIMARY_MENUS</code> 的 4 项（资讯雷达 / 工作台 / 知识库 / 设置），二级可达入口由 <code className="mono">SUBNAV_DEFS</code> 承载，绝不新增第 5 个一级入口。设计系统标本页自身路径为 <code className="mono">/__design</code>。</p>
      </SpecSection>

      <Card
        title="26 个生产页面路由映射表"
        subtitle="点击路径或「打开页面」直接跳转对应演示页面；支持按路径、中文名、组件名或 API 前缀过滤。"
        actions={<Badge tone="accent">{filteredRoutes.length} / {allRouteRows.length}</Badge>}
      >
        <DataTable<RouteTableRow>
          columns={routeColumns}
          rows={filteredRoutes}
          rowKey="path"
          caption="26 个生产业务页面 URL 与 API 映射表"
          emptyTitle="没有匹配的路由"
          emptyDescription="尝试输入路径片段（如 knowledge）、组件名或 API 前缀（如 /api/v1）。"
          toolbar={
            <div className="split" style={{ width: '100%', flexWrap: 'wrap' }}>
              <SearchInput
                value={routeQuery}
                onChange={(event) => setRouteQuery(event.target.value)}
                onClear={() => setRouteQuery('')}
                placeholder="搜索路径、标题、组件名或 API…"
                ariaLabel="搜索 26 个页面路由"
                containerClassName="module-search"
              />
              <span className="mono muted">带参数路由（如 :caseId）点击后演示页内自行解析</span>
            </div>
          }
        />
      </Card>

      <Card title="23 个具名兼容重定向" subtitle="source path、kind 与目标一一对应；无静态 to 的动态参数重定向展示明确映射规则。">
        <DataTable<RedirectSpec>
          columns={redirectColumns}
          rows={REDIRECT_SPECS}
          rowKey="path"
          caption="23 个具名兼容重定向列表"
          defaultSortKey="path"
          defaultSortDirection="asc"
        />
      </Card>

      <SpecSection title="查询参数兼容说明" subtitle="不仅路径重定向保持兼容，业务深链常用的 query 参数也按生产解析规则落地。">
        <div className="grid grid--2">
          <Card title="/settings?cat= 旧分区映射" subtitle="LEGACY_CAT_MAP：新 key 直通，旧 key 映射，未知值回落 overview。">
            <KeyValueList
              columns={2}
              items={[
                { label: 'general', value: '→ profile', mono: true },
                { label: 'collection', value: '→ sources', mono: true },
                { label: 'network', value: '→ sources', mono: true },
                { label: 'models', value: '→ ai', mono: true },
                { label: 'ops', value: '→ notify', mono: true },
              ]}
            />
          </Card>
          <Card title="/knowledge/pipeline?step= 加工阶段" subtitle="旧 /knowledge/import 等四路径重定向到本页并透传 step。">
            <div className="stack">
              <div className="cluster">
                <Badge tone="accent">step=import（默认）</Badge>
                <Badge tone="neutral">step=process</Badge>
                <Badge tone="neutral">step=compile</Badge>
                <Badge tone="neutral">step=compound</Badge>
              </div>
              <p className="secondary">非法或缺失 <code className="mono">step</code> 参数统一回落 <code className="mono">import</code>，保证页面始终落在有效阶段。</p>
            </div>
          </Card>
          <Card title="/cases/:id?section= 案件分区深链" subtitle="URL 是详情页分区真相源（CaseDetailPage）。">
            <div className="stack">
              <div className="cluster cluster--tight">
                {['overview（默认）', 'evidence', 'knowledge', 'judgments', 'actions'].map((name) => <Badge key={name} tone="info">{name}</Badge>)}
              </div>
              <p className="secondary">非 <code className="mono">overview</code> 分区写入 <code className="mono">?section=</code>；非法值自动回落 <code className="mono">overview</code>。</p>
            </div>
          </Card>
          <Card title="/work?tab=brief|action 工作台切换" subtitle="工作台内部「简报 / 行动」双 Tab 与 URL 同步。">
            <KeyValueList
              columns={1}
              items={[
                { label: '?tab=brief（默认）', value: '一屏 AI 简报与六步审批流（缺失或非法值回落 brief）', mono: true },
                { label: '?tab=action', value: '今日行动视图；切换通过 setSearchParams 写回 URL', mono: true },
              ]}
            />
          </Card>
        </div>
      </SpecSection>

      <Card title="未来接真实后端：适配器替换说明" subtitle="页面只依赖 WorkbenchDataSource 接口，切换 Mock → HTTP 适配器无需改动页面 JSX。">
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
          <div className="cluster" style={{ gap: 'var(--space-3)' }}>
            {[
              { label: 'React 页面组件', sub: '本演示 26 个页面与业务标本', icon: 'columns' as IconName },
              { label: 'useDataSource()', sub: 'Context 注入统一接口', icon: 'link' as IconName },
              { label: 'MockWorkbenchDataSource / 未来 HttpWorkbenchDataSource', sub: '实现同一 WorkbenchDataSource 契约', icon: 'database' as IconName },
              { label: "apiFetch('/api/...')", sub: '生产 src/api 请求封装与鉴权出口', icon: 'server' as IconName },
            ].map((node, index) => (
              <div key={node.label} className="cluster" style={{ gap: 'var(--space-3)' }}>
                {index > 0 ? <Icon name="arrow-right" size={18} /> : null}
                <div className="surface-panel" style={{ padding: 'var(--space-3) var(--space-4)' }}>
                  <div className="cluster cluster--tight"><Icon name={node.icon} size={16} /><strong>{node.label}</strong></div>
                  <p className="muted" style={{ marginTop: 'var(--space-1)' }}>{node.sub}</p>
                </div>
              </div>
            ))}
          </div>

          <CodeBlock
            title="HttpWorkbenchDataSource 适配器示意（未在本页执行）"
            language="ts"
            code={`// 未来在应用根 Provider 注入即可，页面组件零改动：\n// <DataSourceContext.Provider value={new HttpWorkbenchDataSource()}>\nclass HttpWorkbenchDataSource implements WorkbenchDataSource {\n  readonly mode = 'mock' // 接后端时扩展为 'http' 判别联合\n  readonly connected = false\n  async listHotspots(query?: HotspotQuery): Promise<HotspotListEnvelope> {\n    const qs = new URLSearchParams({ limit: String(query?.limit ?? 20) })\n    return apiFetch<HotspotListEnvelope>(\`/api/hotspots?\${qs}\`)\n  }\n}`}
          />

          <div className="grid grid--2">
            <Alert tone="success" title="类型直接沿用生产定义">
              数据模型沿用生产 <code className="mono">src/types</code>（HotspotItem、KnowledgeItem）与 <code className="mono">src/api/v1.ts</code> / <code className="mono">src/domain/v1_0</code>（Case、Action、Run、Artifact）以及 <code className="mono">src/api/advice.ts</code>（allowed_actions、FlowStep）类型；字段保持 <code className="mono">snake_case</code>（<code className="mono">published_at</code>、<code className="mono">quality_score</code>、<code className="mono">summary_mode</code>），无需在页面层做驼峰转换。
            </Alert>
            <Alert tone="warning" title="守卫与错误信封同样透传">
              后端返回的 <code className="mono">allowed_actions</code> 原样驱动按钮禁用/显示；错误码、403 权限不足与 503 降级由统一错误信封进入 ErrorState / Alert，写操作 CSRF / 鉴权头集中在 <code className="mono">apiFetch</code> 内处理，不在各页面重复拼装。
            </Alert>
          </div>
        </div>
      </Card>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 8. 无障碍与键盘验收                                                         */
/* -------------------------------------------------------------------------- */

interface A11yScanResult {
  scannedAt: string
  scopeLabel: string
  unnamedButtons: string[]
  unlabeledFields: string[]
  duplicateIds: string[]
  imagesMissingAlt: string[]
}

function describeDomElement(el: Element): string {
  const tag = el.tagName.toLowerCase()
  const idPart = el.id ? ` [id=${el.id}]` : ''
  const clsRaw = (el.getAttribute('class') ?? '').trim().split(/\s+/).filter(Boolean).slice(0, 2).join('.')
  const clsPart = clsRaw ? `.${clsRaw}` : ''
  const text = (el.textContent ?? '').replace(/\s+/g, ' ').trim().slice(0, 24)
  return `${tag}${clsPart}${idPart}${text ? `「${text}…」` : ''}`
}

function runDomAccessibilityScan(): A11yScanResult {
  const main = document.getElementById('main-content')
  const root: HTMLElement = main ?? document.body

  const unnamedButtons: string[] = []
  root.querySelectorAll('button').forEach((el) => {
    const hasText = Boolean(el.textContent?.trim())
    const hasAria = Boolean(el.getAttribute('aria-label')?.trim()) || Boolean(el.getAttribute('aria-labelledby')?.trim())
    const hasTitle = Boolean(el.getAttribute('title')?.trim())
    if (!hasText && !hasAria && !hasTitle) unnamedButtons.push(describeDomElement(el))
  })

  const unlabeledFields: string[] = []
  root.querySelectorAll<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>('input, select, textarea').forEach((el) => {
    const type = el instanceof HTMLInputElement ? el.type.toLowerCase() : ''
    if (type === 'hidden') return
    if ((type === 'checkbox' || type === 'radio') && el.classList.contains('sr-only')) return
    const hasAssociatedLabel = Boolean(el.labels && el.labels.length > 0)
    const hasAria = Boolean(el.getAttribute('aria-label')?.trim()) || Boolean(el.getAttribute('aria-labelledby')?.trim())
    if (!hasAssociatedLabel && !hasAria) unlabeledFields.push(describeDomElement(el))
  })

  const idCounts = new Map<string, number>()
  root.querySelectorAll('[id]').forEach((el) => {
    const id = el.id
    idCounts.set(id, (idCounts.get(id) ?? 0) + 1)
  })
  const duplicateIds: string[] = []
  idCounts.forEach((count, id) => {
    if (count > 1) duplicateIds.push(`id="${id}"（在扫描范围内出现 ${count} 次）`)
  })

  const imagesMissingAlt: string[] = []
  root.querySelectorAll('img').forEach((el) => {
    if (!el.hasAttribute('alt')) imagesMissingAlt.push(describeDomElement(el))
  })

  return {
    scannedAt: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
    scopeLabel: main ? '#main-content（主内容区）' : 'document.body（未找到 #main-content，已回退整页）',
    unnamedButtons,
    unlabeledFields,
    duplicateIds,
    imagesMissingAlt,
  }
}

const WCAG_CHECKLIST_SPEC = [
  { title: '正文对比度 ≥ 4.5:1', badge: '文本 AA', detail: 'CONTRAST_CHECKS 11 项全部经 DOM 实测；弱提示文字也选用满足 4.5:1 的 --ink-muted，不用低灰度假装精致。' },
  { title: '控件边界对比度 ≥ 3:1', badge: '非文本 AA', detail: '输入框与选择器边界使用 --border-strong（对纸面 ≥3:1），不靠极浅灰线让用户找不到输入区域。' },
  { title: '触控目标 ≥ 44px（移动端）', badge: '移动端', detail: '按钮、图标按钮、分页与复选/单选外层 label 在窄屏触控端保持足够热区；下方开关可打开 44px 参考框检查。' },
  { title: '可见焦点环 :focus-visible', badge: '键盘可见', detail: '全局 :focus-visible 使用 2px var(--accent) outline + var(--shadow-focus) 外环，不用 outline: none 裸删焦点样式。' },
  { title: 'Skip-Link 跳到主内容', badge: '键盘捷径', detail: '壳层首个可聚焦元素为「跳到主要内容」链接，href="#main-content"，主内容 <main id="main-content"> 可接收程序焦点。' },
  { title: 'aria-label 与 label 关联', badge: '语义关联', detail: 'FieldShell 用 htmlFor 绑定 label，aria-describedby 关联 hint/error；IconButton 强制要求 label 属性生成 aria-label。' },
  { title: 'Reduced Motion 支持', badge: '前庭友好', detail: 'prefers-reduced-motion: reduce 下动画与过渡时长压缩至 0.01ms、关闭平滑滚动；业务读数不依赖动画呈现。' },
  { title: '文字 + 颜色双编码状态', badge: '色觉友好', detail: 'RiskBadge / StatusBadge / EvidenceLayerBadge 均带中文文字与圆点或图标，绝不只用红绿颜色区分严重度。' },
]

function AccessibilityTab() {
  const { toast } = useToast()
  const [scanResult, setScanResult] = useState<A11yScanResult | null>(null)

  useEffect(() => {
    setScanResult(runDomAccessibilityScan())
  }, [])
  const [showHitArea, setShowHitArea] = useState(false)
  const [focusDemoText, setFocusDemoText] = useState('')

  const totalIssues = scanResult
    ? scanResult.unnamedButtons.length + scanResult.unlabeledFields.length + scanResult.duplicateIds.length + scanResult.imagesMissingAlt.length
    : 0

  const triggerScan = () => {
    const next = runDomAccessibilityScan()
    setScanResult(next)
    const issues = next.unnamedButtons.length + next.unlabeledFields.length + next.duplicateIds.length + next.imagesMissingAlt.length
    toast({
      title: issues === 0 ? '实时 DOM 无障碍扫描：0 问题' : `实时扫描发现 ${issues} 处待改进项`,
      description: `扫描范围 ${next.scopeLabel}：无名称按钮 ${next.unnamedButtons.length}、未关联标签控件 ${next.unlabeledFields.length}、重复 id ${next.duplicateIds.length}、缺 alt 图片 ${next.imagesMissingAlt.length}。`,
      tone: issues === 0 ? 'success' : 'warning',
      durationMs: 6200,
    })
  }

  const hitBoxStyle: CSSProperties | undefined = showHitArea
    ? { outline: '1px dashed var(--accent)', outlineOffset: '4px', minHeight: '44px', minWidth: '44px', display: 'inline-flex', alignItems: 'center', borderRadius: 'var(--radius-xs)' }
    : undefined

  return (
    <div className="page-stack">
      <SpecSection title="WCAG 2.1 AA 设计自检清单" subtitle="八项硬性基线覆盖对比度、热区、焦点、地标跳转、表单关联、动效偏好与状态双编码。">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(270px, 1fr))', gap: 'var(--space-4)' }}>
          {WCAG_CHECKLIST_SPEC.map((item) => (
            <Card key={item.title} title={item.title} actions={<Badge tone="success" icon="check">{item.badge}</Badge>}>
              <p className="secondary">{item.detail}</p>
            </Card>
          ))}
        </div>
      </SpecSection>

      <Card
        title="实时 DOM 无障碍扫描"
        subtitle="真实遍历 document.getElementById('main-content')（找不到时回退 document.body），如实报告当前挂载 DOM 的问题元素。"
        actions={<Button variant="primary" leadingIcon="eye" onClick={triggerScan}>实时 DOM 无障碍扫描</Button>}
      >
        {scanResult ? (
          <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
            <div className="split" style={{ flexWrap: 'wrap' }}>
              <div className="cluster">
                {totalIssues === 0 ? <Badge tone="success" icon="check-circle">四类检查全部通过（0 问题）</Badge> : <Badge tone="warning" icon="alert">发现 {totalIssues} 处问题（如实展示）</Badge>}
                <span className="muted">扫描范围：<code className="mono">{scanResult.scopeLabel}</code></span>
              </div>
              <span className="mono muted">最近扫描：{scanResult.scannedAt}</span>
            </div>

            <div className="grid grid--4">
              <MetricCard label="无可访问名称的 button" value={scanResult.unnamedButtons.length} unit="个" icon="square-check" tone={scanResult.unnamedButtons.length === 0 ? 'accent' : 'critical'} note="textContent 为空且无 aria-label/title" />
              <MetricCard label="无 label 的表单控件" value={scanResult.unlabeledFields.length} unit="个" icon="list" tone={scanResult.unlabeledFields.length === 0 ? 'accent' : 'critical'} note="input / select / textarea（排除 hidden）" />
              <MetricCard label="重复 id 值" value={scanResult.duplicateIds.length} unit="个" icon="fingerprint" tone={scanResult.duplicateIds.length === 0 ? 'accent' : 'critical'} note="同一 id 属性出现超过 1 次" />
              <MetricCard label="缺少 alt 的 <img>" value={scanResult.imagesMissingAlt.length} unit="张" icon="grid" tone={scanResult.imagesMissingAlt.length === 0 ? 'accent' : 'critical'} note="演示图标均为内联 SVG（不受影响）" />
            </div>

            <div className="grid grid--2">
              <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-2)' })}>
                <strong>无名称按钮明细（{scanResult.unnamedButtons.length}）</strong>
                {scanResult.unnamedButtons.length > 0 ? scanResult.unnamedButtons.map((item, i) => <code key={i} className="mono muted">{item}</code>) : <span className="muted">无问题元素</span>}
              </div>
              <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-2)' })}>
                <strong>未关联 label 控件明细（{scanResult.unlabeledFields.length}）</strong>
                {scanResult.unlabeledFields.length > 0 ? scanResult.unlabeledFields.map((item, i) => <code key={i} className="mono muted">{item}</code>) : <span className="muted">无问题元素（均通过 el.labels 或 aria-label 关联）</span>}
              </div>
              <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-2)' })}>
                <strong>重复 id 明细（{scanResult.duplicateIds.length}）</strong>
                {scanResult.duplicateIds.length > 0 ? scanResult.duplicateIds.map((item) => <code key={item} className="mono muted">{item}</code>) : <span className="muted">无重复 id</span>}
              </div>
              <div className="surface-panel stack" style={cssVars({ '--stack-gap': 'var(--space-2)' })}>
                <strong>缺少 alt 的图片明细（{scanResult.imagesMissingAlt.length}）</strong>
                {scanResult.imagesMissingAlt.length > 0 ? scanResult.imagesMissingAlt.map((item, i) => <code key={i} className="mono muted">{item}</code>) : <span className="muted">无问题图片</span>}
              </div>
            </div>
          </div>
        ) : null}
      </Card>

      <Card
        title="键盘焦点与触控热区演示区"
        subtitle="按 Tab / Shift+Tab 依次遍历下列按钮、链接、图标按钮与输入框；观察焦点环不被裁切，且每个控件均可键盘激活。"
        actions={<Kbd>Tab</Kbd>}
      >
        <div className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
          <div className="surface-panel">
            <Switch
              checked={showHitArea}
              onCheckedChange={(next) => { setShowHitArea(next); toast({ title: next ? '已开启 44px 触控热区参考框' : '已关闭触控热区参考框', description: `容器 show-hit-area 类名已${next ? '添加' : '移除'}。`, tone: 'info' }) }}
              label="显示 44px 触控热区参考框（Toggle 开关）"
              description="切换演示容器 className 中的 show-hit-area，并为焦点目标叠加 44px 最小热区参考线。"
            />
          </div>

          <div className={`surface-panel stack ${showHitArea ? 'show-hit-area' : ''}`} style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
            <div className="cluster" style={{ flexWrap: 'wrap' }}>
              <span style={hitBoxStyle}><Button variant="primary" onClick={() => toast({ title: '键盘/鼠标激活主按钮', description: '支持 Enter 与 Space 触发（演示会话状态）。', tone: 'success' })}>主按钮（可键盘激活）</Button></span>
              <span style={hitBoxStyle}><Button variant="outline" onClick={() => setFocusDemoText('')} trailingIcon="refresh">重置右侧输入框</Button></span>
              <span style={hitBoxStyle}><Button variant="ghost">幽灵按钮</Button></span>
              <span style={hitBoxStyle}><IconButton icon="bookmark" label="键盘测试：收藏当前标本" variant="soft" onClick={() => toast({ title: '图标按钮已键盘激活', tone: 'info' })} /></span>
            </div>

            <Divider label="链接与表单键盘遍历" />

            <div className="cluster" style={{ flexWrap: 'wrap', gap: 'var(--space-5)' }}>
              <span style={hitBoxStyle}><Link to="/settings">内部路由链接：前往设置页</Link></span>
              <span style={hitBoxStyle}><Link to="/__design?tab=accessibility" className="text-link">保留当前 Tab 的自链接</Link></span>
              <span style={hitBoxStyle}><a href="#main-content">锚点链接：跳到主内容顶部</a></span>
            </div>

            <div className="grid grid--2" style={{ alignItems: 'end' }}>
              <div style={showHitArea ? { outline: '1px dashed var(--accent)', outlineOffset: '4px', minHeight: '44px', borderRadius: 'var(--radius-xs)' } : undefined}>
                <TextField label="键盘输入测试 TextField" value={focusDemoText} onChange={(event) => setFocusDemoText(event.target.value)} placeholder="Tab 聚焦后输入任意文字" hint={`当前字符数：${focusDemoText.length}（与 label 通过 htmlFor 关联）`} />
              </div>
              <div style={showHitArea ? { outline: '1px dashed var(--accent)', outlineOffset: '4px', minHeight: '44px', borderRadius: 'var(--radius-xs)' } : undefined}>
                <SelectField
                  label="键盘选择测试 SelectField"
                  defaultValue="keyboard"
                  options={[
                    { value: 'keyboard', label: 'Alt + ↓ 展开选项列表' },
                    { value: 'arrow', label: '方向键切换选项' },
                    { value: 'escape', label: 'Esc 关闭原生下拉' },
                  ]}
                />
              </div>
            </div>
          </div>

          <div className="cluster" style={{ gap: 'var(--space-4)' }}>
            <div style={{ width: 44, height: 44, borderRadius: 'var(--radius-xs)', background: 'var(--accent-soft)', border: '2px solid var(--accent)', display: 'grid', placeItems: 'center' }} className="mono" aria-label="44 乘 44 像素参考方块">
              44
            </div>
            <p className="secondary">左侧为 <strong className="mono">44×44px</strong> 实体参考方块；开启上方开关后，所有演示交互目标最小高度均不低于 <strong className="mono">44px</strong>，便于核对移动端 WCAG 2.5.5 目标尺寸建议。</p>
          </div>
        </div>
      </Card>
    </div>
  )
}

/* -------------------------------------------------------------------------- */
/* 页面入口                                                                    */
/* -------------------------------------------------------------------------- */

export function DesignSystemPage() {
  const { toast } = useToast()
  const [searchParams, setSearchParams] = useSearchParams()
  const rawTab = searchParams.get('tab')
  const activeTab: TabKey = isTabKey(rawTab) ? rawTab : 'overview'
  const [benchmarkAutoToken, setBenchmarkAutoToken] = useState(0)

  const handleTabChange = useCallback((next: TabKey) => {
    const params = new URLSearchParams(searchParams)
    params.set('tab', next)
    setSearchParams(params)
  }, [searchParams, setSearchParams])

  const handleCopyTokenJson = async () => {
    const payload = {
      name: 'SecNews工作台 Design Tokens 1.0',
      generatedAt: new Date().toISOString(),
      colors: COLOR_TOKENS,
      typography: TYPE_SCALE,
      spacing: SPACING_TOKENS,
      contrastChecks: CONTRAST_CHECKS,
      motion: MOTION_TOKENS,
    }
    const ok = await copyText(JSON.stringify(payload, null, 2))
    toast(ok ? {
      title: 'Token JSON 已复制到剪贴板',
      description: `含 ${COLOR_TOKENS.length} 个色彩、${TYPE_SCALE.length} 级字阶、${SPACING_TOKENS.length} 档间距与动效令牌。`,
      tone: 'success',
    } : {
      title: '无法写入剪贴板',
      description: '请在安全上下文（localhost / HTTPS）并授权剪贴板权限后重试，或到「设计 Token」页查看全部值。',
      tone: 'warning',
    })
  }

  const handleHeaderRunBenchmark = () => {
    const params = new URLSearchParams(searchParams)
    params.set('tab', 'motion')
    setSearchParams(params)
    setBenchmarkAutoToken((token) => token + 1)
    toast({
      title: '正在启动合成层基准测试',
      description: '已切换至「动效与性能」并播放 1.2s 真实帧率采样，完成后展示实测分位数。',
      tone: 'info',
    })
  }

  const openRoutesTab = useCallback(() => {
    const params = new URLSearchParams(searchParams)
    params.set('tab', 'routes')
    setSearchParams(params)
  }, [searchParams, setSearchParams])

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="设计系统 · SecNews 设计体系 1.0"
        title="一套为证据与判断而生的浅色设计体系"
        description="以「事实证据 / AI 推断 / 人工裁决」三层语义为核心：事实绑定可回溯的来源与哈希锚点，AI 推断公开置信度与降级原因，人工裁决受 allowed_actions 权限闸与审计留痕约束。全站固定浅色矿物画布与深杉绿主强调，为长时间安全研判提供克制、清晰、可验证的阅读体验。"
        meta={
          <>
            <Badge tone="accent" icon="palette">{COLOR_TOKENS.length} 色彩 Token</Badge>
            <Badge tone="info" icon="layers">三层证据语义</Badge>
            <Badge tone="neutral" icon="network">{PAGE_ROUTE_PATHS.length} 页面 + {REDIRECT_SPECS.length} 重定向</Badge>
          </>
        }
        actions={
          <>
            <Button variant="outline" leadingIcon="copy" onClick={() => void handleCopyTokenJson()}>复制 Token JSON</Button>
            <Button variant="primary" leadingIcon="zap" onClick={handleHeaderRunBenchmark}>运行交互基准测试</Button>
          </>
        }
      />

      <div style={{ background: 'var(--surface)', border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-md)', padding: '0 var(--space-3)', boxShadow: 'var(--shadow-xs)' }}>
        <Tabs<TabKey>
          value={activeTab}
          onChange={handleTabChange}
          items={TAB_ITEMS}
          ariaLabel="设计系统八大章节"
        />
      </div>

      <div role="tabpanel" aria-labelledby={`tab-${activeTab}`} className="stack" style={cssVars({ '--stack-gap': 'var(--space-4)' })}>
        {activeTab === 'overview' ? <OverviewTab onOpenRoutes={openRoutesTab} /> : null}
        {activeTab === 'tokens' ? <TokensTab /> : null}
        {activeTab === 'components' ? <ComponentsTab /> : null}
        {activeTab === 'patterns' ? <PatternsTab /> : null}
        {activeTab === 'states' ? <StatesTab /> : null}
        {activeTab === 'motion' ? <MotionTab autoStartToken={benchmarkAutoToken} /> : null}
        {activeTab === 'routes' ? <RoutesTab /> : null}
        {activeTab === 'accessibility' ? <AccessibilityTab /> : null}
      </div>
    </div>
  )
}
