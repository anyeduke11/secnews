/**
 * work/WorkBriefTab — /work「今日简报」tab (V9-B4 / DEV-0472)
 *
 * 设计源 demo `#work-brief` 生效结构: context-bar → workflow 四步 → workbench-grid
 * (左 AI 简报正文 / 右 行动清单 + 置信度 + runlog + 分析输入)。
 * 数据全部真实: briefs.body_md (真实 AI 简报) / hotspots (今日头条与输入) /
 * advice (草稿清单) / pipe (funnel + sources)。零 mock。
 */
import { useEffect, useRef, useState } from 'react';
import { Icon } from '../../../primitives/Icon';
import { AsyncState } from '../../../primitives/AsyncState';
import type { HotspotItem } from '../../../types';
import type { AdviceDraft } from '../../../api/advice';
import type { WorkflowBrief } from '../../../api/workflow';
import { adviceDoneRatio, confidenceOf, parseBrief, readingMinutes, runlogLines, sumAdviceCounts, workStages } from './workModel';
import { IntelPipelineCard } from './IntelPipelineCard';
import { ErrorReference } from '../ErrorReference';

export interface BriefTabProps {
  brief: WorkflowBrief | null;
  briefLoading: boolean;
  briefError?: string | null;
  onRetryBrief?: () => void;
  hotspots: HotspotItem[];
  hotspotsLoading?: boolean;
  hotspotsError?: string | null;
  onRetryHotspots?: () => void;
  advice: AdviceDraft[];
  adviceCounts: Record<string, number> | null;
  adviceLoading?: boolean;
  adviceError?: string | null;
  onRetryAdvice?: () => void;
  pipe: {
    total?: number;
    dead?: number;
    funnel?: { stage: string; count: number }[] | null;
    queue?: { pending: number; running: number; error: number } | null;
  } | null;
  pipeLoading?: boolean;
  pipeError?: string | null;
  pipeErrorTrace?: string | null;
  onRetryPipe?: () => void;
  onOpenHotspot: (id: string) => void;
  onGoIntel: () => void;
  onGoAction: (adviceId?: string) => void;
}

const ADVICE_TYPE_LABELS: Record<string, string> = {
  protection: '防护', detection: '检测', emergency: '应急',
};

/** 连续 `- ` 行合并为一个列表组, 其余单行成段 (避免 <li> 裸挂 section) */
function groupLines(lines: string[]): { list: boolean; texts: string[] }[] {
  const out: { list: boolean; texts: string[] }[] = [];
  for (const line of lines) {
    if (line.startsWith('- ')) {
      const last = out[out.length - 1];
      if (last?.list) last.texts.push(line.slice(2));
      else out.push({ list: true, texts: [line.slice(2)] });
    } else {
      out.push({ list: false, texts: [line] });
    }
  }
  return out;
}

