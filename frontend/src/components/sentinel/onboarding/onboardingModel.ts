/**
 * onboardingModel — v0.11.0 FR-15 首启引导纯逻辑 (5 步向导的可测内核)。
 *
 * 纪律: 纯函数零 react/零 fetch — 可见性、步进边界、完成判定全部可单测;
 * 持久化走 localStorage (单机无多用户), 后端只收 nav 埋点 (本地落账)。
 * 重入: /settings「重播首启引导」→ clearState + 派发 REOPEN_EVENT, 向导监听后重开。
 */

export const ONBOARDING_STORAGE_KEY = 'hotspot:onboarding.v1';
export const ONBOARDING_REOPEN_EVENT = 'hotspot:open-onboarding';

export interface OnboardingStepDef {
  key: 'welcome' | 'profile' | 'llm' | 'interests' | 'triage';
  n: number;
  title: string;
  hint: string;
}

/** 5 步定义 (PRD FR-15 ①-⑤; 顺序不可变 — 验收按步号走查) */
export const ONBOARDING_STEPS: readonly OnboardingStepDef[] = [
  { key: 'welcome', n: 1, title: '欢迎 + 诚实声明', hint: '本地运行 ≠ 数据不出域' },
  { key: 'profile', n: 2, title: '画像设置', hint: '预置画像包选择或自建 (影响研判建议相关性)' },
  { key: 'llm', n: 3, title: 'AI 通道检测', hint: '实时显示各 provider 可用性; 降级不影响「知」功能' },
  { key: 'interests', n: 4, title: '兴趣域选择', hint: '资讯排序加权与摘要分区依据' },
  { key: 'triage', n: 5, title: '首次研判引导', hint: '进入 /work 今日三件事' },
] as const;

export type OnboardingOutcome = 'done' | 'skipped';

export interface OnboardingRecord {
  outcome: OnboardingOutcome;
  /** 完成/跳过时所处的最后一步 key (埋点回放定位用) */
  atStep: string;
  at: string;
}

export function readRecord(raw: string | null): OnboardingRecord | null {
  if (!raw) return null;
  try {
    const v = JSON.parse(raw) as OnboardingRecord;
    if (v && (v.outcome === 'done' || v.outcome === 'skipped')) return v;
  } catch {
    /* 脏值按未初始化处理 (fail-open 到向导 — 引导可重入不伤数据) */
  }
  return null;
}

/** 可见性: 无完成/跳过记录即展示; forceOpen (设置页重播) 恒展示 */
export function shouldShow(record: OnboardingRecord | null, forceOpen: boolean): boolean {
  return forceOpen || record === null;
}

/** 步进边界钳制 [0, 4] — 返回新索引, 不产生越界步 */
export function clampStep(index: number): number {
  return Math.max(0, Math.min(ONBOARDING_STEPS.length - 1, index));
}

export function isLastStep(index: number): boolean {
  return index === ONBOARDING_STEPS.length - 1;
}

export function serializeRecord(rec: OnboardingRecord): string {
  return JSON.stringify(rec);
}
