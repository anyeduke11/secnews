/** approvalModel 纯函数单测 (v0.11.0 FR-5)。 */
import { describe, expect, it } from 'vitest';

import type { FlowStep } from '../../../api/advice';
import {
  allDone,
  failedStep,
  flowProgress,
  nextActionableStep,
  pickFlowCandidate,
  receiptOf,
  stepColor,
  stepGlyph,
} from './approvalModel';

const step = (key: FlowStep['key'], status: FlowStep['status'], detail = ''): FlowStep => ({
  n: 1, key, label: `步${key}`, status, detail,
});

describe('approvalModel', () => {
  it('nextActionableStep 取第一个 ready; 无 ready 返 null', () => {
    const steps = [step('adopt', 'done'), step('case', 'ready'), step('judgment', 'ready')];
    expect(nextActionableStep(steps)?.key).toBe('case');
    expect(nextActionableStep([step('adopt', 'pending')])).toBeNull();
  });

  it('allDone: 六步全 done 才为 true', () => {
    const done6 = (['adopt', 'case', 'judgment', 'action', 'run', 'plan'] as const)
      .map(k => step(k, 'done'));
    expect(allDone(done6)).toBe(true);
    expect(allDone([...done6.slice(0, 5), step('plan', 'ready')])).toBe(false);
    expect(allDone(done6.slice(0, 3))).toBe(false);
  });

  it('flowProgress: 计数 + 受阻标记; failedStep 定位', () => {
    const s = [step('adopt', 'done'), step('case', 'done'), step('judgment', 'failed', 'LLM down'),
      step('action', 'pending'), step('run', 'pending'), step('plan', 'pending')];
    expect(flowProgress(s)).toBe('已完成 2/6 · 受阻');
    expect(failedStep(s)?.key).toBe('judgment');
    expect(failedStep([step('adopt', 'ready')])).toBeNull();
  });

  it('stepGlyph/stepColor 覆盖四态', () => {
    expect(stepGlyph('done')).toBe('✓');
    expect(stepGlyph('ready')).toBe('▶');
    expect(stepGlyph('failed')).toBe('✗');
    expect(stepGlyph('pending')).toBe('○');
    expect(stepColor('failed')).toContain('error');
  });

  it('pickFlowCandidate: confirmed 未立项 > draft > 非 dismissed > null', () => {
    expect(pickFlowCandidate([
      { id: 'D1', status: 'draft' }, { id: 'C1', status: 'confirmed', case_id: null },
    ])).toBe('C1');
    expect(pickFlowCandidate([{ id: 'D1', status: 'draft' }])).toBe('D1');
    expect(pickFlowCandidate([
      { id: 'X1', status: 'confirmed', case_id: 'CASE-1' }, { id: 'D2', status: 'dismissed' },
    ])).toBe('X1');
    expect(pickFlowCandidate([])).toBeNull();
    expect(pickFlowCandidate([{ id: 'Z', status: 'dismissed' }])).toBeNull();
  });

  it('receiptOf 从最新 flow 提取本步回执', () => {
    const flow = {
      version: 'v', advice_id: 'A', case_id: null, run_id: null,
      steps: [step('adopt', 'done', '已确认并立项')],
    };
    expect(receiptOf(flow, 'adopt')).toContain('已确认并立项');
    expect(receiptOf(flow, 'plan')).toBe('');
    expect(receiptOf(null, 'adopt')).toBe('');
  });
});
