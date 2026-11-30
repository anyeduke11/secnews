/**
 * v0.8.10 P5 工作流总览面板 — 挂 /action (Q5=A, 可折叠, 每个菜单 ≤2 区块)。
 *
 * 数据契约对齐 backend/api/workflow_api.py:
 *   - 漏斗: 三段转化率 (资讯→情报 / 情报→知识或建议 / 建议→Case)
 *   - 积压: 四组在途 (待确认情报 / 待升格建议 / 开放 Case / 运行中 Run)
 *   - SLA: 三类 (漏洞修复 / 合规义务 / 建议时限) + 状态汇总
 *   - 日报: 最新一期 Watchdog 简报表摘要 + 生成/回填入口
 *
 * 四态: loading / error / empty / data。默认折叠, 首次展开才触发加载。
 */
import { useCallback, useState, type CSSProperties } from 'react';
import {
  backfillWorkflowBriefs,
  evaluateWorkflowSlas,
  generateWorkflowBrief,
  getWorkflowBacklog,
  getWorkflowFunnel,
  listWorkflowBriefs,
  listWorkflowSlas,
  syncWorkflowSlas,
  type SlaListResponse,
  type SlaStatus,
  type SlaType,
  type WorkflowBacklog,
  type WorkflowBrief,
  type WorkflowFunnel,
} from '../../../api/workflow';
import { PANEL_SHELL } from '../../v1/panels/panelShell';

const SLA_TYPE_LABEL: Record<SlaType, string> = {
  vuln_fix: '漏洞修复',
  obligation_deadline: '合规义务',
  advice_due: '建议时限',
};

const SLA_STATUS_LABEL: Record<SlaStatus, string> = {
  active: '进行中',
  reminded: '已提醒',
  overdue: '已逾期',
  closed: '已关闭',
};

const BACKLOG_LABEL: Record<string, string> = {
  pending_intel: '待确认情报',
  pending_advice: '待升格建议',
  open_cases: '开放 Case',
  running_runs: '运行中 Run',
};

function pct(rate: number | null): string {
  return rate === null ? '—' : `${(rate * 100).toFixed(1)}%`;
}

function age(hours: number | null): string {
  if (hours === null) return '—';
  return hours >= 24 ? `${(hours / 24).toFixed(1)}天` : `${hours.toFixed(1)}小时`;
}

