/**
 * Hotspot Desktop — Electron 主进程 (v0.9.0 V5)
 *
 * 职责:
 *  1. 首启引导: 无 desktop-config.json 时先开 setup 窗口采集
 *     AGENT_ENGINE_TOKEN / proxy 配置 (可跳过, 离线首启不崩)。
 *  2. 内嵌后端: spawn PyInstaller 冻结的 `hotspot-backend` (onedir),
 *     env 指向 userData 下的 SQLite / wiki, 健康检查通过后开主窗。
 *  3. 静态层: Electron 内置 http server 提供 `frontend/dist` 并反代
 *     `/api` `/mcp` 到内嵌后端 — 同源, 无需 CORS; 后端保持独立进程。
 *  4. 退出: 先 SIGTERM 后端, 超时再 SIGKILL; 日志落 userData/backend.log。
 *
 * 开发运行: `cd desktop && npm start`  (需先 `bash ../scripts/build_v5_backend.sh`)
 * 打包:     `bash scripts/build_v5_dmg.sh`
 */
'use strict';

const { app, BrowserWindow, Menu, dialog, ipcMain, shell } = require('electron');
const { spawn } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const path = require('path');

const APP_PORT = Number(process.env.HOTSPOT_DESKTOP_BACKEND_PORT || 8791);
const WEB_PORT = Number(process.env.HOTSPOT_DESKTOP_WEB_PORT || 8790);

let mainWindow = null;
let setupWindow = null;
let backendProc = null;
let backendLog = null;
let staticServer = null;
let quitting = false;

// ---------------------------------------------------------------------------
// 路径与配置
// ---------------------------------------------------------------------------

function dataDir() {
  // 冒烟/运维可覆盖 (默认 ~/Library/Application Support/Hotspot)
  return process.env.HOTSPOT_DESKTOP_DATA_DIR || app.getPath('userData');
}

function configPath() {
  return process.env.HOTSPOT_DESKTOP_CONFIG || path.join(dataDir(), 'desktop-config.json');
}

function log(msg) {
  try {
    fs.mkdirSync(dataDir(), { recursive: true });
    fs.appendFileSync(path.join(dataDir(), 'desktop.log'), `[${new Date().toISOString()}] ${msg}\n`);
  } catch {
    /* 日志失败不阻断启动 */
  }
}

process.on('uncaughtException', err => log(`uncaught: ${err?.stack || err}`));
process.on('unhandledRejection', err => log(`unhandled: ${err?.stack || err}`));

function logPath() {
  return path.join(dataDir(), 'backend.log');
}

function loadConfig() {
  try {
    const raw = JSON.parse(fs.readFileSync(configPath(), 'utf8'));
    return {
      agentEngineToken: typeof raw.agentEngineToken === 'string' ? raw.agentEngineToken : '',
      proxyMode: typeof raw.proxyMode === 'string' ? raw.proxyMode : 'off',
      httpProxy: typeof raw.httpProxy === 'string' ? raw.httpProxy : '',
      httpsProxy: typeof raw.httpsProxy === 'string' ? raw.httpsProxy : '',
    };
  } catch {
    return null; // 文件不存在或损坏 → 视为首启
  }
}

function saveConfig(cfg) {
  fs.mkdirSync(dataDir(), { recursive: true });
  const payload = {
    agentEngineToken: String(cfg.agentEngineToken || ''),
    proxyMode: String(cfg.proxyMode || 'off'),
    httpProxy: String(cfg.httpProxy || ''),
    httpsProxy: String(cfg.httpsProxy || ''),
  };
  fs.writeFileSync(configPath(), JSON.stringify(payload, null, 2), { mode: 0o600 });
  return payload;
}

function webDir() {
  const dev = path.join(__dirname, '..', 'frontend', 'dist');
  if (fs.existsSync(path.join(dev, 'index.html'))) return dev;
  return path.join(process.resourcesPath, 'web');
}

function backendExe() {
  // PyInstaller onedir: <dist>/hotspot-backend/hotspot-backend (+ _internal/)
  // 先探测开发产物, 再回落到打包资源 (electron . 在部分启动方式下也会报 isPackaged=true)
  const dev = path.join(__dirname, 'backend-dist', 'hotspot-backend', 'hotspot-backend');
  if (fs.existsSync(dev)) return dev;
  return path.join(process.resourcesPath, 'backend', 'hotspot-backend', 'hotspot-backend');
}

// ---------------------------------------------------------------------------
// 内嵌后端
// ---------------------------------------------------------------------------

