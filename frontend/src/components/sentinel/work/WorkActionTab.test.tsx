/**
 * WorkActionTab colocated 测试 (item 42 — Top 10 聚类 3.1「/action 同屏入口」+
 * 聚类 3.10「批准」现状钉死)。
 *
 * 契约 (消融分析 §6 #1 → item 43 决策表): /action 入口统一为「去行动」:
 * - SLA 行「去行动」→ /action
 * - handoff「去行动」→ /action
 * - advice 卡「去行动」→ onGoAction(id)
 * - CAPABILITY_CARDS 导航卡 → 各 to 路由 (Link, preventDefault 后 navigate)
 * 本批只测现状, 不动源码。
 */
import { fireEvent, render, screen } from '@testing-library/react';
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
        adviceCounts={{ 'draft:protection': 1 }}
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
  // item 43: 三处入口已统一为「去行动」(文案合并, 不删入口) — 用例按结构定位各入口
  it('SLA 行「去行动」→ navigate /action', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(document.querySelector('[data-testid="work-action-task-brief"]') as HTMLElement);
    expect(mockNavigate).toHaveBeenCalledWith('/action');
  });

  it('handoff「去行动」→ navigate /action', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(document.querySelector('[data-testid="work-action-handoff"]') as HTMLElement);
    expect(mockNavigate).toHaveBeenCalledWith('/action');
  });

  it('advice 卡「去行动」→ onGoAction(id) 不导航', async () => {
    const onGoAction = vi.fn();
    render_({ onGoAction });
    await userEvent.setup().click(document.querySelector('[data-testid="work-action-primary"]') as HTMLElement);
    expect(onGoAction).toHaveBeenCalledWith('ADV-1');
    expect(mockNavigate).not.toHaveBeenCalled();
  });

  it('能力导航卡点击 → navigate 到卡上路由 (知识库)', async () => {
    const user = userEvent.setup();
    render_();
    await user.click(screen.getByText('知识库'));
    expect(mockNavigate).toHaveBeenCalledWith('/knowledge');
  });

  it('空态: 无 SLA 与无 advice 时显诚实空文案, 行级「去行动」按钮缺席 (handoff 主入口保留)', () => {
    render_({ slas: [], advice: [] });
    expect(screen.getByText(/SLA 队列为空/)).toBeInTheDocument();
    expect(screen.getByText(/暂无待确认建议/)).toBeInTheDocument();
    expect(document.querySelector('[data-testid="work-action-task-brief"]')).toBeNull();
    expect(document.querySelector('[data-testid="work-action-primary"]')).toBeNull();
    // handoff 区统一入口仍在 (P3 持久入口不丢)
    expect(document.querySelector('[data-testid="work-action-handoff"]')).toBeTruthy();
  });

  it('SLA 加载失败 → role=alert + 重试, 不伪装成「SLA 队列为空」', () => {
    const onRetrySlas = vi.fn();
    render_({ slas: [], slaError: 'synthetic sla failure', onRetrySlas });
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('本周行动加载失败');
    expect(alert).toHaveTextContent('synthetic sla failure');
    expect(screen.queryByText(/SLA 队列为空/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '重试加载本周行动（SLA）' }));
    expect(onRetrySlas).toHaveBeenCalledTimes(1);
  });

  it('行动建议加载失败 → role=alert + 重试, 不伪装成「暂无待确认建议」', () => {
    const onRetryAdvice = vi.fn();
    render_({ advice: [], adviceError: 'synthetic advice failure', onRetryAdvice });
    expect(screen.getByText(/行动建议加载失败/)).toBeInTheDocument();
    expect(screen.queryByText(/暂无待确认建议/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '重试加载行动建议' }));
    expect(onRetryAdvice).toHaveBeenCalledTimes(1);
  });

  it('能力验证计数失败 → 显示失败原因而不是沉默的「—」', () => {
    render_({
      ability: [{ label: '今日情报', value: null, note: '滚动 24h 收录', error: 'synthetic metric failure' }],
    });
    expect(screen.getByText('加载失败：synthetic metric failure')).toBeInTheDocument();
  });

  it('SLA 加载中 → 计数显示加载占位, 不误显「0 项跟踪中」', () => {
    render_({ slas: [], slasLoading: true });
    expect(screen.getByTestId('work-sla-count')).toHaveTextContent('加载中…');
    expect(screen.queryByText(/0 项跟踪中/)).toBeNull();
    expect(screen.getByText(/正在加载 SLA 队列/)).toBeInTheDocument();
  });

  it('SLA 加载失败 → 计数显示「— 项跟踪中」而非 0, 错误 + 重试仍在', () => {
    const onRetrySlas = vi.fn();
    render_({ slas: [], slaError: 'synthetic sla failure', onRetrySlas });
    expect(screen.getByTestId('work-sla-count')).toHaveTextContent('— 项跟踪中');
    expect(screen.queryByText(/0 项跟踪中/)).toBeNull();
    expect(screen.getByRole('alert')).toHaveTextContent('本周行动加载失败');
    expect(onRetrySlas).not.toHaveBeenCalled();
  });

  it('行动建议加载中 → 完成率显示加载占位, 不误显「0% 完成」', () => {
    render_({ advice: [], adviceCounts: null, adviceLoading: true });
    expect(screen.getByTestId('work-advice-progress')).toHaveTextContent('加载中…');
    expect(screen.queryByText(/0% 完成/)).toBeNull();
    expect(screen.getByText(/正在加载行动建议/)).toBeInTheDocument();
  });

  it('行动建议加载失败 → 完成率显示「— 完成」而非 0%, 错误 + 重试仍在', () => {
    const onRetryAdvice = vi.fn();
    render_({ advice: [], adviceCounts: null, adviceError: 'synthetic advice failure', onRetryAdvice });
    expect(screen.getByTestId('work-advice-progress')).toHaveTextContent('— 完成');
    expect(screen.queryByText(/0% 完成/)).toBeNull();
    expect(screen.getByText(/行动建议加载失败/)).toBeInTheDocument();
    expect(onRetryAdvice).not.toHaveBeenCalled();
  });

  it('能力格加载失败 + 提供 onRetry → 点击格内重试触发回调, 值仍为 —', () => {
    const onRetry = vi.fn();
    render_({
      ability: [{ label: '知识库条目', value: null, note: '全量总数', error: 'synthetic context failure', onRetry }],
    });
    const cell = document.querySelector('[data-ability-label="知识库条目"]') as HTMLElement;
    expect(cell).toHaveTextContent('加载失败：synthetic context failure');
    expect(cell.querySelector('strong')?.textContent).toBe('—');
    const retry = cell.querySelector('[data-testid="ability-retry-知识库条目"]') as HTMLButtonElement;
    expect(retry).toHaveAttribute('aria-label', '重试加载知识库条目');
    fireEvent.click(retry);
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('能力格加载中 → 值显示 … 与加载说明, 不显示假零 0', () => {
    render_({
      ability: [{ label: '今日情报', value: null, note: '滚动 24h 收录', loading: true }],
    });
    const cell = document.querySelector('[data-ability-label="今日情报"]') as HTMLElement;
    expect(cell.querySelector('strong')?.textContent).toBe('…');
    expect(cell).toHaveTextContent('加载中…');
    expect(cell).toHaveAttribute('aria-busy', 'true');
    expect(cell.querySelector('strong')?.textContent).not.toBe('0');
  });
});
