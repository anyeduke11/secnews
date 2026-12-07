import { Suspense } from 'react';
import { Routes, Route, Navigate, useParams, useLocation } from 'react-router-dom';
import { PageLayout, SentinelLayout } from '../components/PageLayout';
import { useFavorites } from '../hooks/useFavorites';
import { useGoBack } from '../hooks/useGoBack';
import * as P from './lazy-imports';

// Stage1 拆分: 路由声明 = 应用结构图, 所有 <Route> 集中于此, 与 lazy-imports.ts 1:1 映射。
// Stage1 批1 命名整理:
//  - 所有旧路由重定向统一标注 "v0.4 兼容性保留", Stage6 再按实测使用频率决定去留
//  - /deep/:type/:id (DeepReadView) vs /knowledge/deep-read/:id (DeepReadMode):
//    /deep 是跨实体深读视图, /knowledge/deep-read 属知识库阅读流, 并存不冲突
//  - P1.4: /brief (官方每日简报 digest) 已合并进 /knowledge/briefing, 旧路径重定向

// P1-3: 跨 7 个子模块的路由速查表见 ./ROUTE_REGISTRY.md (真源 = 本文件,
// 表漂移时以本文件为准回改; 此前声称的 "CI 校验" 从未存在, 勿再依赖)。

// v0.8.5 反向收敛 (2026-09-08 裁决, spec = docs/v0.8.5/V0.8.5_PLAN.md §5):
//  - 三层 Sentinel 恢复为唯一壳: / (资料层) → /judge (判断层) → /action (行动层),
//    走 SentinelLayout 全屏组 (无 AppNav), 壳由各页内嵌 SentinelShell 提供 (心跳条常驻)
//    〔历史口径, 2026-12-02 V9-B2 (DEV-0470) 起: 唯一壳 = shell/AppShell 的 .sentinel.sn-shell
//      V9 侧栏壳 (232px 暗色栏 + 60px sticky topbar, demo 层叠生效档), 导航层为 NAV4 四菜单; 本文件路由树不变〕
//  - v1 四入口降级: /workbench /intel → /, /cases → /judge (QueryRedirect 透传 query)
//  - V1SentinelShell 物理删除; /garden 保留重定向到 /action (2026-11-19 工坊域删除, 旧链接兼容)
//  - 守卫: routes/__tests__/v085_route_shell.test.tsx 锁定上述口径, 违反即 CI 红
// NAV4 (2026-09-13): 四菜单壳 — 资讯 / 知识 / 行动 / 设置
//  - /judge → / (透传 query); /cases → /action; /judge/graph → /knowledge/graph; /secnews → /secnews/feed
//  - SecNewsShell 已物理删除 (P2): 6 视图直挂 PageLayout, 由 menuOf() 按内容归属四菜单
//    (feed/pipeline/analytics→资讯, knowledge→知识, analyze→行动, observability→设置);
//    StatusBar 由 SentinelShell 心跳条接管
// NAV3 (2026-12-01 B4, owner 裁决 R4): 四菜单并为三菜单 — 资讯 / 工作台 / 设置
//  - 只合并导航层, 不动路由树: /knowledge /action /deep /report /tags /search 等旧路径全部保留直达
//  - /work 工作台落地页新增 (knowledge+action 聚合入口); /action 拆 3 子路由 (队列/总览/指挥台)
//  - menuOf() 归属: 原 knowledge/action 域 → work; secnews analytics/pipeline/feed → data,
//    knowledge/analyze → work, observability → settings
//  - 守卫: routes/__tests__/nav4_shell.test.tsx (NAV3 口径, 同批改写)

/** 旧路由 /category/:cat 兼容 (v0.6.3: workbench 已并入 SecNews, 跳哨兵首页) */
function CategoryRedirect() {
  const { cat } = useParams<{ cat: string }>();
  void cat;
  return <Navigate to="/" replace />;
}

