/**
 * AdviceQueuePanel — 场景化建议队列区块 (v0.8.10 P4, 挂在 行动层 /action)
 *
 * 数据: GET /api/v1/advice (列表 + counts) / GET /api/org-profiles?status=active (画像下拉)。
 * 写: POST /api/v1/advice/generate (按已确认情报 + 画像生成三类建议) /
 *     {id}/confirm · {id}/dismiss · {id}/escalate (升格 Case, 回填 case_id)。
 * 三类建议 = 防护 protection / 检测 detection / 应急 emergency (确定性匹配 + ai_hub)。
 */
import { useCallback, useEffect, useState } from 'react';
import {
  confirmAdvice,
  dismissAdvice,
  escalateAdvice,
  generateAdvice,
  listAdvice,
  type AdviceDraft,
  type AdviceStatus,
  type AdviceType,
} from '../../../api/advice';
import { listProfiles, type OrgProfile } from '../../../api/orgProfile';
import { PANEL_SHELL } from '../../v1/panels/panelShell';

const TYPE_LABEL: Record<AdviceType, string> = {
  protection: '防护',
  detection: '检测',
  emergency: '应急',
};
const TYPE_COLOR: Record<AdviceType, string> = {
  protection: 'var(--color-info)',
  detection: 'var(--color-success)',
  emergency: 'var(--color-error)',
};
const STATUS_LABEL: Record<AdviceStatus, string> = {
  draft: '草稿',
  confirmed: '已确认',
  dismissed: '已忽略',
};
const STATUS_COLOR: Record<AdviceStatus, string> = {
  draft: 'var(--color-warning)',
  confirmed: 'var(--color-success)',
  dismissed: 'var(--text-muted)',
};

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function AdviceQueuePanel() {
  const [items, setItems] = useState<AdviceDraft[] | null>(null);
  const [statusFilter, setStatusFilter] = useState<'' | AdviceStatus>('');
  const [profiles, setProfiles] = useState<OrgProfile[]>([]);
  const [intelRef, setIntelRef] = useState('');
  const [profileRef, setProfileRef] = useState('');
  const [generating, setGenerating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await listAdvice({
        status: statusFilter || undefined,
        limit: 100,
      });
      setItems(Array.isArray(data.items) ? data.items : []);
    } catch (e) {
      setItems([]);
      setError(errText(e));
    }
  }, [statusFilter]);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    let cancelled = false;
    listProfiles('active')
      .then(data => { if (!cancelled) setProfiles(Array.isArray(data.items) ? data.items : []); })
      .catch(() => { if (!cancelled) setProfiles([]); });
    return () => { cancelled = true; };
  }, []);

  const generate = async () => {
    const ref = intelRef.trim();
    if (!ref) { setError('请填写已确认的情报 ID (intel_ref)'); return; }
    setGenerating(true);
    setError(null);
    setNotice(null);
    try {
      const res = await generateAdvice(ref, profileRef || undefined);
      if (res.failed) {
        setNotice('AI 生成失败, 本轮未产出建议 (画像匹配度不足或模型不可用)');
      } else if (res.items.length === 0) {
        setNotice('无可生成建议 (类型均已存在, 或画像匹配度低于阈值)');
      } else {
        setNotice(`已生成 ${res.items.length} 条建议草稿`);
      }
      setIntelRef('');
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setGenerating(false);
    }
  };

  const act = async (
    id: string,
    fn: (draftId: string) => Promise<unknown>,
    done: string,
  ) => {
    if (busyId) return;
    setBusyId(id);
    setError(null);
    setNotice(null);
    try {
      await fn(id);
      setNotice(done);
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section aria-label="场景化建议队列 (v0.8.10 能力区块)" data-testid="advice-queue-panel" style={PANEL_SHELL}>
      <header className="flex items-center gap-2 mb-3 flex-wrap">
        <span className="text-xs font-bold uppercase tracking-wider num" style={{ color: 'var(--sn-amber, var(--color-warning))' }}>
          场景化建议
        </span>
        <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          ADVICE · 防护 / 检测 / 应急
        </span>
        <select
          className="text-xs ml-auto"
          value={statusFilter}
          onChange={e => setStatusFilter(e.target.value as '' | AdviceStatus)}
          aria-label="建议状态筛选"
        >
          <option value="">全部</option>
          <option value="draft">草稿</option>
          <option value="confirmed">已确认</option>
          <option value="dismissed">已忽略</option>
        </select>
      </header>

      {/* 生成入口: 已确认情报 + 可选画像 */}
      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <input
          className="text-xs flex-1 min-w-[180px] px-2 py-1 rounded border"
          style={{ borderColor: 'var(--sn-line, var(--line))', background: 'transparent', color: 'var(--sn-ink, var(--text-primary))' }}
          placeholder="已确认情报 ID (intel_ref)"
          value={intelRef}
          onChange={e => setIntelRef(e.target.value)}
          aria-label="情报 ID"
          data-testid="advice-intel-input"
        />
        <select
          className="text-xs px-2 py-1 rounded border"
          style={{ borderColor: 'var(--sn-line, var(--line))', background: 'transparent', color: 'var(--sn-ink, var(--text-primary))' }}
          value={profileRef}
          onChange={e => setProfileRef(e.target.value)}
          aria-label="目标画像"
        >
          <option value="">全部启用画像</option>
          {profiles.map(p => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
        <button
          type="button"
          className="text-xs px-3 py-1 rounded font-medium"
          style={{ background: 'var(--sn-mint, var(--color-success))', color: 'var(--sn-bg, #fff)' }}
          onClick={() => { void generate(); }}
          disabled={generating}
          data-testid="advice-generate-btn"
        >
          {generating ? '生成中…' : '生成建议'}
        </button>
      </div>

      {notice && <div className="text-xs mb-2" style={{ color: 'var(--sn-ink-2, var(--text-secondary))' }}>{notice}</div>}
      {error && (
        <div className="text-sm p-3 rounded mb-2" role="alert" style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--text-primary)' }}>
          建议队列不可用 (unavailable): {error}
        </div>
      )}

      {items === null ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>加载中…</div>
      ) : items.length === 0 ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          暂无建议 (情报确认后在上方输入 ID 生成, 或到「设置 → 通用」先维护组织画像)
        </div>
      ) : (
        <ul className="space-y-2">
          {items.map(d => (
            <li
              key={d.id}
              className="p-3 rounded border"
              style={{ borderColor: 'var(--sn-line, var(--line))' }}
              data-testid="advice-row"
            >
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <span
                  className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                  style={{ background: `color-mix(in srgb, ${TYPE_COLOR[d.advice_type]} 14%, transparent)`, color: TYPE_COLOR[d.advice_type] }}
                >
                  {TYPE_LABEL[d.advice_type]}
                </span>
                <span
                  className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                  style={{ background: `color-mix(in srgb, ${STATUS_COLOR[d.status]} 14%, transparent)`, color: STATUS_COLOR[d.status] }}
                >
                  {STATUS_LABEL[d.status]}
                </span>
                <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  匹配 {d.match_score.toFixed(2)} · 情报 {d.intel_ref}
                </span>
                <div className="flex items-center gap-1 ml-auto">
                  {d.status === 'draft' && (
                    <>
                      <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                        disabled={busyId === d.id}
                        onClick={() => { void act(d.id, confirmAdvice, '建议已确认'); }}
                        data-testid="advice-confirm">
                        确认
                      </button>
                      <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                        disabled={busyId === d.id}
                        onClick={() => { void act(d.id, dismissAdvice, '建议已忽略'); }}
                        data-testid="advice-dismiss">
                        忽略
                      </button>
                    </>
                  )}
                  {d.status === 'confirmed' && (
                    <>
                      {d.case_id ? (
                        <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                          已升格 Case {d.case_id}
                        </span>
                      ) : (
                        <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                          disabled={busyId === d.id}
                          onClick={() => { void act(d.id, escalateAdvice, '已升格为 Case'); }}
                          data-testid="advice-escalate">
                          升格 Case
                        </button>
                      )}
                      <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                        disabled={busyId === d.id}
                        onClick={() => { void act(d.id, dismissAdvice, '建议已忽略'); }}
                        data-testid="advice-dismiss">
                        忽略
                      </button>
                    </>
                  )}
                </div>
              </div>
              {Array.isArray(d.body?.items) && d.body.items.length > 0 && (
                <ul className="text-sm list-disc pl-5 space-y-0.5" style={{ color: 'var(--sn-ink, var(--text-primary))' }}>
                  {d.body.items.map((it, i) => <li key={i}>{it}</li>)}
                </ul>
              )}
              {d.body?.rationale && (
                <div className="text-xs mt-1" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  理由: {d.body.rationale}
                </div>
              )}
              {d.body?.notice && (
                <div
                  className="text-xs mt-1 font-medium"
                  style={{ color: TYPE_COLOR[d.advice_type] }}
                  data-testid="advice-notice"
                >
                  {d.body.notice}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}