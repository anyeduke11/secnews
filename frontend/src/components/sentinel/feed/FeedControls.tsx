/**
 * FeedControls — 顶栏工具组 (检索/时间窗/导入/筛选) + 页内筛选面板。
 * B4 从 SentinelHomePage 抽出: 纯展示 + 回调, 状态仍由页容器持有。
 *
 * DEV-0484: 阅读模式四档 (全量/精选/深度/告警) 已清理 — 与「今日闭环进度」逻辑重复,
 * owner 裁决保留闭环思路; 告警转后端 AI 判断执行链。
 * DEV-0487: 原两条 sticky controlbar (筛选行 + 检索行) 合并为单一 .sn-toolbar,
 * 经壳 topbar 插槽渲染 — 一行内完成「定位(面包屑) → 检索(搜索/时间窗/导入) → 筛选 → 元信息」,
 * 窄屏自动换行 (见 shell.css @850 / sentinel.css 响应式段)。
 */
import type { CSSProperties } from 'react';
import { Link } from 'react-router-dom';
import { CHANNEL_DEFS, INTEL_DOMAIN_DEFS, TIME_RANGE_DEFS } from './feedModel';
import { UrlImport } from './UrlImport';

export interface FeedToolbarProps {
  onOpenFilters: () => void;
  filtersOpen: boolean;
  activeFilterCount: number;
  filterLabel: string;
  keywordInput: string;
  onKeywordInput: (value: string) => void;
  onClearKeyword: () => void;
  timeRange: string;
  onTimeRangeChange: (timeRange: string) => void;
  onImported: () => void;
  scopeLabel: string;
  total: number;
  page: number;
  totalPages: number;
  favoriteCount: number;
  loadingPage: boolean;
}

export function FeedToolbar(props: FeedToolbarProps) {
  const {
    onOpenFilters, filtersOpen, activeFilterCount, filterLabel,
    keywordInput, onKeywordInput, onClearKeyword, timeRange, onTimeRangeChange,
    onImported, scopeLabel, total, page, totalPages, favoriteCount, loadingPage,
  } = props;
  return (
    <div className="sn-toolbar" role="toolbar" aria-label="资讯检索与筛选">
      <div className="search-box search-box-feed">
        <span className="search-icon search-icon-feed" aria-hidden="true">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
        </span>
        <input
          type="search"
          name="sentinel-hotspot-search"
          value={keywordInput}
          onChange={e => onKeywordInput(e.target.value)}
          placeholder="搜索标题 / 摘要（中文按子串匹配）"
          aria-label="搜索热点关键词"
          autoComplete="off"
        />
        {keywordInput && (
          <button type="button" className="search-clear" aria-label="清空搜索" onClick={onClearKeyword}>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
          </button>
        )}
      </div>

      <span className="time-range" role="group" aria-label="时间范围">
        {TIME_RANGE_DEFS.map(t => (
          <button
            key={t.id}
            type="button"
            className={`chip num${timeRange === t.id ? ' active' : ''}`}
            title={t.hint}
            aria-pressed={timeRange === t.id}
            onClick={() => onTimeRangeChange(t.id)}
          >
            {t.label}
          </button>
        ))}
      </span>

      <UrlImport onDone={onImported} />

      <div className="feed-mode-actions">
        {filterLabel && <span className="sn-filter-summary">{filterLabel}</span>}
        <button
          type="button"
          className={`sn-filter-toggle${filtersOpen ? ' active' : ''}`}
          aria-expanded={filtersOpen}
          aria-controls="feed-filter-panel"
          onClick={onOpenFilters}
        >
          筛选{activeFilterCount > 0 && <span className="num">{activeFilterCount}</span>}
        </button>
      </div>

      <span className="flash-count num feed-scope" title="时间窗语义以后端 TimeRange 为准；收藏数取自 /api/favorites（上限 1000 条）">
        {scopeLabel} {total} 篇 · 第 {page}/{totalPages} 页 · 收藏 ≤{favoriteCount}
        {loadingPage ? ' · 翻页中' : ''}
      </span>
    </div>
  );
}

export interface FeedFilterPanelProps {
  channel: string;
  onChannelChange: (channel: string) => void;
  total: number;
  categoryCounts: Record<string, number>;
  intelDomain: string;
  onIntelDomainChange: (domain: string) => void;
  intelDomainCounts: Record<string, number>;
  onClose: () => void;
}

export function FeedFilterPanel({ channel, onChannelChange, total, categoryCounts, intelDomain, onIntelDomainChange, intelDomainCounts, onClose }: FeedFilterPanelProps) {
  const activeDomain = intelDomain || 'all';
  return (
    <section className="sn-filter-panel" id="feed-filter-panel" aria-label="资讯筛选">
      <div className="sn-filter-panel-head">
        <div><strong>筛选资讯</strong><span>频道与归域可组合使用</span></div>
        <button type="button" className="sn-filter-done" onClick={onClose}>完成</button>
      </div>
      <div className="sn-filter-section">
        <span className="sn-filter-label">频道</span>
        <div className="sn-filter-chips">
          {CHANNEL_DEFS.map(ch => {
            const n = ch.id === 'all' ? total : categoryCounts[ch.id] ?? 0;
            return (
              <button
                key={ch.id}
                type="button"
                className={`chip${channel === ch.id ? ' active' : ''}`}
                style={{ '--sn-dot': ch.color } as CSSProperties}
                aria-pressed={channel === ch.id}
                onClick={() => onChannelChange(ch.id)}
              >
                <i aria-hidden="true" />{ch.label}{n > 0 && <span className="num">{n}</span>}
              </button>
            );
          })}
        </div>
      </div>
      <div className="sn-filter-section">
        <span className="sn-filter-label">归域</span>
        <div className="sn-filter-chips">
          {INTEL_DOMAIN_DEFS.map(d => {
            const n = d.id === 'all' ? total : intelDomainCounts[d.id] ?? 0;
            return (
              <button
                key={d.id}
                type="button"
                className={`chip${activeDomain === d.id ? ' active' : ''}`}
                style={{ '--sn-dot': d.color } as CSSProperties}
                title={d.hint}
                aria-pressed={activeDomain === d.id}
                onClick={() => onIntelDomainChange(d.id === 'all' ? '' : d.id)}
              >
                <i aria-hidden="true" />{d.label}{n > 0 && <span className="num">{n}</span>}
              </button>
            );
          })}
        </div>
      </div>
      <div className="sn-filter-links">
        <Link to="/secnews/pipeline">采集管道</Link>
        <Link to="/history">历史资讯</Link>
      </div>
    </section>
  );
}
