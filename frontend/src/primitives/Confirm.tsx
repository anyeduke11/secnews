/**
 * Confirm — L1 破坏性操作确认原语 (v0.9.0 R3 D-5, DEV-0514)
 *
 * 替代散落的 `window.confirm` 与「裸奔」破坏性按钮 (无确认直接执行)。
 * Promise 化 API: `const ok = await confirm({ ... })`。
 * 复用 Dialog 原语 (role=dialog / Escape / 焦点圈定 / --z-modal)。
 *
 * Usage:
 *   const confirm = useConfirm();
 *   if (!(await confirm({ title: '删除标签', message: `删除「${t.label}」?`, danger: true }))) return;
 *   await api.deleteTag(t.id);
 *
 * 原则 P4 (自动化每一环留人工闸): 删除/清空/重置/退役类按钮必须先过本组件。
 */
import React, { createContext, useCallback, useContext, useRef, useState } from 'react';
import { Dialog } from './Dialog';

export interface ConfirmOptions {
  /** 标题 (可视 + aria-labelledby 锚点) */
  title?: string;
  /** 正文, 支持 React 节点 */
  message: React.ReactNode;
  confirmText?: string;
  cancelText?: string;
  /** 破坏性操作: 确认按钮红色强调 */
  danger?: boolean;
}

interface ConfirmEntry extends ConfirmOptions {
  resolve: (confirmed: boolean) => void;
}

interface ConfirmContextValue {
  confirm: (options: ConfirmOptions) => Promise<boolean>;
}

const ConfirmContext = createContext<ConfirmContextValue | null>(null);

// 与 useToast 同款的无 Provider 兜底: 告警每模块一次, 不抛错。
// 兜底行为: 有原生 window.confirm 则退回原生 (保住确认闸), 否则 resolve(true)。
let warnedOutsideProvider = false;

export function useConfirm(): ConfirmContextValue['confirm'] {
  const ctx = useContext(ConfirmContext);
  if (ctx) return ctx.confirm;
  if (!warnedOutsideProvider) {
    warnedOutsideProvider = true;
    // eslint-disable-next-line no-console
    console.warn('[useConfirm] outside ConfirmProvider, falling back to window.confirm');
  }
  return (options: ConfirmOptions) => {
    const text = `${options.title ? options.title + '\n' : ''}${
      typeof options.message === 'string' ? options.message : ''
    }`;
    if (typeof window !== 'undefined' && typeof window.confirm === 'function') {
      return Promise.resolve(text ? window.confirm(text) : true);
    }
    return Promise.resolve(true);
  };
}

export function ConfirmProvider({ children }: { children: React.ReactNode }) {
  const [current, setCurrent] = useState<ConfirmEntry | null>(null);
  const queueRef = useRef<ConfirmEntry[]>([]);

  const confirm = useCallback((options: ConfirmOptions): Promise<boolean> => {
    return new Promise<boolean>((resolve) => {
      const entry: ConfirmEntry = { ...options, resolve };
      setCurrent((prev) => {
        if (prev) {
          queueRef.current.push(entry);
          return prev;
        }
        return entry;
      });
    });
  }, []);

  const finish = useCallback((confirmed: boolean) => {
    setCurrent((prev) => {
      if (!prev) return null;
      prev.resolve(confirmed);
      return queueRef.current.shift() ?? null;
    });
  }, []);

  return (
    <ConfirmContext.Provider value={{ confirm }}>
      {children}
      <Dialog
        open={current !== null}
        onClose={() => finish(false)}
        labelledBy="sn-confirm-title"
        closeOnBackdrop={current?.danger !== true}
        className="sn-confirm w-full max-w-md rounded-lg border border-[var(--border-color)] bg-[var(--bg-elevated)] p-5"
        overlayClassName="sn-confirm-overlay bg-[var(--bg-overlay)] p-4"
      >
        {current && (
          <>
            <h3
              id="sn-confirm-title"
              className="text-sm font-semibold"
              style={{ color: 'var(--text-primary)' }}
            >
              {current.title ?? '确认操作'}
            </h3>
            <div className="mt-2 text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              {current.message}
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => finish(false)}
                className="rounded-md border px-3 py-1.5 text-xs"
                style={{ borderColor: 'var(--border-color)', color: 'var(--text-secondary)' }}
              >
                {current.cancelText ?? '取消'}
              </button>
              <button
                type="button"
                autoFocus
                onClick={() => finish(true)}
                className="rounded-md px-3 py-1.5 text-xs font-medium text-white"
                style={{
                  backgroundColor: current.danger ? 'var(--color-error)' : 'var(--color-info)',
                }}
              >
                {current.confirmText ?? '确认'}
              </button>
            </div>
          </>
        )}
      </Dialog>
    </ConfirmContext.Provider>
  );
}

export default ConfirmProvider;
