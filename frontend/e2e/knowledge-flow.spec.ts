import { test, expect, Page } from '@playwright/test';

/**
 * 知识流 (/knowledge) 路由可达性 e2e 测试
 *
 * V9-B5 (DEV-0473) 重写: briefing/scan/alert/outbox 四模式已于 v0.7.0 (D.9) 物理删除,
 * 旧 MODES 清单为陈旧断言 (4 条路径全部 404→兜底 redirect, 测的是重定向不是页面)。
 * 现覆盖 = 知识域现存主路由: /knowledge 主页 (V9 四视图) + 4 领域子页 + review。
 *
 * 路由参考: frontend/src/routes/index.tsx
 * - /knowledge → V9 主页 (四视图 tab, 不再重定向 import)
 * - /knowledge/import · /process · /compile · /compound → KnowledgeLayout 子页
 * - /knowledge/review → ReviewMode (SM-2)
 * - /knowledge/deep-read/:id 需要具体 id, 跳过
 */

function attachErrorListener(page: Page, errors: string[]) {
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      if (
        !text.includes('Failed to load resource') &&
        !text.includes('favicon') &&
        !text.includes('ERR_CONNECTION_REFUSED')
      ) {
        errors.push(text);
      }
    }
  });
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
}

const MODES = [
  { path: '/knowledge', name: 'Knowledge 主页 (V9 四视图)' },
  { path: '/knowledge/pipeline?step=import', name: 'Import 信息导入' },
  { path: '/knowledge/pipeline?step=process', name: 'Process 处理数据' },
  { path: '/knowledge/pipeline?step=compile', name: 'Compile 知识库编译' },
  { path: '/knowledge/pipeline?step=compound', name: 'Compound 知识复利' },
  { path: '/knowledge/review', name: 'Review 复习' },
] as const;

test.describe('知识流 /knowledge 路由可达性 (V9-B5 重写, 旧 6 模式已随 v0.7.0 删除)', () => {
  let consoleErrors: string[];

  test.beforeEach(({ page }) => {
    consoleErrors = [];
    attachErrorListener(page, consoleErrors);
  });

  test.afterEach(() => {
    expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toEqual([]);
  });

  test('/knowledge index 渲染 V9 四视图主页 (V9-B5 / DEV-0473, 不再重定向 import)', async ({ page }) => {
    await page.goto('/knowledge');
    await expect(page).toHaveURL(/\/knowledge\/?$/, { timeout: 10_000 });
    // 四视图 tab 是主页的稳定锚点
    await expect(page.getByRole('tab', { name: '知识图谱' })).toBeVisible({ timeout: 15_000 });
    await expect(page.getByRole('tab', { name: '知识卡片' })).toBeVisible();
    await expect(page).not.toHaveURL(/\/knowledge\/import/);
  });

  for (const mode of MODES) {
    test(`${mode.name} (${mode.path}) 加载无 console error`, async ({ page }) => {
      await page.goto(mode.path);
      // Suspense fallback 应消失
      await expect(page.getByText('正在排版…')).toHaveCount(0, { timeout: 15_000 });
      // URL 应保持 (pipeline 模式带 ?step=; 其余保持原路径; 均未被 404 fallback 吃掉)
      if (mode.path.includes('?step=')) {
        await expect(page).toHaveURL(/\/knowledge\/pipeline\?step=/);
      } else {
        await expect(page).toHaveURL(new RegExp(mode.path.replace('/', '\\/')));
      }
      // 页面有内容
      const root = page.locator('#root');
      const text = await root.textContent();
      expect(text?.trim().length ?? 0).toBeGreaterThan(0);
    });
  }

  // ── DEV-0479 复习页显示异常回归钉 ──────────────────────────────
  test('/reviews 重定向到 /knowledge/review (旧入口兼容)', async ({ page }) => {
    await page.goto('/reviews');
    await expect(page).toHaveURL(/\/knowledge\/review$/, { timeout: 10_000 });
    await expect(page.getByRole('heading', { name: '间隔复习' })).toBeVisible({ timeout: 15_000 });
  });

  test('复习卡不显示裸 entity_id 作 h4 主标题 (enrich 契约)', async ({ page }) => {
    await page.goto('/knowledge/review');
    await expect(page.getByRole('heading', { name: '间隔复习' })).toBeVisible({ timeout: 15_000 });
    // 等数据渲染 (卡片或空态)
    await page.waitForTimeout(2000);
    // h4 主标题不得是 entity_id 形态 (如 ai_小互AI_1b8d52a1396d / reddit_IT之家_b05ae429e1e2)
    const bareIdHeadings = await page.evaluate(() =>
      Array.from(document.querySelectorAll('h4'))
        .map(h => h.textContent ?? '')
        .filter(t => /^[a-z]+_[\s\S]+_[0-9a-f]{12}$/.test(t.trim())),
    );
    expect(bareIdHeadings, `裸 ID 主标题: ${bareIdHeadings.join(' | ')}`).toEqual([]);
    // 复习页不得携带 KnowledgeLayout 总览导航 (主路径卡组)
    await expect(page.locator('[data-testid="knowledge-main-paths"]')).toHaveCount(0);
  });
});
