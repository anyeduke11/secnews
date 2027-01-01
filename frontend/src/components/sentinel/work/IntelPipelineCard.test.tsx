// frontend/src/components/sentinel/work/IntelPipelineCard.test.tsx
// DEV-0532 — 资讯准入流水线状态卡。
//
// 测试意图: 卡片回答的是「收了多少 → 判了多少 → 成型多少」, 不是技术状态罗列。
// 这里锁定三件事:
// 1) 数字来自 GET /api/intel-gate/status + /items, 不出现假数据 (拿不到就显示 —);
// 2) 状态词必须是人话 (待判别 / 已筛除 / 已成型), 界面不暴露 pending/rejected;
// 3) 手动推进后重新拉数据并回显本轮统计。
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, cleanup } from '@testing-library/react';
import { IntelPipelineCard } from './IntelPipelineCard';

const mockFetch = vi.fn();

function jsonResponse(data: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: 'OK',
    json: vi.fn().mockResolvedValue(data),
  } as unknown as Response;
}

const STATUS = {
  version: '0.8.12',
  gate: { pending: 100, allowed: 20, rejected: 5, error: 2, backlog: 30 },
  enrich: { pending: 4, processing: 1, ready: 15, partial: 0, failed: 0 },
};

const ITEMS = {
  version: '0.8.12',
  count: 1,
  items: [
    {
      id: 'h1',
      title: 'CVE-2026-0001 在野利用',
      source: '测试源',
      url: 'https://example.test/a',
      published_at: '2026-12-08T00:00:00Z',
      gate_status: 'allowed',
      gate_verdict: 'allow',
      gate_reason: '漏洞在野利用',
      gate_role_fit: 5,
      gate_topic: '安全',
      enrich_status: 'ready',
      enrich_payload: { title_zh: 'CVE-2026-0001 已被在野利用' },
      enrich_brief: '这是导读正文。',
      enrich_errors: null,
    },
  ],
};

