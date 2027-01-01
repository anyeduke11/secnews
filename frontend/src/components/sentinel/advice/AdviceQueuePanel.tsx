/**
 * AdviceQueuePanel — 场景化建议队列区块 (v0.8.10 P4, 挂在 行动层 /action)
 *
 * 数据: GET /api/v1/advice (列表 + counts) / GET /api/org-profiles?status=active (画像下拉)。
 * 写: POST /api/v1/advice/generate (按已确认情报 + 画像生成三类建议) /
 *     {id}/adopt (v0.8.12 FR-P1-01 采纳并立项; v0.11.0 FR-5 起亦为立项重试路径,
 *     escalate 端点已退役 410) · {id}/dismiss。
 * 三类建议 = 防护 protection / 检测 detection / 应急 emergency (确定性匹配 + ai_hub)。
 * 状态展示 = PRD §6.3 派生四态 (待审/已采纳·未立项/已立项/已驳回) —
 * 「已立项」判定必须用 case_id, 不看 status (escalate 只回填 case_id 不改 status, AC-08/R-08)。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  adoptAdvice,
  dismissAdvice,
  generateAdvice,
  generateAdviceBatch,
  listAdvice,
  qaAdvice,
  type AdviceQaResult,
  type AdviceDraft,
  type AdviceStatus,
  type AdviceType,
} from '../../../api/advice';
import { listItems as listIntelItems, type IntelItem } from '../../../api/intel';
import { listProfiles, type OrgProfile } from '../../../api/orgProfile';
import { errorTraceId } from '../../../lib/api';
import { useUrlSearchParam } from '../../../hooks/useUrlSearchParam';
import { PANEL_SHELL } from '../../v1/panels/panelShell';
import { ErrorReference } from '../ErrorReference';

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

const QA_VERDICT_LABEL: Record<string, string> = {
  pass: '通过',
  needs_fix: '需修改',
  reject: '建议驳回',
};

const QA_ERROR_LABEL: Record<string, string> = {
  engine_unavailable: '质检引擎不可用',
  engine_error: '质检引擎出错',
  timeout: '质检超时',
  no_json: '质检未返回可解析结果',
};

/** PRD §6.3 派生状态定义表 (UI 展示用): 判定含 case_id, 不得只看 status。 */
export interface DerivedAdviceState {
  label: string;
  color: string;
}

