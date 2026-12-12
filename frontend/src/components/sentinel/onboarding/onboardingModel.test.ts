/** onboardingModel 纯函数测试 (v0.11.0 FR-15)。 */
import { describe, expect, it } from 'vitest';

import {
  ONBOARDING_STEPS,
  clampStep,
  isLastStep,
  readRecord,
  serializeRecord,
  shouldShow,
} from './onboardingModel';

describe('onboardingModel (FR-15)', () => {
  it('五步定义顺序与 PRD 一致 (welcome→profile→llm→interests→triage)', () => {
    expect(ONBOARDING_STEPS.map(s => s.key))
      .toEqual(['welcome', 'profile', 'llm', 'interests', 'triage']);
    expect(ONBOARDING_STEPS.map(s => s.n)).toEqual([1, 2, 3, 4, 5]);
  });

  it('readRecord: 空/脏 JSON/非法 outcome → null (按未初始化, 向导重开)', () => {
    expect(readRecord(null)).toBeNull();
    expect(readRecord('{oops')).toBeNull();
    expect(readRecord(JSON.stringify({ outcome: 'half', atStep: 'x', at: 'y' }))).toBeNull();
    const ok = readRecord(JSON.stringify({ outcome: 'skipped', atStep: 'profile', at: 'z' }));
    expect(ok?.outcome).toBe('skipped');
  });

  it('shouldShow: 无记录 / forceOpen 展示; 有终态记录且非 force 不再打扰', () => {
    expect(shouldShow(null, false)).toBe(true);
    expect(shouldShow(null, true)).toBe(true);
    const rec = readRecord(serializeRecord({ outcome: 'done', atStep: 'triage', at: 'x' }));
    expect(shouldShow(rec, false)).toBe(false);
    expect(shouldShow(rec, true)).toBe(true);
  });

  it('clampStep/isLastStep: 越界钳制, 仅第 5 步为末步', () => {
    expect(clampStep(-3)).toBe(0);
    expect(clampStep(9)).toBe(4);
    expect(clampStep(2)).toBe(2);
    expect(isLastStep(3)).toBe(false);
    expect(isLastStep(4)).toBe(true);
  });
});
