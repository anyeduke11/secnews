import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import autoprefixer from 'autoprefixer'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

/**
 * 「SecNews工作台」独立设计演示配置。
 * 不 import 生产 vite.config.ts，不读取 backend token，不配置 /api 代理，
 * 与正在 8898/8000 运行的生产前后端完全隔离。
 */
const here = dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  root: resolve(here, 'design-demo'),
  // 独立依赖预构建缓存目录: 默认 cacheDir 会落到 frontend/node_modules/.vite, 与生产
  // dev server 共用, 两者并发时互相覆盖 (实测触发 React 双副本 "Invalid hook call");
  // §5.4 要求演示与生产完全隔离, 故缓存也隔离在 design-demo 下。
  cacheDir: resolve(here, 'design-demo/node_modules/.vite'),
  appType: 'spa',
  plugins: [react()],
  css: {
    postcss: {
      plugins: [autoprefixer()],
    },
  },
  server: {
    host: '127.0.0.1',
    port: 8906,
    strictPort: true,
    open: false,
  },
  preview: {
    host: '127.0.0.1',
    port: 8907,
    strictPort: true,
  },
  build: {
    outDir: resolve(here, 'dist-design-demo'),
    emptyOutDir: true,
    sourcemap: false,
    chunkSizeWarningLimit: 650,
  },
})
