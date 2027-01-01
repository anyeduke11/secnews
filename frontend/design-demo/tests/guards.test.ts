import { readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { COLOR_TOKENS, CONTRAST_CHECKS, TYPE_SCALE } from '../design-system/tokens'
import { PAGE_COMPONENTS } from '../app/DemoApp'
import { PAGE_ROUTE_PATHS, REDIRECT_SPECS } from '../app/routeManifest'
import { PRIMARY_MENUS } from '../app/navigation'
import { APP_BRAND } from '../app/brand'
import { MockWorkbenchDataSource } from '../services/mockDataSource'

const here = dirname(fileURLToPath(import.meta.url))
const demoDir = resolve(here, '..')
const frontendDir = resolve(demoDir, '..')
const tokensCss = readFileSync(join(demoDir, 'design-system/tokens.css'), 'utf8')

function walk(dir: string): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) out.push(...walk(full))
    else out.push(full)
  }
  return out
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '')
  return [0, 2, 4].map((i) => Number.parseInt(clean.slice(i, i + 2), 16)) as [number, number, number]
}

function luminance(hex: string): number {
  const linear = hexToRgb(hex).map((v) => {
    const c = v / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
}

export function contrastRatio(fg: string, bg: string): number {
  const a = luminance(fg)
  const b = luminance(bg)
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

interface RouteEvent { kind: 'open' | 'close'; raw: string; selfClose: boolean }

/** 引号与大括号感知扫描，避免被 JSX 属性内的 <Component /> 或 => 截断。 */
function parseProductionRoutes(source: string) {
  const clean = source
    .replace(/\{\/\*[\s\S]*?\*\/\}/g, '')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\/\/[^\n]*/g, '')
  const events: RouteEvent[] = []
  let i = 0
  while (i < clean.length) {
    if (clean.startsWith('</Route>', i)) { events.push({ kind: 'close', raw: '</Route>', selfClose: false }); i += 8; continue }
    if (clean.startsWith('<Route', i) && (i + 6 === clean.length || !/[A-Za-z0-9]/.test(clean[i + 6]))) {
      let j = i + 6
      let depth = 0
      let quote = ''
      while (j < clean.length) {
        const ch = clean[j]
        if (quote) {
          if (ch === quote && clean[j - 1] !== '\\') quote = ''
        } else if (ch === '"' || ch === "'" || ch === '`') quote = ch
        else if (ch === '{') depth += 1
        else if (ch === '}') depth -= 1
        else if (ch === '>' && depth === 0) break
        j += 1
      }
      const raw = clean.slice(i, j + 1)
      events.push({ kind: 'open', raw, selfClose: raw.trimEnd().endsWith('/>') })
      i = j + 1
      continue
    }
    i += 1
  }
  const stack: string[] = []
  const rows: Array<{ resolved: string; isLayout: boolean; isRedirect: boolean }> = []
  for (const ev of events) {
    if (ev.kind === 'close') { stack.pop(); continue }
    const pathMatch = ev.raw.match(/\bpath="([^"]+)"/)
    const p = pathMatch ? pathMatch[1] : null
    const isIndex = /\bindex\b/.test(ev.raw)
    const parent = stack.length > 0 ? stack[stack.length - 1] : ''
    let full = parent
    let isLayout = false
    if (isIndex) full = parent || '/'
    else if (p === null) { full = parent; isLayout = true }
    else if (p === '*') full = '*'
    else if (p.startsWith('/')) full = p
    else full = parent ? `${parent.replace(/\/$/, '')}/${p}` : `/${p}`
    rows.push({ resolved: full, isLayout, isRedirect: /Navigate|Redirect/.test(ev.raw) })
    if (!ev.selfClose) stack.push(full)
  }
  return { openCount: events.filter((e) => e.kind === 'open').length, stackLeft: stack.length, rows }
}

describe('浅色唯一主题与 Token 守卫', () => {
  const allSourceFiles = walk(demoDir).filter((f) => !f.includes(`${join('tests')}`) && /\.(ts|tsx|css|html)$/.test(f))

  it('演示源码不含暗色模式代码、变量或适配逻辑', () => {
    const forbidden = [
      new RegExp('data-' + 'theme'),
      new RegExp('pre' + 'fers-color-scheme'),
      new RegExp(['color-scheme:', 'dark'].join(' ')),
      /\bThemeProvider\b/,
      /\bdarkMode\b/,
      /\bdark:/,
    ]
    for (const file of allSourceFiles) {
      const text = readFileSync(file, 'utf8')
      for (const pattern of forbidden) expect(pattern.test(text), `${relative(demoDir, file)} matched ${pattern}`).toBe(false)
    }
    expect(tokensCss).toContain('color-scheme: light;')
  })

  it('非 Token 样式表不硬编码 hex/rgb 色值，所有 CSS 变量引用可解析', () => {
    const defined = new Set<string>()
    for (const m of tokensCss.matchAll(/(--[a-z0-9-]+)\s*:/g)) defined.add(m[1])
    const localDynamic = new Set(['--stack-gap', '--cluster-gap', '--drawer-x', '--heat-cols', '--progress-ratio', '--skeleton-width'])
    for (const file of allSourceFiles.filter((f) => f.endsWith('.css'))) {
      const css = readFileSync(file, 'utf8')
      if (!file.endsWith('tokens.css')) expect(/#[0-9a-fA-F]{3,8}\b|rgba?\(/.test(css)).toBe(false)
      for (const m of css.matchAll(/var\((--[a-z0-9-]+)/g)) {
        expect(defined.has(m[1]) || localDynamic.has(m[1]), `${relative(demoDir, file)} unknown var ${m[1]}`).toBe(true)
      }
    }
  })

  it('Token 元数据与 CSS 变量值一致，TYPE_SCALE 引用存在', () => {
    for (const token of COLOR_TOKENS) {
      const escaped = token.cssVar.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      const match = tokensCss.match(new RegExp(`${escaped}\\s*:\\s*(#[0-9A-Fa-f]{6})`))
      expect(match?.[1]?.toUpperCase(), token.name).toBe(token.hex.toUpperCase())
    }
    for (const typeToken of TYPE_SCALE) expect(tokensCss).toContain(`${typeToken.token}:`)
  })

  it('WCAG 2.1 文本对比度 >=4.5 与非文本控件边界 >=3.0', () => {
    for (const item of CONTRAST_CHECKS) {
      const fgMatch = tokensCss.match(new RegExp(`${item.fg}\\s*:\\s*(#[0-9A-Fa-f]{6})`))
      const bgMatch = tokensCss.match(new RegExp(`${item.bg}\\s*:\\s*(#[0-9A-Fa-f]{6})`))
      expect(fgMatch && bgMatch, item.label).toBeTruthy()
      const ratio = contrastRatio(fgMatch![1], bgMatch![1])
      expect(ratio, `${item.label} = ${ratio.toFixed(2)}`).toBeGreaterThanOrEqual(item.min)
    }
  })

  it('演示源码不发起 fetch 网络请求、不读写浏览器存储（剥离注释后扫描）', () => {
    for (const file of allSourceFiles) {
      const raw = readFileSync(file, 'utf8')
      const code = raw.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '')
      expect(/\bfetch\s*\(/.test(code), relative(demoDir, file)).toBe(false)
      expect(code.includes('local' + 'Storage'), relative(demoDir, file)).toBe(false)
    }
  })
})

describe('生产路由与导航兼容守卫', () => {
  it('系统名称统一为 SecNews工作台 且无旧名称残留', () => {
    expect(APP_BRAND).toBe('SecNews工作台')
    const html = readFileSync(join(demoDir, 'index.html'), 'utf8')
    expect(html).toContain('<title>SecNews工作台')
    expect(html).not.toContain('澄光')
    const sourceFiles = walk(demoDir).filter((f) => !f.includes(`${join('tests')}`) && /\.(ts|tsx|css|html)$/.test(f))
    for (const file of sourceFiles) {
      expect(readFileSync(file, 'utf8').includes('澄光'), `${relative(demoDir, file)} 残留旧系统名`).toBe(false)
    }
  })

  it('一级菜单恒为 NAV4 四项且顺序一致', () => {
    expect(PRIMARY_MENUS).toHaveLength(4)
    expect(PRIMARY_MENUS.map((m) => m.to)).toEqual(['/', '/work', '/knowledge', '/settings'])
  })

  it('53 个生产 Route 声明 = 26 个页面 URL + 23 个具名重定向 + 通配符，演示页面 100% 映射', () => {
    const src = readFileSync(join(frontendDir, 'src/routes/index.tsx'), 'utf8')
    const parsed = parseProductionRoutes(src)
    expect(parsed.openCount).toBe(53)
    expect(parsed.stackLeft).toBe(0)
    const nonLayout = parsed.rows.filter((r) => !r.isLayout)
    const pageSet = new Set(nonLayout.filter((r) => !r.isRedirect).map((r) => r.resolved))
    const redirectSet = new Set(nonLayout.filter((r) => r.isRedirect).map((r) => r.resolved).filter((p) => p !== '*'))
    expect(pageSet.size).toBe(26)
    expect(redirectSet.size).toBe(23)
    expect(nonLayout.some((r) => r.resolved === '*' && r.isRedirect)).toBe(true)

    expect(PAGE_ROUTE_PATHS).toHaveLength(26)
    expect(new Set(PAGE_ROUTE_PATHS)).toEqual(pageSet)
    expect(REDIRECT_SPECS).toHaveLength(23)
    expect(new Set(REDIRECT_SPECS.map((s) => s.path))).toEqual(redirectSet)
    expect(Object.keys(PAGE_COMPONENTS).sort()).toEqual([...PAGE_ROUTE_PATHS].sort())
  })
})

describe('WorkbenchDataSource 诚实状态与门禁守卫', () => {
  it('情报白名单：confirmIntelCandidate 只允许 gate_status === allowed', async () => {
    const source = new MockWorkbenchDataSource()
    const candidates = await source.listIntelCandidates()
    expect(new Set(candidates.map((c) => c.gate_status))).toEqual(new Set(['allowed', 'pending', 'error', 'rejected']))
    for (const candidate of candidates) {
      const result = await source.confirmIntelCandidate(candidate.id)
      if (candidate.gate_status === 'allowed') expect(result.ok).toBe(true)
      else {
        expect(result.ok).toBe(false)
        expect(result.code).toBe('INTEL_GATE_NOT_ALLOWED')
      }
    }
  })

  it('驳回原因不能为空，错误不静默吞掉', async () => {
    const source = new MockWorkbenchDataSource()
    const result = await source.rejectIntelCandidate('ic-01', '   ')
    expect(result.ok).toBe(false)
    expect(result.code).toBe('REASON_REQUIRED')
  })

  it('Run 执行未连接时 fail-closed 返回机器码且不伪造 run 状态或产物', async () => {
    const source = new MockWorkbenchDataSource()
    const queued = (await source.listRuns()).items.find((r) => r.status === 'queued')!
    expect(queued).toBeTruthy()
    await source.transitionRun(queued.id, 'claim')
    const start = await source.transitionRun(queued.id, 'start')
    expect(start.ok).toBe(false)
    expect(start.code).toBe('EXECUTOR_UNCONNECTED')
    expect(start.run).toBeUndefined()
    const after = (await source.listRuns()).items.find((r) => r.id === queued.id)!
    expect(after.status).not.toBe('succeeded')
    expect(after.artifact_ids ?? []).toEqual(queued.artifact_ids ?? [])
  })

  it('六步审批推进到 Run 步骤时停止在人工/工具闸前，不伪造 run_id 与闭环', async () => {
    const source = new MockWorkbenchDataSource()
    let sawBlockedRun = false
    for (let i = 0; i < 10; i += 1) {
      const result = await source.advanceAdviceFlow('adv-101')
      expect(result).not.toBeNull()
      expect(result!.flow.run_id).toBeNull()
      expect(result!.flow.steps.find((s) => s.key === 'run')?.status).not.toBe('done')
      if (!result!.advanced) {
        expect(result!.message).toMatch(/执行器|Run|闸/)
        sawBlockedRun = true
        break
      }
    }
    expect(sawBlockedRun).toBe(true)
  })

  it('allowed_actions 外的 Action 操作被拒绝且不改变对象', async () => {
    const source = new MockWorkbenchDataSource()
    const planned = (await source.listActions()).items.find((a) => a.status === 'planned' && a.allowed_actions?.includes('approve'))!
    expect(planned).toBeTruthy()
    const approved = await source.transitionAction(planned.id, 'approve')
    expect(approved?.status).toBe('approved')
    expect(approved?.allowed_actions).not.toContain('approve')
    const again = await source.transitionAction(planned.id, 'approve')
    expect(again).toBeNull()
    const stored = (await source.listActions()).items.find((a) => a.id === planned.id)!
    expect(stored.status).toBe('approved')
  })

  it('SM-2 复习评分边界 fail-loud，合法评分推进间隔', async () => {
    const source = new MockWorkbenchDataSource()
    expect(await source.gradeReview('rev-1', -1)).toBeNull()
    expect(await source.gradeReview('rev-1', 6)).toBeNull()
    expect(await source.gradeReview('rev-1', 2.5)).toBeNull()
    const before = (await source.listReviewCards()).find((c) => c.id === 'rev-1')!
    const after = await source.gradeReview('rev-1', 4)
    expect(after?.reps).toBe(before.reps + 1)
    expect(after?.interval_days).toBeGreaterThanOrEqual(before.interval_days)
  })

  it('搜索筛选与「只看安全」口径生效，全部返回信封结构一致', async () => {
    const source = new MockWorkbenchDataSource()
    const all = await source.listHotspots({ securityOnly: false, limit: 100 })
    const safeOnly = await source.listHotspots({ securityOnly: true, limit: 100 })
    expect(all.items.map((i) => i.id)).toContain('hs-1054')
    expect(safeOnly.items.map((i) => i.id)).not.toContain('hs-1054')
    expect(all.total).toBeGreaterThan(safeOnly.total)
    expect(safeOnly.total).toBe(safeOnly.items.length)
    expect(safeOnly.next_cursor).toBeNull()
  })
})
