import { test, expect } from '@playwright/test';

test.describe('页面语义与可访问性一致性', () => {
  test('36 条页面路由均恰有一个可见 h1', async ({ page, request }) => {
    test.setTimeout(180_000);
    const [cases, knowledge, hotspots] = await Promise.all([
      request.get('/api/v1/cases?limit=1'),
      request.get('/api/knowledge/items?limit=1'),
      request.get('/api/hotspots?limit=1'),
    ]);
    const caseId = (await cases.json()).items?.[0]?.id ?? 'missing-case';
    const knowledgeId = (await knowledge.json()).items?.[0]?.id ?? 'missing-knowledge';
    const hotspotId = (await hotspots.json()).items?.[0]?.id ?? 'missing-hotspot';
    const routes = [
      '/', '/work', '/knowledge', '/knowledge/import', '/knowledge/process',
      '/knowledge/compile', '/knowledge/compound', '/knowledge/imported',
      '/knowledge/v1', '/knowledge/heatmap', '/knowledge/review',
      '/knowledge/graph', '/knowledge/khub', '/knowledge/library',
      `/knowledge/deep-read/${knowledgeId}`, '/action', '/action/overview',
      '/action/console', '/action/events', `/cases/${caseId}`, '/report',
      '/maint', '/settings', '/history', '/quality', '/tags', '/extract',
      '/search', `/reader/${knowledgeId}`, `/deep/hotspot/${hotspotId}`,
      '/secnews/feed', '/secnews/pipeline', '/secnews/knowledge',
      '/secnews/analyze', '/secnews/analytics', '/secnews/observability',
    ];
    for (const path of routes) {
      await page.goto(path, { waitUntil: 'domcontentloaded' });
      await expect(page.locator('h1:visible'), `${path} 应恰有一个可见 h1`).toHaveCount(1);
    }
  });

  test('主触控目标达到 40px', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const reaction = page.locator('.sn-reactions button').first();
    await expect(reaction).toBeVisible();
    expect((await reaction.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(40);

    await page.goto('/knowledge/compound', { waitUntil: 'domcontentloaded' });
    const remove = page.getByTitle('删除').first();
    await expect(remove).toBeVisible();
    const removeBox = await remove.boundingBox();
    expect(removeBox?.width ?? 0).toBeGreaterThanOrEqual(40);
    expect(removeBox?.height ?? 0).toBeGreaterThanOrEqual(40);

    await page.goto('/knowledge/library', { waitUntil: 'domcontentloaded' });
    const deepRead = page.getByRole('link', { name: /^深度阅读/ }).first();
    await expect(deepRead).toBeVisible();
    expect((await deepRead.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(40);
  });

  test('关键表单控件具有显式 label', async ({ page }) => {
    await page.goto('/extract', { waitUntil: 'domcontentloaded' });
    await expect(page.getByLabel('标题')).toBeVisible();
    await expect(page.getByLabel('正文文本')).toBeVisible();
    await expect(page.getByLabel('分类')).toBeVisible();
    await expect(page.getByLabel('热点 ID')).toBeVisible();
    await expect(page.getByLabel('知识条目 ID')).toBeVisible();

    await page.goto('/search', { waitUntil: 'domcontentloaded' });
    await expect(page.getByLabel('搜索热点与知识库')).toBeVisible();

    await page.goto('/secnews/analyze', { waitUntil: 'domcontentloaded' });
    await expect(page.getByLabel('URL')).toBeVisible();
    await expect(page.getByLabel('待研判文本')).toBeVisible();
  });
});
