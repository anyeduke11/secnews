/** v0.10.0 FR-1: 「待复用」对象下钻的到期判定（与后端 datetime(review_at) 同义）。 */
import { describe, it, expect } from 'vitest';
import { isReviewDue } from './V1PrototypeKnowledgeView';

const NOW = Date.parse('2020-01-01T00:00:00Z');

describe('isReviewDue', () => {
  it('+08:00 偏移按语义时间判定（字符串比较会晚 8 小时）', () => {
    expect(isReviewDue({ review_at: '2020-01-01T08:00:00+08:00' }, NOW)).toBe(true);
    expect(isReviewDue({ review_at: '2020-01-01T09:00:00+08:00' }, NOW)).toBe(false);
  });

  it('Z / +00:00 / 未到期', () => {
    expect(isReviewDue({ review_at: '2020-01-01T00:00:00Z' }, NOW)).toBe(true);
    expect(isReviewDue({ review_at: '2099-01-01T00:00:00+00:00' }, NOW)).toBe(false);
  });

  it('空值与非法时间不判到期', () => {
    expect(isReviewDue({ review_at: null }, NOW)).toBe(false);
    expect(isReviewDue({ review_at: 'not-a-date' }, NOW)).toBe(false);
  });
});