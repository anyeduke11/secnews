import { test, expect, type Page } from '@playwright/test'
import { PAGE_ROUTE_PATHS, REDIRECT_SPECS } from '../app/routeManifest'

function monitorPage(page: Page) {
  const errors: string[] = []
  const apiRequests: string[] = []
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  page.on('request', (r) => {
    const path = new URL(r.url()).pathname
    if (path === '/api' || path.startsWith('/api/')) apiRequests.push(`${r.method()} ${path}`)
  })
  return { errors, apiRequests }
}

test('跨浏览器：核心交互、场景切换与零后端请求', async ({ page, browserName }) => {
  const mon = monitorPage(page)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await expect(page.getByText('看见信号，留存证据。')).toBeVisible()
  await expect(page.locator('.primary-nav__item')).toHaveCount(4)
  await expect(page.locator('.mock-status-pill')).toBeVisible()
  await expect(page.locator('html')).not.toHaveAttribute('data-theme')
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).colorScheme)).toBe('light')
  const labels = await page.locator('.heartbeat-row > span:first-child').allTextContents()
  expect(labels).toEqual(['管道状态', '源在线', '今日收录', '管线漏斗', '队列'])

  const latency = await page.evaluate(async () => {
    const tab = Array.from(document.querySelectorAll<HTMLButtonElement>('.tabs__tab')).find((b) => b.textContent?.includes('待读队列'))!
    const start = performance.now()
    tab.click()
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))
    return { ms: performance.now() - start, selected: tab.getAttribute('aria-selected') }
  })
  expect(latency.selected).toBe('true')
  expect(latency.ms, `${browserName} click->DOM ${latency.ms}`).toBeLessThan(100)

  const scenario = page.getByLabel('切换演示状态场景')
  await scenario.selectOption('degraded')
  await expect(page.getByText('降级模式已启用')).toBeVisible()
  await page.getByRole('button', { name: '恢复正常样本' }).click()
  await scenario.selectOption('empty')
  await page.getByRole('button', { name: '恢复正常示例数据' }).click()
  await expect(page.getByText('看见信号，留存证据。')).toBeVisible()
  await scenario.selectOption('error')
  await expect(page.getByText(/HTTP 503/)).toBeVisible()
  await page.getByRole('button', { name: /重试/ }).click()
  await expect(page.getByText('看见信号，留存证据。')).toBeVisible({ timeout: 6000 })
  await scenario.selectOption('loading')
  await expect(page.locator('[aria-label="正在载入示例视图"]')).toBeVisible()
  await scenario.selectOption('normal')

  const dirBtn = page.getByRole('button', { name: '模块目录' }).first()
  const handle = await dirBtn.elementHandle()
  await dirBtn.click()
  await expect(page.getByRole('dialog', { name: '全量功能模块目录' })).toBeVisible()
  await page.getByLabel('搜索功能模块').fill('流水线')
  await expect(page.locator('.module-directory-card').first()).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  if (handle) expect(await handle.evaluate((el) => document.activeElement === el)).toBe(true)
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})

test('跨浏览器：业务链、人工闸与权限反馈', async ({ page }) => {
  const mon = monitorPage(page)
  await page.goto('/work')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await page.getByRole('tab', { name: /本周行动/ }).click()
  await expect(page).toHaveURL(/tab=action/)
  await page.getByRole('tab', { name: /今日简报/ }).click()
  const advance = page.getByRole('button', { name: /推进下一就绪步/ })
  for (let i = 0; i < 4; i += 1) {
    if (await page.getByText('停在安全闸前').isVisible()) break
    await advance.click()
  }
  await expect(page.getByText('停在安全闸前')).toBeVisible()
  const runStep = page.locator('.flow-step', { hasText: '执行 Run' }).first()
  await expect(runStep.locator('.flow-step__status')).not.toHaveText('已完成')

  await page.goto('/cases/case-001')
  await page.getByRole('tab', { name: /证据材料/ }).click()
  await expect(page).toHaveURL(/section=evidence/)
  await page.getByRole('button', { name: '附加证据材料' }).click()
  const matModal = page.getByRole('dialog', { name: '附加证据材料' })
  await matModal.getByRole('button', { name: '附加到本案' }).click()
  await expect(matModal.getByText(/请输入合法/)).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('tab', { name: /知识采用/ }).click()
  await page.getByRole('button', { name: '采用', exact: true }).first().click()
  await expect(page.getByText(/已记录「采用」决策/)).toBeVisible()

  await page.goto('/action/console')
  await expect(page.locator('.console-lane')).toHaveCount(4)
  const claimBtn = page.getByRole('button', { name: '认领', exact: true }).first()
  if (await claimBtn.isVisible()) await claimBtn.click()
  await page.getByRole('button', { name: '请求启动' }).first().click()
  await expect(page.getByText('EXECUTOR_UNCONNECTED').first()).toBeVisible()

  await page.goto('/settings?cat=models')
  await expect(page.locator('#main-content h1').first()).toBeVisible()
  await expect(page.locator('#main-content')).toContainText(/模型|AI/)
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})

