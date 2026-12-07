/**
 * QualityDashboardPage — 校对室 (/quality, Phase 4 DEV-0183)
 *
 * 定位: 资料菜单「质量校对」全貌页 — 门禁统计 + 信息过滤规则。
 * 数据 (全部真实 API):
 *  - GET /api/quality/summary   — 各门禁 24h 统计 (pass/total/avg_deduction)
 *  - GET /api/info-filter/rules — 信息过滤规则清单 (v0.8 P1 已实现, 非占位)
 * 拒绝样本已迁 设置→运维 (2026-10-01): 拒收日志卡在 /settings?cat=ops;
 * /quality/rejection 旧深链重定向到 /settings?cat=ops。
 * 注意: info_filter 为 feature gate (默认开); gate 关闭时规则区降级为
 *  「功能未开启」空态, 不报错。
 */
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { getQualitySummary, listInfoFilterRules } from '../../api/secnews';
import { Stamp } from '../shared/editorial/Stamp';
import { EmptyState } from '../../primitives/EmptyState';
import { PageHeader } from '../../primitives/PageHeader';
import { DataTable, type DataTableColumn } from '../../primitives/DataTable';
import { DevOnly } from '../../primitives/DevOnly';
import '../shared/editorial/pages.css';
import { useTablistNav, tabIdOf, panelIdOf } from '../../hooks/useTablistNav';

interface GateStat {
  pass?: number;
  total?: number;
  avg_deduction?: number;
}

interface QualitySummaryShape {
  summary?: Record<string, GateStat>;
}

interface FilterRule {
  id?: number;
  rule_type?: string;
  match_kind?: string;
  match_value?: string;
  note?: string;
  enabled?: boolean;
}

type TabKey = 'overview';

const TABS: { key: TabKey; label: string }[] = [
  { key: 'overview', label: '校对总览' },
];

// D-5 (DEV-0514): 单 tab 也补全 tablist/tabpanel a11y 关系
const QD_TAB_KEYS: TabKey[] = TABS.map(t => t.key);

export function QualityDashboardPage() {
  const [, setSearchParams] = useSearchParams();
  const tab: TabKey = 'overview';
  const onTablistKeyDown = useTablistNav<TabKey>({
    keys: QD_TAB_KEYS,
    active: tab,
    onSelect: () => {},
    tabId: k => tabIdOf('qd', k),
  });

  const [summary, setSummary] = useState<QualitySummaryShape | null>(null);
  const [rules, setRules] = useState<FilterRule[] | null>(null);
  const [rulesError, setRulesError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getQualitySummary<QualitySummaryShape>().then(d => { if (alive) setSummary(d); }).catch(() => { /* 显示 … */ });
    listInfoFilterRules<FilterRule>()
      .then(d => { if (alive) setRules(d.rules ?? []); })
      .catch(e => {
        if (!alive) return;
        setRules([]);
        setRulesError(e instanceof Error ? e.message : String(e));
      });
    return () => { alive = false; };
  }, [tab]);

  const gates = summary?.summary ? Object.entries(summary.summary) : [];

  /** B14: 信息过滤规则列定义 (类型/匹配/值 mono, 状态, 备注) */
  const ruleColumns: DataTableColumn<FilterRule>[] = [
    { key: 'rule_type', header: '类型', align: 'left', render: r => <span className="mono">{r.rule_type ?? '--'}</span> },
    { key: 'match_kind', header: '匹配', align: 'left', render: r => <span className="mono">{r.match_kind ?? '--'}</span> },
    { key: 'match_value', header: '值', align: 'left', render: r => r.match_value ?? '--' },
    { key: 'enabled', header: '状态', align: 'left', render: r => <span className="mono">{r.enabled === false ? '停用' : '启用'}</span> },
    { key: 'note', header: '备注', align: 'left', render: r => r.note ?? '' },
  ];

  return (
      <div className="ed-wrap">
        <PageHeader
          kicker="PROOFROOM"
          title="校对室"
          description="收录质量的全貌: 门禁通过情况、信息过滤规则、以及被校对拦下的样本。"
        />

        <div className="ed-tabs" role="tablist" aria-label="校对室分区" onKeyDown={onTablistKeyDown}>
          {TABS.map(t => (
            <button
              key={t.key}
              id={tabIdOf('qd', t.key)}
              type="button"
              role="tab"
              aria-selected={tab === t.key}
              aria-controls={panelIdOf('qd', t.key)}
              tabIndex={tab === t.key ? 0 : -1}
              className={`ed-tab${tab === t.key ? ' active' : ''}`}
              onClick={() => setSearchParams({}, { replace: true })}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div role="tabpanel" id={panelIdOf('qd', tab)} aria-labelledby={tabIdOf('qd', tab)}>
        <div className="ed-sechead">
          <span>门禁统计 (24h)</span>
          <DevOnly><span className="ed-note">/api/quality/summary</span></DevOnly>
        </div>
        {gates.length === 0 ? (
          <EmptyState title="暂无门禁统计" description="等待下一轮质量检查写入数据, 或确认后端运行中。" />
        ) : (
          <div className="ed-grid">
            {gates.map(([name, g]) => {
              const total = g.total ?? 0;
              const pass = g.pass ?? 0;
              const rate = total > 0 ? Math.round((pass / total) * 100) : null;
              return (
                <div className="ed-card" key={name}>
                  <span className="t">{name}</span>
                  <span className="v">
                    {rate === null ? '…' : `${rate}%`}
                    <small>{pass}/{total} 通过</small>
                  </span>
                  <span className="d">平均扣分 {typeof g.avg_deduction === 'number' ? g.avg_deduction.toFixed(2) : '--'}</span>
                </div>
              );
            })}
          </div>
        )}

        <div className="ed-sechead">
          <span>信息过滤规则</span>
          <DevOnly><span className="ed-note">/api/info-filter/rules</span></DevOnly>
        </div>
        {rules === null ? (
          <EmptyState title="规则加载中…" />
        ) : rulesError ? (
          <EmptyState title="规则接口不可用" description={`${rulesError} — info_filter 为 feature gate, 关闭时此区不生效。`} />
        ) : rules.length === 0 ? (
          <div style={{ marginBottom: 8 }}>
            <Stamp color="info" variant="hollow">尚无规则 · 全部放行</Stamp>
          </div>
        ) : (
          <DataTable columns={ruleColumns} rows={rules.slice(0, 50)} rowKey={(r, i) => String(r.id ?? i)} stickyHeader={false} caption="信息过滤规则" />
        )}
        </div>
      </div>
  );
}
