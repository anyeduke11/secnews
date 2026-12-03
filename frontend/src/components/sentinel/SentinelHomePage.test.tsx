/**
 * SentinelHomePage — 哨兵终端首页测试
 *
 * 测试意图 (Rule 9):
 * - 首页骨架契约: 品牌/管道心跳/四态阅读模式/频道 chips 必须常驻 (设计稿结构)
 * - 真实数据驱动: 头条与快讯来自 /api/hotspots; 管道统计来自 /api/sources/health
 *   (避免首页退化为静态示意稿)
 * - 频道切换 → 重新以对应 category 拉取
 * - 报纸版移植的四项能力: 全文搜索 keyword / 时间窗 time_range / cursor 分页 / 收藏加星
 * - 空数据 → 空态面板 (含手动采集入口), 不白屏
 *
 * 全部网络请求由 mock fetch 承接 (含 /api/favorites), 测试内不发真实请求。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { __resetQueryCache } from '../../hooks/useQuery';

// Mock EventSource (useSSE 依赖)
class MockEventSource {
  url: string;
  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  constructor(url: string) { this.url = url; }
  close() {}
}

const nowIso = () => new Date().toISOString();

/** fetch mock 接受的响应体形状 (next_cursor 可为 cursor 字符串或 null) */
interface FixtureBody {
  version: string;
  total: number;
  time_range: string;
  category: string;
  keyword: string;
  items: {
    id: string; title: string; summary: string; source: string;
    url: string; category: string; published_at: string; score: number;
  }[];
  next_cursor: string | null;
  category_counts: Record<string, number>;
  fetched_at: string;
  latest_ingestion_count: number;
  latest_ingestion_at: string;
}

const HOTSPOT_FIXTURE: FixtureBody = {
  version: 'test',
  total: 5,
  time_range: '24h',
  category: 'all',
  keyword: '',
  items: [
    { id: 'h1', title: '企业自建大模型网关曝出未授权访问风险', summary: 'RAG 应用直接挂在内网索引上。', source: 'The Hacker News', url: 'https://example.com/1', category: 'ai_security', published_at: nowIso(), score: 88 },
    { id: 'h2', title: '次级重点条目一', summary: '', source: 'FreeBuf', url: 'https://example.com/2', category: 'security', published_at: nowIso(), score: 70 },
    { id: 'h3', title: '次级重点条目二', summary: '', source: '奇安信威胁情报', url: 'https://example.com/2b', category: 'security', published_at: nowIso(), score: 66 },
    { id: 'h4', title: '广泛使用的 PDF 解析库存在内存越界缺陷', summary: '影响范围初判覆盖 2.x 全系版本。', source: 'BleepingComputer', url: 'https://example.com/4', category: 'security', published_at: nowIso(), score: 95 },
    { id: 'h5', title: '常规快讯条目', summary: '', source: 'HN', url: 'https://example.com/5', category: 'tech', published_at: nowIso(), score: 55 },
  ],
  // 默认无 next_cursor → 单页; 分页用例用 PAGING_FIXTURE 覆盖
  next_cursor: null,
  category_counts: { security: 3, tech: 1 },
  fetched_at: nowIso(),
  latest_ingestion_count: 12,
  latest_ingestion_at: nowIso(),
};

/** 游标分页专用: total > pageSize(100) → totalPages=2 且首屏带 next_cursor */
const PAGING_FIXTURE: FixtureBody = { ...HOTSPOT_FIXTURE, total: 140, next_cursor: 'CURSOR_PAGE_1' };

/**
 * V9-B3 监管雷达专用条目 (GET /api/hotspots?intel_domain=compliance_regulatory&time_range=7d&limit=3):
 * 标题刻意与主列数据集不同 — 雷达卡与资讯流各自可被精确断言。
 */
const REG_FIXTURE: FixtureBody = {
  ...HOTSPOT_FIXTURE,
  total: 2,
  category_counts: {},
  next_cursor: null,
  items: [
    { id: 'rg1', title: '监管条目一：数据出境安全评估办法修订', summary: '新增重要数据识别指引。', source: '网信办', url: 'https://example.com/r1', category: 'security', published_at: nowIso(), score: 60 },
    { id: 'rg2', title: '监管条目二：关基运营者合规检查通知', summary: '', source: '公安部', url: 'https://example.com/r2', category: 'security', published_at: nowIso(), score: 55 },
  ],
};

/** 精选视图 (P2 2026-09-27): GET /api/hotspots/picked 返回, pick_score DESC */
const PICKED_FIXTURE = {
  count: 2,
  items: [
    { id: 'pk1', title: '精选条目一', url: 'https://example.com/p1', source: 'FreeBuf', category: 'security', summary: '长文摘要', quality_score: 88, pick_score: 92.5, published_at: nowIso(), fetched_at: nowIso() },
    { id: 'pk2', title: '精选条目二', url: 'https://example.com/p2', source: 'HN', category: 'tech', summary: '', quality_score: 80, pick_score: 85.1, published_at: nowIso(), fetched_at: nowIso() },
  ],
};

const SOURCES_FIXTURE = {
  version: 'test',
  sources: [
    { category: 'security', source_name: 'FreeBuf', status: 'active', total_items: 120, last_seen_at: nowIso() },
    { category: 'security', source_name: 'Krebs', status: 'stale', total_items: 30, last_seen_at: nowIso() },
    { category: 'tech', source_name: 'HN', status: 'active', total_items: 200, last_seen_at: nowIso() },
  ],
  summary: { total: 3, active_count: 2, stale_count: 1, dead_count: 0 },
};

/** fetch 调用记录 (url + init) */
type FetchCall = [RequestInfo | URL, RequestInit | undefined];

