import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Button } from '../components/ui/Actions'
import { EmptyState, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { useDemoContext } from './useDemoContext'

/** 将顶栏演示场景切换应用到页面主体；加载/空/错三态互斥。 */
export function ScenarioBoundary({ children, layout = 'cards', emptyTitle = '当前场景下暂无条目', emptyDescription = '演示空态：真实数据接入后，这里展示业务返回的零结果与可操作的下一步。' }: {
  children: ReactNode
  layout?: 'cards' | 'table' | 'detail'
  emptyTitle?: string
  emptyDescription?: string
}) {
  const { scenario, setScenario } = useDemoContext()
  const [retrying, setRetrying] = useState(false)
  const timerRef = useRef<number | null>(null)

  useEffect(() => () => {
    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
  }, [])

  useEffect(() => {
    setRetrying(false)
  }, [scenario])

  if (scenario === 'loading') return <PageSkeleton layout={layout} />
  if (scenario === 'empty') {
    return (
      <div className="surface-panel">
        <EmptyState
          icon="archive"
          title={emptyTitle}
          description={emptyDescription}
          action={<Button variant="primary" leadingIcon="refresh" onClick={() => setScenario('normal')}>恢复正常示例数据</Button>}
        />
      </div>
    )
  }
  if (scenario === 'error') {
    return (
      <ErrorState
        title="情报与领域接口返回异常（演示场景）"
        description="模拟后端返回 503 SERVICE_UNAVAILABLE。错误态与零结果空态分开呈现，不以空列表冒充接口失败。"
        errorCode="HTTP 503 · E_UPSTREAM_UNAVAILABLE · trace=demo-7f31c2"
        retrying={retrying}
        onRetry={() => {
          setRetrying(true)
          timerRef.current = window.setTimeout(() => setScenario('normal'), 650)
        }}
      />
    )
  }
  return <>{children}</>
}

/** Feature Gate 关闭时的显式未启用页，不伪装为空数据。 */
export function GateBoundary({ gate, title, children }: { gate: string; title: string; children: ReactNode }) {
  const { featureGates, setFeatureGate } = useDemoContext()
  if (featureGates[gate] === false) {
    return (
      <div className="surface-panel">
        <EmptyState
          icon="lock"
          title={`${title}所在扩展未开启`}
          description={`Feature Gate「${gate}」当前在演示开关中关闭。后端冷启动时对应扩展路由不会注册（404）；此处提供一键恢复演示开关。`}
          action={<Button variant="primary" leadingIcon="settings" onClick={() => setFeatureGate(gate, true)}>在演示中重新开启 {gate}</Button>}
        />
      </div>
    )
  }
  return <>{children}</>
}
