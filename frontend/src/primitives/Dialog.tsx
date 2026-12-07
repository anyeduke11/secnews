/**
 * Dialog — L1 弹层原语 (v0.9.0 R3 D-5, DEV-0514)
 *
 * 全站弹层唯一入口, 替代散落的自造 fixed inset-0 遮罩 (zIndex 50/60/80 混用)。
 * 职责边界:
 *  - 行为统一: role=dialog + aria-modal、Escape 关闭 (输入态豁免)、
 *    Tab 焦点圈定 (focus trap)、backdrop 关闭、开闭焦点归还。
 *  - z-index 统一走 `--z-modal` (tokens.css: 400), 禁止组件硬编码。
 *  - 定位: overlay = fixed 全屏 flex; panel = `m-auto` 居中 (不依赖
 *    items/justify 的 CSS 输出顺序, 消费方可用 ml-auto/mr-0 做右侧抽屉)。
 *  - 皮肤 (背景/圆角/边框/内边距) 100% 由消费方 className / overlayClassName
 *    提供 — 原语不携带视觉, 保证 tech-modal / ac-rv-modal 等既有皮肤无损迁入。
 *  - portal 默认挂 body; 依赖 `.sentinel` 作用域皮肤的弹层 (如 ReviewOverlay)
 *    传 portal={false} 原位渲染, 样式与嵌套上下文不变。
 *
 * 原则 P4: 破坏性操作确认请用 Confirm.tsx (内部复用本原语)。
 */
import React, { useCallback, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

/** 输入态元素: 用户正在打字时 Escape 不关闭弹层 (ReviewOverlay 同款保护, 上收为原语默认行为) */
function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable;
}

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

export interface DialogProps {
  open: boolean;
  onClose: () => void;
  /** aria-labelledby 目标元素 id (标题) — 与 ariaLabel 二选一 */
  labelledBy?: string;
  /** 无可见标题时的无障碍名 */
  ariaLabel?: string;
  /** 点遮罩关闭, 默认 true (破坏性确认请传 false) */
  closeOnBackdrop?: boolean;
  /** Escape 关闭, 默认 true (输入态自动豁免) */
  closeOnEsc?: boolean;
  /** 是否 portal 到 body; 依赖祖先作用域 CSS (如 .sentinel) 的弹层传 false 原位渲染 */
  portal?: boolean;
  /** panel 皮肤类 (宽度/圆角/背景等由消费方给; 居中由内置 m-auto 提供) */
  className?: string;
  /** 遮罩皮肤类 (背景色等) */
  overlayClassName?: string;
  /** panel 的 data-testid (供既有测试定位) */
  testId?: string;
  children: React.ReactNode;
}

export function Dialog({
  open,
  onClose,
  labelledBy,
  ariaLabel,
  closeOnBackdrop = true,
  closeOnEsc = true,
  portal = true,
  className = '',
  overlayClassName = '',
  testId,
  children,
}: DialogProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const restoreRef = useRef<HTMLElement | null>(null);

  // 打开: 记录触发元素并聚焦面板 (useEffect 在 DOM commit 后运行);
  // 关闭/卸载: 归还焦点
  useEffect(() => {
    if (!open) return;
    restoreRef.current = document.activeElement as HTMLElement | null;
    panelRef.current?.focus();
    return () => {
      const el = restoreRef.current;
      if (el && document.contains(el)) el.focus();
    };
  }, [open]);

  // Escape 关闭 (输入态豁免) + Tab 焦点圈定
  const onKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (closeOnEsc && e.key === 'Escape' && !isEditableTarget(e.target)) {
        e.stopPropagation();
        onClose();
        return;
      }
      if (e.key !== 'Tab') return;
      const panel = panelRef.current;
      if (!panel) return;
      const focusables = Array.from(
        panel.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)
      ).filter(el => el.offsetParent !== null || el === document.activeElement);
      if (focusables.length === 0) {
        e.preventDefault();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement as HTMLElement | null;
      if (e.shiftKey && (active === first || active === panel || !panel.contains(active))) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    },
    [closeOnEsc, onClose]
  );

  if (!open || (portal && typeof document === 'undefined')) return null;

  const overlay = (
    <div
      className={`fixed inset-0 flex ${overlayClassName}`}
      style={{ zIndex: 'var(--z-modal)' }}
      data-sn-dialog-overlay=""
      onMouseDown={
        closeOnBackdrop
          ? (e => {
              if (e.target === e.currentTarget) onClose();
            })
          : undefined
      }
    >
      {/* 遮罩层视觉 (半透明背景) 由 overlayClassName 给出; 这里不加额外层,
          panel 直接是 flex 子项 m-auto 居中 */}
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        tabIndex={-1}
        aria-labelledby={labelledBy}
        aria-label={ariaLabel}
        className={`relative outline-none m-auto ${className}`}
        data-sn-dialog=""
        data-testid={testId}
        onMouseDown={e => e.stopPropagation()}
        onKeyDown={onKeyDown}
      >
        {children}
      </div>
    </div>
  );

  return portal ? createPortal(overlay, document.body) : overlay;
}

export default Dialog;
