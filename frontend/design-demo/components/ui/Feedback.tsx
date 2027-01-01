import type { CSSProperties, ReactNode } from 'react'
import { Button } from './Actions'
import { Icon, type IconName } from './Icon'
import type { Tone } from './Status'

export function Alert({ tone = 'info', title, children, action, onClose }: {
  tone?: Tone
  title: string
  children?: ReactNode
  action?: ReactNode
  onClose?: () => void
}) {
  const icon: IconName = tone === 'critical' || tone === 'high' ? 'alert' : tone === 'warning' ? 'alert' : tone === 'success' || tone === 'accent' ? 'check-circle' : 'info'
  return (
    <div className={`alert alert--${tone}`} role={tone === 'critical' ? 'alert' : 'status'}>
      <span className="alert__icon"><Icon name={icon} size={18} /></span>
      <div className="alert__body">
        <strong className="alert__title">{title}</strong>
        {children ? <div className="alert__content">{children}</div> : null}
        {action ? <div className="alert__action">{action}</div> : null}
      </div>
      {onClose ? <button type="button" className="alert__close" onClick={onClose} aria-label="关闭提示"><Icon name="x" size={15} /></button> : null}
    </div>
  )
}

export function Skeleton({ variant = 'text', lines = 1, className = '' }: {
  variant?: 'text' | 'title' | 'circle' | 'block'
  lines?: number
  className?: string
}) {
  return (
    <div className={`skeleton-group ${className}`.trim()} aria-hidden="true">
      {Array.from({ length: lines }, (_, i) => (
        <span
          key={i}
          className={`skeleton skeleton--${variant}`}
          style={{ '--skeleton-width': variant === 'text' && i === lines - 1 && lines > 1 ? '68%' : '100%' } as CSSProperties}
        />
      ))}
    </div>
  )
}

export function PageSkeleton({ layout = 'cards' }: { layout?: 'cards' | 'table' | 'detail' }) {
  return (
    <div className="page-skeleton" role="status" aria-live="polite" aria-label="正在载入示例视图">
      <span className="sr-only">正在载入示例视图…</span>
      <div className="skeleton-head"><Skeleton variant="title" /><Skeleton variant="text" /></div>
      {layout === 'table' ? (
        <div className="skeleton-panel"><Skeleton variant="block" lines={6} /></div>
      ) : layout === 'detail' ? (
        <div className="skeleton-columns"><div className="skeleton-panel"><Skeleton variant="block" lines={4} /></div><div className="skeleton-panel"><Skeleton variant="block" lines={4} /></div></div>
      ) : (
        <div className="skeleton-grid">{[1, 2, 3, 4].map((n) => <div key={n} className="skeleton-panel"><Skeleton variant="block" lines={2} /></div>)}</div>
      )}
    </div>
  )
}

export function EmptyState({ icon = 'archive', title, description, action, secondaryAction, compact = false }: {
  icon?: IconName
  title: string
  description: string
  action?: ReactNode
  secondaryAction?: ReactNode
  compact?: boolean
}) {
  return (
    <div className={`empty-state ${compact ? 'empty-state--compact' : ''}`.trim()}>
      <div className="empty-state__icon"><Icon name={icon} size={compact ? 20 : 26} /></div>
      <h3 className="empty-state__title">{title}</h3>
      <p className="empty-state__desc text-pretty">{description}</p>
      {action || secondaryAction ? <div className="empty-state__actions cluster">{secondaryAction}{action}</div> : null}
    </div>
  )
}

export function ErrorState({ title = '数据载入失败', description, errorCode, onRetry, retrying = false, compact = false }: {
  title?: string
  description: string
  errorCode?: string
  onRetry?: () => void
  retrying?: boolean
  compact?: boolean
}) {
  return (
    <div className={`error-state ${compact ? 'error-state--compact' : ''}`.trim()} role="alert">
      <div className="error-state__icon"><Icon name="alert" size={compact ? 20 : 26} /></div>
      <div className="error-state__copy">
        <h3>{title}</h3>
        <p className="text-pretty">{description}</p>
        {errorCode ? <code className="mono">{errorCode}</code> : null}
        {onRetry ? <div className="error-state__action"><Button size="sm" variant="outline" leadingIcon="refresh" loading={retrying} loadingLabel="正在重试…" onClick={onRetry}>重试载入</Button></div> : null}
      </div>
    </div>
  )
}

export function DegradedBanner({ reason, impact, action, onAction }: {
  reason: string
  impact: string
  action?: string
  onAction?: () => void
}) {
  return (
    <div className="degraded-banner" role="status">
      <Icon name="alert" size={17} />
      <div className="degraded-banner__copy">
        <strong>降级模式已启用</strong>
        <span>{reason} · {impact}</span>
      </div>
      {action ? <Button size="sm" variant="soft" onClick={onAction}>{action}</Button> : null}
    </div>
  )
}
