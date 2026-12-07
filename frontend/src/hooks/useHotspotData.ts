import { useState, useEffect, useCallback, useRef } from 'react';
import { HotspotItem } from '../types';
import { listHotspots, triggerRefresh } from '../api/hotspots';

// Phase 38: 页大小可调 (100/200), 居中显示在网格尾部
// 上限来自后端 Query(50, ge=1, le=200) —— 300/400 会被 API 拒 422。
// D-2 (DEV-0515): 新增 50 档并设为默认, 与后端 /api/hotspots 默认 limit=50 对齐。
export const PAGE_SIZE_OPTIONS = [50, 100, 200] as const;
export type PageSize = (typeof PAGE_SIZE_OPTIONS)[number];

interface PageData {
  items: HotspotItem[];
  nextCursor: string | null;
}

interface UseHotspotDataReturn {
  items: HotspotItem[];
  total: number;
  categoryCounts: Record<string, number>;
  loading: boolean;
  loadingPage: boolean;
  error: string | null;
  lastUpdated: string | null;
  hasMore: boolean;
  // Phase 38: 分页状态
  page: number;
  pageSize: number;
  totalPages: number;
  setPage: (p: number) => void;
  setPageSize: (s: number) => void;
  /** 手动采集: POST /api/refresh 同步跑一轮 run_once() 再重拉第 1 页。仅供用户显式点击。 */
  refresh: () => Promise<void>;
  /** 只读重拉第 1 页 (清缓存, 不触发后端采集)。SSE collect_done / 错误重试 / 导入后用它。 */
  refetch: () => Promise<void>;
  // Phase 39: 最近一轮 run_once() 的产出 (供 Header "新增 X 条" 显示)
  latestIngestionCount: number;
  latestIngestionAt: string | null;
  /** DEV-0176 T0.4: 本次排序加权所用的兴趣域 (来自响应 interest_domains; 空数组 = 无画像) */
  interestDomains: string[];
  /** v0.8.10 P1: 当前时间窗下各归域条数 (5 枚举恒存在; 供首页域 chips 计数) */
  intelDomainCounts: Record<string, number>;
}

/**
 * Phase 38: cursor 缓存 + 页大小可调
 *
 * - 每页数据 (items + nextCursor) 缓存在 `pageData[page]`
 * - 翻页时优先用缓存, 没有再按 cursor 拉取
 * - 切换 pageSize / 分类 / 时间窗 / 关键词 → 重置到第 1 页, 缓存清空
 * - 翻页用 pageDataRef (ref) 拿最新缓存, 避免闭包陷阱
 */
