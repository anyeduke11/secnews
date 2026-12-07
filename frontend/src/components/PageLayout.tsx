import { Outlet, useLocation } from 'react-router-dom';
import { SentinelShell } from '../shell/AppShell';
import { ErrorBoundary } from '../primitives/ErrorBoundary';

// 工具页壳 = SentinelShell (layer=null: 四菜单 tab 由 menuOf 自动高亮归属) + 居中内容容器。
// 2026-09-10 壳统一: 旧 AppNav 侧栏删除 — 其 14 项入口与壳内导航 / 各页内导航全量重复
// (SK 能力包 → /skill-store 页内 v1 区块, 知识管理 → /knowledge 页内 KnowledgeTabs)。
// 2026-12-02 V9-B2 (owner 裁决 / DEV-0470): 该「不得复活左侧栏」条款被**推翻** —— 现侧栏是
// V9 壳的一级导航 (232px, 恒 4 项, 数据源 menuOf.LAYER_DEFS), 与被删的 AppNav (14 项工具入口) 不是同一物。
// 2026-09-13 NAV4 + P2: 更多菜单 (SentinelMoreMenu / UTILITY_GROUPS) 物理删除, 工具页高亮由 menuOf 接管
// B2 2026-11-17: ToastProvider 提到 App 根 (提示跨路由切换不丢), 本文件不再自包 Provider
// D-2 (v0.9.0 R3 / DEV-0515): ErrorBoundary 下沉到布局级 — 单页渲染异常只替换
// 内容区 (侧栏/topbar 壳不受影响), 不再拖垮整壳白屏; key=pathname 使路由切换
// 自动复位错误态 (旧页的错误不会粘到新页)。
export function PageLayout() {
  const { pathname } = useLocation();
  return (
    <>
      <a
        href="#main-content"
        className="skip-link"
        aria-label="跳转到主内容"
      >
        跳转到主内容
      </a>
      <SentinelShell layer={null}>
        <div
          id="main-content"
          className="tool-main max-w-[var(--shell-w)] mx-auto pt-7 pb-12"
        >
          <ErrorBoundary key={pathname} title="页面出错了" description="该页面渲染失败，壳与其他页面不受影响；可重试或从左侧导航切换页面">
            <Outlet />
          </ErrorBoundary>
        </div>
      </SentinelShell>
    </>
  );
}

// v0.8.5: Sentinel 全屏布局 — 只做 flex 撑高 (2026-12-02 V9-B2 起壳形态为 V9 侧栏壳):
// 导航唯一来源 = SentinelShell 的 aside.sn-sidebar (一级 4 项); Toast 由 App 根提供。
export function SentinelLayout() {
  const { pathname } = useLocation();
  return (
    <div
      className="min-h-[100dvh] relative"
      style={{ backgroundColor: 'var(--bg-primary)' }}
    >
      {/* D-2 (DEV-0515): 同 PageLayout — 全屏组的页面自带内嵌壳, 渲染异常时
          至少降级为可重试的错误卡而非白屏; 路由切换 key 复位 */}
      <ErrorBoundary key={pathname} title="页面出错了" description="该页面渲染失败，可重试或从导航切换页面">
        <Outlet />
      </ErrorBoundary>
    </div>
  );
}