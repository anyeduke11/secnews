/**
 * OnboardingReplayCard — v0.11.0 FR-15 「可重入」入口 (设置 → 个人画像)。
 *
 * 重播 = 派发 ONBOARDING_REOPEN_EVENT (壳内挂载的 OnboardingWizard 监听重开);
 * 不直接清 localStorage — 用户中途跳过向导会自然落新记录, 原完成态不被静默抹除。
 */
import { ONBOARDING_REOPEN_EVENT } from '../sentinel/onboarding/onboardingModel';
import { trackNav } from '../../lib/navTrack';

export function OnboardingReplayCard() {
  const replay = () => {
    trackNav('card_click', { layer: 'settings', target: 'onboarding_replay', meta: { flow: 'onboarding' } });
    window.dispatchEvent(new Event(ONBOARDING_REOPEN_EVENT));
  };
  return (
    <div className="p-4 rounded-lg border" style={{ borderColor: 'var(--line)' }} data-testid="onboarding-replay-card">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>首启引导</div>
          <div className="text-xs mt-1" style={{ color: 'var(--text-muted)', maxWidth: 520 }}>
            5 步向导: 诚实声明 (本地运行 ≠ 数据不出域) → 画像 → AI 通道检测 → 兴趣域 → 首次研判。可随时重播。
          </div>
        </div>
        <button
          type="button"
          onClick={replay}
          data-testid="onboarding-replay-btn"
          className="text-xs px-3 py-1.5 rounded font-medium focus-ring border"
          style={{ borderColor: 'var(--line)', color: 'var(--text-primary)', cursor: 'pointer', background: 'transparent' }}
        >
          重播引导
        </button>
      </div>
    </div>
  );
}
