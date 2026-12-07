/**
 * useDevMode — 「开发者模式」开关 (v0.9.0 B-5)
 *
 * 关闭 (默认): 原始技术值 (接口路径 / 内部字段 / 编码) 不进入界面, 页面只讲用户能理解的结论;
 * 开启: 保留排障所需的原始信息 (数据源端点 / 字段名), 供工程排查。
 *
 * 存储: localStorage 'hotspot.dev-mode' = '1' | '0'; 同页多组件经订阅即时同步。
 */
import { useSyncExternalStore } from 'react';

const KEY = 'hotspot.dev-mode';
const listeners = new Set<() => void>();

function emit(): void {
  for (const l of listeners) l();
}

export function readDevMode(): boolean {
  try {
    return typeof localStorage !== 'undefined' && localStorage.getItem(KEY) === '1';
  } catch {
    return false;
  }
}

export function writeDevMode(on: boolean): void {
  try {
    localStorage.setItem(KEY, on ? '1' : '0');
  } catch {
    // 隐私模式等不可写场景: 仅本次内存态生效, 不阻塞界面
  }
  emit();
}

function subscribe(cb: () => void): () => void {
  listeners.add(cb);
  if (typeof window !== 'undefined') window.addEventListener('storage', cb);
  return () => {
    listeners.delete(cb);
    if (typeof window !== 'undefined') window.removeEventListener('storage', cb);
  };
}

export function useDevMode(): boolean {
  return useSyncExternalStore(subscribe, readDevMode, () => false);
}