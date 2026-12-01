/**
 * SignalPanel colocated 测试 (v0.8.5 C3, spec §6.1)
 * 断言: 真实 API 参数 / confidence 徽标 / unavailable 降级 / empty 合法 / 立项携带 signal 引用。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ToastProvider } from '../../../primitives/Toast';
import { SignalPanel } from './SignalPanel';
import { SignalPanelCompact } from './SignalPanelCompact';

vi.mock('../../../api/v1', async () => {
  const actual = await vi.importActual<typeof import('../../../api/v1')>('../../../api/v1');
  return { ...actual, listSignals: vi.fn(), createCase: vi.fn() };
});

import { listSignals, createCase } from '../../../api/v1';
const mockListSignals = vi.mocked(listSignals);
const mockCreateCase = vi.mocked(createCase);

function ui(node: React.ReactElement) {
  return (
    <MemoryRouter>
      <ToastProvider>{node}</ToastProvider>
    </MemoryRouter>
  );
}

beforeEach(() => vi.clearAllMocks());

describe('SignalPanel', () => {
  it('渲染信号 + confidence 徽标 + 立项按钮; 查询 days=7&limit=50', async () => {
    mockListSignals.mockResolvedValue({
      version: 'v1', total: 1,
      items: [{
        id: 'sig01HBWXAZ2P3XQV5M8B7CDERF', subject_id: 'subj01HBWXAZ2P3XQV5M8B7CDERF',
        material_id: 'mat01HBWXAZ2P3XQV5M8B7CDERF', summary: 'OpenSSH 新漏洞利用出现在野',
        occurred_at: '2026-09-08T08:00:00+00:00', confidence: 'verified', status: 'verified',
        subject_name: 'OpenSSH',
      }],
    } as any);
    render(ui(<SignalPanel />));
    expect(await screen.findByText('OpenSSH 新漏洞利用出现在野')).toBeTruthy();
    expect(screen.getByText('verified')).toBeTruthy();
    expect(screen.getByTestId('signal-open-case-btn')).toBeTruthy();
    expect(mockListSignals).toHaveBeenCalledWith({ days: 7, limit: 50 });
  });

  it('接口失败 → unavailable 降级, 不伪造数据', async () => {
    mockListSignals.mockRejectedValue(new Error('backend down'));
    render(ui(<SignalPanel />));
    expect(await screen.findByText(/信号不可用 \(unavailable\)/)).toBeTruthy();
    expect(screen.getByText(/backend down/)).toBeTruthy();
  });

  it('空数组合法 (B1 未贯通) → empty 态而非报错', async () => {
    mockListSignals.mockResolvedValue({ version: 'v1', total: 0, items: [] } as any);
    render(ui(<SignalPanel />));
    expect(await screen.findByText(/近 7 天无受管信号/)).toBeTruthy();
  });

  it('立项: createCase 携带 related_signal_ids, title ≤120', async () => {
    mockListSignals.mockResolvedValue({
      version: 'v1', total: 1,
      items: [{
        id: 'sig01HBWXAZ2P3XQV5M8B7CDERF', subject_id: 'subj01HBWXAZ2P3XQV5M8B7CDERF',
        material_id: 'mat01HBWXAZ2P3XQV5M8B7CDERF', summary: '测试信号摘要',
        occurred_at: '2026-09-08T08:00:00+00:00', confidence: 'likely', status: 'likely',
      }],
    } as any);
    mockCreateCase.mockResolvedValue({
      version: 'v1',
      item: { id: 'case01HBWXAZ2P3XQV5M8B7CDERF', title: 'x', question: 'y', status: 'open', revision: 1 } as any,
    });
    render(ui(<SignalPanel />));
    (await screen.findByTestId('signal-open-case-btn') as HTMLButtonElement).click();
    await waitFor(() => {
      expect(mockCreateCase).toHaveBeenCalledTimes(1);
      const body = mockCreateCase.mock.calls[0][0];
      expect(body.related_signal_ids).toEqual(['sig01HBWXAZ2P3XQV5M8B7CDERF']);
      expect(body.title.length).toBeLessThanOrEqual(120);
    });
  });

  // R-15: 资讯右栏「今日 Signal 摘要」— 同一数据源但只看今日 3 条, 不承担立项动作
  it('compact: 今日摘要查询 days=1&limit=3, 无立项按钮, 可去行动', async () => {
    mockListSignals.mockResolvedValue({
      version: 'v1', total: 1,
      items: [{
        id: 'sig01HBWXAZ2P3XQV5M8B7CDERF', subject_id: 'subj01HBWXAZ2P3XQV5M8B7CDERF',
        material_id: 'mat01HBWXAZ2P3XQV5M8B7CDERF', summary: '今日信号: 某网关未授权访问',
        occurred_at: '2026-09-08T08:00:00+00:00', confidence: 'verified', status: 'verified',
        subject_name: '网关',
      }],
    } as any);
    render(ui(<SignalPanelCompact />));
    expect(await screen.findByText('今日信号: 某网关未授权访问')).toBeTruthy();
    expect(mockListSignals).toHaveBeenCalledWith({ days: 1, limit: 3 });
    // 摘要栏不得发起立项 (立项是完整面板的能力)
    expect(screen.queryByTestId('signal-open-case-btn')).toBeNull();
    expect(screen.getByRole('button', { name: '进入行动指挥台查看全部信号' })).toBeTruthy();
  });

  it('compact 空/失败: 空态与未就绪占位, 不伪造信号', async () => {
    mockListSignals.mockResolvedValue({ version: 'v1', total: 0, items: [] } as any);
    render(ui(<SignalPanelCompact />));
    expect(await screen.findByText(/今日暂无受管信号/)).toBeTruthy();
  });

  // 全站 E2E 2026-12-01 缺陷回归: v1_signals.summary 直接拷贝 hotspot RSS 摘要
  // (v1_signal_bridge L258), 存量/新增均可带 HTML 残留。若展示位不过
  // plainSummary, `<p>Article URL:…` 会作为字面文本泄漏到右栏/面板/立项 title。
  it('HTML 残留摘要 → 展示剥离标签、立项 title 不带标签 (SignalPanel + compact 双面板)', async () => {
    const dirty = '<p>Article URL: <a href="https://x.example/a">https://x.example/a</a></p><p>Comments URL: https://news.ycombinator.com/item?id=1</p><p>Points: 3</p>';
    const expected = 'Article URL: https://x.example/a Comments URL: https://news.ycombinator.com/item?id=1 Points: 3';
    mockListSignals.mockResolvedValue({
      version: 'v1', total: 1,
      items: [{
        id: 'sig01HTMLLEAK000000000000A', subject_id: 'subj01HTMLLEAK000000000000A',
        material_id: 'mat01HTMLLEAK000000000000A', summary: dirty,
        occurred_at: '2026-12-01T08:00:00+00:00', confidence: 'unverified', status: 'unverified',
        subject_name: '信源: hn',
      }],
    } as any);
    mockCreateCase.mockResolvedValue({
      version: 'v1',
      item: { id: 'case01HTMLLEAK000000000000A', title: 'x', question: 'y', status: 'open', revision: 1 } as any,
    });

    const { unmount } = render(ui(<SignalPanel />));
    const row = await screen.findByText(expected);
    // 字面标签泄漏 = 缺陷本体; 干净文本渲染即通过
    expect(screen.queryByText(/<p>/)).toBeNull();
    expect(row.textContent).not.toContain('<');
    // 立项不把脏摘要写进 case title (二次泄漏面)
    (screen.getByTestId('signal-open-case-btn') as HTMLButtonElement).click();
    await waitFor(() => {
      const body = mockCreateCase.mock.calls[0][0];
      expect(body.title).not.toContain('<');
      expect(body.question).not.toContain('<p>');
    });
    unmount();

    render(ui(<SignalPanelCompact />));
    expect(await screen.findByText(expected)).toBeTruthy();
    expect(screen.queryByText(/<p>/)).toBeNull();
  });
});
