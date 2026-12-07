/**
 * KnowledgeLibraryPage — 编目室 (/knowledge/library, Phase 4 建, C1 接真实数据 DEV-0189)
 *
 * 定位: 知识条目的编目清单 = `knowledge_items` 表的镜像视图 (wiki-first 单一事实源, 不建平行表)。
 * 数据 (全部真实 API):
 *  - GET /api/knowledge/items?domain&topic&type&difficulty&limit&offset — 编目行 + total
 *    (后端口径注意: total 仅按 domain 计数, 其余筛选不影响 total — 页脚如实标注「域内」)
 *  - GET /api/knowledge/topics?domain= — 主题下拉选项 (随领域联动)
 * 筛选枚举与 KnowledgeFilters 同源 (DOMAINS/TYPES/DIFFICULTIES, 单一来源导入)。
 * 不做关键词搜索: 端点未暴露 keyword; 全文检索由 /search 与 /api/wiki/search 承载 (DD-4)。
 */
import { Icon } from '../../primitives/Icon';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listKnowledgeItems, listKnowledgeTopics } from '../../api/knowledge';
import { Stamp } from '../shared/editorial/Stamp';
import { DevOnly } from '../../primitives/DevOnly';
import { EmptyState } from '../../primitives/EmptyState';
import { PageHeader } from '../../primitives/PageHeader';
import { DataTable, type DataTableColumn } from '../../primitives/DataTable';
import { DIFFICULTIES, DOMAINS, TYPES } from '../KnowledgeFilters';
import '../shared/editorial/pages.css';

interface LibraryItem {
  id: string;
  title: string;
  source: string;
  domain: string | null;
  type: string | null;
  difficulty: string | null;
  mastery: number | null;
  ingested_at: string;
  /** C-3 (v0.9.0 R2): 内容完整性三级 — stub (仅元数据) 不提供深读入口 */
  content_tier?: 'full' | 'summary' | 'stub' | null;
}

const TIER_LABEL: Record<string, string> = { full: '全文', summary: '摘要', stub: '仅元数据' };

interface LibraryFilters {
  domain: string;
  topic: string;
  type: string;
  difficulty: string;
}

const EMPTY_FILTERS: LibraryFilters = { domain: '', topic: '', type: '', difficulty: '' };
const PAGE_SIZE = 50;

