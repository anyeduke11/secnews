/**
 * knowledge/home/GraphView — 知识图谱视图 (V9-B5 / DEV-0473, demo `#hub-graph`)
 *
 * 真实数据: GET /api/knowledge/graph (概念同现图谱) + 点击节点 GET /api/knowledge/concepts/{slug}。
 * 布局为确定性环形 (homeModel.ringLayout), 不引第三方力导向库。
 * demo 图例「有卡片概念 / 缺口概念」无真实字段支撑 → 改为「概念 / 关联边」并登记偏离。
 */
import { Icon } from '../../../primitives/Icon';
import { AsyncState } from '../../../primitives/AsyncState';
import { useEffect, useState } from 'react';
import {
  getKnowledgeConceptDetail, type KnowledgeConceptDetail, type KnowledgeGraphPayload,
} from '../../../api/knowledge';
import { ringLayout, visibleEdges } from './homeModel';

export function GraphView({ graph, loading, error, onRetry }: {
  graph: KnowledgeGraphPayload | null;
  loading: boolean;
  error?: string | null;
  onRetry?: () => void;
}) {
  const [activeId, setActiveId] = useState<string | null>(null);
  const [detail, setDetail] = useState<KnowledgeConceptDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    if (!activeId) { setDetail(null); setDetailError(null); return; }
    let alive = true;
    setDetailLoading(true);
    setDetailError(null);
    getKnowledgeConceptDetail(activeId)
      .then(d => { if (alive) setDetail(d); })
      .catch(e => { if (alive) { setDetail(null); setDetailError(e instanceof Error ? e.message : '概念详情加载失败'); } })
      .finally(() => { if (alive) setDetailLoading(false); });
    return () => { alive = false; };
  }, [activeId]);

  if (loading) return <AsyncState status="loading" skeletonRows={4} />;
  if (error) return <AsyncState status="error" errorMessage={error} onRetry={onRetry} />;
  if (!graph || graph.nodes.length === 0) {
    return <p className="sn-kb-empty">图谱暂无数据 — 知识条目完成概念抽取后会出现在这里。</p>;
  }

  const layout = ringLayout(graph.nodes);
  const edges = visibleEdges(graph.edges, layout);
  const activeNode = activeId ? graph.nodes.find(n => n.id === activeId) ?? null : null;

  return (
    <div>
      {/* 知识对象模型 (demo `.map` 精简层: 对象四层 + 供给链) */}
      <div className="sn-kb-map">
        <div className="sn-kb-map-head">
          <h3>个人安全知识库 · 知识图谱</h3>
          <span>知识库 → Wiki → 卡片 → AgentFeed</span>
        </div>
        <div className="sn-kb-object-model">
          <div><b>知识库 / Vault</b>边界、权限与知识范围</div>
          <div><b>Wiki / Structure</b>概念页、实体页与引用</div>
          <div><b>卡片 / Memory</b>问答、掌握度与复习</div>
          <div><b>AgentFeed / Supply</b>Agent 产物与持续供给</div>
        </div>
        <div className="sn-kb-map-flow">
          <div className="sn-kb-map-node"><b>01 · 供给</b>资讯与 Agent 产物采集</div>
          <Icon name="arrow-right" size={13} className="sn-kb-map-arrow" />
          <div className="sn-kb-map-node"><b>02 · 结构化</b>Wiki 蒸馏与维护</div>
          <Icon name="arrow-right" size={13} className="sn-kb-map-arrow" />
          <div className="sn-kb-map-node"><b>03 · 记忆</b>知识卡与复习</div>
          <Icon name="arrow-right" size={13} className="sn-kb-map-arrow" />
          <div className="sn-kb-map-node"><b>04 · 关联</b>跨域概念同现</div>
        </div>
        <p className="sn-kb-map-note">每个知识点保留来源：原始资讯、Wiki 页面或条目引用；跨层关联不会混合原始资料。</p>
      </div>
      <div className="sn-kb-graph-layout">
      <div className="sn-kb-graph-canvas">
        <svg viewBox="0 0 760 520" role="img" aria-label="知识图谱">
          {edges.map((e, i) => {
            const a = layout.get(e.source)!;
            const b = layout.get(e.target)!;
            return (
              <line
                key={`${e.source}-${e.target}-${i}`}
                x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke="var(--sn-line-strong)"
                strokeWidth={e.type === 'federated' ? 1 : 1.6}
                strokeDasharray={e.type === 'federated' ? '4 4' : undefined}
                opacity={0.7}
              />
            );
          })}
          {[...layout.entries()].map(([id, p]) => {
            const node = graph.nodes.find(n => n.id === id)!;
            const active = id === activeId;
            return (
              <g
                key={id}
                role="button"
                tabIndex={0}
                aria-label={`概念 ${node.label}`}
                style={{ cursor: 'pointer' }}
                onClick={() => setActiveId(id)}
                onKeyDown={ev => { if (ev.key === 'Enter' || ev.key === ' ') setActiveId(id); }}
              >
                <circle
                  cx={p.x} cy={p.y} r={p.r}
                  fill={active ? 'var(--sn-lime)' : 'var(--sn-bg-card)'}
                  stroke={active ? 'var(--sn-lime)' : 'var(--sn-mint)'}
                  strokeWidth={active ? 3 : 1.6}
                />
                <text
                  x={p.x} y={p.y + p.r + 13}
                  textAnchor="middle"
                  fontSize={10}
                  fill="var(--sn-ink-2)"
                >{node.label.length > 12 ? `${node.label.slice(0, 12)}…` : node.label}</text>
              </g>
            );
          })}
        </svg>
        <div className="sn-kb-graph-legend">
          <span><i className="dot mint" />概念节点</span>
          <span><i className="dot line" />关联边 (虚线 = 联邦)</span>
          <span>点击节点查看关联 · 数字 = 同现次数</span>
        </div>
      </div>

      <aside className="sn-kb-graph-panel">
        {!activeNode ? (
          <>
            <h3>图谱概览</h3>
            <p>{graph.nodes.length} 个概念 · {graph.edges.length} 条关联边</p>
            <p className="sn-kb-note">点击左侧节点查看概念详情与关联条目。</p>
          </>
        ) : (
          <>
            <h3>{activeNode.label}</h3>
            <p className="sn-kb-meta mono">
              域 {activeNode.domain ?? '—'} · 同现 {activeNode.count} · 来源 {activeNode.wiki}
            </p>
            {detailLoading ? (
              <p className="sn-kb-empty">正在读取概念详情…</p>
            ) : detailError ? (
              <p className="sn-kb-error" role="alert">{detailError}</p>
            ) : detail ? (
              <>
                <p>{detail.items?.length ? `关联 ${detail.items.length} 条知识条目：` : '暂无关联条目。'}</p>
                <ul className="sn-kb-link-list">
                  {(detail.items ?? []).slice(0, 8).map(it => (
                    <li key={it.id}>{it.title}</li>
                  ))}
                </ul>
                {detail.local_wiki_ref && (
                  <p className="sn-kb-meta mono">wiki: {detail.local_wiki_ref}</p>
                )}
              </>
            ) : null}
          </>
        )}
      </aside>
      </div>
    </div>
  );
}
