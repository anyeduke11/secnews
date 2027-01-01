#!/usr/bin/env node
/**
 * 工作台浏览器矩阵 + 视觉回归脚本 (可复跑, 全隔离)。
 *
 * 一键完成:
 *  1. 在临时目录起隔离后端 (临时 DB / data / 禁调度器, 非生产端口), 种子两条 advice;
 *  2. 起隔离 vite dev (代理到隔离后端) 与隔离 design-demo dev (非 8906 生产演示端口);
 *  3. 在 Chromium / Firefox / WebKit × 桌面 1440×1000 与移动 390×844 视口实测:
 *     - 隔离故障后端 (临时目录 wrapper 注入 test-only 抛错路由, 不改生产路由) 捕获真实 500 形状,
 *       注入 /action 与 /work 管道错误态 (真实 register_exception_handlers 扁平信封);
 *     - /action 建议队列 列表失败独占错误态 → 重试 → 恢复并高亮 ?advice_id=;
 *     - 运行期 query 变化 (?advice_id= 切换) 定位/高亮同步更新;
 *     - /work 管道失败可见错误 + 重试 + 无假零计数; 首载只请求一次管道;
 *     - /work hotspots 加载占位 / 失败重试; context 能力格按项失败与最小粒度重试;
 *     - SLA / brief 加载占位且不画假 0; ?tab=action 深链与 URL 同步; 「去行动」→ /action?advice_id=;
 *     - 移动视口 /work 与 /work?tab=action 无横向溢出 (以 documentElement.clientWidth 为
 *       可滚动视口基准的双边断言, 正确解释 WebKit 的 -5px 布局视口差异);
 *     - 移动视口 /work 管道真实 500 错误 + 重试 (与桌面 3 引擎覆盖对齐);
 *     - design-demo 关键视觉 (品牌 / 诚实状态 / 4 一级菜单 / 无 /api 请求 / 无横向溢出)。
 *  4. 截图落盘 (默认 /tmp/hotspot-browser-matrix-shots-<时间戳>) 并写 matrix-report.json。
 *
 * 用法:
 *   cd frontend && node scripts/workbench-browser-matrix.mjs
 * 可覆盖 env: HOTSPOT_MATRIX_BACKEND_PORT(8127) / HOTSPOT_MATRIX_FRONTEND_PORT(8897) /
 *   HOTSPOT_MATRIX_DESIGN_PORT(8908) / HOTSPOT_MATRIX_SHOTS_DIR / HOTSPOT_MATRIX_PYTHON。
 * 边界: 只读活库隔离在临时目录; 不触碰 8000/8898/8906; 结束统一回收子进程。
 */
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, openSync, closeSync, readFileSync, writeFileSync } from 'node:fs';
import net from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, firefox, webkit } from 'playwright';

const here = dirname(fileURLToPath(import.meta.url));
const frontendDir = resolve(here, '..');
const repoRoot = resolve(frontendDir, '..');

const BACKEND_PORT = Number(process.env.HOTSPOT_MATRIX_BACKEND_PORT || 8127);
const FAULT_PORT = Number(process.env.HOTSPOT_MATRIX_FAULT_PORT || (BACKEND_PORT + 1));
const FRONTEND_PORT = Number(process.env.HOTSPOT_MATRIX_FRONTEND_PORT || 8897);
const DESIGN_PORT = Number(process.env.HOTSPOT_MATRIX_DESIGN_PORT || 8908);
const BACKEND_BASE = `http://127.0.0.1:${BACKEND_PORT}`;
const FAULT_BASE = `http://127.0.0.1:${FAULT_PORT}`;
const FRONTEND_BASE = `http://127.0.0.1:${FRONTEND_PORT}`;
const DESIGN_BASE = `http://127.0.0.1:${DESIGN_PORT}`;

const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\..*/, '');
const workDir = mkdtempSync(join(tmpdir(), 'hotspot-workbench-matrix-'));
const shotsDir = process.env.HOTSPOT_MATRIX_SHOTS_DIR || join(tmpdir(), `hotspot-browser-matrix-shots-${stamp}`);
mkdirSync(shotsDir, { recursive: true });

const python = process.env.HOTSPOT_MATRIX_PYTHON
  || (existsSync(join(repoRoot, '.venv', 'bin', 'python3')) ? join(repoRoot, '.venv', 'bin', 'python3') : 'python3');
const viteBin = join(frontendDir, 'node_modules', '.bin', 'vite');

const results = [];
const metrics = [];
const screenshots = [];
const versions = {};

