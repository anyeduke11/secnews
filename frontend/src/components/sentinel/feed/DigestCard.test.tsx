/**
 * DigestCard — 简报卡测试 (v0.9.0 V4-3; C-1 迁移到资讯雷达首页)
 * 意图: PRD §3.6 #3 — 摘要降级必须显示具体原因 (无输入 / ai_hub 不可用 / 生成失败),
 * 不再只有笼统 "LLM 叙事未生成"; 历史行 (summary_mode=null) 保持旧文案兜底。
 * I18n: 无 provider 时 useI18n 回退 key 字符串, 断言 i18n key 名。
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import type { Digest } from '../../../api/knowledge';

const h = vi.hoisted(() => ({ useDigest: vi.fn() }));

vi.mock('../../../hooks/useDigest', () => ({ useDigest: h.useDigest }));

import { DigestCard } from './DigestCard';

function setDigest(patch: Partial<Digest>) {
  h.useDigest.mockReturnValue({
    digest: {
      id: 'digest-2026-12-01',
      period: 'daily',
      summary: '模板摘要',
      item_ids: ['a'],
      created_at: '2026-12-02T00:00:00Z',
      count: 1,
      ...patch,
    },
    loading: false,
    error: null,
    generate: vi.fn(),
    markRead: vi.fn(),
  });
}

describe('DigestCard — 摘要降级原因可见', () => {
  afterEach(() => { h.useDigest.mockReset(); });

  it('summary_md 有值 (mode=llm): 不显示降级原因', () => {
    setDigest({ summary_md: 'LLM 叙事', summary_mode: 'llm' });
    render(<DigestCard />);
    expect(screen.queryByTestId('digest-degraded-reason')).toBeNull();
  });

  it.each([
    ['no_input', 'feed.digest_no_input'],
    ['llm_unavailable', 'feed.digest_llm_unavailable'],
    ['llm_failed', 'feed.digest_llm_failed'],
  ])('mode=%s → 显示 %s', (mode, key) => {
    setDigest({ summary_md: '', summary_mode: mode });
    render(<DigestCard />);
    expect(screen.getByTestId('digest-degraded-reason').textContent).toBe(key);
  });

  it('历史行 mode=null: 回退旧文案 feed.digest_no_llm', () => {
    setDigest({ summary_md: '', summary_mode: null });
    render(<DigestCard />);
    expect(screen.getByTestId('digest-degraded-reason').textContent).toBe('feed.digest_no_llm');
  });
});
