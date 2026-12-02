/**
 * RuntimeVisibilityCard — 引擎运行态卡测试 (v0.9.0 V4-2)
 * 意图: PRD §3.6 #1/#2 必须有界面出口 —
 *  - 未运行 (token 缺失等) 显示红字理由, 不再只写日志;
 *  - gate 关闭导致路由 404 与网络故障区分, 均为红字;
 *  - 控制面 gate 与执行体 pi_executor_enabled 并列展示, 避免「引擎可用」误判。
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { RuntimeVisibilityCard } from './RuntimeVisibilityCard';

function stubStatus(body: unknown, status = 200) {
  vi.stubGlobal('fetch', vi.fn(() =>
    Promise.resolve(new Response(JSON.stringify(body), { status })),
  ));
}

describe('RuntimeVisibilityCard — 引擎运行态可见', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('运行中: 无未运行告警, 两个开关并列展示', async () => {
    stubStatus({
      running: true, ok: true, token_configured: true, entry_exists: true,
      gate_enabled: true, pi_executor_enabled: true, pid: 123,
    });
    render(<RuntimeVisibilityCard />);
    await waitFor(() => expect(screen.getByText(/pid 123/)).toBeInTheDocument());
    expect(screen.queryByTestId('engine-not-running')).toBeNull();
    expect(screen.getByText('控制面 gate agent_engine')).toBeInTheDocument();
    expect(screen.getByText('执行体 pi_executor_enabled')).toBeInTheDocument();
  });

  it('token 缺失/未运行: 红字显式给出 token 原因 (无 last_error 也不静默)', async () => {
    stubStatus({
      running: false, ok: false, token_configured: false, entry_exists: true,
      gate_enabled: true, pi_executor_enabled: true,
    });
    render(<RuntimeVisibilityCard />);
    const alert = await screen.findByTestId('engine-not-running');
    expect(alert.textContent).toContain('AGENT_ENGINE_TOKEN 未配置');
  });

  it('后端回报 last_error 时优先展示该原因', async () => {
    stubStatus({
      running: false, ok: false, token_configured: true, entry_exists: false,
      gate_enabled: true, pi_executor_enabled: true,
      last_error: '引擎产物缺失: dist/main.js',
    });
    render(<RuntimeVisibilityCard />);
    const alert = await screen.findByTestId('engine-not-running');
    expect(alert.textContent).toContain('引擎产物缺失: dist/main.js');
  });

  it('gate 关闭导致路由 404: 显示未注册红字 (不是笼统读取失败)', async () => {
    stubStatus({ detail: { message: 'Not Found' } }, 404);
    render(<RuntimeVisibilityCard />);
    const box = await screen.findByTestId('engine-route-missing');
    expect(box.textContent).toContain('agent_engine');
  });

  it('运行时 gate 关闭: 展示 gate OFF 与重启语义', async () => {
    stubStatus({
      running: true, token_configured: true, entry_exists: true,
      gate_enabled: false, pi_executor_enabled: true,
    });
    render(<RuntimeVisibilityCard />);
    await waitFor(() => expect(screen.getByText(/重启后端后 404/)).toBeInTheDocument());
  });
});
