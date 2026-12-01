/**
 * R0 (2026-11-30 视觉重做) ThemeContext 意图/解析分离测试.
 *
 * 断言意图 (Rule 9):
 *  - data-theme 只落解析值: 'system' 意图永不进 attribute — 否则 CSS 无 system 块,
 *    全站落 :root 默认值, 跟随系统语义失效;
 *  - localStorage 存意图而非解析值 — 存解析值会让用户下次打开丢失 system 选择;
 *  - OS 偏好变化实时重解析 (system 意图下) — 不监听则「跟随系统」只在刷新后生效;
 *  - resolveTheme 纯函数映射是全仓唯一口径 (内联防闪脚本与 Provider 共用)。
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ThemeProvider, resolveTheme, useTheme } from './ThemeContext';

// cycle 按钮需真实 hook 引用 → CycleProbe 单容器承载 intent/resolved/cycle
function CycleProbe() {
  const { theme, resolved, cycleTheme } = useTheme();
  return (
    <div>
      <span data-testid="intent">{theme}</span>
      <span data-testid="resolved">{resolved}</span>
      <button type="button" data-testid="cycle" onClick={cycleTheme}>cycle</button>
    </div>
  );
}

function stubMatchMedia(matches: boolean, withListener = false) {
  const listeners: Array<(e: { matches: boolean }) => void> = [];
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: withListener ? (_t: string, cb: (e: { matches: boolean }) => void) => listeners.push(cb) : undefined,
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }));
  return listeners;
}

afterEach(() => {
  vi.unstubAllGlobals();
  try { localStorage.removeItem('hotspot-theme'); } catch { /* noop */ }
  document.documentElement.removeAttribute('data-theme');
});

describe('resolveTheme 纯函数', () => {
  it('system 按 OS 偏好映射 dark/light; 其余意图原样返回', () => {
    expect(resolveTheme('system', true)).toBe('dark');
    expect(resolveTheme('system', false)).toBe('light');
    expect(resolveTheme('dark', true)).toBe('dark');
    expect(resolveTheme('paper', true)).toBe('paper');
    expect(resolveTheme('light', true)).toBe('light');
  });
});

describe('ThemeProvider 意图/解析分离', () => {
  it("storage='system' + OS dark → data-theme=dark, intent 保持 system", async () => {
    localStorage.setItem('hotspot-theme', 'system');
    stubMatchMedia(true);
    render(<ThemeProvider><CycleProbe /></ThemeProvider>);
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('dark'));
    expect(screen.getByTestId('intent').textContent).toBe('system');
    expect(screen.getByTestId('resolved').textContent).toBe('dark');
    // 意图原样回写, 不被解析值覆盖
    expect(localStorage.getItem('hotspot-theme')).toBe('system');
  });

  it('system 意图下 OS 偏好变化实时重解析 (change 监听)', async () => {
    localStorage.setItem('hotspot-theme', 'system');
    const listeners = stubMatchMedia(false, true);
    render(<ThemeProvider><CycleProbe /></ThemeProvider>);
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('light'));

    listeners.forEach(cb => cb({ matches: true }));
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('dark'));
    expect(screen.getByTestId('intent').textContent).toBe('system');
  });

  it('cycle 四态轮换序 light→dark→paper→system, system 态 attribute 落解析值', async () => {
    stubMatchMedia(false);
    render(<ThemeProvider><CycleProbe /></ThemeProvider>);
    await waitFor(() => expect(screen.getByTestId('intent').textContent).toBe('light'));

    fireEvent.click(screen.getByTestId('cycle'));
    await waitFor(() => expect(screen.getByTestId('intent').textContent).toBe('dark'));
    fireEvent.click(screen.getByTestId('cycle'));
    await waitFor(() => expect(screen.getByTestId('intent').textContent).toBe('paper'));
    fireEvent.click(screen.getByTestId('cycle'));
    await waitFor(() => expect(screen.getByTestId('intent').textContent).toBe('system'));
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    fireEvent.click(screen.getByTestId('cycle'));
    await waitFor(() => expect(screen.getByTestId('intent').textContent).toBe('light'));
  });

  it('非法 storage 值回退 light, attribute 不被写入 system 等未知值', async () => {
    localStorage.setItem('hotspot-theme', 'garbage');
    stubMatchMedia(true);
    render(<ThemeProvider><CycleProbe /></ThemeProvider>);
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe('light'));
    expect(screen.getByTestId('intent').textContent).toBe('light');
  });
});