function check(engine, viewport, name, cond, detail = '') {
  const ok = !!cond;
  results.push({ engine, viewport, name, ok, detail: ok ? '' : String(detail) });
  const tag = `[${engine}/${viewport}]`;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${tag} ${name}${!ok && detail ? ` — ${detail}` : ''}`);
  return ok;
}

function note(engine, viewport, name, value) {
  metrics.push({ engine, viewport, name, value });
  console.log(`INFO [${engine}/${viewport}] ${name}: ${value}`);
}

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function assertPortFree(port) {
  await new Promise((resolveP, rejectP) => {
    const srv = net.createServer();
    srv.once('error', (err) => rejectP(new Error(`端口 ${port} 不可用 (${err.code}); 请先释放或改 env 端口`)));
    srv.once('listening', () => srv.close(() => resolveP()));
    srv.listen(port, '127.0.0.1');
  });
}

function spawnLogged(cmd, args, { cwd, env, logFile }) {
  const fd = openSync(logFile, 'a');
  const child = spawn(cmd, args, { cwd, env, stdio: ['ignore', fd, fd] });
  child.__logFd = fd;
  return child;
}

async function stopChild(child) {
  if (!child) return;
  if (child.exitCode === null) {
    await new Promise((resolveP) => {
      const timer = setTimeout(() => {
        try { child.kill('SIGKILL'); } catch { /* noop */ }
        resolveP();
      }, 5000);
      child.once('exit', () => { clearTimeout(timer); resolveP(); });
      try { child.kill('SIGTERM'); } catch { clearTimeout(timer); resolveP(); }
    });
  }
  try { closeSync(child.__logFd); } catch { /* noop */ }
}

async function waitHttp(url, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let lastErr = '';
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url);
      if (res.status < 500) return;
      lastErr = `HTTP ${res.status}`;
    } catch (e) {
      lastErr = e instanceof Error ? e.message : String(e);
    }
    await sleep(300);
  }
  throw new Error(`${label} 在 ${timeoutMs}ms 内未就绪 (${url}): ${lastErr}`);
}

async function waitToken(tokenFile, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const token = readFileSync(tokenFile, 'utf8').trim();
      if (token) return token;
    } catch { /* not ready */ }
    await sleep(200);
  }
  throw new Error(`隔离后端未生成 api_token: ${tokenFile}`);
}

function attachCollectors(page) {
  const pageErrors = [];
  page.on('pageerror', (e) => pageErrors.push(String(e)));
  return pageErrors;
}

async function shot(page, name, { fullPage = false } = {}) {
  const file = join(shotsDir, `${name}.png`);
  await page.screenshot({ path: file, fullPage, timeout: 20000 });
  screenshots.push(file);
  return file;
}

/** 生产 index.html 引 Google Fonts; 隔离环境/无外网时 Firefox 截图会一直等字体。 */
async function stubExternalFonts(context) {
  await context.route('https://fonts.googleapis.com/**', (route) => route.fulfill({
    status: 200, contentType: 'text/css', body: '/* matrix: offline font stub */',
  }));
  await context.route('https://fonts.gstatic.com/**', (route) => route.abort());
}

const onboardingBypass = () => {
  try {
    localStorage.setItem('hotspot:onboarding.v1', JSON.stringify({ outcome: 'done', atStep: 'triage', at: 'test' }));
  } catch { /* noop */ }
};

const parseJsonBody = (message) => ({
  status: 503,
  contentType: 'application/json',
  body: JSON.stringify({ code: 'UNAVAILABLE', message }),
});

/** 真实 500 响应 (由隔离故障 app 实测捕获, 经 register_exception_handlers 生成)。 */
let captured500 = null;
const real500 = () => {
  if (!captured500) throw new Error('真实 500 形状尚未捕获 (fault app 未就绪)');
  return captured500;
};

/** 真实 500 信封里的 trace_id (faultShapeChecks 以固定 X-Trace-Id 请求, body.trace_id 原样透传)。 */
const TRACE_500 = '0123456789abcdef0123456789abcdef';

/**
 * 文档级横向溢出度量: 以 documentElement.clientWidth (可滚动视口/布局视口宽度) 为基准,
 * 而非 window.innerWidth。首性原理: scrollWidth 是滚动区域的宽度 (≥ clientWidth),
 * 若用 innerWidth 作基准, WebKit 布局视口为 385 而 innerWidth=390 时会得到 -5px 的
 * 「负溢出」—— 这是引擎布局视口口径差异, 不是缺陷; 用 clientWidth 基准则恒为 0。
 * 双边断言: ① 内容不宽于布局视口 (delta ≤ 1); ② 布局视口未被异常收缩 (≈390, 385–391)。
 */
async function measureOverflow(page) {
  return page.evaluate(() => {
    const de = document.documentElement;
    return { scrollWidth: de.scrollWidth, clientWidth: de.clientWidth };
  });
}

function checkOverflow(engine, vp, label, m) {
  const delta = m.scrollWidth - m.clientWidth;
  note(engine, vp, `${label} 横向溢出 (scrollWidth=${m.scrollWidth} clientWidth=${m.clientWidth})`, `${delta}px`);
  check(engine, vp, `${label} 无文档级横向溢出 (scrollWidth-clientWidth ≤ 1px)`,
    delta <= 1, `scroll=${m.scrollWidth} client=${m.clientWidth} delta=${delta}px`);
  check(engine, vp, `${label} 布局视口宽度合理 (385–391px, 未异常收缩)`,
    m.clientWidth >= 385 && m.clientWidth <= 391, `client=${m.clientWidth}px`);
}

// ────────────────────────── 隔离后端 API 回归 (回填 400 / 契约) ──────────────────────────

async function apiChecks(token) {
  const vp = 'api';
  const call = async (method, path, body) => {
    const res = await fetch(`${BACKEND_BASE}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Hotspot-Token': token },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    let json = {};
    try { json = await res.json(); } catch { /* noop */ }
    return { status: res.status, json };
  };

  let r = await call('POST', '/api/v1/workflow/briefs/backfill', { days: 2, end_date: '0001-01-01' });
  check('api', vp, 'backfill days=2 end_date=0001-01-01 → 400 INVALID_PARAM',
    r.status === 400 && r.json.code === 'INVALID_PARAM' && String(r.json.message ?? '').includes('end_date'),
    `status=${r.status} body=${JSON.stringify(r.json)}`);
  r = await call('POST', '/api/v1/workflow/briefs/backfill', { days: 3, end_date: '0001-01-01' });
  check('api', vp, 'backfill days=3 end_date=0001-01-01 → 400 INVALID_PARAM',
    r.status === 400 && r.json.code === 'INVALID_PARAM', `status=${r.status} body=${JSON.stringify(r.json)}`);
  r = await call('POST', '/api/v1/workflow/briefs/backfill', { days: 3, end_date: '0001-01-02' });
  check('api', vp, 'backfill days=3 end_date=0001-01-02 → 400 INVALID_PARAM',
    r.status === 400 && r.json.code === 'INVALID_PARAM', `status=${r.status} body=${JSON.stringify(r.json)}`);
  r = await call('GET', '/api/v1/workflow/briefs?limit=20');
  const dirtyIds = (r.json.items ?? []).map((i) => i.id);
  check('api', vp, '回填 400 后 /briefs 无脏行',
    r.status === 200 && dirtyIds.length === 0, `ids=${JSON.stringify(dirtyIds)}`);
  r = await call('POST', '/api/v1/workflow/briefs/backfill', { days: 1, end_date: '0001-01-01' });
  const singleIds = (r.json.items ?? []).map((i) => i.id);
  check('api', vp, 'backfill days=1 end_date=0001-01-01 → 200 (wb-0001-01-01)',
    r.status === 200 && singleIds.join(',') === 'wb-0001-01-01', `status=${r.status} ids=${JSON.stringify(singleIds)}`);
  r = await call('POST', '/api/v1/workflow/briefs/backfill', { days: 2, end_date: '0001-01-02' });
  const windowIds = (r.json.items ?? []).map((i) => i.id).sort().join(',');
  check('api', vp, 'backfill days=2 end_date=0001-01-02 → 200 (最小安全窗口)',
    r.status === 200 && windowIds === 'wb-0001-01-01,wb-0001-01-02', `status=${r.status} ids=${windowIds}`);
  r = await call('GET', '/api/v1/advice?status=draft&limit=100');
  const adviceIds = (r.json.items ?? []).map((i) => i.id);
  check('api', vp, 'GET /api/v1/advice?status=draft → 200 含种子 ADV-MATRIX-1/2',
    r.status === 200 && adviceIds.includes('ADV-MATRIX-1') && adviceIds.includes('ADV-MATRIX-2'),
    `status=${r.status} ids=${JSON.stringify(adviceIds)}`);
  r = await call('GET', '/api/v1/advice?status=bogus');
  check('api', vp, 'GET /api/v1/advice?status=bogus → 400 INVALID_PARAM',
    r.status === 400 && r.json.code === 'INVALID_PARAM', `status=${r.status} body=${JSON.stringify(r.json)}`);
  r = await call('GET', '/api/v1/workflow/slas?limit=8');
  check('api', vp, 'GET /api/v1/workflow/slas?limit=8 → 200',
    r.status === 200 && Array.isArray(r.json.items), `status=${r.status}`);
}