function mockFetch(hotspotBody: FixtureBody = HOTSPOT_FIXTURE) {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method ?? 'GET').toUpperCase();
    if (url.startsWith('/api/hotspots/picked')) {
      // 精选视图 (P2 2026-09-27): 分支必须先于 /api/hotspots 前缀匹配
      return Promise.resolve({ ok: true, json: () => Promise.resolve(PICKED_FIXTURE) } as Response);
    }
    if (url.startsWith('/api/hotspots') && url.includes('intel_domain=compliance_regulatory')) {
      // V9-B3 监管雷达固定查询 (7d / limit=3): 独立条目集, 不与主列数据集串味
      return Promise.resolve({ ok: true, json: () => Promise.resolve(REG_FIXTURE) } as Response);
    }
    if (url.startsWith('/api/hotspots')) {
      // 第 2 页起返回不同条目, 用于验证 cursor 翻页真的换了数据集
      const hasCursor = url.includes('cursor=');
      const body: FixtureBody = hasCursor
        ? { ...hotspotBody, items: hotspotBody.items.map(i => ({ ...i, id: `${i.id}-p2`, title: `第二页 ${i.title}` })), next_cursor: null }
        : hotspotBody;
      return Promise.resolve({ ok: true, json: () => Promise.resolve(body) } as Response);
    }
    if (url === '/api/favorites' && method === 'POST') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'ok', created: true, item: {} }) } as Response);
    }
    if (url.startsWith('/api/favorites/') && method === 'DELETE') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'ok', hotspot_id: 'x', removed: true }) } as Response);
    }
    if (url.startsWith('/api/favorites')) {
      // GET /api/favorites?limit=1000 — 初始为空收藏
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ total: 0, items: [] }) } as Response);
    }
    if (url === '/api/interest/signals' && method === 'POST') {
      // DEV-0311 reaction 写入 (赞/踩); view 等埋点走 sendBeacon, 不落此处
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'ok' }) } as Response);
    }
    if (url.startsWith('/api/interest/reactions') && method === 'DELETE') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'ok', deleted: 1 }) } as Response);
    }
    if (url.startsWith('/api/interest/reactions')) {
      // GET /api/interest/reactions?days=90 — 初始无态度 (回读成功 → available=true, 按钮组可见)
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: {}, count: 0 }) } as Response);
    }
    if (url.startsWith('/api/kl/pipeline/stats')) {
      // 真实返回口径 (实测 2026-08-29): funnel + queue 三态
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        funnel: [
          { stage: 'kl:raw', count: 175 }, { stage: 'kl:refine', count: 0 },
          { stage: 'kl:link', count: 2 }, { stage: 'kl:structure', count: 0 },
          { stage: 'kl:publish', count: 3973 },
        ],
        queue: { pending: 0, running: 0, error: 2 },
      }) } as Response);
    }
    if (url.startsWith('/api/kl/import/url') && method === 'POST') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        id: 'imported-abc123', title: 'x', url: 'https://example.com/a',
      }) } as Response);
    }
    if (url.startsWith('/api/sources/health')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(SOURCES_FIXTURE) } as Response);
    }
    if (url.startsWith('/api/alerts/v2/unread-count')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ count: 0 }) } as Response);
    }
    if (url.startsWith('/api/alerts/v2')) {
      // 资讯告警列表 (P1 2026-09-27): alert 模式 NewsAlertList 消费
      return Promise.resolve({ ok: true, json: () => Promise.resolve({
        count: 1,
        items: [{ id: 7, rule_type: 'critical_vuln', title: '测试告警: Chrome 0day 在野利用', description: '需排查', severity: 'critical', source: 'FreeBuf', source_url: 'https://f.com/1', item_id: 'h9', status: 'unread', created_at: '2026-09-27T10:00:00' }],
      }) } as Response);
    }
    if (url.startsWith('/api/secnews/stats')) {
      // V9-B3 雷达卡: 今日新增 + 分类 Top (backend/services/secnews_dashboard.py)
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          new_today: 12,
          top_categories: [
            { category: 'security', cnt: 7 },
            { category: 'ai_security', cnt: 3 },
            { category: 'tech', cnt: 2 },
          ],
        }),
      } as Response);
    }
    if (url.startsWith('/api/digests')) {
      // V9-B3 闭环「输出」步: 简报列表 (后端 total = 截断后条数, 非全量)
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: [{ created_at: new Date().toISOString() }, { created_at: '2020-01-01T00:00:00Z' }],
          total: 2,
        }),
      } as Response);
    }
    if (url.startsWith('/api/quality/summary')) {
      // 真实结构: {summary: {gate: {pass, total, avg_deduction}}}
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ summary: {
        SchemaGate: { pass: 40, total: 40, avg_deduction: 0 },
        AuthorVerification: { pass: 30, total: 40, avg_deduction: 0.65 },
      } }) } as Response);
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

import { SentinelHomePage } from './SentinelHomePage';
import { resetFavoritesStore } from '../../hooks/useFavorites';
import { resetReactionsStore } from '../../hooks/useReactions';
import { ToastProvider } from '../../primitives/Toast';

/**
 * 资讯流主列取数 URL。排除 /api/hotspots/* 之外的子路径, 以及 V9-B3 监管雷达的固定查询
 * (compliance_regulatory · 7d · limit=3 — 区块经 useQuery 自取一份快照, 与主列加载/翻页/
 * 筛选口径无关; 计入会让「首条调用」与「调用次数」断言失真)。
 */
const hotspotCalls = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls
    .map(c => String(c[0]))
    .filter(u => u.startsWith('/api/hotspots') && !u.includes('intel_domain=compliance_regulatory'));

/** 指定端点 (精确匹配) + method 的调用记录 */
function callsWith(fetchMock: ReturnType<typeof mockFetch>, path: string, method: string): FetchCall[] {
  return (fetchMock.mock.calls as FetchCall[]).filter(
    c => c[0] === path && ((c[1]?.method ?? 'GET').toUpperCase() === method),
  );
}

