/** LicenseCard 组件测试 (v0.11.0 FR-16 许可卡三态 + 离线激活)。 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { activateLicense, fetchLicenseStatus, type LicenseStatus } from '../../api/license';
import { LicenseCard } from './LicenseCard';

vi.mock('../../api/license', () => ({ fetchLicenseStatus: vi.fn(), activateLicense: vi.fn() }));
vi.mock('../../lib/navTrack', () => ({ trackNav: vi.fn() }));

const base: Omit<LicenseStatus, 'state'> = {
  version: 'v1', reason: null, trial_days_left: 9,
  trial_started_at: '2026-12-13T00:00:00+00:00',
  machine_id: 'm-ABCD1234', activated: false, enforced: true,
};

describe('LicenseCard (FR-16)', () => {
  beforeEach(() => vi.clearAllMocks());

  it('trial: 徽标 + 倒计时天数 + 机器指纹可见', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'trial' });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-state-badge')).toHaveTextContent('试用中'));
    expect(screen.getByTestId('license-countdown')).toHaveTextContent('剩余 9 天');
    expect(screen.getByTestId('license-machine-id')).toHaveTextContent('m-ABCD1234');
  });

  it('active: 已激活徽标, 无倒计时', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'active', activated: true });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-state-badge')).toHaveTextContent('已激活'));
    expect(screen.queryByTestId('license-countdown')).not.toBeInTheDocument();
  });

  it('expired: 可解释原因文案 (回拨/试用结束分列)', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'expired', reason: 'clock_rollback', trial_days_left: 0 });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-reason')).toHaveTextContent('时钟回拨'));
  });

  it('expired: license_invalid 带详情后缀仍命中定制文案 (R1 F-D)', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'expired', trial_days_left: 0,
      reason: 'license_invalid: license signature invalid: bad signature' });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-reason')).toHaveTextContent('激活码校验失败'));
  });

  it('expired: 未知 reason 透传原文不吞 (R1 F-D)', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'expired', trial_days_left: 0,
      reason: 'some_future_code' });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-reason')).toHaveTextContent('some_future_code'));
  });

  it('激活成功 → 状态翻转为已激活并清输入', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'trial' });
    vi.mocked(activateLicense).mockResolvedValue({ ...base, state: 'active', activated: true });
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-input')).toBeInTheDocument());
    fireEvent.change(screen.getByTestId('license-input'), { target: { value: 'payload.sig' } });
    fireEvent.click(screen.getByTestId('license-activate-btn'));
    await waitFor(() => expect(screen.getByTestId('license-state-badge')).toHaveTextContent('已激活'));
    expect(screen.getByTestId('license-msg')).toHaveTextContent('激活成功');
    expect((screen.getByTestId('license-input') as HTMLTextAreaElement).value).toBe('');
  });

  it('激活失败 → 展示后端可解释错误, 状态不变', async () => {
    vi.mocked(fetchLicenseStatus).mockResolvedValue({ ...base, state: 'trial' });
    vi.mocked(activateLicense).mockRejectedValue(new Error('激活失败: machine_mismatch'));
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-input')).toBeInTheDocument());
    fireEvent.change(screen.getByTestId('license-input'), { target: { value: 'bad' } });
    fireEvent.click(screen.getByTestId('license-activate-btn'));
    await waitFor(() => expect(screen.getByTestId('license-msg')).toHaveTextContent('machine_mismatch'));
    expect(screen.getByTestId('license-state-badge')).toHaveTextContent('试用中');
  });

  it('读取失败: 诚实错误态不崩溃', async () => {
    vi.mocked(fetchLicenseStatus).mockRejectedValue(new Error('network down'));
    render(<LicenseCard />);
    await waitFor(() => expect(screen.getByTestId('license-card')).toHaveTextContent('许可状态读取失败'));
  });
});
