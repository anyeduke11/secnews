/**
 * ActionQueueView — /action 行动队列 (B4 拆分, v0.8.11 spec §4)
 *
 * 队列四块: 判读待办 (planning_actions) · Case 队列 · 建议队列 · 审批收件箱。
 * 写操作乐观更新 + 失败回滚逻辑自原 SentinelActionPage 逐字迁出。
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { listPlanningActions, updatePlanningActionStatus } from '../../../api/action';
import { ApprovalInbox } from '../../action/ApprovalInbox';
import { CaseQueuePanel } from '../../v1/panels/CaseQueuePanel';
import { AdviceQueuePanel } from '../advice/AdviceQueuePanel';
import { ActionFloorHeader } from './ActionFloorHeader';
import { JudgingQueuePanel } from './JudgingQueuePanel';
import { ACTION_SHOWN, type ActionStatus, type PlanningAction, type WriteState } from './actionModel';
import '../sentinel.css';
import '../sentinel-action.css';

export function ActionQueueView() {
  const navigate = useNavigate();
  const [actions, setActions] = useState<PlanningAction[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionState, setActionState] = useState<Record<number, WriteState>>({});

  useEffect(() => {
    let alive = true;
    setLoading(true);
    listPlanningActions<PlanningAction>('pending')
      .then(pa => { if (alive) setActions(Array.isArray(pa) ? pa : []); })
      .catch(() => {
        if (alive) {
          setActions([]);
          setNotice('1 个数据源本次未返回，显示的是可用数据');
        }
      })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  const shownActions = useMemo(() => actions.slice(0, ACTION_SHOWN), [actions]);

  /**
   * 推进判读待办 → PUT /api/kl/planning-actions/{id}/status {status}
   * 服务端状态机只允许 pending→in_progress→completed|dismissed,
   * 因此一步「完成」需要链式两次 PUT; 中途失败则停在已确认的步骤并标 amber。
   */
  const advanceAction = useCallback(async (action: PlanningAction, target: ActionStatus) => {
    if (actionState[action.id] === 'saving') return;
    const steps: ActionStatus[] = action.status === 'pending' && target !== 'in_progress'
      ? ['in_progress', target]
      : [target];
    setActionState(s => ({ ...s, [action.id]: 'saving' }));
    let settled = action.status as ActionStatus;
    const iso = new Date().toISOString();

    for (const step of steps) {
      try {
        await updatePlanningActionStatus(action.id, step);
      } catch {
        setActions(list => list.map(a => (a.id === action.id ? { ...a, status: settled } : a)));
        setActionState(s => ({ ...s, [action.id]: 'fail' }));
        return;
      }
      settled = step;
      setActions(list => list.map(a => (a.id === action.id ? {
        ...a,
        status: step,
        completed_at: step === 'completed' ? iso : a.completed_at,
        dismissed_at: step === 'dismissed' ? iso : a.dismissed_at,
      } : a)));
    }
    setActionState(s => ({ ...s, [action.id]: target === 'completed' ? 'done' : 'dismissed' }));
  }, [actionState]);

  return (
    <section className="ac-scr" aria-label="行动队列：判读待办、案件、建议与审批">
      <ActionFloorHeader notice={notice} />

      <JudgingQueuePanel
        loading={loading}
        actions={actions}
        shownActions={shownActions}
        actionState={actionState}
        onAdvance={(action, target) => { void advanceAction(action, target); }}
        onGoCompound={() => navigate('/knowledge/compound')}
      />

      {/* R1 补挂 (2026-11-18): v1.0 能力区块 · Case 队列 (blocked 置顶, → /cases/:id 研判) */}
      <CaseQueuePanel />

      {/* v0.8.10 P4 能力区块: 场景化建议队列 (三类建议 → 确认 → 升格 Case) */}
      <AdviceQueuePanel />

      {/* v0.8.6 M1 能力区块: AI 提案审批收件箱 (用例 A; Case 页起草 → 此处人审 → 双签 Run) */}
      <ApprovalInbox />

      <p className="endnote">
        <span>行动队列 · ACTION / 01</span>
        <span>判读待办 {actions.length} 待推进</span>
        <span>指挥台见 /action/console</span>
      </p>
    </section>
  );
}

export default ActionQueueView;