/** useQuery 是模块级缓存 — B4 接入后每个用例前清空, 避免跨用例串数据 */
beforeEach(() => {
  __resetQueryCache();
});

describe('SentinelHomePage — 哨兵终端首页', () => {
  let fetchMock: ReturnType<typeof mockFetch>;
  let originalEventSource: typeof EventSource;

  beforeEach(() => {
    fetchMock = mockFetch();
    vi.stubGlobal('fetch', fetchMock);
    originalEventSource = globalThis.EventSource;
    (globalThis as any).EventSource = MockEventSource;
    try { localStorage.removeItem('hotspot-theme'); } catch {}
    // useFavorites / useReactions 是模块级单例 store — 每个用例前重置, 避免跨用例串状态
    resetFavoritesStore();
    resetReactionsStore();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    (globalThis as any).EventSource = originalEventSource;
    resetFavoritesStore();
    vi.restoreAllMocks();
  });

  const openFilters = () => fireEvent.click(screen.getByRole('button', { name: /^筛选/ }));

  it('渲染哨兵骨架: 品牌 + 管道心跳 + 四态模式 + 频道 chips', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);

    // 品牌
    expect(screen.getByText('SecNews')).toBeInTheDocument();
    // V9-B2: 管道心跳 = 侧栏底部系统卡 (原通栏 pressbar「PIPELINE LIVE」)
    expect(screen.getByText('采集管道 / PIPELINE')).toBeInTheDocument();
    // 四态阅读模式 (P1 2026-09-27 文案: brief=全量 / scan=精选)
    for (const label of ['全量', '精选', '深度', '告警']) {
      expect(screen.getByRole('button', { name: label })).toBeInTheDocument();
    }
    // 频道 chips 收进页内筛选面板, 默认不占首屏
    expect(screen.queryByRole('button', { name: /^全部/ })).toBeNull();
    openFilters();
    expect(screen.getByRole('button', { name: /^全部/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^网络安全/ })).toBeInTheDocument();

    // R-15: 快讯流重组为「待读」段 (今日必读 → 待读 → 已读 三段递进)
    await waitFor(() => expect(screen.getByText('待读')).toBeInTheDocument());
  });

  it('真实数据驱动: 头条来自 /api/hotspots, 管道统计来自 /api/sources/health', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);

    // 头条标题 (综合第一位, 不因告警抽取而降位)
    await waitFor(() => {
      expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('企业自建大模型网关曝出未授权访问风险');
    });
    // 管道统计: 源在线 2/3, 今日收录 5 篇
    await waitFor(() => {
      expect(screen.getByText('5 篇')).toBeInTheDocument();
    });
    expect(screen.getByText('2 / 3')).toBeInTheDocument();
    // 快讯计数 (hook 的 items.length + 页码口径)
    expect(screen.getByText(/PAGE 1 · 5 ITEMS/)).toBeInTheDocument();
  });

  it('alert 模式渲染真告警列表 NewsAlertList (P1 2026-09-27, 撤假告警)', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);

    await waitFor(() => {
      expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: '告警' }));
    // 真告警来自 /api/alerts/v2 (后端词表筛 + pi 复核落库), 不再是快讯池假条目
    await waitFor(() => {
      expect(screen.getByText('测试告警: Chrome 0day 在野利用')).toBeInTheDocument();
    });
    expect(screen.getByRole('tab', { name: '漏洞' })).toBeInTheDocument();
    // 前端假告警 (快讯池「高危」badge + 可展开 detail) 已物理撤除
    expect(screen.queryByText('高危')).toBeNull();
  });

  it('频道切换 → 以对应 category 重新拉取', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    openFilters();
    fireEvent.click(screen.getByRole('button', { name: /^网络安全/ }));
    await waitFor(() => {
      expect(hotspotCalls(fetchMock).some(c => c.includes('category=security'))).toBe(true);
    });
  });

  it('归域筛选 (v0.8.10 P1) → 以 intel_domain 重新拉取, 与 category 正交', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // 默认「全部域」: 不下发 intel_domain 参数
    expect(hotspotCalls(fetchMock)[0]).not.toContain('intel_domain=');

    openFilters();
    fireEvent.click(screen.getByRole('button', { name: /^漏洞/ }));
    await waitFor(() => {
      expect(hotspotCalls(fetchMock).some(c => c.includes('intel_domain=vulnerability'))).toBe(true);
    });
    // 正交性: 域筛选不改变 category 频道
    expect(hotspotCalls(fetchMock).at(-1)).toContain('category=all');
  });

  it('阅读模式四态切换 (data-mode 属性驱动版面密度)', async () => {
    const { container } = render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // jsdom 不计算 CSS, 断言 data-mode 属性契约 (sentinel.css 按该属性切换版面)
    const root = container.querySelector('.sentinel')!;
    expect(root).toHaveAttribute('data-mode', 'brief');
    fireEvent.click(screen.getByRole('button', { name: '精选' }));
    expect(root).toHaveAttribute('data-mode', 'scan');
    fireEvent.click(screen.getByRole('button', { name: '告警' }));
    expect(root).toHaveAttribute('data-mode', 'alert');
    fireEvent.click(screen.getByRole('button', { name: '深度' }));
    expect(root).toHaveAttribute('data-mode', 'deep');
  });

  it('空数据 → 空态面板, 不白屏', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({
      ok: true,
      json: () => Promise.resolve({ ...HOTSPOT_FIXTURE, items: [], total: 0 }),
    } as Response)));

    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => {
      expect(screen.getByText('该范围暂无收录')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /立即采集/ })).toBeInTheDocument();
  });

  // ===== 报纸版能力移植 =====

  it('全文搜索: 输入关键词 → 防抖后以 keyword 重新拉取', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // 首次拉取不带 keyword
    expect(hotspotCalls(fetchMock)[0]).not.toContain('keyword=');

    fireEvent.change(screen.getByLabelText('搜索热点关键词'), { target: { value: '勒索' } });

    await waitFor(() => {
      expect(hotspotCalls(fetchMock).some(c => c.includes(`keyword=${encodeURIComponent('勒索')}`))).toBe(true);
    });
  });

  it('时间范围切换: 仅 24h/3d/本周(7d)/30d 四值, 点击后 time_range 参数变化', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // 默认 24h; 后端 TimeRange 枚举不含 1d
    expect(hotspotCalls(fetchMock)[0]).toContain('time_range=24h');
    const group = screen.getByRole('group', { name: '时间范围' });
    const chips = Array.from(group.querySelectorAll('button'));
    const byLabel = (label: string) => chips.find(b => b.textContent?.trim() === label)!;
    expect(chips.map(b => b.textContent?.trim())).toEqual(['24H', '3D', '本周', '30D']);
    expect(group).not.toHaveTextContent('1d');
    // 复用哨兵 .chip 外形 (与频道 chips 同一视觉语言)
    chips.forEach(b => expect(b.className).toContain('chip'));

    // 7d 语义如实标注为「本周周一 00:00 起」而非滚动 7 天
    expect(byLabel('本周')!.getAttribute('title')).toMatch(/本周周一 00:00 起算, 不是滚动 7 天/);
    expect(byLabel('24H')).toHaveAttribute('aria-pressed', 'true');

    fireEvent.click(byLabel('30D'));
    await waitFor(() => {
      expect(hotspotCalls(fetchMock).some(c => c.includes('time_range=30d'))).toBe(true);
    });
  });

  it('游标分页: 点下一页 → 带上上一页的 cursor 且页码推进', async () => {
    vi.stubGlobal('fetch', mockFetch(PAGING_FIXTURE));
    fetchMock = globalThis.fetch as unknown as ReturnType<typeof mockFetch>;
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const next = screen.getByRole('button', { name: '下一页' });
    const prev = screen.getByRole('button', { name: '上一页' });
    expect(prev).toBeDisabled();
    expect(next).toBeEnabled();

    fireEvent.click(next);

    await waitFor(() => {
      expect(hotspotCalls(fetchMock).some(c => c.includes('cursor=CURSOR_PAGE_1'))).toBe(true);
    });
    // 第 2 页无 next_cursor → 下一页禁用, 页码指示器推进
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '下一页' })).toBeDisabled();
    });
    const indicator = document.querySelector('.page-indicator')!.textContent!.replace(/\s+/g, ' ');
    expect(indicator).toBe('第 2 / 2 页 · 共 140 篇');
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '上一页' })).toBeEnabled();
    });
    // 第 2 页整份数据集换成 -p2 条目 → 至少一条渲染出对应加星按钮
    expect(screen.getAllByRole('button', { name: /^收藏：第二页/ }).length).toBeGreaterThan(0);
  });

  it('收藏加星: 点星标 → POST /api/favorites; 再点 → DELETE /api/favorites/{id}', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const starBtn = screen.getByRole('button', { name: `收藏：${HOTSPOT_FIXTURE.items[4].title}` });
    expect(starBtn).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(starBtn);

    await waitFor(() => {
      const post = callsWith(fetchMock, '/api/favorites', 'POST')[0];
      expect(post).toBeTruthy();
      expect(JSON.parse(String(post[1]!.body))).toMatchObject({
        hotspot_id: 'h5', category: 'tech', source: 'HN', url: 'https://example.com/5',
      });
    });
    // 乐观更新 → aria-pressed 翻转为已收藏
    await waitFor(() => {
      expect(screen.getByRole('button', { name: `取消收藏：${HOTSPOT_FIXTURE.items[4].title}` })).toHaveAttribute('aria-pressed', 'true');
    });

    fireEvent.click(screen.getByRole('button', { name: `取消收藏：${HOTSPOT_FIXTURE.items[4].title}` }));
    await waitFor(() => {
      expect(callsWith(fetchMock, '/api/favorites/h5', 'DELETE').length).toBeGreaterThan(0);
    });
  });

  it('报头/统计改用 hook 返回值: categoryCounts 渲染到频道 chip, latestIngestionCount 渲染到快讯头', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // category_counts.security = 3 → 筛选面板内「网络安全」chip 带计数
    openFilters();
    expect(screen.getByRole('button', { name: /^网络安全/ })).toHaveTextContent('3');
    // latest_ingestion_count = 12
    expect(screen.getByText(/最近一轮 \+12/)).toBeInTheDocument();
    // pageSize 由 hook 提供 (默认 100), 展示在页脚
    expect(screen.getByText(/每页 100/)).toBeInTheDocument();
  });

  it('P2 壳层: 更多菜单已物理删除 (工具页高亮改由 menuOf 接管)', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // P2: 「更多」按钮 + 溢出菜单物理删除 — 工具页由四菜单 tab 高亮代替
    expect(screen.queryByRole('button', { name: /更多/ })).toBeNull();
    expect(screen.queryByRole('menu', { name: '功能入口' })).toBeNull();

    // 四菜单 tab 由 menuOf 自动归属当前首页 (/ → data=资讯); ^锚定避免命中二级导航「情报流」chip
    expect(screen.getByRole('link', { name: /^资讯/ }).className).toContain('active');
  });

  it('心跳条: 渲染生命周期漏斗与队列三态 (吸收自 workbench StatusBar)', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const funnel = document.querySelector('.pipe-funnel')!;
    expect(funnel.textContent).toContain('publish');
    expect(funnel.textContent).toContain('3973');
    expect(funnel.textContent).toContain('raw');
    // 阶段名去掉 kl: 前缀以保持可扫读
    expect(funnel.textContent).not.toContain('kl:');
    // 队列: error > 0 用 amber 提示 (red 专属漏洞语境)
    expect(screen.getByText(/2 异常/)).toBeInTheDocument();
  });

  it('URL 导入: 挡住非 http(s) 输入, 合法 URL 走 POST 并回显条目 id', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /导入 URL/ }));
    const input = screen.getByLabelText('待导入的文章 URL');
    const submit = screen.getByRole('button', { name: '导入' });

    // 后端 ImportUrlRequest 不校验 scheme, 故客户端必须挡住
    fireEvent.change(input, { target: { value: 'javascript:alert(1)' } });
    expect(submit).toBeDisabled();
    fireEvent.change(input, { target: { value: 'ftp://x' } });
    expect(submit).toBeDisabled();

    fireEvent.change(input, { target: { value: 'https://example.com/a' } });
    expect(submit).toBeEnabled();
    fireEvent.click(submit);

    await waitFor(() => {
      expect(callsWith(fetchMock, '/api/kl/import/url', 'POST').length).toBe(1);
    });
    const body = callsWith(fetchMock, '/api/kl/import/url', 'POST')[0][1]!.body;
    expect(JSON.parse(String(body))).toEqual({ url: 'https://example.com/a' });
    await waitFor(() => expect(screen.getByText(/已入库 imported-abc123/)).toBeInTheDocument());
  });

  it('每个 tag 右侧有金黄深度阅读入口, 点击进入 /deep 路由', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<SentinelHomePage />} />
          <Route path="/deep/:type/:id" element={<div>DEEP_ROUTE_MARKER</div>} />
        </Routes>
      </MemoryRouter>,
    );

    // 每个 tag 旁都应有深读 chip (头条 + 2 次级 + 快讯 >= 3)
    const chips = await waitFor(() => {
      const all = screen.getAllByRole('button', { name: /进入深度阅读/ });
      expect(all.length).toBeGreaterThanOrEqual(3);
      return all;
    });
    expect(screen.getByRole('button', { name: '对「企业自建大模型网关曝出未授权访问风险」进入深度阅读' })).toBeInTheDocument();
    const secondaryChip = screen.getByRole('button', { name: '对「次级重点条目一」进入深度阅读' });
    expect(secondaryChip).toBeInTheDocument();

    fireEvent.click(secondaryChip);
    await waitFor(() => expect(screen.getByText('DEEP_ROUTE_MARKER')).toBeInTheDocument());
    expect(chips.length).toBeGreaterThanOrEqual(3);
  });

  it('赞/踩链路 (DEV-0311): 点赞 → POST signals 记录并高亮; 再点取消 → DELETE 信号行', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // reaction 按钮可用性由回读成功决定 (available=true 才挂载), 先等按钮出现
    const likeBtn = await screen.findByRole('button', { name: '点赞：企业自建大模型网关曝出未授权访问风险' });

    // 点赞 → 写入信号 (POST /api/interest/signals, signal_type=like)
    fireEvent.click(likeBtn);
    await waitFor(() => {
      const likePosts = (fetchMock.mock.calls as FetchCall[]).filter(
        c => c[0] === '/api/interest/signals'
          && (c[1]?.method ?? 'GET').toUpperCase() === 'POST'
          && String(c[1]?.body ?? '').includes('"signal_type":"like"'),
      );
      expect(likePosts).toHaveLength(1);
    });
    const likePost = (fetchMock.mock.calls as FetchCall[]).find(
      c => c[0] === '/api/interest/signals' && String(c[1]?.body ?? '').includes('"signal_type":"like"'),
    );
    expect(JSON.parse(String(likePost![1]!.body))).toEqual({ item_id: 'h1', signal_type: 'like' });

    // 乐观高亮: 同按钮语义翻转为「取消点赞」(aria-pressed=true)
    const cancelBtn = await screen.findByRole('button', { name: '取消点赞：企业自建大模型网关曝出未授权访问风险' });
    expect(cancelBtn).toHaveAttribute('aria-pressed', 'true');

    // 再点 = 取消 (状态型信号可撤销): DELETE 该条目信号行, 按钮回落无态度
    fireEvent.click(cancelBtn);
    await waitFor(() => expect(callsWith(fetchMock, '/api/interest/reactions/h1', 'DELETE')).toHaveLength(1));
    await screen.findByRole('button', { name: '点赞：企业自建大模型网关曝出未授权访问风险' });
  });

  it('未归类条点赞/踩照常持久化 (DEV-0326): 高亮保留, 不弹"未参与推荐"提示', async () => {
    // 未归类条目: 后端以哨兵域 weight 0 落库, 对外 status=ok/domain=null
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/interest/signals' && (init?.method ?? 'GET').toUpperCase() === 'POST') {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'ok', domain: null }) } as Response);
      }
      return fetchMock(input, init);
    }));

    render(<MemoryRouter><ToastProvider><SentinelHomePage /></ToastProvider></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // 常规快讯条目 (未归域) 点踩 → 照常落库 → 按钮保持按下态
    const dislikeBtn = await screen.findByRole('button', { name: '点踩：常规快讯条目' });
    fireEvent.click(dislikeBtn);
    await waitFor(() => expect(screen.getByRole('button', { name: '取消点踩：常规快讯条目' })).toHaveAttribute('aria-pressed', 'true'));
    // 不再有丢弃提示
    expect(screen.queryByText(/未参与推荐/)).toBeNull();
  });

  it('行为埋点接线 (DEV-0314): 点击标题记 view; 点星标记 favorite (beacon 不可用时 fetch 兜底)', async () => {
    const origBeacon = navigator.sendBeacon;
    Object.defineProperty(navigator, 'sendBeacon', { value: undefined, configurable: true });
    try {
      render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
      await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

      // 头条标题链接点击 → view 信号 (h1)。刻意限定在资讯流区块内:
      // V9-B3 雷达带「核心信号」卡复用同一条目, 若点它同样发 view, 会让「恰好 1 次」断言失真。
      fireEvent.click(
        within(screen.getByTestId('feed-must-read'))
          .getByRole('link', { name: '企业自建大模型网关曝出未授权访问风险' }),
      );
      await waitFor(() => {
        const posts = (fetchMock.mock.calls as FetchCall[]).filter(
          c => c[0] === '/api/interest/signals' && String(c[1]?.body ?? '').includes('"signal_type":"view"'),
        );
        expect(posts).toHaveLength(1);
      });
      const viewPost = (fetchMock.mock.calls as FetchCall[]).find(
        c => c[0] === '/api/interest/signals' && String(c[1]?.body ?? '').includes('"signal_type":"view"'),
      );
      expect(JSON.parse(String(viewPost![1]!.body))).toEqual({ item_id: 'h1', signal_type: 'view' });

      // 快讯星标 → favorite 信号 (h5, 收藏方向)
      fireEvent.click(screen.getByRole('button', { name: '收藏：常规快讯条目' }));
      await waitFor(() => {
        const posts = (fetchMock.mock.calls as FetchCall[]).filter(
          c => c[0] === '/api/interest/signals' && String(c[1]?.body ?? '').includes('"signal_type":"favorite"'),
        );
        expect(posts).toHaveLength(1);
      });
      const favPost = (fetchMock.mock.calls as FetchCall[]).find(
        c => c[0] === '/api/interest/signals' && String(c[1]?.body ?? '').includes('"signal_type":"favorite"'),
      );
      expect(JSON.parse(String(favPost![1]!.body))).toEqual({ item_id: 'h5', signal_type: 'favorite' });
    } finally {
      Object.defineProperty(navigator, 'sendBeacon', { value: origBeacon, configurable: true });
    }
  });
});

