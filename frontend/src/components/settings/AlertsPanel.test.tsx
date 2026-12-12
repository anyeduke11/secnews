/**
 * AlertsPanel — v0.10.0 FR-7 契约测试。
 *
 * 断言编码 WHY:
 * - detail.drill=true 必须显示「演练」标记，且「真实 / 演练」过滤可用；
 * - ack 走 POST /alerts/{id}/ack，成功后重新拉取列表（闭环，不本地假删）；
 * - 空列表显示空态，不白屏。
 */
import { it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AlertsPanel } from './AlertsPanel';
import type { AlertRow } from '../../api/alerts';

const REAL: AlertRow = {
  id: 1, level: 'critical', metric: 'executor.boundary_violation',
  value: 1, threshold: 1, window_minutes: 60,
  detail: '{"run_id":"run_1","drill":false}',
  fired_at: '2026-12-09T10:12:00+00:00', cooldown_until: '2026-12-09T10:13:00+00:00',
};
const DRILL: AlertRow = {
  id: 2, level: 'warn', metric: 'executor.boundary_violation',
  value: 1, threshold: 1, window_minutes: 60,
  detail: '{"run_id":"run_2","drill":true}',
  fired_at: '2026-12-09T09:00:00+00:00', cooldown_until: '2026-12-09T09:01:00+00:00',
};

function mockApi() {
  let acked = false;
  const calls: string[] = [];
  const fn = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
    calls.push(`${init?.method ?? 'GET'} ${url}`);
    if (url.includes('/ack')) {
      acked = true;
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true }) });
    }
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({
        items: acked ? [REAL] : [REAL, DRILL],
        as_of: '2026-12-09T12:00:00+00:00',
      }),
    });
  });
  vi.stubGlobal('fetch', fn);
  return { calls };
}

afterEach(() => vi.unstubAllGlobals());

it('渲染真实与演练告警，演练带标记', async () => {
  mockApi();
  render(<AlertsPanel />);

  const rows = await screen.findAllByTestId('alert-row');
  expect(rows).toHaveLength(2);
  expect(rows[1]).toHaveTextContent('演练');
  expect(rows[0]).not.toHaveTextContent('演练');
});

it('「演练」过滤只留 drill 告警', async () => {
  mockApi();
  render(<AlertsPanel />);
  await screen.findAllByTestId('alert-row');

  await userEvent.click(screen.getByRole('button', { name: '演练' }));

  await waitFor(() => expect(screen.getAllByTestId('alert-row')).toHaveLength(1));
  expect(screen.getByTestId('alert-row')).toHaveTextContent('演练');
});

it('ack 走 POST 并重新拉取列表（闭环）', async () => {
  const { calls } = mockApi();
  render(<AlertsPanel />);
  const rows = await screen.findAllByTestId('alert-row');
  expect(rows).toHaveLength(2);

  await userEvent.click(screen.getAllByRole('button', { name: 'ack' })[1]);

  await waitFor(() => expect(screen.getAllByTestId('alert-row')).toHaveLength(1));
  expect(calls).toContain('POST /api/observability/alerts/2/ack');
  expect(calls.filter(c => c.startsWith('GET /api/observability/alerts/active')).length).toBeGreaterThanOrEqual(2);
});

it('无活跃告警显示空态', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
    ok: true,
    json: () => Promise.resolve({ items: [], as_of: '2026-12-09T12:00:00+00:00' }),
  }));
  render(<AlertsPanel />);
  expect(await screen.findByText(/无活跃告警/)).toBeInTheDocument();
});
