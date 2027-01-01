import { createContext, useMemo, type ReactNode } from 'react'
import type { WorkbenchDataSource } from './contracts'
import { MockWorkbenchDataSource } from './mockDataSource'

export const DataSourceContext = createContext<WorkbenchDataSource | null>(null)

/** 注入唯一数据源实例；页面永远通过 useDataSource() 访问，不直接读 fixtures。 */
export function DataSourceProvider({ children, source }: { children: ReactNode; source?: WorkbenchDataSource }) {
  const value = useMemo(() => source ?? new MockWorkbenchDataSource(), [source])
  return <DataSourceContext.Provider value={value}>{children}</DataSourceContext.Provider>
}