/** v0.8.5: 旧 v1 入口重定向 — 透传 query string (spec §5, FactCheck #5); 导出供守卫测试运行时断言 */
export function QueryRedirect({ to }: { to: string }) {
  const { search } = useLocation();
  return <Navigate to={`${to}${search}`} replace />;
}

/** C-1 (v0.9.0 R2 / D5): /reader/:id 并入知识深读出口 — 同一 id 切到
 *  /knowledge/deep-read/:id (CR-2 深读出口保留, 旧书签不失效)。 */
function DeepReadRedirect() {
  const { id } = useParams<{ id: string }>();
  return <Navigate to={`/knowledge/deep-read/${id ?? ''}`} replace />;
}

/** C-2 (v0.9.0 R2 / D6): 4 个加工页合并为知识流水线 — 旧深链保留重定向到 ?step=<key> */
function LegacyKnowledgeRedirect() {
  const { pathname } = useLocation();
  const legacy: Record<string, string> = {
    '/knowledge/import': 'import',
    '/knowledge/process': 'process',
    '/knowledge/compile': 'compile',
    '/knowledge/compound': 'compound',
  };
  const step = legacy[pathname.replace(/\/$/, '')];
  return <Navigate to={step ? `/knowledge/pipeline?step=${step}` : '/knowledge'} replace />;
}

/** Suspense 全局加载占位 (不进行白屏) */
function PageFallback() {
  return (
    <div className="flex items-center justify-center min-h-[40vh]">
      <div className="text-sm font-mono" style={{ color: 'var(--text-muted)' }}>
        正在排版…
      </div>
    </div>
  );
}

// v1.8: /history 独立路由的收藏状态壳 —— 改用 useFavorites 共享 store
// (之前是本地空 Set + 手动 fetch + 乐观更新, 与 DataLayerPage 各持一份导致不同步)
function HistoryPageRoute() {
  const { favorites: favoritedIds, toggleFavorite } = useFavorites();
  return <P.HistoryPage favoritedIds={favoritedIds} onToggleFavorite={toggleFavorite} />;
}

// v0.8 Phase B (B6) 技能商店包装已随技能域删除 (2026-11-19)

