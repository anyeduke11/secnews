/** OnboardingWizard 组件测试 (v0.11.0 FR-15 首启 5 步向导)。 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { createProfile, listProfiles } from '../../../api/orgProfile';
import { fetchLlmHealth } from '../../../api/llmHealth';
import { getInterests, patchInterests } from '../../../api/settings';
import { ONBOARDING_REOPEN_EVENT, ONBOARDING_STORAGE_KEY } from './onboardingModel';
import { OnboardingWizard } from './OnboardingWizard';

vi.mock('../../../api/orgProfile', () => ({
  listProfiles: vi.fn(),
  createProfile: vi.fn(),
}));
vi.mock('../../../api/llmHealth', () => ({ fetchLlmHealth: vi.fn() }));
vi.mock('../../../api/settings', () => ({
  getInterests: vi.fn(),
  patchInterests: vi.fn(),
}));
vi.mock('../../../lib/navTrack', () => ({ trackNav: vi.fn() }));

const mk = () => render(<MemoryRouter><OnboardingWizard /></MemoryRouter>);

describe('OnboardingWizard (FR-15)', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
    vi.mocked(listProfiles).mockResolvedValue({
      version: 'v1', total: 2,
      items: [
        { id: 'PRESETCLOUDINTERNETPROF222', name: '互联网 / 云服务企业（预置包）', industry: '互联网', status: 'active' },
        { id: 'A'.repeat(26), name: '某自建机构', industry: '金融', status: 'active' },
      ],
    } as never);
    vi.mocked(fetchLlmHealth).mockResolvedValue({
      ok: false,
      providers: {
        deepseek: { stats_7d: { total: 40, failures: 2, success_rate: 0.95 }, routing: { allowed: true } },
        moonshot: { stats_7d: { total: 5, failures: 5, success_rate: 0 }, routing: { allowed: false } },
      },
      degraded_mode: { active: true, available: false, usable_providers: ['deepseek'], registered: null, checked_at: 'x' },
    } as never);
    vi.mocked(getInterests).mockResolvedValue({
      domains: ['incident'], valid_domains: ['incident', 'vuln', 'compliance'], labels: {},
    } as never);
    vi.mocked(patchInterests).mockResolvedValue({ status: 'ok' });
  });

  it('无记录即展示, 第一步为诚实声明 (原文关键词)', () => {
    mk();
    expect(screen.getByTestId('onboarding-wizard')).toBeInTheDocument();
    expect(screen.getByTestId('onboarding-step-welcome')).toBeInTheDocument();
    expect(screen.getByTestId('onboarding-honesty').textContent).toContain('本地运行 ≠ 数据不出域');
  });

  it('已有 done 记录不再展示; 重播事件可重开 (可跳过可重入)', () => {
    localStorage.setItem(ONBOARDING_STORAGE_KEY, JSON.stringify({ outcome: 'done', atStep: 'triage', at: 'x' }));
    const { rerender } = mk();
    expect(screen.queryByTestId('onboarding-wizard')).not.toBeInTheDocument();
    window.dispatchEvent(new Event(ONBOARDING_REOPEN_EVENT));
    rerender(<MemoryRouter><OnboardingWizard /></MemoryRouter>);
    // 事件置 forceOpen — 同一挂载内即重开, rerender 亦不回归隐藏
    expect(screen.queryByTestId('onboarding-wizard')).toBeInTheDocument();
  });

  it('跳过 → 写 skipped 且向导消失', () => {
    mk();
    fireEvent.click(screen.getByTestId('onboarding-skip'));
    expect(screen.queryByTestId('onboarding-wizard')).not.toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem(ONBOARDING_STORAGE_KEY) ?? '{}').outcome).toBe('skipped');
  });

  it('五步走完: 画像步展示预置包, llm 步显示可用 provider, 兴趣步保存勾选项, 末步写 done', async () => {
    mk();
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →②画像
    await waitFor(() => expect(screen.getByTestId('onboarding-profile-PRESETCLOUDINTERNETPROF222')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →③AI 通道
    await waitFor(() => expect(screen.getByTestId('onboarding-llm-status').textContent).toContain('deepseek'));
    expect(screen.getByTestId('onboarding-llm-row-deepseek').textContent).toContain('95% (7日)');
    expect(screen.getByTestId('onboarding-llm-row-moonshot').textContent).toContain('路由已隔离');
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →④兴趣域
    await waitFor(() => expect(screen.getByTestId('onboarding-domain-vuln')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('onboarding-domain-vuln'));
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →⑤引导 (此间 patchInterests 落库)
    await waitFor(() => expect(patchInterests).toHaveBeenCalledWith(['incident', 'vuln']));
    fireEvent.click(screen.getByTestId('onboarding-next'));   // 完成
    await waitFor(() => expect(screen.queryByTestId('onboarding-wizard')).not.toBeInTheDocument());
    const rec = JSON.parse(localStorage.getItem(ONBOARDING_STORAGE_KEY) ?? '{}');
    expect(rec.outcome).toBe('done');
    expect(rec.atStep).toBe('triage');
  });

  it('④ 全不选 → 保存空数组显式清空 (R1 P3-3, 不静默跳过)', async () => {
    mk();
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →②
    await waitFor(() => expect(screen.getByTestId('onboarding-profile-PRESETCLOUDINTERNETPROF222')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →③
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →④
    await waitFor(() => expect(screen.getByTestId('onboarding-domain-incident')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('onboarding-domain-incident'));  // 取消默认勾选项
    fireEvent.click(screen.getByTestId('onboarding-next'));   // →⑤ 此间落库 []
    await waitFor(() => expect(patchInterests).toHaveBeenCalledWith([]));
  });

  it('自建画像 → createProfile 被调 (非 demo 占位)', async () => {
    vi.mocked(createProfile).mockResolvedValue({
      version: 'v1', profile: { id: 'B'.repeat(26), name: '新机构', status: 'active' },
    } as never);
    mk();
    fireEvent.click(screen.getByTestId('onboarding-next'));
    await waitFor(() => expect(screen.getByTestId('onboarding-profile-name')).toBeInTheDocument());
    fireEvent.change(screen.getByTestId('onboarding-profile-name'), { target: { value: '新机构' } });
    fireEvent.click(screen.getByTestId('onboarding-profile-create'));
    await waitFor(() => expect(createProfile).toHaveBeenCalledWith({ name: '新机构', industry: undefined }));
  });
});
