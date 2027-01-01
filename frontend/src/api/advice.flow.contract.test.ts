// advice flow API 契约测试：真实后端响应形状 {flow:{steps}} → 解包后的 FlowState。
import { afterEach, describe, expect, it, vi } from 'vitest';

import { advanceAdviceFlow } from './advice';

const realBackendResponse = {
  version: '0.8.12',
  step: 'adopt',
  ok: true,
  artifact: { type: 'case', id: 'CASE-1' },
  detail: '已确认并立项',
  flow: {
    version: '0.8.12',
    advice_id: 'ADV-1',
    case_id: 'CASE-1',
    run_id: null,
    steps: [
      { n: 1, key: 'adopt', label: '① 确认并立项', status: 'done', detail: 'advice=confirmed' },
      { n: 2, key: 'case', label: '② 立项回执', status: 'ready', detail: '' },
      { n: 3, key: 'judgment', label: '③ 研判发布', status: 'pending', detail: '' },
      { n: 4, key: 'action', label: '④ 行动生成+审批', status: 'pending', detail: '' },
      { n: 5, key: 'run', label: '⑤ 发起 run', status: 'pending', detail: '' },
      { n: 6, key: 'plan', label: '⑥ 计划审批', status: 'pending', detail: '' },
    ],
  },
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe('advice flow API contract', () => {
  it('unwrap real nested flow response so six steps survive on the component', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(realBackendResponse), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }));
    const res = await advanceAdviceFlow('ADV-1', 'adopt');
    expect(res.steps).toHaveLength(6);
    expect(res.steps[0].status).toBe('done');
    expect(res.steps[1].status).toBe('ready');
    expect(res.step).toBe('adopt');
    expect(res.ok).toBe(true);
    expect(res.case_id).toBe('CASE-1');
  });

  it('nested flow 缺 version (后端 flow_state 真实形状) → 用信封 version 补齐', async () => {
    const nestedNoVersion = {
      ...realBackendResponse,
      version: '0.11.0',
      flow: { ...realBackendResponse.flow } as Record<string, unknown>,
    };
    delete nestedNoVersion.flow.version;
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(nestedNoVersion), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }));
    const res = await advanceAdviceFlow('ADV-1', 'adopt');
    expect(res.version).toBe('0.11.0');
    expect(res.advice_id).toBe('ADV-1');
    expect(res.steps).toHaveLength(6);
  });
});
