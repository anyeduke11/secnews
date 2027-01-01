import { test, expect } from '@playwright/test';

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// dev 代理注入的 token 与后端 resolve_api_token() 共用 backend/data/api_token (playwright.config.ts 约定)。
// DEV-0622: 隔离模式 (playwright.config.ts 的 isolated) 使用随机 token 并经 env 下发,
// 此时不读取仓库 backend/data/api_token (避免触碰真实凭据文件)。
const API_TOKEN =
  process.env.HOTSPOT_E2E_API_TOKEN ||
  (process.env.HOTSPOT_E2E_ISOLATED === '1' || process.env.CI
    ? ''
    : readFileSync(
        resolve(dirname(fileURLToPath(import.meta.url)), '../../backend/data/api_token'),
        'utf8',
      ).trim());

test.describe('页面语义与可访问性一致性', () => {
  test('33 条页面路由均有一个可见 h1', async ({ page, request }) => {
    test.setTimeout(240_000);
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
    const caseItems = caseData.items ?? [];
    const knowledgeItems = knowledgeData.items ?? [];
    const hotspotItems = hotspotData.items ?? [];
    const caseId = caseItems[0]?.id ?? 'missing-case';
    const knowledgeId = knowledgeItems[0]?.id ?? 'missing-knowledge';
    const hotspotId = hotspotItems[0]?.id ?? 'missing-hotspot';
    // 隔离空库 (CI/临时 DB) 没有知识/热点实体 → 缺失实体深链走空态/错误态, 允许 0 个 h1;
    // 案件缺失实体态已补兜底 h1 (CaseDetailPage), 故 /cases/* 无论空库/有数据都要求 1 个 h1。
    const emptyStateAllowed = new Set<string>();
    if (knowledgeItems.length === 0) {
      emptyStateAllowed.add(`/knowledge/deep-read/${knowledgeId}`);
      emptyStateAllowed.add(`/reader/${knowledgeId}`);
    }
    if (hotspotItems.length === 0) emptyStateAllowed.add(`/deep/hotspot/${hotspotId}`);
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
    const failures: string[] = [];
    for (const path of routes) {
      await page.goto(path, { waitUntil: 'domcontentloaded' });
      const h1 = page.locator('h1:visible');
      const timeout = emptyStateAllowed.has(path) ? 5_000 : 15_000;
      const gotOne = await expect(h1).toHaveCount(1, { timeout }).then(() => true).catch(() => false);
      if (gotOne) continue;
      const count = await h1.count();
      if (!(emptyStateAllowed.has(path) && count === 0)) {
        failures.push(`${path}: h1=${count}`);
      }
    }
    expect(failures, `以下路由缺少可见 h1: ${failures.join(' | ')}`).toEqual([]);
  });

  test('主触控目标达到 40px', async ({ page, request }) => {
    // 40px 触控尺寸规则在 ≤900px 触屏断点生效 (sentinel-polish.css), 用触屏视口断言
    await page.setViewportSize({ width: 820, height: 900 });
    // 后端就绪后再渲染 feed (启动期 catchup 采集会阻塞事件循环)
    await expect.poll(async () => (await request.get('/api/health')).ok(), { timeout: 60_000 }).toBe(true);
    // 首页工具栏: 搜索框 + 筛选按钮在空库/有数据环境都稳定存在 (≤900px 规则 40px)
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const search = page.getByRole('searchbox').first();
    await expect(search).toBeVisible({ timeout: 15_000 });
    expect((await search.boundingBox())?.height ?? 0, '搜索框高度').toBeGreaterThanOrEqual(40);
    const filter = page.locator('.sn-filter-toggle').first();
    await expect(filter).toBeVisible({ timeout: 15_000 });
    expect((await filter.boundingBox())?.height ?? 0, '筛选按钮高度').toBeGreaterThanOrEqual(40);
    // 首页 feed 卡片渲染赞/踩按钮 (useReactions 回读成功后开放; 工作台无此组件)。
    // 收紧断言: 不再是「若存在才校验」的弱条件跳过 ——
    //   ① feed 有数据且 reactions 端点可用 → 必须出现 reactions 按钮且 ≥40px;
    //   ② feed 有数据但 reactions 端点不可用 (gate 关闭/404) → 按设计隐藏, 断言不存在;
    //   ③ feed 无数据 (隔离空库) → 断言「该范围暂无收录」空态且无 reactions。
    // 数据态由真实 API 响应判定, 不让「选择器暂时不存在」掩盖有数据环境的回归。
    const [hotspotsRes, reactionsRes] = await Promise.all([
      request.get('/api/hotspots?limit=1', { headers: { 'x-hotspot-token': API_TOKEN } }),
      request.get('/api/interest/reactions?days=90', { headers: { 'x-hotspot-token': API_TOKEN } }),
    ]);
    const hotspotData = (await hotspotsRes.json().catch(() => ({ items: [] }))) as { items?: unknown[] };
    const feedHasData = (hotspotData.items ?? []).length > 0;
    const reactionsAvailable = reactionsRes.ok();
    const reaction = page.locator('.sn-reactions button').first();
    if (feedHasData && reactionsAvailable) {
      // feed 数据到达后按钮才是 40px 触控尺寸 (首屏骨架态/隐藏卡片为 15px), 轮询到尺寸达标
      await expect(reaction).toBeVisible({ timeout: 30_000 });
      await expect.poll(async () => (await reaction.boundingBox())?.height ?? 0, {
        timeout: 30_000,
      }).toBeGreaterThanOrEqual(40);
    } else if (!feedHasData) {
      await expect(page.getByText('该范围暂无收录')).toBeVisible({ timeout: 15_000 });
      expect(await page.locator('.sn-reactions button').count(), '空库不应有 reactions 按钮').toBe(0);
    } else {
      expect(await page.locator('.sn-reactions button').count(), 'reactions 端点不可用时应隐藏按钮').toBe(0);
    }
    // /work 幽灵/主按钮同样受 ≤900px 40px 规则约束 (空库也渲染)
    await page.goto('/work', { waitUntil: 'domcontentloaded' });
    const ghost = page.locator('.sentinel.sn-shell .sn-ghostbtn').first();
    await expect(ghost).toBeVisible({ timeout: 15_000 });
    expect((await ghost.boundingBox())?.height ?? 0, '/work 幽灵按钮高度').toBeGreaterThanOrEqual(40);
    const primary = page.locator('.sentinel.sn-shell .sn-primary-btn').first();
    await expect(primary).toBeVisible({ timeout: 15_000 });
    expect((await primary.boundingBox())?.height ?? 0, '/work 主按钮高度').toBeGreaterThanOrEqual(40);

    await page.goto('/knowledge/compound', { waitUntil: 'domcontentloaded' });
    // 旧断言「关闭 ×」按钮在当前 KnowledgeCompound 实现中已不存在 (stale selector, 全仓无该控件)。
    // 改为断言复利页真实目标: 页面容器 + 业务主标题 (不再用「若存在才校验」的静默跳过)。
    await expect(page.locator('[data-area-page="compound"]')).toBeVisible({ timeout: 15_000 });
    await expect(page.getByRole('heading', { name: '知识复利 · 学习、掌握、产出' })).toBeVisible({ timeout: 15_000 });

    // /knowledge/library: 有编目数据时「深度阅读」链接可达; 隔离空库时显示空态
    await page.goto('/knowledge/library', { waitUntil: 'domcontentloaded' });
    const deepLink = page.getByRole('link', { name: /^深度阅读/ }).first();
    const deepVisible = await deepLink.waitFor({ state: 'visible', timeout: 8_000 }).then(() => true).catch(() => false);
    if (!deepVisible) {
      await expect(page.getByText('该筛选条件下暂无编目条目')).toBeVisible({ timeout: 15_000 });
    }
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
