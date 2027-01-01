import { useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode, type RefObject } from 'react'
import { createPortal } from 'react-dom'
import { IconButton } from './Actions'
import { Icon, type IconName } from './Icon'

const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

function useOverlayLifecycle(open: boolean, onClose: () => void, panelRef: RefObject<HTMLElement | null>) {
  const pointerOpenerRef = useRef<HTMLElement | null>(null)
  const activeOpenerRef = useRef<HTMLElement | null>(null)
  const closeFrameRef = useRef<number | null>(null)
  const closingRef = useRef(false)
  const onCloseRef = useRef(onClose)
  onCloseRef.current = onClose

  useEffect(() => {
    const rememberOpener = (event: Event) => {
      const el = event.target instanceof Element
        ? event.target.closest<HTMLElement>('button, a[href], [role="button"], input, select, textarea')
        : null
      if (el) pointerOpenerRef.current = el
    }
    const events = ['pointerdown', 'mousedown', 'click'] as const
    events.forEach((type) => document.addEventListener(type, rememberOpener, true))
    return () => events.forEach((type) => document.removeEventListener(type, rememberOpener, true))
  }, [])

  const focusables = () => Array.from(panelRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])
    .filter((el) => el.offsetParent !== null)

  const closeAndRestore = () => {
    closingRef.current = true
    const opener = activeOpenerRef.current
    onCloseRef.current()
    if (opener && opener.isConnected) {
      opener.focus()
      if (closeFrameRef.current !== null) window.cancelAnimationFrame(closeFrameRef.current)
      closeFrameRef.current = window.requestAnimationFrame(() => {
        if (opener.isConnected) opener.focus()
      })
    }
  }

  useEffect(() => {
    if (!open) return
    if (closeFrameRef.current !== null) {
      window.cancelAnimationFrame(closeFrameRef.current)
      closeFrameRef.current = null
    }
    closingRef.current = false
    const activeEl = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const isDocumentContainer = !activeEl || activeEl === document.body || activeEl === document.documentElement || activeEl.tagName === 'MAIN'
    activeOpenerRef.current = (isDocumentContainer ? null : activeEl) ?? pointerOpenerRef.current
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const frame = window.requestAnimationFrame(() => {
      const items = focusables()
      ;(items[0] ?? panelRef.current)?.focus()
    })

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        closeAndRestore()
        return
      }
      if (event.key !== 'Tab' || !panelRef.current) return
      event.preventDefault()
      const items = focusables()
      if (items.length === 0) {
        panelRef.current.focus()
        return
      }
      const currentIndex = items.indexOf(document.activeElement as HTMLElement)
      const nextIndex = event.shiftKey
        ? (currentIndex <= 0 ? items.length - 1 : currentIndex - 1)
        : (currentIndex < 0 || currentIndex >= items.length - 1 ? 0 : currentIndex + 1)
      items[nextIndex].focus()
    }

    const onFocusIn = (event: FocusEvent) => {
      if (closingRef.current || !panelRef.current) return
      const target = event.target as Node | null
      if (target && !panelRef.current.contains(target)) {
        const items = focusables()
        ;(items[0] ?? panelRef.current).focus()
      }
    }

    document.addEventListener('keydown', onKeyDown)
    document.addEventListener('focusin', onFocusIn)
    return () => {
      closingRef.current = true
      window.cancelAnimationFrame(frame)
      document.removeEventListener('keydown', onKeyDown)
      document.removeEventListener('focusin', onFocusIn)
      document.body.style.overflow = previousOverflow
      const activeNow = document.activeElement
      const focusLost = !activeNow || activeNow === document.body || activeNow === document.documentElement || activeNow.tagName === 'MAIN' || !document.contains(activeNow)
      if (focusLost) {
        const opener = activeOpenerRef.current
        if (opener && opener.isConnected) opener.focus()
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, panelRef])

  return closeAndRestore
}

export interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
  size?: 'sm' | 'md' | 'lg' | 'xl'
  closeOnBackdrop?: boolean
}

