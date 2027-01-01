import { useLocation, useNavigate } from 'react-router-dom'
import { Button, RouterButton } from '../components/ui/Actions'
import { Badge } from '../components/ui/Status'
import { Card, PageHeader } from '../components/ui/DataDisplay'
import { Icon } from '../components/ui/Icon'

/** 演示包显式设计 404：避免未知路径静默跳首页导致用户误以为深链有效。 */
export function NotFoundPage() {
  const location = useLocation()
  const navigate = useNavigate()
  return (
    <div className="page-stack not-found-page" data-testid="not-found-page">
      <PageHeader
        eyebrow="路由边界 / HTTP 404"
        title="这条路径不在工作台地图里"
        description="演示版保留生产 26 个业务页面 URL 与 23 个具名重定向；对于未知路径，给出明确 404 与可返回路径，而不是静默跳回首页。"
        breadcrumbs={[{ label: '首页', to: '/' }, { label: '未找到页面' }]}
      />
      <div className="not-found-hero">
        <div className="not-found-code editorial" aria-hidden="true">404</div>
        <div className="not-found-copy">
          <Badge tone="warning">PATH_NOT_REGISTERED</Badge>
          <h2 className="text-pretty">没有找到与当前地址匹配的页面</h2>
          <p className="mono not-found-path">{location.pathname}{location.search}</p>
          <p className="secondary text-sm">你可以返回上一页、回到资讯雷达，或直接前往常用功能区。右上角「模块目录」也能打开全部 26 个业务页面的导航索引。</p>
          <div className="cluster">
            <Button variant="primary" leadingIcon="arrow-left" onClick={() => { if (window.history.length > 2) navigate(-1); else navigate('/') }}>返回上一页</Button>
            <RouterButton to="/" variant="outline" leadingIcon="radar">资讯雷达</RouterButton>
          </div>
        </div>
      </div>
      <div className="grid grid--4">
        {[
          { to: '/work', label: '工作台', desc: '今日简报、审批流与行动 KPI', icon: 'briefcase' as const },
          { to: '/action', label: '行动队列', desc: '案件、建议与人工审批闸', icon: 'flag' as const },
          { to: '/knowledge', label: '知识库', desc: '图谱、检索与深读复习', icon: 'book' as const },
          { to: '/settings', label: '设置', desc: '信源、模型、开关与运维', icon: 'settings' as const },
        ].map((item) => (
          <RouterButton key={item.to} to={item.to} variant="soft" size="lg" leadingIcon={item.icon} trailingIcon="arrow-right">{item.label}</RouterButton>
        ))}
      </div>
      <Card title="常用深链直达" subtitle="生产兼容的深链示例，点击即可验证路由映射">
        <div className="cluster">
          <RouterButton to="/cases/case-001" size="sm" variant="outline">案例 case-001</RouterButton>
          <RouterButton to="/knowledge/pipeline?step=process" size="sm" variant="outline">知识流水线 · 处理</RouterButton>
          <RouterButton to="/settings?cat=models" size="sm" variant="outline">旧设置参数 ?cat=models</RouterButton>
          <RouterButton to="/__design?tab=routes" size="sm" variant="soft">路由覆盖矩阵</RouterButton>
          <span className="icon-inline muted"><Icon name="info" size={14} />共 26 个业务页</span>
        </div>
      </Card>
    </div>
  )
}
