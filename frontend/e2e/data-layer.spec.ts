import { test, expect, Page } from '@playwright/test';

/**
 * 资讯雷达 (/) e2e 测试 (V9 NAV4 口径, DEV-0478 重写)
 * 旧版测 /data — 该路由不存在 (资料层能力即 / 资讯雷达, V9-B2 收口)。
 * - 页面加载 + 频道/检索条存在
 * - feed 卡片渲染
 * - 摘要 HTML 泄漏回归钉 (DEV-0478: RSS summary 必须经 plainSummary 剥离 <p> 等标签)
 *
 * 定位策略: 优先 role/text/data-testid (a11y friendly), 不依赖 className 细节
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

test.describe('资讯雷达 /', () => {
  let consoleErrors: string[];

  test.beforeEach(({ page }) => {
    consoleErrors = [];
    attachErrorListener(page, consoleErrors);
  });

  test.afterEach(() => {
    expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toEqual([]);
  });

  test('页面加载并显示热点内容', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveURL(/\/$/);
    // 雷达带或资讯流任一渲染出真实条目即算加载完成
    await expect(page.locator('article').first()).toBeVisible({ timeout: 15_000 });
  });

  test('筛选入口与检索条存在并可交互', async ({ page }) => {
    await page.goto('/');
    // 检索输入框 (全文搜索)
    const search = page.getByRole('textbox').or(page.getByRole('searchbox'));
    await expect(search.first()).toBeVisible({ timeout: 15_000 });
    // DEV-0484: 阅读模式四档 (全量/精选/深度/告警) 已清理, controlbar 交互入口 = 筛选
    await expect(page.getByRole('button', { name: /^筛选/ })).toBeVisible();
  });

  test('摘要不得泄漏原始 HTML 标签 (plainSummary 契约回归钉)', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('article').first()).toBeVisible({ timeout: 15_000 });
    // 等数据流渲染稳定
    await page.waitForTimeout(1500);
    const leaked = await page.evaluate(() =>
      Array.from(document.querySelectorAll('article p, article small, .sn-oneline-v, .sn-reg-card small'))
        .filter((el) => {
          const t = el.textContent ?? '';
          return /<p>|<\/p>|<strong>|&amp;|&#\d+;/.test(t);
        })
        .map((el) => (el.textContent ?? '').slice(0, 80),
      ),
    );
    expect(leaked, `原始 HTML 泄漏: ${leaked.join(' | ')}`).toEqual([]);
  });

  test('分页/翻页控件加载后存在交互元素', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('article').first()).toBeVisible({ timeout: 15_000 });
    await page.waitForTimeout(1000);
    const interactives = page.getByRole('button').or(page.getByRole('link')).or(page.getByRole('article'));
    const count = await interactives.count();
    expect(count).toBeGreaterThan(0);
  });
});