export function Modal({ open, onClose, title, description, children, footer, size = 'md', closeOnBackdrop = true }: ModalProps) {
  const panelRef = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const descId = useId()
  const closeAndRestore = useOverlayLifecycle(open, onClose, panelRef)
  if (!open) return null
  return createPortal(
    <div className="overlay-backdrop overlay-backdrop--modal" onMouseDown={(event) => { if (closeOnBackdrop && event.target === event.currentTarget) closeAndRestore() }}>
      <div ref={panelRef} className={`modal modal--${size}`} role="dialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={description ? descId : undefined} tabIndex={-1}>
        <div className="overlay__head">
          <div>
            <h2 id={titleId} className="overlay__title">{title}</h2>
            {description ? <p id={descId} className="overlay__desc">{description}</p> : null}
          </div>
          <IconButton icon="x" label="关闭弹窗" onClick={closeAndRestore} />
        </div>
        <div className="overlay__body">{children}</div>
        {footer ? <div className="overlay__footer">{footer}</div> : null}
      </div>
    </div>,
    document.body,
  )
}

export interface DrawerProps {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
  side?: 'right' | 'left'
  size?: 'sm' | 'md' | 'lg'
}

export function Drawer({ open, onClose, title, description, children, footer, side = 'right', size = 'md' }: DrawerProps) {
  const panelRef = useRef<HTMLDivElement>(null)
  const titleId = useId()
  const descId = useId()
  const closeAndRestore = useOverlayLifecycle(open, onClose, panelRef)
  if (!open) return null
  return createPortal(
    <div className="overlay-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) closeAndRestore() }}>
      <aside ref={panelRef} className={`drawer drawer--${side} drawer--${size}`} role="dialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={description ? descId : undefined} tabIndex={-1}>
        <div className="overlay__head">
          <div>
            <h2 id={titleId} className="overlay__title">{title}</h2>
            {description ? <p id={descId} className="overlay__desc">{description}</p> : null}
          </div>
          <IconButton icon="x" label="关闭抽屉" onClick={closeAndRestore} />
        </div>
        <div className="overlay__body">{children}</div>
        {footer ? <div className="overlay__footer">{footer}</div> : null}
      </aside>
    </div>,
    document.body,
  )
}

export interface MenuItem {
  label: string
  icon?: IconName
  onSelect?: () => void
  danger?: boolean
  disabled?: boolean
}

export function DropdownMenu({ label, items, triggerLabel, align = 'right', buttonIcon = 'more' }: {
  label: string
  items: MenuItem[]
  triggerLabel?: string
  align?: 'left' | 'right'
  buttonIcon?: IconName
}) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onPointerDown)
    return () => document.removeEventListener('mousedown', onPointerDown)
  }, [open])

  const focusItem = (index: number) => {
    const buttons = menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])')
    if (buttons && buttons.length > 0) buttons[(index + buttons.length) % buttons.length].focus()
  }

  const onKeyDown = (event: ReactKeyboardEvent) => {
    const buttons = menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])')
    const current = buttons ? Array.from(buttons).indexOf(document.activeElement as HTMLButtonElement) : -1
    if (event.key === 'Escape') { setOpen(false); rootRef.current?.querySelector('button')?.focus() }
    else if (event.key === 'ArrowDown') { event.preventDefault(); focusItem(current + 1) }
    else if (event.key === 'ArrowUp') { event.preventDefault(); focusItem(current - 1) }
    else if (event.key === 'Home') { event.preventDefault(); focusItem(0) }
    else if (event.key === 'End') { event.preventDefault(); focusItem(buttons?.length ? buttons.length - 1 : 0) }
  }

  return (
    <div ref={rootRef} className="dropdown" onKeyDown={onKeyDown}>
      {triggerLabel ? (
        <button type="button" className="btn btn--outline btn--md" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
          <Icon name={buttonIcon} size={15} /><span>{triggerLabel}</span><Icon name="chevron-down" size={14} />
        </button>
      ) : (
        <IconButton icon={buttonIcon} label={label} active={open} aria-expanded={open} aria-haspopup="menu" onClick={() => setOpen((v) => !v)} />
      )}
      {open ? (
        <div ref={menuRef} className={`dropdown__menu dropdown__menu--${align}`} role="menu" aria-label={label}>
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              className={`dropdown__item ${item.danger ? 'dropdown__item--danger' : ''}`}
              onClick={() => { setOpen(false); item.onSelect?.() }}
            >
              {item.icon ? <Icon name={item.icon} size={15} /> : null}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}

export function Tooltip({ label, children }: { label: string; children: ReactNode }) {
  return <span className="tooltip-wrap" data-tooltip={label}>{children}</span>
}