beforeEach(() => {
  vi.stubGlobal('fetch', mockFetch);
  mockFetch.mockReset();
  mockFetch.mockImplementation((url: string, init?: RequestInit) => {
    const u = String(url);
    const method = init?.method || 'GET';
    if (method === 'GET' && u.startsWith('/api/intel-gate/status')) {
      return Promise.resolve(jsonResponse(STATUS));
    }
    if (method === 'GET' && u.startsWith('/api/intel-gate/items')) {
      return Promise.resolve(jsonResponse(ITEMS));
    }
    if (method === 'POST' && u.startsWith('/api/intel-gate/run')) {
      return Promise.resolve(jsonResponse({
        version: '0.8.12',
        gate: { claimed: 10, allowed: 7, rejected: 3, error: 0 },
        enrich: { claimed: 4, ready: 4, partial: 0, failed: 0 },
      }));
    }
    return Promise.reject(new Error(`未预期的请求: ${method} ${u}`));
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('IntelPipelineCard', () => {
  it('展示四段计数与人话状态词', async () => {
    render(<IntelPipelineCard />);
    await waitFor(() => expect(screen.getByTestId('intel-pipeline-card')).toBeTruthy());

    // 已收录 = 100 + 20 + 5 + 2 = 127
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());
    expect(screen.getByText('已收录')).toBeTruthy();
    expect(screen.getByText('已判别')).toBeTruthy();
    expect(screen.getByText('已入选')).toBeTruthy();
    // "已成型" 会出现两次: 阶段标签 + 样例条目的状态胶囊
    expect(screen.getAllByText('已成型').length).toBeGreaterThanOrEqual(1);

    // 技术状态词不得直接暴露给读者
    expect(screen.queryByText(/^pending$/)).toBeNull();
    expect(screen.queryByText(/^rejected$/)).toBeNull();
    // 中文标题优先于英文原文
    expect(screen.getByText('CVE-2026-0001 已被在野利用')).toBeTruthy();
  });

  it('手动推进后回显本轮统计并重新拉取', async () => {
    render(<IntelPipelineCard />);
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());

    const before = mockFetch.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: /立即推进一批/ }));

    await waitFor(() => {
      expect(screen.getByText(/本轮判别 10 条/)).toBeTruthy();
    });
    expect(screen.getByText(/入选 7/)).toBeTruthy();
    expect(screen.getByText(/筛除 3/)).toBeTruthy();
    // 推进后应重新拉状态 (run + 2 次 GET)
    expect(mockFetch.mock.calls.length).toBeGreaterThan(before);
  });

  it('被让行时说明原因, 不显示「本轮判别 0 条」', async () => {
    mockFetch.mockImplementation((url: string, init?: RequestInit) => {
      const u = String(url);
      if ((init?.method || 'GET') === 'POST') {
        return Promise.resolve(jsonResponse({
          version: '0.8.12',
          gate: { claimed: 0, allowed: 0, rejected: 0, error: 0, skipped: 1 },
          enrich: { claimed: 0, ready: 0, partial: 0, failed: 0, skipped: 1 },
        }));
      }
      if (u.startsWith('/api/intel-gate/status')) return Promise.resolve(jsonResponse(STATUS));
      return Promise.resolve(jsonResponse(ITEMS));
    });
    render(<IntelPipelineCard />);
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());

    fireEvent.click(screen.getByRole('button', { name: /立即推进一批/ }));
    await waitFor(() => expect(screen.getByText(/已有批次在运行/)).toBeTruthy());
    expect(screen.queryByText(/本轮判别 0 条/)).toBeNull();
  });

  it('历史存量单列, 不混进「待判别」', async () => {
    render(<IntelPipelineCard />);
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());
    // pending=100 里有 30 条超窗存量 → 待判别 70 · 历史存量 30
    expect(screen.getByText(/待判别 70 · 历史存量 30/)).toBeTruthy();
  });

  it('拿不到数据时显示原因, 不用假数字', async () => {
    mockFetch.mockImplementation(() =>
      Promise.resolve(jsonResponse({ message: '闸门服务未就绪' }, 503)),
    );
    render(<IntelPipelineCard />);
    await waitFor(() => expect(screen.getByRole('alert')).toBeTruthy());
    expect(screen.getByRole('alert').textContent).toContain('闸门服务未就绪');
  });

  it('加载中显示占位 — 而非假零计数; 数据到达后显示真实计数', async () => {
    let resolveStatus: ((r: Response) => void) | undefined;
    mockFetch.mockImplementation((url: string) => {
      if (String(url).startsWith('/api/intel-gate/status')) {
        return new Promise<Response>(resolve => { resolveStatus = resolve; });
      }
      return Promise.resolve(jsonResponse(ITEMS));
    });
    render(<IntelPipelineCard />);
    const card = screen.getByTestId('intel-pipeline-card');
    expect(card.textContent).toContain('加载中…');
    const values = () => [...card.querySelectorAll('.sn-pipeline-stage strong')].map(el => el.textContent);
    expect(values()).toEqual(['—', '—', '—', '—']);
    expect(resolveStatus).toBeTruthy();
    resolveStatus!(jsonResponse(STATUS));
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());
    expect(values()[0]).toBe('127');
  });

  it('加载失败 → 错误信息 + 重试按钮; 重试成功恢复计数', async () => {
    let statusAttempts = 0;
    mockFetch.mockImplementation((url: string) => {
      const u = String(url);
      if (u.startsWith('/api/intel-gate/status')) {
        statusAttempts += 1;
        if (statusAttempts === 1) return Promise.resolve(jsonResponse({ message: '闸门服务未就绪' }, 503));
        return Promise.resolve(jsonResponse(STATUS));
      }
      return Promise.resolve(jsonResponse(ITEMS));
    });
    render(<IntelPipelineCard />);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('闸门服务未就绪');
    const retry = alert.querySelector('button') as HTMLButtonElement;
    expect(retry).toBeTruthy();
    expect(retry.textContent).toContain('重试');
    fireEvent.click(retry);
    await waitFor(() => expect(screen.getByText('127')).toBeTruthy());
    expect(screen.queryByRole('alert')).toBeNull();
    expect(statusAttempts).toBe(2);
  });
});
