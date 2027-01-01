/**
 * DailyCockpit — v0.10.0 FR-1 契约测试。
 *
 * 断言编码 WHY:
 * - 三列计数原样来自后端 daily 字段（一列一 SQL），前端不得自行推算；
 * - count=0 渲染「无待研判 / 无已审批行动 / 暂无到期复查」，不是绿色 0；
 * - 加载失败 role=alert，不白屏；缺 daily 字段时降级为「—」而非崩溃。
 */
import { it, expect, vi, afterEach } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { DailyCockpit } from './DailyCockpit';

function mockFetch(payload: unknown, ok = true) {
  const fn = vi.fn().mockResolvedValue({
    ok,
    status: ok ? 200 : 500,
    json: () => Promise.resolve(payload),
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

function renderCockpit() {
  return render(
    <MemoryRouter>
      <DailyCockpit />
    </MemoryRouter>,
  );
}

afterEach(() => vi.unstubAllGlobals());

it('三列计数与口径原样渲染；0 显示诚实空态', async () => {
  mockFetch({
    daily: {
      as_of: '2026-12-09T04:00:00+00:00',
      triage: { count: 4, source: "intel_items.status='draft'" },
      execute: { count: 0, source: "v1_actions.status='approved' AND NOT EXISTS run" },
      reuse: { count: 7, source: "v1_knowledge.status='published' AND review_at <= now" },
    },
  });
  renderCockpit();

  const triage = await screen.findByTestId('cockpit-triage');
  expect(triage).toHaveTextContent('4');
  expect(triage).toHaveTextContent("intel_items.status='draft'");
  expect(screen.getByTestId('cockpit-execute')).toHaveTextContent('0');
  expect(screen.getByTestId('cockpit-execute')).toHaveTextContent('无已审批行动');
  expect(screen.getByTestId('cockpit-reuse')).toHaveTextContent('7');
  expect(screen.getByTestId('cockpit-reuse')).toHaveTextContent('到期复查');
});

it('加载失败 role=alert 且带 HTTP 状态', async () => {
  mockFetch({}, false);
  renderCockpit();

  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('今日三件事加载失败');
  expect(alert).toHaveTextContent('HTTP 500');
});

it('加载失败可重试: 重试后重新取数并恢复三列', async () => {
  const fn = vi.fn()
    .mockResolvedValueOnce({ ok: false, status: 500, json: () => Promise.resolve({}) })
    .mockResolvedValueOnce({
      ok: true, status: 200,
      json: () => Promise.resolve({
        daily: {
          as_of: '2026-12-09T04:00:00+00:00',
          triage: { count: 1, source: 'intel_items.status=draft' },
          execute: { count: 0, source: 'x' },
          reuse: { count: 0, source: 'y' },
        },
      }),
    });
  vi.stubGlobal('fetch', fn);
  renderCockpit();
  await screen.findByTestId('daily-cockpit-error');
  fireEvent.click(screen.getByTestId('daily-cockpit-retry'));
  expect(await screen.findByTestId('cockpit-triage')).toHaveTextContent('1');
  expect(fn).toHaveBeenCalledTimes(2);
});

it('后端缺 daily 字段时降级为 — 而不是崩溃', async () => {
  mockFetch({ version: 'x', days: 7, items: [], notes: {} });
  renderCockpit();

  const triage = await screen.findByTestId('cockpit-triage');
  expect(triage).toHaveTextContent('—');
  expect(triage).toHaveTextContent('未返回');
});

it('加载态显示 … 与「正在读取…」', () => {
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => {})));
  renderCockpit();

  const triage = screen.getByTestId('cockpit-triage');
  expect(triage).toHaveTextContent('…');
  expect(triage).toHaveTextContent('正在读取…');
});

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="loc">{`${loc.pathname}${loc.search}${loc.hash}`}</div>;
}

it('对象链接可下钻，且每列显示最近更新时间', async () => {
  mockFetch({
    daily: {
      as_of: '2026-12-09T04:00:00+00:00',
      triage: {
        count: 2, source: "intel_items.status='draft'",
        items: [{ id: 'I1', title: '情报一', url: '/' }],
      },
      execute: { count: 0, source: 'x', items: [] },
      reuse: {
        count: 2, source: 'v1_knowledge.review_at',
        items: [{ id: 'K1', title: '知识一', url: '/knowledge/v1?due=1#knowledge-K1' }],
      },
    },
  });
  render(
    <MemoryRouter>
      <DailyCockpit />
      <LocationProbe />
    </MemoryRouter>,
  );

  const reuse = await screen.findByTestId('cockpit-reuse');
  expect(reuse).toHaveTextContent('更新：');
  fireEvent.click(screen.getByRole('button', { name: '知识一' }));
  expect(screen.getByTestId('loc')).toHaveTextContent('/knowledge/v1?due=1#knowledge-K1');
});
