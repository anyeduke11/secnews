/**
 * v0.11.0 FR-5 审批一屏 — stepper 纯函数模型 (无 React, 可单测)。
 *
 * WHY: 三态判定/进度汇总/失败回执是验收断言核心 (每步三态 + 单屏走全链),
 * 抽成纯函数让测试不依赖 fetch mock, 组件只做渲染与调用编排。
 */
import type { FlowState, FlowStep, FlowStepKey, FlowStepStatus } from '../../../api/advice';

/** 第一个可执行步 (status=ready); 全链完成/被阻断时为 null。 */
export function nextActionableStep(steps: FlowStep[]): FlowStep | null {
  return (steps ?? []).find(s => s.status === 'ready') ?? null;
}

export function allDone(steps: FlowStep[]): boolean {
  const s = steps ?? [];
  return s.length === 6 && s.every(x => x.status === 'done');
}

export function failedStep(steps: FlowStep[]): FlowStep | null {
  return (steps ?? []).find(s => s.status === 'failed') ?? null;
}

/** 进度文案: 「已完成 3/6」; failed 步骤显式计入受阻。 */
export function flowProgress(steps: FlowStep[]): string {
  const s = steps ?? [];
  const done = s.filter(x => x.status === 'done').length;
  const failed = s.some(x => x.status === 'failed');
  return `已完成 ${done}/${s.length}${failed ? ' · 受阻' : ''}`;
}

/** 步状态 → 圆点符号 (与 demo 原型 ▓ 形态一致的纯文本降级)。 */
export function stepGlyph(status: FlowStepStatus): string {
  return { done: '✓', ready: '▶', failed: '✗', pending: '○' }[status];
}

/** 步状态 → 颜色 token (三态视觉区分, 深色底可读)。 */
export function stepColor(status: FlowStepStatus): string {
  return {
    done: 'var(--sn-mint, var(--color-success))',
    ready: 'var(--sn-amber, var(--color-warning))',
    failed: 'var(--color-error)',
    pending: 'var(--sn-ink-3, var(--text-muted))',
  }[status];
}

/** advance 响应 (含最新 flow) 里取本步回执文案。 */
export function receiptOf(resp: FlowState | null, step: FlowStepKey): string {
  if (!resp) return '';
  const s = (resp.steps ?? []).find(x => x.key === step);
  return s ? `${s.label}: ${s.detail || s.status}` : '';
}

/** 队列里适合进入一屏的建议: 优先已采纳未立项, 其次 draft, 再次链上任意。 */
export function pickFlowCandidate(advice: {
  id: string; status: string; case_id?: string | null;
}[]): string | null {
  if (!advice.length) return null;
  const by = (pred: (a: typeof advice[number]) => boolean) =>
    advice.find(pred)?.id ?? null;
  return (
    by(a => a.status === 'confirmed' && !a.case_id) ??
    by(a => a.status === 'draft') ??
    by(a => a.status !== 'dismissed') ??
    null
  );
}

export type { FlowState, FlowStep, FlowStepKey };
