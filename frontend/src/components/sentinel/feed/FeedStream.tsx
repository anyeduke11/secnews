/**
 * FeedStream — 资讯流域块: 待读 / 已读。
 * B4 从 SentinelHomePage 抽出; 取数留在页容器, 这里只做渲染。
 *
 * DEV-0484: 精选视图 (FeedPicked) / 深度视图 (FeedDeep) / 告警列表分支 (NewsAlertList)
 * 已随「历史资讯类型清理」删除 — 阅读模式四档与今日闭环进度逻辑重复, owner 裁决保留闭环;
 * 告警判断转后端 AI 执行链 (news_alert_service.run_news_alert_review, 每轮采集自动跑)。
 */
import { HotspotItem } from '../../../types';
import { FlashRow, type FeedRowBinding } from './FeedAtoms';
import { relTime } from './feedModel';

/** 待读 (原 alert 分支已删, 只保留常规待读 + 游标分页) */
export function FeedQueue({ toRead, binding, onOpen, page, totalPages, total, hasMore, loadingPage, itemsCount, latestIngestionCount, latestIngestionAt, onPrev, onNext }: {
  toRead: HotspotItem[];
  binding: FeedRowBinding;
  onOpen: (id: string) => void;
  page: number;
  totalPages: number;
  total: number;
  hasMore: boolean;
  loadingPage: boolean;
  itemsCount: number;
  latestIngestionCount: number;
  latestIngestionAt: string | null;
  onPrev: () => void;
  onNext: () => void;
}) {
  return (
    <section aria-label="待读" data-testid="feed-to-read">
      <div className="flash-head">
        <h2>待读</h2>
        <span className="flash-count num">
          PAGE {page} · {itemsCount} ITEMS
          {latestIngestionCount ? ` · 最近一轮 +${latestIngestionCount}` : ''}
          {latestIngestionAt ? ` · ${relTime(latestIngestionAt)}` : ''}
        </span>
      </div>
      {toRead.length > 0 ? (
        <ul className="flash-list">
          {toRead.map(item => (
            <FlashRow key={item.id} item={item} binding={binding} onOpen={onOpen} />
          ))}
        </ul>
      ) : (
        <div className="empty-panel" data-testid="feed-to-read-empty">
          <p>本页条目均已打开</p>
          <p className="sub">翻到下一页继续，或在上方「已读」回看</p>
        </div>
      )}

      {/* 游标分页控件 */}
      <div className="pagination-row">
        <button
          type="button"
          className="pagination-btn"
          aria-label="上一页"
          disabled={page <= 1 || loadingPage}
          onClick={onPrev}
        >
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><polyline points="15 18 9 12 15 6" /></svg>
          <span>上一页</span>
        </button>
        <span className="page-indicator" aria-live="polite">
          第 <strong>{page}</strong> / {totalPages} 页 · 共 {total} 篇
        </span>
        <button
          type="button"
          className="pagination-btn"
          aria-label="下一页"
          disabled={!hasMore || loadingPage}
          onClick={onNext}
        >
          <span>下一页</span>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><polyline points="9 18 15 12 9 6" /></svg>
        </button>
      </div>
    </section>
  );
}

/** 已读 — 仅本次会话真实打开过的条目, 无数据时整段不渲染 */
export function FeedRead({ items, binding, onOpen }: {
  items: HotspotItem[];
  binding: FeedRowBinding;
  onOpen: (id: string) => void;
}) {
  if (items.length === 0) return null;
  return (
    <section aria-label="已读" data-testid="feed-read">
      <div className="flash-head">
        <h2>已读</h2>
        <span className="flash-count num">{items.length} ITEMS · 本次会话</span>
      </div>
      <ul className="flash-list">
        {items.map(item => (
          <FlashRow key={item.id} item={item} binding={binding} onOpen={onOpen} />
        ))}
      </ul>
    </section>
  );
}
