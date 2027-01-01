import { useContext } from 'react'
import { DataSourceContext } from './DataSourceContext'
import type { WorkbenchDataSource } from './contracts'

export function useDataSource(): WorkbenchDataSource {
  const source = useContext(DataSourceContext)
  if (!source) throw new Error('useDataSource 必须在 DataSourceProvider 内调用')
  return source
}
