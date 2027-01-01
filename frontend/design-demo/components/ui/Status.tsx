import type { CSSProperties, ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

export type Tone = 'neutral' | 'accent' | 'success' | 'critical' | 'high' | 'warning' | 'info'

export function Badge({ children, tone = 'neutral', dot = false, icon, className = '' }: {
  children: ReactNode
  tone?: Tone
  dot?: boolean
  icon?: IconName
  className?: string
}) {
  return (
    <span className={`badge badge--${tone} ${className}`.trim()}>
      {dot ? <span className="badge__dot" aria-hidden="true" /> : null}
      {icon ? <Icon name={icon} size={12} /> : null}
      <span>{children}</span>
    </span>
  )
}

export function RiskBadge({ level }: { level: 'critical' | 'high' | 'medium' | 'low' }) {
  const map = {
    critical: { tone: 'critical' as const, label: '严重' },
    high: { tone: 'high' as const, label: '高危' },
    medium: { tone: 'warning' as const, label: '中危' },
    low: { tone: 'info' as const, label: '低危' },
  }
  return <Badge tone={map[level].tone} dot>{map[level].label}</Badge>
}

const STATUS_MAP: Record<string, { tone: Tone; label: string; pulse?: boolean }> = {
  online: { tone: 'success', label: '在线', pulse: true },
  healthy: { tone: 'success', label: '健康' },
  verified: { tone: 'success', label: '已核验' },
  published: { tone: 'success', label: '已发布' },
  succeeded: { tone: 'success', label: '已成功' },
  approved: { tone: 'success', label: '已批准' },
  accepted: { tone: 'success', label: '已验收' },
  closed: { tone: 'neutral', label: '已关闭' },
  active: { tone: 'success', label: '生效中' },
  running: { tone: 'accent', label: '运行中', pulse: true },
  syncing: { tone: 'accent', label: '同步中', pulse: true },
  queued: { tone: 'info', label: '已排队' },
  claimed: { tone: 'info', label: '已认领' },
  open: { tone: 'info', label: '待处理' },
  in_progress: { tone: 'accent', label: '进行中', pulse: true },
  planning: { tone: 'accent', label: '规划中' },
  draft: { tone: 'neutral', label: '草稿' },
  pending: { tone: 'warning', label: '待审批' },
  review: { tone: 'warning', label: '待复核' },
  unverified: { tone: 'warning', label: '未证实' },
  likely: { tone: 'warning', label: '较可信' },
  degraded: { tone: 'warning', label: '降级运行' },
  warning: { tone: 'warning', label: '需关注' },
  blocked: { tone: 'high', label: '已阻塞' },
  overdue: { tone: 'critical', label: '已逾期' },
  failed: { tone: 'critical', label: '失败' },
  error: { tone: 'critical', label: '异常' },
  offline: { tone: 'critical', label: '离线' },
  rejected: { tone: 'critical', label: '已驳回' },
  cancelled: { tone: 'neutral', label: '已取消' },
  timed_out: { tone: 'high', label: '已超时' },
  retracted: { tone: 'critical', label: '已撤回' },
  deprecated: { tone: 'neutral', label: '已弃用' },
  paused: { tone: 'neutral', label: '已暂停' },
  dismissed: { tone: 'neutral', label: '已忽略' },
  confirmed: { tone: 'success', label: '已确认' },
}

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const config = STATUS_MAP[status] ?? { tone: 'neutral' as Tone, label: status }
  return (
    <Badge tone={config.tone} dot className={config.pulse ? 'badge--pulse' : ''}>
      {label ?? config.label}
    </Badge>
  )
}

export function Progress({ value, max = 100, tone = 'accent', label, showValue = true, size = 'md' }: {
  value: number
  max?: number
  tone?: Tone
  label?: string
  showValue?: boolean
  size?: 'sm' | 'md'
}) {
  const percent = Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div className={`progress progress--${size}`}>
      {label || showValue ? (
        <div className="progress__head">
          {label ? <span className="progress__label">{label}</span> : <span />}
          {showValue ? <span className="progress__value mono">{Math.round(percent)}%</span> : null}
        </div>
      ) : null}
      <div className="progress__track" role="progressbar" aria-label={label ?? '进度'} aria-valuemin={0} aria-valuemax={max} aria-valuenow={Math.round(value)}>
        <span className={`progress__bar progress__bar--${tone}`} style={{ '--progress-ratio': `${percent / 100}` } as CSSProperties} />
      </div>
    </div>
  )
}

export function ConfidenceMeter({ value, compact = false }: { value: number; compact?: boolean }) {
  const tone: Tone = value >= 80 ? 'accent' : value >= 55 ? 'warning' : 'critical'
  const band = value >= 80 ? '高置信' : value >= 55 ? '需交叉核验' : '低置信'
  return (
    <div className={`confidence ${compact ? 'confidence--compact' : ''}`.trim()}>
      <div className="confidence__meta">
        <span className="secondary">{band}</span>
        <strong className="mono">{value}%</strong>
      </div>
      <Progress value={value} tone={tone} showValue={false} size="sm" />
    </div>
  )
}

export function Avatar({ name, size = 'md', status, toneIndex }: {
  name: string
  size?: 'sm' | 'md' | 'lg'
  status?: 'online' | 'busy' | 'offline'
  toneIndex?: number
}) {
  const index = toneIndex ?? (name.codePointAt(0) ?? 0) % 5
  const text = name.length <= 3 ? name : name.slice(0, 2)
  return (
    <span className={`avatar avatar--${size} avatar--tone-${index}`} aria-label={name} title={name}>
      <span aria-hidden="true">{text}</span>
      {status ? <span className={`avatar__status avatar__status--${status}`} aria-hidden="true" /> : null}
    </span>
  )
}

export function Tag({ children, onRemove }: { children: ReactNode; onRemove?: () => void }) {
  return (
    <span className="tag">
      <span>{children}</span>
      {onRemove ? (
        <button type="button" className="tag__remove" onClick={onRemove} aria-label={`移除标签 ${String(children)}`}>
          <Icon name="x" size={11} />
        </button>
      ) : null}
    </span>
  )
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="kbd">{children}</kbd>
}

export function Divider({ label, vertical = false }: { label?: string; vertical?: boolean }) {
  if (vertical) return <span className="divider divider--vertical" role="separator" aria-orientation="vertical" />
  return label ? (
    <div className="divider divider--label" role="separator">
      <span>{label}</span>
    </div>
  ) : <hr className="divider" />
}
