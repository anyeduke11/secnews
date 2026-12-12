/**
 * WorkbenchKpiPanel — /work「决策 KPI」能力区块 (v0.8.12 B4.1, FR-P1-02 / AC-15)
 *
 * 数据: GET /api/v1/workbench/kpi?days=7 — K1~K5 日粒度, 每格含 value+分子/分母。
 * 口径 (与 B1 harness scripts/ablation_workbench.py 的差异) 由后端 notes 下发,
 * 数字悬停 title 原样透传, 前端不再自造解释文案。
 * 空态 = 窗口内无任何判定痕迹; 错误态 = role=alert 提示条而非白屏。
 * NAV3 硬规则 0: 只作为 /work 区块挂载 (表格+数字, 零图表库), 不新增菜单/壳/路由。
 */
import { useCallback, useEffect, useState } from 'react';
import {
  getWorkbenchKpi,
  type KpiDay,
  type WorkbenchKpiResponse,
} from '../../../api/workbenchKpi';
import { PANEL_SHELL } from '../../v1/panels/panelShell';

const KPI_DAYS = 7;

type MetricKey = 'k1' | 'k2' | 'k3' | 'k4' | 'k5';

interface MetricCol {
  key: MetricKey;
  label: string;
  target: string;
  fmt: (day: KpiDay) => string;
}

const pct = (v: number | null): string =>
  v === null ? '—' : `${(v * 100).toFixed(1)}%`;

const METRICS: MetricCol[] = [
  { key: 'k1', label: 'K1 决策完成率', target: '目标 ≥85%', fmt: d => pct(d.k1.value) },
  { key: 'k2', label: 'K2 建议覆盖率', target: '目标 ≥70%', fmt: d => pct(d.k2.value) },
  { key: 'k3', label: 'K3 可执行度', target: '目标 ≥0.70 · 代理口径', fmt: d => (d.k3.value === null ? '—' : d.k3.value.toFixed(2)) },
  { key: 'k4', label: 'K4 人工干预', target: '目标 ≤0.10 次/条 · 代理口径', fmt: d => (d.k4.value === null ? '—' : `${d.k4.value.toFixed(2)}/条`) },
  { key: 'k5', label: 'K5 阻断可审计', target: '目标 100%', fmt: d => pct(d.k5.value) },
];

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

/** 单元格悬停口径: 数值 = 分子/分母 + 后端 notes 原文 (差异声明随响应透传) */
function cellTitle(day: KpiDay, col: MetricCol, notes: Record<string, string>): string {
  const m = day[col.key] as { value: number | null; numerator: number; denominator: number };
  const extra = col.key === 'k1'
    ? `立项 ${day.k1.case_entries} + AI 阻断 ${day.k1.suppressed_ai_entries}`
    : col.key === 'k3' ? `overall ${day.k3.overall ?? '—'} / with_advice ${day.k3.with_advice ?? '—'}`
    : col.key === 'k4' ? `自动联动剔除 ${day.k4.auto_excluded}`
    : col.key === 'k5' ? `已回转 ${day.k5.reverted_rows}`
    : '';
  return `${col.label} · ${m.numerator}/${m.denominator}${extra ? ` (${extra})` : ''}\n${notes[col.key] ?? ''}`;
}

