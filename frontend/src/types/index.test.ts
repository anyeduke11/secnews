import { describe, it, expect } from 'vitest';
import {
  getCategoryColor,
  getCategoryLabel,
  formatRelativeTime,
  getQualityColor,
  plainSummary,
} from '../types';

describe('getCategoryColor', () => {
  it('returns theme token for known categories', () => {
    expect(getCategoryColor('ai')).toBe('var(--color-ai)');
    expect(getCategoryColor('security')).toBe('var(--color-security)');
    expect(getCategoryColor('finance')).toBe('var(--color-finance)');
    expect(getCategoryColor('startup')).toBe('var(--color-startup)');
    // DEV-0178: bid 已全线下线
    expect(getCategoryColor('github')).toBe('var(--color-github)');
  });

  it('returns fallback token for unknown category', () => {
    expect(getCategoryColor('unknown')).toBe('var(--text-muted)');
    expect(getCategoryColor('')).toBe('var(--text-muted)');
  });
});

describe('getCategoryLabel', () => {
  it('returns Chinese label for known categories', () => {
    expect(getCategoryLabel('ai')).toBe('科技 / AI');
    expect(getCategoryLabel('security')).toBe('网络安全');
    expect(getCategoryLabel('finance')).toBe('金融 / 投资');
    expect(getCategoryLabel('startup')).toBe('独立开发 / 创业');
    // DEV-0178: bid 已全线下线
    expect(getCategoryLabel('github')).toBe('GitHub 项目');
  });

  it('returns raw string for unknown category', () => {
    expect(getCategoryLabel('unknown')).toBe('unknown');
  });
});

describe('formatRelativeTime', () => {
  it('returns "刚刚" for less than 1 minute ago', () => {
    const now = new Date().toISOString();
    expect(formatRelativeTime(now)).toBe('刚刚');
  });

  it('returns minutes format for < 60 minutes ago', () => {
    const fiveMinAgo = new Date(Date.now() - 5 * 60 * 1000).toISOString();
    expect(formatRelativeTime(fiveMinAgo)).toBe('5分钟前');
  });

  it('returns hours format for < 24 hours ago', () => {
    const twoHoursAgo = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
    expect(formatRelativeTime(twoHoursAgo)).toBe('2小时前');
  });

  it('returns days format for < 7 days ago', () => {
    const threeDaysAgo = new Date(Date.now() - 3 * 86400 * 1000).toISOString();
    expect(formatRelativeTime(threeDaysAgo)).toBe('3天前');
  });

  it('returns date format for >= 7 days ago', () => {
    const tenDaysAgo = new Date(Date.now() - 10 * 86400 * 1000);
    const result = formatRelativeTime(tenDaysAgo.toISOString());
    expect(result).toMatch(/\d+\/\d+ \d{2}:\d{2}/);
  });
});

describe('getQualityColor', () => {
  it('returns success token for score >= 80', () => {
    expect(getQualityColor(80)).toBe('var(--color-success)');
    expect(getQualityColor(100)).toBe('var(--color-success)');
  });

  it('returns warning token for 50 <= score < 80', () => {
    expect(getQualityColor(50)).toBe('var(--color-warning)');
    expect(getQualityColor(79)).toBe('var(--color-warning)');
  });

  it('returns error token for score < 50', () => {
    expect(getQualityColor(49)).toBe('var(--color-error)');
    expect(getQualityColor(0)).toBe('var(--color-error)');
  });

  it('returns fallback token for null/undefined', () => {
    expect(getQualityColor(null)).toBe('var(--text-muted)');
    expect(getQualityColor(undefined)).toBe('var(--text-muted)');
  });
});

describe('plainSummary', () => {
  it('strips HTML tags and source-dated prefix (真实 RSS 残留样本)', () => {
    const raw = '<p>IT之家 10 月 8 日消息，据《商业内幕》今天（8 日）凌晨报道，<strong>OpenAI 一边反复警告风险</strong>，一边全速推进。</p>';
    expect(plainSummary(raw)).toBe(
      '据《商业内幕》今天（8 日）凌晨报道，OpenAI 一边反复警告风险，一边全速推进。',
    );
  });

  it('decodes common named and numeric entities', () => {
    expect(plainSummary('A &amp; B &#39;quoted&#39; C&#x4e2d;')).toBe("A & B 'quoted' C中");
  });

  it('keeps plain text untouched', () => {
    expect(plainSummary('已经是干净的摘要。')).toBe('已经是干净的摘要。');
  });

  it('returns empty for null/undefined/blank', () => {
    expect(plainSummary(null)).toBe('');
    expect(plainSummary(undefined)).toBe('');
    expect(plainSummary('<p>  </p>')).toBe('');
  });

  it('truncates at last sentence boundary within limit', () => {
    const long = '第一句。'.repeat(100); // 400 字, 100 个句号
    const out = plainSummary(long, 260);
    expect(out.length).toBeLessThanOrEqual(260);
    expect(out.endsWith('。')).toBe(true);
    expect(out).not.toContain('……');
  });

  it('hard-truncates with ellipsis when no sentence boundary', () => {
    const out = plainSummary('无标点'.repeat(200), 50);
    expect(out.length).toBeLessThanOrEqual(52); // 50 + 省略号
    expect(out.endsWith('……')).toBe(true);
  });
});

/** 分类与质量色只允许引用 tokens.css，禁止平行 hex 色板。 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { getCategoryColorVar } from '../types';
import { CATEGORIES } from '../types';

describe('theme token contract', () => {
  const css = readFileSync(join(__dirname, '../tokens/tokens.css'), 'utf-8');
  const defined = new Set([...css.matchAll(/(--[A-Za-z0-9_-]+):/g)].map(m => m[1]));

  it('CATEGORIES 颜色与亮色语义令牌一一对应 (paper 复用 startup)', () => {
    for (const c of CATEGORIES) {
      const name = c.id === 'all' ? 'accent' : `color-${c.id === 'paper' ? 'startup' : c.id}`;
      expect(getCategoryColor(c.id), `category ${c.id}`).toBe(`var(--${name})`);
      expect(defined.has(`--${name}`), `tokens.css 缺少 --${name}`).toBe(true);
    }
  });

  it('getQualityColor 三色与 success/warning/error 令牌对齐', () => {
    expect(getQualityColor(80)).toBe('var(--color-success)');
    expect(getQualityColor(50)).toBe('var(--color-warning)');
    expect(getQualityColor(10)).toBe('var(--color-error)');
  });

  it('getCategoryColorVar 返回的每个 var 名都在 tokens.css 任意块有定义 (无悬空)', () => {
    const defined = new Set([...css.matchAll(/(--[A-Za-z0-9_-]+):/g)].map(m => m[1]));
    for (const c of CATEGORIES) {
      const v = getCategoryColorVar(c.id);
      const m = v.match(/var\((--[a-z_-]+)\)/);
      expect(m, `${c.id} → ${v} 应为 var() 形态`).not.toBeNull();
      expect(defined.has(m![1]), `${c.id} 的 ${m![1]} 在 tokens.css 无定义 (悬空)`).toBe(true);
    }
  });
});
