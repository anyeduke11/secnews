/**
 * DailyCockpit — /work 顶部「今日三件事」(v0.10.0 FR-1)
 *
 * 数据: GET /api/v1/workbench/kpi 的 `daily` 字段（后端一列一 SQL）。
 * 诚实状态: 加载失败 role=alert；count=0 显示「无待研判/无已审批行动/暂无到期复查」，
 * 不把「没发生」渲染成绿色 0。三列均带数据源口径，禁止 mock/常量。
 */
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  getWorkbenchKpi,
  type DailyCockpitPayload,
} from '../../../api/workbenchKpi';

type ColumnKey = 'triage' | 'execute' | 'reuse';

const COLUMNS: {
  key: ColumnKey;
  label: string;
  action: string;
  to: string;
  hint: string;
  empty: string;
}[] = [
  {
    key: 'triage', label: '待研判', action: '进入研判队列', to: '/',
    hint: '情报草案待人工确认', empty: '今日无待研判',
  },
  {
    key: 'execute', label: '待执行', action: '查看执行队列', to: '/action',
    hint: '已审批、尚未产生 run', empty: '无已审批行动',
  },
  {
    key: 'reuse', label: '待复用', action: '进入复用面板', to: '/knowledge/v1?due=1',
    hint: '到期复查 / 可复用知识', empty: '暂无到期复查',
  },
];

/** 每列必须显示「最近更新时间」（PRD FR-1）；无效时间戳原样标注 unavailable。 */
export function formatAsOf(asOf: string | undefined): string {
  if (!asOf) return '未返回';
  const ts = new Date(asOf);
  return Number.isNaN(ts.getTime()) ? asOf : ts.toLocaleString('zh-CN');
}

export function DailyCockpit() {
  const navigate = useNavigate();
  const [daily, setDaily] = useState<DailyCockpitPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    getWorkbenchKpi(7)
      .then(res => {
        if (!alive) return;
        setDaily(res.daily ?? null);
        setLoading(false);
      })
      .catch((e: unknown) => {
        if (!alive) return;
        setError(e instanceof Error ? e.message : '今日三件事加载失败');
        setLoading(false);
      });
    return () => { alive = false; };
  }, [reloadTick]);

  if (error) {
    return (
      <div className="sn-panel sn-inline-error" role="alert" data-testid="daily-cockpit-error">
        <span>今日三件事加载失败：{error}</span>
        <button
          type="button"
          className="sn-ghostbtn"
          data-testid="daily-cockpit-retry"
          onClick={() => setReloadTick(t => t + 1)}
        >
          重试
        </button>
      </div>
    );
  }

  return (
    <section className="sn-daily-cockpit" aria-label="今日三件事" data-testid="daily-cockpit">
      {COLUMNS.map(col => {
        const item = daily?.[col.key];
        const count = item?.count ?? null;
        const empty = !loading && count === 0;
        return (
          <article className="sn-cockpit-card" key={col.key} data-testid={`cockpit-${col.key}`}>
            <div className="sn-cockpit-head">
              <span className="sn-eyebrow">{col.label}</span>
              <strong className="sn-cockpit-count">{loading ? '…' : (count ?? '—')}</strong>
            </div>
            <p className="sn-cockpit-empty">
              {loading ? '正在读取…' : empty ? col.empty : col.hint}
            </p>
            <div className="sn-cockpit-why">口径：{item?.source ?? '未返回'}</div>
            <div className="sn-cockpit-asof">更新：{formatAsOf(daily?.as_of)}</div>
            {!loading && (item?.items?.length ?? 0) > 0 && (
              <ul className="sn-cockpit-links" aria-label={`${col.label}对象`}>
                {item!.items!.slice(0, 3).map(obj => (
                  <li key={obj.id}>
                    <button
                      type="button"
                      className="sn-cockpit-link"
                      onClick={() => navigate(obj.url)}
                      title={obj.id}
                    >
                      {obj.title || obj.id}
                    </button>
                  </li>
                ))}
                {count != null && count > 3 && (
                  <li className="sn-cockpit-more">共 {count} 条，显示前 3 条</li>
                )}
              </ul>
            )}
            <button type="button" className="sn-ghostbtn" onClick={() => navigate(col.to)}>
              {col.action}
            </button>
          </article>
        );
      })}
    </section>
  );
}

export default DailyCockpit;
