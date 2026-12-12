/**
 * settings/SettingsPage — 设置页面主入口 (V9-B6 / DEV-0474)
 *
 * 结构迁 demo `#page-settings`: pagehead (`CONTROL CENTER / 05` + 设置. + 描述 +
 * CONFIGURATION tag) → `.settings-grid` (210px 左侧 nav + 内容区)。
 * 导航 = demo 8 项平铺 + 既有「总览」体检首屏置首 (9 项, 登记偏离)。
 * 内容全部复用既有真实面板 (零新造 API), 归组见 sections.tsx 头注释。
 * 旧 ?cat= 深链经 resolveSection() 兼容映射。
 */
import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useTheme } from '../../contexts/ThemeContext';
import { useGoBack } from '../../hooks/useGoBack';
import { Icon } from '../../primitives/Icon';
import { SECTIONS, resolveSection } from './sections';
import type { SectionKey } from './sections';
import { ModeSwitcher } from './ModeSwitcher';
import { GeneralSettings } from './GeneralSettings';
import { PracticeDomainsCard } from './PracticeDomainsCard';
import { ContentPreferencesCard } from './ContentPreferencesCard';
import { OrgProfileCard } from './OrgProfileCard';
import { OnboardingReplayCard } from './OnboardingReplayCard';
import { LicenseCard } from './LicenseCard';
import { RuntimeVisibilityCard } from './RuntimeVisibilityCard';
import { FeatureGatesCard } from './FeatureGatesCard';
import { ModelsSettings } from './ModelsSettings';
import { CollectionScheduleInfo } from './CollectionScheduleInfo';
import { QualitySettings } from './QualitySettings';
import { SourceSettings } from './SourceSettings';
import { KLQueueCard } from './KLQueueCard';
import { AutoIntakeCard } from './AutoIntakeCard';
import { InfoFilterCard } from '../secnews/settings/InfoFilterCard';
import { ProxySettings } from './ProxySettings';
import { MCPSettingsCard } from './MCPSettingsCard';
import { DatabaseMaintenance } from './DatabaseMaintenance';
import { ExportActionsCard } from './ExportActionsCard';
import { RejectionLogCard } from './RejectionLogCard';
import { OpsRunsPanel } from './OpsRunsPanel';
import { AlertsPanel } from './AlertsPanel';
import { ProviderHealthPanel } from './ProviderHealthPanel';
import { SettingsDashboard } from './SettingsDashboard';
import { useFeatureFlags } from '../../hooks/useFeatureFlags';
import './settings-shell.css';
import { StatusBadge } from '../../primitives/StatusBadge';

export function SettingsPage() {
  const goBack = useGoBack();
  // ?cat= 深链 (旧 key 经 resolveSection 映射; /quality/rejection → ?cat=ops → 通知与输出)
  // 走 useLocation 而非 window.location — 与路由单一真源一致 (旧实现绕过 router, MemoryRouter 下失效)
  const { search: locationSearch } = useLocation();
  const navigate = useNavigate();
  const activeSection = resolveSection(new URLSearchParams(locationSearch).get('cat'));
  const selectSection = (section: SectionKey) => {
    const params = new URLSearchParams(locationSearch);
    if (section === 'overview') params.delete('cat');
    else params.set('cat', section);
    navigate({ pathname: '/settings', search: params.toString() ? `?${params}` : '' }, { replace: true });
  };
  const [open] = useState(true);
  const features = useFeatureFlags();
  const { theme, setTheme: setThemeMode } = useTheme();

  const renderContent = () => {
    switch (activeSection) {
      case 'overview':
        return <SettingsDashboard onJump={selectSection} />;
      case 'profile':
        return (
          <div className="space-y-2">
            <ModeSwitcher />
            <GeneralSettings theme={theme} onThemeChange={setThemeMode} />
            <PracticeDomainsCard />
            <ContentPreferencesCard />
            <OrgProfileCard />
            {/* v0.11.0 FR-15: 首启引导重播入口 (可重入) */}
            <OnboardingReplayCard />
            {/* v0.11.0 FR-16: 许可状态卡 (三态/倒计时/机器指纹/离线激活) */}
            <LicenseCard />
          </div>
        );
      case 'knowledge':
        return (
          <div className="space-y-2">
            <RuntimeVisibilityCard />
            <KLQueueCard />
            <AutoIntakeCard />
          </div>
        );
      case 'sources':
        return (
          <div className="space-y-2">
            <SourceSettings open={open} />
            <QualitySettings open={open} />
            <InfoFilterCard />
            <ProxySettings open={open} />
            {features.mcp ? <MCPSettingsCard open={open} /> : (
              <div className="st-info">MCP 扩展未启用（可在「AI 分析引擎 → 能力开关」开启后重启生效）</div>
            )}
          </div>
        );
      case 'ai':
        return (
          <div className="space-y-2">
            <ModelsSettings />
            <ProviderHealthPanel />
            <FeatureGatesCard />
          </div>
        );
      case 'polling':
        return <CollectionScheduleInfo />;
      case 'notify':
        return (
          <div className="space-y-2">
            <ExportActionsCard />
            <RejectionLogCard />
          </div>
        );
      case 'tasks':
        return (
          <div className="space-y-2">
            <AlertsPanel />
            <OpsRunsPanel />
          </div>
        );
      case 'data':
        return <DatabaseMaintenance />;
    }
  };

  const active = SECTIONS.find(s => s.key === activeSection);

  return (
    <div className="settings-shell sn-set w-full flex flex-col" style={{ minHeight: 'calc(100dvh - 1.5rem)' }}>
      {/* pagehead (demo `#page-settings` 头部) */}
      <div className="sn-set-pagehead">
        <div>
          <div className="sn-set-eyebrow">CONTROL CENTER / 05</div>
          <h1>设置<span className="sn-set-dot">.</span></h1>
          <p>配置你的情报源与分析引擎，打造专属安全雷达。</p>
        </div>
        <div className="sn-set-head-actions">
          <span className="sn-set-demo-tag">CONFIGURATION</span>
          <StatusBadge tone="ok" dot aria-label="设置已就绪">就绪</StatusBadge>
          <button type="button" className="st-btn ghost" onClick={goBack} aria-label="返回">
            <Icon name="arrow-left" size={11} />
            返回
          </button>
        </div>
      </div>

      {/* .settings-grid: 210px 导航 + 内容 (demo L? grid-template-columns:210px minmax(0,1fr)) */}
      <div className="sn-set-grid flex-1 min-h-0">
        <nav className="sn-set-nav" aria-label="设置分类">
          {SECTIONS.map(s => {
            const isActive = activeSection === s.key;
            return (
              <button
                key={s.key}
                type="button"
                onClick={() => selectSection(s.key)}
                className={`sn-set-navitem${isActive ? ' active' : ''}`}
                title={s.desc}
                aria-current={isActive ? 'page' : undefined}
              >
                <span className="sn-set-navicon" aria-hidden>{s.icon}</span>
                <span className="sn-set-navbody">
                  <span className="sn-set-navlabel">{s.label}</span>
                  {s.desc && <span className="sn-set-navdesc">{s.desc}</span>}
                </span>
              </button>
            );
          })}
          <p className="sn-set-navfoot">
            {active?.label ?? '设置'} · {SECTIONS.length} 个区段
          </p>
        </nav>

        <div className="sn-set-content-wrap">
          <div className={`sn-set-content${active?.layout === 'mixed' ? ' sn-set-content-mixed' : ''}`}>
            {renderContent()}
          </div>
        </div>
      </div>
    </div>
  );
}

export default SettingsPage;
