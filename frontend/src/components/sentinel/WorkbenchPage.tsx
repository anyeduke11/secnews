/**
 * WorkbenchPage — /work 工作台落地页 (B4 / v0.8.11 NAV3 新增)
 *
 * 三菜单合并 (R4) 后知识域 + 行动域的聚合入口, 只合并导航层不动路由树:
 *  - 能力区块导航卡: 原 knowledge/action 域直达链接 (旧路径全部保留)
 *  - 近期建议摘要: GET /api/advice draft (空态兜底, 点击 → /action)
 *  - 增量摘要: 近 7 日新增知识条目数 (GET /api/knowledge/items since 投影)
 * 复用既有面板端点, 零新增 API; 埋点 card_click 走 trackNav (spec §7)。
 */
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { listAdvice, type AdviceDraft } from '../../api/advice';
import { listKnowledgeItems } from '../../api/knowledge';
import { SuppressedItemsPanel } from './advice/SuppressedItemsPanel';
import { WorkbenchKpiPanel } from './advice/WorkbenchKpiPanel';
import { trackNav } from '../../lib/navTrack';
import { SentinelShell } from '../../shell/AppShell';
import './sentinel.css';

const ADVICE_TYPE_LABELS: Record<string, string> = {
  protection: '防护', detection: '检测', emergency: '应急',
};

/** 能力区块导航卡定义 (to = 既有路由, 不新增端点) */
const CAPABILITY_CARDS: { id: string; title: string; desc: string; to: string }[] = [
  { id: 'knowledge', title: '知识库', desc: '条目 · 前厅 · 编目 · 复习', to: '/knowledge' },
  { id: 'graph', title: '图谱', desc: '概念图 · 实体关系 · 合规矩阵', to: '/knowledge/graph' },
  { id: 'search', title: '检索', desc: 'FTS5 全文 · 语义 · 向量', to: '/search' },
  { id: 'action', title: '行动队列', desc: '审批 · 案件 · 建议 · 判读', to: '/action' },
  { id: 'overview', title: '执行总览', desc: '工作流漏斗 · SLA · 验收', to: '/action/overview' },
  { id: 'console', title: '指挥台', desc: '四段执行 · 副驾 · 复习栈', to: '/action/console' },
  { id: 'events', title: '通稿审核', desc: 'AI 生成通稿 · 人审闭环', to: '/action/events' },
  { id: 'report', title: '报告', desc: '日报 · 周报 · 月报', to: '/report' },
  { id: 'quality', title: '质量校对', desc: '信噪比看板 · 误判样本回写', to: '/quality' },
  { id: 'analytics', title: '发行统计', desc: '分发效能 · 渠道漏斗', to: '/secnews/analytics' },
];

export function WorkbenchPage() {
  const navigate = useNavigate();
  const [advice, setAdvice] = useState<AdviceDraft[]>([]);
  const [adviceCounts, setAdviceCounts] = useState<Record<string, number> | null>(null);
  const [weekItems, setWeekItems] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    const since7d = new Date(Date.now() - 7 * 86400_000).toISOString();
    Promise.all([
      listAdvice({ status: 'draft', limit: 5 }).catch(() => null),
      listKnowledgeItems({ limit: 1, since: since7d }).catch(() => null),
    ]).then(([ad, ki]) => {
      if (!alive) return;
      if (ad) {
        setAdvice(Array.isArray(ad.items) ? ad.items : []);
        setAdviceCounts(ad.counts ?? null);
      }
      if (ki) setWeekItems(ki.total ?? 0);
      setLoading(false);
    });
    return () => { alive = false; };
  }, []);

  const go = (to: string, id: string) => {
    trackNav('card_click', { target: `work_card:${id}`, path: to, layer: 'work' });
    navigate(to);
  };

  return (
    <SentinelShell layer="work">
      <section className="ac-scr" aria-label="工作台">
        <div className="sec-head">
          <span className="sec-kicker">WORKSTATION / 工作台</span>
          <h2 className="sec-title">知识 · 行动 · 产出</h2>
          <span className="sec-meta">
            {weekItems === null ? '近 7 日增量 —' : `近 7 日新增知识 ${weekItems} 条`}
            {adviceCounts ? ` · 待确认建议 ${adviceCounts.draft ?? 0}` : ''}
          </span>
        </div>

        {/* 能力区块导航卡: 原 knowledge/action 域聚合入口 */}
        <div className="wb-cards" role="navigation" aria-label="能力区块导航">
          {CAPABILITY_CARDS.map(c => (
            <a
              key={c.id}
              className="wb-card"
              href={c.to}
              onClick={e => { e.preventDefault(); go(c.to, c.id); }}
            >
              <span className="wb-card-title">{c.title}</span>
              <span className="wb-card-desc">{c.desc}</span>
            </a>
          ))}
        </div>

        {/* 近期建议摘要 (空态兜底: 后端 advice 列表可为空) */}
        <div className="sec-head" style={{ marginTop: 22 }}>
          <span className="sec-kicker">ADVICE / 近期行动建议</span>
        </div>
        {loading ? (
          <p className="wb-empty">正在加载建议…</p>
        ) : advice.length === 0 ? (
          <p className="wb-empty">暂无待确认建议 — 采集到新情报后自动生成。</p>
        ) : (
          <ul className="wb-advice">
            {advice.map(a => (
              <li key={a.id}>
                <Link
                  to="/action"
                  onClick={() => trackNav('card_click', {
                    target: `advice:${a.id}`, path: '/action', layer: 'work',
                    meta: { advice_type: a.advice_type },
                  })}
                >
                  <span className="wb-advice-type">{ADVICE_TYPE_LABELS[a.advice_type] ?? a.advice_type}</span>
                  <span className="wb-advice-title">{a.body?.items?.[0] || `建议 #${a.id}`}</span>
                  {a.match_score != null && <span className="wb-advice-score">{a.match_score.toFixed(2)}</span>}
                </Link>
              </li>
            ))}
          </ul>
        )}

        {/* v0.8.12 B4.1 能力区块: 决策 KPI K1~K5 日粒度 (FR-P1-02 / AC-15) */}
        <WorkbenchKpiPanel />

        {/* v0.8.12 B3 能力区块: 已挡条目 (FR-P0-03 / AC-06, NAV3 区块不新增菜单) */}
        <SuppressedItemsPanel />
      </section>
    </SentinelShell>
  );
}

export default WorkbenchPage;
