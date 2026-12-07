/**
 * knowledge/home/WikiView — LLM-Wiki 视图 (V9-B5 / DEV-0473, demo `#hub-wiki`)
 *
 * 真实数据: GET /api/knowledge/hub-stats 的 wiki 资产段
 * (wiki_items / wiki_chunks / knowledge_mainline_md / wiki_md_total / mainline_ratio)。
 * **后端无 wiki 页面列表端点** (仅 /api/wiki/read 单文件 + /api/wiki/graph),
 * 故不实现 demo 的 page-list/reader 双栏 (会变成假数据), 改为资产总览 + 既有入口。
 * 登记偏离见 DEV_LOG DEV-0473。
 */
import { Icon } from '../../../primitives/Icon';
import { useNavigate } from 'react-router-dom';
import { ratioText } from './homeModel';

export interface WikiStats {
  wiki_items: number | null;
  wiki_chunks: number | null;
  knowledge_mainline_md: number | null;
  wiki_md_total: number | null;
  mainline_ratio: number | null;
  generated_at?: string;
}

const n = (v: number | null | undefined): string => (v == null ? '…' : String(v));

export function WikiView({ stats, loading }: { stats: WikiStats | null; loading: boolean }) {
  const navigate = useNavigate();

  if (loading) return <p className="sn-kb-empty">正在加载 Wiki 资产…</p>;

  return (
    <div>
      <div className="sn-kb-sechead">
        <h2>LLM-Wiki</h2>
        <span>与知识库绑定 · 真实资产统计</span>
        <button type="button" className="sn-primary-btn" onClick={() => navigate('/knowledge/pipeline?step=compile')}>去编译</button>
      </div>

      <div className="sn-kb-wiki-stats">
        <div className="sn-kb-stat"><small>编目条目</small><strong>{n(stats?.wiki_items)}</strong></div>
        <div className="sn-kb-stat"><small>wiki chunks</small><strong>{n(stats?.wiki_chunks)}</strong></div>
        <div className="sn-kb-stat">
          <small>知识主线占比</small>
          <strong>{ratioText(stats?.mainline_ratio)}</strong>
          <span className="mono">knowledge_ {n(stats?.knowledge_mainline_md)} / md {n(stats?.wiki_md_total)}</span>
        </div>
        <div className="sn-kb-stat"><small>统计时间</small><strong className="mono">{stats?.generated_at?.slice(0, 16).replace('T', ' ') ?? '…'}</strong></div>
      </div>

      <div className="sn-kb-panel">
        <div className="sn-kb-panel-title"><h3>维护工作流</h3><span>Agent 可执行</span></div>
        <div className="sn-kb-pipe">
          <span className="sn-kb-pipe-node">Ingest 原始资料</span><Icon name="arrow-right" size={12} className="sn-kb-pipe-arrow" />
          <span className="sn-kb-pipe-node">Query 引用问答</span><Icon name="arrow-right" size={12} className="sn-kb-pipe-arrow" />
          <span className="sn-kb-pipe-node">Lint 健康检查</span><Icon name="arrow-right" size={12} className="sn-kb-pipe-arrow" />
          <span className="sn-kb-pipe-node">Review 人工晋升</span>
        </div>
        <p className="sn-kb-note">
          每个 Wiki 维护独立 AGENTS.md、raw/、wiki/ 与日志。页面级浏览走编目室与图谱；
          wiki 全文读取端点 (GET /api/wiki/read) 由深读视图消费。
        </p>
      </div>
    </div>
  );
}
