import { defineConfig, devices } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const here = fileURLToPath(new URL('.', import.meta.url)).replace(/\/$/, '')

/**
 * SecNews工作台演示专用 Playwright 配置。
 * 不启动后端、不复用 8898 生产服务、不写 backend/data。
 */
export default defineConfig({
  testDir: './design-demo/tests',
  testMatch: 'demo.spec.ts',
  fullyParallel: true,
  workers: 4,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 12_000 },
  reporter: [
    ['list'],
    ['json', { outputFile: 'test-results/design-demo-report.json' }],
  ],
  outputDir: 'test-results/design-demo-artifacts',
  use: {
    baseURL: 'http://127.0.0.1:8906',
    actionTimeout: 12_000,
    navigationTimeout: 30_000,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'chrome', use: { ...devices['Desktop Chrome'], channel: 'chrome' } },
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit', use: { ...devices['Desktop Safari'] } },
  ],
  webServer: {
    command: 'npm run design:demo -- --port 8906 --strictPort',
    url: 'http://127.0.0.1:8906',
    cwd: here,
    timeout: 60_000,
    reuseExistingServer: !process.env.CI,
  },
})
