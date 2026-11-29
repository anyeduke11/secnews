/**
 * v0.8.10 P2 情报确认块 — 右栏折叠摘要 + 抽屉详情。
 *
 * - 摘要: 待确认 (draft) 情报列表, 与首页 intelDomain 筛选联动 (props.intelDomain)。
 * - 抽屉: payload 结构化字段 / 匹配理由 / 确认 · 驳回 (可填理由) 动作。
 * - 不挤压主 feed: 只在右栏渲染一行 section, 详情走 fixed 抽屉 (SubjectDrawer 范式)。
 */
import { useCallback, useEffect, useState } from 'react';
import { confirmItem, listItems, rejectItem, type IntelItem } from '../../../api/intel';

const DOMAIN_LABEL: Record<string, string> = {
  vulnerability: '漏洞',
  threat_intel: '威胁情报',
  compliance_regulatory: '合规监管',
  security_tech: '安全技术',
  other: '其他',
};

export function IntelQueuePanel({ intelDomain }: { intelDomain?: string }) {
  const [items, setItems] = useState<IntelItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState<IntelItem | null>(null);
  const [version, setVersion] = useState(0);

  const reload = useCallback(() => setVersion(v => v + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    listItems({ status: 'draft', intel_domain: intelDomain || undefined, limit: 20 })
      .then(r => { if (!cancelled) setItems(r.items || []); })
      .catch(e => { if (!cancelled) { setError(e instanceof Error ? e.message : String(e)); setItems([]); } })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [intelDomain, version]);

  return (
    <>
      <section className="rail-mod" aria-label="情报待确认" data-testid="rail-intel-queue">
        <h3>
          情报待确认
          <span className="rail-note">{loading ? '…' : error ? '未就绪' : `${items.length} 条`}</span>
        </h3>
        {error && <p className="rail-note" style={{ margin: '8px 0 0' }}>情报接口未就绪 (unavailable)</p>}
        {!error && !loading && items.length === 0 && (
          <p className="rail-note" style={{ margin: '8px 0 0' }}>暂无待确认情报</p>
        )}
        {!error && items.length > 0 && (
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {items.map(item => (
              <li key={item.id} style={{ padding: '9px 0', borderBottom: '1px solid var(--sn-line)' }}>
                <button
                  type="button"
                  onClick={() => setActive(item)}
                  style={{ all: 'unset', cursor: 'pointer', display: 'block', width: '100%' }}
                  aria-label={`查看情报 ${item.id}`}
                >
                  <div style={{ fontSize: 12, lineHeight: 1.45, color: 'var(--sn-ink)' }}>
                    {String(item.payload.summary || '(无摘要)')}
                  </div>
                  <div style={{ fontSize: 10.5, fontFamily: 'var(--sn-mono)', color: 'var(--sn-ink-3)', marginTop: 3 }}>
                    {DOMAIN_LABEL[item.intel_domain] || item.intel_domain} · 置信 {item.confidence.toFixed(2)}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      {active && (
        <IntelDrawer
          item={active}
          onClose={() => setActive(null)}
          onDone={() => { setActive(null); reload(); }}
        />
      )}
    </>
  );
}

function IntelDrawer({ item, onClose, onDone }: { item: IntelItem; onClose: () => void; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 flex justify-end" style={{ zIndex: 'var(--z-modal)' }}
      role="dialog" aria-label="情报详情" data-testid="intel-drawer">
      <div className="absolute inset-0" style={{ background: 'rgba(0,0,0,0.45)' }} onClick={onClose} aria-label="关闭抽屉" />
      <aside className="relative w-full max-w-md h-full overflow-y-auto p-5"
        style={{ background: 'var(--bg-card)', borderLeft: '1px solid var(--line)' }}>
        <header className="flex items-start justify-between mb-4">
          <div>
            <div className="text-xs font-bold uppercase tracking-wider num" style={{ color: 'var(--color-info)' }}>
              {DOMAIN_LABEL[item.intel_domain] || item.intel_domain}
            </div>
            <div className="text-xs mt-1 font-mono" style={{ color: 'var(--text-muted)' }}>
              锚点 {item.anchor_hotspot_id} · {item.created_by}
            </div>
          </div>
          <button type="button" onClick={onClose} className="text-sm px-2 py-1 rounded"
            style={{ background: 'var(--bg-muted)', color: 'var(--text-secondary)' }} aria-label="关闭">✕</button>
        </header>

        <dl className="space-y-2">
          {Object.entries(item.payload).map(([key, value]) => (
            <div key={key} className="p-3 rounded border" style={{ borderColor: 'var(--line)' }}>
              <dt className="text-xs font-mono" style={{ color: 'var(--text-muted)' }}>{key}</dt>
              <dd className="text-sm mt-1" style={{ color: 'var(--text-primary)' }}>
                {typeof value === 'string' ? value : JSON.stringify(value)}
              </dd>
            </div>
          ))}
        </dl>

        {item.match_reasons.length > 0 && (
          <div className="text-xs mt-3" style={{ color: 'var(--text-muted)' }}>
            匹配理由: {item.match_reasons.join('; ')}
          </div>
        )}

        <div className="mt-4">
          <input
            type="text"
            value={reason}
            onChange={e => setReason(e.target.value)}
            placeholder="驳回理由 (可选)"
            aria-label="驳回理由"
            className="w-full text-sm px-3 py-2 rounded border"
            style={{ borderColor: 'var(--line)', background: 'var(--bg-muted)', color: 'var(--text-primary)' }}
          />
        </div>
        {error && (
          <div className="text-sm mt-3 p-2 rounded"
            style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)' }}>
            {error}
          </div>
        )}
        <div className="flex gap-2 mt-4">
          <button type="button" disabled={busy} onClick={() => act(() => confirmItem(item.id))}
            className="flex-1 text-sm px-3 py-2 rounded"
            style={{ background: 'var(--sn-mint, var(--color-success))', color: 'var(--text-on-success, #fff)' }}>
            确认
          </button>
          <button type="button" disabled={busy} onClick={() => act(() => rejectItem(item.id, reason.trim() || undefined))}
            className="flex-1 text-sm px-3 py-2 rounded"
            style={{ background: 'var(--bg-muted)', color: 'var(--text-secondary)' }}>
            驳回
          </button>
        </div>
      </aside>
    </div>
  );
}