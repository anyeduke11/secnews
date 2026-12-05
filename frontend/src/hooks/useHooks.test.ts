import { describe, it, expect, vi } from 'vitest';

// Mock fetch globally
const mockFetch = vi.fn();
global.fetch = mockFetch;

// ── formatRelativeTime ───────────────────────────────────────

describe('formatRelativeTime', () => {
  it('returns "刚刚" for current time', async () => {
    const { formatRelativeTime } = await import('../types');
    expect(formatRelativeTime(new Date().toISOString())).toBe('刚刚');
  });

  it('returns "刚刚" for very recent time', async () => {
    const { formatRelativeTime } = await import('../types');
    const tenSecondsAgo = new Date(Date.now() - 10 * 1000).toISOString();
    expect(formatRelativeTime(tenSecondsAgo)).toBe('刚刚');
  });

  it('returns minutes format for < 60 minutes ago', async () => {
    const { formatRelativeTime } = await import('../types');
    const fiveMinAgo = new Date(Date.now() - 5 * 60 * 1000).toISOString();
    expect(formatRelativeTime(fiveMinAgo)).toBe('5分钟前');
  });

  it('returns hours format for < 24 hours ago', async () => {
    const { formatRelativeTime } = await import('../types');
    const twoHoursAgo = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
    expect(formatRelativeTime(twoHoursAgo)).toBe('2小时前');
  });

  it('returns days format for < 7 days ago', async () => {
    const { formatRelativeTime } = await import('../types');
    const threeDaysAgo = new Date(Date.now() - 3 * 86400 * 1000).toISOString();
    expect(formatRelativeTime(threeDaysAgo)).toBe('3天前');
  });
});

// ── getCategoryColor / getCategoryLabel ──────────────────────

describe('CATEGORIES helpers', () => {
  it('all categories reference defined theme tokens', async () => {
    const { CATEGORIES } = await import('../types');
    for (const cat of CATEGORIES) {
      expect(cat.color).toMatch(/^var\(--[a-z0-9_-]+\)$/);
    }
  });

  it('all category labels are non-empty strings', async () => {
    const { CATEGORIES } = await import('../types');
    for (const cat of CATEGORIES) {
      expect(cat.label).toBeTruthy();
      expect(typeof cat.label).toBe('string');
    }
  });

  it('CATEGORY_MAP has all categories', async () => {
    const { CATEGORY_MAP, CATEGORIES } = await import('../types');
    for (const cat of CATEGORIES) {
      expect(CATEGORY_MAP[cat.id]).toEqual(cat);
    }
  });
});

// ── getQualityColor ──────────────────────────────────────────

describe('getQualityColor', () => {
  it('returns fallback for undefined', async () => {
    const { getQualityColor } = await import('../types');
    expect(getQualityColor(undefined)).toBe('var(--text-muted)');
  });

  it('returns green for high scores', async () => {
    const { getQualityColor } = await import('../types');
    expect(getQualityColor(95)).toBe('var(--color-success)');
  });

  it('returns red for low scores', async () => {
    const { getQualityColor } = await import('../types');
    expect(getQualityColor(20)).toBe('var(--color-error)');
  });

  it('returns yellow for medium scores', async () => {
    const { getQualityColor } = await import('../types');
    expect(getQualityColor(65)).toBe('var(--color-warning)');
  });
});

// ── CATEGORY_MAP edge cases ──────────────────────────────────

describe('CATEGORY_MAP edge cases', () => {
  it('returns fallback color for unknown category via getCategoryColor', async () => {
    const { getCategoryColor } = await import('../types');
    expect(getCategoryColor('nonexistent')).toBe('var(--text-muted)');
  });

  it('returns raw string for unknown category via getCategoryLabel', async () => {
    const { getCategoryLabel } = await import('../types');
    expect(getCategoryLabel('custom_category')).toBe('custom_category');
  });
});