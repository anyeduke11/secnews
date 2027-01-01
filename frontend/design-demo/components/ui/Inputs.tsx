import { useId, useRef, type InputHTMLAttributes, type KeyboardEvent, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { Icon, type IconName } from './Icon'

interface FieldShellProps {
  id: string
  label?: string
  hint?: string
  error?: string
  required?: boolean
  children: (describedBy: string | undefined) => ReactNode
  className?: string
}

function FieldShell({ id, label, hint, error, required, children, className = '' }: FieldShellProps) {
  const messageId = `${id}-message`
  const describedBy = error || hint ? messageId : undefined
  return (
    <div className={`field ${error ? 'field--error' : ''} ${className}`.trim()}>
      {label ? (
        <label className="field__label" htmlFor={id}>
          {label}
          {required ? <span className="field__required" aria-hidden="true"> *</span> : null}
        </label>
      ) : null}
      {children(describedBy)}
      {error ? (
        <p id={messageId} className="field__error" role="alert">
          <Icon name="alert" size={13} />
          <span>{error}</span>
        </p>
      ) : hint ? (
        <p id={messageId} className="field__hint">{hint}</p>
      ) : null}
    </div>
  )
}

export interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> {
  id?: string
  label?: string
  hint?: string
  error?: string
  leadingIcon?: IconName
  trailing?: ReactNode
}

export function TextField({ id, label, hint, error, required, leadingIcon, trailing, className = '', ...rest }: TextFieldProps) {
  const generated = useId()
  const inputId = id ?? generated
  return (
    <FieldShell id={inputId} label={label} hint={hint} error={error} required={required} className={className}>
      {(describedBy) => (
        <div className={`input-wrap ${leadingIcon ? 'input-wrap--leading' : ''} ${trailing ? 'input-wrap--trailing' : ''}`.trim()}>
          {leadingIcon ? <Icon name={leadingIcon} size={16} className="input-wrap__icon" /> : null}
          <input id={inputId} className="input" aria-invalid={error ? true : undefined} aria-describedby={describedBy} required={required} {...rest} />
          {trailing ? <span className="input-wrap__trailing">{trailing}</span> : null}
        </div>
      )}
    </FieldShell>
  )
}

export interface SearchInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  onClear?: () => void
  shortcutHint?: string
  containerClassName?: string
}

export function SearchInput({ value, onChange, onClear, placeholder = '搜索…', shortcutHint, containerClassName = '', ariaLabel, ...rest }: SearchInputProps & { ariaLabel?: string }) {
  const inputRef = useRef<HTMLInputElement>(null)
  const hasValue = value !== undefined && String(value).length > 0
  const handleClear = () => {
    onClear?.()
    inputRef.current?.focus()
  }
  return (
    <div className={`search-input ${containerClassName}`.trim()}>
      <Icon name="search" size={17} className="search-input__icon" />
      <input
        ref={inputRef}
        type="search"
        className="input search-input__field"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        aria-label={ariaLabel ?? placeholder}
        {...rest}
      />
      {hasValue && onClear ? (
        <button type="button" className="search-input__clear" onClick={handleClear} aria-label="清空搜索">
          <Icon name="x" size={14} />
        </button>
      ) : shortcutHint ? (
        <kbd className="kbd" aria-hidden="true">{shortcutHint}</kbd>
      ) : null}
    </div>
  )
}

export interface TextAreaFieldProps extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, 'id'> {
  id?: string
  label?: string
  hint?: string
  error?: string
  maxLengthVisible?: number
}

export function TextAreaField({ id, label, hint, error, maxLengthVisible, value, required, className = '', ...rest }: TextAreaFieldProps) {
  const generated = useId()
  const inputId = id ?? generated
  const length = typeof value === 'string' ? value.length : undefined
  return (
    <FieldShell id={inputId} label={label} hint={hint} error={error} required={required} className={className}>
      {(describedBy) => (
        <>
          <textarea id={inputId} className="input textarea" aria-invalid={error ? true : undefined} aria-describedby={describedBy} required={required} value={value} {...rest} />
          {maxLengthVisible && length !== undefined ? <span className="field__counter mono">{length}/{maxLengthVisible}</span> : null}
        </>
      )}
    </FieldShell>
  )
}

export interface SelectOption {
  value: string
  label: string
  disabled?: boolean
}

export interface SelectFieldProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  id?: string
  label?: string
  hint?: string
  error?: string
  options: SelectOption[]
  placeholder?: string
}

export function SelectField({ id, label, hint, error, options, placeholder, required, className = '', ...rest }: SelectFieldProps) {
  const generated = useId()
  const selectId = id ?? generated
  return (
    <FieldShell id={selectId} label={label} hint={hint} error={error} required={required} className={className}>
      {(describedBy) => (
        <div className="select-wrap">
          <select id={selectId} className="input select" aria-invalid={error ? true : undefined} aria-describedby={describedBy} required={required} {...rest}>
            {placeholder ? <option value="">{placeholder}</option> : null}
            {options.map((option) => (
              <option key={option.value} value={option.value} disabled={option.disabled}>{option.label}</option>
            ))}
          </select>
          <Icon name="chevron-down" size={15} className="select-wrap__icon" />
        </div>
      )}
    </FieldShell>
  )
}

export interface SwitchProps {
  checked: boolean
  onCheckedChange: (checked: boolean) => void
  label: string
  description?: string
  disabled?: boolean
  compact?: boolean
}