/**
 * 真实后端 500 形状验证: 临时故障 app 复用生产 backend.main:app 与
 * register_exception_handlers, 仅在临时进程路由表首位插入 test-only 抛错路由。
 */
async function faultShapeChecks(token) {
  const vp = 'api';
  const trace = '0123456789abcdef0123456789abcdef';
  const res = await fetch(`${FAULT_BASE}/api/v1/advice?status=draft&limit=100`, {
    headers: { 'X-Hotspot-Token': token, 'X-Trace-Id': trace },
  });
  const text = await res.text();
  let json = {};
  try { json = JSON.parse(text); } catch { /* noop */ }
  const keys = Object.keys(json).sort().join(',');
  check('api', vp, '真实后端 500 (register_exception_handlers): status=500 + INTERNAL 扁平信封',
    res.status === 500 && json.code === 'INTERNAL' && json.error_code === 'INTERNAL'
      && json.retryable === true && json.message === 'Internal server error',
    `status=${res.status} body=${text.slice(0, 240)}`);
  check('api', vp, '真实后端 500: 字段集 {code,error_code,message,retryable,trace_id,version} 且无 detail 嵌套',
    keys === 'code,error_code,message,retryable,trace_id,version'
      && typeof json.version === 'string' && json.version.length > 0,
    `keys=${keys}`);
  check('api', vp, '真实后端 500: body.trace_id 透传请求 X-Trace-Id',
    json.trace_id === trace, `trace_id=${json.trace_id}`);
  if (res.status === 500 && json.code === 'INTERNAL' && json.error_code === 'INTERNAL') {
    captured500 = {
      status: res.status,
      contentType: res.headers.get('content-type') || 'application/json',
      body: text,
    };
  }
  if (!captured500) throw new Error('未能从隔离故障后端捕获真实 500 响应形状');
}

// ────────────────────────── 工作台场景 (桌面) ──────────────────────────

