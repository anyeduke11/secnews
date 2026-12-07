/**
 * useTablistNav — role=tablist 容器键盘导航 (v0.9.0 R3 D-5 a11y, DEV-0514)
 *
 * WAI-ARIA Tabs 模式: ArrowLeft/ArrowRight 循环切换、Home/End 跳首尾,
 * 切换后焦点跟随移动 (配合 roving tabindex: 仅选中 tab tabIndex=0)。
 *
 * 消费方渲染约定:
 *  - tablist 容器: onKeyDown={handler}
 *  - 每个 tab 按钮: id={tabId(key)}、tabIndex={active===key?0:-1}、
 *    aria-selected、aria-controls={panelId(key)}
 *  - 面板: role="tabpanel" id={panelId(key)} aria-labelledby={tabId(key)}
 */
import { useCallback } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';

export function tabIdOf(prefix: string, key: string): string {
  return `${prefix}-tab-${key}`;
}

export function panelIdOf(prefix: string, key: string): string {
  return `${prefix}-panel-${key}`;
}

export function useTablistNav<K extends string>(opts: {
  keys: readonly K[];
  active: K;
  onSelect: (key: K) => void;
  tabId: (key: K) => string;
}): (e: ReactKeyboardEvent) => void {
  const { keys, active, onSelect, tabId } = opts;
  return useCallback(
    (e: ReactKeyboardEvent) => {
      const idx = keys.indexOf(active);
      let next = -1;
      if (e.key === 'ArrowRight') next = (idx + 1) % keys.length;
      else if (e.key === 'ArrowLeft') next = (idx - 1 + keys.length) % keys.length;
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = keys.length - 1;
      if (next < 0 || next >= keys.length) return;
      e.preventDefault();
      const key = keys[next];
      onSelect(key);
      document.getElementById(tabId(key))?.focus();
    },
    [keys, active, onSelect, tabId],
  );
}
