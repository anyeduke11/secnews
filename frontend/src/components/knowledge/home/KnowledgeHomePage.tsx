/**
 * knowledge/home/KnowledgeHomePage — /knowledge 主页 (V9-B5 / DEV-0473, demo `#page-knowledge`)
 *
 * 结构: pagehead → 知识统计 6 格 → 对象总览条 → 四视图 tab
 * (知识图谱 / 知识体系 / LLM-Wiki / 知识卡片) → 既有工作区入口 (4 领域 + 主路径)。
 * 数据全部真实: hub-stats / graph / concepts / reviews(due+grade)。
 * 本页只在 `/knowledge` index 渲染 (KnowledgePage 内分支); 子路由仍走 KnowledgeLayout。
 */
import { Icon } from '../../../primitives/Icon';
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  getKnowledgeGraph, getKnowledgeHubStats, listKnowledgeConcepts,
  type KnowledgeConcept, type KnowledgeGraphPayload,
} from '../../../api/knowledge';
import { getReviewStats, listDueReviews, type ReviewStats } from '../../../api/action';
import KnowledgeSearchBar from '../../KnowledgeSearchBar';
import { KnowledgeTabs } from '../KnowledgeTabs';
import { LearningLoopPanel } from '../LearningLoopPanel';
import { GraphView } from './GraphView';
import { TaxonomyView } from './TaxonomyView';
import { WikiView, type WikiStats } from './WikiView';
import { CardsView } from './CardsView';
import type { ReviewCardItem } from './homeModel';
import './knowledge-home.css';
import { useTablistNav, tabIdOf, panelIdOf } from '../../../hooks/useTablistNav';

type HubViewKey = 'graph' | 'taxonomy' | 'wiki' | 'cards';

const TABS: { key: HubViewKey; label: string }[] = [
  { key: 'graph', label: '知识图谱' },
  { key: 'taxonomy', label: '知识体系' },
  { key: 'wiki', label: 'LLM-Wiki' },
  { key: 'cards', label: '知识卡片' },
];

// D-5 (DEV-0514): tablist 键盘导航键序
const HUB_TAB_KEYS: HubViewKey[] = TABS.map(t => t.key);

const STAT_KEYS: { key: string; label: string }[] = [
  { key: 'wiki_items', label: '编目条目' },
  { key: 'wiki_chunks', label: 'wiki chunks' },
  { key: 'review_total', label: '复习在册' },
  { key: 'review_due', label: '到期复习' },
  { key: 'queue_pending', label: '队列待处理' },
  { key: 'quality_checked_24h', label: '质量 24h' },
];

const fmt = (v: number | null | undefined): string => (v == null ? '…' : String(v));

/** C-3 (v0.9.0 R2): hub-stats 内容完整性三级 (md 文件字节口径, 与审计 PRD-3 K-1 同源) */
export interface ContentTierCounts {
  full: number | null;
  summary: number | null;
  stub: number | null;
  total: number | null;
  full_ratio: number | null;
}

type HubStats = WikiStats & Partial<Record<string, number | null>> & {
  content_tiers?: ContentTierCounts | null;
};

const pct = (ratio: number | null | undefined): string =>
  ratio == null ? '…' : `${(ratio * 100).toFixed(1)}%`;

