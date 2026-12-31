/**
 * WorkActionTab colocated 测试 (item 42 — Top 10 聚类 3.1「/action 同屏入口」+
 * 聚类 3.10「批准」现状钉死)。
 *
 * 契约 (消融分析 §6 #1): 本 tab 有多个「去」动作入口:
 * - SLA 行「处理」→ /action
 * - handoff「去行动队列」→ /action
 * - advice 卡「去处理」→ onGoAction(id)
 * - CAPABILITY_CARDS 导航卡 → 各 to 路由 (Link, preventDefault 后 navigate)
 * 本批只测现状, 不动源码。
 */
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>();
  return { ...actual, useNavigate: () => mockNavigate };
});

import { WorkActionTab, type AbilityCell } from './WorkActionTab';
import type { AdviceDraft } from '../../../api/advice';
import type { SlaRow } from '../../../api/workflow';

// 子面板 (WorkbenchKpiPanel / SuppressedItemsPanel) 各自发请求, 本测聚焦 tab 自身入口
vi.mock('../advice/WorkbenchKpiPanel', () => ({ WorkbenchKpiPanel: () => <div data-testid="kpi-panel-stub" /> }));
vi.mock('../advice/SuppressedItemsPanel', () => ({ SuppressedItemsPanel: () => null }));

const adviceDraft = (over: Partial<AdviceDraft> = {}): AdviceDraft => ({
  id: 'ADV-1',
  profile_ref: 'P1',
  intel_ref: 'INTEL1',
  knowledge_refs: [],
  advice_type: 'protection',
  body: { type: 'protection', items: ['封堵 IOA 横向移动'], rationale: null },
  match_score: 0.8,
  low_relevance: 0,
  provider: 'pi',
  status: 'draft',
  case_id: null,
  created_at: '2026-12-30T00:00:00+00:00',
  updated_at: '2026-12-30T00:00:00+00:00',
  allowed_actions: [],
  ...over,
});

const render_ = (over: Partial<Parameters<typeof WorkActionTab>[0]> = {}) =>
  render(
    <MemoryRouter>
      <WorkActionTab
        advice={[adviceDraft()]}
        adviceCounts={{ draft: 1 }}
        slas={[{ id: 'S1', title: '跟进 CVE-2026-1', sla_type: 'vuln_fix', due_at: '2027-01-05T00:00:00+00:00', status: 'active' } as SlaRow]}
        ability={[{ label: '今日情报', value: 3, note: '滚动 24h 收录' } as AbilityCell]}
        knowledgeTotal={10}
        onGoAction={vi.fn()}
        {...over}
      />
    </MemoryRouter>,
  );

beforeEach(() => { mockNavigate.mockClear(); });

describe('WorkActionTab — /action 同屏入口现状 (聚类 3.1)', () => {
  it('SLA 行「处理」→ navigate /action', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByRole('button', { name: '处理' }));
    expect(mockNavigate).toHaveBeenCalledWith('/action');
  });

  it('handoff「去行动队列」→ navigate /action', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByRole('button', { name: '去行动队列' }));
    expect(mockNavigate).toHaveBeenCalledWith('/action');
  });

  it('advice 卡「去处理」→ onGoAction(id) 不导航', async () => {
    const onGoAction = vi.fn();
    render_({ onGoAction });
    await userEvent.setup().click(screen.getByRole('button', { name: '去处理' }));
    expect(onGoAction).toHaveBeenCalledWith('ADV-1');
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('能力导航卡点击 → navigate 到卡上路由 (知识库)', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByText('知识库'));
    expect(mockNavigate).toHaveBeenCalledWith('/knowledge');
  });

  it('空态: 无 SLA 与无 advice 时显诚实空文案, 无「处理/去处理」按钮', () => {
    render_({ slas: [], advice: [] });
    expect(screen.getByText(/SLA 队列为空/)).toBeInTheDocument();
    expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '处理' })).toBeNull();
    expect(screen.queryByRole('button', { name: '去处理' })).toBeNull();
  });
});
