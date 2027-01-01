import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { configDefaults } from 'vitest/config'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { randomBytes } from 'node:crypto'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

// v0.9.0 B-4 (DEV-0518): 后端 token 默认启用 — dev 代理统一注入 X-Hotspot-Token,
// 前端 fetch 与 EventSource (无法带自定义头) 都经此通道, 前端零改动。
// 与后端 resolve_api_token() 共用同一持久化文件 backend/data/api_token:
// 存在即读取; 缺失则按同规格预生成并 0600 落盘 (先后端/vite 启动顺序无关)。
const here = dirname(fileURLToPath(import.meta.url))
function devApiToken(): string {
  const explicit = (process.env.HOTSPOT_API_TOKEN ?? '').trim()
  if (explicit) return explicit
  const file = resolve(here, '../backend/data/api_token')
  try {
    if (existsSync(file)) {
      const stored = readFileSync(file, 'utf8').trim()
      if (stored) return stored
    }
    const token = randomBytes(32).toString('base64url')
    mkdirSync(dirname(file), { recursive: true })
    writeFileSync(file, `${token}\n`, { mode: 0o600 })
    return token
  } catch {
    return '' // 读写失败: 后端将用进程内随机 token, dev 需显式设 HOTSPOT_API_TOKEN
  }
}

// v1.0 R22 服务恢复: 代理目标从 env 读 (dev 模式 8766 / 生产 8000)
// HOTSPOT_BACKEND_PORT 在 dev_environment.sh start-backend 时 export,
// 默认 8000 兼容生产 + 用户直接 run.py 的场景
const backendPort = process.env.HOTSPOT_BACKEND_PORT || process.env.DEV_PORT_BACKEND || '8000'
const backendTarget = process.env.HOTSPOT_BACKEND_URL || `http://127.0.0.1:${backendPort}`

export default defineConfig({
  plugins: [react()],
  server: {
    // P0-B (FIRST_PRINCIPLES §0.1): 只绑回环 — 0.0.0.0 会把 /api 反代暴露给
    // 整个局域网, 绕过后端 run.py 的回环 guard (经 8898 进来的请求源是 127.0.0.1)
    host: '127.0.0.1',
    port: 8898,
    // Phase 50: 禁止端口漂移 — 8898 被占用直接报错, 不自动切到 5173/5174
    strictPort: true,
    proxy: {
      '/api': {
        target: backendTarget,
        changeOrigin: true,
        // B-4: 代理层注入 token (含 SSE /api/events — EventSource 无法自定义头)
        configure: (proxy) => {
          const token = devApiToken()
          if (!token) return
          proxy.on('proxyReq', (proxyReq) => {
            proxyReq.setHeader('x-hotspot-token', token)
          })
        },
      }
    }
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    // e2e/*.spec.ts 与 design-demo/tests/demo.spec.ts 是 Playwright 用例 (有自己的
    // runner), vitest 收集会在 import 阶段报 "test.describe() called here" 假失败;
    // design-demo 的纯 Node 守卫测试走独立 vitest.design-demo.config.ts。
    exclude: [...configDefaults.exclude, 'e2e/**', 'design-demo/**'],
    // FRONTEND_REWRITE_V1_PLAN §7.2: B0 建基线, B1 起回填 thresholds。
    // 2026-12-24 (DEV-0594) 迁移基线: vitest 2 → 4 换代时 @vitest/coverage-v8 改为
    // AST remap 口径 (与 istanbul 一致), 旧 v8 的 lines 统计的是转换后生成行、branches
    // 少计, 两套数字不可比 (详见 docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md §3.5)。
    // 新基线 = 换代后在当前源码上的 v8 实测值 (提交态多轮实测区间:
    // lines 69.09–69.14 / statements 66.47–66.60 / functions 61.85–62.23 / branches 60.58–60.68)。
    // 阈值 = 实测下界 − 约 0.15–0.2pp。同机多轮实测到 functions 汇总差 6 个点 (0.17pp),
    // 说明 coverage 汇总非完全确定性; 不留余量会让门禁偶发假红。
    // 任一批次不得把全局覆盖率压到基线以下(只升不降)。
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json-summary'],
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/**/*.test.{ts,tsx}',
        'src/test/**',
        'src/**/*.d.ts',
      ],
      thresholds: {
        lines: 68.9,
        statements: 66.3,
        functions: 61.7,
        branches: 60.4,
      },
    },
  },
  // v0.5 M1-Task3: manualChunks 拆 vendor
  // 验收: 主 chunk <300KB (基线 1.14MB)
  // - vendor-react: react + react-dom + react-router-dom (~54KB gzip)
  // - vendor-echarts: echarts tree-shaken 子集 (~214KB gzip, v0.8.9 M-4 后)
  // - vendor-misc: 其他第三方
  //
  // v0.8.9 M-4: echarts 改 tree-shaking 入口 (components/shared/EChart.tsx),
  // 实际 import 变为 'echarts/core' + 'echarts/charts' + 'echarts/components'
  // + 'echarts/features' + 'echarts/renderers', 不再是整包 'echarts'。
  // manualChunks 按模块 id 前缀匹配, 故 pin 必须跟着改, 否则 echarts 会被
  // 拆散进多个 async chunk (按需加载的图表页反而多发请求)。
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-react': ['react', 'react-dom', 'react-router-dom'],
          'vendor-echarts': [
            'echarts/core',
            'echarts/charts',
            'echarts/components',
            'echarts/features',
            'echarts/renderers',
          ],
        },
      },
    },
  },
})
