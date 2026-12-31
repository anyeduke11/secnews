/**
 * ApprovalDraftCard colocated 测试 (item 42 — Top 10 聚类 3.10「批准/执行本步」现状钉死)。
 *
 * 契约 (消融分析 §6 #5): 签收卡两条主路径 —
 * - 批准: 「批准」(武装) → 「确认批准？将生成双签 Run」→ approveProposal(id, reviewer[, editedPayload])
 * - 驳回: 「驳回」(展开理由) → 空理由禁用「确认驳回」→ 填理由 → rejectProposal(id, reviewer, reason)
 */
import { render, screen, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../api/proposals', () => ({
  approveProposal: vi.fn(),
  rejectProposal: vi.fn(),
}));

import { ApprovalDraftCard } from './ApprovalDraftCard';
import { approveProposal, rejectProposal, type Proposal } from '../../api/proposals';

const proposal = (over: Partial<Proposal> = {}): Proposal => ({
  id: 'P1',
  case_id: null,
  source: 'copilot',
  kind: 'judgment_draft',
  payload: { title: '研判草稿', severity: 'high' },
  evidence_ids: ['E1', 'E2'],
  prompt_version: null,
  status: 'draft',
  error_msg: null,
  reject_reason: null,
  reviewed_by: null,
  reviewed_at: null,
  run_id: null,
  ...over,
});

const renderCard = (p: Proposal = proposal(), onSettled = vi.fn()) =>
  render(<ApprovalDraftCard p={p} onSettled={onSettled} />);

beforeEach(() => { vi.clearAllMocks(); });

describe('ApprovalDraftCard — 批准 / 驳回现状 (聚类 3.10)', () => {
  it('批准: 武装 → 确认 → approveProposal(id, REVIEWER) 并 onSettled', async () => {
    vi.mocked(approveProposal).mockResolvedValue(proposal({ status: 'approved' }));
    const onSettled = vi.fn();
    renderCard(proposal(), onSettled);
    const user = userEvent.setup();

    // 未武装前无确认按钮
    expect(screen.queryByTestId('approve-confirm-btn')).toBeNull();
    await user.click(screen.getByTestId('approve-arm-btn'));
    const confirm = screen.getByTestId('approve-confirm-btn');
    expect(confirm).toHaveTextContent('确认批准？将生成双签 Run');

    await user.click(confirm);
    await vi.waitFor(() => expect(approveProposal).toHaveBeenCalledWith('P1', 'owner', undefined));
    expect(onSettled).toHaveBeenCalled();
  });

  it('批准: 编辑 JSON 合法 → approveProposal 带修订 payload', async () => {
    vi.mocked(approveProposal).mockResolvedValue(proposal({ status: 'approved' }));
    renderCard();
    const user = userEvent.setup();

    // 修订 summary 点击展开 textarea
    await user.click(screen.getByText('修订后批准（展开编辑 JSON）'));
    const json = screen.getByLabelText('修订提案 payload JSON') as HTMLTextAreaElement;
    await user.clear(json);
    fireEvent.change(json, { target: { value: '{"title":"研判草稿-已修订","severity":"critical"}' } });

    await user.click(screen.getByTestId('approve-arm-btn'));
    await user.click(screen.getByTestId('approve-confirm-btn'));
    await vi.waitFor(() =>
      expect(approveProposal).toHaveBeenCalledWith('P1', 'owner', { title: '研判草稿-已修订', severity: 'critical' }),
    );
  });

  it('驳回: 空理由禁用「确认驳回」; 填理由后 rejectProposal(id, REVIEWER, reason)', async () => {
    vi.mocked(rejectProposal).mockResolvedValue(proposal({ status: 'rejected' }));
    renderCard();
    const user = userEvent.setup();

    await user.click(screen.getByTestId('reject-arm-btn'));
    const confirm = screen.getByTestId('reject-confirm-btn');
    expect(confirm).toBeDisabled();

    await user.type(screen.getByLabelText('驳回原因'), '证据不足');
    expect(confirm).toBeEnabled();
    await user.click(confirm);
    await vi.waitFor(() => expect(rejectProposal).toHaveBeenCalledWith('P1', 'owner', '证据不足'));
  });

  it('驳回理由边界: 恰好 MAX (200) 字可提交, 240 字超限禁用', async () => {
    vi.mocked(rejectProposal).mockResolvedValue(proposal({ status: 'rejected' }));
    renderCard();
    const user = userEvent.setup();

    await user.click(screen.getByTestId('reject-arm-btn'));
    await user.click(screen.getByLabelText('驳回原因'));
    fireEvent.change(screen.getByLabelText('驳回原因'), { target: { value: 'a'.repeat(200) } });
    expect(screen.getByTestId('reject-confirm-btn')).toBeEnabled();
    await user.click(screen.getByTestId('reject-confirm-btn'));
    await vi.waitFor(() => expect(rejectProposal).toHaveBeenCalledWith('P1', 'owner', 'a'.repeat(200)));

    // 同卡继续: 240 字 > MAX 200 → 禁用, 不发请求
    const reason = screen.getByLabelText('驳回原因');
    fireEvent.change(reason, { target: { value: 'a'.repeat(240) } });
    expect(screen.getByTestId('reject-confirm-btn')).toBeDisabled();
    expect(rejectProposal).toHaveBeenCalledTimes(1);
  });
});
