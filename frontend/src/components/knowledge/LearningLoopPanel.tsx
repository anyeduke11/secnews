/**
 * LearningLoopPanel — FR-13 学习回路面板 (v0.11.0 B5, 挂 /knowledge 区块不新增入口)
 *
 * 数据源: GET /api/attention/learning-loop (attention_events_service.learning_loop_snapshot)
 * 内容 (PRODUCT_DESIGN §5.2):
 *  - K3 三态卡: 未落账 / 无 boost / 正常 (demo 单列诚实披露, 不计入 real)
 *  - attention 回流趋势: 窗口内日计数条形; 0 行 → 诚实空态 (埋点已接, 待真实使用)
 *  - adoption 历史: 最近 10 条复用回执
 *  - 产出目录/死信现状: digest·sources·summaries·feed 文件数 + kl_dead_letters 待处置
 * 三态 (加载/错误/空) 组件测试 ≥3 —— vitest LearningLoopPanel.test.tsx。
 */
import { useCallback, useEffect, useState } from 'react';
import { getLearningLoop, type LearningLoopSnapshot } from '../../api/knowledge';
import { Icon } from '../../primitives/Icon';

const STATE_COLORS: Record<string, { fg: string; bg: string }> = {
  not_recorded: { fg: 'var(--text-muted)', bg: 'color-mix(in srgb, var(--text-muted) 12%, transparent)' },
  no_boost: { fg: 'var(--color-warning, #b45309)', bg: 'color-mix(in srgb, var(--color-warning, #b45309) 12%, transparent)' },
  normal: { fg: 'var(--color-success)', bg: 'color-mix(in srgb, var(--color-success) 12%, transparent)' },
};

const cardStyle: React.CSSProperties = {
  backgroundColor: 'var(--bg-elevated)',
  border: '1px solid var(--border-color)',
};

/** 归一化: 后端缺字段 / 测试桩返回 {} 时不崩, 视为诚实空态 */
function normalize(snap: LearningLoopSnapshot | null | undefined) {
  const s = (snap ?? {}) as Partial<LearningLoopSnapshot>;
  const att = s.attention ?? {
    window_days: 0, total_events: 0, active_days: 0, first_event_at: null,
    last_event_at: null, by_type: {}, daily: [],
  };
  const k3 = s.k3 ?? {
    state: 'not_recorded', state_label: '未落账',
    adoptions: { total: 0, real: 0, demo: 0, by_decision: {} },
    recent: [],
    boost: { latest_boost_applied: null, sum_boost_applied: 0, runs_with_meta: 0, last_run_at: null, source: '' },
  };
  const dl = s.dead_letters ?? { total: 0, unresolved: 0, last_created_at: null };
  return { att, k3, dl, dirs: s.output_dirs ?? {} };
}

