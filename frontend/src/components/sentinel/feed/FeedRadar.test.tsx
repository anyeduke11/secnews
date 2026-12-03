/**
 * FeedRadar — V9-B3 资讯雷达区块测试 (DEV-0471)
 *
 * 测试意图 (Rule 9):
 * - 告警条只在源异常时出现;「重试」= pipe.reload 只读重拉, 绝不 POST /api/refresh
 *   (DEV-0167 自激禁令 — 一旦这里误触发采集, 会与首页轮询形成自激循环)
 * - 闭环五步 done/current 判定口径 (count>0 = done, 首个未达标 = current) 与
 *   funnel 数组按 stage 取名 (kl:link / kl:publish, 后者回落 kl:archived)
 * - radar 卡数字口径: 今日新增来自 /api/secnews/stats;「输出」只计今日 created_at 的简报
 * - 监管带 3 卡上限 (demo .reg-strip repeat(3,1fr)) — 后端 limit 失守时前端兜底
 * - 外链白名单: 非 http(s) 不渲染 <a>; 标题/监管条目点击打 view 埋点
 *
 * pipe 经模块 mock 直接给快照 (避免真发 /api/sources/health); 其余走 mock fetch。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { __resetQueryCache } from '../../../hooks/useQuery';
import type { HotspotItem } from '../../../types';
import { FeedRegRadar, FeedRadarOverview, FeedSourceAlert } from './FeedRadar';

// ── pipe 快照 mock (可变, 逐用例设定) ───────────────────────────
interface PipeSnap {
  active: number; stale: number; dead: number; total: number;
  sources: unknown[]; funnel: { stage: string; count: number }[] | null;
  queue: { pending: number; running: number; error: number };
  health: '良好' | '一般' | '告警';
}

const pipeReload = vi.fn();
let pipeSnap: PipeSnap | null = null;

vi.mock('../../../shell/pipe', () => ({
  usePipe: () => ({ pipe: pipeSnap, reload: pipeReload }),
}));

const todayIso = () => new Date().toISOString();

function snap(over: Partial<PipeSnap> = {}): PipeSnap {
  return {
    active: 5, stale: 0, dead: 0, total: 6, sources: [],
    funnel: [
      { stage: 'kl:raw', count: 175 },
      { stage: 'kl:link', count: 2 },
      { stage: 'kl:publish', count: 3 },
    ],
    queue: { pending: 0, running: 0, error: 0 },
    health: '良好',
    ...over,
  };
}

const LEAD: HotspotItem = {
  id: 'l1', title: '核心信号条目一', summary: '', source: 'The Hacker News',
  url: 'https://example.com/lead', category: 'security', published_at: todayIso(), score: 90,
};

const REG_ITEMS = ['一', '二', '三', '四', '五'].map((n, i) => ({
  id: `rg${i + 1}`, title: `监管条目${n}`, summary: `摘要${n}`, source: `网信办${n}`,
  url: `https://example.com/r${i + 1}`, category: 'security',
  published_at: todayIso(), score: 60,
}));

/** 雷达三块共用端点的 fetch 路由; options 可覆盖单端点响应 */
function mockFetch(over: {
  stats?: Record<string, unknown>;
  digests?: { created_at: string }[];
  reg?: { id: string; title: string }[];
  pending?: ('stats' | 'digests' | 'reg')[];
} = {}) {
  const pending = over.pending ?? [];
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/hotspots')) {
      if (pending.includes('reg')) return new Promise(() => {});
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ items: over.reg ?? REG_ITEMS, total: (over.reg ?? REG_ITEMS).length }),
      } as Response);
    }
    if (url.startsWith('/api/secnews/stats')) {
      if (pending.includes('stats')) return new Promise(() => {});
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(over.stats ?? {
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
      if (pending.includes('digests')) return new Promise(() => {});
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: over.digests ?? [{ created_at: todayIso() }, { created_at: '2020-01-01T00:00:00Z' }],
          total: 2,
        }),
      } as Response);
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) } as Response);
  });
}

/** 闭环 chip 序列: [标签, count, className] */
function chips(container: HTMLElement) {
  return Array.from(container.querySelectorAll('.sn-progress-chip')).map(el => [
    el.querySelector('b')?.textContent ?? '',
    el.querySelector('.pc-count')?.textContent ?? '',
    el.className,
  ]);
}

function renderOverview(props: Partial<Parameters<typeof FeedRadarOverview>[0]> = {}) {
  const merged = { lead: LEAD, unread: 0, onJump: vi.fn(), ...props };
  return { ...merged, ...render(
    <MemoryRouter>
      <FeedRadarOverview {...merged} />
    </MemoryRouter>,
  ) };
}

let fetchMock: ReturnType<typeof mockFetch>;