export function WorkflowOverviewPanel() {
  const [expanded, setExpanded] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [funnel, setFunnel] = useState<WorkflowFunnel | null>(null);
  const [backlog, setBacklog] = useState<WorkflowBacklog | null>(null);
  const [slas, setSlas] = useState<SlaListResponse | null>(null);
  const [briefs, setBriefs] = useState<WorkflowBrief[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [f, b, s, br] = await Promise.all([
        getWorkflowFunnel(),
        getWorkflowBacklog(),
        listWorkflowSlas({ limit: 200 }),
        listWorkflowBriefs(5),
      ]);
      setFunnel(f);
      setBacklog(b);
      setSlas(s);
      setBriefs(br.items ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  const onToggle = () => {
    const next = !expanded;
    setExpanded(next);
    if (next && funnel === null && !loading) void load();
  };

  const runAction = async (fn: () => Promise<string>) => {
    if (busy) return;
    setBusy(true);
    setStatus(null);
    setError(null);
    try {
      const message = await fn();
      setStatus(message);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const slaOverdue = slas?.summary?.overdue ?? 0;
  const latestBrief = briefs[0];
  const isEmpty =
    funnel !== null &&
    latestBrief === undefined &&
    (backlog?.total_in_flight ?? 0) === 0 &&
    (slas?.items.length ?? 0) === 0 &&
    (funnel.stages.every(stage => stage.denominator === 0) ?? true);

  return (
    <section data-testid="workflow-overview-panel" style={PANEL_SHELL}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <button
          type="button"
          data-testid="workflow-toggle"
          aria-expanded={expanded}
          onClick={onToggle}
          style={{
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            padding: 0,
            color: 'var(--text-primary)',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          {expanded ? '▾' : '▸'} 工作流总览
        </button>
        {backlog && (
          <span data-testid="workflow-summary" style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            在途 {backlog.total_in_flight} · SLA 逾期 {slaOverdue}
          </span>
        )}
      </div>

      {expanded && (
        <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 10 }}>
          {loading && <div data-testid="workflow-loading" style={{ fontSize: 12 }}>加载中…</div>}

          {error && (
            <div data-testid="workflow-error" role="alert" style={{ fontSize: 12, color: 'var(--color-error)' }}>
              加载失败：{error}
            </div>
          )}

          {!loading && !error && isEmpty && (
            <div data-testid="workflow-empty" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              暂无工作流数据，可先同步 SLA 或生成日报。
            </div>
          )}

          {funnel && (
            <div data-testid="workflow-funnel">
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>链路漏斗（{funnel.window_days} 天）</div>
              {funnel.stages.map(stage => (
                <div key={`${stage.from}-${stage.to}`} data-testid="funnel-stage" style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                  {stage.label}：{pct(stage.rate)}（{stage.numerator}/{stage.denominator}）
                </div>
              ))}
            </div>
          )}

          {backlog && (
            <div data-testid="workflow-backlog">
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>在途积压</div>
              {backlog.items.map(group => (
                <div key={group.key} data-testid="backlog-group" style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                  {BACKLOG_LABEL[group.key] ?? group.key}：{group.count} 条（最久 {age(group.oldest_age_hours)}）
                </div>
              ))}
            </div>
          )}

          {slas && (
            <div data-testid="workflow-sla">
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                SLA（逾期 {slaOverdue} / 共 {slas.items.length}）
              </div>
              {slas.items.slice(0, 5).map(sla => (
                <div key={sla.id} data-testid="sla-row" style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                  [{SLA_TYPE_LABEL[sla.sla_type] ?? sla.sla_type}] {sla.title} · {SLA_STATUS_LABEL[sla.status] ?? sla.status} · 截止 {sla.due_at.slice(0, 10)}
                </div>
              ))}
              {slas.items.length === 0 && (
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>暂无 SLA 跟踪项</div>
              )}
            </div>
          )}

          {latestBrief && (
            <div data-testid="workflow-brief">
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>
                最新日报 · 第 {latestBrief.period_no} 期（{latestBrief.brief_date}）
              </div>
              <pre style={{ margin: 0, fontSize: 11, whiteSpace: 'pre-wrap', color: 'var(--text-secondary)', maxHeight: 160, overflow: 'auto' }}>
                {latestBrief.body_md}
              </pre>
            </div>
          )}

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            <button
              type="button"
              data-testid="workflow-sync-sla"
              disabled={busy}
              onClick={() => runAction(async () => {
                const r = await syncWorkflowSlas();
                return `SLA 重算完成：新增 ${r.created} / 更新 ${r.updated}`;
              })}
              style={BUTTON}
            >
              重算 SLA
            </button>
            <button
              type="button"
              data-testid="workflow-evaluate-sla"
              disabled={busy}
              onClick={() => runAction(async () => {
                const r = await evaluateWorkflowSlas();
                return `SLA 评估完成：逾期 ${r.overdue} / 提醒 ${r.reminded}`;
              })}
              style={BUTTON}
            >
              评估逾期
            </button>
            <button
              type="button"
              data-testid="workflow-generate-brief"
              disabled={busy}
              onClick={() => runAction(async () => {
                const r = await generateWorkflowBrief();
                return `已生成第 ${r.brief.period_no} 期日报`;
              })}
              style={BUTTON}
            >
              生成日报
            </button>
            <button
              type="button"
              data-testid="workflow-backfill"
              disabled={busy}
              onClick={() => runAction(async () => {
                const r = await backfillWorkflowBriefs(5);
                return `已回填 ${r.items.length} 期日报`;
              })}
              style={BUTTON}
            >
              回填 5 期
            </button>
          </div>

          {status && (
            <div data-testid="workflow-status" style={{ fontSize: 11, color: 'var(--text-success)' }}>
              {status}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

const BUTTON: CSSProperties = {
  fontSize: 11,
  padding: '3px 8px',
  borderRadius: 4,
  border: '1px solid var(--border-color)',
  background: 'var(--bg-elevated)',
  color: 'var(--text-primary)',
  cursor: 'pointer',
};