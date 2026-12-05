/**
 * FeedStates — 资讯主列的四态面板 (骨架 / 错误 / 空态), B4 从 SentinelHomePage 抽出。
 * 四个分支 (加载/错误/范围内空/关键词空) 共用同一视觉语言, 不再在页面内散落 SVG。
 *
 * D7 收口: 空态/错误态四个分支收敛为单一 FeedPanel (圆环图标 + 标题 + 说明 + 可选 CTA),
 * 同一枚 SVG 只保留一份定义 —— 拆分后每个分支各带一份图标是包体积回弹的主因之一。
 */
import { Icon } from '../../../primitives/Icon';
import type { ReactNode } from 'react';

/** 空态圆环: 星形 (收藏/精选语义) 与 时钟 (时间/加载语义) */
const RING_STAR = (
  <Icon name="star" size={20} />
);
const RING_CLOCK = (
  <Icon name="clock" size={20} />
);
const CTA_REFRESH = (
  <Icon name="refresh-cw" size={14} />
);

/**
 * 统一空态/错误态面板。
 * icon: star=精选/收藏语义, clock=时间/加载语义; cta 省略时只出图标+文案。
 */
export function FeedPanel({ icon, title, desc, cta }: {
  icon: 'star' | 'clock';
  title: string;
  desc: ReactNode;
  cta?: { label: string; onClick: () => void; icon: 'refresh' | 'arrow' };
}) {
  return (
    <div className="empty-panel">
      <div className="empty-ring" aria-hidden="true">{icon === 'star' ? RING_STAR : RING_CLOCK}</div>
      <h3>{title}</h3>
      <p>{desc}</p>
      {cta && (
        <button className="empty-cta" onClick={cta.onClick}>{cta.label}
          {cta.icon === 'refresh' ? CTA_REFRESH : (
            <Icon name="arrow-right" size={14} />
          )}
        </button>
      )}
    </div>
  );
}

export function FeedSkeleton() {
  return (
    <div className="story-top" role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">正在加载资讯</span>
      <div className="skel-line w1" /><div className="skel-line w2" /><div className="skel-line w3" /><div className="skel-line w2" />
    </div>
  );
}

export function FeedErrorPanel({ error, onRetry }: { error: string; onRetry: () => void }) {
  return (
    <FeedPanel
      icon="clock"
      title="数据加载失败"
      desc={`${error} — 请确认后端服务运行在 127.0.0.1:8000。`}
      cta={{ label: '重试', onClick: onRetry, icon: 'refresh' }}
    />
  );
}

export function FeedEmptyPanel({ keyword, collectMinutes, onCollect }: {
  keyword: string;
  collectMinutes: number;
  onCollect: () => void;
}) {
  return (
    <FeedPanel
      icon="star"
      title={keyword ? '没有匹配的条目' : '该范围暂无收录'}
      desc={keyword
        ? `关键词「${keyword}」在当前频道与时间窗内没有命中，换个说法或放宽时间范围试试。`
        : `采集管线每 ${collectMinutes} 分钟自动运行一轮，也可手动触发一轮立即补采。`}
      cta={{ label: '立即采集', onClick: onCollect, icon: 'arrow' }}
    />
  );
}
