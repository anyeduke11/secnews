/**
 * V1PrototypeKnowledgeCard — FR-13 深读入口守卫。
 *
 * 背景: 生产知识主表是 v1_knowledge，旧 /knowledge/compile 列表没有深读入口；
 * 这里给每张 v1 知识卡挂上 /knowledge/deep-read/:id 链接，让阅读回流有真实入口。
 */
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import type { Knowledge } from '../../api/v1';
import { KnowledgeCard } from './V1PrototypeKnowledgeCard';

const knowledge = (over: Partial<Knowledge> = {}): Knowledge => ({
  id: 'V1KNOWLEDGE0000000000000001',
  kind: 'principle',
  title: 'v1 经验标题',
  body: '正文',
  status: 'published',
  revision: 1,
  allowed_actions: [],
  created_at: '2026-12-17T00:00:00+00:00',
  updated_at: '2026-12-17T00:00:00+00:00',
  ...over,
});

function renderCard(k: Knowledge) {
  return render(
    <KnowledgeCard
      k={k}
      lifecycleLoading={null}
      onLifecycle={vi.fn()}
      adoptOpenFor={null}
      adoptCaseId=""
      adoptDiff={[]}
      adoptSubmitting={false}
      caseOptions={[]}
      onAdoptOpenChange={vi.fn()}
      onAdoptCaseIdChange={vi.fn()}
      onAdoptDiffChange={vi.fn()}
      onSubmitAdoption={vi.fn()}
      onRecordOutcome={vi.fn()}
      toast={{ show: vi.fn() } as never}
    />,
  );
}

describe('V1PrototypeKnowledgeCard — 深读入口', () => {
  it('已发布知识卡提供 /knowledge/deep-read/:id 链接', () => {
    renderCard(knowledge());
    const link = screen.getByTestId('v1-knowledge-deep-read');
    expect(link).toHaveAttribute('href', '/knowledge/deep-read/V1KNOWLEDGE0000000000000001');
  });

  it('已撤回知识仍可深读审阅（入口不因状态消失）', () => {
    renderCard(knowledge({ status: 'retracted' }));
    expect(screen.getByTestId('v1-knowledge-deep-read')).toBeInTheDocument();
  });
});
