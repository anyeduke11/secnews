/** ApprovalStepper 组件测试 (v0.11.0 FR-5 审批一屏)。 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { FlowState } from '../../../api/advice';
import { ApprovalStepper } from './ApprovalStepper';

vi.mock('../../../api/advice', () => ({
  listAdvice: vi.fn(),
  getAdviceFlow: vi.fn(),
  advanceAdviceFlow: vi.fn(),
}));

import { advanceAdviceFlow, getAdviceFlow, listAdvice } from '../../../api/advice';

const mkFlow = (statuses: FlowState['steps'][number]['status'][]): FlowState => ({
  version: 'v1',
  advice_id: 'ADV-1',
  case_id: statuses[0] === 'done' ? 'CASE-1' : null,
  run_id: statuses[5] === 'done' ? 'run_1' : null,
  steps: (['adopt', 'case', 'judgment', 'action', 'run', 'plan'] as const)
    .map((key, i) => ({ n: i + 1, key, label: `①②③④⑤⑥`[i] + ` ${key}`, status: statuses[i], detail: '' })),
});

const mockFetches = (flow: FlowState) => {
  vi.mocked(listAdvice).mockResolvedValue({
    version: 'v1', counts: {}, total: 1,
    items: [{ id: 'ADV-1', status: 'confirmed', case_id: null } as never],
  } as never);
  vi.mocked(getAdviceFlow).mockResolvedValue(flow);
};

beforeEach(() => { vi.clearAllMocks(); });

describe('ApprovalStepper', () => {
  it('渲染六步: ① ready 显「执行本步」按钮, done 显完成, pending 无按钮', async () => {
    mockFetches(mkFlow(['ready', 'pending', 'pending', 'pending', 'pending', 'pending']));
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getAllByTestId(/^approval-step-/)).toHaveLength(6));
    expect(screen.getByTestId('approval-advance-adopt')).toHaveTextContent('执行本步');
    expect(screen.queryByTestId('approval-advance-judgment')).not.toBeInTheDocument();
    expect(screen.getByTestId('approval-progress')).toHaveTextContent('已完成 0/6');
  });

  it('点①: POST advance → 用响应刷新六步, 回执可见, 进度 1/6', async () => {
    mockFetches(mkFlow(['ready', 'pending', 'pending', 'pending', 'pending', 'pending']));
    const after = mkFlow(['done', 'ready', 'pending', 'pending', 'pending', 'pending']);
    // apiAdvice 层已把真实 {flow:{steps}} 解包为平铺 FlowState；mock 保持解包后形状
    vi.mocked(advanceAdviceFlow).mockResolvedValue({ ...after, step: 'adopt', ok: true, detail: '已确认并立项', artifact: { type: 'case', id: 'CASE-1' } });
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-advance-adopt')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('approval-advance-adopt'));
    await waitFor(() => expect(advanceAdviceFlow).toHaveBeenCalledWith('ADV-1', 'adopt'));
    await waitFor(() => expect(screen.getByTestId('approval-receipt')).toHaveTextContent('已确认并立项'));
    expect(screen.getByTestId('approval-progress')).toHaveTextContent('已完成 1/6');
    expect(screen.getByTestId('approval-step-adopt')).toHaveTextContent('✓');
    expect(screen.getByTestId('approval-step-case')).toHaveTextContent('▶');
  });

  it('步失败 (409/424): 错误回执可见可重试, 六步保持原态', async () => {
    mockFetches(mkFlow(['done', 'done', 'ready', 'pending', 'pending', 'pending']));
    vi.mocked(advanceAdviceFlow).mockRejectedValue(new Error('LLM 不可用 (503)'));
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-advance-judgment')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('approval-advance-judgment'));
    await waitFor(() => expect(screen.getByTestId('approval-error')).toHaveTextContent('LLM 不可用 (503)'));
    expect(screen.getByTestId('approval-error')).toHaveTextContent('可重试');
    // 重试入口仍在 (三态: ready 不因失败消失)
    expect(screen.getByTestId('approval-advance-judgment')).toBeInTheDocument();
  });

  it('无建议可走链 → 诚实空态', async () => {
    vi.mocked(listAdvice).mockResolvedValue({ version: 'v1', counts: {}, total: 0, items: [] } as never);
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-empty')).toBeInTheDocument());
    expect(getAdviceFlow).not.toHaveBeenCalled();
  });
});
