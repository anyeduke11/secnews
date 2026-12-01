/**
 * AiPushTrack — 首屏 AI 推手轨容器 (B4 / v0.8.11 spec §4)
 *
 * 资讯首页右栏顶部轨道: AiPulseCard (抽取轻量条) + AdviceDigestCard (最新行动计划卡)。
 * 定位 = 推手而非主 feed: 单 rail-mod 区块, 样式克制可折叠;
 * 两块数据均空/未就绪时整轨不渲染 (不打扰)。
 */
import { AdviceDigestCard } from './AdviceDigestCard';
import { AiPulseCard } from './AiPulseCard';

export function AiPushTrack() {
  return (
    <section className="rail-mod" aria-label="AI 推手" data-testid="ai-push-track">
      <h3>
        AI 推手
        <span className="rail-note">知识 · 建议</span>
      </h3>
      <div className="flex flex-col gap-2.5" style={{ marginTop: 8 }}>
        <AiPulseCard />
        <AdviceDigestCard />
      </div>
    </section>
  );
}

export default AiPushTrack;
