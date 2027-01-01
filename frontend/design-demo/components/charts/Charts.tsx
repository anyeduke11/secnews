import { useId, useMemo, useRef, useState, type CSSProperties, type PointerEvent as ReactPointerEvent } from 'react'
import { Badge, Progress } from '../ui/Status'
import { IconButton } from '../ui/Actions'
import { Icon } from '../ui/Icon'
import { EmptyState } from '../ui/Feedback'

export interface TrendPoint {
  label: string
  volume: number
  verified: number
  actions?: number
}

/** 轻量 SVG 趋势图：交叉核验线与收录线分色，点击/聚焦数据点同步更新读数。 */
export function SignalTrendChart({ data, height = 240, onPointSelect }: {
  data: TrendPoint[]
  height?: number
  onPointSelect?: (point: TrendPoint) => void
}) {
  const gid = useId().replace(/:/g, '')
  const [active, setActive] = useState(Math.max(0, data.length - 1))
  const [showVerified, setShowVerified] = useState(true)
  if (data.length === 0) return <EmptyState compact icon="activity" title="暂无趋势样本" description="当前时间窗内没有可绘制的数据点。" />
  const safeIndex = Math.min(active, data.length - 1)
  const current = data[safeIndex]
  const width = 760
  const pad = { top: 18, right: 18, bottom: 34, left: 42 }
  const innerW = width - pad.left - pad.right
  const innerH = height - pad.top - pad.bottom
  const maxValue = Math.max(10, ...data.map((d) => d.volume)) * 1.1
  const x = (i: number) => pad.left + (data.length === 1 ? innerW / 2 : (i / (data.length - 1)) * innerW)
  const y = (v: number) => pad.top + innerH - (v / maxValue) * innerH
  const linePath = (key: 'volume' | 'verified') => data.map((d, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(d[key]).toFixed(1)}`).join(' ')
  const areaPath = `${linePath('volume')} L${x(data.length - 1).toFixed(1)},${(pad.top + innerH).toFixed(1)} L${x(0).toFixed(1)},${(pad.top + innerH).toFixed(1)} Z`
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => Math.round(maxValue * ratio))
  return (
    <div className="trend-chart">
      <div className="trend-chart__top">
        <div className="trend-chart__readout" aria-live="polite">
          <strong className="mono">{current.label}</strong>
          <span>收录 <b className="mono">{current.volume}</b></span>
          <span>已核验 <b className="mono accent-text">{current.verified}</b></span>
          {current.actions !== undefined ? <span>转行动 <b className="mono info-text">{current.actions}</b></span> : null}
        </div>
        <div className="chart-legend" aria-label="图例开关">
          <span className="chart-legend__item"><i className="legend-swatch legend-swatch--accent" />全部收录</span>
          <button type="button" className={`chart-legend__item chart-legend__toggle ${showVerified ? '' : 'is-off'}`} aria-pressed={showVerified} onClick={() => setShowVerified((v) => !v)}>
            <i className="legend-swatch legend-swatch--info" />已核验
          </button>
        </div>
      </div>
      <div className="chart-svg-scroll">
        <svg viewBox={`0 0 ${width} ${height}`} className="trend-chart__svg" role="group" aria-label={`收录趋势图，共 ${data.length} 个时间点，最新 ${current.label} 收录 ${current.volume} 条`}>
          <defs>
            <linearGradient id={`area-${gid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.22" />
              <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.01" />
            </linearGradient>
          </defs>
          {ticks.map((tick) => (
            <g key={tick}>
              <line x1={pad.left} x2={width - pad.right} y1={y(tick)} y2={y(tick)} className="chart-grid-line" />
              <text x={pad.left - 8} y={y(tick) + 4} textAnchor="end" className="chart-axis-label">{tick}</text>
            </g>
          ))}
          <path d={areaPath} fill={`url(#area-${gid})`} />
          <path d={linePath('volume')} className="chart-series-line chart-series-line--accent" fill="none" />
          {showVerified ? <path d={linePath('verified')} className="chart-series-line chart-series-line--info" fill="none" /> : null}
          <line x1={x(safeIndex)} x2={x(safeIndex)} y1={pad.top} y2={pad.top + innerH} className="chart-crosshair" />
          {data.map((d, i) => (
            <g
              key={`${d.label}-${i}`}
              role="button"
              tabIndex={0}
              aria-label={`${d.label}：收录 ${d.volume}，已核验 ${d.verified}`}
              className="chart-point-hit"
              onClick={() => { setActive(i); onPointSelect?.(d) }}
              onFocus={() => setActive(i)}
              onMouseEnter={() => setActive(i)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setActive(i); onPointSelect?.(d) } }}
            >
              <rect x={x(i) - innerW / Math.max(1, data.length) / 2} y={pad.top} width={Math.max(18, innerW / Math.max(1, data.length))} height={innerH} fill="transparent" />
              <circle cx={x(i)} cy={y(d.volume)} r={i === safeIndex ? 5 : 2.5} className={`chart-dot ${i === safeIndex ? 'chart-dot--active' : ''}`} />
            </g>
          ))}
          {data.map((d, i) => i % Math.max(1, Math.ceil(data.length / 8)) === 0 || i === data.length - 1 ? (
            <text key={`${d.label}-label`} x={x(i)} y={height - 10} textAnchor="middle" className="chart-axis-label">{d.label.slice(5)}</text>
          ) : null)}
        </svg>
      </div>
    </div>
  )
}

