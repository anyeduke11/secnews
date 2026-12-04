import { Icon } from '../primitives/Icon';
import React from 'react';
import {
  HotspotItem,
  getCategoryColorVar,
  getCategoryLabel,
  formatRelativeTime,
  plainSummary,
} from '../types';
import { trackInterest } from '../lib/interest';

interface HotspotCardProps {
  item: HotspotItem;
  index: number;
  isFavorited?: boolean;
  onToggleFavorite?: (item: HotspotItem) => void;
}

export function HotspotCard({ item, index, isFavorited = false, onToggleFavorite }: HotspotCardProps) {
  // v1.9 Editorial: 色变量随主题切换; 透明度叠加用 color-mix 替代 hex 拼接
  const color = getCategoryColorVar(item.category);
  const delayClass = `delay-${Math.min(index + 1, 10)}`;

  const handleStarClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    trackInterest(item.id, 'favorite');
    onToggleFavorite?.(item);
  };

  const hasQualityNote = item.quality_flags?.includes('title_replaced');
  const isVerified = item.url_check_status === 'verified' && !hasQualityNote;

  return (
    <article
      className={`card-base animate-fade-in-up ${delayClass} flex flex-col h-full`}
    >
      <div className="flex items-start justify-between gap-2 px-3.5 pt-3 pb-2">
        <span
          className="tag"
          style={{ color }}
        >
          {getCategoryLabel(item.category)}
        </span>
        <span className="text-[11px] shrink-0 font-mono tabular-nums" style={{ color: 'var(--text-muted)' }}>
          {formatRelativeTime(item.published_at)}
        </span>
      </div>

      <div className="px-3.5 pb-2 flex-1">
        <h3 className="text-sm font-semibold leading-snug" style={{ color: 'var(--text-primary)' }}>
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="hover:underline decoration-from-font"
            onClick={() => trackInterest(item.id, 'view')}
            style={{ textDecorationColor: `color-mix(in srgb, ${color} 35%, transparent)`, textUnderlineOffset: '2px' }}
          >
            {item.title}
          </a>
        </h3>
        {item.summary && plainSummary(item.summary) && (
          <p className="text-xs leading-relaxed mt-1.5 line-clamp-2" style={{ color: 'var(--text-secondary)' }}>
            {plainSummary(item.summary)}
          </p>
        )}
      </div>

      <div className="px-3.5 pb-3 flex items-center justify-between gap-2" style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 8 }}>
        <div className="flex flex-wrap items-center gap-1.5">
          {hasQualityNote && (
            <span className="status-icon warning" title="同 URL 存在多条记录, 详情页 <title> 验证后以另一条标题为准">
              !
            </span>
          )}

          {isVerified && (
            <span className="status-icon success" title="URL 已验证">
              <Icon name="check" size={7} />
            </span>
          )}

          {item.source && (
            <span className="text-[10px] font-mono truncate max-w-[100px]" style={{ color: 'var(--text-muted)' }}>
              {item.source}
            </span>
          )}
        </div>

        <button
          onClick={handleStarClick}
          className="shrink-0 p-0.5 rounded-sm transition-colors focus-ring"
          style={{ color: isFavorited ? 'var(--accent)' : 'var(--text-disabled)' }}
          title={isFavorited ? '取消收藏' : '收藏'}
          aria-label={isFavorited ? '取消收藏' : '收藏'}
        >
          <Icon name={isFavorited ? "star-filled" : "star"} size={13} />
        </button>
      </div>
    </article>
  );
}
