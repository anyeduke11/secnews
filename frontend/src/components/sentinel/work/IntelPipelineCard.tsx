/**
 * work/IntelPipelineCard — 资讯准入流水线状态卡 (DEV-0532)
 *
 * 位置: /work「今日简报」tab 顶部, 上下文条下方。
 * 目的: 让 owner 一眼看到「收了多少 → 判了多少 → 成型多少」, 而不是只看
 * 一个「今日情报 N 条」。技术状态在后端, 这里只用人话 (STAGE_LABEL)。
 *
 * 数据: GET /api/intel-gate/status (计数) + POST /api/intel-gate/run (手动跑一批)。
 * 零 mock: 拿不到数据就显示「—」与原因, 不用假数字。
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  getGateStatus,
  listGateItems,
  runGateBatch,
  stageLabel,
  type GateStatusResponse,
  type IntelGateItem,
} from '../../../api/intelGate';

export function IntelPipelineCard() {
  const [stats, setStats] = useState<GateStatusResponse | null>(null);
  const [samples, setSamples] = useState<IntelGateItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [runMsg, setRunMsg] = useState<string | null>(null);
  const seqRef = useRef(0);

  const load = useCallback(async () => {
    const seq = ++seqRef.current;
    setLoading(true);
    setError(null);
    try {
      const [s, items] = await Promise.all([
        getGateStatus(),
        listGateItems({ enrich_status: 'ready', limit: 3 }),
      ]);
      if (seq !== seqRef.current) return;
      setStats(s);
      setSamples(items.items || []);
    } catch (e) {
      if (seq !== seqRef.current) return;
      // 失败/重试中不保留旧计数, 也不把未知画成 0
      setStats(null);
      setSamples([]);
      setError(e instanceof Error ? e.message : '流水线状态加载失败');
    } finally {
      if (seq === seqRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const onRun = useCallback(async () => {
    setRunning(true);
    setRunMsg(null);
    try {
      const r = await runGateBatch({ gate_limit: 10, enrich_limit: 4 });
      if (r.gate.skipped || r.enrich.skipped) {
        // 让行 ≠ 没有新资讯: 另有批次在跑 (定时任务或另一窗口), 说清楚而不是显示 0。
        setRunMsg('已有批次在运行, 本次让行; 稍后会自动推进, 无需重复点击');
      } else {
        setRunMsg(
          `本轮判别 ${r.gate.claimed} 条 (入选 ${r.gate.allowed} / 筛除 ${r.gate.rejected})` +
          `, 加工 ${r.enrich.claimed} 条 (成型 ${r.enrich.ready} / 部分 ${r.enrich.partial})`,
        );
      }
      await load();
    } catch (e) {
      setRunMsg(e instanceof Error ? e.message : '运行失败');
    } finally {
      setRunning(false);
    }
  }, [load]);

  const gate = stats?.gate;
  const enrich = stats?.enrich;
  const total = gate ? gate.pending + gate.allowed + gate.rejected + gate.error : null;
  const readyRate = gate && total !== null && total > 0 && enrich
    ? Math.round(((enrich.ready + enrich.partial) / Math.max(1, gate.allowed)) * 100)
    : null;

  return (
    <section className="sn-panel sn-pipeline" aria-label="资讯准入流水线" data-testid="intel-pipeline-card">
      <div className="sn-panel-title">
        <h3>资讯准入流水线</h3>
        <span role="status">{error ? '未就绪' : loading ? '加载中…' : running ? '运行中…' : '每 10 分钟自动推进'}</span>
      </div>

      {error ? (
        <div className="sn-inline-error" role="alert" data-testid="intel-pipeline-error">
          <span>流水线状态加载失败：{error}</span>
          <button
            type="button"
            className="sn-ghostbtn"
            aria-label="重试加载资讯准入流水线状态"
            onClick={() => { void load(); }}
          >重试</button>
        </div>
      ) : (
        <>
          <div className="sn-pipeline-stages">
            <Stage label="已收录" value={total} note="全部资讯" />
            <Stage
              label="已判别"
              value={gate && total !== null ? total - gate.pending : null}
              note={gate?.backlog
                ? `待判别 ${gate.pending - gate.backlog} · 历史存量 ${gate.backlog}`
                : `待判别 ${gate?.pending ?? '—'}`}
            />
            <Stage label="已入选" value={gate?.allowed ?? null} note={`筛除 ${gate?.rejected ?? '—'}`} />
            <Stage label="已成型" value={enrich?.ready ?? null} note={`加工中 ${enrich?.processing ?? '—'} · 部分 ${enrich?.partial ?? '—'}`} />
          </div>

          <div className="sn-pipeline-foot">
            <span className="sn-pill">
              成型率 {readyRate === null ? '—' : `${readyRate}%`}
            </span>
            {gate && gate.error > 0 && (
              <span className="sn-pill" title="模型调用失败, 下一轮自动重试">
                重试中 {gate.error}
              </span>
            )}
            <button
              type="button"
              className="sn-ghostbtn"
              disabled={running}
              onClick={() => void onRun()}
            >
              {running ? '推进中…' : '立即推进一批'}
            </button>
          </div>
          {runMsg && <p className="sn-pipeline-msg">{runMsg}</p>}

          {samples.length > 0 && (
            <ul className="sn-pipeline-samples">
              {samples.map(item => (
                <li key={item.id}>
                  <span className="sn-pill">{stageLabel(item)}</span>
                  <strong>{item.enrich_payload?.title_zh || item.title}</strong>
                  {item.enrich_brief && <span>{item.enrich_brief.slice(0, 70)}…</span>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

function Stage({ label, value, note }: { label: string; value: number | null; note: string }) {
  return (
    <div className="sn-pipeline-stage">
      <small>{label}</small>
      <strong>{value === null ? '—' : value}</strong>
      <span>{note}</span>
    </div>
  );
}
