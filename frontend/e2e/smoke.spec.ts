import { test, expect, Page } from '@playwright/test';

/**
 * 冒烟测试 (V9 NAV4 口径, DEV-0478 重写):
 * 旧版断言「/ 重定向到 /data」为 pre-V9 世界观 — /data 路由已不存在,
 * / = 资讯雷达 (SentinelHomePage)。本套改为: 壳可达 + 四菜单直达 + 无 console error。
 * 验证 Vite dev server + React 路由 + 后端 API 三个链路打通。
 */

// 收集 console error (允许 React DevTools warning 等 noise)
function attachConsoleErrorListener(page: Page, errors: string[]) {
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      // 允许网络错误 noise (后端可能 5xx), 但 React 渲染错误必须捕获
      if (
        !text.includes('Failed to load resource') &&
        !text.includes('favicon') &&
        !text.includes('ERR_CONNECTION_REFUSED')
      ) {
        errors.push(text);
      }
    }
  });
  page.on('pageerror', (err) => {
    errors.push(`pageerror: ${err.message}`);
  });
}

test.describe('@smoke 冒烟测试 - V9 壳与四菜单', () => {
  let consoleErrors: string[];

  test.beforeEach(async ({ page }) => {
    consoleErrors = [];
    attachConsoleErrorListener(page, consoleErrors);
    // FR-15 首启向导为壳内全屏覆盖层：本套件断言壳/数据流，预置 done
    // 记录避免覆盖层拦截点击 (CI @3c404f88 e2e-smoke 390px 抽屉用例失败根因;
    // 键与形状对齐 onboardingModel.ts, 同 SentinelActionPage.test 处置)
    await page.addInitScript(() => {
      localStorage.setItem(
        'hotspot:onboarding.v1',
        JSON.stringify({ outcome: 'done', atStep: 'triage', at: 'e2e-smoke' }),
      );
    });
  });

  test.afterEach(() => {
    expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toEqual([]);
  });

  test('首页 "/" 直接渲染资讯雷达 (不再重定向 /data)', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveURL(/\/$/);
    // V9 侧栏壳存在 (232px 暗色左侧栏 + 4 个一级入口)
    await expect(page.locator('.sn-shell')).toBeVisible();
    await expect(page.locator('.sn-sidebar .navitem')).toHaveCount(4);
  });

  test('index.html title 正确 (品牌口径: 热点地图 - SecNews)', async ({ page }) => {
    await page.goto('/');
    const title = await page.title();
    expect(title).toContain('热点地图');
    expect(title).toContain('SecNews');
    // 钉住不回退到旧英文品牌名
    expect(title).not.toMatch(/HOTSPOT MAP/i);
  });

  test('页面根节点 #root 渲染了内容', async ({ page }) => {
    await page.goto('/');
    const root = page.locator('#root');
    await expect(root).toBeVisible();
    const text = await root.textContent();
    expect(text?.trim().length ?? 0).toBeGreaterThan(0);
  });

  test('四菜单直达: /work /knowledge /settings 均可加载且侧栏点亮唯一项', async ({ page }) => {
    for (const path of ['/work', '/knowledge', '/settings']) {
      await page.goto(path);
      await expect(page).toHaveURL(new RegExp(`${path}$`));
      await expect(page.locator('.sn-shell')).toBeVisible();
      // current 唯一化 (chip/nav 双亮回归钉)。F5 复核: 侧栏类名实为 .navitem.active
      // (MenuNav.tsx L69), 旧写法 .sn-navitem.current 全仓不存在 = 空断言, 已纠正。
      // 不变量按族分: 四菜单路由侧栏恒亮 1; 二级 chip ≤1 (实测 /work 无 chip 族)。
      expect(await page.locator('.navitem.active').count(), `${path} 侧栏点亮数`).toBe(1);
      expect(await page.locator('.sn-subtab.current').count(), `${path} chip 点亮数`).toBeLessThanOrEqual(1);
    }
  });

  test('侧栏系统心跳卡渲染且指标不溢出容器', async ({ page }) => {
    await page.goto('/');
    const card = page.locator('.sn-system-card');
    await expect(card).toBeVisible();
    // 溢出回归钉 (截图取证: 管线漏斗数字行超出 232px 侧栏卡):
    // 卡的滚动宽度不得超过其可视宽度
    const overflow = await card.evaluate((el) => el.scrollWidth - el.clientWidth);
    expect(overflow, `.sn-system-card 横向溢出 ${overflow}px`).toBeLessThanOrEqual(1);
  });

  test('390px 移动抽屉支持 Esc 关闭并恢复焦点', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');
    const menu = page.getByRole('button', { name: '菜单' });
    await menu.click();
    await expect(page.locator('.sn-sidebar')).toHaveClass(/open/);
    await expect(page.getByRole('link', { name: /SecNews/ })).toBeFocused();
    await expect(page.locator('.sn-main')).toHaveAttribute('inert');
    await expect(page.locator('.sn-mobile-bottom')).toHaveAttribute('inert');
    await page.keyboard.press('Escape');
    await expect(page.locator('.sn-sidebar')).not.toHaveClass(/open/);
    await expect(page.locator('.sn-main')).not.toHaveAttribute('inert');
    await expect(menu).toBeFocused();
  });

  test('390px 四主题移动底部导航激活项对比度达到 AA', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.emulateMedia({ colorScheme: 'light' });
    for (const theme of ['light', 'dark', 'paper', 'system'] as const) {
      await page.goto('/');
      await page.evaluate(value => localStorage.setItem('hotspot-theme', value), theme);
      await page.reload();
      const active = page.locator('.sn-mobile-bottom-item.active');
      await expect(active).toBeVisible();
      const contrast = await active.evaluate((el) => {
        const parse = (value: string) => value.match(/[\d.]+/g)?.map(Number) ?? [0, 0, 0, 0];
        const luminance = (rgb: number[]) => {
          const channels = rgb.slice(0, 3).map(v => {
            const c = v / 255;
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
          });
          return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
        };
        const fg = parse(getComputedStyle(el).color);
        const bg = parse(getComputedStyle(el).backgroundColor);
        const parentBg = parse(getComputedStyle(el.parentElement!).backgroundColor);
        const alpha = bg[3] ?? 1;
        const effective = bg.slice(0, 3).map((v, i) => v * alpha + parentBg[i] * (1 - alpha));
        const a = luminance(fg);
        const b = luminance(effective);
        return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      });
      expect(contrast, `${theme} 激活态对比度`).toBeGreaterThanOrEqual(4.5);
    }
  });
});