/**
 * cadence 修正批 (2026-09-10) — 首页刷新节奏契约
 *
 * owner 反馈: 首页刷新频率过高, 存在多次页面刷新与抓取。根因是 SSE 路径对任意事件
 * 都在 3s 后调 refresh() → POST /api/refresh (= 同步跑一轮完整采集), 于是
 * "采集 → collect_done → 再采集" 自激, 30 分钟节奏被打成连续抓取。
 *
 * 契约:
 *  1. 只有 collect_done 触发首页重拉, 且是只读 GET /api/hotspots, 全程 0 次 POST /api/refresh
 *  2. 埋点 / extract_done / alert / job_done 等事件不刷首页、不刷右栏
 *  3. 用户显式点「立即采集」才会 POST /api/refresh (手动刷新是唯一例外)
 *  4. 页脚 / 空态展示 /api/settings/refresh-interval 的真实间隔, 不再硬编码 "每 5 分钟"
 */
describe('SentinelHomePage — SSE 刷新节奏契约 (cadence 修正批)', () => {
  class TrackingEventSource extends MockEventSource {
    static last: TrackingEventSource | null = null;
    constructor(url: string) { super(url); TrackingEventSource.last = this; }
  }

  let fetchMock: ReturnType<typeof mockFetch>;
  let originalEventSource: typeof EventSource;

  /** 在基础 mock 之上补 /api/settings/refresh-interval (真实后端口径) */
  function mockFetchWithInterval(minutes: number, hotspotBody: FixtureBody = HOTSPOT_FIXTURE) {
    const base = mockFetch(hotspotBody);
    return vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).startsWith('/api/settings/refresh-interval')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({
          interval_seconds: minutes * 60, interval_minutes: minutes, persisted_seconds: minutes * 60,
        }) } as Response);
      }
      return base(input, init);
    }) as unknown as ReturnType<typeof mockFetch>;
  }

  function pushSse(type: string, data: Record<string, unknown> = {}) {
    const es = TrackingEventSource.last;
    expect(es, 'EventSource 应已由 useSSE 创建').not.toBeNull();
    act(() => {
      es!.onmessage?.({ data: JSON.stringify({ type, data, ts: nowIso() }) } as MessageEvent);
    });
  }

  beforeEach(() => {
    // shouldAdvanceTime: waitFor 靠真实时间推进仍可用, 同时能瞬时跳过 3s 合并窗口
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fetchMock = mockFetchWithInterval(30);
    vi.stubGlobal('fetch', fetchMock);
    originalEventSource = globalThis.EventSource;
    TrackingEventSource.last = null;
    (globalThis as any).EventSource = TrackingEventSource;
    try { localStorage.removeItem('hotspot-theme'); } catch {}
    resetFavoritesStore();
    resetReactionsStore();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    (globalThis as any).EventSource = originalEventSource;
    resetFavoritesStore();
    vi.restoreAllMocks();
  });

  it('collect_done → 3s 合并后只读重拉 /api/hotspots + 右栏各 1 次, 全程 0 次 POST /api/refresh', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const hotspotsBefore = hotspotCalls(fetchMock).length;
    const qualityBefore = callsWith(fetchMock, '/api/quality/summary', 'GET').length;
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);

    // 重连回放可能连发多条 collect_done → 只该合并成一次重拉
    pushSse('collect_done', { total: 10 });
    pushSse('collect_done', { total: 11 });
    pushSse('collect_done', { total: 12 });

    // 右栏走 10s 节流: 三连发只重拉 1 次
    await waitFor(() => expect(callsWith(fetchMock, '/api/quality/summary', 'GET').length).toBe(qualityBefore + 1));
    // 3s 内主列还不该动
    expect(hotspotCalls(fetchMock).length).toBe(hotspotsBefore);

    await act(async () => { vi.advanceTimersByTime(3100); });
    await waitFor(() => expect(hotspotCalls(fetchMock).length).toBe(hotspotsBefore + 1));

    // 核心断言: SSE 路径绝不回触后端采集
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);
  });

  it('非采集事件 (extract_done / alert / job_done / 埋点) 不刷首页、不刷右栏、不触发采集', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const hotspotsBefore = hotspotCalls(fetchMock).length;
    const qualityBefore = callsWith(fetchMock, '/api/quality/summary', 'GET').length;
    const healthBefore = fetchMock.mock.calls.filter(c => String(c[0]).startsWith('/api/sources/health')).length;

    for (const t of ['extract_done', 'alert', 'job_done', 'task_done', 'view', 'scroll', 'dwell', 'review_due']) {
      pushSse(t, { any: 1 });
    }
    await act(async () => { vi.advanceTimersByTime(15_000); });

    expect(hotspotCalls(fetchMock).length).toBe(hotspotsBefore);
    expect(callsWith(fetchMock, '/api/quality/summary', 'GET').length).toBe(qualityBefore);
    expect(fetchMock.mock.calls.filter(c => String(c[0]).startsWith('/api/sources/health')).length).toBe(healthBefore);
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);
  });

  /**
   * V9-B3 (DEV-0471) 轮询红线锁 — owner 裁决「资讯页做轮询」, 但 DEV-0167 的根因就是
   * "定时/事件回触后端采集" 把 30 分钟节奏打成连续抓取。本用例把红线机械化:
   * 满一个采集周期只做只读重拉, 0 次 POST /api/refresh; 且定时器随卸载清理。
   * (F5 复核 B1 项: 此前把轮询回调里的 refetch() 换成 refresh() 全套测试仍绿 = 空断言)
   */
  it('轮询满一个采集周期 → 只读重拉、0 次 POST /api/refresh，卸载后不再重拉', async () => {
    const POLL_MS = 30 * 60_000; // 与 mockFetchWithInterval(30) 的真实间隔一致

    const { unmount } = render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    const hotspotsBefore = hotspotCalls(fetchMock).length;
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);

    // 满一个周期: 必须发生只读重拉 (GET /api/hotspots)
    await act(async () => { vi.advanceTimersByTime(POLL_MS + 1_000); });
    await waitFor(() => expect(hotspotCalls(fetchMock).length).toBeGreaterThan(hotspotsBefore));

    // 核心红线: 定时到点绝不回触后端采集 (改了就会红 — F5 复核 B1 项)
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);

    // 卸载清理: 再满一个周期不得有新请求
    unmount();
    const hotspotsAfterUnmount = hotspotCalls(fetchMock).length;
    await act(async () => { vi.advanceTimersByTime(POLL_MS + 1_000); });
    expect(hotspotCalls(fetchMock).length).toBe(hotspotsAfterUnmount);
  });

  it('空态「立即采集」是唯一会 POST /api/refresh 的入口 (手动刷新例外)', async () => {
    fetchMock = mockFetchWithInterval(30, { ...HOTSPOT_FIXTURE, items: [], total: 0, category_counts: {} });
    vi.stubGlobal('fetch', fetchMock);

    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    const cta = await screen.findByRole('button', { name: /立即采集/ });
    expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(0);
    const hotspotsBefore = hotspotCalls(fetchMock).length;

    fireEvent.click(cta);

    await waitFor(() => expect(callsWith(fetchMock, '/api/refresh', 'POST')).toHaveLength(1));
    await waitFor(() => expect(hotspotCalls(fetchMock).length).toBe(hotspotsBefore + 1));
  });

  it('页脚 / 空态文案读取真实采集间隔 (/api/settings/refresh-interval), 不再硬编码 5 分钟', async () => {
    fetchMock = mockFetchWithInterval(60, { ...HOTSPOT_FIXTURE, items: [], total: 0, category_counts: {} });
    vi.stubGlobal('fetch', fetchMock);

    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);

    await waitFor(() => expect(screen.getByText(/每 60 分钟自动采集/)).toBeInTheDocument());
    expect(screen.getByText(/采集管线每 60 分钟自动运行一轮/)).toBeInTheDocument();
    expect(screen.queryByText(/每 5 分钟/)).toBeNull();
  });
});

