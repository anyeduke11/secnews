/**
 * report/ReportPage — 报告页主入口 / 薄壳。
 *
 * 拆自原 ReportPage.tsx (1401 行 → 7 文件, 每文件 ≤ 400 行)。
 * 本文件仅做组合: 模式切换 (日报/周报/月报) + 三个模式组件。
 * 渲染委托 DailyReport / WeeklyReportContent / MonthlyReport。
 *
 * API 保持向后兼容: export function ReportPage({ onBack })
 * (App.tsx lazy import: import('./components/report/ReportPage').then(m => ({ default: m.ReportPage })))
 */
import { useState, useCallback, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Icon } from '../../primitives/Icon';
// DEV-0482: 本页消费 .ed-typo/.ed-tabs 编辑语汇, 显式引入样式族 (与 Quality/DeepReader 同约定),
// 不再依赖其他路由 chunk 的全局副作用。
import '../shared/editorial/pages.css';
import { DailyReport } from './DailyReport';
import { WeeklyReportContent } from './WeeklyReport';
import { MonthlyReport } from './MonthlyReport';
import type { Tab, ReportPageProps } from './types';
import { useTablistNav, tabIdOf, panelIdOf } from '../../hooks/useTablistNav';

const TABS: Array<{ id: Tab; label: string }> = [
  { id: 'daily', label: '日报' },
  { id: 'weekly', label: '周报' },
  { id: 'monthly', label: '月报' },
];

// D-5 (DEV-0514): tablist 键盘导航键序
const REPORT_TAB_KEYS: Tab[] = TABS.map(t => t.id);

export function ReportPage({ onBack }: ReportPageProps) {
  const [searchParams] = useSearchParams();
  // P0-7: 支持 /report?type=weekly|monthly|daily — 此前固定 daily,
  // 行动层入口 (ActionLayerPage) 跳 /report?type=weekly 被忽略。
  const initialType = searchParams.get('type');
  const validInitial: Tab =
    initialType === 'weekly' || initialType === 'monthly' || initialType === 'daily'
      ? initialType
      : 'daily';
  const [activeTab, setActiveTab] = useState<Tab>(validInitial);

  // type 参数变化时同步 (同页二次导航)
  useEffect(() => {
    if (initialType === 'weekly' || initialType === 'monthly' || initialType === 'daily') {
      setActiveTab(initialType);
    }
  }, [initialType]);

  const handleTabChange = useCallback((tab: Tab) => {
    setActiveTab(tab);
  }, []);

  const onTablistKeyDown = useTablistNav<Tab>({
    keys: REPORT_TAB_KEYS,
    active: activeTab,
    onSelect: handleTabChange,
    tabId: k => tabIdOf('rp', k),
  });

  return (
    <div className="space-y-4 ed-typo">
      {/* 头部 */}
      <div className="flex items-center gap-3">
        <button onClick={onBack} className="btn-ghost px-2 py-1.5 text-xs" aria-label="返回">
          <Icon name="chevron-left" />
        </button>
        <div>
          <h1 className="text-base font-bold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
            <Icon name="file-text" size={16} />
            报告
          </h1>
          <p className="text-[11px]" style={{ color: 'var(--text-muted)' }}>本系统安全资讯 · 自动聚合报告</p>
        </div>
      </div>

      {/* Tab 导航 — 编辑语汇 .ed-tabs (与 QualityDashboardPage 同源), 不再行内 style */}
      <div className="ed-tabs" role="tablist" aria-label="报告周期" onKeyDown={onTablistKeyDown}>
        {TABS.map(tab => (
          <button
            key={tab.id}
            id={tabIdOf('rp', tab.id)}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            aria-controls={panelIdOf('rp', tab.id)}
            tabIndex={activeTab === tab.id ? 0 : -1}
            className={`ed-tab${activeTab === tab.id ? ' active' : ''}`}
            onClick={() => handleTabChange(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* 内容 */}
      <div role="tabpanel" id={panelIdOf('rp', activeTab)} aria-labelledby={tabIdOf('rp', activeTab)}>
        {activeTab === 'daily' && <DailyReport />}
        {activeTab === 'weekly' && <WeeklyReportContent />}
        {activeTab === 'monthly' && <MonthlyReport />}
      </div>
    </div>
  );
}
