/**
 * knowledge/home/TaxonomyView — 知识体系视图 (V9-B5 / DEV-0473, demo `#hub-taxonomy`)
 *
 * 真实数据: GET /api/knowledge/concepts (概念清单) + GET /api/knowledge/graph 的 domain 聚合。
 * demo 的「AI 建议新领域」「添加领域」表单无对应后端端点 → 不实现假表单 (登记偏离),
 * 改为「去编目」入口。demo 的 Agent 路径面板同为 mock → 不实现。
 */
import { useNavigate } from 'react-router-dom';
import { AsyncState } from '../../../primitives/AsyncState';
import type { KnowledgeConcept } from '../../../api/knowledge';
import { domainBuckets, type GraphNode } from './homeModel';

export function TaxonomyView({ concepts, nodes, loading, error, onRetry }: {
  concepts: KnowledgeConcept[];
  nodes: GraphNode[];
  loading: boolean;
  error?: string | null;
  onRetry?: () => void;
}) {
  const navigate = useNavigate();
  const buckets = domainBuckets(nodes);
  // 真实契约: title + source_items[] (无 name/item_count), 条目数 = source_items.length
  const top = [...concepts]
    .sort((a, b) => (b.source_items?.length ?? 0) - (a.source_items?.length ?? 0))
    .slice(0, 20);

  if (loading) return <AsyncState status="loading" skeletonRows={4} />;
  if (error) return <AsyncState status="error" errorMessage={error} onRetry={onRetry} />;

  return (
    <div>
      <div className="sn-kb-sechead">
        <h2>领域体系</h2>
        <span>树形领域 · 概念锚定 · 真实计数</span>
        <button type="button" className="sn-ghostbtn" onClick={() => navigate('/knowledge/library')}>去编目挑选</button>
      </div>

      {buckets.length === 0 ? (
        <p className="sn-kb-empty">暂无领域数据 — 图谱节点带 domain 字段后自动聚合。</p>
      ) : (
        <div className="sn-kb-domain-cloud">
          {buckets.map(b => (
            <div key={b.domain} className="sn-kb-domain">
              <small>DOMAIN</small>
              <strong>{b.domain}</strong>
              <span className="mono">{b.nodes} 概念 · {b.items} 同现</span>
            </div>
          ))}
        </div>
      )}

      <table className="sn-kb-table">
        <thead>
          <tr><th>概念</th><th>slug</th><th>条目数</th></tr>
        </thead>
        <tbody>
          {top.map(c => (
            <tr key={c.slug}>
              <td>{c.title}</td>
              <td className="mono">{c.slug}</td>
              <td className="mono">{c.source_items?.length ?? 0}</td>
            </tr>
          ))}
          {top.length === 0 && (
            <tr><td colSpan={3} className="sn-kb-empty">暂无概念 — 条目完成抽取后自动生成。</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
