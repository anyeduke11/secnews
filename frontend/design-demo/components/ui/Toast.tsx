import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { Icon } from './Icon'
import type { Tone } from './Status'

interface ToastInput {
  title: string
  description?: string
  tone?: Tone
  actionLabel?: string
  onAction?: () => void
  durationMs?: number
}

interface ToastRecord extends ToastInput {
  id: string
}

interface ToastContextValue {
  toast: (input: ToastInput) => string
  dismiss: (id: string) => void
}

const ToastContext = createContext<ToastContextValue | null>(null)

const TOAST_ICONS: Record<string, 'check-circle' | 'info' | 'alert'> = {
  success: 'check-circle',
  accent: 'check-circle',
  critical: 'alert',
  high: 'alert',
  warning: 'alert',
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastRecord[]>([])
  const timers = useRef(new Map<string, number>())

  const dismiss = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id))
    const timer = timers.current.get(id)
    if (timer !== undefined) {
      window.clearTimeout(timer)
      timers.current.delete(id)
    }
  }, [])

  const toast = useCallback((input: ToastInput) => {
    const id = `toast-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
    setItems((prev) => [...prev.slice(-2), { ...input, id }])
    const timer = window.setTimeout(() => dismiss(id), input.durationMs ?? 4200)
    timers.current.set(id, timer)
    return id
  }, [dismiss])

  useEffect(() => {
    const current = timers.current
    return () => {
      current.forEach((timer) => window.clearTimeout(timer))
      current.clear()
    }
  }, [])

  return (
    <ToastContext.Provider value={{ toast, dismiss }}>
      {children}
      <div className="toast-viewport" aria-label="消息通知" aria-live="polite">
        {items.map((item) => (
          <div key={item.id} className={`toast toast--${item.tone ?? 'info'}`} role={item.tone === 'critical' ? 'alert' : 'status'}>
            <span className="toast__icon"><Icon name={TOAST_ICONS[item.tone ?? 'info'] ?? 'info'} size={18} /></span>
            <div className="toast__copy">
              <strong>{item.title}</strong>
              {item.description ? <p>{item.description}</p> : null}
              {item.actionLabel ? (
                <button type="button" className="toast__action" onClick={() => { item.onAction?.(); dismiss(item.id) }}>{item.actionLabel}</button>
              ) : null}
            </div>
            <button type="button" className="toast__close" onClick={() => dismiss(item.id)} aria-label="关闭通知">
              <Icon name="x" size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast 必须在 ToastProvider 内调用')
  return ctx
}
