import { useMemo, useState, type CSSProperties, type HTMLAttributes, type MouseEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Button, IconButton } from './Actions'
import { Icon, type IconName } from './Icon'
import type { Tone } from './Status'

export interface BreadcrumbItem {
  label: string
  to?: string
}

export function Breadcrumb({ items }: { items: BreadcrumbItem[] }) {
  return (
    <nav className="breadcrumb" aria-label="面包屑导航">
      <ol>
        {items.map((item, index) => (
          <li key={`${item.label}-${index}`}>
            {index > 0 ? <Icon name="chevron-right" size={12} /> : null}
            {item.to ? <Link to={item.to}>{item.label}</Link> : <span aria-current="page">{item.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  )
}

export function PageHeader({ eyebrow, title, description, actions, meta }: {
  eyebrow?: string
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
  meta?: ReactNode
  /** 保留调用契约兼容；演示单壳顶栏统一渲染面包屑，页内不再重复。 */
  breadcrumbs?: BreadcrumbItem[]
}) {
  return (
    <header className="page-header">
      <div className="page-header__row">
        <div className="page-header__copy">
          {eyebrow ? <p className="page-eyebrow">{eyebrow}</p> : null}
          <h1 className="page-title text-balance">{title}</h1>
          {description ? <div className="page-description text-pretty">{description}</div> : null}
          {meta ? <div className="page-header__meta cluster">{meta}</div> : null}
        </div>
        {actions ? <div className="page-header__actions cluster">{actions}</div> : null}
      </div>
    </header>
  )
}

export function SectionHeader({ title, subtitle, action, count, level = 2 }: {
  title: ReactNode
  subtitle?: ReactNode
  action?: ReactNode
  count?: number | string
  level?: 2 | 3
}) {
  const Heading = level === 2 ? 'h2' : 'h3'
  return (
    <div className="section-header">
      <div className="section-header__copy">
        <div className="cluster cluster--tight">
          <Heading className={`section-title section-title--${level}`}>{title}</Heading>
          {count !== undefined ? <span className="section-count mono">{count}</span> : null}
        </div>
        {subtitle ? <p className="section-subtitle">{subtitle}</p> : null}
      </div>
      {action ? <div className="section-header__action">{action}</div> : null}
    </div>
  )
}

export interface CardProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title?: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  footer?: ReactNode
  flush?: boolean
  interactive?: boolean
  selected?: boolean
  tone?: 'default' | 'accent' | 'critical' | 'warning'
  padding?: 'none' | 'sm' | 'md' | 'lg'
}

export function Card({ title, subtitle, actions, footer, flush = false, interactive = false, selected = false, tone = 'default', padding = 'md', className = '', children, ...rest }: CardProps) {
  const classes = [
    'card',
    `card--pad-${padding}`,
    `card--${tone}`,
    flush ? 'card--flush' : '',
    interactive ? 'card--interactive' : '',
    selected ? 'is-selected' : '',
    className,
  ].filter(Boolean).join(' ')
  return (
    <div className={classes} {...rest}>
      {title || subtitle || actions ? (
        <div className="card__head">
          <div className="card__head-copy">
            {title ? <h3 className="card__title">{title}</h3> : null}
            {subtitle ? <div className="card__subtitle">{subtitle}</div> : null}
          </div>
          {actions ? <div className="card__actions cluster cluster--tight">{actions}</div> : null}
        </div>
      ) : null}
      {children ? <div className={`card__body ${flush ? 'card__body--flush' : ''}`.trim()}>{children}</div> : null}
      {footer ? <div className="card__footer">{footer}</div> : null}
    </div>
  )
}

export function MetricCard({ label, value, unit, delta, trendTone = 'neutral', icon, spark, note, tone = 'neutral', onClick }: {
  label: string
  value: string | number
  unit?: string
  delta?: string
  trendTone?: 'good' | 'bad' | 'neutral'
  icon?: IconName
  spark?: number[]
  note?: string
  tone?: 'neutral' | 'accent' | 'warning' | 'critical'
  onClick?: () => void
}) {
  const points = useMemo(() => {
    if (!spark || spark.length < 2) return ''
    const min = Math.min(...spark)
    const max = Math.max(...spark)
    const span = max - min || 1
    return spark.map((v, i) => `${(i / (spark.length - 1)) * 100},${30 - ((v - min) / span) * 24}`).join(' ')
  }, [spark])
  const content = (
    <>
      <div className="metric-card__top">
        <span className="metric-card__label">{label}</span>
        {icon ? <span className={`metric-card__icon metric-card__icon--${tone}`}><Icon name={icon} size={17} /></span> : null}
      </div>
      <div className="metric-card__value-row">
        <strong className="metric-card__value mono">{value}</strong>
        {unit ? <span className="metric-card__unit">{unit}</span> : null}
        {spark && spark.length > 1 ? (
          <svg className={`sparkline sparkline--${trendTone}`} viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true">
            <polyline points={points} fill="none" vectorEffect="non-scaling-stroke" />
          </svg>
        ) : null}
      </div>
      {delta || note ? (
        <div className="metric-card__foot">
          {delta ? <span className={`metric-card__delta metric-card__delta--${trendTone}`}>{delta}</span> : null}
          {note ? <span className="metric-card__note">{note}</span> : null}
        </div>
      ) : null}
    </>
  )
  if (onClick) {
    return <button type="button" className={`metric-card metric-card--${tone} metric-card--button`} onClick={onClick}>{content}</button>
  }
  return <article className={`metric-card metric-card--${tone}`}>{content}</article>
}

export interface Column<T extends object> {
  key: string
  header: ReactNode
  render: (row: T) => ReactNode
  sortValue?: (row: T) => string | number
  align?: 'left' | 'center' | 'right'
  width?: string
  hideOnMobile?: boolean
}

export function DataTable<T extends object>({ columns, rows, rowKey, caption, onRowClick, selectedKeys, onSelectionChange, defaultSortKey, defaultSortDirection = 'desc', emptyTitle = '暂无匹配记录', emptyDescription = '调整筛选条件后再试。', toolbar }: {
  columns: Column<T>[]
  rows: T[]
  rowKey: keyof T | ((row: T) => string)
  caption: string
  onRowClick?: (row: T) => void
  selectedKeys?: string[]
  onSelectionChange?: (keys: string[]) => void
  defaultSortKey?: string
  defaultSortDirection?: 'asc' | 'desc'
  emptyTitle?: string
  emptyDescription?: string
  toolbar?: ReactNode
}) {
  const [sort, setSort] = useState<{ key?: string; direction: 'asc' | 'desc' }>({ key: defaultSortKey, direction: defaultSortDirection })
  const getKey = (row: T) => typeof rowKey === 'function' ? rowKey(row) : String(row[rowKey])
  const sortedRows = useMemo(() => {
    const col = columns.find((c) => c.key === sort.key)
    if (!col?.sortValue) return rows
    const direction = sort.direction === 'asc' ? 1 : -1
    return [...rows].sort((a, b) => {
      const va = col.sortValue!(a)
      const vb = col.sortValue!(b)
      if (typeof va === 'number' && typeof vb === 'number') return (va - vb) * direction
      return String(va).localeCompare(String(vb), 'zh-CN') * direction
    })
  }, [columns, rows, sort])
  const keys = sortedRows.map(getKey)
  const allSelected = Boolean(onSelectionChange && keys.length > 0 && keys.every((k) => selectedKeys?.includes(k)))
  const toggleSort = (key: string) => {
    setSort((prev) => prev.key === key ? { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' } : { key, direction: 'asc' })
  }
  const handleRowClick = (row: T, event: MouseEvent) => {
    if (!onRowClick) return
    const target = event.target as HTMLElement
    if (target.closest('button, a, input, select, [role="button"]')) return
    onRowClick(row)
  }
  return (
    <div className="data-table-wrap">
      {toolbar ? <div className="data-table-toolbar">{toolbar}</div> : null}
      <div className="data-table-scroll">
        <table className="data-table">
          <caption className="sr-only">{caption}</caption>
          <colgroup>
            {onSelectionChange ? <col style={{ width: '44px' }} /> : null}
            {columns.map((c) => <col key={c.key} style={c.width ? { width: c.width } : undefined} />)}
          </colgroup>
          <thead>
            <tr>
              {onSelectionChange ? (
                <th scope="col" className="data-table__check">
                  <input type="checkbox" aria-label="全选当前页" checked={allSelected} onChange={(e) => onSelectionChange(e.target.checked ? keys : [])} />
                </th>
              ) : null}
              {columns.map((c) => (
                <th key={c.key} scope="col" className={`text-${c.align ?? 'left'} ${c.hideOnMobile ? 'hide-mobile' : ''}`.trim()} aria-sort={sort.key === c.key ? (sort.direction === 'asc' ? 'ascending' : 'descending') : undefined}>
                  {c.sortValue ? (
                    <button type="button" className="th-sort" onClick={() => toggleSort(c.key)}>
                      <span>{c.header}</span>
                      <Icon name={sort.key === c.key ? (sort.direction === 'asc' ? 'chevron-down' : 'chevron-down') : 'chevron-down'} size={12} className={sort.key === c.key && sort.direction === 'desc' ? 'rotate-180' : ''} />
                    </button>
                  ) : c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sortedRows.length === 0 ? (
              <tr><td colSpan={columns.length + (onSelectionChange ? 1 : 0)}>
                <div className="table-empty"><Icon name="search" size={22} /><strong>{emptyTitle}</strong><span>{emptyDescription}</span></div>
              </td></tr>
            ) : sortedRows.map((row) => {
              const key = getKey(row)
              const selected = selectedKeys?.includes(key) ?? false
              return (
                <tr key={key} className={`${onRowClick ? 'is-clickable' : ''} ${selected ? 'is-selected' : ''}`.trim()} onClick={(event) => handleRowClick(row, event)} tabIndex={onRowClick ? 0 : undefined} onKeyDown={(event) => { if (onRowClick && (event.key === 'Enter' || event.key === ' ') && event.target === event.currentTarget) { event.preventDefault(); onRowClick(row) } }}>
                  {onSelectionChange ? (
                    <td className="data-table__check" onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" aria-label={`选择第 ${key} 行`} checked={selected} onChange={(e) => onSelectionChange(e.target.checked ? [...(selectedKeys ?? []), key] : (selectedKeys ?? []).filter((k) => k !== key))} />
                    </td>
                  ) : null}
                  {columns.map((c) => <td key={c.key} data-label={typeof c.header === 'string' ? c.header : c.key} className={`text-${c.align ?? 'left'} ${c.hideOnMobile ? 'hide-mobile' : ''}`.trim()}>{c.render(row)}</td>)}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="table-cards" aria-label={caption}>
        {sortedRows.length === 0 ? (
          <div className="table-empty"><Icon name="search" size={22} /><strong>{emptyTitle}</strong><span>{emptyDescription}</span></div>
        ) : sortedRows.map((row) => {
          const key = getKey(row)
          return (
            <article key={key} className={`table-card ${onRowClick ? 'is-clickable' : ''}`} onClick={(event) => handleRowClick(row, event)}>
              {columns.filter((c) => !c.hideOnMobile).map((c, index) => (
                <div key={c.key} className={index === 0 ? 'table-card__primary' : 'table-card__field'}>
                  {index > 0 ? <span className="table-card__label">{c.header}</span> : null}
                  <div>{c.render(row)}</div>
                </div>
              ))}
            </article>
          )
        })}
      </div>
    </div>
  )
}

export function Pagination({ page, pageSize, total, onPageChange }: {
  page: number
  pageSize: number
  total: number
  onPageChange: (page: number) => void
}) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize))
  const current = Math.min(Math.max(1, page), pageCount)
  const pages: Array<number | 'ellipsis'> = []
  for (let i = 1; i <= pageCount; i += 1) {
    if (i === 1 || i === pageCount || Math.abs(i - current) <= 1) pages.push(i)
    else if (pages[pages.length - 1] !== 'ellipsis') pages.push('ellipsis')
  }
  return (
    <nav className="pagination" aria-label="分页导航">
      <span className="pagination__total">共 <strong className="mono">{total}</strong> 条</span>
      <div className="pagination__controls">
        <IconButton icon="chevron-left" label="上一页" size="sm" disabled={current <= 1} onClick={() => onPageChange(current - 1)} />
        {pages.map((p, i) => p === 'ellipsis' ? <span key={`e-${i}`} className="pagination__ellipsis" aria-hidden="true">…</span> : (
          <button key={p} type="button" className={`pagination__page ${p === current ? 'is-current' : ''}`} aria-current={p === current ? 'page' : undefined} onClick={() => onPageChange(p)}>{p}</button>
        ))}
        <IconButton icon="chevron-right" label="下一页" size="sm" disabled={current >= pageCount} onClick={() => onPageChange(current + 1)} />
      </div>
    </nav>
  )
}

export function Timeline({ items }: {
  items: Array<{ id: string; title: ReactNode; time?: string; description?: ReactNode; tone?: Tone; meta?: ReactNode }>
}) {
  return (
    <ol className="timeline">
      {items.map((item) => (
        <li key={item.id} className={`timeline__item timeline__item--${item.tone ?? 'neutral'}`}>
          <span className="timeline__node" aria-hidden="true" />
          <div className="timeline__content">
            <div className="timeline__head"><strong>{item.title}</strong>{item.time ? <time className="mono muted">{item.time}</time> : null}</div>
            {item.description ? <div className="timeline__desc">{item.description}</div> : null}
            {item.meta ? <div className="timeline__meta cluster cluster--tight">{item.meta}</div> : null}
          </div>
        </li>
      ))}
    </ol>
  )
}

export function Disclosure({ title, badge, defaultOpen = false, children }: {
  title: ReactNode
  badge?: ReactNode
  defaultOpen?: boolean
  children: ReactNode
}) {
  const [openState, setOpenState] = useState(defaultOpen)
  return (
    <details className="disclosure" open={openState} onToggle={(event) => setOpenState(event.currentTarget.open)}>
      <summary className="disclosure__summary">
        <span className="disclosure__title">{title}</span>
        <span className="cluster cluster--tight">{badge}<Icon name="chevron-down" size={15} className="disclosure__chevron" /></span>
      </summary>
      <div className="disclosure__body">{children}</div>
    </details>
  )
}

export function CodeBlock({ code, language = 'json', title, onCopyResult }: {
  code: string
  language?: string
  title?: string
  onCopyResult?: (ok: boolean) => void
}) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      onCopyResult?.(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopied(false)
      onCopyResult?.(false)
    }
  }
  return (
    <div className="code-block">
      <div className="code-block__head">
        <span className="mono">{title ?? language}</span>
        <Button size="sm" variant="ghost" leadingIcon={copied ? 'check' : 'copy'} onClick={copy}>{copied ? '已复制' : '复制'}</Button>
      </div>
      <pre tabIndex={0}><code>{code}</code></pre>
    </div>
  )
}

export function KeyValueList({ items, columns = 2 }: {
  items: Array<{ label: string; value: ReactNode; mono?: boolean; hint?: string }>
  columns?: 1 | 2 | 3
}) {
  return (
    <dl className={`kv-list kv-list--${columns}`}>
      {items.map((item) => (
        <div key={item.label} className="kv-list__item">
          <dt>{item.label}</dt>
          <dd className={item.mono ? 'mono' : ''}>{item.value}</dd>
          {item.hint ? <span className="kv-list__hint">{item.hint}</span> : null}
        </div>
      ))}
    </dl>
  )
}

export function Steps({ items, current }: { items: Array<{ key: string; label: string; status?: 'done' | 'current' | 'failed' | 'pending'; detail?: string }>; current?: number }) {
  return (
    <ol className="steps" aria-label="流程进度">
      {items.map((item, index) => {
        const state = item.status ?? (current !== undefined ? (index < current ? 'done' : index === current ? 'current' : 'pending') : 'pending')
        return (
          <li key={item.key} className={`steps__item steps__item--${state}`} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="steps__index mono">{state === 'done' ? <Icon name="check" size={13} /> : index + 1}</span>
            <div className="steps__copy"><strong>{item.label}</strong>{item.detail ? <span>{item.detail}</span> : null}</div>
          </li>
        )
      })}
    </ol>
  )
}

export function Toolbar({ children, end }: { children: ReactNode; end?: ReactNode }) {
  return <div className="filter-toolbar"><div className="filter-toolbar__main cluster">{children}</div>{end ? <div className="filter-toolbar__end cluster">{end}</div> : null}</div>
}

export function InlineStat({ label, value, tone }: { label: string; value: ReactNode; tone?: Tone }) {
  return <div className={`inline-stat ${tone ? `inline-stat--${tone}` : ''}`}><span>{label}</span><strong className="mono">{value}</strong></div>
}

export function useSortIndicatorStyle(rotation: number): CSSProperties {
  return { transform: `rotate(${rotation}deg)` }
}