export function deriveAdviceState(d: AdviceDraft): DerivedAdviceState {
  if (d.status === 'draft') return { label: '待你审', color: 'var(--color-warning)' };
  if (d.status === 'dismissed') {
    return { label: '已驳回（可重新生成）', color: 'var(--text-muted)' };
  }
  // confirmed: escalate 不改 status, 只回填 case_id → 已立项必须用 case_id 派生 (AC-08)
  if (d.case_id) return { label: `已立项 ${d.case_id}`, color: 'var(--color-success)' };
  return { label: '已采纳，可立项', color: 'var(--color-info)' };
}

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function AdviceQueuePanel() {
  const [items, setItems] = useState<AdviceDraft[] | null>(null);
  const [statusFilter, setStatusFilter] = useState<'' | AdviceStatus>('');
  const [profiles, setProfiles] = useState<OrgProfile[]>([]);
  // C-8 (v0.9.0 R2): 不再手填 ID — 已确认情报从下拉选择; 从情报/案件带入的
  // ?intel_ref= 直接预选 (上下文带入 ID), 无自由文本输入框。
  const intelRefParam = useUrlSearchParam('intel_ref');
  const [intelRef, setIntelRef] = useState(intelRefParam);
  useEffect(() => { setIntelRef(intelRefParam); }, [intelRefParam]);
  // 工作台「去行动」带入 ?advice_id= → 定位并高亮该条建议 (交互闭环)
  // 运行期 query 变化 (同页导航/浏览器前进后退) 也要更新目标定位
  const focusId = useUrlSearchParam('advice_id');
  const focusRef = useRef<HTMLLIElement | null>(null);
  const [intelOptions, setIntelOptions] = useState<IntelItem[]>([]);
  const [intelError, setIntelError] = useState<string | null>(null);
  const [profileRef, setProfileRef] = useState('');
  const [generating, setGenerating] = useState(false);
  const [batching, setBatching] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  // FR-12: 本轮会话内的质检结果 (刷新后由 body.qa 兜底展示, 不丢结论)
  const [qaBusyId, setQaBusyId] = useState<string | null>(null);
  const [qaResults, setQaResults] = useState<Record<string, AdviceQaResult>>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // 列表加载错误与动作错误分离: 加载失败必须独占错误态 + 重试, 不得落进「暂无建议」空态
  const [loadError, setLoadError] = useState<string | null>(null);
  // 真实 500 六键信封的 trace_id: 错误态展示可复制的错误参考 (503/网络错误时为 null)
  const [loadTraceId, setLoadTraceId] = useState<string | null>(null);
  // 驳回理由引导 (PRD §6.3「可选但强引导」): 点驳回先展开理由输入, 不强校验
  const [dismissTarget, setDismissTarget] = useState<string | null>(null);
  const [dismissReason, setDismissReason] = useState('');

  // C-8: 已确认情报下拉数据源 (生成建议的输入只能来自真实确认情报)
  useEffect(() => {
    let alive = true;
    listIntelItems({ status: 'confirmed', limit: 100 })
      .then(r => { if (alive) setIntelOptions(r.items || []); })
      .catch(e => {
        if (!alive) return;
        setIntelOptions([]);
        setIntelError(e instanceof Error ? e.message : '情报列表加载失败');
      });
    return () => { alive = false; };
  }, []);

  const intelChoices = useMemo(() => {
    const opts = intelOptions.map(it => ({
      id: it.id,
      label: String(it.payload?.summary ?? it.payload?.title ?? '').slice(0, 60) || it.id,
    }));
    // URL 带入但不在前 100 条内的情报: 保留为可选项, 上下文不丢
    if (intelRef && !opts.some(o => o.id === intelRef)) {
      opts.unshift({ id: intelRef, label: `已带入情报 ${intelRef}` });
    }
    return opts;
  }, [intelOptions, intelRef]);

  // 请求序号守卫: 重叠请求 (快速切换筛选/重试) 只允许最新一次写状态; 筛选变化或
  // 卸载时 cleanup 递增序号, 让在途的旧响应/旧错误被丢弃, 不覆盖新筛选结果。
  // statusFilterRef: load 保持稳定身份并在「调用时」读取最新筛选 —— 否则
  // generate/generateBatch/act/adopt/runQa 在 await 后调用的是动作开始那次渲染
  // 捕获的旧 load 闭包 (旧 statusFilter), 会以旧筛选重载并清掉当前错误态,
  // 绕过序号守卫把当前筛选列表覆盖回旧结果。
  const loadSeqRef = useRef(0);
  const statusFilterRef = useRef<'' | AdviceStatus>(statusFilter);
  // 渲染期同步最新筛选: 消除「setStatusFilter 已排队、被动 useEffect 尚未 flush」的窗口。
  // 这样即便动作 await 恢复发生在筛选变更渲染后、副作用前, load() 读到的也是当前筛选。
  statusFilterRef.current = statusFilter;
  const load = useCallback(async () => {
    const seq = ++loadSeqRef.current;
    const filter = statusFilterRef.current;
    setLoadError(null);
    setLoadTraceId(null);
    try {
      const data = await listAdvice({
        status: filter || undefined,
        limit: 100,
      });
      if (seq !== loadSeqRef.current) return;
      setItems(Array.isArray(data.items) ? data.items : []);
    } catch (e) {
      if (seq !== loadSeqRef.current) return;
      setItems(null);
      setLoadError(errText(e));
      setLoadTraceId(errorTraceId(e));
    }
  }, []);

  useEffect(() => {
    void load();
    return () => { loadSeqRef.current += 1; };
  }, [statusFilter, load]);

  useEffect(() => {
    if (!focusId || items === null) return;
    const scrollToTarget = () => {
      const el = focusRef.current;
      if (el && typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ block: 'center' });
      }
    };
    scrollToTarget();
    // 列表上方其它卡片 (判读待办 / CASE 队列等) 可能稍后才加载完成并把目标行挤出视口:
    // 下一帧与短延迟后再校正, 目标变化/卸载时清理定时器。
    const raf = typeof requestAnimationFrame === 'function' ? requestAnimationFrame(scrollToTarget) : 0;
    const timers = [setTimeout(scrollToTarget, 180), setTimeout(scrollToTarget, 450)];
    return () => {
      if (raf && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(raf);
      timers.forEach(clearTimeout);
    };
  }, [focusId, items]);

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

  const generateBatch = async () => {
    setBatching(true);
    setError(null);
    setNotice(null);
    try {
      const res = await generateAdviceBatch(profileRef || undefined);
      setNotice(
        res.processed === 0
          ? '暂无已确认情报可批量生成'
          : `批量生成完成：处理 ${res.processed} 条情报 · 新增 ${res.created} 条建议` +
            (res.failed.length ? ` · ${res.failed.length} 条 AI 失败` : ''),
      );
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBatching(false);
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
    setDismissTarget(null);
    setDismissReason('');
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

  /** FR-P1-01 / AC-09: 采纳并立项。escalate 失败保留 confirmed + 可重试提示, 不静默吞。 */
  const adopt = async (id: string) => {
    if (busyId) return;
    setBusyId(id);
    setError(null);
    setNotice(null);
    try {
      const res = await adoptAdvice(id);
      if (res.ok) {
        setNotice(`已采纳并立项 ${res.advice?.case_id ?? ''}`.trim());
      } else if (res.retry) {
        setNotice(`已采纳，立项失败可重试${res.error ? `：${res.error}` : ''}`);
      } else {
        setError(res.error || '采纳失败');
      }
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setBusyId(null);
    }
  };

  /** FR-12: advice 角色质检。失败不改变草稿状态, 只把原因显示在行内。 */
  const runQa = async (id: string) => {
    if (qaBusyId) return;
    setQaBusyId(id);
    setError(null);
    setNotice(null);
    try {
      const res = await qaAdvice(id);
      setQaResults(prev => ({ ...prev, [id]: res.result }));
      if (res.result.ok) {
        const label = QA_VERDICT_LABEL[res.result.verdict ?? ''] ?? res.result.verdict ?? '';
        setNotice(`AI 质检完成：${label}`.trim());
        await load();
      }
    } catch (e) {
      setQaResults(prev => ({
        ...prev,
        [id]: { ok: false, verdict: null, issues: [], summary: null, error: errText(e) },
      }));
    } finally {
      setQaBusyId(null);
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
          onChange={e => {
            const next = e.target.value as '' | AdviceStatus;
            // 事件回调内先同步 ref, 再触发渲染: 即使渲染被批处理, 动作后 load() 亦读到当前筛选。
            statusFilterRef.current = next;
            setStatusFilter(next);
          }}
          aria-label="建议状态筛选"
        >
          <option value="">全部</option>
          <option value="draft">待审</option>
          <option value="confirmed">已采纳 / 已立项</option>
          <option value="dismissed">已驳回</option>
        </select>
      </header>

      {/* 生成入口: 已确认情报 + 可选画像 */}
      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <select
          className="text-xs flex-1 min-w-[180px] px-2 py-1 rounded border"
          style={{ borderColor: 'var(--sn-line, var(--line))', background: 'transparent', color: 'var(--sn-ink, var(--text-primary))' }}
          value={intelRef}
          onChange={e => setIntelRef(e.target.value)}
          aria-label="已确认情报"
          data-testid="advice-intel-select"
        >
          <option value="">选择已确认情报…</option>
          {intelChoices.map(o => (
            <option key={o.id} value={o.id}>{o.label}</option>
          ))}
        </select>
        {intelError && (
          <span className="text-xs" style={{ color: 'var(--color-warning)' }} role="status">
            情报列表不可用: {intelError}
          </span>
        )}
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
          style={{ background: 'var(--sn-mint, var(--color-success))', color: 'var(--sn-bg)' }}
          onClick={() => { void generate(); }}
          disabled={generating || !intelRef}
          data-testid="advice-generate-btn"
        >
          {generating ? '生成中…' : '生成建议'}
        </button>
        <button
          type="button"
          className="text-xs px-3 py-1 rounded border font-medium"
          style={{ borderColor: 'var(--sn-line, var(--line))', color: 'var(--sn-ink, var(--text-primary))' }}
          onClick={() => { void generateBatch(); }}
          disabled={batching || generating}
          data-testid="advice-generate-batch-btn"
        >
          {batching ? '批量生成中…' : '批量生成 (≤10 条已确认情报)'}
        </button>
      </div>

      {notice && <div className="text-xs mb-2" style={{ color: 'var(--sn-ink-2, var(--text-secondary))' }}>{notice}</div>}
      {error && (
        <div className="text-sm p-3 rounded mb-2" role="alert" style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--text-primary)' }}>
          建议队列不可用 (unavailable): {error}
        </div>
      )}
      {focusId && !loadError && items !== null && !error && !items.some(d => d.id === focusId) && (
        <div className="text-xs mb-2" role="status" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }} data-testid="advice-focus-missing">
          未在当前建议列表中找到建议 {focusId}（可能已被筛选或归档）
        </div>
      )}

      {loadError ? (
        <div
          className="text-sm p-3 rounded mb-2 flex items-center gap-2 flex-wrap"
          role="alert"
          data-testid="advice-load-error"
          style={{ background: 'color-mix(in srgb, var(--color-warning) 14%, transparent)', color: 'var(--text-primary)' }}
        >
          <span>建议队列加载失败：{loadError}</span>
          <ErrorReference traceId={loadTraceId} />
          <button
            type="button"
            className="text-xs px-2 py-0.5 rounded border"
            style={{ borderColor: 'var(--sn-line, var(--line))', color: 'var(--sn-ink, var(--text-primary))' }}
            onClick={() => { void load(); }}
            data-testid="advice-load-retry"
            aria-label="重试加载建议队列"
          >重试</button>
        </div>
      ) : items === null ? (
        <div className="text-sm" role="status" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>加载中…</div>
      ) : items.length === 0 ? (
        <div className="text-sm" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
          暂无建议 (先在上方选择已确认情报生成, 或到「设置 → 通用」先维护组织画像)
        </div>
      ) : (
        <ul className="space-y-2">
          {items.map(d => {
            const st = deriveAdviceState(d);
            const qa = qaResults[d.id] ?? d.body?.qa;
            // 复核 A34: 持久化 body.qa（旧行）可能无 ok 键 — 有 verdict 且非明确 false 即成功
            const qaOk = qa != null && qa.ok !== false && qa.verdict != null;
            return (
            <li
              key={d.id}
              className="p-3 rounded border"
              ref={d.id === focusId ? focusRef : undefined}
              data-advice-id={d.id}
              data-focused={d.id === focusId ? 'true' : undefined}
              style={{
                borderColor: d.id === focusId ? 'var(--sn-accent, var(--accent))' : 'var(--sn-line, var(--line))',
                boxShadow: d.id === focusId ? '0 0 0 2px color-mix(in srgb, var(--sn-accent, var(--accent)) 22%, transparent)' : undefined,
              }}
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
                  style={{ background: `color-mix(in srgb, ${st.color} 14%, transparent)`, color: st.color }}
                  data-testid="advice-state"
                >
                  {st.label}
                </span>
                <span className="text-xs num" style={{ color: 'var(--sn-ink-3, var(--text-muted))' }}>
                  匹配 {d.match_score.toFixed(2)} · 情报 {d.intel_ref}
                  {d.provider ? ` · ${d.provider}` : ''}
                </span>
                {d.low_relevance === 1 && (
                  <span
                    className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                    style={{ background: 'color-mix(in srgb, var(--sn-amber, var(--color-warning)) 16%, transparent)', color: 'var(--sn-amber, var(--color-warning))' }}
                    data-testid="advice-low-relevance"
                    title="字面匹配落在试探区间 (0.3–0.5), 相关性存疑, 供人工研判"
                  >
                    低相关
                  </span>
                )}
                <div className="flex items-center gap-1 ml-auto">
                  <button type="button" className="text-xs px-2 py-0.5 rounded border"
                    style={{ borderColor: 'var(--sn-line, var(--line))', color: 'var(--sn-ink, var(--text-primary))' }}
                    disabled={qaBusyId === d.id || busyId === d.id}
                    onClick={() => { void runQa(d.id); }}
                    data-testid="advice-qa"
                    title="让 AI 按建议角色检查内容质量与风险标注 (不改状态)">
                    {qaBusyId === d.id ? '质检中…' : 'AI 质检'}
                  </button>
                  {(d.status === 'draft' || (d.status === 'confirmed' && !d.case_id)) && (
                    <button type="button" className="text-xs px-2 py-0.5 rounded font-medium"
                      style={{ background: 'var(--sn-mint, var(--color-success))', color: 'var(--sn-bg)' }}
                      disabled={busyId === d.id}
                      onClick={() => { void adopt(d.id); }}
                      data-testid="advice-adopt"
                      title={d.status === 'confirmed' ? 'v0.11.0 FR-5: escalate 端点已退役, 立项走 adopt 组合 (幂等) 或审批一屏步骤①' : undefined}>
                      采纳并立项
                    </button>
                  )}
                  {d.status !== 'dismissed' && (
                    <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                      disabled={busyId === d.id}
                      onClick={() => { setDismissTarget(d.id); setDismissReason(''); }}
                      data-testid="advice-dismiss">
                      驳回
                    </button>
                  )}
                </div>
              </div>
              {dismissTarget === d.id && (
                <div className="flex items-center gap-2 mt-1 flex-wrap">
                  <input
                    className="text-xs flex-1 min-w-[180px] px-2 py-1 rounded border"
                    style={{ borderColor: 'var(--sn-line, var(--line))', background: 'transparent', color: 'var(--sn-ink, var(--text-primary))' }}
                    placeholder="驳回理由（可选，建议填写：为何与本画像无关 / 不需要）"
                    value={dismissReason}
                    onChange={e => setDismissReason(e.target.value)}
                    aria-label="驳回理由"
                    data-testid="advice-dismiss-reason"
                  />
                  <button type="button" className="text-xs px-2 py-0.5 rounded font-medium"
                    style={{ background: 'var(--color-error)', color: 'var(--text-on-color)' }}
                    disabled={busyId === d.id}
                    onClick={() => { void act(d.id, (i) => dismissAdvice(i, dismissReason.trim() || undefined), '建议已驳回（可重新生成）'); }}
                    data-testid="advice-dismiss-confirm">
                    确认驳回
                  </button>
                  <button type="button" className="text-xs px-2 py-0.5 rounded border" style={{ borderColor: 'var(--sn-line, var(--line))' }}
                    onClick={() => { setDismissTarget(null); setDismissReason(''); }}
                    data-testid="advice-dismiss-cancel">
                    取消
                  </button>
                </div>
              )}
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
              {qa && (
                <div
                  className="text-xs mt-2 p-2 rounded"
                  style={{ background: 'var(--sn-bg-2, var(--bg-muted))', color: 'var(--sn-ink, var(--text-primary))' }}
                  data-testid="advice-qa-result"
                >
                  {qaOk ? (
                    <>
                      <div className="font-medium" data-testid="advice-qa-verdict">
                        AI 质检：{QA_VERDICT_LABEL[qa.verdict ?? ''] ?? qa.verdict}
                      </div>
                      {qa.summary && (
                        <div className="mt-0.5" data-testid="advice-qa-summary">
                          摘要：{qa.summary}
                        </div>
                      )}
                      {Array.isArray(qa.issues) && qa.issues.length > 0 && (
                        <ul className="list-disc pl-4 mt-1 space-y-0.5" data-testid="advice-qa-issues">
                          {qa.issues.map((issue, idx) => <li key={idx}>{issue}</li>)}
                        </ul>
                      )}
                    </>
                  ) : (
                    <div data-testid="advice-qa-error" style={{ color: 'var(--color-warning)' }}>
                      AI 质检不可用：{QA_ERROR_LABEL[qa.error ?? ''] ?? qa.error ?? '未知错误'}
                    </div>
                  )}
                </div>
              )}
            </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
