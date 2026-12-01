// v0.8.10 P3: 知识沉淀链面板 — 已确认情报 → 知识 draft → 待发布队列.
// 挂在 KnowledgeView 顶部 (四菜单区块, 不新开一级入口).
import { useCallback, useEffect, useState } from 'react';
import type { Knowledge } from '../../api/v1';
import { publishKnowledge } from '../../api/v1';
import {
  listIntakeCandidates, generateKnowledge, generateKnowledgeBatch, listIntakeQueue,
  type IntakeCandidate,
} from '../../api/knowledgeIntake';
import { useToast } from '../../primitives/Toast';

const KIND_LABELS: Record<string, string> = {
  intel_brief: '情报简报',
  detection_pattern: '检测特征',
  compliance_obligation: '合规义务',
  playbook: '处置手册',
};

const DOMAIN_LABELS: Record<string, string> = {
  vulnerability: '漏洞',
  threat_intel: '威胁情报',
  compliance_regulatory: '合规监管',
  security_tech: '安全技术',
};

function kindLabel(kind: string): string {
  return KIND_LABELS[kind] ?? kind;
}

export function KnowledgeIntakeBlock({ onChanged }: { onChanged?: () => void }) {
  const [candidates, setCandidates] = useState<IntakeCandidate[]>([]);
  const [queue, setQueue] = useState<Knowledge[]>([]);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [batching, setBatching] = useState(false);
  const toast = useToast();

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [c, q] = await Promise.all([listIntakeCandidates(20), listIntakeQueue(50)]);
      setCandidates(c.items);
      setQueue(q.items);
    } catch {
      // 面板级失败不阻塞下方经验库列表
      setCandidates([]);
      setQueue([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const onGenerate = async (c: IntakeCandidate) => {
    setBusyId(c.id);
    try {
      const r = await generateKnowledge(c.id, c.suggested_kind);
      toast.show({
        type: 'success',
        message: r.idempotent ? '该情报已有草稿，未重复生成' : `已生成「${kindLabel(r.knowledge.kind)}」草稿`,
      });
      await refresh();
      onChanged?.();
    } catch (e) {
      toast.show({ type: 'error', message: e instanceof Error ? e.message : '知识生成失败' });
    } finally {
      setBusyId(null);
    }
  };

  const onGenerateBatch = async () => {
    setBatching(true);
    try {
      const r = await generateKnowledgeBatch();
      toast.show({
        type: r.failed.length ? 'error' : 'success',
        message: r.processed === 0
          ? '暂无待沉淀候选'
          : `批量沉淀：新增 ${r.created} 条草稿` +
            (r.idempotent ? ` · 幂等跳过 ${r.idempotent}` : '') +
            (r.failed.length ? ` · ${r.failed.length} 条失败` : ''),
      });
      await refresh();
      onChanged?.();
    } catch (e) {
      toast.show({ type: 'error', message: e instanceof Error ? e.message : '批量沉淀失败' });
    } finally {
      setBatching(false);
    }
  };

  const onPublish = async (k: Knowledge) => {
    setBusyId(k.id);
    try {
      await publishKnowledge(k.id, { expected_revision: k.revision ?? 1 });
      toast.show({ type: 'success', message: '已发布' });
      await refresh();
      onChanged?.();
    } catch (e) {
      toast.show({ type: 'error', message: e instanceof Error ? e.message : '发布失败' });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="rounded-lg border p-4 space-y-3" style={{ borderColor: 'var(--line)' }}>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
          情报沉淀{loading && <span className="ml-2 text-xs font-normal" style={{ color: 'var(--text-muted)' }}>同步中…</span>}
        </h3>
        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
          {candidates.length} 条候选 · {queue.length} 条待发布
        </span>
        <button
          type="button"
          data-testid="intake-generate-batch"
          className="px-3 py-1 text-xs rounded shrink-0"
          style={{ background: 'var(--mint)', color: 'var(--text-on-light)' }}
          disabled={batching || loading || candidates.length === 0}
          onClick={() => void onGenerateBatch()}
        >
          {batching ? '批量沉淀中…' : '批量沉淀 (≤10 条)'}
        </button>
      </div>

      {candidates.length === 0 ? (
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>暂无已确认情报待沉淀。</p>
      ) : (
        <ul className="space-y-2">
          {candidates.map((c) => (
            <li key={c.id} className="flex items-center justify-between gap-3 text-sm">
              <div className="min-w-0">
                <div className="truncate" style={{ color: 'var(--text-primary)' }}>
                  {c.summary || c.id}
                </div>
                <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                  {DOMAIN_LABELS[c.intel_domain] ?? c.intel_domain} · {kindLabel(c.suggested_kind)} · 置信 {Math.round(c.confidence * 100)}%
                </div>
              </div>
              <button
                type="button"
                className="px-3 py-1 text-xs rounded shrink-0"
                style={{ background: 'var(--mint)', color: 'var(--text-on-light)' }}
                disabled={busyId !== null}
                onClick={() => void onGenerate(c)}
              >
                {busyId === c.id ? '生成中…' : '沉淀为知识'}
              </button>
            </li>
          ))}
        </ul>
      )}

      {queue.length > 0 && (
        <div className="pt-2 space-y-2" style={{ borderTop: '1px solid var(--line)' }}>
          <div className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>待发布</div>
          <ul className="space-y-2">
            {queue.map((k) => (
              <li key={k.id} className="flex items-center justify-between gap-3 text-sm">
                <div className="min-w-0">
                  <div className="truncate" style={{ color: 'var(--text-primary)' }}>{k.title}</div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {kindLabel(k.kind)} · 溯源情报 {k.source_intel_id}
                  </div>
                </div>
                <button
                  type="button"
                  className="px-3 py-1 text-xs rounded shrink-0"
                  style={{ background: 'var(--mint)', color: 'var(--text-on-light)' }}
                  disabled={busyId !== null}
                  onClick={() => void onPublish(k)}
                >
                  {busyId === k.id ? '发布中…' : '发布'}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}