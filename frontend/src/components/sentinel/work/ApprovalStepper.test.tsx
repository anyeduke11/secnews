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
  it('渲染六步: ① ready 显「批准」按钮, done 显完成, pending 无按钮', async () => {
    mockFetches(mkFlow(['ready', 'pending', 'pending', 'pending', 'pending', 'pending']));
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getAllByTestId(/^approval-step-/)).toHaveLength(6));
    expect(screen.getByTestId('approval-advance-adopt')).toHaveTextContent('批准');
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

  it('初始加载失败 → 显式错误 + 重试, 不伪装成「暂无可走审批链的建议」', async () => {
    vi.mocked(listAdvice).mockRejectedValueOnce(new Error('synthetic list failure'));
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-load-error')).toHaveTextContent('synthetic list failure'));
    expect(screen.queryByTestId('approval-empty')).toBeNull();
    mockFetches(mkFlow(['ready', 'pending', 'pending', 'pending', 'pending', 'pending']));
    fireEvent.click(screen.getByTestId('approval-retry'));
    await waitFor(() => expect(screen.getByTestId('approval-advance-adopt')).toBeInTheDocument());
    expect(screen.queryByTestId('approval-load-error')).toBeNull();
  });

  // ── item 43: 聚类 3.10「批准/执行本步」术语统一 ── next 步「批准」, 其余 ready 步「执行」 ──
  it('「批准」仅标 next 动作步; 其余 ready 步显「执行」亦可点击推进', async () => {
    // ① done ② ready ③ ready: next=case → ②「批准」③「执行」
    mockFetches(mkFlow(['done', 'ready', 'ready', 'pending', 'pending', 'pending']));
    const after = mkFlow(['done', 'done', 'done', 'ready', 'pending', 'pending']);
    vi.mocked(advanceAdviceFlow).mockResolvedValue({
      ...after, step: 'judgment', ok: true, detail: '研判已发布', artifact: null,
    });
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-advance-case')).toBeInTheDocument());
    expect(screen.getByTestId('approval-advance-case')).toHaveTextContent('批准');
    expect(screen.getByTestId('approval-advance-judgment')).toHaveTextContent('执行');

    // 点 ready 的 ③ (非 next) 仍推进
    fireEvent.click(screen.getByTestId('approval-advance-judgment'));
    await waitFor(() => expect(advanceAdviceFlow).toHaveBeenCalledWith('ADV-1', 'judgment'));
    await waitFor(() => expect(screen.getByTestId('approval-receipt')).toBeInTheDocument());
    expect(screen.getByTestId('approval-step-judgment')).toHaveTextContent('✓');
  });

  it('六步全 done → 无推进按钮, run_ref 回执可见 (终态)', async () => {
    mockFetches(mkFlow(['done', 'done', 'done', 'done', 'done', 'done']));
    render(<ApprovalStepper />);
    await waitFor(() => expect(screen.getByTestId('approval-progress')).toHaveTextContent('已完成 6/6'));
    expect(screen.queryByTestId(/approval-advance-/)).toBeNull();
    expect(screen.getByTestId('approval-run-ref')).toBeInTheDocument();
  });
});
