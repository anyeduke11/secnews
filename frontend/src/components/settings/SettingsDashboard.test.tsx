/**
 * SettingsDashboard 组件测试 — V2 哨兵化总览。
 *
 * 覆盖:
 * 1. Q1 面板渲染 (用途 / 不加的代价 / 用户习惯 / 业务逻辑)
 * 2. 4 项冷启动真检查 (LLM 密钥 / 引擎 / 信源 / 采集) — v0.9.0 B-6
 * 3. 空库时 4 项均判红 (真检查而非固定绿灯)
 * 4. 5 张区段跳转 tile (6 cat 新 IA)
 * 5. 源健康概览区段
 * 6. data-testid 可被上层 SettingsPage 用作 smoke anchor
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { SettingsDashboard } from './SettingsDashboard';

const mockFetch = vi.fn();
global.fetch = mockFetch as unknown as typeof fetch;

beforeEach(() => {
  mockFetch.mockReset();
  localStorage.clear();
});

function mockHealth() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve({
      ok: true, version: 'v0.8.5', status: 'ok', uptime_s: 3600,
      db: { ok: true, latency_ms: 2.3, size_mb: 128.5, hotspots_count: 42 },
      scheduler: { ok: true, jobs: ['collect', 'wiki_sync', 'cg_scan'] },
    }),
  });
}

function mockStats() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve({
      collect_runs_24h: 288, success_rate_24h: 0.995,
      avg_collect_duration_ms: 42, total_hotspots: 1200,
    }),
  });
}

function mockSources() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve([
      { status: 'healthy' }, { status: 'healthy' }, { status: 'warning' }, { status: 'dead' },
    ]),
  });
}

function mockLlm() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve({
      scenario: 'hybrid', effective_provider: 'sensenova', config_source: 'env',
      key_source: 'env', gate_detect_available: true,
    }),
  });
}

function mockEngine() {
  return Promise.resolve({
    ok: true,
    json: () => Promise.resolve({
      running: true, ok: true, pid: 4242, token_configured: true, gate_enabled: true,
    }),
  });
}

/** 统一挂载所有 GET 端点 (真实就绪态) */
function mockAllReady() {
  mockFetch.mockImplementation((url: string) => {
    if (url === '/api/health') return mockHealth();
    if (url === '/api/stats') return mockStats();
    if (url === '/api/sources/health') return mockSources();
    if (url === '/api/llm/status') return mockLlm();
    if (url === '/api/agent-engine/status') return mockEngine();
    return Promise.resolve({ ok: false });
  });
}