export function KnowledgeHomePage() {
  const navigate = useNavigate();
  const [view, setView] = useState<HubViewKey>('graph');
  const onTablistKeyDown = useTablistNav<HubViewKey>({
    keys: HUB_TAB_KEYS,
    active: view,
    onSelect: setView,
    tabId: k => tabIdOf('kb', k),
  });
  const [stats, setStats] = useState<HubStats | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [graph, setGraph] = useState<KnowledgeGraphPayload | null>(null);
  const [graphLoading, setGraphLoading] = useState(true);
  const [graphError, setGraphError] = useState<string | null>(null);
  const [concepts, setConcepts] = useState<KnowledgeConcept[]>([]);
  const [conceptsLoading, setConceptsLoading] = useState(true);
  const [conceptsError, setConceptsError] = useState<string | null>(null);
  const [cards, setCards] = useState<ReviewCardItem[]>([]);
  const [cardsLoading, setCardsLoading] = useState(true);
  const [cardsError, setCardsError] = useState<string | null>(null);
  const [reviewStats, setReviewStats] = useState<ReviewStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const loadCards = useCallback(() => {
    setCardsLoading(true);
    setCardsError(null);
    listDueReviews<ReviewCardItem>(20, { enrich: true })
      .then(res => setCards((Array.isArray(res.items) ? res.items : []).filter(item => item.source_found !== false)))
      .catch(e => setCardsError(e instanceof Error ? e.message : '到期卡片加载失败'))
      .finally(() => setCardsLoading(false));
  }, []);

  useEffect(() => {
    let alive = true;
    getKnowledgeHubStats<WikiStats & Partial<Record<string, number | null>>>()
      .then(s => { if (alive) setStats(s); })
      .catch(e => { if (alive) setError(e instanceof Error ? e.message : '知识统计加载失败'); })
      .finally(() => { if (alive) setStatsLoading(false); });
    getKnowledgeGraph()
      .then(g => { if (alive) { setGraph(g); setGraphError(null); } })
      .catch(e => { if (alive) setGraphError(e instanceof Error ? e.message : '知识图谱加载失败'); })
      .finally(() => { if (alive) setGraphLoading(false); });
    listKnowledgeConcepts<KnowledgeConcept>()
      .then(r => { if (alive) { setConcepts(Array.isArray(r.concepts) ? r.concepts : []); setConceptsError(null); } })
      .catch(e => { if (alive) setConceptsError(e instanceof Error ? e.message : '知识概念加载失败'); })
      .finally(() => { if (alive) setConceptsLoading(false); });
    getReviewStats()
      .then(r => { if (alive) setReviewStats(r.stats ?? null); })
      .catch(() => {});
    loadCards();
    return () => { alive = false; };
  }, [loadCards, reloadKey]);

  /** 评分后: 重拉到期队列 + 复习统计 (hub-stats 的 review_due 不重拉, 下次进入刷新) */
  const afterGrade = useCallback(() => {
    loadCards();
    getReviewStats().then(r => setReviewStats(r.stats ?? null)).catch(() => {});
  }, [loadCards]);

  return (
    <div className="sn-kb" aria-label="知识库">
      {/* pagehead (demo `#page-knowledge` 头部) */}
      <div className="sn-kb-pagehead">
        <div>
          <div className="sn-kb-eyebrow">KNOWLEDGE GRAPH / 03</div>
          <h1>知识库<span className="sn-kb-dot">.</span></h1>
          <p>不是收藏夹，而是会生长、能关联、可复习的个人安全知识体系。</p>
        </div>
        <div className="sn-kb-head-actions">
          <KnowledgeSearchBar />
          <button type="button" className="sn-ghostbtn" onClick={() => navigate('/knowledge/pipeline?step=compile')}>AI 体系化</button>
          <button type="button" className="sn-ghostbtn" onClick={() => navigate('/search')}>联邦检索</button>
          <button type="button" className="sn-primary-btn" onClick={() => navigate('/knowledge/pipeline?step=import')}>新建知识库</button>
        </div>
      </div>

      {error && <p className="sn-kb-error" role="alert">{error}</p>}

      {/* 知识统计 6 格 (demo .kb-stats) — hub-stats 真实聚合 */}
      <div className="sn-kb-stats">
        {STAT_KEYS.map(s => (
          <div key={s.key} className="sn-kb-stat">
            <small>{s.label}</small>
            <strong>{statsLoading ? '…' : fmt((stats as Record<string, number | null> | null)?.[s.key])}</strong>
          </div>
        ))}
      </div>

      {/* C-3 (v0.9.0 R2): 内容完整性三级占比 — full ≥1KB / summary 200B–1KB / stub <200B (仅元数据) */}
      <div
        className="sn-kb-unified"
        data-testid="content-tier-bar"
        title="口径: llm-wiki-2.0/items/*.md 文件字节 (full ≥1024 / summary 200–1023 / stub <200)"
      >
        <span className="sn-kb-us">全文率 <b data-testid="content-full-ratio">{statsLoading ? '…' : pct(stats?.content_tiers?.full_ratio)}</b></span>
        <span className="sn-kb-us">
          全文 <b>{statsLoading ? '…' : fmt(stats?.content_tiers?.full)}</b>
          {' · '}摘要 <b>{statsLoading ? '…' : fmt(stats?.content_tiers?.summary)}</b>
          {' · '}仅元数据 <b>{statsLoading ? '…' : fmt(stats?.content_tiers?.stub)}</b>
        </span>
      </div>

      {/* 对象总览条 (demo .unified-status) */}
      <div className="sn-kb-unified">
        <div className="sn-kb-unified-main">
          <small>当前知识对象模型</small>
          <strong>个人安全知识库</strong>
        </div>
        <span className="sn-kb-us">Wiki <b>{statsLoading ? '…' : fmt(stats?.wiki_items)}</b></span>
        <span className="sn-kb-us">概念 <b>{conceptsLoading ? '…' : concepts.length}</b></span>
        <span className="sn-kb-us">复习在册 <b>{reviewStats ? fmt(reviewStats.total) : '…'}</b></span>
        <span className="sn-kb-us">到期 <b>{reviewStats ? fmt(reviewStats.due) : '…'}</b></span>
        <button type="button" className="sn-ghostbtn" onClick={() => navigate('/')}>去采集资讯</button>
      </div>

      {/* 顶层复习条 (demo .review-info + 开始复习; 真实 due 数) */}
      {reviewStats && reviewStats.due > 0 && (
        <div className="sn-kb-review-strip">
          <div>
            <strong>今天有 {reviewStats.due} 张知识卡等待复习</strong>
            <small>间隔重复 + 主动回忆，让资讯真正变成长久记忆。</small>
          </div>
          <button type="button" className="sn-primary-btn" onClick={() => setView('cards')}>开始复习 <Icon name="arrow-right" size={13} /></button>
        </div>
      )}

      {/* 四视图 tab (demo .hub-tabs) */}
      <div className="sn-kb-tabs" role="tablist" aria-label="知识库视图" onKeyDown={onTablistKeyDown}>
        {TABS.map(t => (
          <button
            key={t.key}
            id={tabIdOf('kb', t.key)}
            type="button"
            role="tab"
            aria-selected={view === t.key}
            aria-controls={panelIdOf('kb', t.key)}
            tabIndex={view === t.key ? 0 : -1}
            className={`sn-kb-tab ${view === t.key ? 'active' : ''}`}
            onClick={() => setView(t.key)}
          >{t.label}</button>
        ))}
      </div>

      <div className="sn-kb-view" role="tabpanel" id={panelIdOf('kb', view)} aria-labelledby={tabIdOf('kb', view)}>
        {view === 'graph' && (
          <GraphView graph={graph} loading={graphLoading} error={graphError} onRetry={() => setReloadKey(k => k + 1)} />
        )}
        {view === 'taxonomy' && (
          <TaxonomyView concepts={concepts} nodes={graph?.nodes ?? []} loading={conceptsLoading} error={conceptsError} onRetry={() => setReloadKey(k => k + 1)} />
        )}
        {view === 'wiki' && <WikiView stats={stats} loading={statsLoading} />}
        {view === 'cards' && (
          <CardsView cards={cards} loading={cardsLoading} loadError={cardsError} onRetry={loadCards} onGraded={afterGrade} />
        )}
      </div>

      {/* FR-13 (v0.11.0 B5): 学习回路面板 — K3 三态 + 回流趋势 + adoption 历史 (挂区块, 不新增入口) */}
      <div style={{ marginTop: 24 }}>
        <LearningLoopPanel days={30} />
      </div>

      {/* 既有工作区入口 (原 KnowledgeLayout 骨架, 功能不因主页重排丢失) */}
      <div className="sn-kb-sechead" style={{ marginTop: 30 }}>
        <h2>工作区入口</h2>
        <span>4 大领域 · 复习 / 深读主路径</span>
      </div>
      <KnowledgeTabs counts={{ process: stats?.wiki_items ?? null }} />
      <div className="sn-kb-paths">
        <button type="button" className="sn-kb-path" onClick={() => navigate('/knowledge/review')}>
          <span className="sn-kb-path-t">复习 · SM-2</span>
          <span className="sn-kb-path-d">按 SM-2 间隔取出到期条目，翻转卡片自评后自动排下一次</span>
          <span className="sn-kb-path-a mono">开始复习 ›</span>
        </button>
        <button type="button" className="sn-kb-path" onClick={() => navigate('/knowledge/library')}>
          <span className="sn-kb-path-t">深度阅读</span>
          <span className="sn-kb-path-d">从编目清单挑一条生成 4 节深读报告，并沉淀注意力记录</span>
          <span className="sn-kb-path-a mono">挑选条目 ›</span>
        </button>
      </div>
    </div>
  );
}

export default KnowledgeHomePage;
