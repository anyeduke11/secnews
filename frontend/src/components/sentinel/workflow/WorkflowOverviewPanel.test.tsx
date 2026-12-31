/**
 * WorkflowOverviewPanel 测试 — 折叠 / 四态 / 漏斗·积压·SLA·日报渲染 / 生成日报动作。
 * mock global.fetch 模拟后端 workflow_api 四端点 (对齐 v1 panels 测试范式)。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { WorkflowOverviewPanel } from './WorkflowOverviewPanel';
import type {
  WorkflowFunnel,
  WorkflowBacklog,
  SlaListResponse,
  WorkflowBrief,
} from '../../../api/workflow';

const mockFetch = vi.fn();
global.fetch = mockFetch as unknown as typeof fetch;

function funnelPayload(): WorkflowFunnel {
  return {
    version: 'v1',
    window_days: 30,
    intel_total: 12,
    triage_latency: null,
    stages: [
      { from: 'hotspot', to: 'intel', label: '资讯→情报确认率', numerator: 12, denominator: 24, rate: 0.5, note: '' },
      { from: 'intel', to: 'knowledge/advice', label: '情报→知识或建议转化率', numerator: 3, denominator: 12, rate: 0.25, note: '' },
      { from: 'advice', to: 'case', label: '建议→Case 升格率', numerator: 1, denominator: 3, rate: 0.3333, note: '' },
    ],
  };
}

function backlogPayload(): WorkflowBacklog {
  return {
    version: 'v1',
    generated_at: '2026-11-29T00:00:00+00:00',
    total_in_flight: 3,
    items: [
      { key: 'pending_intel', count: 1, oldest_ref: 'I1', oldest_age_hours: 5 },
      { key: 'pending_advice', count: 1, oldest_ref: 'A1', oldest_age_hours: 3 },
      { key: 'open_cases', count: 1, oldest_ref: 'C1', oldest_age_hours: 30 },
      { key: 'running_runs', count: 0, oldest_ref: null, oldest_age_hours: null },
    ],
  };
}

function slaPayload(): SlaListResponse {
  return {
    version: 'v1',
    summary: { active: 2, overdue: 1 },
    items: [
      {
        id: 'S1', tracked_ref: 'INTEL1', ref_type: 'intel', sla_type: 'vuln_fix',
        title: 'CVE-2026-0001 修复', due_at: '2026-11-30T00:00:00+00:00', status: 'overdue',
        remind_policy: { lead_hours: 24 }, last_reminded_at: null,
        created_at: '2026-11-29T00:00:00+00:00', updated_at: '2026-11-29T00:00:00+00:00',
      },
      {
        id: 'S2', tracked_ref: 'P1/PCI DSS', ref_type: 'profile', sla_type: 'obligation_deadline',
        title: 'PCI DSS 合规', due_at: '2027-02-01T00:00:00+00:00', status: 'active',
        remind_policy: { lead_hours: 24 }, last_reminded_at: null,
        created_at: '2026-11-29T00:00:00+00:00', updated_at: '2026-11-29T00:00:00+00:00',
      },
    ],
  };
}

function briefPayload(period = 1): { version: string; items: WorkflowBrief[] } {
  return {
    version: 'v1',
    items: [
      {
        id: `wb-2026-11-2${period}`,
        brief_date: `2026-11-2${period}`,
        period_no: period,
        body_md: '# 工作流日报\n\n## 摘要\n本期新增情报 3 条。',
        stats: {},
        status: 'published',
        source: 'watchdog',
        created_at: '2026-11-29T00:00:00+00:00',
      },
    ],
  };
}

function mockStore(opts: {
  funnel?: ReturnType<typeof funnelPayload> | null;
  backlog?: ReturnType<typeof backlogPayload>;
  sla?: ReturnType<typeof slaPayload>;
  briefs?: ReturnType<typeof briefPayload>;
} = {}) {
  const state = {
    briefs: opts.briefs ?? briefPayload(),
    fail: opts.funnel === null,
  };
  mockFetch.mockImplementation((url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (url === '/api/v1/workflow/briefs/generate' && method === 'POST') {
      const next = state.briefs.items.length + 1;
      state.briefs = briefPayload(next);
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', brief: state.briefs.items[0] }) });
    }
    if (url === '/api/v1/workflow/slas/sync' && method === 'POST') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', created: 2, updated: 1 }) });
    }
    if (url === '/api/v1/workflow/slas/evaluate' && method === 'POST') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', overdue: 1, reminded: 2 }) });
    }
    if (url === '/api/v1/workflow/briefs/backfill' && method === 'POST') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ version: 'v1', items: [state.briefs.items[0]] }) });
    }
    if (state.fail) {
      return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ message: 'boom' }) });
    }
    if (url.startsWith('/api/v1/workflow/funnel')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(opts.funnel ?? funnelPayload()) });
    }
    if (url === '/api/v1/workflow/backlog') {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(opts.backlog ?? backlogPayload()) });
    }
    if (url.startsWith('/api/v1/workflow/slas')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(opts.sla ?? slaPayload()) });
    }
    if (url.startsWith('/api/v1/workflow/briefs')) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(state.briefs) });
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ message: 'not found' }) });
  });
}

describe('WorkflowOverviewPanel', () => {
  beforeEach(() => { mockFetch.mockReset(); });

  it('默认折叠: 不加载数据, toggle aria-expanded=false', () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    expect(screen.getByTestId('workflow-toggle')).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByTestId('workflow-funnel')).not.toBeInTheDocument();
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it('展开后渲染漏斗 / 积压 / SLA / 日报 + 摘要', async () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-funnel')).toBeInTheDocument());
    expect(screen.getAllByTestId('funnel-stage')).toHaveLength(3);
    expect(screen.getByTestId('workflow-funnel')).toHaveTextContent('50.0%');
    expect(screen.getAllByTestId('backlog-group')).toHaveLength(4);
    expect(screen.getAllByTestId('sla-row')).toHaveLength(2);
    expect(screen.getByTestId('workflow-brief')).toHaveTextContent('第 1 期');
    expect(screen.getByTestId('workflow-summary')).toHaveTextContent('在途 3');
    expect(screen.getByTestId('workflow-summary')).toHaveTextContent('逾期 1');
  });

  it('全空数据展示空态引导', async () => {
    mockStore({
      funnel: {
        version: 'v1', window_days: 30, intel_total: 0, triage_latency: null,
        stages: [
          { from: 'hotspot', to: 'intel', label: 'a', numerator: 0, denominator: 0, rate: null, note: '' },
        ],
      },
      backlog: { version: 'v1', generated_at: '', total_in_flight: 0, items: [] },
      sla: { version: 'v1', summary: {}, items: [] },
      briefs: { version: 'v1', items: [] },
    });
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-empty')).toBeInTheDocument());
  });

  it('加载失败展示 role=alert 错误态', async () => {
    mockStore({ funnel: null });
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-error')).toHaveTextContent('boom'));
  });

  it('生成日报: POST /briefs/generate 并回报期号', async () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-funnel')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('workflow-generate-brief'));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('已生成第 2 期日报'));

    const post = mockFetch.mock.calls.find(
      ([url, init]) => url === '/api/v1/workflow/briefs/generate' && init?.method === 'POST',
    );
    expect(post).toBeDefined();
  });

  // ── item 42: 点击级动作断言 (聚类 3.7「运行分析/生成日报」双入口现状) ──
  it('点「重算 SLA」→ sync SLA 动作回报「SLA 重算完成」', async () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-sla')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('workflow-sync-sla'));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('SLA 重算完成'));
  });

  it('点「回填 5 期」→ backfill 动作回报「已回填 N 期日报」', async () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-brief')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('workflow-backfill'));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('已回填 1 期日报'));
  });

  it('「生成日报」与「评估逾期」两入口各自 POST 独立端点 (双入口不合并现状)', async () => {
    mockStore();
    render(<WorkflowOverviewPanel />);
    fireEvent.click(screen.getByTestId('workflow-toggle'));
    await waitFor(() => expect(screen.getByTestId('workflow-funnel')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('workflow-evaluate-sla'));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('SLA 评估完成'));
    const evalPost = mockFetch.mock.calls.find(
      ([url, init]) => url === '/api/v1/workflow/slas/evaluate' && init?.method === 'POST',
    );
    expect(evalPost).toBeDefined();

    // 生成日报入口仍可达且打独立端点
    fireEvent.click(screen.getByTestId('workflow-generate-brief'));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('已生成第 2 期日报'));
  });
});