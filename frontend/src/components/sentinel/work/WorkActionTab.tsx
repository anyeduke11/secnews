/**
 * work/WorkActionTab — /work「本周行动」tab (V9-B4 / DEV-0472)
 *
 * 设计源 demo `#work-actions`: 本周行动队列 → 能力验证 (ability-grid) →
 * 最近的能力证据 → handoff → 行动建议 (action-grid)。全部真实数据:
 *  - 本周行动 = GET /api/v1/workflow/slas 的跟踪项 (demo 的本地 regTaskQueue 无真实端点)
 *  - 能力验证四格 = 今日情报 / 知识条目 / 待确认建议 / 到期复习 (真实计数, 非本地打分)
 *  - 最近能力证据 = WorkbenchKpiPanel (GET /api/v1/workbench/kpi 日粒度)
 *  - 行动建议 = GET /api/v1/advice 草稿 (真实建议)
 * 既有 NAV3 能力区块导航卡与已挡条目面板在此 tab 原样保留 (不丢功能)。
 */
import { useNavigate } from 'react-router-dom';
import type { AdviceDraft } from '../../../api/advice';
import type { SlaRow } from '../../../api/workflow';
import { trackNav } from '../../../lib/navTrack';
import { SuppressedItemsPanel } from '../advice/SuppressedItemsPanel';
import { WorkbenchKpiPanel } from '../advice/WorkbenchKpiPanel';
import { adviceDoneRatio } from './workModel';

export interface AbilityCell {
  label: string;
  value: number | null;
  note: string;
  /** 该计数数据源加载中 (占位显示 … 而非 0 / 沉默的 —) */
  loading?: boolean;
  /** 该计数数据源请求失败时的原因 (诚实状态: 不把失败画成 0 或 —— 沉默) */
  error?: string | null;
  /** 失败时的重试入口 (加载上下文/建议) */
  onRetry?: () => void;
}

export interface ActionTabProps {
  advice: AdviceDraft[];
  adviceCounts: Record<string, number> | null;
  adviceLoading?: boolean;
  adviceError?: string | null;
  onRetryAdvice?: () => void;
  slas: SlaRow[];
  slasLoading?: boolean;
  slaError?: string | null;
  onRetrySlas?: () => void;
  ability: AbilityCell[];
  /** 知识库条目总数 (knowledge/items 的 total 不含 since 过滤, 不能当「近 7 日新增」) */
  knowledgeTotal: number | null;
  onGoAction: (adviceId?: string) => void;
}

const ADVICE_TYPE_LABELS: Record<string, string> = {
  protection: '防护', detection: '检测', emergency: '应急',
};

/** 能力区块导航卡定义 (to = 既有路由, 不新增端点) — B4 前既有能力, 原样保留 */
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

