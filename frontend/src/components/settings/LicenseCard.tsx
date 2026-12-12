/**
 * LicenseCard — v0.11.0 FR-16 许可状态卡 (设置 → 个人画像, D11=a/D12=a+b)。
 *
 * 三态徽标 + 试用倒计时 + 机器指纹 (申请激活码用, 一键复制) +
 * 离线激活码输入。过期态显示可解释原因 (trial_over / clock_rollback /
 * license_expired / …), 不粉饰; 激活走 /api/license/activate 纯本地验签。
 */
import { useCallback, useEffect, useState } from 'react';

import { activateLicense, fetchLicenseStatus, type LicenseStatus } from '../../api/license';
import { getApiErrorMessage } from '../../lib/api';
import { trackNav } from '../../lib/navTrack';

const STATE_BADGE: Record<LicenseStatus['state'], { label: string; color: string }> = {
  trial: { label: '试用中', color: 'var(--color-info)' },
  active: { label: '已激活', color: 'var(--color-success)' },
  expired: { label: '已过期', color: 'var(--color-error)' },
};

const REASON_TEXT: Record<string, string> = {
  trial_over: '14 天全功能试用已结束 — 行动链 / Pi / MCP / 告警处置已锁定, 知识库浏览不受影响。',
  clock_rollback: '检测到系统时钟回拨超过宽限 — 时间不可信, 付费功能暂停; 请校准系统时间后刷新。',
  license_expired: '许可已到期 — 请在 设置 → 个人画像 输入新激活码续期。',
  bad_expiry: '激活码有效期字段无法解析 — 请重新申请激活码。',
  machine_mismatch: '激活码与本机指纹不符 — 换机需重新申请。',
  license_invalid: '激活码校验失败 — 请确认完整粘贴。',
};

// R1 回改 (F-D): 后端 verify 失败分支 reason 形如 "license_invalid: <detail>"
// (可解释细节), 查表取冒号前的 code, 定制文案不再永不命中。
function reasonText(reason: string | null | undefined): string {
  if (!reason) return REASON_TEXT.trial_over;
  const code = reason.split(':', 1)[0].trim();
  return REASON_TEXT[code] ?? `许可失效 (${reason})`;
}

export function LicenseCard() {
  const [status, setStatus] = useState<LicenseStatus | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [blob, setBlob] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const next = await fetchLicenseStatus();
      // 形状校验: state 不在三态表内按读取失败处理, 不猜徽标 (不崩溃契约)
      if (!next || !STATE_BADGE[next.state]) {
        setLoadError('许可状态字段缺失');
        return;
      }
      setStatus(next);
      setLoadError(null);
    } catch (e) {
      setLoadError(getApiErrorMessage(e));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const activate = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const next = await activateLicense(blob.trim());
      setStatus(next);
      setBlob('');
      setMsg('激活成功 — 付费功能已解锁。');
      trackNav('card_click', { layer: 'settings', target: 'license_activate', meta: { flow: 'license' } });
    } catch (e) {
      setMsg(`激活失败: ${getApiErrorMessage(e)}`);
    } finally {
      setBusy(false);
    }
  };

  const copyMachine = () => {
    if (status?.machine_id) void navigator.clipboard?.writeText(status.machine_id);
  };

  if (loadError) {
    return (
      <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--line)' }} data-testid="license-card">
        <div className="text-sm" style={{ color: 'var(--text-muted)' }}>许可状态读取失败: {loadError}</div>
      </div>
    );
  }
  if (!status) return null;

  const badge = STATE_BADGE[status.state];
  return (
    <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--line)' }} data-testid="license-card">
      <div className="flex flex-wrap items-center gap-3">
        <span
          data-testid="license-state-badge"
          className="text-xs px-2 py-0.5 rounded font-medium"
          style={{ background: badge.color, color: 'var(--text-on-success)' }}
        >
          {badge.label}
        </span>
        <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>产品许可</span>
        {status.state === 'trial' && (
          <span className="text-xs" style={{ color: 'var(--text-muted)' }} data-testid="license-countdown">
            剩余 {status.trial_days_left} 天全功能试用
          </span>
        )}
        {!status.enforced && (
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>锁定已关 (HOTSPOT_LICENSE_ENFORCE=0)</span>
        )}
      </div>

      {status.state === 'expired' && (
        <div className="text-xs mt-2" style={{ color: 'var(--text-muted)' }} data-testid="license-reason">
          {reasonText(status.reason)}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 mt-3 text-xs" style={{ color: 'var(--text-muted)' }}>
        <span>本机指纹</span>
        <code data-testid="license-machine-id" className="px-1.5 py-0.5 rounded border" style={{ borderColor: 'var(--line)' }}>
          {status.machine_id ?? '—'}
        </code>
        <button
          type="button"
          onClick={copyMachine}
          data-testid="license-copy-machine"
          className="px-2 py-0.5 rounded border focus-ring"
          style={{ borderColor: 'var(--line)', color: 'var(--text-primary)', background: 'transparent', cursor: 'pointer' }}
        >
          复制
        </button>
        <span>— 申请激活码时提供</span>
      </div>

      <div className="flex flex-wrap items-start gap-2 mt-3">
        <textarea
          value={blob}
          onChange={e => setBlob(e.target.value)}
          data-testid="license-input"
          rows={2}
          placeholder="粘贴离线激活码"
          className="flex-1 min-w-52 text-xs px-2 py-1.5 rounded border"
          style={{ borderColor: 'var(--line)', color: 'var(--text-primary)', background: 'transparent' }}
        />
        <button
          type="button"
          onClick={() => void activate()}
          disabled={busy || !blob.trim()}
          data-testid="license-activate-btn"
          className="text-xs px-3 py-1.5 rounded font-medium focus-ring border"
          style={{ borderColor: 'var(--line)', color: 'var(--text-primary)', background: 'transparent', cursor: 'pointer' }}
        >
          {busy ? '校验中…' : '激活'}
        </button>
      </div>
      {msg && <div className="text-xs mt-2" data-testid="license-msg" style={{ color: 'var(--text-muted)' }}>{msg}</div>}
    </div>
  );
}
