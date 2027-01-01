import { defineConfig, devices } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { dirname, join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { mkdtempSync } from 'node:fs';
import { randomBytes } from 'node:crypto';

// ESM 中 __dirname 不存在 (package.json "type": "module")
const __dirname = dirname(fileURLToPath(import.meta.url));

const repoRoot = resolve(__dirname, '..');
// T5 (FULLSITE_AUDIT §6.2 / D-1): CI 密闭化 — e2e 不依赖本机 8000。
// 自起临时后端 (非 8000 端口 + 临时 DB + 禁调度器), vite 代理经
// HOTSPOT_BACKEND_URL 指向它; 本地仍复用开发者手动 run.py 的后端。
//
// DEV-0622: 隔离模式 (CI=1 或 HOTSPOT_E2E_ISOLATED=1) 的端口/临时目录/token
// 均可经 env 覆盖, 本地也能在不打扰 8000/8898 活服务的前提下跑全量 e2e:
//   HOTSPOT_E2E_ISOLATED=1 HOTSPOT_E2E_FRONTEND_PORT=8899 HOTSPOT_E2E_BACKEND_PORT=8123 \
//   PATH="$PWD/../.venv/bin:$PATH" npx playwright test
// DEV-0624: 隔离模式前端默认端口改为 8899 (原 8898 与本机常用活 dev server 冲突),
// 保留 HOTSPOT_E2E_FRONTEND_PORT 覆盖; 隔离 webServer 一律 reuseExistingServer:false
// + vite --strictPort, 端口被占会立即失败而非误连活服务。
const isolated = Boolean(process.env.CI) || process.env.HOTSPOT_E2E_ISOLATED === '1';
const ciBackendPort = process.env.HOTSPOT_E2E_BACKEND_PORT || '8123';
const ciBackendUrl = `http://127.0.0.1:${ciBackendPort}`;
const frontendPort = process.env.HOTSPOT_E2E_FRONTEND_PORT || '8899';
const frontendUrl = `http://127.0.0.1:${frontendPort}`;

// 隔离模式: DB / warm / cold / data 目录全部落临时目录, 绝不读写仓库 backend/data
// 或默认 backend/hotspot*.db。token 每次运行随机生成 (可用 HOTSPOT_E2E_API_TOKEN
// 固定), 由后端、vite 代理与 page-semantics 测试共用, 不读取真实 api_token 文件。
const ciTmpDir = isolated
  ? process.env.HOTSPOT_E2E_TMP_DIR || mkdtempSync(join(tmpdir(), 'hotspot-e2e-ci-'))
  : '';
const ciDataDir = process.env.HOTSPOT_E2E_DATA_DIR || join(ciTmpDir, 'data');
const ciDbPath = process.env.HOTSPOT_E2E_DB_PATH || join(ciTmpDir, 'hotspot-e2e-ci.db');
const ciApiToken = process.env.HOTSPOT_E2E_API_TOKEN || randomBytes(24).toString('hex');
if (isolated) {
  process.env.HOTSPOT_API_TOKEN = ciApiToken;
  process.env.HOTSPOT_E2E_API_TOKEN = ciApiToken;
}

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
    baseURL: isolated ? frontendUrl : 'http://localhost:8898',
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
  webServer: isolated
    ? [
        {
          command: `python -m uvicorn backend.main:app --host 127.0.0.1 --port ${ciBackendPort}`,
          cwd: repoRoot,
          env: {
            HOTSPOT_DISABLE_SCHEDULER: '1',
            HOTSPOT_CATCHUP_ON_STARTUP: '0',
            HOTSPOT_DB_PATH: ciDbPath,
            HOTSPOT_WARM_DB_PATH: join(ciTmpDir, 'hotspot-warm.db'),
            HOTSPOT_COLD_DB_PATH: join(ciTmpDir, 'hotspot-cold.db'),
            HOTSPOT_DATA_DIR: ciDataDir,
            HOTSPOT_API_TOKEN: ciApiToken,
          },
          url: `${ciBackendUrl}/api/health`,
          timeout: 120_000,
          reuseExistingServer: false,
        },
        {
          command: `node_modules/.bin/vite --port ${frontendPort} --strictPort --host 127.0.0.1`,
          url: frontendUrl,
          timeout: 120_000,
          cwd: __dirname,
          reuseExistingServer: false,
          env: {
            HOTSPOT_BACKEND_URL: ciBackendUrl,
            HOTSPOT_BACKEND_PORT: ciBackendPort,
            HOTSPOT_API_TOKEN: ciApiToken,
          },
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
