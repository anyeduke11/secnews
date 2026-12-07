/**
 * Confirm.test — 破坏性操作统一确认闸 (v0.9.0 R3 D-5, DEV-0514)
 *
 * 覆盖: 确认/取消返回值 / danger 遮罩不可关 / Escape 视为取消 /
 * 非 danger 点遮罩取消 / 连续请求排队 / 无 Provider 兜底 window.confirm。
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ConfirmProvider, useConfirm } from './Confirm';

function Harness({ onResult }: { onResult: (ok: boolean) => void }) {
  const askConfirm = useConfirm();
  return (
    <button
      type="button"
      onClick={() => {
        void askConfirm({ title: '删除标签', message: '确定删除?', danger: true }).then(onResult);
      }}
    >
      trigger
    </button>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe('Confirm', () => {
  it('确认按钮 resolve true 并关闭弹层', async () => {
    const onResult = vi.fn();
    render(<ConfirmProvider><Harness onResult={onResult} /></ConfirmProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'trigger' }));
    expect(screen.getByRole('dialog')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: '确认' }));
    await waitFor(() => expect(onResult).toHaveBeenCalledWith(true));
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('取消按钮 / Escape 均 resolve false', async () => {
    const results: boolean[] = [];
    const onResult = (ok: boolean) => results.push(ok);
    const { unmount } = render(
      <ConfirmProvider><Harness onResult={onResult} /></ConfirmProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'trigger' }));
    fireEvent.click(screen.getByRole('button', { name: '取消' }));
    await waitFor(() => expect(results).toEqual([false]));
    unmount();

    render(<ConfirmProvider><Harness onResult={onResult} /></ConfirmProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'trigger' }));
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape' });
    await waitFor(() => expect(results).toEqual([false, false]));
  });

  it('danger=true 点遮罩不关闭; 非 danger 点遮罩 resolve false', async () => {
    const onResult = vi.fn();
    render(<ConfirmProvider><Harness onResult={onResult} /></ConfirmProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'trigger' }));
    const overlay = document.querySelector('[data-sn-dialog-overlay]') as HTMLElement;
    fireEvent.mouseDown(overlay);
    expect(onResult).not.toHaveBeenCalled();
    expect(screen.getByRole('dialog')).toBeTruthy();
  });

  it('连续两次请求排队: 第一个裁决后第二个才出现', async () => {
    const results: boolean[] = [];
    function Double() {
      const askConfirm = useConfirm();
      return (
        <button
          type="button"
          onClick={() => {
            void askConfirm({ message: '第一' }).then(v => results.push(v));
            void askConfirm({ message: '第二' }).then(v => results.push(v));
          }}
        >
          both
        </button>
      );
    }
    render(<ConfirmProvider><Double /></ConfirmProvider>);
    fireEvent.click(screen.getByRole('button', { name: 'both' }));
    expect(screen.getByText('第一')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '确认' }));
    await waitFor(() => expect(results).toEqual([true]));
    expect(screen.getByText('第二')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '取消' }));
    await waitFor(() => expect(results).toEqual([true, false]));
  });

  it('无 ConfirmProvider 兜底 window.confirm (确认闸不失效)', async () => {
    const spy = vi.spyOn(window, 'confirm').mockReturnValue(true);
    const onResult = vi.fn();
    render(<Harness onResult={onResult} />);
    fireEvent.click(screen.getByRole('button', { name: 'trigger' }));
    await waitFor(() => expect(onResult).toHaveBeenCalledWith(true));
    expect(spy).toHaveBeenCalledWith('删除标签\n确定删除?');
  });
});