test('跨浏览器：360 / 768 / 1200 响应式、触控目标与弹窗边界', async ({ page }) => {
  const mon = monitorPage(page)
  const routes = ['/', '/work', '/knowledge', '/settings', '/__design']
  for (const width of [360, 768, 1200]) {
    await page.setViewportSize({ width, height: 900 })
    for (const route of routes) {
      await page.goto(route)
      await expect(page.locator('#main-content h1').first()).toBeVisible()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      expect(overflow, `${route} at ${width}px overflow=${overflow}`).toBeLessThanOrEqual(1)
      if (width >= 1200) await expect(page.locator('.mobile-menu-wrap')).toBeHidden()
      else {
        await expect(page.locator('.mobile-menu-wrap')).toBeVisible()
        const box = await page.locator('#primary-sidebar').boundingBox()
        expect(box && box.x + box.width <= 2, `${route} sidebar should be off-canvas at ${width}`).toBe(true)
      }
    }
  }

  await page.setViewportSize({ width: 360, height: 800 })
  await page.goto('/')
  await expect(page.getByText('看见信号，留存证据。')).toBeVisible()
  await page.getByRole('button', { name: /打开主导航/ }).click()
  await expect(page.locator('#primary-sidebar')).toHaveClass(/is-open/)
  await page.keyboard.press('Escape')
  await expect(page.locator('#primary-sidebar')).not.toHaveClass(/is-open/)
  await expect(page.getByRole('button', { name: /关闭主导航|打开主导航/ }).first()).toBeFocused()

  const shortTargets = await page.evaluate(() => {
    const sels = '.btn, .icon-btn, .tabs__tab, .segmented__item'
    return Array.from(document.querySelectorAll<HTMLElement>(sels))
      .filter((el) => el.offsetParent !== null)
      .map((el) => ({ cls: el.className, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 43.5)
  })
  expect(shortTargets).toEqual([])

  await page.getByRole('button', { name: '导入 URL' }).first().click()
  const modalBox = await page.getByRole('dialog', { name: '导入情报 URL' }).boundingBox()
  expect(modalBox).toBeTruthy()
  expect(modalBox!.x).toBeGreaterThanOrEqual(0)
  expect(modalBox!.x + modalBox!.width).toBeLessThanOrEqual(360.5)
  await page.keyboard.press('Escape')
  expect(await page.evaluate(() => document.body.style.overflow)).not.toBe('hidden')
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})

test('跨浏览器：26 个业务路由全部可达且导航归属唯一', async ({ page }) => {
  const mon = monitorPage(page)
  await page.setViewportSize({ width: 1440, height: 900 })
  for (const pattern of PAGE_ROUTE_PATHS) {
    const url = pattern
      .replace(':caseId', 'case-001')
      .replace(':type', 'hotspot')
      .replace(':id', pattern.includes('deep-read') ? 'ki-1' : 'hs-1041')
    await page.goto(url)
    await expect(page.locator('#main-content h1').first(), `route ${url} should render h1`).toBeVisible({ timeout: 20000 })
    await expect(page.locator('[data-testid="not-found-page"]')).toHaveCount(0)
    await expect(page.locator('.primary-nav__item[aria-current="page"]')).toHaveCount(1)
    const subActive = await page.locator('.subnav-link.is-current').count()
    expect(subActive, `${pattern} current subtab count`).toBeLessThanOrEqual(1)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow, `${pattern} desktop horizontal overflow`).toBeLessThanOrEqual(1)
  }
  await page.goto('/definitely-missing-page-hmz')
  await expect(page.locator('[data-testid="not-found-page"]')).toBeVisible()
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})

test('跨浏览器：23 个具名重定向与查询参数透传', async ({ page }) => {
  const mon = monitorPage(page)
  for (const spec of REDIRECT_SPECS) {
    if (spec.kind === 'legacyKnowledge') continue
    const sourcePath = spec.path.replace(':cat', 'security').replace(':id', 'ki-1')
    const targetTitle = spec.kind === 'reader' ? '/knowledge/deep-read/ki-1' : (spec.to ?? '/')
    const targetUrl = new URL(targetTitle, 'http://127.0.0.1:8900')
    await page.goto(`${sourcePath}?e2e_trace=1`)
    if (spec.preserveQuery) targetUrl.searchParams.set('e2e_trace', '1')
    const expectedHref = `${targetUrl.pathname}${targetUrl.search}`
    await expect.poll(() => {
      const u = new URL(page.url())
      return `${u.pathname}${u.search}`
    }, { timeout: 12000 }).toBe(expectedHref)
    await page.waitForLoadState('networkidle')
  }

  for (const stepName of ['import', 'process', 'compile', 'compound']) {
    await page.goto(`/knowledge/${stepName}?old=1`)
    await expect(page).toHaveURL(new RegExp(`/knowledge/pipeline\\?step=${stepName}`))
  }
  await page.goto('/knowledge/unknown-step?old=1')
  await expect(page).toHaveURL(/\/knowledge$/)
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})

test('跨浏览器：无障碍焦点、减动效与计算对比度', async ({ page, browserName }) => {
  const mon = monitorPage(page)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/__design')
  await expect(page.locator('#main-content h1').first()).toBeVisible()
  await expect(page.locator('[role="tablist"]').first().getByRole('tab')).toHaveCount(8)
  await page.goto('/__design?tab=tokens')
  await expect(page.locator('#main-content')).toContainText(/对比度|WCAG/)
  await page.goto('/__design?tab=motion')
  await expect(page.locator('#main-content')).toContainText(/帧率|FPS|基准/)

  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.getByText('看见信号，留存证据。')).toBeVisible()
  const motionDurations = await page.locator('.btn').first().evaluate((el) => {
    const cs = getComputedStyle(el).transitionDuration.split(',').map((v) => v.trim()).filter(Boolean)
    return cs.map((v) => v.endsWith('ms') ? parseFloat(v) : parseFloat(v) * 1000)
  })
  expect(Math.max(...motionDurations)).toBeLessThan(0.2)
  await page.emulateMedia({ reducedMotion: 'no-preference' })

  await page.goto('/')
  await page.keyboard.press(browserName === 'webkit' ? 'Alt+Tab' : 'Tab')
  await expect(page.locator('.skip-link')).toBeFocused()
  await page.keyboard.press('Enter')
  expect(await page.evaluate(() => window.location.hash)).toBe('#main-content')

  await page.goto('/')
  await page.getByRole('button', { name: '导入 URL' }).first().click()
  await expect(page.getByRole('dialog', { name: '导入情报 URL' })).toBeVisible()
  for (let i = 0; i < 14; i += 1) {
    await page.keyboard.press('Tab')
    const inside = await page.evaluate(() => {
      const dialog = document.querySelector('[role="dialog"]')
      return Boolean(dialog && dialog.contains(document.activeElement))
    })
    expect(inside, `focus escaped dialog on Tab #${i + 1}`).toBe(true)
  }
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  expect(await page.evaluate(() => document.body.style.overflow)).not.toBe('hidden')

  for (const route of ['/', '/work', '/knowledge', '/settings', '/__design']) {
    await page.goto(route)
    await expect(page.locator('#main-content h1').first()).toBeVisible()
    await page.waitForTimeout(350)
    const failures = await page.evaluate(() => {
      const parseColor = (c: string): [number, number, number, number] | null => {
        const m = c.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+))?\s*\)/)
        if (!m) return null
        return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])]
      }
      const lum = (rgb: number[]) => {
        const ch = rgb.map((v) => { const n = v / 255; return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4 })
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
      }
      const ratio = (a: number[], b: number[]) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05)
      const issues: string[] = []
      const nodes = Array.from(document.querySelectorAll<HTMLElement>('main *')).slice(0, 2200)
      for (const el of nodes) {
        const directText = Array.from(el.childNodes).some((n) => n.nodeType === Node.TEXT_NODE && Boolean(n.textContent?.trim()))
        if (!directText || el.closest('[aria-hidden="true"], .skeleton')) continue
        const cs = getComputedStyle(el)
        if (cs.visibility === 'hidden' || cs.display === 'none' || el.getClientRects().length === 0) continue
        if (el.getAttribute('aria-disabled') === 'true' || (el as HTMLButtonElement).disabled) continue
        let opacityOk = true
        let p: HTMLElement | null = el
        let bgColor = 'rgba(0,0,0,0)'
        while (p) {
          if (Number(getComputedStyle(p).opacity) < 0.95) { opacityOk = false; break }
          const bg = getComputedStyle(p).backgroundColor
          if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') { bgColor = bg; break }
          p = p.parentElement
        }
        if (!opacityOk) continue
        const fg = parseColor(cs.color)
        const bg = parseColor(bgColor)
        if (!fg || !bg || fg[3] < 1) continue
        const r = ratio(fg, bg)
        const size = parseFloat(cs.fontSize)
        const weight = Number.parseInt(cs.fontWeight, 10) || 400
        const min = size >= 24 || (size >= 18.66 && weight >= 700) ? 3 : 4.5
        if (r + 0.01 < min) issues.push(`${el.tagName}.${el.className} "${(el.textContent || '').trim().slice(0, 18)}" ${cs.color} on ${bgColor} = ${r.toFixed(2)} (<${min})`)
      }
      return issues.slice(0, 25)
    })
    expect(failures, `WCAG contrast failures on ${route}: ${failures.join(' | ')}`).toEqual([])
  }
  expect(mon.apiRequests).toEqual([])
  expect(mon.errors).toEqual([])
})
