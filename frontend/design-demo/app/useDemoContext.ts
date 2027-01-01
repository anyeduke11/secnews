import { useContext } from 'react'
import { DemoContext } from './DemoContext'

export function useDemoContext() {
  const ctx = useContext(DemoContext)
  if (!ctx) throw new Error('useDemoContext 必须在 DemoProvider 内调用')
  return ctx
}
