/**
 * AiPulseCard — 首屏 AI 推手轨: AI 抽取知识点轻量条 (B4 / v0.8.11 spec §4)
 *
 * 单行克制展示: 今日抽取知识条目数 (GET /api/knowledge/items?since=今日, total 投影)
 * + 最活跃概念 (GET /api/knowledge/concepts, source_items 最多者)。
 * 无数据/失败 → 整条不渲染 (不打扰主 feed)。点击 → /knowledge (埋点 card_click)。
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listKnowledgeConcepts, listKnowledgeItems } from '../../../api/knowledge';
import { trackNav } from '../../../lib/navTrack';

/** GET /api/knowledge/concepts 列表行真实契约 (全站 E2E 2026-12-01 实证):
 *  title + source_items[] — 无 name/item_count (api/knowledge 的 KnowledgeConcept
 *  是 concepts/{slug} 详情口径; WikiItemBrowser 同款本地适配, 勿混用)。 */
type PulseConcept = { slug?: string; title?: string; name?: string; source_items?: unknown[] };

export function AiPulseCard() {
  const [todayCount, setTodayCount] = useState<number | null>(null);
  const [topConcept, setTopConcept] = useState<PulseConcept | null>(null);

  useEffect(() => {
    let alive = true;
    const startOfDay = new Date();
    startOfDay.setHours(0, 0, 0, 0);
    Promise.all([
      listKnowledgeItems({ limit: 1, since: startOfDay.toISOString() }).catch(() => null),
      listKnowledgeConcepts<PulseConcept>().catch(() => null),
    ]).then(([items, concepts]) => {
      if (!alive) return;
      const total = typeof items?.total === 'number'
        ? items.total
        : (Array.isArray(items?.items) ? items.items.length : null);
      if (total !== null) setTodayCount(total);
      if (concepts && Array.isArray(concepts.concepts)) {
        // 无名概念直接跳过, 避免渲染「」空占位 (E2E 缺陷回归点)
        const named = concepts.concepts.filter((c) => (c.title ?? c.name ?? '').trim());
        let best: PulseConcept | null = null;
        for (const c of named) {
          if (!best || (c.source_items?.length ?? 0) > (best.source_items?.length ?? 0)) best = c;
        }
        setTopConcept(best);
      }
    });
    return () => { alive = false; };
  }, []);

  if (todayCount === null && !topConcept) return null;

  return (
    <Link
      to="/knowledge"
      data-testid="ai-pulse-card"
      className="flex items-center gap-2 text-2xs text-text-muted hover:text-text-primary"
      onClick={() => trackNav('card_click', {
        target: topConcept ? `concept:${topConcept.slug}` : 'ai_pulse',
        path: '/knowledge', layer: 'data',
      })}
    >
      <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent" aria-hidden />
      <span>AI 抽取</span>
      <span className="text-text-primary tabular-nums">今日 {todayCount ?? '—'} 条</span>
      {topConcept && (
        <span className="truncate">· 最活跃概念「{topConcept.title ?? topConcept.name}」</span>
      )}
    </Link>
  );
}

export default AiPulseCard;
