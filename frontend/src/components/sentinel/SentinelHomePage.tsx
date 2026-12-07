/**
 * SentinelHomePage — 哨兵终端 · 资料层首页 (容器)
 *
 * B4 (2026-11-18) 绞杀者拆分: 原 808 行单文件按区块拆为 feed/ 下 7 个文件
 * (feedModel / FeedAtoms / UrlImport / FeedControls / FeedStates /
 *  FeedMustRead / FeedStream), 本文件只保留状态、取数与区块组合;
 * DOM / class / data-testid 与拆分前逐字一致 (页面测试原样复用)。
 *
 * 刷新节奏契约 (cadence 修正批, 2026-09-10): 后端按 settings 间隔跑 collect_all,
 * 一轮结束发一次 collect_done; SSE 路径绝不触发采集, 否则 "采集 → collect_done →
 * POST /api/refresh → 再采集" 会形成自激循环 (owner 反馈"刷新频率过高"的根因)。
 * B4 起右栏质量门禁与精选走 useQuery, collect_done 经 bindInvalidateOn('feed:')
 * 以 10s 节流整域失效; 主列 (useHotspotData) 保持 3s 防抖合并重拉。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { SSE_EVENTS, useRealtimeInvalidation } from '../../hooks/realtime';
import { bindInvalidateOn, invalidate, useQuery } from '../../hooks/useQuery';
import { usePoll } from '../../hooks/usePoll';
import { useHotspotData } from '../../hooks/useHotspotData';
import { useFavorites } from '../../hooks/useFavorites';
import { useReactions } from '../../hooks/useReactions';
import { HotspotItem, plainSummary } from '../../types';
import { trackInterest } from '../../lib/interest';
import { getQualitySummary, getNewsAlertUnread } from '../../api/secnews';
import { getMetric, getRefreshIntervalSetting, type MetricPayload } from '../../api/shared';
import { useReactionAction } from './ReactionButtons';
import { SentinelShell } from '../../shell/AppShell';
import { usePipeReloadOnSse } from '../../shell/pipe';
import { RailWithPipe } from './SentinelHomeAux';
import { IntelQueuePanel } from '../v1/panels/IntelQueuePanel';
import { AiPushTrack } from './ai-push/AiPushTrack';
import { FeedToolbar, FeedFilterPanel } from './feed/FeedControls';
import { FeedErrorPanel, FeedEmptyPanel, FeedSkeleton } from './feed/FeedStates';
import { FeedMustRead } from './feed/FeedMustRead';
import { DigestCard } from './feed/DigestCard';
import { FeedRegRadar, FeedRadarOverview } from './feed/FeedRadar';
import { FeedQueue, FeedRead } from './feed/FeedStream';
import type { FeedRowBinding } from './feed/FeedAtoms';
import {
  CHANNEL_DEFS, DEFAULT_COLLECT_MINUTES, INTEL_DOMAIN_DEFS, KEYWORD_DEBOUNCE_MS, SIDE_RELOAD_GATE_MS,
  type QualitySummaryRaw,
} from './feed/feedModel';
import './sentinel.css';

export function SentinelHomePage() {
  // DEV-0484: 阅读模式四档 (全量/精选/深度/告警) 已清理 — 与今日闭环进度逻辑重复,
  // owner 裁决保留闭环; 资讯流恒为全量 feed, 告警判断转后端 AI 执行链。
  const [channel, setChannel] = useState('all');
  const [timeRange, setTimeRange] = useState('24h');
  // C-4 (v0.9.0 R2): 默认「只看安全」= 安全四域 IN (排除 other); 偏好持久化, 可一键关闭
  const [securityOnly, setSecurityOnly] = useState<boolean>(() => {
    try { return localStorage.getItem('hotspot.security_only') !== '0'; } catch { return true; }
  });
  const toggleSecurityOnly = useCallback(() => {
    setSecurityOnly(prev => {
      const next = !prev;
      try { localStorage.setItem('hotspot.security_only', next ? '1' : '0'); } catch { /* 隐私模式忽略 */ }
      return next;
    });
  }, []);
  const [filtersOpen, setFiltersOpen] = useState(false);
  // v0.8.10 P1: 归域筛选 ('' = 全部域); 与 channel 正交
  const [intelDomain, setIntelDomain] = useState('');

  // 搜索框受控值 (即时反馈) 与实际下发给 hook 的防抖值
  const [keywordInput, setKeywordInput] = useState('');
  const [keyword, setKeyword] = useState('');

  const [collectMinutes, setCollectMinutes] = useState<number>(DEFAULT_COLLECT_MINUTES);

  const reloadPipe = usePipeReloadOnSse();

  // ── 资料层主数据: 全文搜索 + 时间窗 + cursor 分页统一由 hook 负责 ──
  const {
    items, total, categoryCounts, loading, loadingPage, error,
    hasMore, page, pageSize, totalPages, setPage, refresh, refetch,
    latestIngestionCount, latestIngestionAt, interestDomains, intelDomainCounts,
  } = useHotspotData(channel, timeRange, keyword, undefined, intelDomain, securityOnly);

  // C-4: 首屏安全四域占比 = (全部 - other) ÷ 全部 (口径与后端 intel_domain_counts 同源)
  const securityRatio = useMemo(() => {
    const totalDomains = Object.values(intelDomainCounts || {}).reduce((a, b) => a + b, 0);
    if (!totalDomains) return null;
    const other = (intelDomainCounts || {}).other ?? 0;
    return (totalDomains - other) / totalDomains;
  }, [intelDomainCounts]);

  // ── 收藏: 模块级单例 store, 乐观更新 + 失败回滚 ──
  const { count: favoriteCount, isFavorite, toggleFavorite } = useFavorites();
  // DEV-0311: 赞/踩 (available=false 时隐藏按钮组, 不渲染死键)
  const { reactionOf, available: reactionsAvailable } = useReactions();

  useEffect(() => {
    if (keywordInput === keyword) return;
    const t = window.setTimeout(() => setKeyword(keywordInput), KEYWORD_DEBOUNCE_MS);
    return () => window.clearTimeout(t);
  }, [keywordInput, keyword]);

  // 右栏质量门禁 (R-13: 待办域退役, 右栏只剩质量门禁): 缓存 + 20 分钟内不重复拉取
  const qualityQuery = useQuery<QualitySummaryRaw>(
    'feed:quality',
    () => getQualitySummary<QualitySummaryRaw>(),
  );
  const quality = qualityQuery.data ?? null;

  // SSE 整域失效: 右栏质量门禁, 10s 节流兜底重连回放多条 collect_done
  useEffect(
    () => bindInvalidateOn(SSE_EVENTS.COLLECT_DONE, 'feed:', { throttleMs: SIDE_RELOAD_GATE_MS }),
    [],
  );

  // 真实采集间隔 (分钟): 供页脚 / 空态文案, 与 /settings 里的选择保持一致
  useEffect(() => {
    let alive = true;
    getRefreshIntervalSetting()
      .then(d => {
        if (alive && d && typeof d.interval_minutes === 'number' && d.interval_minutes > 0) {
          setCollectMinutes(d.interval_minutes);
        }
      })
      .catch(() => { /* 接口不可达时保留默认值展示 */ });
    return () => { alive = false; };
  }, []);

  // 告警未读徽标 (scope=news 4 规则域): 挂载拉一次 + SSE news_alert 刷新
  const [newsUnread, setNewsUnread] = useState(0);
  const reloadNewsUnread = useCallback(() => {
    getNewsAlertUnread()
      .then(d => setNewsUnread(d.count))
      .catch(() => { /* 接口不可达时保留现值 */ });
  }, []);
  useEffect(() => { reloadNewsUnread(); }, [reloadNewsUnread]);

  // SSE: 只响应 collect_done (一轮采集只发一次)。其余事件与资料层无关, 不刷页面。
  // 心跳条: usePipeReloadOnSse 内部自带 10s 节流 + mountedReload 优先 (DEV-0167)
  // 主列: 3s 合并 (重连回放可能连发多条 collect_done), 避免翻页缓存被反复清空
  useRealtimeInvalidation([
    { types: SSE_EVENTS.COLLECT_DONE, handler: () => reloadPipe() },
    { types: SSE_EVENTS.COLLECT_DONE, handler: () => void refetch(), debounceMs: 3000 },
    { types: SSE_EVENTS.NEWS_ALERT, handler: reloadNewsUnread },
  ]);

  const [lead, secondaries] = useMemo(
    () => [items[0] ?? null, items.slice(1, 3)],
    [items],
  );

  // ── R-15 三段递进: 今日必读 (评分 Top3) → 待读 (未打开) → 已读 (本次会话打开过) ──
  // 已读仅为会话内真实阅读动作, 不落库、不造数; 刷新页面回到待读。
  const [readIds, setReadIds] = useState<string[]>([]);
  const markRead = useCallback((id: string) => {
    setReadIds(prev => (prev.includes(id) ? prev : [...prev, id]));
  }, []);
  const readSet = useMemo(() => new Set(readIds), [readIds]);
  const flashes = useMemo(() => items.slice(3), [items]);
  const toRead = useMemo(() => flashes.filter(i => !readSet.has(i.id)), [flashes, readSet]);
  const readItems = useMemo(() => flashes.filter(i => readSet.has(i.id)), [flashes, readSet]);

  // 「今日收录」口径: 后端 time_range=24h 即"今日 00:00 起"; 换频道/放宽时间窗/搜索后
  // total 已不是当日语义, 改标「范围内 / 匹配」, 心跳条该格回退为 '…' 避免误导。
  const isTodayScope = channel === 'all' && timeRange === '24h' && !keyword && !intelDomain;
  // B-1: 今日收录统一走口径注册表 (today_intake: Asia/Shanghai 自然日 + 排除回退/隐藏),
  // 不再用列表 total —— time_range=24h 不含排除项, 与侧栏/工作台口径不一致。
  const [todayMetric, setTodayMetric] = useState<number | null>(null);
  useEffect(() => {
    if (!isTodayScope) { setTodayMetric(null); return; }
    let alive = true;
    getMetric<MetricPayload>('today_intake')
      .then(d => { if (alive && typeof d.value === 'number') setTodayMetric(d.value); })
      .catch(() => { if (alive) setTodayMetric(null); });
    return () => { alive = false; };
  }, [isTodayScope]);
  const todayCount = todayMetric ?? total;

  // 今日一句话摘要条: 从头条 summary 抽首句 (真实数据, 无摘要时回退为收录计数)
  const todayLine = useMemo(() => {
    if (!lead) return null;
    const s = plainSummary(lead.summary);
    const first = s ? (s.split(/(?<=[。！？!?])/)[0] || s).trim() : '';
    return first ? first.slice(0, 120) : `今日收录 ${todayCount} 篇 · 头条「${lead.title}」`;
  }, [lead, todayCount]);

  const scopeLabel = keyword ? '匹配' : isTodayScope ? '今日收录' : '范围内';
  const ingestedForHeader = isTodayScope ? todayCount : null;

  const star = useCallback((item: HotspotItem) => {
    // DEV-0314: 收藏动作入兴趣信号 (favorite 权重 3.0 此前完全闲置); 取消收藏无对应信号型
    if (!isFavorite(item.id)) trackInterest(item.id, 'favorite');
    void toggleFavorite(item);
  }, [toggleFavorite, isFavorite]);
  const doReact = useReactionAction();

  const goPrev = useCallback(() => setPage(page - 1), [page, setPage]);
  const goNext = useCallback(() => setPage(page + 1), [page, setPage]);

  const binding = useMemo<FeedRowBinding>(() => ({
    interestDomains,
    isFavorite,
    onStar: star,
    reactionOf,
    onReact: doReact,
    showReactions: reactionsAvailable,
  }), [interestDomains, isFavorite, star, reactionOf, doReact, reactionsAvailable]);

  const collectNow = useCallback(async () => {
    await refresh();
    qualityQuery.refetch();
    reloadPipe();
  }, [refresh, qualityQuery, reloadPipe]);

  const channelLabel = CHANNEL_DEFS.find(item => item.id === channel)?.label ?? channel;
  const domainLabel = INTEL_DOMAIN_DEFS.find(item => item.id === intelDomain)?.label ?? intelDomain;
  const filterLabel = [channel !== 'all' ? channelLabel : '', intelDomain ? domainLabel : ''].filter(Boolean).join(' · ');
  const activeFilterCount = Number(channel !== 'all') + Number(Boolean(intelDomain));

  // V9-B3: 资讯页轮询 — 按采集间隔定时做「只读重拉」(refetch + invalidate + reloadPipe),
  // 绝不触发 POST /api/refresh (DEV-0167 自激禁令)。
  // D-2 (DEV-0515): 改用 usePoll — 隐藏标签页停止轮询, intervalMs 变化重建定时器;
  // fnRef 让 fn 闭包始终最新, 不需要 readRefreshRef 手工保活。
  const feedRef = useRef<HTMLElement>(null);
  const scrollToFeed = useCallback(() => {
    feedRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, []);
  usePoll(() => {
    void refetch();
    invalidate('feed:');
    reloadPipe();
  }, Math.max(collectMinutes, 1) * 60_000);

  // DEV-0487: 筛选 + 检索两行 controlbar 合并为顶栏工具组 (壳 toolbar 插槽)
  return (
    <SentinelShell
      layer="data"
      ingested={ingestedForHeader}
      toolbar={
        <FeedToolbar
          onOpenFilters={() => setFiltersOpen(open => !open)}
          filtersOpen={filtersOpen}
          activeFilterCount={activeFilterCount}
          filterLabel={filterLabel}
          keywordInput={keywordInput}
          onKeywordInput={setKeywordInput}
          onClearKeyword={() => { setKeywordInput(''); setKeyword(''); }}
          timeRange={timeRange}
          onTimeRangeChange={setTimeRange}
          onImported={() => { void refetch(); }}
        />
      }
    >
      {filtersOpen && (
        <FeedFilterPanel
          channel={channel}
          onChannelChange={setChannel}
          total={total}
          categoryCounts={categoryCounts}
          intelDomain={intelDomain}
          onIntelDomainChange={setIntelDomain}
          intelDomainCounts={intelDomainCounts}
          onClose={() => setFiltersOpen(false)}
        />
      )}

      <div className="sn-home-intro">
        <div className="sn-home-title">
          <h1>资讯雷达</h1>
          <p>从可信信号到可执行判断，持续跟踪安全态势。</p>
        </div>
        {/* ===== V9-B3 雷达带: 今日闭环 + 信号/雷达双卡 + 监管雷达 =====
            (DEV-0486: 采集源异常悬浮条已删 — 侧栏管道心跳卡已有持续提示)
            (DEV-0488: scope 计数自顶栏迁入闭环行「05 输出」右侧, owner 标注裁决) */}
        <FeedRadarOverview
          lead={lead}
          unread={newsUnread}
          onJump={scrollToFeed}
          scope={{ label: scopeLabel, total, page, totalPages, favoriteCount, loadingPage }}
        />
        <FeedRegRadar
          onFilterCompliance={() => {
            setIntelDomain('compliance_regulatory');
            scrollToFeed();
          }}
        />

        {/* ===== 今日一句话摘要条 (R-15): 内容取自头条 summary, 不硬编码 ===== */}
        {!loading && !error && todayLine && (
          <div className="sn-oneline" data-testid="today-oneline" role="status">
            <span className="sn-oneline-k" aria-hidden="true">今日一句话</span>
            <p className="sn-oneline-v" title={todayLine}>{todayLine}</p>
            {lead && <span className="sn-oneline-src num">{lead.source}</span>}
          </div>
        )}
      </div>

      {/* ===== 主布局 ===== */}
      <div className="layout">
        <main className="maincol" ref={feedRef}>
          {/* C-1 (v0.9.0 R2 / D5): 官方每日简报卡从旧 /secnews/feed 迁入 (能力不丢失) */}
          <DigestCard />
          {/* C-4 (v0.9.0 R2): 只看安全开关 (默认开, 持久化) + 首屏安全四域占比 */}
          <div className="flex items-center gap-2 mb-2" data-testid="security-scope-bar">
            <button
              type="button"
              role="switch"
              aria-checked={securityOnly}
              onClick={toggleSecurityOnly}
              data-testid="security-only-toggle"
              className="text-xs px-2 py-0.5 rounded border"
              style={{
                borderColor: securityOnly ? 'color-mix(in srgb, var(--color-success) 45%, transparent)' : 'var(--border-color)',
                color: securityOnly ? 'var(--color-success)' : 'var(--text-muted)',
                background: 'transparent',
              }}
            >
              只看安全
            </button>
            {securityRatio != null && (
              <span className="text-xs num" style={{ color: 'var(--text-muted)' }} data-testid="security-ratio">
                安全四域 {Math.round(securityRatio * 100)}%
              </span>
            )}
          </div>
          {loading ? (
            <FeedSkeleton />
          ) : error ? (
            <FeedErrorPanel error={error} onRetry={() => void refetch()} />
          ) : items.length === 0 ? (
            <FeedEmptyPanel keyword={keyword} collectMinutes={collectMinutes} onCollect={collectNow} />
          ) : (
            <>
              {/* ① 今日必读 — 评分最高的头条 + 次级重点 */}
              <FeedMustRead lead={lead} secondaries={secondaries} itemsCount={items.length} binding={binding} />

              {/* ② 待读 + 游标分页 */}
              <FeedQueue
                toRead={toRead}
                binding={binding}
                onOpen={markRead}
                page={page}
                totalPages={totalPages}
                total={total}
                hasMore={hasMore}
                loadingPage={loadingPage}
                itemsCount={items.length}
                latestIngestionCount={latestIngestionCount}
                latestIngestionAt={latestIngestionAt}
                onPrev={goPrev}
                onNext={goNext}
              />

              {/* ③ 已读 — 仅本次会话真实打开过的条目, 无数据时整段不渲染 */}
              {readItems.length > 0 && (
                <FeedRead items={readItems} binding={binding} onOpen={markRead} />
              )}
            </>
          )}
        </main>

        {/* 右栏 */}
        <aside className="rail">
          {/* B4 (v0.8.11): AI 推手轨 — 抽取轻量条 + 最新行动计划卡 (可折叠, 不打扰主 feed) */}
          <AiPushTrack />
          {/* v0.8.10 P2: 情报待确认 (与 intelDomain 筛选联动) */}
          <IntelQueuePanel intelDomain={intelDomain} />
          <RailWithPipe quality={quality} />
        </aside>
      </div>

      {/* v0.9.0 B-6: 受管信号面板下线 (v1_signals 已停写, /api/v1/signals 前端零调用) */}

      {/* 页脚状态行 */}
      <footer className="endnote">
        <span>SECNEWS EDITORIAL DESK · 资料层</span>
        <span>本地运行 · 无云端依赖</span>
        <span>SSE 已连接 · 每 {collectMinutes} 分钟自动采集 · 采集完成即刷新</span>
        <span>{scopeLabel} {isTodayScope ? todayCount : total} 篇 · 每页 {pageSize}</span>
      </footer>
    </SentinelShell>
  );
}

export default SentinelHomePage;