export function ThreatDonut({ segments, centerLabel, totalLabel }: {
  segments: Array<{ label: string; value: number; tone: 'accent' | 'critical' | 'high' | 'warning' | 'info' | 'neutral' }>
  centerLabel: string
  totalLabel?: string
}) {
  const total = segments.reduce((sum, s) => sum + s.value, 0) || 1
  const [activeLabel, setActiveLabel] = useState<string | null>(null)
  const radius = 56
  const circumference = 2 * Math.PI * radius
  let offset = 0
  const activeSegment = segments.find((s) => s.label === activeLabel)
  return (
    <div className="donut-block">
      <div className="donut-block__chart">
        <svg viewBox="0 0 152 152" role="img" aria-label={`${centerLabel}：${segments.map((s) => `${s.label} ${s.value}`).join('，')}`}>
          <circle cx="76" cy="76" r={radius} className="donut-track" />
          {segments.map((segment) => {
            const fraction = segment.value / total
            const dash = fraction * circumference
            const currentOffset = offset
            offset -= dash
            return (
              <circle
                key={segment.label}
                cx="76"
                cy="76"
                r={radius}
                className={`donut-segment donut-segment--${segment.tone}`}
                strokeDasharray={`${Math.max(0, dash - 3)} ${circumference}`}
                strokeDashoffset={currentOffset}
                onMouseEnter={() => setActiveLabel(segment.label)}
                onMouseLeave={() => setActiveLabel(null)}
              />
            )
          })}
          <text x="76" y="71" textAnchor="middle" className="donut-value">{activeSegment ? activeSegment.value : (totalLabel ?? total)}</text>
          <text x="76" y="90" textAnchor="middle" className="donut-caption">{activeSegment ? activeSegment.label : centerLabel}</text>
        </svg>
      </div>
      <ul className="donut-legend">
        {segments.map((s) => (
          <li key={s.label}>
            <span className="donut-legend__label"><i className={`legend-swatch legend-swatch--${s.tone}`} />{s.label}</span>
            <span className="donut-legend__value mono"><strong>{s.value}</strong><small>{(s.value / total * 100).toFixed(1)}%</small></span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function TechniqueHeatmap({ rows, columns }: {
  rows: string[]
  columns: Array<{ label: string; cells: number[] }>
}) {
  const [selected, setSelected] = useState<{ row: number; col: number } | null>(null)
  const max = Math.max(1, ...columns.flatMap((c) => c.cells))
  const current = selected ? columns[selected.col]?.cells[selected.row] : undefined
  return (
    <div className="heatmap">
      <div className="heatmap__scroll">
        <div className="heatmap__grid" style={{ '--heat-cols': columns.length } as CSSProperties} role="grid" aria-label="MITRE ATT&CK 战术热度矩阵">
          <div className="heatmap__corner" role="columnheader">时间窗</div>
          {columns.map((c) => <div key={c.label} className="heatmap__col-label" role="columnheader" title={c.label}>{c.label}</div>)}
          {rows.map((rowLabel, rowIndex) => (
            <div key={rowLabel} className="heatmap__row" role="row">
              <span className="heatmap__row-label">{rowLabel}</span>
              {columns.map((column, colIndex) => {
                const value = column.cells[rowIndex] ?? 0
                const level = value === 0 ? 0 : Math.min(4, Math.ceil((value / max) * 4))
                const isSelected = selected?.row === rowIndex && selected?.col === colIndex
                return (
                  <button
                    key={column.label}
                    type="button"
                    className={`heat-cell heat-cell--${level} ${isSelected ? 'is-selected' : ''}`}
                    aria-label={`${rowLabel} ${column.label}：${value} 次映射`}
                    aria-pressed={isSelected}
                    onClick={() => setSelected({ row: rowIndex, col: colIndex })}
                    onMouseEnter={() => setSelected({ row: rowIndex, col: colIndex })}
                  >
                    {value || '·'}
                  </button>
                )
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="heatmap__foot">
        <span>{current !== undefined && selected ? `${rows[selected.row]} · ${columns[selected.col].label}：${current} 次映射` : '点击或悬停色块查看精确映射次数'}</span>
        <span className="heatmap__scale">低 <i className="heat-cell--0" /><i className="heat-cell--1" /><i className="heat-cell--2" /><i className="heat-cell--3" /><i className="heat-cell--4" /> 高</span>
      </div>
    </div>
  )
}

export interface GraphNode {
  id: string
  label: string
  type: string
  entity_type?: string
  size?: number
  updated_at?: string
  x?: number
  y?: number
}

export interface GraphEdge {
  source: string
  target: string
  label?: string
  weight?: number
}

const NODE_TYPE_META: Record<string, { label: string; tone: string }> = {
  vulnerability: { label: '漏洞', tone: 'critical' },
  cve: { label: '漏洞', tone: 'critical' },
  technique: { label: '技战术', tone: 'warning' },
  product: { label: '产品', tone: 'info' },
  vendor: { label: '厂商', tone: 'info' },
  concept: { label: '概念', tone: 'accent' },
  knowledge: { label: '知识', tone: 'accent' },
  case: { label: '案件', tone: 'high' },
}

function nodeMeta(type: string) {
  return NODE_TYPE_META[type] ?? { label: type || '实体', tone: 'accent' }
}

/** 与后端 /api/knowledge/graph、/api/security/graph 的 nodes/edges 形状兼容。 */
export function EntityGraph({ nodes, edges, selectedId: controlledSelected, onSelectNode, compact = false }: {
  nodes: GraphNode[]
  edges: GraphEdge[]
  selectedId?: string | null
  onSelectNode?: (node: GraphNode) => void
  compact?: boolean
}) {
  const [internalSelected, setInternalSelected] = useState<string | null>(nodes[0]?.id ?? null)
  const [view, setView] = useState<'graph' | 'list'>('graph')
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const dragRef = useRef<{ startX: number; startY: number; baseX: number; baseY: number } | null>(null)
  const onCanvasDown = (e: ReactPointerEvent<SVGSVGElement>) => {
    if (!(e.target as Element).classList.contains('graph-bg')) return
    dragRef.current = { startX: e.clientX, startY: e.clientY, baseX: pan.x, baseY: pan.y }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const onCanvasMove = (e: ReactPointerEvent<SVGSVGElement>) => {
    const drag = dragRef.current
    if (!drag) return
    setPan({ x: drag.baseX + (e.clientX - drag.startX), y: drag.baseY + (e.clientY - drag.startY) })
  }
  const onCanvasUp = () => { dragRef.current = null }
  const selectedId = controlledSelected !== undefined ? controlledSelected : internalSelected
  const positions = useMemo(() => {
    const map = new Map<string, { x: number; y: number }>()
    nodes.forEach((node, index) => {
      if (node.x !== undefined && node.y !== undefined) {
        map.set(node.id, { x: node.x, y: node.y })
      } else {
        const angle = (index * 137.508 * Math.PI) / 180
        const radius = index === 0 ? 0 : 70 + (index % 4) * 42
        map.set(node.id, { x: 380 + Math.cos(angle) * radius * 1.45, y: 210 + Math.sin(angle) * radius * 0.85 })
      }
    })
    return map
  }, [nodes])
  const selected = nodes.find((n) => n.id === selectedId) ?? nodes[0]
  const relatedIds = useMemo(() => {
    const ids = new Set<string>()
    if (!selected) return ids
    edges.forEach((edge) => {
      if (edge.source === selected.id) ids.add(edge.target)
      if (edge.target === selected.id) ids.add(edge.source)
    })
    return ids
  }, [edges, selected])
  const choose = (node: GraphNode) => {
    setInternalSelected(node.id)
    onSelectNode?.(node)
  }
  if (nodes.length === 0) return <EmptyState compact icon="network" title="图谱暂无节点" description="调整实体类型筛选或导入更多来源。" />
  return (
    <div className={`entity-graph ${compact ? 'entity-graph--compact' : ''}`}>
      <div className="entity-graph__toolbar">
        <div className="graph-legend">
          {Array.from(new Set(nodes.map((n) => n.type))).slice(0, 5).map((type) => (
            <span key={type} className={`graph-legend__item graph-legend__item--${nodeMeta(type).tone}`}><i />{nodeMeta(type).label}</span>
          ))}
        </div>
        <div className="cluster cluster--tight">
          <div className="segmented segmented--sm" role="group" aria-label="图谱视图">
            <button type="button" className={`segmented__item ${view === 'graph' ? 'is-active' : ''}`} aria-pressed={view === 'graph'} onClick={() => setView('graph')}>画布</button>
            <button type="button" className={`segmented__item ${view === 'list' ? 'is-active' : ''}`} aria-pressed={view === 'list'} onClick={() => setView('list')}>文字索引</button>
          </div>
          {view === 'graph' ? (
            <>
              <IconButton icon="minus" label="缩小图谱" size="sm" onClick={() => setZoom((z) => Math.max(0.7, Number((z - 0.15).toFixed(2))))} />
              <IconButton icon="plus" label="放大图谱" size="sm" onClick={() => setZoom((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))} />
              <IconButton icon="refresh" label="重置缩放" size="sm" onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }} />
            </>
          ) : null}
        </div>
      </div>
      <div className="entity-graph__body">
        <div className="entity-graph__stage">
          {view === 'graph' ? (
            <svg viewBox="0 0 760 420" role="group" aria-label={`实体关系图，共 ${nodes.length} 个节点、${edges.length} 条关系`} onPointerDown={onCanvasDown} onPointerMove={onCanvasMove} onPointerUp={onCanvasUp} onPointerCancel={onCanvasUp}>
              <rect x="0" y="0" width="760" height="420" className="graph-bg" />
              <g style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`, transformOrigin: '380px 210px' }} className="graph-zoom-layer">
                {edges.map((edge, index) => {
                  const a = positions.get(edge.source)
                  const b = positions.get(edge.target)
                  if (!a || !b) return null
                  const connected = selected && (edge.source === selected.id || edge.target === selected.id)
                  return <line key={`${edge.source}-${edge.target}-${index}`} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={`graph-edge ${connected ? 'is-connected' : ''}`} strokeWidth={Math.min(3.5, 1 + (edge.weight ?? 1) * 0.25)} />
                })}
                {nodes.map((node) => {
                  const pos = positions.get(node.id)!
                  const isSelected = selected?.id === node.id
                  const isRelated = relatedIds.has(node.id)
                  const r = node.size ?? (isSelected ? 17 : 11)
                  return (
                    <g
                      key={node.id}
                      role="button"
                      tabIndex={0}
                      aria-label={`${node.label}（${nodeMeta(node.type).label}）`}
                      aria-pressed={isSelected}
                      className={`graph-node graph-node--${nodeMeta(node.type).tone} ${isSelected ? 'is-selected' : ''} ${isRelated ? 'is-related' : ''}`}
                      transform={`translate(${pos.x}, ${pos.y})`}
                      onClick={() => choose(node)}
                      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(node) } }}
                    >
                      <circle r={r + 5} className="graph-node__halo" />
                      <circle r={r} className="graph-node__circle" />
                      <text y={r + 16} textAnchor="middle" className="graph-node__label">{node.label.length > 14 ? `${node.label.slice(0, 13)}…` : node.label}</text>
                    </g>
                  )
                })}
              </g>
            </svg>
          ) : (
            <div className="graph-index-list" role="list" aria-label="实体文字索引">
              {nodes.map((node) => (
                <button key={node.id} type="button" role="listitem" className={`graph-index-item ${selected?.id === node.id ? 'is-selected' : ''}`} onClick={() => choose(node)}>
                  <Badge tone={node.type === 'cve' || node.type === 'vulnerability' ? 'critical' : 'accent'}>{nodeMeta(node.type).label}</Badge>
                  <span>{node.label}</span>
                  <Icon name="chevron-right" size={14} />
                </button>
              ))}
            </div>
          )}
        </div>
        {selected ? (
          <aside className="entity-graph__detail" aria-label="选中节点详情">
            <span className="eyebrow-sm">{nodeMeta(selected.type).label}实体</span>
            <h4>{selected.label}</h4>
            <p className="muted">共连接 {relatedIds.size} 个相邻实体，边权表示共现或证据强度。</p>
            <div className="stack stack--sm">
              <span className="detail-label">关联实体</span>
              <div className="cluster cluster--tight">
                {nodes.filter((n) => relatedIds.has(n.id)).slice(0, 8).map((n) => <Badge key={n.id} tone="neutral">{n.label}</Badge>)}
              </div>
            </div>
            <Progress value={Math.min(100, relatedIds.size * 14 + 24)} label="关系密度" tone="accent" />
            {selected.updated_at ? <p className="mono muted detail-time">更新于 {selected.updated_at}</p> : null}
          </aside>
        ) : null}
      </div>
    </div>
  )
}

export function RadialScore({ value, label, tone = 'accent' }: { value: number; label: string; tone?: 'accent' | 'warning' | 'critical' }) {
  const r = 42
  const c = 2 * Math.PI * r
  return (
    <div className={`radial-score radial-score--${tone}`}>
      <svg viewBox="0 0 104 104" role="img" aria-label={`${label}：${value}%`}>
        <circle cx="52" cy="52" r={r} className="radial-score__track" />
        <circle cx="52" cy="52" r={r} className="radial-score__value" strokeDasharray={`${(Math.min(100, Math.max(0, value)) / 100) * c} ${c}`} />
      </svg>
      <div className="radial-score__copy"><strong className="mono">{value}%</strong><span>{label}</span></div>
    </div>
  )
}