function ensureWikiDirs() {
  const wiki = path.join(dataDir(), 'llm-wiki-2.0');
  for (const sub of ['items', 'concepts', 'digest', 'sources', 'schema']) {
    fs.mkdirSync(path.join(wiki, sub), { recursive: true });
  }
  return wiki;
}

// v0.9.0 B-4 (DEV-0518): 后端 token 默认启用 — 桌面壳预解析 token:
// env 显式设定 (含 "" = 关闭态) 原样继承; 否则读/建 dataDir()/data/api_token
// (与内嵌后端 HOTSPOT_DATA_DIR 同源, 启动先后无关)。渲染进程 fetch 与
// EventSource (无法自定义头) 统一由反代层附带 X-Hotspot-Token。
let apiTokenCache = null;
function apiToken() {
  if (apiTokenCache !== null) return apiTokenCache;
  if (process.env.HOTSPOT_API_TOKEN !== undefined) {
    apiTokenCache = process.env.HOTSPOT_API_TOKEN.trim();
    return apiTokenCache;
  }
  const file = path.join(dataDir(), 'data', 'api_token');
  let token = '';
  try {
    if (fs.existsSync(file)) token = fs.readFileSync(file, 'utf8').trim();
    if (!token) {
      token = crypto.randomBytes(32).toString('base64url');
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, `${token}\n`, { mode: 0o600 });
    }
  } catch {
    token = token || crypto.randomBytes(32).toString('base64url');
  }
  apiTokenCache = token;
  return apiTokenCache;
}

function startBackend(cfg) {
  const exe = backendExe();
  log(`startBackend exe=${exe} exists=${fs.existsSync(exe)}`);
  if (!fs.existsSync(exe)) {
    dialog.showErrorBox(
      '后端产物缺失',
      `未找到内嵌后端: ${exe}\n开发环境请先运行: bash scripts/build_v5_backend.sh`,
    );
    return false;
  }
  const wiki = ensureWikiDirs();
  fs.mkdirSync(path.join(dataDir(), 'data'), { recursive: true });

  const env = { ...process.env };
  env.HOTSPOT_HOST = '127.0.0.1';
  env.HOTSPOT_PORT = String(APP_PORT);
  env.HOTSPOT_DB_PATH = path.join(dataDir(), 'hotspot.db');
  env.HOTSPOT_WARM_DB_PATH = path.join(dataDir(), 'hotspot-warm.db');
  env.HOTSPOT_COLD_DB_PATH = path.join(dataDir(), 'hotspot-cold.db');
  env.HOTSPOT_DATA_DIR = path.join(dataDir(), 'data');
  env.HOTSPOT_WIKI_ROOT = wiki;
  env.HOTSPOT_LLM_WIKI_V2_PATH = wiki;
  env.HOTSPOT_DESKTOP = '1';
  // B-4: 注入预解析 token ("" = 显式关闭态, 后端同样直通)
  env.HOTSPOT_API_TOKEN = apiToken();
  // 代理: env 优先级高于 backend/proxy_config.json
  env.HOTSPOT_PROXY_MODE = cfg.proxyMode || 'off';
  if (cfg.httpProxy) env.HOTSPOT_HTTP_PROXY = cfg.httpProxy;
  if (cfg.httpsProxy) env.HOTSPOT_HTTPS_PROXY = cfg.httpsProxy;
  // 引擎 token: 缺失仍 fail-closed (拒绝 spawn), /settings 运行态卡会红字
  if (cfg.agentEngineToken) env.AGENT_ENGINE_TOKEN = cfg.agentEngineToken;

  backendLog = fs.createWriteStream(logPath(), { flags: 'a' });
  backendLog.write(`\n=== ${new Date().toISOString()} spawn ${exe} :${APP_PORT} ===\n`);

  backendProc = spawn(exe, [], { env, cwd: dataDir(), stdio: ['ignore', 'pipe', 'pipe'] });
  log(`spawned pid=${backendProc.pid} port=${APP_PORT}`);
  backendProc.stdout.pipe(backendLog, { end: false });
  backendProc.stderr.pipe(backendLog, { end: false });
  backendProc.on('exit', code => {
    backendLog?.write(`=== backend exited code=${code} ===\n`);
    if (!quitting && code !== 0) {
      dialog.showErrorBox(
        '内嵌后端异常退出',
        `退出码 ${code}。日志: ${logPath()}\n\n${tailLog(20)}`,
      );
    }
    backendProc = null;
  });
  return true;
}