export function WorkActionTab(props: ActionTabProps) {
  const navigate = useNavigate();
  const {
    advice, adviceCounts, adviceLoading, adviceError, onRetryAdvice,
    slas, slasLoading, slaError, onRetrySlas, ability, knowledgeTotal, onGoAction,
  } = props;
  const doneRatio = adviceDoneRatio(adviceCounts);
  const adviceRatioKnown = !adviceLoading && !adviceError && adviceCounts !== null;

  const go = (to: string, id: string) => {
    trackNav('card_click', { target: `work_card:${id}`, path: to, layer: 'work' });
    navigate(to);
  };

  return (
    <div className="sn-work-view" data-view="actions">
      {/* 本周行动队列: 真实 SLA 跟踪项 */}
      <div className="sn-panel" style={{ marginBottom: 16 }}>
        <div className="sn-panel-title">
          <h3>本周行动</h3>
          <span className="mono" data-testid="work-sla-count">
            {slasLoading ? '加载中…' : slaError ? '— 项跟踪中' : `${slas.length} 项跟踪中`}
          </span>
        </div>
        {slaError ? (
          <div className="sn-inline-error" role="alert">
            <span>本周行动加载失败：{slaError}</span>
            {onRetrySlas && (
              <button
                type="button"
                className="sn-ghostbtn"
                aria-label="重试加载本周行动（SLA）"
                onClick={onRetrySlas}
              >重试</button>
            )}
          </div>
        ) : slasLoading ? (
          <p className="sn-brief-empty" role="status">正在加载 SLA 队列 …</p>
        ) : slas.length === 0 ? (
          <p className="sn-brief-empty">SLA 队列为空 — 建议升格为 Case 后自动进入跟踪。</p>
        ) : (
          <ul className="sn-task-list">
            {slas.map(s => (
              <li key={s.id} className="sn-task-item">
                <span className={`sn-task-dot ${s.status}`} aria-hidden />
                <div className="sn-task-body">
                  <div className="sn-task-name">{s.title}</div>
                  <div className="sn-task-sub mono">{s.sla_type} · 截止 {s.due_at.slice(0, 10)} · {s.status}</div>
                </div>
                <button type="button" className="sn-ghostbtn" data-testid="work-action-task-brief" onClick={() => go('/action', 'sla')}>去行动</button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* 能力验证: 四个真实计数格 (demo 为本地打分, 已登记偏离) */}
      <section className="sn-next-actions">
        <div className="sn-next-actions-head">
          <div>
            <h2>能力验证</h2>
            <p>用产出物与验证结果记录「我会了」，而不只是「我做过了」。</p>
          </div>
          <button type="button" className="sn-ghostbtn" onClick={() => go('/report', 'report')}>报告</button>
        </div>
        <div className="sn-ability-grid">
          {ability.map(cell => (
            <div
              key={cell.label}
              className="sn-ability"
              data-error={cell.error ? 'true' : undefined}
              data-testid="ability-cell"
              data-ability-label={cell.label}
              aria-busy={cell.loading ? 'true' : undefined}
            >
              <small>{cell.label}</small>
              <strong>{cell.loading ? '…' : cell.value === null ? '—' : cell.value}</strong>
              <div className="sn-meter"><i style={{ width: `${cell.loading ? 0 : Math.min(100, cell.value ?? 0)}%` }} /></div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap' }}>
                <span>{cell.loading ? '加载中…' : cell.error ? `加载失败：${cell.error}` : cell.note}</span>
                {cell.error && cell.onRetry && (
                  <button
                    type="button"
                    className="sn-ghostbtn"
                    data-testid={`ability-retry-${cell.label}`}
                    aria-label={`重试加载${cell.label}`}
                    onClick={cell.onRetry}
                  >重试</button>
                )}
              </div>
            </div>
          ))}
        </div>
        <div className="sn-panel" style={{ marginTop: 14 }}>
          <div className="sn-panel-title">
            <h3>最近的能力证据</h3>
            <span>KPI 日粒度 · 近 7 日</span>
          </div>
          <WorkbenchKpiPanel />
        </div>
      </section>

      <div className="sn-handoff">
        <span><b>下一步：把理解变成能力。</b> 根据当前信号，选择一个适合你的个人行动。</span>
        <button type="button" className="sn-ghostbtn" data-testid="work-action-handoff" onClick={() => go('/action', 'action')}>去行动</button>
      </div>

      {/* 行动建议: 真实 advice 草稿 */}
      <section className="sn-next-actions">
        <div className="sn-next-actions-head">
          <div>
            <h2>行动建议</h2>
            <p>基于当前信号与个人知识缺口生成，可随时调整。</p>
          </div>
          <div className="sn-mini-progress">
            <span data-testid="work-advice-progress">
              {adviceLoading ? '加载中…' : adviceRatioKnown ? `${doneRatio.pct}% 完成` : '— 完成'}
            </span>
            <div className="sn-meter"><i style={{ width: adviceRatioKnown ? `${doneRatio.pct}%` : '0%' }} /></div>
          </div>
        </div>
        {adviceError ? (
          <div className="sn-inline-error" role="alert">
            <span>行动建议加载失败：{adviceError}</span>
            {onRetryAdvice && (
              <button
                type="button"
                className="sn-ghostbtn"
                aria-label="重试加载行动建议"
                onClick={onRetryAdvice}
              >重试</button>
            )}
          </div>
        ) : adviceLoading ? (
          <p className="sn-brief-empty" role="status">正在加载行动建议 …</p>
        ) : advice.length === 0 ? (
          <p className="sn-brief-empty">暂无待确认建议 — 采集到新情报后自动生成。</p>
        ) : (
          <div className="sn-action-grid">
            {advice.map(a => (
              <article key={a.id} className="sn-action-card">
                <div className="sn-action-card-head">
                  <div className="sn-action-icon" aria-hidden>◈</div>
                  <div>
                    <h3>{a.body?.items?.[0] || `建议 #${a.id}`}</h3>
                    <small className="mono">{a.intel_ref} · {a.status}</small>
                  </div>
                </div>
                {a.body?.items && a.body.items.length > 1 && (
                  <div className="sn-action-steps">
                    {a.body.items.slice(1).map((step, i) => <span key={i}>{i + 2}. {step}</span>)}
                  </div>
                )}
                <div className="sn-action-foot">
                  <small>{ADVICE_TYPE_LABELS[a.advice_type] ?? a.advice_type}
                    {a.match_score != null ? ` · match ${a.match_score.toFixed(2)}` : ''}</small>
                  <button type="button" className="sn-primary-btn" data-testid="work-action-primary" onClick={() => onGoAction(a.id)}>去行动</button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* 既有能力区块 (B4 前 /work 正文, 保留不丢功能) */}
      <div className="sn-sec-head" style={{ marginTop: 26 }}>
        <span className="sn-sec-kicker">CAPABILITY / 能力区块</span>
        <span className="sn-sec-meta">
          {knowledgeTotal === null ? '知识库条目 —' : `知识库条目 ${knowledgeTotal} 条`}
        </span>
      </div>
      <div className="wb-cards" role="navigation" aria-label="能力区块导航">
        {CAPABILITY_CARDS.map(c => (
          <a key={c.id} className="wb-card" href={c.to} onClick={e => { e.preventDefault(); go(c.to, c.id); }}>
            <span className="wb-card-title">{c.title}</span>
            <span className="wb-card-desc">{c.desc}</span>
          </a>
        ))}
      </div>

      <SuppressedItemsPanel />
    </div>
  );
}
