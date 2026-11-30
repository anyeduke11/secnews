/**
 * KnowledgeIntakeBlock colocated 测试 (v0.8.10 P3)。
 * 断言: 候选渲染 + 建议 kind 透传 / 生成后刷新且通知父级 / 待发布发布走 expected_revision。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import type { Knowledge } from '../../api/v1';
import { KnowledgeIntakeBlock } from './KnowledgeIntakeBlock';

vi.mock('../../api/knowledgeIntake', () => ({
  listIntakeCandidates: vi.fn(),
  generateKnowledge: vi.fn(),
  listIntakeQueue: vi.fn(),
}));
vi.mock('../../api/v1', () => ({ publishKnowledge: vi.fn() }));

import { listIntakeCandidates, generateKnowledge, listIntakeQueue } from '../../api/knowledgeIntake';
import { publishKnowledge } from '../../api/v1';

const mockCandidates = vi.mocked(listIntakeCandidates);
const mockQueue = vi.mocked(listIntakeQueue);
const mockGenerate = vi.mocked(generateKnowledge);
const mockPublish = vi.mocked(publishKnowledge);

const candidate = {
  id: 'i1',
  intel_domain: 'vulnerability',
  item_type: 'vulnerability',
  anchor_hotspot_id: 'h1',
  summary: 'OpenSSH regreSSHion',
  confidence: 0.9,
  suggested_kind: 'detection_pattern',
  updated_at: '2026-11-29T00:00:00+00:00',
};

function knowledge(over: Partial<Knowledge> = {}): Knowledge {
  return {
    id: 'k1', kind: 'detection_pattern', title: '检测要点', body: 'x',
    status: 'draft', revision: 1, source_intel_id: 'i1',
    created_at: '2026-11-29T00:00:00+00:00', updated_at: '2026-11-29T00:00:00+00:00',
    ...over,
  } as Knowledge;
}

beforeEach(() => {
  vi.clearAllMocks();
  mockCandidates.mockResolvedValue({ version: 'v', items: [candidate] });
  mockQueue.mockResolvedValue({ version: 'v', items: [] });
});

describe('KnowledgeIntakeBlock', () => {
  it('渲染候选并透传建议 kind, 生成后刷新并通知父级', async () => {
    const onChanged = vi.fn();
    mockGenerate.mockResolvedValue({ version: 'v', knowledge: knowledge(), idempotent: false });

    render(<KnowledgeIntakeBlock onChanged={onChanged} />);
    expect(await screen.findByText('OpenSSH regreSSHion')).toBeTruthy();
    expect(screen.getByText(/漏洞 · 检测特征 · 置信 90%/)).toBeTruthy();

    fireEvent.click(screen.getByText('沉淀为知识'));
    await waitFor(() => expect(mockGenerate).toHaveBeenCalledWith('i1', 'detection_pattern'));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(mockCandidates).toHaveBeenCalledTimes(2); // 初始 + 刷新
  });

  it('待发布队列发布时携带 expected_revision', async () => {
    mockQueue.mockResolvedValue({ version: 'v', items: [knowledge()] });
    mockPublish.mockResolvedValue({ version: 'v', item: knowledge({ status: 'published', revision: 2 }) });

    render(<KnowledgeIntakeBlock />);
    expect(await screen.findByText('检测要点')).toBeTruthy();
    expect(screen.getByText(/溯源情报 i1/)).toBeTruthy();

    fireEvent.click(screen.getByText('发布'));
    await waitFor(() => expect(mockPublish).toHaveBeenCalledWith('k1', { expected_revision: 1 }));
  });
});