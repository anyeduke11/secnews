import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  // OnboardingWizard 首次访问会拦截点击 — 预置完成态, 让向导不出现
  await page.addInitScript(() => {
    try {
      localStorage.setItem('hotspot:onboarding.v1', JSON.stringify({ outcome: 'done', atStep: 'triage', at: 'test' }));
    } catch { /* 存储不可用时忽略 */ }
  });
});

test('@smoke 日报明确区分全量统计与 Top-N 样本', async ({ page }) => {
  await page.route('**/api/reports/daily/overview', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        date: '2026年12月4日 · 周五',
        total: 316,
        sample_size: 200,
        truncated: true,
        window_start: '2026-12-03T16:00:00+00:00',
        window_end: '2026-12-04T15:59:59+00:00',
        timezone: 'Asia/Shanghai',
        category_counts: { AI: 200, 安全: 116 },
        main_theme: '今日共收录 **316** 篇热点资讯。',
        hot_analysis: '热点分布分析',
        highlights: [],
        other_news: [],
        stats: { events: 316, selected: 200, sources: 12, reading_time: 158 },
        generated_at: '2026-12-04T00:00:00+00:00',
      }),
    }),
  );

  await page.goto('/report');
  await expect(page.getByText('统计全量 316 条 · 展示 Top 200（已截断）')).toBeVisible();
  await expect(page.getByText('本系统安全资讯 · 自动聚合报告')).toBeVisible();
});

test('@local 深读注意力写入失败可见且可重试', async ({ page }) => {
  await page.route('**/api/attention/events', route =>
    route.fulfill({
      status: 500,
      contentType: 'application/json',
      body: JSON.stringify({ message: 'synthetic attention failure' }),
    }),
  );

  await page.goto('/knowledge/deep-read/9ec8688b6783');
  await expect(page.getByText('学习记录暂时无法保存，不影响阅读。')).toBeVisible();
  await page.getByRole('button', { name: '重试' }).click();
  await expect(page.getByText('学习记录暂时无法保存，不影响阅读。')).toBeVisible();
});

test('@local 深读 dwell 失败 toast 可重试', async ({ page }) => {
  let dwellAttempts = 0;
  await page.route('**/api/attention/events', route => {
    const body = route.request().postDataJSON() as { event_type?: string };
    if (body.event_type === 'dwell') {
      dwellAttempts += 1;
      return route.fulfill({
        status: dwellAttempts === 1 ? 500 : 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: dwellAttempts > 1 }),
      });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true }) });
  });

  await page.goto('/knowledge/deep-read/9ec8688b6783');
  await page.waitForTimeout(3500);
  await page.getByRole('link', { name: '资讯雷达' }).click();
  await expect(page.getByText('阅读时长未能保存，不影响当前阅读。')).toBeVisible();
  await page.getByRole('button', { name: '重试' }).click();
  await expect.poll(() => dwellAttempts).toBe(2);
});

test('@smoke 复习页面防御性过滤孤儿卡', async ({ page }) => {
  await page.route('**/api/reviews/due?*', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        version: 'test',
        count: 2,
        items: [
          {
            id: 1,
            entity_type: 'hotspot',
            entity_id: 'orphan-hotspot',
            easiness: 2.5,
            interval: 1,
            repetitions: 0,
            due_at: '2026-12-04T00:00:00+00:00',
            last_grade: -1,
            last_reviewed_at: null,
            created_at: '2026-12-04T00:00:00+00:00',
            updated_at: '2026-12-04T00:00:00+00:00',
            title: null,
            url: null,
            category: null,
            excerpt: null,
            source_found: false,
          },
          {
            id: 2,
            entity_type: 'hotspot',
            entity_id: 'valid-hotspot',
            easiness: 2.5,
            interval: 1,
            repetitions: 0,
            due_at: '2026-12-04T00:00:00+00:00',
            last_grade: -1,
            last_reviewed_at: null,
            created_at: '2026-12-04T00:00:00+00:00',
            updated_at: '2026-12-04T00:00:00+00:00',
            title: '有效复习卡',
            url: 'https://example.com/valid',
            category: 'security',
            excerpt: '有效摘要',
            source_found: true,
          },
        ],
      }),
    }),
  );

  await page.goto('/knowledge/review');
  await expect(page.getByRole('heading', { name: '有效复习卡' }).first()).toBeVisible();
  await expect(page.getByText('源条目已删除')).toHaveCount(0);
});