describe('SettingsDashboard — V2 哨兵化总览', () => {
  it('B-5 开发者模式默认关闭: 常规模式不出现原始接口/PRD 说明段', async () => {
    mockAllReady();

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByTestId('settings-dashboard')).toBeInTheDocument();
    });

    // 旧 PRD 说明段已移除; 常规模式不渲染原始接口路径
    expect(screen.queryByTestId('dash-purpose')).not.toBeInTheDocument();
    expect(screen.queryByText(/\/api\//)).not.toBeInTheDocument();
    expect(screen.queryByText(/cat=/)).not.toBeInTheDocument();

    // 开关默认关闭
    expect(screen.getByTestId('dev-mode-toggle')).not.toBeChecked();
  });

  it('B-5 开发者模式开启后显示原始技术值', async () => {
    mockAllReady();
    localStorage.setItem('hotspot.dev-mode', '1');

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByTestId('dev-mode-toggle')).toBeChecked();
    });

    // 开启后 5 张跳转 tile 显示内部 cat 键
    expect(screen.getAllByText(/cat=/).length).toBeGreaterThan(0);
  });

  it('4 项冷启动真检查渲染 (就绪态全绿 + 一键跳转)', async () => {
    mockAllReady();

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByTestId('dash-check-llm')).toHaveTextContent('已就绪');
      expect(screen.getByTestId('dash-check-engine')).toHaveTextContent('运行中');
      expect(screen.getByTestId('dash-check-sources')).toHaveTextContent('2/4 存活');
      expect(screen.getByTestId('dash-check-collect')).toHaveTextContent('288 次');
    });

    // 4 张卡均为绿 (mint)
    for (const id of ['llm', 'engine', 'sources', 'collect']) {
      const value = screen.getByTestId(`dash-check-${id}`).querySelector('.st-cellv');
      expect(value?.className).toContain('mint');
      expect(screen.getByTestId(`dash-check-${id}-jump`)).toBeInTheDocument();
    }
  });

  it('空库总览: 4 项真检查均判红 (而非固定绿灯)', async () => {
    mockFetch.mockImplementation((url: string) => {
      if (url === '/api/health') return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true, uptime_s: 10, db: { ok: true, latency_ms: 1 }, scheduler: { ok: true, jobs: [] } }) });
      if (url === '/api/stats') return Promise.resolve({ ok: true, json: () => Promise.resolve({ collect_runs_24h: 0, success_rate_24h: 0 }) });
      if (url === '/api/sources/health') return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
      if (url === '/api/llm/status') return Promise.resolve({ ok: true, json: () => Promise.resolve({ key_source: 'none', effective_provider: null }) });
      if (url === '/api/agent-engine/status') return Promise.resolve({ ok: true, json: () => Promise.resolve({ running: false, token_configured: false, gate_enabled: true }) });
      return Promise.resolve({ ok: false });
    });

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByTestId('dash-check-llm')).toHaveTextContent('缺密钥');
      expect(screen.getByTestId('dash-check-engine')).toHaveTextContent('缺 TOKEN');
      expect(screen.getByTestId('dash-check-sources')).toHaveTextContent('0/0 存活');
      expect(screen.getByTestId('dash-check-collect')).toHaveTextContent('0 次');
    });

    // 空库 → 4 项均为红; 逐项可见, 不因无数据而隐藏
    for (const id of ['llm', 'engine', 'sources', 'collect']) {
      const card = screen.getByTestId(`dash-check-${id}`);
      expect(card.querySelector('.st-cellv')?.className).toContain('red');
    }
  });

  it('5 张区段跳转 tile (6 cat 新 IA)', async () => {
    mockFetch.mockImplementation((url: string) => {
      if (url === '/api/health') return mockHealth();
      if (url === '/api/stats') return mockStats();
      if (url === '/api/sources/health') return mockSources();
      return Promise.resolve({ ok: false });
    });

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByText('快速跳转')).toBeInTheDocument();
    });

    expect(screen.getByTestId('dash-tile-profile')).toBeInTheDocument();
    expect(screen.getByTestId('dash-tile-ai')).toBeInTheDocument();
    expect(screen.getByTestId('dash-tile-sources')).toBeInTheDocument();
    expect(screen.getByTestId('dash-tile-notify')).toBeInTheDocument();
    expect(screen.getByTestId('dash-tile-tasks')).toBeInTheDocument();
  });

  it('版本与运行状态卡 (吸收自 About, 口径 GET /api/health)', async () => {
    mockFetch.mockImplementation((url: string) => {
      if (url === '/api/health') return mockHealth();
      if (url === '/api/stats') return mockStats();
      if (url === '/api/sources/health') return mockSources();
      return Promise.resolve({ ok: false });
    });

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByTestId('dash-version')).toBeInTheDocument();
    });

    // 版本号文本可见 + 在线 chip 可见 (health.ok=true → StatusBadge tone=ok)
    expect(screen.getByTestId('dash-version-tag')).toHaveTextContent('v0.8.5');
    const statusCell = screen.getByTestId('dash-version-status');
    expect(statusCell).toHaveTextContent('在线');
    // B10: st-chip → primitives/StatusBadge 收敛后, 断言改用语义钩子 data-tone
    expect(statusCell.querySelector('[data-tone="ok"]')).toBeInTheDocument();
    expect(screen.getByTestId('dash-version-uptime')).toHaveTextContent('1h 0m');
  });

  it('源健康概览区段', async () => {
    mockFetch.mockImplementation((url: string) => {
      if (url === '/api/health') return mockHealth();
      if (url === '/api/stats') return mockStats();
      if (url === '/api/sources/health') return mockSources();
      return Promise.resolve({ ok: false });
    });

    render(<SettingsDashboard onJump={() => {}} />);
    await waitFor(() => {
      expect(screen.getByText('源健康概览')).toBeInTheDocument();
    });

    expect(screen.getByText('TOTAL')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument(); // total sources
    expect(screen.getByText('HEALTHY')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument(); // healthy
    expect(screen.getByText('WARNING')).toBeInTheDocument();
    expect(screen.getAllByText('1').length).toBeGreaterThanOrEqual(1); // warning + dead both 1
    expect(screen.getByText('DEAD')).toBeInTheDocument();
    const deadRow = screen.getByText('DEAD').closest('.st-cell')!;
    expect(deadRow.textContent).toContain('DEAD');
    expect(deadRow.textContent).toContain('1');
  });

  it('加载态显示占位', async () => {
    mockFetch.mockImplementation((_url: string) => {
      return new Promise(() => {}); // 永远 pending
    });

    render(<SettingsDashboard onJump={() => {}} />);
    expect(screen.getByTestId('settings-dashboard')).toBeInTheDocument();
    // loading state — 4 个卡都显示 …
    const loadingDots = screen.getAllByText('…');
    expect(loadingDots.length).toBeGreaterThanOrEqual(1);
  });
});
