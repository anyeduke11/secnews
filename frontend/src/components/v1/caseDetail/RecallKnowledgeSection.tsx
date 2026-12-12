/**
 * RecallKnowledgeSection — D3 SK-05 自动召回区块 + v0.11.0 FR-7 复用回执三动作
 * (采用/跳过/拒绝, 逐条写 v1_knowledge_adoptions 产生回执; 采用触发召回 boost)
 * (B5 续拆: 自 CaseDetail.tsx 原样搬运; FR-7 起 adoptedIds 升级为 decisions 三态)
 */
import { Icon } from '../../../primitives/Icon';
import type { KnowledgeRecallCandidate, RecallDecision } from '../../../api/v1';
import { Badge } from './CaseBadge';

export type { RecallDecision } from '../../../api/v1';

interface Props {
  candidates: KnowledgeRecallCandidate[];
  decisions: Record<string, RecallDecision>;
  onDecision: (k: KnowledgeRecallCandidate, decision: RecallDecision) => void;
}

const DECISION_BADGE: Record<RecallDecision, { label: string; color: 'green' | 'gray' | 'red' }> = {
  adopted: { label: '已采用', color: 'green' },
  skipped: { label: '已跳过', color: 'gray' },
  rejected: { label: '已拒绝', color: 'red' },
};

export function RecallKnowledgeSection({ candidates, decisions, onDecision }: Props) {
  if (candidates.length === 0) return null;
  return (
    <div className="p-4 rounded-lg border" style={{ background: 'color-mix(in srgb, var(--color-info) 6%, transparent)', borderColor: 'var(--line)' }}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h3 className="font-semibold" style={{ color: 'var(--text-primary)' }}>
          召回知识 (自动){' '}
          <span className="text-xs font-normal" style={{ color: 'var(--text-muted)' }}>
            {candidates.length} 条 · 按本事项文本匹配 · 三动作产生复用回执 (采用→boost)
          </span>
        </h3>
      </div>
      <ul className="space-y-2">
        {candidates.map(k => {
          // 本会话内存决策优先; 既有决策由候选 my_decision 回填 (跨刷新徽标成立)
          const decided = decisions[k.id] ?? k.my_decision;
          return (
            <li key={k.id} className="flex items-start justify-between gap-3 p-3 rounded border" style={{ borderColor: 'var(--line)' }}>
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{k.title}</div>
                <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                  {k.kind} · {k.reasons.join('；')}
                </div>
              </div>
              {decided ? (
                <Badge color={DECISION_BADGE[decided].color}>
                  <span className="inline-flex items-center gap-1">
                    <Icon name={decided === 'adopted' ? 'check' : 'x'} size={11} />
                    {DECISION_BADGE[decided].label}
                  </span>
                </Badge>
              ) : (
                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    type="button"
                    onClick={() => onDecision(k, 'adopted')}
                    className="text-xs px-2.5 py-1 rounded font-medium focus-ring"
                    style={{ background: 'var(--color-success)', color: 'var(--text-on-success)' }}
                    data-testid="recall-adopt-btn"
                  >
                    采用
                  </button>
                  <button
                    type="button"
                    onClick={() => onDecision(k, 'skipped')}
                    className="text-xs px-2.5 py-1 rounded font-medium focus-ring border"
                    style={{ borderColor: 'var(--line)', color: 'var(--text-muted)' }}
                    data-testid="recall-skip-btn"
                  >
                    跳过
                  </button>
                  <button
                    type="button"
                    onClick={() => onDecision(k, 'rejected')}
                    className="text-xs px-2.5 py-1 rounded font-medium focus-ring border"
                    style={{ borderColor: 'var(--line)', color: 'var(--color-danger)' }}
                    data-testid="recall-reject-btn"
                  >
                    拒绝
                  </button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
