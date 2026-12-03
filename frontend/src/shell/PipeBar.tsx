/**
 * shell/PipeBar — 采集管道心跳 (侧栏底部 V9 系统卡 sn-system-card)
 *
 * 2026-11-17 结构性拆分自 components/sentinel/SentinelShell.tsx (原通栏 pressbar)。
 * 2026-12-02 V9-B2 (DEV-0470): 通栏 pressbar → 侧栏底部系统卡 (demo `.system-card` 语言: .row + .meter)。
 * 内容契约不变 — 5 项指标 (管道状态 / 源在线 / 今日收录 / 管线漏斗 / 队列) 全部保留,
 * 且「今日收录」标签 → 紧邻兄弟值节点的结构锁定 (AppShell.test.tsx)。
 * 进度条 = 源在线比例 (真实数据, 非 demo 静态 72%)。
 */
import { usePipe } from './pipe';

export function PipeBar({ ingested }: { ingested: number | null }) {
  const { pipe } = usePipe();
  const onlinePct = pipe && pipe.total > 0 ? Math.round((pipe.active / pipe.total) * 100) : 0;
  return (
    <section className="sn-system-card" aria-label="采集管道状态">
      <div className="sc-head">
        <span className="sc-title">采集管道 / PIPELINE</span>
        <span className="pulse" aria-hidden="true" />
      </div>

      <div className="sc-row">
        <span className="sc-k">管道状态</span>
        <span className="sc-v" style={{ color: pipe?.health === '良好' ? 'var(--sn-mint)' : pipe?.health === '--' ? undefined : pipe?.health === '一般' ? 'var(--sn-amber)' : 'var(--sn-red)' }}>
          {pipe?.health ?? '…'}
        </span>
      </div>

      <div
        className="meter"
        role="progressbar"
        aria-label="源在线比例"
        aria-valuenow={onlinePct}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <i style={{ width: `${onlinePct}%` }} />
      </div>

      <div className="sc-row">
        <span className="sc-k" title="分母 = 采集器注册表中 enabled=1 的源数（不含已停止抓取的 source_stats 历史行）">源在线</span>
        <span className="sc-v num">
          {pipe ? `${pipe.active} / ${pipe.total}` : '…'}
          {pipe && pipe.stale > 0 && <span className="delta" style={{ color: 'var(--sn-amber)' }}>{pipe.stale} 重试</span>}
          {pipe && pipe.dead > 0 && <span className="delta" style={{ color: 'var(--sn-red)' }}>{pipe.dead} 离线</span>}
        </span>
      </div>

      <div className="sc-row">
        <span className="sc-k">今日收录</span>
        <span className="sc-v num">{ingested != null ? `${ingested} 篇` : '…'}</span>
      </div>

      <div className="sc-row">
        <span className="sc-k">队列</span>
        <span className="sc-v num">
          {pipe?.queue
            ? <>
              {pipe.queue.pending} 待 · {pipe.queue.running} 运
              {pipe.queue.error > 0 && (
                <span className="delta" style={{ color: 'var(--sn-amber)' }}>{pipe.queue.error} 异常</span>
              )}
            </>
            : '…'}
        </span>
      </div>

      <div className="sc-funnel">
        <span className="sc-k" title="统计对象 = wiki md frontmatter（llm-wiki-2.0 归档）；管线推进实际读写 DB knowledge_items.lifecycle，两者数字本就不同">管线漏斗</span>
        <span className="sc-v pipe-funnel">
          {pipe?.funnel
            ? pipe.funnel.map(f => (
              <span className="fs" key={f.stage}>
                <i aria-hidden="true" />
                {f.stage.replace(/^kl:/, '')}
                <b className="num">{f.count}</b>
              </span>
            ))
            : '…'}
        </span>
      </div>

      {/* B 批收尾 (DEV-0194): 灯数 40→16 缩减宽度; 完整分布见 aria-label 与 /secnews/pipeline 源矩阵 */}
      <div
        className="beat-lights"
        role="img"
        aria-label={pipe ? `${pipe.total} 个采集源: ${pipe.active} 正常, ${pipe.stale} 重试中, ${pipe.dead} 离线 (图示前 ${Math.min(16, pipe.sources.length)} 个)` : '加载中'}
      >
        {pipe?.sources.slice(0, 16).map((s, idx) => (
          <i key={`${s.category}-${s.source_name}-${idx}`} className={s.status === 'stale' ? 'warm' : s.status === 'dead' ? 'dead' : undefined} />
        ))}
      </div>
    </section>
  );
}