beforeEach(() => {
  __resetQueryCache();
  pipeSnap = snap();
  pipeReload.mockClear();
  fetchMock = mockFetch();
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('FeedSourceAlert', () => {
  it('pipe 快照缺失或源全健康 → 整条不渲染', () => {
    pipeSnap = null;
    const { container, rerender } = render(<FeedSourceAlert />);
    expect(container.innerHTML).toBe('');

    pipeSnap = snap({ stale: 0, dead: 0, health: '良好' });
    rerender(<FeedSourceAlert />);
    expect(container.innerHTML).toBe('');

    // 仅 health 告警 (stale/dead 归零) 仍须出现 — 三条件是「或」语义
    pipeSnap = snap({ stale: 0, dead: 0, health: '告警' });
    rerender(<FeedSourceAlert />);
    expect(container.querySelector('.sn-source-alert')).toBeTruthy();
  });

  it('失联与延迟同时报出, 「重试」只调 reload 不发采集请求', async () => {
    pipeSnap = snap({ stale: 2, dead: 1, health: '一般' });
    render(<FeedSourceAlert />);
    const bar = await screen.findByRole('status');
    expect(bar.textContent).toContain('1 个采集源失联');
    expect(bar.textContent).toContain('2 个源超 2 小时未更新');

    fireEvent.click(screen.getByRole('button', { name: '重试' }));
    expect(pipeReload).toHaveBeenCalledTimes(1);
    const refreshCalls = fetchMock.mock.calls.filter(c => String(c[0]).includes('/api/refresh'));
    expect(refreshCalls).toHaveLength(0);
  });
});

describe('FeedRadarOverview · 今日闭环', () => {
  it('count>0 记 done, 首个未达标记 current;「输出」只计今日简报', async () => {
    pipeSnap = snap({ funnel: [{ stage: 'kl:link', count: 2 }, { stage: 'kl:publish', count: 3 }] });
    const { container } = renderOverview({ unread: 0 });
    // 等到 stats/digests 两个异步源都落位 (闭环依赖三处取数)
    await waitFor(() => expect(chips(container)[4][1]).toBe('1'));

    const rows = chips(container);
    expect(rows[0]).toEqual(['01 发现', '12', 'sn-progress-chip is-done']);
    expect(rows[1]).toEqual(['02 解读', '2', 'sn-progress-chip is-done']);
    expect(rows[2]).toEqual(['03 沉淀', '3', 'sn-progress-chip is-done']);
    // 行动 = 未处置告警数, 0 → 首个未达标 → current
    expect(rows[3]).toEqual(['04 行动', '0', 'sn-progress-chip is-current']);
    // digests 两条只有一条今日 → 1
    expect(rows[4]).toEqual(['05 输出', '1', 'sn-progress-chip is-done']);
  });

  it('funnel 缺 kl:publish 时回落 kl:archived, kl:link 缺失仍计 0', async () => {
    pipeSnap = snap({ funnel: [{ stage: 'kl:archived', count: 5 }] });
    const { container } = renderOverview({ unread: 3 });
    await waitFor(() => expect(chips(container).length).toBe(5));

    const rows = chips(container);
    expect(rows[1]).toEqual(['02 解读', '0', 'sn-progress-chip is-current']);
    expect(rows[2]).toEqual(['03 沉淀', '5', 'sn-progress-chip is-done']);
    expect(rows[3]).toEqual(['04 行动', '3', 'sn-progress-chip is-done']);
  });

  it('管道快照无 funnel → 五步降级为只依赖 stats/告警/简报', async () => {
    pipeSnap = snap({ funnel: null });
    const { container } = renderOverview({ unread: 0 });
    await waitFor(() => expect(chips(container).length).toBe(5));
    const rows = chips(container);
    expect(rows[1][1]).toBe('0');
    expect(rows[2][1]).toBe('0');
  });
});

describe('FeedRadarOverview · 信号卡与 radar 卡', () => {
  it('radar 卡: eyebrow/单一数字/待判断句 + 分类 bars 按最大值归一', async () => {
    const { container } = renderOverview({ unread: 3 });
    await waitFor(() => expect(container.querySelector('.sn-radar-num')?.textContent).toBe('12'));

    const wrap = container.querySelector('.sn-radar-wrap');
    expect(wrap?.querySelector('.eyebrow')?.textContent).toBe("TODAY'S INTAKE");
    expect(wrap?.querySelector('.sn-radar-label')?.textContent)
      .toBe('今日新增情报，3 条待判断');

    const bars = Array.from(container.querySelectorAll('.sn-radar-bars i'));
    expect(bars.map(b => (b as HTMLElement).style.height)).toEqual(['100%', '43%', '29%']);
  });

  it('分类为空 → 保留一根 12% 占位柱, 不塌陷', async () => {
    fetchMock = mockFetch({ stats: { new_today: 0, top_categories: [] } });
    vi.stubGlobal('fetch', fetchMock);
    const { container } = renderOverview();
    await waitFor(() => expect(container.querySelector('.sn-radar-num')?.textContent).toBe('0'));
    const bars = Array.from(container.querySelectorAll('.sn-radar-bars i'));
    expect(bars).toHaveLength(1);
    expect((bars[0] as HTMLElement).style.height).toBe('12%');
  });

  it('核心信号卡: 外链白名单 + AI 解读按钮跳转深读 + 来源时间', async () => {
    const link = 'https://example.com/deep/hotspot/l1';
    render(
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<FeedRadarOverview lead={LEAD} unread={0} onJump={vi.fn()} />} />
          <Route path="/deep/hotspot/:id" element={<div>深读页 {link}</div>} />
        </Routes>
      </MemoryRouter>,
    );

    const anchor = await screen.findByRole('link', { name: '核心信号条目一' });
    expect(anchor.getAttribute('href')).toBe('https://example.com/lead');
    expect(anchor.getAttribute('target')).toBe('_blank');
    expect(anchor.getAttribute('rel')).toContain('noopener');

    fireEvent.click(screen.getByRole('button', { name: '查看 AI 解读' }));
    expect(await screen.findByText(/深读页/)).toBeTruthy();
  });

  it('非 http(s) url → 标题降级为纯文本; 进入资讯流按钮回调 onJump', async () => {
    const onJump = vi.fn();
    const { container } = renderOverview({
      lead: { ...LEAD, url: 'javascript:alert(1)' },
      onJump,
    });
    await waitFor(() => expect(container.querySelector('.sn-radar-num')?.textContent).toBe('12'));
    expect(screen.queryByRole('link', { name: '核心信号条目一' })).toBeNull();
    expect(container.querySelector('.sn-signal-title')?.textContent).toBe('核心信号条目一');

    fireEvent.click(container.querySelector('.sn-radar-link') as HTMLElement);
    expect(onJump).toHaveBeenCalledTimes(1);
  });

  it('无头条 → 信号卡空态文案, 不渲染解读按钮', () => {
    const { container } = renderOverview({ lead: null });
    expect(container.querySelector('.sn-signal-card-empty')).toBeTruthy();
    expect(container.querySelector('.sn-signal-card')?.textContent).toContain('暂无条目');
    expect(screen.queryByRole('button', { name: '查看 AI 解读' })).toBeNull();
  });
});

describe('FeedRegRadar', () => {
  function renderReg(onFilterCompliance = vi.fn()) {
    return { onFilterCompliance, ...render(<FeedRegRadar onFilterCompliance={onFilterCompliance} />) };
  }

  it('后端 limit 失守也最多 3 卡, 「筛合规资讯」回调一次', async () => {
    const { container, onFilterCompliance } = renderReg();
    await waitFor(() => expect(container.querySelectorAll('.sn-reg-card').length).toBe(3));

    expect(container.querySelector('.sn-reg-card')?.textContent).toContain('监管条目一');
    expect(container.querySelector('.sn-reg-card strong a')?.getAttribute('href')).toBe('https://example.com/r1');
    expect(screen.queryByText('监管条目四')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: '筛合规资讯' }));
    expect(onFilterCompliance).toHaveBeenCalledTimes(1);

    const regQuery = fetchMock.mock.calls.map(c => String(c[0]))
      .find(u => u.includes('intel_domain=compliance_regulatory'));
    expect(regQuery).toContain('time_range=7d');
    expect(regQuery).toContain('limit=3');
  });

  it('监管条目点击打 view 埋点', async () => {
    const beacon = vi.fn((..._args: unknown[]) => true);
    Object.defineProperty(window.navigator, 'sendBeacon', { value: beacon, configurable: true });
    const { container } = renderReg();
    await waitFor(() => expect(container.querySelectorAll('.sn-reg-card').length).toBe(3));

    fireEvent.click(container.querySelector('.sn-reg-card strong a') as HTMLElement);
    expect(beacon).toHaveBeenCalledTimes(1);
    expect(String(beacon.mock.calls[0][0])).toBe('/api/interest/signals');
  });

  it('空数据集 → 引导筛选文案; 加载中 → 加载中文案', async () => {
    fetchMock = mockFetch({ reg: [] });
    vi.stubGlobal('fetch', fetchMock);
    const { container } = renderReg();
    await waitFor(() => expect(container.querySelector('.sn-reg-empty')?.textContent)
      .toContain('本周暂无合规监管条目'));

    __resetQueryCache();
    fetchMock = mockFetch({ pending: ['reg'] });
    vi.stubGlobal('fetch', fetchMock);
    const second = renderReg();
    await waitFor(() => expect(second.container.querySelector('.sn-reg-empty')?.textContent)
      .toContain('加载中'));
  });
});