function tailLog(lines) {
  try {
    return fs.readFileSync(logPath(), 'utf8').split('\n').slice(-lines).join('\n');
  } catch {
    return '(无日志)';
  }
}

function stopBackend() {
  if (!backendProc) return;
  const proc = backendProc;
  backendProc = null;
  try {
    proc.kill('SIGTERM');
  } catch {
    /* already gone */
  }
  setTimeout(() => {
    try {
      proc.kill('SIGKILL');
    } catch {
      /* already gone */
    }
  }, 5000).unref();
}

function waitForHealth(timeoutMs = 120000) {
  const started = Date.now();
  return new Promise(resolve => {
    const tick = () => {
      const req = http.get(
        { host: '127.0.0.1', port: APP_PORT, path: '/api/health', timeout: 1000 },
        res => {
          res.resume();
          resolve(true);
        },
      );
      req.on('error', () => {
        if (Date.now() - started > timeoutMs) resolve(false);
        else setTimeout(tick, 500);
      });
      req.on('timeout', () => req.destroy());
    };
    tick();
  });
}

// ---------------------------------------------------------------------------
// 静态层 + /api 反代 (同源)
// ---------------------------------------------------------------------------

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.map': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

// v0.9.0 B-4: 静态层与 SPA 安全响应头 (审计: Electron 主窗无 CSP / 无安全头)。
// 同源策略由静态层自身保证; CSP 允许 index.html 的内联主题脚本与 Google Fonts,
// 连接仅本机 (含 SSE ws); frame-ancestors 'none' 防嵌入。
const SECURITY_HEADERS = {
  'x-content-type-options': 'nosniff',
  'x-frame-options': 'DENY',
  'referrer-policy': 'no-referrer',
};
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' data: https://fonts.gstatic.com",
  "img-src 'self' data: blob:",
  "connect-src 'self' ws: wss:",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ');

function startStaticServer() {
  const root = webDir();
  if (!fs.existsSync(path.join(root, 'index.html'))) {
    dialog.showErrorBox('前端产物缺失', `未找到 ${root}/index.html\n请先构建 frontend (npm run build)。`);
    return false;
  }
  staticServer = http.createServer((req, res) => {
    const url = req.url || '/';
    if (url.startsWith('/api') || url.startsWith('/mcp')) {
      // 反代到内嵌后端 (含 SSE: 直接 pipe, 不缓冲)
      const headers = { ...req.headers, host: `127.0.0.1:${APP_PORT}` };
      // B-4: 反代统一附带 token 头 (含 /mcp 与非 /api 入口; 关闭态不注入)
      const hotspotToken = apiToken();
      if (hotspotToken) headers['x-hotspot-token'] = hotspotToken;
      const proxyReq = http.request(
        { host: '127.0.0.1', port: APP_PORT, path: url, method: req.method, headers },
        proxyRes => {
          res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
          proxyRes.pipe(res);
        },
      );
      proxyReq.on('error', () => {
        res.writeHead(502, { 'content-type': 'application/json' });
        res.end('{"detail":{"message":"backend unreachable"}}');
      });
      req.pipe(proxyReq);
      return;
    }
    const clean = decodeURIComponent(url.split('?')[0]);
    let filePath = path.normalize(path.join(root, clean));
    if (!filePath.startsWith(path.normalize(root))) {
      res.writeHead(403);
      res.end('forbidden');
      return;
    }
    if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
      filePath = path.join(root, 'index.html'); // SPA fallback (/work /settings ...)
    }
    fs.readFile(filePath, (err, data) => {
      if (err) {
        res.writeHead(404);
        res.end('not found');
        return;
      }
      res.writeHead(200, {
        'content-type': MIME[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
        'cache-control': filePath.endsWith('index.html') ? 'no-store' : 'public, max-age=3600',
        ...SECURITY_HEADERS,
        'content-security-policy': CONTENT_SECURITY_POLICY,
      });
      res.end(data);
    });
  });
  staticServer.on('error', err => {
    dialog.showErrorBox('静态层启动失败', `端口 ${WEB_PORT}: ${err.message}`);
  });
  staticServer.listen(WEB_PORT, '127.0.0.1');
  return true;
}

// ---------------------------------------------------------------------------
// 窗口
// ---------------------------------------------------------------------------

function mainOrigin() {
  return `http://127.0.0.1:${WEB_PORT}`;
}