export function AppRoutes() {
  const goBack = useGoBack();

  return (
    <Routes>
      <Route path="/sentinel/settings" element={<Navigate to="/settings?cat=general" replace />} />

      {/* ===== NAV4 旧路径重定向 (透传 query; 2026-09-13) ===== */}
      <Route path="/judge" element={<QueryRedirect to="/" />} />
      <Route path="/cases" element={<QueryRedirect to="/action" />} />
      <Route path="/judge/graph" element={<Navigate to="/knowledge/graph" replace />} />

      {/* ===== V9 侧栏壳 (唯一壳; 一级导航 4 项在 aside.sn-sidebar, 管道心跳在侧栏底部系统卡) ===== */}
      <Route element={<SentinelLayout />}>
        {/* 资料层: 有什么新的、可信的变化影响我 (判读台主体已拆入本页质量区, NAV4 2026-09-13)
         * B2 2026-11-17: ToastProvider 提到 App 根, 本路由不再单独包 Provider */}
        <Route path="/" element={<Suspense fallback={<PageFallback />}><P.SentinelHomePage /></Suspense>} />
        {/* B4 /work 工作台落地页: 知识 + 行动聚合入口 (旧 /knowledge /action 直达仍有效) */}
        <Route path="/work" element={<Suspense fallback={<PageFallback />}><P.WorkbenchPage /></Suspense>} />
        {/* 行动域 (NAV3 归工作台): B4 拆 3 子路由 — 队列 (index) / 执行总览 / 指挥台 */}
        <Route path="/action" element={<Suspense fallback={<PageFallback />}><P.SentinelActionPage /></Suspense>}>
          <Route index element={<Suspense fallback={<PageFallback />}><P.ActionQueueView /></Suspense>} />
          <Route path="overview" element={<Suspense fallback={<PageFallback />}><P.ActionOverviewView /></Suspense>} />
          <Route path="console" element={<Suspense fallback={<PageFallback />}><P.ActionConsoleView /></Suspense>} />
        </Route>
        {/* 判断层深链接: Case 详情 (URL 真相源, ?section= 定位; spec §5/§6.3) */}
        <Route path="/cases/:caseId" element={<Suspense fallback={<PageFallback />}><P.CaseDetailPage /></Suspense>} />
        {/* DEV-0479 画中画修复: 图谱页自带 SentinelShell layer=knowledge (今日收录心跳口径),
            必须挂裸 SentinelLayout 组 — 曾误放 PageLayout 组导致壳套壳 (双侧栏+双 topbar) */}
        <Route path="/knowledge/graph" element={<Suspense fallback={<PageFallback />}><P.SentinelGraphPage /></Suspense>} />
        {/* v0.8.8 R-14: 泳道页退役 (只读 CodeGarden 投影), 保留重定向兼容 */}
        <Route path="/garden" element={<QueryRedirect to="/action" />} />
      </Route>

      {/* ===== v0.8.5: 旧 v1 四入口重定向 (透传 query; /cases/:caseId 深链见下方 PageLayout 组) =====
       * /cases → /action 已在上方 NAV4 组声明 (1 path 1 声明, P0-8/E10) */}
      <Route path="/workbench" element={<QueryRedirect to="/" />} />
      <Route path="/intel" element={<QueryRedirect to="/" />} />

      {/* ===== 工具页组 (PageLayout: SentinelShell 侧栏壳 + 居中内容容器; Toast 在 App 根) ===== */}
      <Route element={<PageLayout />}>
        <Route path="/category/:cat" element={<CategoryRedirect />} />
        {/* v1.0.1 一致性重构: /weekly-report 残留 redirect 删除 (无外部引用, redirect 与 /report 重复) */}

        {/* ── 保留的旧路由 (内容尚未迁移) ── */}
        {/* R-13: 待办域退役 — /todos 仅保留重定向兼容 (透传 query → /action) */}
        <Route path="/todos" element={<QueryRedirect to="/action" />} />
        <Route path="/history" element={<Suspense fallback={<PageFallback />}><HistoryPageRoute /></Suspense>} />

        <Route path="/settings" element={<Suspense fallback={<PageFallback />}><P.SettingsPage /></Suspense>} />
        <Route path="/report" element={<Suspense fallback={<PageFallback />}><P.ReportPage onBack={goBack} /></Suspense>} />
        {/* NAV4 P3 (2026-09-13, DEV-0178): 维护诊断 /maint (设置菜单「扩展域」段; 走 /api/maintenance/* 已注册端点) */}
        <Route path="/maint" element={<Suspense fallback={<PageFallback />}><P.MaintPage /></Suspense>} />

        {/* 知识管理: 4 大领域 (信息导入 / 处理数据 / 知识库编译 / 知识库复利) + 经验库聚合
         * v0.8.5: 壳回 PageLayout (V1SentinelShell 已删); 知识不是第四层, 从「更多」进入;
         * v1 知识目录 /knowledge/v1 由 C4 挂载 (spec §5)
         */}
        <Route path="/knowledge" element={<Suspense fallback={<PageFallback />}><P.KnowledgePage onBack={goBack} /></Suspense>}>
          {/* V9-B5 (DEV-0473): index 不再重定向 import — KnowledgePage 在 index 渲染
              V9 主页 (四视图 tab); 子路由仍走 KnowledgeLayout */}
          {/* C-2 (v0.9.0 R2 / D6): 4 个加工页 (import/process/compile/compound) 合并为
              顶层 /knowledge/pipeline 页 — 原 4 个子路由由单段动态兜底重定向到 ?step=<key>
              (不用 * 以免与全局兜底 * 触发「1 path 1 声明」守卫) */}
          <Route path=":legacyStep" element={<LegacyKnowledgeRedirect />} />
          <Route path="imported" element={<Suspense fallback={<PageFallback />}><P.KnowledgeFavoritesView /></Suspense>} />
          {/* v0.8.5 C4: v1 知识目录 (复盘沉淀 + 采用/复查面板, spec §5/§6.5) */}
          <Route path="v1" element={<Suspense fallback={<PageFallback />}><P.KnowledgeV1Page /></Suspense>} />
          {/* v0.7.0 (D.9): 4 cognitive mode 物理删除 — 删 briefing/scan/alert/outbox 4 路由 */}
          {/* 保留: deep-read/:id (主路径), review (主路径 SM-2) */}
          <Route path="deep-read/:id" element={<Suspense fallback={<PageFallback />}><P.DeepReadMode /></Suspense>} />
          {/* DEV-0479: review 移出 /knowledge 嵌套 — KnowledgeLayout 的总览导航
              (主路径卡/4 领域/动作组/知识展示) 会挤在复习卡上方, 首屏看不到卡片。
              复习是独立主路径页 (自带 ReviewHeader), 改挂 PageLayout 直属 */}
        </Route>
        {/* C-2 (v0.9.0 R2 / D6): 知识流水线合并页 — 自带单头部 + 步骤条, 不收编 4 卡片导航 */}
        <Route path="/knowledge/pipeline" element={<Suspense fallback={<PageFallback />}><P.KnowledgePipeline /></Suspense>} />
        {/* NAV4 (2026-09-13): 图谱从 /judge/graph 迁入知识菜单; DEV-0479 起路由声明
            移至裸 SentinelLayout 组 (页面自带壳, 防壳套壳) */}
        {/* DEV-0295 (2026-10-08): 无限画布 demo 页退役 (静态 mock 与 graph 真实数据+画布模式重叠) — 重定向; InfiniteCanvas 组件保留 (graph 画布模式在用) */}
        <Route path="/knowledge/canvas" element={<QueryRedirect to="/knowledge/graph" />} />
        {/* C-1 (v0.9.0 R2 / D5): heatmap 并入知识总览 — 热力图无入口且标题错字, 降级为重定向 */}
        <Route path="/knowledge/heatmap" element={<Navigate to="/knowledge" replace />} />
        {/* Phase 4 (DEV-0183): 资料库前厅 + 编目室 (知识菜单附加视图; 未实现端点见 docs/UNIMPLEMENTED.md) */}
        {/* C-1 (v0.9.0 R2 / D5): khub 并入知识总览 — 页面自述「聚合前厅」却无入口, 降级为重定向 */}
        <Route path="/knowledge/khub" element={<Navigate to="/knowledge" replace />} />
        <Route path="/knowledge/library" element={<Suspense fallback={<PageFallback />}><P.KnowledgeLibraryPage /></Suspense>} />
        {/* DEV-0479 复习主路径: 独立页 (不经 KnowledgeLayout 总览), 走 PageLayout 壳 */}
        <Route path="/knowledge/review" element={<Suspense fallback={<PageFallback />}><P.ReviewMode /></Suspense>} />

        {/* DEV-0479 复习入口收口: 二级导航「复习」曾指向 /reviews (旧 ReviewPage 只渲染裸
            entity_id, 不取详情 → 显示异常)。主路径 = /knowledge/review (ReviewMode, enrich
            真实标题/摘要)。/reviews 保留重定向兼容, 旧 ReviewPage 待 NoteEditor 集成测试
            迁移后删除 (挂账) */}
        <Route path="/reviews" element={<QueryRedirect to="/knowledge/review" />} />
        {/* /deep/:type/:id 跨实体深读视图, 与知识库 /knowledge/deep-read/:id 并存 (不同组件) */}
        <Route path="/deep/:type/:id" element={<Suspense fallback={<PageFallback />}><P.DeepReadView /></Suspense>} />
        {/* P1.4: /brief (官方每日简报) 已合并进 /knowledge/briefing, 旧路径重定向 */}
        {/* Phase 4 (DEV-0183): 清样深读 — wiki 条目纯阅读流 (/deep/:type/:id 为 AI 判读流) */}
        {/* C-1 (v0.9.0 R2 / D5): reader 并入知识深读出口 (/knowledge/deep-read/:id), 旧深链保留重定向 */}
        <Route path="/reader/:id" element={<DeepReadRedirect />} />
        {/* Phase 4 (DEV-0183): 校对室全貌 — 拒收日志已迁 设置→运维 (2026-10-01), 旧深链重定向 /settings?cat=ops */}
        <Route path="/quality" element={<Suspense fallback={<PageFallback />}><P.QualityDashboardPage /></Suspense>} />
        <Route path="/quality/rejection" element={<Navigate to="/settings?cat=ops" replace />} />

        {/* Phase 4 (DEV-0183): 通稿审核 — MP-2 事件类型候选人工审定 (真实 /api/event-technique 端点) */}
        <Route path="/action/events" element={<Suspense fallback={<PageFallback />}><P.EventsReviewPage /></Suspense>} />
        {/* SecNews 安全看板 6 视图 — NAV4 (2026-09-13) 拆挂 PageLayout, 由 menuOf() 自动归属四菜单
         * - feed / pipeline / analytics → 资讯菜单 (data)
         * - knowledge → 知识菜单
         * - analyze → 行动菜单
         * - observability → 设置菜单
         * /secnews index 保留 redirect → /secnews/feed; /secnews/image 与 /secnews/settings 已并入 /settings
         * SecNewsShell + StatusBar 已物理删除 (P2), 心跳条由 SentinelShell pipeline bar 提供
         */}
        {/* C-1 (v0.9.0 R2 / D5): /secnews/feed 并入资讯雷达首页 (/); 简报卡已迁 / 首页
         *  /secnews/knowledge → 知识库; /secnews/analyze → 行动 — 三页均无持久入口且与主路径重复 */}
        <Route path="/secnews" element={<Navigate to="/" replace />} />
        <Route path="/secnews/feed" element={<Navigate to="/" replace />} />
        <Route path="/secnews/pipeline" element={<Suspense fallback={<PageFallback />}><P.SecNewsPipeline /></Suspense>} />
        <Route path="/secnews/knowledge" element={<QueryRedirect to="/knowledge" />} />
        <Route path="/secnews/analyze" element={<QueryRedirect to="/action" />} />
        <Route path="/secnews/image" element={<Navigate to="/settings?cat=models" replace />} />
        <Route path="/secnews/analytics" element={<Suspense fallback={<PageFallback />}><P.SecNewsAnalytics /></Suspense>} />
        <Route path="/secnews/observability" element={<Suspense fallback={<PageFallback />}><P.SecNewsObservability /></Suspense>} />
        <Route path="/secnews/settings" element={<Navigate to="/settings?cat=collection" replace />} />

        {/* crm (/crm) 已随 CRM 域整体删除 (migration 116), 路由与入口一并移除 */}

        {/* 找回丢失前端入口 (v0.6.3): 后端路由已存在, 前端从未接入的 4 域 */}
        {/* DEV-0175: /bid-alert 已随工作台聚焦裁决剔除 (标讯不再属于安全从业者工作台) */}
        <Route path="/tags" element={<Suspense fallback={<PageFallback />}><P.TagsPage onBack={goBack} /></Suspense>} />
        {/* C-1 (v0.9.0 R2 / D5): 抽取台并入标签页 (/tags), 查询参数透传 */}
        <Route path="/extract" element={<QueryRedirect to="/tags" />} />
        <Route path="/search" element={<Suspense fallback={<PageFallback />}><P.UnifiedSearchPage onBack={goBack} /></Suspense>} />

        {/* D1 OAuth 回调页已随密钥域退役删除 (2026-11-19 四域删除) */}

        {/* v0.7.1: 未匹配路径回落到哨兵首页 (扩展关闭时旧深链不白屏) */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