export function LearningLoopPanel({ days = 30 }: { days?: number }) {
  const [snap, setSnap] = useState<LearningLoopSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    getLearningLoop(days)
      .then(setSnap)
      .catch(e => setError(e instanceof Error ? e.message : '学习回路数据加载失败'))
      .finally(() => setLoading(false));
  }, [days]);

  useEffect(() => { load(); }, [load]);

  if (loading) {
    return (
      <section
        data-testid="learning-loop-panel"
        data-learning-loop="loading"
        role="status"
        aria-live="polite"
        aria-busy="true"
        className="rounded-[var(--radius-md)] p-4 animate-shimmer"
        style={cardStyle}
      >
        <span className="sr-only">正在加载学习回路数据</span>
        <div className="h-3 w-24 mb-3" style={{ backgroundColor: 'var(--border-color)', borderRadius: 'var(--radius-sm)' }} />
        <div className="h-24" style={{ backgroundColor: 'var(--border-subtle)', borderRadius: 'var(--radius-sm)' }} />
      </section>
    );
  }

  if (error) {
    return (
      <section
        data-testid="learning-loop-panel"
        data-learning-loop="error"
        className="rounded-[var(--radius-md)] p-4 text-center"
        style={cardStyle}
      >
        <div className="flex items-center justify-center gap-2 mb-2" style={{ color: 'var(--color-error)' }}>
          <Icon name="alert-circle" size={16} />
          <span className="text-sm font-semibold">学习回路加载失败</span>
        </div>
        <p className="text-xs mb-3" style={{ color: 'var(--text-secondary)' }}>{error}</p>
        <button type="button" data-testid="learning-loop-retry" className="px-3 py-1.5 text-xs rounded-[var(--radius-sm)]" style={cardStyle} onClick={load}>
          重试
        </button>
      </section>
    );
  }

  const { att, k3, dl, dirs } = normalize(snap);
  const maxDaily = Math.max(1, ...att.daily.map(d => d.count));
  const stateColor = STATE_COLORS[k3.state] ?? STATE_COLORS.not_recorded;
  const noData = att.total_events === 0 && k3.adoptions.total === 0;

  return (
    <section
      data-testid="learning-loop-panel"
      data-learning-loop={noData ? 'empty' : 'ready'}
      className="rounded-[var(--radius-md)] p-4"
      style={cardStyle}
      aria-label="学习回路"
    >
      {/* 头部: 标题 + K3 三态徽标 + demo 诚实披露 */}
      <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
        <h3 className="text-sm font-bold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
          <Icon name="activity" size={14} />
          学习回路
        </h3>
        <div className="flex items-center gap-2">
          <span
            data-testid="learning-loop-k3-state"
            className="text-meta font-mono px-2 py-0.5 rounded-[var(--radius-sm)]"
            style={{ color: stateColor.fg, backgroundColor: stateColor.bg, border: `1px solid ${stateColor.bg}` }}
          >
            K3 · {k3.state_label}
          </span>
          {k3.adoptions.demo > 0 && (
            <span className="text-meta" style={{ color: 'var(--text-muted)' }} title="v1_knowledge_adoptions 中 demo_user 记录不计入真实采用">
              含 {k3.adoptions.demo} 条演示数据
            </span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {/* 回流趋势 */}
        <div data-testid="learning-loop-trend">
          <div className="flex items-baseline justify-between mb-1.5">
            <small className="text-meta" style={{ color: 'var(--text-muted)' }}>注意力回流趋势（{att.window_days || days} 日）</small>
            <b className="text-xs" style={{ color: 'var(--text-secondary)' }}>{att.total_events} 事件 · {att.active_days} 活跃日</b>
          </div>
          {att.total_events === 0 ? (
            <p data-testid="learning-loop-trend-empty" className="text-xs py-3" style={{ color: 'var(--text-muted)' }}>
              回流尚未发生——复习卡与深读页已接埋点，产生 view/dwell 事件后这里会自动填充。
            </p>
          ) : (
            <div className="flex items-end gap-1 h-16" role="img" aria-label={`近 ${att.daily.length} 天回流柱状图`}>
              {att.daily.map(d => (
                <div
                  key={d.date}
                  className="flex-1 rounded-t-[2px]"
                  title={`${d.date}：${d.count} 事件`}
                  style={{ height: `${Math.max(8, (d.count / maxDaily) * 100)}%`, backgroundColor: 'var(--accent)', opacity: 0.75 }}
                />
              ))}
            </div>
          )}
        </div>

        {/* adoption 历史 */}
        <div data-testid="learning-loop-adoptions">
          <div className="flex items-baseline justify-between mb-1.5">
            <small className="text-meta" style={{ color: 'var(--text-muted)' }}>复用回执（adoption 历史）</small>
            <b className="text-xs" style={{ color: 'var(--text-secondary)' }}>{k3.adoptions.real} 条真实 / {k3.adoptions.total} 条在册</b>
          </div>
          {k3.recent.length === 0 ? (
            <p className="text-xs py-3" style={{ color: 'var(--text-muted)' }}>尚无复用回执——run 采用知识后在此留痕。</p>
          ) : (
            <ul className="space-y-1 max-h-24 overflow-auto">
              {k3.recent.map(a => (
                <li key={`${a.knowledge_id}-${a.case_id}`} className="text-xs flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
                  <span className="truncate flex-1" title={a.knowledge_title ?? a.knowledge_id}>
                    {a.knowledge_title ?? a.knowledge_id}
                  </span>
                  <span className="font-mono text-meta">{a.decision}</span>
                  {a.outcome && <span className="font-mono text-meta">{a.outcome}</span>}
                  <span className="text-meta" style={{ color: 'var(--text-muted)' }}>{(a.adopted_at ?? '').slice(0, 10)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* 底部现状条: boost 落账 + 死信 + 产出目录 (诚实数字) */}
      <div
        data-testid="learning-loop-statusbar"
        className="mt-3 pt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-meta"
        style={{ borderTop: '1px solid var(--border-color)', color: 'var(--text-muted)' }}
      >
        <span title={k3.boost.source}>窗口 boost 落账 <b style={{ color: 'var(--text-secondary)' }}>{k3.boost.sum_boost_applied}</b></span>
        <span>死信待处置 <b style={{ color: 'var(--text-secondary)' }}>{dl.unresolved}/{dl.total}</b></span>
        {(['digest', 'sources', 'summaries', 'feed'] as const).map(name => {
          const d = dirs[name];
          return (
            <span key={name} title={d?.newest ? `最新: ${d.newest}` : '空目录'}>
              {name}/ <b style={{ color: 'var(--text-secondary)' }}>{d ? d.files : '—'}</b>
            </span>
          );
        })}
      </div>
    </section>
  );
}

export default LearningLoopPanel;