export function WorkbenchKpiPanel() {
  const [data, setData] = useState<WorkbenchKpiResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getWorkbenchKpi(KPI_DAYS);
      setData(res);
    } catch (e) {
      setData(null);
      setError(errText(e));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const items = Array.isArray(data?.items) ? data.items : [];
  const notes = data?.notes ?? {};
  const hasSample = items.some(it =>
    it.entries_judged > 0 || it.drafts_created > 0 || it.suppressions_created > 0);

  return (
    <section aria-label="决策 KPI (v0.8.12 能力区块)" data-testid="kpi-panel" style={PANEL_SHELL}>
      <header className="flex items-center gap-2 mb-3 flex-wrap">
        <span className="text-xs font-bold uppercase tracking-wider num" style={{ color: 'var(--sn-amber, var(--color-warning))' }}>
          决策 KPI
        </span>
        <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          三内核 + 决策漏斗 · 近 {data?.days ?? KPI_DAYS} 天
        </span>
        <span className="text-xs num ml-auto" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          悬停数字看 分子/分母 与口径
        </span>
      </header>

      {error && (
        <div className="text-sm p-3 rounded mb-2" role="alert" style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--text-primary)' }}>
          决策 KPI 不可用: {error}
        </div>
      )}

      {!data && !error ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>加载中…</div>
      ) : data && !hasSample ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="kpi-empty">
          近 {KPI_DAYS} 天无判定数据 — 情报经建议链路产生条目后, 这里会逐日显示 K1~K5。
        </div>
      ) : data && (
        <>
          {/* D7/W-6: 三内核 (数字与 drill_v3.py / run_receipt_stats 复跑同源) */}
          {data.kernels && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 mb-3" data-testid="kernel-kpis">
              <div className="p-3 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }} data-testid="kernel-k1"
                title={`${data.kernels.k1.source} · 转化 = 近${data.kernels.window_days}日新增知识 ÷ 新增资讯`}>
                <div className="text-xs" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>K1 知识转化率</div>
                <div className="text-lg num font-semibold" style={{ color: 'var(--sn-ink, var(--text-primary))' }}>
                  {pct(data.kernels.k1.value)}
                </div>
                <div className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  溯源率 {pct(data.kernels.k1.trace_rate)} · {data.kernels.k1.numerator}/{data.kernels.k1.denominator}
                </div>
              </div>
              <div className="p-3 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }} data-testid="kernel-k2"
                title={`${data.kernels.k2.source} · 回执 = with_receipt ÷ runs`}>
                <div className="text-xs" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>K2 回执率</div>
                <div className="text-lg num font-semibold" style={{ color: 'var(--sn-ink, var(--text-primary))' }}>
                  {pct(data.kernels.k2.receipt_rate)}
                </div>
                <div className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  自动执行 {data.kernels.k2.auto_run_7d} · 悬挂 {data.kernels.k2.queued_over_24h}
                </div>
              </div>
              <div className="p-3 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }} data-testid="kernel-k3"
                title={`${data.kernels.k3.source} · 最近一次 advice_auto_tick 真生效条数`}>
                <div className="text-xs" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>K3 boost_applied</div>
                {(() => {
                  const k3 = data.kernels!.k3;
                  const missing = k3.runs_with_meta === 0;
                  const applied = k3.latest_boost_applied;
                  return (<>
                    <div
                      className="text-lg num font-semibold"
                      style={{ color: 'var(--sn-ink, var(--text-primary))' }}
                      data-testid="kernel-k3-state"
                      data-state={missing ? 'missing' : applied && applied > 0 ? 'ok' : 'zero'}
                    >
                      {missing ? '未落账' : (applied ?? 0)}
                    </div>
                    <div className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                      {missing
                        ? '等待下一次 advice_auto_tick 落 meta'
                        : applied && applied > 0
                          ? `近 ${data.kernels!.window_days} 天累计 ${k3.sum_boost_applied}`
                          : `最近一次 tick 无 boost · 近 ${data.kernels!.window_days} 天累计 ${k3.sum_boost_applied}`}
                    </div>
                  </>);
                })()}
              </div>
            </div>
          )}
          {/* 旧 K1~K5 日粒度 → 「决策漏斗」折叠 (D7: 同名异义收编) */}
          <details data-testid="funnel-kpi">
            <summary className="text-xs cursor-pointer mb-1" style={{ color: 'var(--sn-ink-2, var(--text-secondary))' }}>
              决策漏斗 · 旧 K1~K5 日粒度 (悬停看分子/分母与口径)
            </summary>
            <table className="w-full text-sm" data-testid="kpi-table">
          <thead>
            <tr style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
              <th className="text-left font-medium py-1 pr-2 text-xs num">日期</th>
              {METRICS.map(col => (
                <th key={col.key} className="text-right font-medium py-1 px-2 text-xs" title={notes[col.key]}>
                  {col.label}
                  <div className="font-normal" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>{col.target}</div>
                </th>
              ))}
              <th className="text-right font-medium py-1 pl-2 text-xs num" title={notes.unit}>判定条目</th>
            </tr>
          </thead>
          <tbody>
            {items.map(day => (
              <tr key={day.date} data-testid="kpi-row" style={{ borderTop: '1px solid var(--sn-line, var(--line))' }}>
                <td className="py-1 pr-2 text-xs num" style={{ color: 'var(--sn-ink-2, var(--text-secondary))' }}>{day.date}</td>
                {METRICS.map(col => (
                  <td
                    key={col.key}
                    className="py-1 px-2 text-right num"
                    style={{ color: 'var(--sn-ink, var(--text-primary))' }}
                    title={cellTitle(day, col, notes)}
                    data-testid={`kpi-${col.key}`}
                  >
                    {col.fmt(day)}
                    <span className="text-xs ml-1" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                      {(day[col.key] as { numerator: number; denominator: number }).denominator > 0
                        ? `${(day[col.key] as { numerator: number }).numerator}/${(day[col.key] as { denominator: number }).denominator}`
                        : ''}
                    </span>
                  </td>
                ))}
                <td className="py-1 pl-2 text-right text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  {day.entries_judged}
                </td>
              </tr>
            ))}
          </tbody>
            </table>
          </details>
        </>
      )}
    </section>
  );
}

export default WorkbenchKpiPanel;