export function KnowledgeLibraryPage() {
  const [filters, setFilters] = useState<LibraryFilters>(EMPTY_FILTERS);
  const [topics, setTopics] = useState<string[]>([]);
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<LibraryItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((f: LibraryFilters, p: number) => {
    return listKnowledgeItems<LibraryItem>({
      domain: f.domain || undefined,
      topic: f.topic || undefined,
      type: f.type || undefined,
      difficulty: f.difficulty || undefined,
      limit: PAGE_SIZE,
      offset: (p - 1) * PAGE_SIZE,
    });
  }, []);

  useEffect(() => {
    let alive = true;
    setError(null);
    load(filters, page)
      .then(d => {
        if (!alive) return;
        setItems(d.items ?? []);
        setTotal(d.total ?? 0);
      })
      .catch(e => {
        if (!alive) return;
        setItems([]);
        setError(e instanceof Error ? e.message : String(e));
      });
    return () => { alive = false; };
  }, [filters, page, load]);

  // 主题下拉随领域联动 (与 KnowledgeFilters 同一端点)
  useEffect(() => {
    if (!filters.domain) {
      setTopics([]);
      return;
    }
    let alive = true;
    listKnowledgeTopics(filters.domain)
      .then(d => { if (alive) setTopics(d.topics || []); })
      .catch(() => { if (alive) setTopics([]); });
    return () => { alive = false; };
  }, [filters.domain]);

  function setFilter(patch: Partial<LibraryFilters>) {
    setFilters(cur => ({ ...cur, ...patch }));
    setPage(1);
  }

  const hasNext = (items?.length ?? 0) >= PAGE_SIZE;

  /** B14: 编目清单列定义 (9 列; 动作列 R-15 深读 + <Icon name="arrow-right" size={11} />行动 Link) */
  const catalogColumns: DataTableColumn<LibraryItem>[] = [
    { key: 'id', header: '条目标识', align: 'left', render: it => <span className="mono">{it.id}</span> },
    { key: 'title', header: '标题', align: 'left', render: it => <span style={{ maxWidth: 360 }} title={it.title}>{it.title}</span> },
    { key: 'domain', header: '领域', align: 'left', render: it => <span className="mono">{it.domain ?? '--'}</span> },
    { key: 'source', header: '来源', align: 'left', render: it => it.source },
    { key: 'type', header: '类型', align: 'left', render: it => <span className="mono">{it.type ?? '--'}</span> },
    { key: 'difficulty', header: '难度', align: 'left', render: it => <span className="mono">{it.difficulty ?? '--'}</span> },
    { key: 'mastery', header: '掌握度', align: 'left', render: it => <span className="mono">{it.mastery ?? 0}/5</span> },
    {
      // C-3: 内容完整性三级标识 (full/summary/stub) — 由后端按 md 文件字节判定
      key: 'content_tier', header: '内容', align: 'left',
      render: it => (
        <span className="mono" data-testid={`tier-${it.id}`} title="full ≥1KB / summary 200B–1KB / stub <200B">
          {it.content_tier ? TIER_LABEL[it.content_tier] : '--'}
        </span>
      ),
    },
    { key: 'ingested', header: '收录时间', align: 'left', render: it => <span className="mono">{(it.ingested_at || '').slice(0, 10) || '--'}</span> },
    {
      key: 'actions',
      header: '动作',
      align: 'left',
      render: it => (
        <div style={{ whiteSpace: 'nowrap' }}>
          {it.content_tier === 'stub' ? (
            // C-3: 「仅元数据」不进深读 — 不给入口, 显式标注原因
            <span
              style={{ fontSize: 11, color: 'var(--text-muted)', marginRight: 10 }}
              title="仅元数据条目 (<200B), 不进入深读"
              data-testid={`no-deep-read-${it.id}`}
            >
              仅元数据
            </span>
          ) : (
            <Link
              to={`/knowledge/deep-read/${encodeURIComponent(it.id)}`}
              style={{ fontSize: 11, color: 'var(--sn-ink-2)', marginRight: 10 }}
              aria-label={`深度阅读 ${it.title}`}
            >
              深读
            </Link>
          )}
          <Link
            to={`/action?source=knowledge&knowledge_id=${encodeURIComponent(it.id)}&title=${encodeURIComponent(it.title)}`}
            style={{ fontSize: 11, color: 'var(--sn-mint)' }}
            data-testid={`knowledge-to-action-${it.id}`}
            aria-label={`将「${it.title}」带入行动`}
          >
            <Icon name="arrow-right" size={11} />行动
          </Link>
        </div>
      ),
    },
  ]

  return (
      <div className="ed-wrap">
        <PageHeader
          kicker="CATALOG ROOM"
          title="编目室"
          description="知识条目的编目清单, 与知识库文件保持同步。领域 / 主题 / 类型 / 难度多维筛选, 掌握度来自你的复习记录。"
          footer={<DevOnly><Stamp color="info" variant="hollow">数据源: /api/knowledge/items (真实端点)</Stamp></DevOnly>}
        />

        {/* 筛选条: 枚举与 KnowledgeFilters 同源 */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 16 }} role="group" aria-label="编目筛选">
          <select className="editorial-input" style={{ width: 150 }} aria-label="领域" value={filters.domain} onChange={e => setFilter({ domain: e.target.value, topic: '' })}>
            <option value="">全部领域</option>
            {DOMAINS.map(d => <option key={d} value={d}>{d}</option>)}
          </select>
          <select className="editorial-input" style={{ width: 160 }} aria-label="主题" value={filters.topic} disabled={topics.length === 0} onChange={e => setFilter({ topic: e.target.value })}>
            <option value="">全部主题</option>
            {topics.map(t => <option key={t} value={t}>{t}</option>)}
          </select>
          <select className="editorial-input" style={{ width: 150 }} aria-label="类型" value={filters.type} onChange={e => setFilter({ type: e.target.value })}>
            <option value="">全部类型</option>
            {TYPES.map(t => <option key={t} value={t}>{t}</option>)}
          </select>
          <select className="editorial-input" style={{ width: 150 }} aria-label="难度" value={filters.difficulty} onChange={e => setFilter({ difficulty: e.target.value })}>
            <option value="">全部难度</option>
            {DIFFICULTIES.map(d => <option key={d} value={d}>{d}</option>)}
          </select>
        </div>

        <div className="ed-sechead">
          <span>编目清单</span>
          <span className="ed-note">域内 {error ? '…' : total} 条 · 本页 {items?.length ?? 0} 条</span>
        </div>
        <DataTable columns={catalogColumns} rows={items ?? []} rowKey={it => it.id} stickyHeader={false} caption="编目清单" />

        {items === null ? (
          <EmptyState title="编目加载中…" />
        ) : error ? (
          <EmptyState
            title="编目清单加载失败"
            description={`${error} — 请确认后端服务运行在 127.0.0.1:8000。`}
          />
        ) : items.length === 0 ? (
          <EmptyState
            title="该筛选条件下暂无编目条目"
            description="条目经采集管线编译后自动入编目; 换个筛选条件或先去知识库导入条目。"
          />
        ) : null}

        {/* 翻页: hasNext 以本页条数判定 (total 为域口径, 不随非 domain 筛选变化 — 如实不装) */}
        {!error && (items?.length ?? 0) > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10, paddingTop: 16 }}>
            <button type="button" className="ed-btn" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>上一页</button>
            <span className="mono" style={{ fontFamily: 'var(--sn-mono)', fontSize: 11, color: 'var(--sn-ink-3)' }} aria-live="polite">
              第 {page} 页 · 本页 {items?.length ?? 0} 条
            </span>
            <button type="button" className="ed-btn" disabled={!hasNext} onClick={() => setPage(p => p + 1)}>下一页</button>
          </div>
        )}
      </div>
  );
}
