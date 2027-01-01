/**
 * ErrorReference — 错误参考 trace_id 展示 (可访问、克制)。
 *
 * 真实 500 六键信封携带 `trace_id` (见 frontend/src/lib/api.ts)。错误态展示该
 * 引用便于 owner 把值直接交给后端按 trace 检索日志 (`userSelect: all` 便于一次选中复制)。
 * 无 trace_id (如 503 合成信封/网络错误) 时不渲染任何内容, 不占位、不伪造。
 */
export function ErrorReference({ traceId }: { traceId?: string | null }) {
  if (!traceId) return null;
  return (
    <span
      className="text-xs"
      role="note"
      data-testid="error-trace-ref"
      style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}
    >
      错误参考{' '}
      <code className="num" style={{ userSelect: 'all' }} title="可复制此 trace_id 供后端按请求检索日志">
        {traceId}
      </code>
    </span>
  );
}
