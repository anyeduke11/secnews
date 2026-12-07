/**
 * Dialog.test — L1 弹层原语行为验证 (v0.9.0 R3 D-5, DEV-0514)
 *
 * 覆盖: 渲染开关 / a11y 属性 / portal 与原位渲染 / 遮罩关闭 /
 * Escape 关闭与输入态豁免 / closeOnEsc 与 closeOnBackdrop 开关。
 * (焦点圈定依赖 offsetParent, jsdom 恒 null, 不在单测断言)
 */
import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { Dialog } from './Dialog';

const overlayOf = (panel: HTMLElement): HTMLElement => {
  const overlay = panel.closest('[data-sn-dialog-overlay]');
  if (!overlay) throw new Error('overlay not found');
  return overlay as HTMLElement;
};

describe('Dialog', () => {
  it('open=false 不渲染; open=true 提供 role=dialog + aria-modal + testId', () => {
    const { rerender } = render(
      <Dialog open={false} onClose={() => {}} testId="dlg">x</Dialog>,
    );
    expect(screen.queryByTestId('dlg')).toBeNull();

    rerender(<Dialog open onClose={() => {}} testId="dlg" ariaLabel="测试弹层">x</Dialog>);
    const panel = screen.getByTestId('dlg');
    expect(panel.getAttribute('role')).toBe('dialog');
    expect(panel.getAttribute('aria-modal')).toBe('true');
    expect(panel.getAttribute('aria-label')).toBe('测试弹层');
    expect(panel.getAttribute('data-sn-dialog')).toBe('');
  });

  it('portal=true 挂 body; portal=false 原位渲染 (保留祖先作用域)', () => {
    const { unmount } = render(
      <div data-testid="host">
        <Dialog open onClose={() => {}} testId="dlg-portal">a</Dialog>
      </div>,
    );
    expect(screen.getByTestId('host').contains(screen.getByTestId('dlg-portal'))).toBe(false);
    unmount();

    render(
      <div data-testid="host">
        <Dialog open onClose={() => {}} testId="dlg-inline" portal={false}>a</Dialog>
      </div>,
    );
    expect(screen.getByTestId('host').contains(screen.getByTestId('dlg-inline'))).toBe(true);
  });

  it('点遮罩关闭; 点 panel 内部不触发 onClose', () => {
    const onClose = vi.fn();
    render(<Dialog open onClose={onClose} testId="dlg">内容</Dialog>);
    const panel = screen.getByTestId('dlg');

    fireEvent.mouseDown(panel); // panel mousedown stopPropagation
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.mouseDown(overlayOf(panel)); // e.target === currentTarget
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('closeOnBackdrop=false 时遮罩点击不关闭', () => {
    const onClose = vi.fn();
    render(<Dialog open onClose={onClose} closeOnBackdrop={false} testId="dlg">x</Dialog>);
    fireEvent.mouseDown(overlayOf(screen.getByTestId('dlg')));
    expect(onClose).not.toHaveBeenCalled();
  });

  it('Escape 关闭; 输入态 (input) Escape 豁免; closeOnEsc=false 不关闭', () => {
    const onClose = vi.fn();
    const { rerender } = render(
      <Dialog open onClose={onClose} testId="dlg">
        <input data-testid="box" defaultValue="" />
      </Dialog>,
    );
    const panel = screen.getByTestId('dlg');

    fireEvent.keyDown(screen.getByTestId('box'), { key: 'Escape' }); // 输入态豁免
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.keyDown(panel, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);

    rerender(
      <Dialog open onClose={onClose} closeOnEsc={false} testId="dlg">
        <input data-testid="box" defaultValue="" />
      </Dialog>,
    );
    fireEvent.keyDown(screen.getByTestId('dlg'), { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1); // 未再增加
  });
});
