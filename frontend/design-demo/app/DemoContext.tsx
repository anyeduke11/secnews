import { createContext, useCallback, useMemo, useState, type ReactNode } from 'react'
import { FEATURE_GATES } from '../mocks/intelFixtures'
import type { DemoScenario } from '../services/contracts'
import { useDataSource } from '../services/useDataSource'

interface DemoContextValue {
  scenario: DemoScenario
  setScenario: (scenario: DemoScenario) => void
  featureGates: Record<string, boolean>
  setFeatureGate: (key: string, enabled: boolean) => void
  resetDemo: () => void
  resetVersion: number
  mcpServerEnabled: boolean
  setMcpServerEnabled: (enabled: boolean) => void
}

export const DemoContext = createContext<DemoContextValue | null>(null)

const initialGates = Object.fromEntries(FEATURE_GATES.map((gate) => [gate.key, gate.enabled]))

/** 全局演示偏好只驻内存；不读写 localStorage，避免污染任何业务偏好键。 */
export function DemoProvider({ children }: { children: ReactNode }) {
  const source = useDataSource()
  const [scenario, setScenarioState] = useState<DemoScenario>('normal')
  const [featureGates, setFeatureGates] = useState<Record<string, boolean>>(initialGates)
  const [mcpServerEnabled, setMcpServerEnabled] = useState(false)
  const [resetVersion, setResetVersion] = useState(0)

  const setScenario = useCallback((next: DemoScenario) => setScenarioState(next), [])
  const setFeatureGate = useCallback((key: string, enabled: boolean) => {
    setFeatureGates((prev) => ({ ...prev, [key]: enabled }))
  }, [])
  const resetDemo = useCallback(() => {
    source.reset?.()
    setScenario('normal')
    setFeatureGates(initialGates)
    setMcpServerEnabled(false)
    setResetVersion((v) => v + 1)
  }, [setScenario, source])

  const value = useMemo(() => ({
    scenario, setScenario, featureGates, setFeatureGate, resetDemo, resetVersion, mcpServerEnabled, setMcpServerEnabled,
  }), [scenario, setScenario, featureGates, setFeatureGate, resetDemo, resetVersion, mcpServerEnabled])

  return <DemoContext.Provider value={value}>{children}</DemoContext.Provider>
}