export function useHotspotData(
  category: string,
  timeRange: string,
  keyword: string,
  source?: string,  // v1.9.1: 来源精确筛选 (点击条目来源触发)
  intelDomain?: string,  // v0.8.10 P1: 归域筛选 ('' / 'all' = 不筛)
  securityOnly?: boolean,  // C-4 (v0.9.0 R2): 只看安全 (四域 IN, 排除 other)
): UseHotspotDataReturn {
  // D-2 (DEV-0515): 默认页 100→50 — 长列表首屏渲染量减半, 后端默认亦 50 (le=200)
  const [pageSize, _setPageSize] = useState<number>(50);
  const [page, _setPage] = useState<number>(1);
  const [pageData, setPageData] = useState<Record<number, PageData>>({});
  const [total, setTotal] = useState(0);
  const [categoryCounts, setCategoryCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [loadingPage, setLoadingPage] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  // Phase 39: 最新一轮 run_once() 的产出
  const [latestIngestionCount, setLatestIngestionCount] = useState(0);
  const [latestIngestionAt, setLatestIngestionAt] = useState<string | null>(null);
  // DEV-0176 T0.4: 本次排序加权的兴趣域 (空数组 = 无画像)
  const [interestDomains, setInterestDomains] = useState<string[]>([]);
  // v0.8.10 P1: 各归域条数 (响应 intel_domain_counts)
  const [intelDomainCounts, setIntelDomainCounts] = useState<Record<string, number>>({});
  const abortRef = useRef<AbortController | null>(null);

  // 同步缓存到 ref, 让 fetchPage 闭包能拿到最新的 page-1 数据
  const pageDataRef = useRef<Record<number, PageData>>({});
  // P0.2: 同步更新 ref, 不再用 useEffect (避免额外渲染)
  // 每次 pageData 变化时立即同步到 ref, 供 fetchPage 读取最新缓存
  pageDataRef.current = pageData;

  // P0.2: fetchPage ref — 让 useEffect 依赖只读 page, 不依赖 fetchPage 引用
  // 这样 fetchPage 重建 (因筛选变化) 不会触发 page effect 重新执行
  const fetchPageRef = useRef<(p: number) => Promise<void>>(async () => {});

  const fetchPage = useCallback(
    async (targetPage: number) => {
      // 解析 cursor: page 1 → null, page N>1 → pageData[N-1].nextCursor
      let cursor: string | null = null;
      if (targetPage > 1) {
        const prev = pageDataRef.current[targetPage - 1];
        if (!prev) {
          // 缺少 page N-1 的 cursor, 无法直接跳到 page N, 自动回退到 page 1
          _setPage(1);
          return;
        }
        cursor = prev.nextCursor;
      }

      // page 1: 取消前一个 first-page 请求
      if (targetPage === 1 && abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      if (targetPage === 1) abortRef.current = controller;

      if (targetPage === 1) setLoading(true);
      else setLoadingPage(true);
      setError(null);

      try {
        // Batch 5: /api/hotspots 调用面收敛到 api/hotspots.listHotspots
        // (query 构建移入客户端; undefined 参数自动跳过, 与原条件 set 等价)
        const data = await listHotspots(
          {
            category,
            time_range: timeRange,
            limit: pageSize,
            keyword: keyword || undefined,
            cursor: cursor || undefined,
            source: source || undefined,
            intel_domain: intelDomain || undefined,
            security_only: securityOnly || undefined,
          },
          { signal: controller.signal },
        );
        setPageData(prev => ({
          ...prev,
          [targetPage]: {
            items: data.items || [],
            nextCursor: data.next_cursor,
          },
        }));
        if (targetPage === 1) {
          setTotal(data.total || 0);
          setCategoryCounts(data.category_counts || {});
          setInterestDomains(data.interest_domains || []);
          setIntelDomainCounts(data.intel_domain_counts || {});
          setLastUpdated(data.fetched_at);
          // Phase 39: 最新一轮 run_once() 的产出
          setLatestIngestionCount(data.latest_ingestion_count ?? 0);
          setLatestIngestionAt(data.latest_ingestion_at ?? null);
        }
      } catch (err: any) {
        if (err.name === 'AbortError') return;
        setError(err.message || '数据加载失败');
      } finally {
        if (targetPage === 1) setLoading(false);
        else setLoadingPage(false);
      }
    },
    [category, timeRange, keyword, source, intelDomain, securityOnly, pageSize]
  );

  // P0.2: 同步 fetchPage 到 ref (每次渲染都更新, 无需 effect)
  fetchPageRef.current = fetchPage;

  // P0.2: 首次挂载标志 — 避免筛选 effect 和 page effect 在首次都触发 fetch
  const isFirstMountRef = useRef(true);

  // 切换分类 / 时间窗 / 关键词 / 来源 / 归域 / 只看安全 / 页大小 → 重置到第 1 页, 清空缓存, 显式 fetch
  // P0.2: 不再依赖 useEffect [pageData] 触发, 而是显式调用 fetchPageRef
  useEffect(() => {
    // 首次挂载跳过: page effect 会处理首次 fetchPage(1)
    if (isFirstMountRef.current) {
      isFirstMountRef.current = false;
      return;
    }
    setPageData({});
    _setPage(1);
    // P0.2: 显式触发第 1 页请求 (因为 page 可能没变, useEffect [page] 不会触发)
    fetchPageRef.current(1);
  }, [category, timeRange, keyword, source, intelDomain, securityOnly, pageSize]);

  // P0.2 修复: useEffect 依赖只保留 [page]
  // - 用 pageDataRef.current 读缓存 (不触发 effect)
  // - 用 fetchPageRef.current 调用 (fetchPage 重建不触发 effect)
  // 修复前: [page, pageData, fetchPage] → 每次 setPageData/fetchPage 重建都触发
  // 注意: 首次挂载时 page=1, pageDataRef.current[1] 为空, 会触发 fetchPage(1)
  useEffect(() => {
    if (pageDataRef.current[page]) return;
    fetchPageRef.current(page);
  }, [page]);

  const setPage = useCallback((p: number) => {
    if (!Number.isFinite(p) || p < 1) return;
    _setPage(Math.floor(p));
  }, []);

  const setPageSize = useCallback((s: number) => {
    if (!PAGE_SIZE_OPTIONS.includes(s as PageSize)) return;
    _setPageSize(s);
  }, []);

  const currentEntry = pageData[page];
  const items = currentEntry?.items || [];
  const hasMore = currentEntry?.nextCursor != null;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const refetch = useCallback(async () => {
    setPageData({});
    _setPage(1);
    await fetchPageRef.current(1);
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // triggerRefresh = POST /api/refresh 触发采集 (DEV-0167: 与 refetch 只读语义严格区分)
      const r = await triggerRefresh();
      if (!r?.ok) {
        console.warn('refresh endpoint returned error:', r?.error);
      }
    } catch (e) {
      console.error('refresh network error:', e);
    }
    await refetch();
  }, [refetch]);

  return {
    items,
    total,
    categoryCounts,
    loading,
    loadingPage,
    error,
    lastUpdated,
    hasMore,
    page,
    pageSize,
    totalPages,
    setPage,
    setPageSize,
    refresh,
    refetch,
    // Phase 39
    latestIngestionCount,
    latestIngestionAt,
    // DEV-0176 T0.4
    interestDomains,
    // v0.8.10 P1
    intelDomainCounts,
  };
}