async function scenarioActionErrorRetryHighlight(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  let failAdvice = true;
  await page.route(/\/api\/v1\/advice\?/, (route) => (
    failAdvice ? route.fulfill(real500()) : route.continue()
  ));

  await page.goto(`${FRONTEND_BASE}/action?advice_id=ADV-MATRIX-2`, { waitUntil: 'domcontentloaded' });
  const loadErr = page.locator('[data-testid="advice-load-error"]');
  await loadErr.waitFor();
  const errText = await loadErr.innerText();
  check(engine, vp, 'action 列表失败显示后端错误信息',
    errText.includes('建议队列加载失败') && errText.includes('Internal server error'), errText.replace(/\n/g, ' '));
  const traceRef = await page.locator('[data-testid="error-trace-ref"] code').innerText().catch(() => '');
  check(engine, vp, 'action 错误态显示错误参考 trace_id (真实 500 消费)',
    traceRef.trim() === TRACE_500, `trace=${traceRef}`);
  const panelText = await page.locator('[data-testid="advice-queue-panel"]').innerText();
  check(engine, vp, 'action 错误态不出现「暂无建议」假空态', !panelText.includes('暂无建议'));
  check(engine, vp, 'action 错误态不渲染建议行', (await page.locator('[data-testid="advice-row"]').count()) === 0);
  await shot(page, `${engine}-desktop-action-error`);

  failAdvice = false;
  await page.locator('[data-testid="advice-load-retry"]').click();
  await page.locator('[data-testid="advice-row"]').first().waitFor();
  await page.waitForFunction(() => document.querySelectorAll('[data-testid="advice-row"]').length === 2);
  check(engine, vp, 'action 重试成功恢复 2 条建议且错误清除',
    (await page.locator('[data-testid="advice-load-error"]').count()) === 0
    && (await page.locator('[data-testid="advice-row"]').count()) === 2);
  const focused = page.locator('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-2"][data-focused="true"]');
  const focusedCount = await focused.count();
  check(engine, vp, 'action ?advice_id= 目标行恢复后高亮', focusedCount === 1, `count=${focusedCount}`);
  check(engine, vp, 'action 非目标行不高亮',
    (await page.locator('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-1"][data-focused="true"]').count()) === 0);
  const inViewport = await page.waitForFunction(() => {
    const el = document.querySelector('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-2"][data-focused="true"]');
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.top >= 0 && r.bottom <= window.innerHeight && r.height > 0;
  }, null, { timeout: 4000 }).then(() => true).catch(() => false);
  check(engine, vp, 'action 目标行滚动进入视口', inViewport);
  await shot(page, `${engine}-desktop-action-highlight`);

  // 运行期 query 变化 (同页导航/前进后退): 高亮目标跟随切换
  await page.evaluate(() => {
    window.history.pushState({}, '', '/action?advice_id=ADV-MATRIX-1');
    window.dispatchEvent(new PopStateEvent('popstate'));
  });
  await page.locator('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-1"][data-focused="true"]').waitFor();
  check(engine, vp, 'action 运行期 ?advice_id= 变化后目标定位/高亮切换',
    (await page.locator('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-2"][data-focused="true"]').count()) === 0);
  check(engine, vp, 'action 运行期切换无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

async function scenarioPipeErrorRetry(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  let failPipe = true;
  let healthCalls = 0;
  await page.route(/\/api\/sources\/health/, (route) => {
    healthCalls += 1;
    return failPipe ? route.fulfill(real500()) : route.continue();
  });
  await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
  const pipeErr = page.locator('[data-testid="work-pipe-error"]');
  await pipeErr.waitFor();
  const errText = await pipeErr.innerText();
  check(engine, vp, '/work 管道失败显示可见错误信息',
    errText.includes('分析工作流状态加载失败') && errText.includes('Internal server error'), errText.replace(/\n/g, ' '));
  const pipeTraceRef = await page.locator('[data-testid="work-pipe-error"] [data-testid="error-trace-ref"] code').innerText().catch(() => '');
  check(engine, vp, '/work 管道错误态显示错误参考 trace_id (真实 500 消费)',
    pipeTraceRef.trim() === TRACE_500, `trace=${pipeTraceRef}`);
  const stageCountsOnErr = await page.locator('.sn-stage .sn-stage-count').allInnerTexts();
  const firstThreeHaveCount = await page.evaluate(() => [0, 1, 2].map((i) => {
    const stage = document.querySelectorAll('.sn-stage')[i];
    return !!(stage && stage.querySelector('.sn-stage-count'));
  }));
  check(engine, vp, '/work 管道失败前 3 步不渲染假零计数',
    firstThreeHaveCount.every((v) => v === false), `stages=${JSON.stringify(firstThreeHaveCount)} counts=${JSON.stringify(stageCountsOnErr)}`);
  const bodyOnErr = await page.locator('body').innerText();
  check(engine, vp, '/work 管道失败不显示 sources registered 假 runlog', !bodyOnErr.includes('sources registered'));
  await shot(page, `${engine}-desktop-work-pipe-error`, { fullPage: true });

  failPipe = false;
  await pipeErr.getByRole('button', { name: '重试加载分析工作流状态' }).click();
  await pipeErr.waitFor({ state: 'detached' });
  await page.locator('.sn-runlog').waitFor();
  const runlogText = await page.locator('.sn-runlog').innerText();
  check(engine, vp, '/work 管道重试成功恢复 runlog', runlogText.includes('sources registered'), runlogText.replace(/\n/g, ' '));
  const stage0Count = await page.locator('.sn-stage').first().locator('.sn-stage-count').count();
  check(engine, vp, '/work 管道重试成功恢复阶段计数', stage0Count === 1);
  check(engine, vp, '/work 管道重试请求数 = 2 (首载失败 + 重试)', healthCalls === 2, `calls=${healthCalls}`);
  check(engine, vp, '/work 管道错误/重试无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

async function scenarioPipeSingleFetch(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  let health = 0;
  let stats = 0;
  page.on('request', (req) => {
    if (req.url().includes('/api/sources/health')) health += 1;
    if (req.url().includes('/api/kl/pipeline/stats')) stats += 1;
  });
  await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
  await page.locator('.sn-runlog').waitFor();
  await sleep(600);
  check(engine, vp, '/work 首载管道只请求一次 (sources/health = 1)', health === 1, `calls=${health}`);
  check(engine, vp, '/work 首载管道只请求一次 (kl/pipeline/stats = 1)', stats === 1, `calls=${stats}`);
  await page.close();
}

async function scenarioHotspots(context, engine) {
  const vp = 'desktop';
  // a) 加载占位
  {
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    let release;
    const gate = new Promise((resolveP) => { release = resolveP; });
    await page.route(/\/api\/hotspots\?/, async (route) => { await gate; return route.continue(); });
    await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
    await page.locator('[data-testid="work-hotspots-loading"]').waitFor();
    const bodyText = await page.locator('body').innerText();
    check(engine, vp, '/work hotspots 加载中显示加载占位', bodyText.includes('正在加载分析输入'));
    check(engine, vp, '/work hotspots 加载中不误显「暂无资讯输入」', !bodyText.includes('暂无资讯输入'));
    check(engine, vp, '/work hotspots 加载中不误显「暂无上下文」', !bodyText.includes('暂无上下文 — 先运行一次分析'));
    await shot(page, `${engine}-desktop-work-hotspots-loading`, { fullPage: true });
    release();
    await page.locator('[data-testid="work-hotspots-loading"]').waitFor({ state: 'detached' });
    check(engine, vp, '/work hotspots 加载完成占位消失', (await page.locator('[data-testid="work-hotspots-loading"]').count()) === 0);
    await page.close();
  }
  // b) 失败 → 重试恢复
  {
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    let attempts = 0;
    await page.route(/\/api\/hotspots\?/, (route) => {
      attempts += 1;
      return attempts === 1 ? route.fulfill(parseJsonBody('synthetic hotspots outage')) : route.continue();
    });
    await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
    const alert = page.locator('.sn-inline-error', { hasText: '分析输入加载失败' });
    await alert.waitFor();
    const alertText = await alert.innerText();
    check(engine, vp, '/work hotspots 失败显示后端错误', alertText.includes('synthetic hotspots outage'), alertText.replace(/\n/g, ' '));
    const bodyOnErr = await page.locator('body').innerText();
    check(engine, vp, '/work hotspots 失败不显示「暂无资讯输入」', !bodyOnErr.includes('暂无资讯输入'));
    await alert.getByRole('button', { name: '重试加载分析输入' }).click();
    await alert.waitFor({ state: 'detached' });
    await page.locator('[data-testid="work-hotspots-loading"]').waitFor({ state: 'detached' });
    const bodyAfter = await page.locator('body').innerText();
    const recovered = !bodyAfter.includes('分析输入加载失败')
      && (bodyAfter.includes('暂无资讯输入') || (await page.locator('.sn-source-item').count()) > 0);
    check(engine, vp, '/work hotspots 重试成功清除错误并恢复真实空态/列表', recovered, `attempts=${attempts}`);
    check(engine, vp, '/work hotspots 重试请求数 = 2', attempts === 2, `attempts=${attempts}`);
    await page.close();
  }
}

async function scenarioContextPerItemRetry(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  let knowledgeCalls = 0;
  let intelCalls = 0;
  let reviewsCalls = 0;
  page.on('request', (req) => {
    if (req.url().includes('/api/reviews/due')) reviewsCalls += 1;
  });
  await page.route(/\/api\/knowledge\/items/, (route) => {
    knowledgeCalls += 1;
    if (knowledgeCalls === 1) return route.fulfill(parseJsonBody('synthetic knowledge outage'));
    return route.continue();
  });
  await page.route(/\/api\/metrics\/rolling_24h/, (route) => {
    intelCalls += 1;
    if (intelCalls === 1) return route.fulfill(parseJsonBody('synthetic rolling outage'));
    return route.continue();
  });
  await page.goto(`${FRONTEND_BASE}/work?tab=action`, { waitUntil: 'domcontentloaded' });
  const kCell = page.locator('[data-ability-label="知识库条目"]');
  const iCell = page.locator('[data-ability-label="今日情报"]');
  const rCell = page.locator('[data-ability-label="到期复习"]');
  await kCell.waitFor();
  await page.waitForFunction(() => {
    const k = document.querySelector('[data-ability-label="知识库条目"]');
    const i = document.querySelector('[data-ability-label="今日情报"]');
    return k?.textContent.includes('加载失败：synthetic knowledge outage')
      && i?.textContent.includes('加载失败：synthetic rolling outage');
  });
  check(engine, vp, '/work context 失败显示错误原因', true);
  check(engine, vp, '/work context 失败计数显示占位 — 而非假零',
    (await kCell.locator('strong').innerText()).trim() === '—' && (await iCell.locator('strong').innerText()).trim() === '—');
  await page.waitForFunction(() => {
    const r = document.querySelector('[data-ability-label="到期复习"] strong');
    return r && (r.textContent || '').trim() !== '…' && (r.textContent || '').trim() !== '—';
  });
  check(engine, vp, '/work 到期复习未失败时正常显示真实计数',
    !(await rCell.innerText()).includes('加载失败'));
  await shot(page, `${engine}-desktop-work-context-error`, { fullPage: true });

  await kCell.locator('[data-testid="ability-retry-知识库条目"]').click();
  await page.waitForFunction(() => {
    const k = document.querySelector('[data-ability-label="知识库条目"]');
    const strong = k?.querySelector('strong');
    return k && !k.textContent.includes('加载失败') && strong && (strong.textContent || '').trim() !== '—';
  });
  check(engine, vp, '/work context 知识库单格重试成功恢复计数', true);
  check(engine, vp, '/work context 知识库重试不重拉今日情报 (仍失败态)',
    (await iCell.innerText()).includes('加载失败：synthetic rolling outage') && intelCalls === 1,
    `intelCalls=${intelCalls}`);
  check(engine, vp, '/work context 知识库重试不重拉到期复习', reviewsCalls === 1, `reviewsCalls=${reviewsCalls}`);
  await iCell.locator('[data-testid="ability-retry-今日情报"]').click();
  await page.waitForFunction(() => {
    const i = document.querySelector('[data-ability-label="今日情报"]');
    const strong = i?.querySelector('strong');
    return i && !i.textContent.includes('加载失败') && strong && (strong.textContent || '').trim() !== '—';
  });
  check(engine, vp, '/work context 今日情报单格重试成功恢复',
    knowledgeCalls === 2 && intelCalls === 2 && reviewsCalls === 1,
    `k=${knowledgeCalls} i=${intelCalls} r=${reviewsCalls}`);
  check(engine, vp, '/work context 错误/重试无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

async function scenarioSlaBriefLoading(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  let releaseSla;
  let releaseBrief;
  const slaGate = new Promise((resolveP) => { releaseSla = resolveP; });
  const briefGate = new Promise((resolveP) => { releaseBrief = resolveP; });
  await page.route(/\/api\/v1\/workflow\/slas/, async (route) => { await slaGate; return route.continue(); });
  await page.route(/\/api\/v1\/workflow\/briefs\?/, async (route) => { await briefGate; return route.continue(); });

  await page.goto(`${FRONTEND_BASE}/work?tab=action`, { waitUntil: 'domcontentloaded' });
  const slaCount = page.locator('[data-testid="work-sla-count"]');
  await slaCount.waitFor();
  const slaText = await slaCount.innerText();
  const bodySla = await page.locator('body').innerText();
  check(engine, vp, '/work SLA 加载中显示占位而非 0', slaText.includes('加载中') && !slaText.includes('0 项跟踪中'), slaText);
  check(engine, vp, '/work SLA 加载中不误显「0 项跟踪中」', !bodySla.includes('0 项跟踪中'));
  await shot(page, `${engine}-desktop-work-sla-loading`, { fullPage: true });
  releaseSla();
  await page.waitForFunction(() => {
    const el = document.querySelector('[data-testid="work-sla-count"]');
    return el && el.textContent.includes('项跟踪中');
  });
  check(engine, vp, '/work SLA 加载完成显示真实计数', (await slaCount.innerText()).includes('项跟踪中'), await slaCount.innerText());

  await page.getByRole('tab', { name: '今日简报' }).click();
  await page.waitForFunction(() => document.body.innerText.includes('正在加载简报'));
  const bodyBrief = await page.locator('body').innerText();
  check(engine, vp, '/work 简报加载中显示占位', bodyBrief.includes('正在加载简报…') && bodyBrief.includes('简报加载中…'));
  check(engine, vp, '/work 简报加载中不显示 0% 完成率', !bodyBrief.includes('0%'));
  await shot(page, `${engine}-desktop-work-brief-loading`, { fullPage: true });
  releaseBrief();
  await page.waitForFunction(() => !document.body.innerText.includes('正在加载简报…'));
  const bodyBriefDone = await page.locator('body').innerText();
  check(engine, vp, '/work 简报加载完成占位消失并显示真实空态/内容',
    !bodyBriefDone.includes('正在加载简报…')
    && (bodyBriefDone.includes('今日简报尚未生成') || bodyBriefDone.includes('期')));
  await page.close();
}

async function scenarioWorkDeepLinkAndGoAction(context, engine) {
  const vp = 'desktop';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  await page.goto(`${FRONTEND_BASE}/work?tab=action`, { waitUntil: 'domcontentloaded' });
  const actionsTab = page.getByRole('tab', { name: '本周行动' });
  const briefTab = page.getByRole('tab', { name: '今日简报' });
  await actionsTab.waitFor();
  check(engine, vp, '/work ?tab=action 深链选中「本周行动」',
    (await actionsTab.getAttribute('aria-selected')) === 'true' && (await briefTab.getAttribute('aria-selected')) === 'false');
  await briefTab.click();
  await page.waitForFunction(() => !window.location.search.includes('tab='));
  check(engine, vp, '/work 切回简报同步删除 URL tab 参数', !(await page.evaluate(() => window.location.search)).includes('tab='));
  await actionsTab.click();
  await page.waitForFunction(() => window.location.search.includes('tab=action'));
  check(engine, vp, '/work 切到本周行动同步 URL ?tab=action', (await page.evaluate(() => window.location.search)).includes('tab=action'));
  await shot(page, `${engine}-desktop-work-actions`, { fullPage: true });

  // 「去行动」→ /action?advice_id=… 目标建议定位高亮
  await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
  await page.getByText('浏览器矩阵建议', { exact: false }).first().waitFor();
  await page.locator('.sn-task-item').first().getByRole('button', { name: '去行动' }).click();
  await page.waitForFunction(() => window.location.pathname === '/action' && window.location.search.includes('advice_id='));
  const targetId = new URL(page.url()).searchParams.get('advice_id');
  check(engine, vp, '/work 「去行动」携带 advice_id 跳转 /action', !!targetId, page.url());
  await page.locator(`[data-testid="advice-row"][data-advice-id="${targetId}"][data-focused="true"]`).waitFor();
  check(engine, vp, '/work→/action 目标建议行定位并高亮', true);
  await shot(page, `${engine}-desktop-action-from-work`, { fullPage: true });
  check(engine, vp, '/work 深链往返无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

// ────────────────────────── 移动视口 (390×844) ──────────────────────────

async function scenarioMobileWorkbench(context, engine) {
  const vp = 'mobile';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  let failAdvice = true;
  await page.route(/\/api\/v1\/advice\?/, (route) => (
    failAdvice ? route.fulfill(real500()) : route.continue()
  ));
  await page.goto(`${FRONTEND_BASE}/action?advice_id=ADV-MATRIX-2`, { waitUntil: 'domcontentloaded' });
  const loadErr = page.locator('[data-testid="advice-load-error"]');
  await loadErr.waitFor();
  const mTrace = await page.locator('[data-testid="error-trace-ref"] code').innerText().catch(() => '');
  check(engine, vp, '移动视口 action 错误态显示错误参考 trace_id',
    mTrace.trim() === TRACE_500, `trace=${mTrace}`);
  const panelText = await page.locator('[data-testid="advice-queue-panel"]').innerText();
  check(engine, vp, '移动视口 action 错误态不出现「暂无建议」假空态', !panelText.includes('暂无建议'));
  await shot(page, `${engine}-mobile-action-error`);
  failAdvice = false;
  await page.locator('[data-testid="advice-load-retry"]').click();
  await page.locator('[data-testid="advice-row"][data-advice-id="ADV-MATRIX-2"][data-focused="true"]').waitFor();
  check(engine, vp, '移动视口 action 重试恢复且目标行高亮',
    (await page.locator('[data-testid="advice-load-error"]').count()) === 0
    && (await page.locator('[data-testid="advice-row"]').count()) === 2);
  await shot(page, `${engine}-mobile-action-highlight`);

  await page.goto(`${FRONTEND_BASE}/work?tab=action`, { waitUntil: 'domcontentloaded' });
  const actionsTab = page.getByRole('tab', { name: '本周行动' });
  await actionsTab.waitFor();
  check(engine, vp, '移动视口 /work?tab=action 深链生效',
    (await actionsTab.getAttribute('aria-selected')) === 'true');
  await page.waitForFunction(() => {
    const el = document.querySelector('[data-testid="work-sla-count"]');
    return el && el.textContent.includes('项跟踪中');
  });
  await shot(page, `${engine}-mobile-work-actions`, { fullPage: true });
  checkOverflow(engine, vp, '/work?tab=action', await measureOverflow(page));
  await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
  await page.locator('.sn-runlog').waitFor();
  await shot(page, `${engine}-mobile-work-brief`, { fullPage: true });
  checkOverflow(engine, vp, '/work', await measureOverflow(page));
  check(engine, vp, '移动视口工作台关键路径无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

/** 移动视口 /work 管道真实 500 错误 + 重试 (与桌面 3 引擎覆盖对齐)。 */
async function scenarioMobilePipeErrorRetry(context, engine) {
  const vp = 'mobile';
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const pageErrors = attachCollectors(page);
  let failPipe = true;
  let healthCalls = 0;
  await page.route(/\/api\/sources\/health/, (route) => {
    healthCalls += 1;
    return failPipe ? route.fulfill(real500()) : route.continue();
  });
  await page.goto(`${FRONTEND_BASE}/work`, { waitUntil: 'domcontentloaded' });
  const pipeErr = page.locator('[data-testid="work-pipe-error"]');
  await pipeErr.waitFor();
  const errText = await pipeErr.innerText();
  check(engine, vp, '移动视口 /work 管道失败显示可见错误信息',
    errText.includes('分析工作流状态加载失败') && errText.includes('Internal server error'), errText.replace(/\n/g, ' '));
  const traceRef = await page.locator('[data-testid="work-pipe-error"] [data-testid="error-trace-ref"] code').innerText().catch(() => '');
  check(engine, vp, '移动视口 /work 管道错误态显示错误参考 trace_id',
    traceRef.trim() === TRACE_500, `trace=${traceRef}`);
  const firstThreeHaveCount = await page.evaluate(() => [0, 1, 2].map((i) => {
    const stage = document.querySelectorAll('.sn-stage')[i];
    return !!(stage && stage.querySelector('.sn-stage-count'));
  }));
  check(engine, vp, '移动视口 /work 管道失败前 3 步不渲染假零计数',
    firstThreeHaveCount.every((v) => v === false), `stages=${JSON.stringify(firstThreeHaveCount)}`);
  const bodyOnErr = await page.locator('body').innerText();
  check(engine, vp, '移动视口 /work 管道失败不显示 sources registered 假 runlog', !bodyOnErr.includes('sources registered'));
  await shot(page, `${engine}-mobile-work-pipe-error`, { fullPage: true });

  failPipe = false;
  await pipeErr.getByRole('button', { name: '重试加载分析工作流状态' }).click();
  await pipeErr.waitFor({ state: 'detached' });
  await page.locator('.sn-runlog').waitFor();
  const runlogText = await page.locator('.sn-runlog').innerText();
  check(engine, vp, '移动视口 /work 管道重试成功恢复 runlog', runlogText.includes('sources registered'), runlogText.replace(/\n/g, ' '));
  const stage0Count = await page.locator('.sn-stage').first().locator('.sn-stage-count').count();
  check(engine, vp, '移动视口 /work 管道重试成功恢复阶段计数', stage0Count === 1);
  check(engine, vp, '移动视口 /work 管道重试请求数 = 2 (首载失败 + 重试)', healthCalls === 2, `calls=${healthCalls}`);
  check(engine, vp, '移动视口 /work 管道错误/重试无 pageerror', pageErrors.length === 0, pageErrors.join(' | '));
  await page.close();
}

// ────────────────────────── design-demo 关键视觉 ──────────────────────────

async function scenarioDesignDemo(browser, engine) {
  const vp = 'desktop';
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  page.setDefaultTimeout(15000);
  const apiRequests = [];
  const pageErrors = [];
  const consoleErrors = [];
  page.on('request', (req) => {
    try {
      if (new URL(req.url()).pathname.startsWith('/api/')) apiRequests.push(req.url());
    } catch { /* noop */ }
  });
  page.on('pageerror', (e) => pageErrors.push(String(e)));
  page.on('console', (msg) => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });

  const pages = [['/', 'radar'], ['/work', 'work'], ['/settings', 'settings'], ['/__design', 'design']];
  for (const [path, name] of pages) {
    await page.goto(`${DESIGN_BASE}${path}`, { waitUntil: 'domcontentloaded' });
    await page.locator('.primary-nav__item').first().waitFor();
    const navCount = await page.locator('.primary-nav__item').count();
    const bodyText = await page.locator('body').innerText();
    const title = await page.title();
    check(engine, vp, `design-demo ${path} 一级菜单恒为 4`, navCount === 4, `count=${navCount}`);
    check(engine, vp, `design-demo ${path} 系统名 SecNews工作台`,
      bodyText.includes('SecNews工作台') || title.includes('SecNews工作台'), `title=${title}`);
    check(engine, vp, `design-demo ${path} 诚实状态横幅可见`,
      bodyText.includes('设计演示 · 示例数据 · 未连接后端'));
    await shot(page, `${engine}-design-desktop-${name}`, { fullPage: true });
  }
  check(engine, vp, 'design-demo 运行时零 /api 请求', apiRequests.length === 0, apiRequests.join(','));
  check(engine, vp, 'design-demo 无 console error / pageerror',
    consoleErrors.length === 0 && pageErrors.length === 0, [...consoleErrors, ...pageErrors].join(' | '));
  await page.close();

  // 移动视口 390×844
  const mvp = 'mobile';
  const mpage = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mpage.setDefaultTimeout(15000);
  const mApi = [];
  const mErrors = [];
  mpage.on('request', (req) => {
    try { if (new URL(req.url()).pathname.startsWith('/api/')) mApi.push(req.url()); } catch { /* noop */ }
  });
  mpage.on('pageerror', (e) => mErrors.push(String(e)));
  for (const [path, name] of [['/', 'radar'], ['/work', 'work']]) {
    await mpage.goto(`${DESIGN_BASE}${path}`, { waitUntil: 'domcontentloaded' });
    await mpage.locator('.primary-nav__item').first().waitFor();
    const navCount = await mpage.locator('.primary-nav__item').count();
    const overflow = await mpage.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    const bodyText = await mpage.locator('body').innerText();
    check(engine, mvp, `design-demo ${path} 移动视口一级菜单 4 项`, navCount === 4, `count=${navCount}`);
    check(engine, mvp, `design-demo ${path} 移动视口无文档级横向溢出`, overflow <= 1, `overflow=${overflow}px`);
    const pill = mpage.locator('.mock-status-pill');
    const pillLabel = (await pill.getAttribute('aria-label')) ?? '';
    const pillText = (await pill.innerText()).trim();
    check(engine, mvp, `design-demo ${path} 移动视口诚实状态横幅可见`,
      pillLabel.includes('未连接后端') && (pillText.includes('未连接') || bodyText.includes('设计演示 · 示例数据 · 未连接后端')),
      `aria=${pillLabel} text=${pillText}`);
    await shot(mpage, `${engine}-design-mobile-${name}`, { fullPage: false });
  }
  check(engine, mvp, 'design-demo 移动视口运行时零 /api 请求', mApi.length === 0, mApi.join(','));
  check(engine, mvp, 'design-demo 移动视口无 pageerror', mErrors.length === 0, mErrors.join(' | '));
  await mpage.close();
}

// ────────────────────────── 主流程 ──────────────────────────

let backendProc;
let faultProc;
let viteProc;
let designProc;

for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    for (const proc of [viteProc, designProc, faultProc, backendProc]) {
      if (proc && proc.exitCode === null) {
        try { proc.kill('SIGTERM'); } catch { /* noop */ }
      }
    }
    process.exit(130);
  });
}

async function main() {
  console.log(`WORKDIR=${workDir}`);
  console.log(`SHOTS_DIR=${shotsDir}`);
  await assertPortFree(BACKEND_PORT);
  await assertPortFree(FAULT_PORT);
  await assertPortFree(FRONTEND_PORT);
  await assertPortFree(DESIGN_PORT);

  const dataDir = join(workDir, 'data');
  mkdirSync(dataDir, { recursive: true });
  const backendEnv = { ...process.env };
  delete backendEnv.HOTSPOT_API_TOKEN;
  delete backendEnv.HOTSPOT_ALLOW_LAN;
  Object.assign(backendEnv, {
    HOTSPOT_DB_PATH: join(workDir, 'hotspot.db'),
    HOTSPOT_WARM_DB_PATH: join(workDir, 'hotspot-warm.db'),
    HOTSPOT_COLD_DB_PATH: join(workDir, 'hotspot-cold.db'),
    HOTSPOT_DATA_DIR: dataDir,
    HOTSPOT_DISABLE_SCHEDULER: '1',
    HOTSPOT_CATCHUP_ON_STARTUP: '0',
    PYTHONUNBUFFERED: '1',
  });

  backendProc = spawnLogged(python, [
    '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', String(BACKEND_PORT),
  ], { cwd: repoRoot, env: backendEnv, logFile: join(workDir, 'backend.log') });
  await waitHttp(`${BACKEND_BASE}/api/health`, 120000, '隔离后端');
  const token = await waitToken(join(dataDir, 'api_token'), 15000);

  const seedCode = [
    'from backend.repository.advice_repo import AdviceRepository',
    'repo = AdviceRepository()',
    'rows = [',
    '  {"id": "ADV-MATRIX-1", "profile_ref": "P-MATRIX", "intel_ref": "INTEL-MATRIX-1", "knowledge_refs": ["K1"], "advice_type": "protection", "body": {"type": "protection", "items": ["protection 浏览器矩阵建议"], "rationale": "隔离环境种子数据"}, "match_score": 0.82, "provider": "pi", "status": "draft"},',
    '  {"id": "ADV-MATRIX-2", "profile_ref": "P-MATRIX", "intel_ref": "INTEL-MATRIX-1", "knowledge_refs": ["K1"], "advice_type": "detection", "body": {"type": "detection", "items": ["detection 浏览器矩阵建议"], "rationale": "隔离环境种子数据"}, "match_score": 0.82, "provider": "pi", "status": "draft"},',
    ']',
    'for row in rows:',
    '    repo.insert(row)',
    'print("seeded", len(rows))',
  ].join('\n');
  const seeded = spawnSync(python, ['-c', seedCode], { cwd: repoRoot, env: backendEnv, encoding: 'utf8' });
  if (seeded.status !== 0) {
    throw new Error(`种子 advice 写入失败 (exit ${seeded.status}): ${seeded.stderr || seeded.stdout}`);
  }
  console.log(`SEED_OK ${seeded.stdout.trim()}`);

  // 测试专用故障 app: 临时目录 wrapper 复用真实 backend.main:app (含全部中间件与
  // register_exception_handlers), 仅在进程内路由表首位插入抛错路由 → 真实 500 形状。
  const faultAppFile = join(workDir, 'matrix_fault_app.py');
  writeFileSync(faultAppFile, [
    '"""matrix 测试专用 500 故障注入 (仅存在于临时目录, 不进仓库/生产路由)。"""',
    'from fastapi.routing import APIRoute',
    'from backend.main import app',
    '',
    'async def _fault():',
    '    raise RuntimeError("matrix test-only unhandled fault")',
    '',
    'app.router.routes.insert(0, APIRoute("/api/v1/advice", _fault, methods=["GET"]))',
    '',
  ].join('\n'));
  faultProc = spawnLogged(python, [
    '-m', 'uvicorn', 'matrix_fault_app:app', '--host', '127.0.0.1', '--port', String(FAULT_PORT),
  ], {
    cwd: repoRoot,
    env: {
      ...backendEnv,
      PYTHONPATH: `${workDir}:${repoRoot}${process.env.PYTHONPATH ? `:${process.env.PYTHONPATH}` : ''}`,
    },
    logFile: join(workDir, 'fault-backend.log'),
  });
  await waitHttp(`${FAULT_BASE}/api/health`, 120000, '隔离故障后端');

  await apiChecks(token);
  await faultShapeChecks(token);

  viteProc = spawnLogged(viteBin, ['--port', String(FRONTEND_PORT), '--strictPort', '--force'], {
    cwd: frontendDir,
    env: {
      ...process.env,
      HOTSPOT_BACKEND_URL: BACKEND_BASE,
      HOTSPOT_BACKEND_PORT: String(BACKEND_PORT),
      HOTSPOT_API_TOKEN: token,
    },
    logFile: join(workDir, 'vite.log'),
  });
  await waitHttp(`${FRONTEND_BASE}/`, 60000, '隔离 vite (工作台)');

  designProc = spawnLogged(viteBin, [
    '--config', 'vite.design-demo.config.ts', '--port', String(DESIGN_PORT), '--strictPort', '--force',
  ], { cwd: frontendDir, env: { ...process.env, HOTSPOT_API_TOKEN: '' }, logFile: join(workDir, 'design-demo-vite.log') });
  await waitHttp(`${DESIGN_BASE}/`, 60000, '隔离 vite (design-demo)');

  const engines = { chromium, firefox, webkit };
  for (const engine of ['chromium', 'firefox', 'webkit']) {
    let browser;
    try {
      browser = await engines[engine].launch({ headless: true });
    } catch (e) {
      check(engine, 'desktop', '浏览器启动', false, e instanceof Error ? e.message : String(e));
      continue;
    }
    versions[engine] = browser.version();
    console.log(`ENGINE ${engine} version=${versions[engine]}`);
    const run = async (label, fn) => {
      try {
        await fn();
      } catch (e) {
        check(engine, label, `${label} 场景执行异常`, false, e instanceof Error ? e.message : String(e));
      }
    };
    const desktopCtx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
    await desktopCtx.addInitScript(onboardingBypass);
    await stubExternalFonts(desktopCtx);
    await run('desktop', () => scenarioActionErrorRetryHighlight(desktopCtx, engine));
    await run('desktop', () => scenarioPipeErrorRetry(desktopCtx, engine));
    await run('desktop', () => scenarioPipeSingleFetch(desktopCtx, engine));
    await run('desktop', () => scenarioHotspots(desktopCtx, engine));
    await run('desktop', () => scenarioContextPerItemRetry(desktopCtx, engine));
    await run('desktop', () => scenarioSlaBriefLoading(desktopCtx, engine));
    await run('desktop', () => scenarioWorkDeepLinkAndGoAction(desktopCtx, engine));
    await desktopCtx.close();

    const mobileCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
    await mobileCtx.addInitScript(onboardingBypass);
    await stubExternalFonts(mobileCtx);
    await run('mobile', () => scenarioMobileWorkbench(mobileCtx, engine));
    await run('mobile', () => scenarioMobilePipeErrorRetry(mobileCtx, engine));
    await mobileCtx.close();

    await run('design', () => scenarioDesignDemo(browser, engine));
    await browser.close();
  }
}

let exitCode = 0;
try {
  await main();
} catch (e) {
  console.error(`FATAL ${e instanceof Error ? e.stack || e.message : String(e)}`);
  exitCode = 2;
} finally {
  await stopChild(viteProc);
  await stopChild(designProc);
  await stopChild(faultProc);
  await stopChild(backendProc);
  const failed = results.filter(r => !r.ok);
  if (results.length && failed.length === 0 && exitCode === 0) exitCode = 0;
  else if (failed.length > 0 && exitCode === 0) exitCode = 1;
  const byEngine = {};
  for (const r of results) {
    byEngine[r.engine] ??= { passed: 0, failed: 0 };
    byEngine[r.engine][r.ok ? 'passed' : 'failed'] += 1;
  }
  const report = {
    generatedAt: new Date().toISOString(),
    ports: { backend: BACKEND_PORT, frontend: FRONTEND_PORT, designDemo: DESIGN_PORT },
    versions,
    summary: { total: results.length, passed: results.length - failed.length, failed: failed.length, byEngine },
    results,
    metrics,
    screenshots,
    logs: {
      backend: join(workDir, 'backend.log'),
      faultBackend: join(workDir, 'fault-backend.log'),
      vite: join(workDir, 'vite.log'),
      designDemoVite: join(workDir, 'design-demo-vite.log'),
    },
  };
  const reportPath = join(shotsDir, 'matrix-report.json');
  writeFileSync(reportPath, JSON.stringify(report, null, 2));
  console.log(`SUMMARY ${results.length - failed.length}/${results.length} passed (failed=${failed.length}) exit=${exitCode}`);
  if (failed.length) console.log('FAILED:', failed.map(f => `[${f.engine}/${f.viewport}] ${f.name}${f.detail ? ` (${f.detail})` : ''}`).join('; '));
  else if (exitCode !== 0) console.log('ABORTED before checks completed');
  console.log(`REPORT=${reportPath}`);
  console.log(`SHOTS=${screenshots.length} files in ${shotsDir}`);
  console.log(`LOGS=${workDir}`);
  process.exitCode = exitCode;
}
