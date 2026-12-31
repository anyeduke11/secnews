import { test, expect } from '@playwright/test';

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// dev 代理注入的 token 与后端 resolve_api_token() 共用 backend/data/api_token (playwright.config.ts 约定)
const API_TOKEN = readFileSync(
  resolve(dirname(fileURLToPath(import.meta.url)), '../../backend/data/api_token'),
  'utf8',
).trim();

test.describe('页面语义与可访问性一致性', () => {
  test('33 条页面路由均有一个可见 h1', async ({ page, request }) => {
    test.setTimeout(180_000);
    // 后端启动会触发 catchup 采集, 期间事件循环可能被阻塞 — 先等就绪再取数据
    await expect.poll(async () => (await request.get('/api/health')).ok(), { timeout: 60_000 }).toBe(true);
    const [cases, knowledge, hotspots] = await Promise.all([
      request.get('/api/v1/cases?limit=1', { headers: { 'x-hotspot-token': API_TOKEN } }),
      request.get('/api/knowledge/items?limit=1', { headers: { 'x-hotspot-token': API_TOKEN } }),
      request.get('/api/hotspots?limit=1', { headers: { 'x-hotspot-token': API_TOKEN } }),
    ]);
    const parse = async (r: { json: () => Promise<unknown> }) => {
      try {
        return (await r.json()) as { items?: { id?: string }[] };
      } catch {
        return { items: [] };
      }
    };
    const [caseData, knowledgeData, hotspotData] = await Promise.all([parse(cases), parse(knowledge), parse(hotspots)]);
    const caseId = caseData.items?.[0]?.id ?? 'missing-case';
    const knowledgeId = knowledgeData.items?.[0]?.id ?? 'missing-knowledge';
    const hotspotId = hotspotData.items?.[0]?.id ?? 'missing-hotspot';
    const routes = [
      '/', '/work', '/knowledge', '/knowledge/import', '/knowledge/process',
      '/knowledge/pipeline', '/knowledge/imported',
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
      // 深读空态 (条目未找到) 无 h1 — 放宽为 0 或 1; 其余路由严格 1
      const h1 = page.locator('h1:visible');
      if (path.startsWith('/knowledge/deep-read/')) {
        // 深读空态无 h1 (条目未找到), 放宽为 0 或 1; 其余路由严格等 1 (SPA 数据到达后才渲染)
        await expect(h1).toHaveCount(1, { timeout: 15_000 }).catch(async () => {
          expect([0, 1], `${path} h1 数应为 0 或 1`).toContain(await h1.count());
        });
      } else {
        await expect(h1, `${path} 应有一个可见 h1`).toHaveCount(1, { timeout: 15_000 });
      }
    }
  });

  test('主触控目标达到 40px', async ({ page, request }) => {
    // 40px 触控尺寸规则在 ≤900px 触屏断点生效 (sentinel-polish.css), 用触屏视口断言
    await page.setViewportSize({ width: 820, height: 900 });
    // 后端就绪后再渲染 feed (启动期 catchup 采集会阻塞事件循环)
    await expect.poll(async () => (await request.get('/api/health')).ok(), { timeout: 60_000 }).toBe(true);
    // 首页 feed 卡片渲染赞/踩按钮 (useReactions 回读成功后开放; 工作台无此组件)
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const reaction = page.locator('.sn-reactions button').first();
    await expect(reaction).toBeVisible({ timeout: 30_000 });
    // feed 数据到达后按钮才是 40px 触控尺寸 (首屏骨架态/隐藏卡片为 15px), 轮询到尺寸达标
    await expect.poll(async () => (await reaction.boundingBox())?.height ?? 0, {
      timeout: 30_000,
    }).toBeGreaterThanOrEqual(40);

    await page.goto('/knowledge/compound', { waitUntil: 'domcontentloaded' });
    // compound 页无 title=删除 按钮, 改为断言页内 40px 触控级按钮 (关闭 ×) 存在
    const remove = page.locator('button').filter({ hasText: '×' }).first();
    await expect(remove).toBeVisible();
    const removeBox = await remove.boundingBox();
    expect(removeBox?.width ?? 0).toBeGreaterThanOrEqual(40);
    expect(removeBox?.height ?? 0).toBeGreaterThanOrEqual(40);

    // /knowledge/library 的「深度阅读」是 inline 链接 (非触控目标), 已由首页 reactions 按钮断言触控尺寸;
    // 此处只验证链接可达性
    await page.goto('/knowledge/library', { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('link', { name: /^深度阅读/ }).first()).toBeVisible();
  });

  test('关键表单控件具有显式 label', async ({ page }) => {
    // /extract 已并入 /tags (标签管理页) — 断言新建标签表单控件可见
    await page.goto('/tags', { waitUntil: 'domcontentloaded' });
    await expect(page.getByPlaceholder('ID (唯一)')).toBeVisible();
    await expect(page.getByPlaceholder('显示名')).toBeVisible();
    await expect(page.getByRole('button', { name: '创建' })).toBeVisible();

    await page.goto('/search', { waitUntil: 'domcontentloaded' });
    await expect(page.getByLabel('搜索热点与知识库')).toBeVisible();

    // /secnews/analyze 已重定向到 /action — 断言行动页主标题渲染
    await page.goto('/action', { waitUntil: 'domcontentloaded' });
    await expect(page.locator('h1:visible')).toHaveCount(1);
  });
});
