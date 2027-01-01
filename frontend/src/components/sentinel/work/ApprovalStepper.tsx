/**
 * v0.11.0 FR-5「审批一屏」六步 stepper — 挂 /work 区块 (DailyCockpit 之下)。
 *
 * 8 跳 → 1 屏: ①确认并立项 → ②立项回执 → ③研判发布 → ④行动生成+审批 →
 * ⑤发起 run → ⑥计划审批。每步 = 人工闸按钮 + 状态回执 + 失败原因 + 重试;
 * 状态从后端 GET flow 派生 (刷新/重入可恢复), 审计留痕在服务层落 audit_log。
 *
 * 数据源: 建议队列 (listAdvice) 取第一条链上可用建议; 无建议 → 诚实空态。
 */
import { useCallback, useEffect, useState } from 'react';
import {
  advanceAdviceFlow,
  getAdviceFlow,
  listAdvice,
  type FlowState,
  type FlowStepKey,
} from '../../../api/advice';
import { allDone, flowProgress, nextActionableStep, pickFlowCandidate, stepColor, stepGlyph } from './approvalModel';

const PANEL_SHELL: React.CSSProperties = {
  border: '1px solid var(--sn-line, var(--line))',
  borderRadius: 10,
  padding: '10px 12px',
  background: 'var(--sn-panel, transparent)',
};

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function ApprovalStepper() {
  const [adviceId, setAdviceId] = useState<string | null>(null);
  const [flow, setFlow] = useState<FlowState | null>(null);
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    void (async () => {
      try {
        const list = await listAdvice({ limit: 8 });
        const id = pickFlowCandidate(list.items);
        if (cancelled) return;
        if (!id) { setAdviceId(null); setFlow(null); return; }
        setAdviceId(id);
        const st = await getAdviceFlow(id);
        if (!cancelled) setFlow(st);
      } catch (e) {
        if (cancelled) return;
        // 诚实状态: 加载失败必须显式报错 + 可重试, 不能伪装成「暂无可走审批链的建议」
        setAdviceId(null);
        setFlow(null);
        setLoadError(errText(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [reloadTick]);

  const advance = useCallback(async (step: FlowStepKey) => {
    if (!adviceId || busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await advanceAdviceFlow(adviceId, step);
      // 兼容两种形状：api 层解包后的扁平 FlowState，以及真实后端的 {flow:{steps}}。
      const next = (res as { flow?: FlowState }).flow ?? res;
      setFlow(next);
      setReceipt(`步骤回执: ${res.detail || step} ✓`);
    } catch (e) {
      setError(`本步失败: ${errText(e)} — 可重试`);
      setReceipt(null);
    } finally {
      setBusy(false);
    }
  }, [adviceId, busy]);

  const steps = flow?.steps ?? [];
  const next = nextActionableStep(steps);

  return (
    <section aria-label="审批一屏 (v0.11.0 FR-5)" data-testid="approval-stepper" style={PANEL_SHELL}>
      <header className="flex items-center gap-2 mb-2 flex-wrap">
        <span className="text-xs font-bold uppercase tracking-wider num"
          style={{ color: 'var(--sn-amber, var(--color-warning))' }}>
          审批一屏
        </span>
        <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          FR-5 · 8 跳 → 1 屏 · {adviceId ?? '—'}
        </span>
        {flow && steps.length > 0 && (
          <span className="text-xs num ml-auto" data-testid="approval-progress"
            style={{ color: allDone(steps) ? 'var(--sn-mint, var(--color-success))' : 'var(--sn-ink-3, var(--text-muted))' }}>
            {flowProgress(steps)}
          </span>
        )}
      </header>

      {loading && !flow && (
        <p className="text-xs" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="approval-loading">
          正在加载审批链 …
        </p>
      )}

      {loadError && (
        <p className="text-xs flex items-center gap-2" role="alert"
          style={{ color: 'var(--color-error)' }} data-testid="approval-load-error">
          审批链加载失败：{loadError}
          <button
            type="button"
            className="text-xs px-2 py-0.5 rounded border font-medium"
            style={{ borderColor: 'var(--sn-line, var(--line))', color: 'var(--sn-ink, var(--text-primary))' }}
            onClick={() => setReloadTick(t => t + 1)}
            data-testid="approval-retry"
          >
            重试
          </button>
        </p>
      )}

      {!loading && !loadError && !adviceId && (
        <p className="text-xs" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="approval-empty">
          暂无可走审批链的建议 — 到「场景化建议」队列确认一条后回到这里。
        </p>
      )}

      {flow && steps.length > 0 && (
        <ol className="flex flex-col gap-1" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {steps.map(s => (
            <li key={s.key} className="flex items-center gap-2 text-xs" data-testid={`approval-step-${s.key}`}>
              <span aria-hidden style={{ color: stepColor(s.status), width: 14, textAlign: 'center' }}>
                {stepGlyph(s.status)}
              </span>
              <span style={{ color: 'var(--sn-ink, var(--text-primary))', minWidth: 128 }}>{s.label}</span>
              <span style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>{s.detail}</span>
              {s.status === 'ready' && (
                <button
                  type="button"
                  className="text-xs px-2 py-0.5 rounded font-medium ml-auto"
                  style={{ background: 'var(--sn-mint, var(--color-success))', color: 'var(--sn-bg)' }}
                  disabled={busy}
                  onClick={() => { void advance(s.key); }}
                  data-testid={`approval-advance-${s.key}`}
                >
                  {s.key === next?.key ? '批准' : '执行'}
                </button>
              )}
              {s.status === 'done' && (
                <span className="ml-auto text-xs num" style={{ color: 'var(--sn-mint, var(--color-success))' }}>
                  完成
                </span>
              )}
            </li>
          ))}
        </ol>
      )}

      {flow?.run_id && (
        <p className="text-xs mt-1 num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="approval-run-ref">
          case={flow.case_id ?? '—'} run={flow.run_id}
        </p>
      )}
      {receipt && (
        <p className="text-xs mt-1" role="status" style={{ color: 'var(--sn-mint, var(--color-success))' }} data-testid="approval-receipt">
          {receipt}
        </p>
      )}
      {error && (
        <p className="text-xs mt-1" role="alert" style={{ color: 'var(--color-error)' }} data-testid="approval-error">
          {error}
        </p>
      )}
    </section>
  );
}
