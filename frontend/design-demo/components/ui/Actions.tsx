import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Icon, type IconName } from './Icon'

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'soft' | 'danger'
export type ButtonSize = 'sm' | 'md' | 'lg'

export function buttonClass(variant: ButtonVariant = 'secondary', size: ButtonSize = 'md', fullWidth = false): string {
  return ['btn', `btn--${variant}`, `btn--${size}`, fullWidth ? 'btn--block' : ''].filter(Boolean).join(' ')
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  loading?: boolean
  loadingLabel?: string
  leadingIcon?: IconName
  trailingIcon?: IconName
  fullWidth?: boolean
}

export function Button({
  variant = 'secondary',
  size = 'md',
  loading = false,
  loadingLabel,
  leadingIcon,
  trailingIcon,
  fullWidth = false,
  disabled,
  className = '',
  children,
  type = 'button',
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`${buttonClass(variant, size, fullWidth)} ${className}`.trim()}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <span className="spinner" aria-hidden="true" /> : leadingIcon ? <Icon name={leadingIcon} size={size === 'sm' ? 15 : 17} /> : null}
      <span>{loading && loadingLabel ? loadingLabel : children}</span>
      {!loading && trailingIcon ? <Icon name={trailingIcon} size={size === 'sm' ? 15 : 17} /> : null}
    </button>
  )
}

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'aria-label'> {
  icon: IconName
  label: string
  variant?: ButtonVariant
  size?: ButtonSize
  active?: boolean
}

export function IconButton({ icon, label, variant = 'ghost', size = 'md', active, className = '', ...rest }: IconButtonProps) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      data-tooltip={label}
      className={`icon-btn icon-btn--${variant} icon-btn--${size} ${active ? 'is-active' : ''} ${className}`.trim()}
      {...rest}
    >
      <Icon name={icon} size={size === 'sm' ? 16 : 18} />
    </button>
  )
}

export interface RouterButtonProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, 'href'> {
  to: string
  variant?: ButtonVariant
  size?: ButtonSize
  leadingIcon?: IconName
  trailingIcon?: IconName
}

/** 与 Button 视觉一致的内部路由链接，避免嵌套可交互元素。 */
export function RouterButton({ to, variant = 'secondary', size = 'md', leadingIcon, trailingIcon, className = '', children, ...rest }: RouterButtonProps) {
  return (
    <Link to={to} className={`${buttonClass(variant, size)} ${className}`.trim()} {...rest}>
      {leadingIcon ? <Icon name={leadingIcon} size={16} /> : null}
      <span>{children}</span>
      {trailingIcon ? <Icon name={trailingIcon} size={16} /> : null}
    </Link>
  )
}

export function ButtonGroup({ children, label, className = '' }: { children: ReactNode; label?: string; className?: string }) {
  return (
    <div className={`btn-group ${className}`.trim()} role={label ? 'group' : undefined} aria-label={label}>
      {children}
    </div>
  )
}
