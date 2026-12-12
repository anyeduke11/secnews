/** RecallKnowledgeSection 组件测试 (v0.11.0 FR-7 复用回执三动作)。 */
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { KnowledgeRecallCandidate } from '../../../api/v1';
import { RecallKnowledgeSection } from './RecallKnowledgeSection';

const cand = (id: string, title: string): KnowledgeRecallCandidate => ({
  id, title, kind: 'pattern', revision: 1, score: 3, reasons: ['关键词 3 命中'],
});

describe('RecallKnowledgeSection (FR-7 三动作)', () => {
  it('空候选不渲染', () => {
    const { container } = render(
      <RecallKnowledgeSection candidates={[]} decisions={{}} onDecision={vi.fn()} />,
    );
    expect(container.innerHTML).toBe('');
  });

  it('未决候选展示 采用/跳过/拒绝 三按钮并携带正确 decision', () => {
    const onDecision = vi.fn();
    const k = cand('K'.repeat(26), 'Log4j 处置手册');
    render(<RecallKnowledgeSection candidates={[k]} decisions={{}} onDecision={onDecision} />);
    fireEvent.click(screen.getByTestId('recall-adopt-btn'));
    fireEvent.click(screen.getByTestId('recall-skip-btn'));
    fireEvent.click(screen.getByTestId('recall-reject-btn'));
    expect(onDecision).toHaveBeenNthCalledWith(1, k, 'adopted');
    expect(onDecision).toHaveBeenNthCalledWith(2, k, 'skipped');
    expect(onDecision).toHaveBeenNthCalledWith(3, k, 'rejected');
  });

  it('已决候选以三态徽标替代按钮 (adopted/skipped/rejected)', () => {
    const k1 = cand('K'.repeat(26), '甲');
    const k2 = cand('M'.repeat(26), '乙');
    const k3 = cand('N'.repeat(26), '丙');
    render(
      <RecallKnowledgeSection
        candidates={[k1, k2, k3]}
        decisions={{ [k1.id]: 'adopted', [k2.id]: 'skipped', [k3.id]: 'rejected' }}
        onDecision={vi.fn()}
      />,
    );
    expect(screen.getByText('已采用')).toBeInTheDocument();
    expect(screen.getByText('已跳过')).toBeInTheDocument();
    expect(screen.getByText('已拒绝')).toBeInTheDocument();
    expect(screen.queryByTestId('recall-adopt-btn')).not.toBeInTheDocument();
    expect(screen.queryByTestId('recall-skip-btn')).not.toBeInTheDocument();
    expect(screen.queryByTestId('recall-reject-btn')).not.toBeInTheDocument();
  });

  it('my_decision 回填: decisions 为空时既有决策仍展示徽标, 未决项按钮保留 (R1 P3-2 跨刷新)', () => {
    const decided = { ...cand('K'.repeat(26), '既有采用'), my_decision: 'adopted' as const };
    const fresh = cand('M'.repeat(26), '未决项');
    const onDecision = vi.fn();
    render(<RecallKnowledgeSection candidates={[decided, fresh]} decisions={{}} onDecision={onDecision} />);
    expect(screen.getByText('已采用')).toBeInTheDocument();
    // 仅未决项渲染按钮 — 点击携带该候选本体
    fireEvent.click(screen.getByTestId('recall-adopt-btn'));
    expect(onDecision).toHaveBeenCalledWith(fresh, 'adopted');
    expect(screen.getAllByTestId('recall-adopt-btn')).toHaveLength(1);
  });
});