describe('SentinelHomePage — A1 sticky 层叠修整 (DEV-0188)', () => {
  it('两条 controlbar: 检索条 sticky 偏移联动壳层顶栏高度变量 (controlbar 不依赖数据加载, 始终渲染)', () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    const bars = document.querySelectorAll<HTMLElement>('.controlbar');
    expect(bars.length).toBe(2);
    // 第二条 (检索条) 的 sticky top 让出壳层 topbar 高度 + 第一条高度
    expect(bars[1].style.top).toBe('calc(var(--sn-topbar-h) + 52px)');
  });
});

describe('SentinelHomePage — 精选/深度视图 (P2 2026-09-27)', () => {
  let fetchMock: ReturnType<typeof mockFetch>;
  let originalEventSource: typeof EventSource;

  beforeEach(() => {
    fetchMock = mockFetch();
    vi.stubGlobal('fetch', fetchMock);
    originalEventSource = globalThis.EventSource;
    (globalThis as any).EventSource = MockEventSource;
    try { localStorage.removeItem('hotspot-theme'); } catch {}
    resetFavoritesStore();
    resetReactionsStore();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    (globalThis as any).EventSource = originalEventSource;
    resetFavoritesStore();
    vi.restoreAllMocks();
  });

  it('四模式文案收尾: 全量/精选/深度/告警, 无 简报/扫描 残留', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());
    for (const label of ['全量', '精选', '深度', '告警']) {
      expect(screen.getByRole('button', { name: label })).toBeInTheDocument();
    }
    // P1 文案语义化后的残留检查: 旧文案不得再出现
    expect(screen.queryByRole('button', { name: /简报/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /扫描/ })).toBeNull();
  });

  it('精选视图: 切到精选 → 拉 /api/hotspots/picked, 渲染 pick_score 与精选徽章, 不混排常规快讯', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: '精选' }));

    await waitFor(() => {
      expect(fetchMock.mock.calls.some(c => String(c[0]).startsWith('/api/hotspots/picked'))).toBe(true);
    });
    // picked 数据渲染 (列表行复用 flash-item 结构)
    expect(await screen.findByText('精选条目一')).toBeInTheDocument();
    expect(screen.getByText('精选条目二')).toBeInTheDocument();
    // pick_score 数值直读后端落列值 (与「评分」标签同一行)
    expect(screen.getByText(/92\.5/)).toBeInTheDocument();
    // 精选徽章: 每行一个 (B10: pick-badge → 状态徽章族 `.badge b-ok`)
    const badges = document.querySelectorAll('.badge.b-ok');
    expect(badges.length).toBe(2);
    // 常规 feed (头条 h1 / 快讯) 不与精选混排
    expect(screen.queryByRole('heading', { level: 1 })).toBeNull();
    expect(screen.queryByText('常规快讯条目')).toBeNull();
  });

  it('精选视图空态: picked 为空 → 暂无精选 — 下一轮采集后生成', async () => {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/hotspots/picked')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ count: 0, items: [] }) } as Response);
      }
      if (url.startsWith('/api/hotspots')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve(HOTSPOT_FIXTURE) } as Response);
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
    }));
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: '精选' }));

    // 诚实空态: 不回退假数据
    expect(await screen.findByText('暂无精选')).toBeInTheDocument();
    expect(screen.getByText(/下一轮采集后生成/)).toBeInTheDocument();
  });

  it('深度视图: title 命中深度词的条目入选, 其余不混入', async () => {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/hotspots/picked')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ count: 0, items: [] }) } as Response);
      }
      if (url.startsWith('/api/hotspots')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({
          ...HOTSPOT_FIXTURE,
          items: [
            ...HOTSPOT_FIXTURE.items,
            { id: 'h9', title: '云原生安全建设深度指南', summary: '', source: 'FreeBuf', url: 'https://example.com/9', category: 'security', published_at: nowIso(), score: 70 },
          ],
        }) } as Response);
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
    }));
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: '深度' }));

    // 命中 /深度/ 的标题入选
    expect(await screen.findByText('云原生安全建设深度指南')).toBeInTheDocument();
    // 非长文候选 (短摘要 + 无深度词标题) 不混入
    expect(screen.queryByText('常规快讯条目')).toBeNull();
  });

  it('深度视图空态: 无长文候选 → 当前无深读候选 — 在条目上收藏后归入深读', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument());

    // 默认 fixture 无一条满足 summary≥200 或深度词
    fireEvent.click(screen.getByRole('button', { name: '深度' }));

    expect(await screen.findByText('当前无深读候选')).toBeInTheDocument();
    expect(screen.getByText(/在条目上收藏后归入深读/)).toBeInTheDocument();
  });

  // ── R-15: 资讯三段递进 / 今日一句话 / 右栏 Signal 摘要 ──
  it('R-15 三段递进: 必读与待读常驻, 已读只在真正打开过条目后出现', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('feed-must-read')).toBeInTheDocument());

    // 必读段 = 评分前三 (头条 + 两条次级), 待读段 = 其余条目
    expect(screen.getByTestId('feed-must-read')).toHaveTextContent('企业自建大模型网关曝出未授权访问风险');
    expect(screen.getByTestId('feed-to-read')).toHaveTextContent('广泛使用的 PDF 解析库存在内存越界缺陷');
    // 未打开过任何条目 → 已读段不渲染 (而不是渲染空壳)
    expect(screen.queryByTestId('feed-read')).toBeNull();

    // 打开一条待读条目 → 它从待读移入已读 (递进由真实点击驱动)
    fireEvent.click(screen.getByText('广泛使用的 PDF 解析库存在内存越界缺陷'));
    await waitFor(() => expect(screen.getByTestId('feed-read')).toBeInTheDocument());
    expect(screen.getByTestId('feed-read')).toHaveTextContent('广泛使用的 PDF 解析库存在内存越界缺陷');
    expect(screen.getByTestId('feed-to-read')).not.toHaveTextContent('广泛使用的 PDF 解析库存在内存越界缺陷');
  });

  it('R-15 今日一句话: 取头条 summary 首句 (换数据即换文案, 非硬编码)', async () => {
    const custom = {
      ...HOTSPOT_FIXTURE,
      items: HOTSPOT_FIXTURE.items.map(i => i.id === 'h1' ? { ...i, summary: '另一条真实摘要。后续细节。' } : i),
    };
    vi.stubGlobal('fetch', mockFetch(custom));
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);

    await waitFor(() => expect(screen.getByTestId('today-oneline')).toBeInTheDocument());
    expect(screen.getByTestId('today-oneline')).toHaveTextContent('另一条真实摘要。');
    expect(screen.getByTestId('today-oneline')).not.toHaveTextContent('后续细节。');
  });

  it('R-15 右栏 Signal 摘要: 复用 signals 端点 (days=1), 无数据时为空态', async () => {
    render(<MemoryRouter><SentinelHomePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('rail-signal-summary')).toBeInTheDocument());

    // 同一数据源, 但只取今日 3 条 (不是伪造的"今日信号")
    const calls = fetchMock.mock.calls.map(c => String(c[0])).filter(u => u.startsWith('/api/v1/signals'));
    expect(calls.some(u => u.includes('days=1') && u.includes('limit=3'))).toBe(true);
    expect(await screen.findByText(/今日暂无受管信号/)).toBeInTheDocument();
  });
});