export function Switch({ checked, onCheckedChange, label, description, disabled, compact }: SwitchProps) {
  return (
    <div className={`switch-row ${compact ? 'switch-row--compact' : ''}`.trim()}>
      <div className="switch-row__copy">
        <span className="switch-row__label">{label}</span>
        {description ? <span className="switch-row__desc">{description}</span> : null}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        className={`switch ${checked ? 'is-checked' : ''}`.trim()}
        onClick={() => onCheckedChange(!checked)}
      >
        <span className="switch__thumb" />
      </button>
    </div>
  )
}

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: ReactNode
  description?: string
}

export function Checkbox({ label, description, className = '', ...rest }: CheckboxProps) {
  const id = useId()
  return (
    <label className={`check-option ${className}`.trim()} htmlFor={id}>
      <input id={id} type="checkbox" {...rest} />
      <span className="check-option__box"><Icon name="check" size={12} strokeWidth={2.4} /></span>
      <span className="check-option__copy">
        <span className="check-option__label">{label}</span>
        {description ? <span className="check-option__desc">{description}</span> : null}
      </span>
    </label>
  )
}

export interface RadioOption {
  value: string
  label: string
  description?: string
}

export function RadioGroup({ label, value, onChange, options, inline = false, name }: {
  label: string
  value: string
  onChange: (value: string) => void
  options: RadioOption[]
  inline?: boolean
  name?: string
}) {
  const groupName = name ?? useId()
  return (
    <fieldset className="radio-fieldset">
      <legend className="field__label">{label}</legend>
      <div className={`radio-group ${inline ? 'radio-group--inline' : ''}`.trim()}>
        {options.map((option) => (
          <label key={option.value} className={`radio-option ${value === option.value ? 'is-selected' : ''}`.trim()}>
            <input type="radio" name={groupName} value={option.value} checked={value === option.value} onChange={() => onChange(option.value)} />
            <span className="radio-option__dot" />
            <span className="radio-option__copy">
              <span className="radio-option__label">{option.label}</span>
              {option.description ? <span className="radio-option__desc">{option.description}</span> : null}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export interface SegmentOption<T extends string = string> {
  value: T
  label: string
  count?: number
  icon?: IconName
}

export function SegmentedControl<T extends string = string>({ value, onChange, options, ariaLabel, size = 'md' }: {
  value: T
  onChange: (value: T) => void
  options: SegmentOption<T>[]
  ariaLabel: string
  size?: 'sm' | 'md'
}) {
  return (
    <div className={`segmented segmented--${size}`} role="group" aria-label={ariaLabel}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          className={`segmented__item ${value === option.value ? 'is-active' : ''}`.trim()}
          onClick={() => onChange(option.value)}
        >
          {option.icon ? <Icon name={option.icon} size={14} /> : null}
          <span>{option.label}</span>
          {option.count !== undefined ? <span className="segmented__count mono">{option.count}</span> : null}
        </button>
      ))}
    </div>
  )
}

export function FilterChip({ active = false, children, count, onClick, removable = false, onRemove }: {
  active?: boolean
  children: ReactNode
  count?: number
  onClick?: () => void
  removable?: boolean
  onRemove?: () => void
}) {
  return (
    <span className={`filter-chip ${active ? 'is-active' : ''}`.trim()}>
      <button type="button" className="filter-chip__main" aria-pressed={onClick ? active : undefined} onClick={onClick}>
        <span>{children}</span>
        {count !== undefined ? <span className="filter-chip__count mono">{count}</span> : null}
      </button>
      {removable ? (
        <button type="button" className="filter-chip__remove" aria-label="移除筛选条件" onClick={onRemove ?? onClick}>
          <Icon name="x" size={12} />
        </button>
      ) : null}
    </span>
  )
}

export interface TabItem<T extends string = string> {
  value: T
  label: string
  count?: number
  icon?: IconName
}

/** 支持方向键漫游的标准 Tablist，保持与受控业务 Tab 状态兼容。 */
export function Tabs<T extends string = string>({ value, onChange, items, ariaLabel }: {
  value: T
  onChange: (value: T) => void
  items: TabItem<T>[]
  ariaLabel: string
}) {
  const refs = useRef<Array<HTMLButtonElement | null>>([])
  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let next = index
    if (event.key === 'ArrowRight') next = (index + 1) % items.length
    else if (event.key === 'ArrowLeft') next = (index - 1 + items.length) % items.length
    else if (event.key === 'Home') next = 0
    else if (event.key === 'End') next = items.length - 1
    else return
    event.preventDefault()
    onChange(items[next].value)
    refs.current[next]?.focus()
  }
  return (
    <div className="tabs" role="tablist" aria-label={ariaLabel}>
      {items.map((item, index) => (
        <button
          key={item.value}
          ref={(node) => { refs.current[index] = node }}
          type="button"
          role="tab"
          id={`tab-${item.value}`}
          aria-selected={value === item.value}
          tabIndex={value === item.value ? 0 : -1}
          className={`tabs__tab ${value === item.value ? 'is-active' : ''}`.trim()}
          onClick={() => onChange(item.value)}
          onKeyDown={(event) => onKeyDown(event, index)}
        >
          {item.icon ? <Icon name={item.icon} size={15} /> : null}
          <span>{item.label}</span>
          {item.count !== undefined ? <span className="tabs__count mono">{item.count}</span> : null}
        </button>
      ))}
    </div>
  )
}