// v0.9.0 B-4: 仅放行本应用窗口发来的 IPC (主窗 = 本机静态层, 配置窗 = 本地 file)。
// 审计: IPC handler 原未校验 sender, 任意被加载页面可调 save-config 覆写凭据。
function isTrustedSender(event) {
  const frame = event && event.senderFrame;
  if (!frame || !frame.url) return false;
  try {
    const u = new URL(frame.url);
    if (u.protocol === 'file:') return true; // setup.html (打包内本地资源)
    return u.protocol === 'http:' && u.hostname === '127.0.0.1' && Number(u.port) === WEB_PORT;
  } catch {
    return false;
  }
}

function openMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 700,
    title: 'Hotspot · SecNews 安全情报工作台',
    backgroundColor: '#0f1115',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  // v0.9.0 B-4: 禁新窗口/外跳 — https 外链交给系统浏览器, 其余一律拒绝;
  // 页内导航限制在同源, 防被注入内容把窗口导航到外部。
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//i.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (!url.startsWith(`${mainOrigin()}/`) && url !== mainOrigin()) event.preventDefault();
  });
  mainWindow.loadURL(`${mainOrigin()}/`);
  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

function openSetupWindow(firstRun) {
  if (setupWindow) {
    setupWindow.focus();
    return;
  }
  setupWindow = new BrowserWindow({
    width: 640,
    height: 620,
    resizable: false,
    modal: Boolean(mainWindow),
    title: firstRun ? 'Hotspot 首启配置' : 'Hotspot 配置',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      preload: path.join(__dirname, 'preload.js'),
    },
  });
  setupWindow.loadFile(path.join(__dirname, 'setup.html'));
  setupWindow.on('closed', () => {
    setupWindow = null;
  });
}

async function boot() {
  const cfg = loadConfig();
  log(`boot cfg=${cfg ? 'present' : 'null'}`);
  if (cfg === null) {
    openSetupWindow(true); // 首启: 先引导, 保存或跳过后再启动
    return;
  }
  if (!startBackend(cfg)) return;
  const ok = await waitForHealth();
  if (!ok) {
    dialog.showErrorBox(
      '内嵌后端启动超时',
      `120s 内 /api/health 未就绪。日志: ${logPath()}\n\n${tailLog(30)}`,
    );
  }
  if (!staticServer && !startStaticServer()) return;
  openMainWindow();
}

// ---------------------------------------------------------------------------
// IPC
// ---------------------------------------------------------------------------

ipcMain.handle('desktop:load-config', evt => {
  if (!isTrustedSender(evt)) return null;
  return loadConfig() || {
    agentEngineToken: '', proxyMode: 'off', httpProxy: '', httpsProxy: '',
  };
});

ipcMain.handle('desktop:save-config', async (evt, cfg) => {
  if (!isTrustedSender(evt)) return { ok: false };
  const saved = saveConfig(cfg || {});
  if (setupWindow) setupWindow.close();
  if (mainWindow) {
    // 已在运行: 重启后端使 env 生效
    stopBackend();
    startBackend(saved);
    if (!(await waitForHealth())) {
      dialog.showErrorBox('重启后端失败', `日志: ${logPath()}\n\n${tailLog(20)}`);
      return { ok: false };
    }
    mainWindow.reload();
    return { ok: true };
  }
  await boot();
  return { ok: true };
});

ipcMain.handle('desktop:skip-setup', async evt => {
  if (!isTrustedSender(evt)) return { ok: false };
  saveConfig({ agentEngineToken: '', proxyMode: 'off', httpProxy: '', httpsProxy: '' });
  if (setupWindow) setupWindow.close();
  await boot();
  return { ok: true };
});

// ---------------------------------------------------------------------------
// 应用生命周期
// ---------------------------------------------------------------------------

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(() => {
    log(`app ready packaged=${app.isPackaged} dataDir=${dataDir()}`);
    Menu.setApplicationMenu(
      Menu.buildFromTemplate([
        {
          label: 'Hotspot',
          submenu: [
            { label: '首启配置…', accelerator: 'CmdOrCtrl+,', click: () => openSetupWindow(false) },
            { label: '打开数据目录', click: () => shell.openPath(dataDir()) },
            { label: '打开后端日志', click: () => shell.openPath(logPath()) },
            { type: 'separator' },
            { role: 'quit', label: '退出' },
          ],
        },
        { role: 'editMenu', label: '编辑' },
        { role: 'viewMenu', label: '视图' },
      ]),
    );
    boot();
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });

  app.on('before-quit', () => {
    quitting = true;
    stopBackend();
    staticServer?.close();
  });
}
