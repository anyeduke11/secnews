import { defineConfig, devices } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';

// ESM 中 __dirname 不存在 (package.json "type": "module")
const __dirname = dirname(fileURLToPath(import.meta.url));

const repoRoot = resolve(__dirname, '..');
// T5 (FULLSITE_AUDIT §6.2 / D-1): CI 密闭化 — e2e 不依赖本机 8000。
// 自起临时后端 (非 8000 端口 + 临时 DB + 禁调度器), vite 代理经
// HOTSPOT_BACKEND_URL 指向它; 本地仍复用开发者手动 run.py 的后端。
const ciBackendPort = process.env.HOTSPOT_E2E_BACKEND_PORT || '8123';
const ciBackendUrl = `http://127.0.0.1:${ciBackendPort}`;

/**
 * Playwright E2E 配置 (hotspot 单人本地工作站)
 * - 仅测 chromium (单人项目, 无需跨浏览器)
 * - baseURL: 前端 dev server http://localhost:8898
 * - webServer: 自动启动 `npm run dev`
 * - 后端 (FastAPI 8000) 需预先运行 (单人 SQLite, 不自动启动避免锁)
 *
 * 超时设置 30s (dev server 首次启动慢, lazy-loaded 路由首帧需时间)
 */
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false, // 单人本地 SQLite, 串行避免前端 cache 竞态
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1, // 单 worker (与 dev server 共享 Vite 缓存)
  reporter: process.env.CI ? [['github'], ['list']] : 'list',
  timeout: 30_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: 'http://localhost:8898',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
    // 捕获 console error (测试用例可监听 page.on('console'))
    console: true,
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: process.env.CI
    ? [
        {
          command: `python -m uvicorn backend.main:app --host 127.0.0.1 --port ${ciBackendPort}`,
          cwd: repoRoot,
          env: {
            HOTSPOT_DISABLE_SCHEDULER: '1',
            HOTSPOT_DB_PATH: join(tmpdir(), 'hotspot-e2e-ci.db'),
          },
          url: `${ciBackendUrl}/api/health`,
          timeout: 120_000,
          reuseExistingServer: false,
        },
        {
          command: 'npm run dev',
          url: 'http://localhost:8898',
          timeout: 120_000,
          cwd: __dirname,
          reuseExistingServer: false,
          env: { HOTSPOT_BACKEND_URL: ciBackendUrl },
        },
      ]
    : {
        command: 'npm run dev',
        url: 'http://localhost:8898',
        timeout: 60_000,
        reuseExistingServer: true, // 复用已在 8898 运行的 dev server (本机 dev 环境)
        cwd: __dirname, // frontend/
      },
});
