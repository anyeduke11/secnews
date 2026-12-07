/**
 * DevOnly — 仅在「开发者模式」下渲染的内容 (v0.9.0 B-5)
 *
 * 常规模式隐藏原始技术值 (接口路径 / 内部字段 / 编码), 避免把实现细节当成产品文案;
 * 排障时在设置 → 显示偏好里打开开发者模式即可看到。
 */
import type { ReactNode } from 'react';
import { useDevMode } from '../hooks/useDevMode';

export function DevOnly({ children }: { children: ReactNode }) {
  const dev = useDevMode();
  return dev ? <>{children}</> : null;
}