export function WorkBriefTab(props: BriefTabProps) {
  const {
    brief, briefLoading, briefError, onRetryBrief, hotspots, hotspotsLoading, hotspotsError, onRetryHotspots,
    advice, adviceCounts, adviceLoading, adviceError, onRetryAdvice, pipe, pipeLoading, pipeError, pipeErrorTrace, onRetryPipe,
  } = props;
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);
  const copiedTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (copiedTimer.current) clearTimeout(copiedTimer.current); }, []);
  // 简报切换时重置复制反馈, 避免上一条简报的「已复制/复制失败」残留到新简报
  useEffect(() => { setCopied(false); setCopyError(null); }, [brief?.id]);
  const copyBrief = () => {
    const text = brief?.body_md;
    if (!text) return;
    const clip = typeof navigator !== 'undefined' ? navigator.clipboard : undefined;
    if (!clip?.writeText) {
      setCopied(false);
      setCopyError('复制失败：当前浏览器不支持剪贴板接口，请手动选择文本复制');
      return;
    }
    setCopyError(null);
    void clip.writeText(text).then(() => {
      setCopied(true);
      setCopyError(null);
      if (copiedTimer.current) clearTimeout(copiedTimer.current);
      copiedTimer.current = setTimeout(() => setCopied(false), 1600);
    }).catch((e: unknown) => {
      // 剪贴板不可用/被拒: 明确告知失败原因, 不静默也不假报已复制
      setCopied(false);
      setCopyError(
        `复制失败：${e instanceof Error && e.message ? e.message : '剪贴板不可用，请手动选择文本复制'}`,
      );
    });
  };
  const lead = hotspots[0] ?? null;
  const parsed = brief ? parseBrief(brief.body_md) : null;
  // 加载中/失败时不要把未知计数画成 0: 未知一律传 null, 由 workStages 渲染占位。
  const adviceDraftTotal = adviceLoading || adviceError || adviceCounts === null
    ? null
    : sumAdviceCounts(adviceCounts, 'draft');
  const stages = workStages(pipe?.funnel ?? null, adviceDraftTotal);
  const confidence = confidenceOf((brief?.stats ?? null) as Record<string, unknown> | null);
  const confidenceKnown = !briefLoading && !briefError;
  const confidenceLabel = confidenceKnown ? confidence.label : '—';
  const confidenceRatio = confidenceKnown ? confidence.ratio : null;
  const confidenceNote = briefLoading
    ? '简报加载中…'
    : briefError
      ? '简报加载失败，暂无置信度统计'
      : confidence.note;
  const runlog = runlogLines(pipe);
  const doneRatio = adviceDoneRatio(adviceCounts);
  const adviceRatioKnown = !adviceLoading && !adviceError && adviceCounts !== null;
  const minutes = brief ? readingMinutes(brief.body_md) : 0;

  return (
    <div className="sn-work-view" data-view="brief">
      {/* DEV-0532: 准入流水线 (收录→判别→入选→成型), 真实计数 */}
      <IntelPipelineCard />
      {/* 当前分析上下文: 真实头条 (点击进深度解读) */}
      <div className="sn-context-bar">
        <div className="sn-context-icon" aria-hidden>◈</div>
        <div className="sn-context-info">
          <small>当前分析上下文 · CONTEXT</small>
          <strong>
            {lead
              ? lead.title
              : hotspotsLoading
                ? '正在加载上下文 …'
                : hotspotsError
                  ? '上下文加载失败'
                  : (brief ? `今日简报 · ${brief.brief_date}` : '暂无上下文 — 先运行一次分析')}
          </strong>
          <div className="sn-context-target">
            <span className="sn-pill">个人安全知识库</span>
            <Icon name="arrow-right" size={14} aria-hidden="true" />
            <span>安全概念 Wiki</span>
          </div>
        </div>
        <button type="button" className="sn-ghostbtn" onClick={props.onGoIntel}>更换资讯</button>
        <button
          type="button"
          className="sn-primary-btn"
          disabled={!lead}
          onClick={() => lead && props.onOpenHotspot(lead.id)}
        >
          追问 Hotspot
        </button>
      </div>

      {pipeError && (
        <div className="sn-inline-error" role="alert" data-testid="work-pipe-error">
          <span>分析工作流状态加载失败：{pipeError}</span>
          <ErrorReference traceId={pipeErrorTrace} />
          {onRetryPipe && (
            <button
              type="button"
              className="sn-ghostbtn"
              aria-label="重试加载分析工作流状态"
              onClick={onRetryPipe}
            >重试</button>
          )}
        </div>
      )}
      {pipeLoading && !pipeError && (
        <p className="sn-brief-empty" role="status" data-testid="work-pipe-loading">正在加载工作流状态 …</p>
      )}

      {/* 四步工作流: 状态由真实 funnel 计数推导 */}
      <div className="sn-workflow" role="list" aria-label="分析工作流">
        {stages.map((s, i) => (
          <div key={s.key} className={`sn-stage ${s.state}`} role="listitem">
            <div className="sn-stage-num mono">STEP {String(i + 1).padStart(2, '0')}</div>
            <div className="sn-stage-title">
              {s.label}
              {s.count !== null && <span className="sn-stage-count mono">{s.count}</span>}
            </div>
            <p>{s.desc}</p>
          </div>
        ))}
      </div>

      <div className="sn-workbench-grid">
        {/* 左: AI 简报正文 */}
        <article className="sn-panel sn-brief" style={{ padding: 0, overflow: 'hidden' }}>
          <div className="sn-brief-header">
            <div className="sn-eyebrow">AI-GENERATED BRIEF / 今日安全简报</div>
            {briefError ? (
              <h2>今日简报加载失败</h2>
            ) : briefLoading ? (
              <h2>正在加载简报…</h2>
            ) : brief ? (
              <h2>{brief.brief_date} · 第 {brief.period_no} 期</h2>
            ) : (
              <h2>今日简报尚未生成</h2>
            )}
            {brief && !briefError && (
              <div className="sn-brief-tags">
                <span className="sn-pill"><span className="sn-dot" />{brief.source === 'deterministic' ? '确定性统计' : 'AI 摘要'}</span>
                <span className="sn-pill">状态 {brief.status}</span>
                <span className="sn-pill">阅读约 {minutes} 分钟</span>
              </div>
            )}
          </div>

          {briefError ? (
            <AsyncState
              status="error"
              errorMessage={briefError}
              onRetry={onRetryBrief}
              retryAriaLabel="重试加载今日简报"
            />
          ) : brief && parsed ? (
            <div className="sn-brief-body">
              {parsed.title && <h3 className="sn-brief-doc-title">{parsed.title}</h3>}
              {parsed.preamble.map((p, i) => <p key={`pre-${i}`} className="sn-brief-lead">{p}</p>)}
              {parsed.blocks.map(block => (
                <section key={block.title}>
                  <h4>{block.title}</h4>
                  {groupLines(block.lines).map((grp, i) => (
                    grp.list
                      ? <ul key={i}>{grp.texts.map((t, j) => <li key={j}>{t}</li>)}</ul>
                      : <p key={i}>{grp.texts[0]}</p>
                  ))}
                </section>
              ))}
            </div>
          ) : (
            <div className="sn-brief-body">
              <p className="sn-brief-empty" role={briefLoading ? 'status' : undefined}>
                {briefLoading
                  ? '正在读取简报 …'
                  : '还没有今日简报。点右上角「运行分析」生成一期。'}
              </p>
            </div>
          )}

          {brief && !briefError && (
            <div className="sn-brief-footer">
              <span className="sn-modeline mono">MODEL: ai_hub · {brief.created_at.slice(0, 10)}</span>
              <div style={{ display: 'flex', gap: 7 }}>
                <button
                  type="button"
                  className="sn-ghostbtn"
                  onClick={copyBrief}
                >
                  {copied ? '已复制' : '复制'}
                </button>
              </div>
            </div>
          )}
          {copyError && (
            <p
              className="sn-brief-empty"
              role="alert"
              data-testid="work-copy-error"
              style={{ padding: '0 16px 12px' }}
            >
              {copyError}
            </p>
          )}
        </article>

        {/* 右: 行动清单 + 置信度 + runlog + 分析输入 */}
        <aside className="sn-brief-aside">
          <div className="sn-panel">
            <div className="sn-panel-title">
              <h3>行动清单</h3>
              <span className="mono" data-testid="work-advice-ratio">
                {adviceLoading
                  ? '加载中…'
                  : adviceRatioKnown
                    ? `${doneRatio.done} / ${doneRatio.total} 已确认`
                    : '— 已确认'}
              </span>
            </div>
            {adviceError ? (
              <div className="sn-inline-error" role="alert">
                <span>行动清单加载失败：{adviceError}</span>
                {onRetryAdvice && (
                  <button
                    type="button"
                    className="sn-ghostbtn"
                    aria-label="重试加载行动清单"
                    onClick={onRetryAdvice}
                  >重试</button>
                )}
              </div>
            ) : adviceLoading ? (
              <p className="sn-brief-empty" role="status">正在加载行动清单 …</p>
            ) : advice.length === 0 ? (
              <p className="sn-brief-empty">暂无待确认建议 — 采集到新情报后自动生成。</p>
            ) : (
              <ul className="sn-task-list">
                {advice.map(a => (
                  <li key={a.id} className="sn-task-item">
                    <span className="sn-task-tag">{ADVICE_TYPE_LABELS[a.advice_type] ?? a.advice_type}</span>
                    <div className="sn-task-body">
                      <div className="sn-task-name">{a.body?.items?.[0] || `建议 #${a.id}`}</div>
                      <div className="sn-task-sub mono">
                        {a.match_score != null ? `match ${a.match_score.toFixed(2)}` : a.status}
                      </div>
                    </div>
                    <button type="button" className="sn-ghostbtn" onClick={() => props.onGoAction(a.id)}>去行动</button>
                  </li>
                ))}
              </ul>
            )}
            <div className="sn-confidence">
              <div className="sn-confidence-row">
                <span>情报确认率</span>
                <strong>{confidenceLabel}{confidenceRatio !== null ? ` · ${(confidenceRatio * 100).toFixed(0)}%` : ''}</strong>
              </div>
              <div className="sn-meter"><i style={{ width: `${(confidenceRatio ?? 0) * 100}%` }} /></div>
              <div className="sn-confidence-note">{confidenceNote}</div>
            </div>
            {runlog.length > 0 && (
              <div className="sn-runlog">
                {runlog.map(line => (
                  <div key={line.text}>
                    <span className={line.ok ? 'ok' : 'warn'}><Icon name={line.ok ? 'check-circle' : 'alert-triangle'} size={12} /></span> {line.text}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="sn-panel" style={{ marginTop: 15 }}>
            <div className="sn-panel-title">
              <h3>分析输入</h3>
              <button type="button" className="sn-ghostbtn" onClick={props.onGoIntel}>更换</button>
            </div>
            {hotspotsError ? (
              <div className="sn-inline-error" role="alert">
                <span>分析输入加载失败：{hotspotsError}</span>
                {onRetryHotspots && (
                  <button
                    type="button"
                    className="sn-ghostbtn"
                    aria-label="重试加载分析输入"
                    onClick={onRetryHotspots}
                  >重试</button>
                )}
              </div>
            ) : hotspotsLoading ? (
              <p className="sn-brief-empty" role="status" data-testid="work-hotspots-loading">正在加载分析输入 …</p>
            ) : hotspots.length === 0 ? (
              <p className="sn-brief-empty">暂无资讯输入。</p>
            ) : (
              <div className="sn-source-list">
                {hotspots.slice(0, 3).map(h => (
                  <button key={h.id} type="button" className="sn-source-item" onClick={() => props.onOpenHotspot(h.id)}>
                    <span className="sn-source-logo">{h.source?.[0] ?? '·'}</span>
                    <span className="sn-source-info">
                      <strong>{h.title}</strong>
                      <small>{h.source}</small>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
