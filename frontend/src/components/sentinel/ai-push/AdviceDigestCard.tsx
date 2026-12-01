/**
 * AdviceDigestCard — 首屏 AI 推手轨: 最新个性化行动计划卡 (B4 / v0.8.11 spec §4)
 *
 * 数据源 = GET /api/v1/advice?status=draft (B2 既有端点, 空态兜底 → 整卡不渲染,
 * 不打扰主 feed)。点击 → /action 行动队列 (advice 无独立详情路由, 队列入口即详情上下文)。
 * 埋点: card_click → trackNav (spec §7)。样式克制: 与 rail 卡同一 token 体系。
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listAdvice, type AdviceDraft, type AdviceType } from '../../../api/advice';
import { trackNav } from '../../../lib/navTrack';

const TYPE_LABELS: Record<AdviceType, string> = {
  protection: '防护', detection: '检测', emergency: '应急',
};

export function AdviceDigestCard() {
  const [latest, setLatest] = useState<AdviceDraft | null>(null);
  const [rest, setRest] = useState(0);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    let alive = true;
    listAdvice({ status: 'draft', limit: 6 })
      .then(res => {
        if (!alive) return;
        const items = [...(res.items ?? [])].sort(
          (a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''),
        );
        setLatest(items[0] ?? null);
        setRest(Math.max(0, items.length - 1) + (res.counts?.draft ? Math.max(0, res.counts.draft - items.length) : 0));
      })
      .catch(() => { /* fail-soft: 后端未就绪/空 → 卡片缺席 */ });
    return () => { alive = false; };
  }, []);

  if (!latest) return null;
  const headline = latest.body?.items?.[0] ?? `针对情报 ${latest.intel_ref} 的${TYPE_LABELS[latest.advice_type] ?? ''}建议`;

  return (
    <div
      className="border border-[var(--line-1)] rounded-card bg-bg-surface px-4 py-3.5"
      data-testid="advice-digest-card"
    >
      <div className="flex items-center gap-2">
        <span className="text-2xs font-semibold uppercase tracking-widest text-accent">AI 推手 · 行动建议</span>
        <span className="text-2xs px-1.5 py-px rounded-tag bg-bg-elevated text-text-muted">
          {TYPE_LABELS[latest.advice_type] ?? latest.advice_type}
        </span>
        <button
          type="button"
          className="ml-auto text-2xs text-text-muted hover:text-text-primary"
          aria-expanded={open}
          onClick={() => setOpen(v => !v)}
        >
          {open ? '收起' : '展开'}
        </button>
      </div>
      {open && (
        <>
          <p className="mt-1.5 text-sm leading-snug text-text-primary line-clamp-2">{headline}</p>
          <div className="mt-2 flex items-center justify-between text-2xs text-text-muted">
            <span>
              {rest > 0 ? `另有 ${rest} 条待确认` : '当前唯一待确认'}
              {latest.match_score != null ? ` · 匹配 ${Math.round(latest.match_score * 100) / 100}` : ''}
            </span>
            <Link
              to="/action"
              className="text-accent hover:underline"
              onClick={() => trackNav('card_click', {
                target: `advice:${latest.id}`, path: '/action', layer: 'data',
                meta: { advice_type: latest.advice_type },
              })}
            >
              去行动队列 →
            </Link>
          </div>
        </>
      )}
    </div>
  );
}

export default AdviceDigestCard;
