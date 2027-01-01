import { Navigate, useLocation, useParams } from 'react-router-dom'

/** 与生产 QueryRedirect 对齐：透传 query；若目标已有 query 则合并且不覆盖目标参数。 */
export function QueryRedirect({ to }: { to: string }) {
  const { search } = useLocation()
  const incoming = new URLSearchParams(search)
  const targetUrl = new URL(to, 'http://demo.local')
  incoming.forEach((value, key) => {
    if (!targetUrl.searchParams.has(key)) targetUrl.searchParams.append(key, value)
  })
  const qs = targetUrl.searchParams.toString()
  return <Navigate to={`${targetUrl.pathname}${qs ? `?${qs}` : ''}${targetUrl.hash}`} replace />
}

export function CategoryRedirect() {
  return <Navigate to="/" replace />
}

export function DeepReadRedirect() {
  const { id } = useParams<{ id: string }>()
  return <Navigate to={`/knowledge/deep-read/${encodeURIComponent(id ?? '')}`} replace />
}

export function LegacyKnowledgeRedirect() {
  const { pathname } = useLocation()
  const legacy: Record<string, string> = {
    '/knowledge/import': 'import',
    '/knowledge/process': 'process',
    '/knowledge/compile': 'compile',
    '/knowledge/compound': 'compound',
  }
  const step = legacy[pathname.replace(/\/$/, '')]
  return <Navigate to={step ? `/knowledge/pipeline?step=${step}` : '/knowledge'} replace />
}
