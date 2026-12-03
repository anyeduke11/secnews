import { describe, it, expect } from 'vitest';
import {
  getCategoryColor,
  getCategoryLabel,
  formatRelativeTime,
  getQualityColor,
  plainSummary,
} from '../types';

describe('getCategoryColor', () => {
  it('returns correct color for known categories', () => {
    expect(getCategoryColor('ai')).toBe('#0e7490');
    expect(getCategoryColor('security')).toBe('#be185d');
    expect(getCategoryColor('finance')).toBe('#8a6508');
    expect(getCategoryColor('startup')).toBe('#6d28d9');
    // DEV-0178: bid 已全线下线
    expect(getCategoryColor('github')).toBe('#4338ca');
  });

  it('returns fallback color for unknown category', () => {
    expect(getCategoryColor('unknown')).toBe('#7A6F5C');
    expect(getCategoryColor('')).toBe('#7A6F5C');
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
  it('returns green for score >= 80', () => {
    expect(getQualityColor(80)).toBe('#2f7a55');
    expect(getQualityColor(100)).toBe('#2f7a55');
  });

  it('returns yellow for 50 <= score < 80', () => {
    expect(getQualityColor(50)).toBe('#8f6417');
    expect(getQualityColor(79)).toBe('#8f6417');
  });

  it('returns red for score < 50', () => {
    expect(getQualityColor(49)).toBe('#c4392a');
    expect(getQualityColor(0)).toBe('#c4392a');
  });

  it('returns fallback for null/undefined', () => {
    expect(getQualityColor(null)).toBe('#7A6F5C');
    expect(getQualityColor(undefined)).toBe('#7A6F5C');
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

/**
 * 全站一致性批 (DEV-0475, F5 reviews/DEV-0475.md #9): 「canvas 油墨 == 默认亮色
 * 令牌」是同步契约 —— 上面逐条 toBe('#…') 只抄值, tokens.css 亮色块改动不会变红。
 * 本守卫直接解析 tokens.css 的默认亮色 :root 块 (dark 块之后的第二个 :root),
 * 断言 getCategoryColor / getQualityColor 与令牌逐字节一致; 令牌一改此处即红。
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { getCategoryColorVar } from '../types';
import { CATEGORIES } from '../types';

describe('ink == light tokens (DEV-0475 sync contract)', () => {
  const css = readFileSync(join(__dirname, '../tokens/tokens.css'), 'utf-8');
  // 亮色生效值 = 全部**不带 [data-theme]** 的 :root 块按序合并 (后块覆写前块;
  // dark/paper 是带属性选择器的覆写块, 不参与默认主题)
  const light = [...css.matchAll(/^:root\s*\{([\s\S]*?)^\}/gm)].map(m => m[1]).join('\n');
  const token = (name: string): string => {
    const m = light.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{3,8})`));
    expect(m, `tokens.css 亮色块缺少 --${name}`).not.toBeNull();
    return m![1].toLowerCase();
  };

  it('CATEGORIES 油墨与亮色 --color-* 逐一对齐 (paper 复用 startup)', () => {
    for (const c of CATEGORIES) {
      const name = c.id === 'all' ? 'accent' : `color-${c.id === 'paper' ? 'startup' : c.id}`;
      expect(getCategoryColor(c.id).toLowerCase(), `category ${c.id}`).toBe(token(name));
    }
  });

  it('getQualityColor 三色与亮色 success/warning/error 对齐', () => {
    expect(getQualityColor(80).toLowerCase()).toBe(token('color-success'));
    expect(getQualityColor(50).toLowerCase()).toBe(token('color-warning'));
    expect(getQualityColor(10).toLowerCase()).toBe(token('color-error'));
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
