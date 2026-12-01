/**
 * ActionConsoleView — /action/console 指挥台 (B4 拆分, v0.8.11 spec §4)
 *
 * 指挥三块: 四段执行指挥台 (R-15 Case→Claim→Run→Artifact) · 副驾四卡 (M3/P1-3)
 * · 复习栈 (SM-2 评分 + 5s 撤销窗 + 键盘 1·3·5, 自原 SentinelActionPage 逐字迁出)。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getReviewStats, listDueReviews, submitReviewGrade, undoReviewGrade } from '../../../api/action';
import { CopilotCards } from '../../action/CopilotCards';
import { ActionCommandConsole } from './ActionCommandConsole';
import { ActionFloorHeader } from './ActionFloorHeader';
import { ReviewStackPanel } from './ReviewStackPanel';
import { ReviewOverlay, type RvView } from '../review/ReviewOverlay';
import {
  GRADE_DEFS, STACK_DEPTH, reviewTitle,
  type JustGraded, type ReviewRow, type ReviewStats, type WriteState,
} from './actionModel';
import '../sentinel.css';
import '../sentinel-action.css';

export function ActionConsoleView() {
  const navigate = useNavigate();

  const [reviews, setReviews] = useState<ReviewRow[]>([]);
  const [reviewStats, setReviewStats] = useState<ReviewStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [graded, setGraded] = useState(0);
  const [overlayView, setOverlayView] = useState<RvView | null>(null);
  const [justGraded, setJustGraded] = useState<JustGraded | null>(null);
  const undoTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [reviewState, setReviewState] = useState<Record<string, WriteState>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setNotice(null);
    const [rv, rs] = await Promise.all([
      listDueReviews<ReviewRow>(20, { enrich: true }).catch(() => null),
      getReviewStats<ReviewStats>().catch(() => null),
    ]);

    setReviews(rv && Array.isArray(rv.items) ? rv.items : []);
    setReviewStats(rs?.stats ?? null);
    setGraded(0);

    const failed = [rv, rs].filter(v => v == null).length;
    if (failed > 0) setNotice(`${failed} 个数据源本次未返回，显示的是可用数据`);
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  const stack = useMemo(() => reviews.slice(0, STACK_DEPTH), [reviews]);
  const top = stack[0] ?? null;

  /** 复习评分 → POST /api/reviews/{entity_type}/{entity_id}/grade {grade:0-5}
   *  成功后开启 "下次 N 天后见" 反馈与 5 秒撤销窗 (migration 120)。 */
  const gradeReview = useCallback(async (row: ReviewRow, grade: number) => {
    if (reviewState[row.id] === 'saving') return;
    setReviewState(s => ({ ...s, [row.id]: 'saving' }));
    try {
      const data = await submitReviewGrade<{ item?: ReviewRow }>(
        row.entity_type,
        row.entity_id,
        grade,
      );
      const next: ReviewRow | undefined = data?.item;
      const stillDue = !!next && new Date(next.due_at).getTime() <= Date.now();
      if (next && stillDue) {
        setReviews(list => list.map(x => (x.id === next.id ? next : x)));
      } else {
        setReviews(list => list.filter(x => x.id !== row.id));
        setReviewStats(s => (s ? { ...s, due: Math.max(0, s.due - 1) } : s));
      }
      setGraded(n => n + 1);
      setReviewState(s => ({ ...s, [row.id]: 'ok' }));
      if (undoTimer.current) clearTimeout(undoTimer.current);
      setJustGraded({
        key: row.id,
        entityType: row.entity_type,
        entityId: row.entity_id,
        title: reviewTitle(row),
        interval: typeof next?.interval === 'number' ? next.interval : null,
      });
      undoTimer.current = setTimeout(() => setJustGraded(null), 5000);
    } catch {
      setReviewState(s => ({ ...s, [row.id]: 'fail' }));
    }
  }, [reviewState]);

  /** 撤销刚才的评分 → POST undo; 成功后重拉队列; 409 (无活跃 log) 静默收窗。 */
  const undoJustGraded = useCallback(async () => {
    const jg = justGraded;
    if (!jg) return;
    if (undoTimer.current) clearTimeout(undoTimer.current);
    undoTimer.current = null;
    setJustGraded(null);
    try {
      await undoReviewGrade(jg.entityType, jg.entityId);
      await load();
    } catch {
      /* 409 等: 窗口已收起, 不打扰 */
    }
  }, [justGraded, load]);

  // 卸载清理撤销窗定时器
  useEffect(() => () => {
    if (undoTimer.current) clearTimeout(undoTimer.current);
  }, []);

  // 键盘 1/3/5 快捷评分 (面板聚焦场景; overlay 打开时由 overlay 接管按键)
  useEffect(() => {
    if (overlayView !== null) return;
    const onKey = (e: KeyboardEvent) => {
      if (!top) return;
      const el = e.target as HTMLElement | null;
      if (el && (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) || el.isContentEditable)) return;
      const hit = GRADE_DEFS.find(g => String(g.grade) === e.key);
      if (hit) gradeReview(top, hit.grade);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [overlayView, top, gradeReview]);

  return (
    <section className="ac-scr" aria-label="行动指挥台：执行、副驾与复习栈">
      <ActionFloorHeader notice={notice} />

      {/* R-15 四段执行指挥台: Case → Claim → Run → Artifact */}
      <ActionCommandConsole />

      {/* v0.8.6 M3 副驾四卡 (P1-3): 起草入口 → 审批收件箱人审 (/action) → 双签 Run + 产物 */}
      <CopilotCards />

      <ReviewStackPanel
        loading={loading}
        reviewStats={reviewStats}
        stack={stack}
        top={top}
        graded={graded}
        reviewState={reviewState}
        justGraded={justGraded}
        onGrade={(row, grade) => { void gradeReview(row, grade); }}
        onUndo={() => { void undoJustGraded(); }}
        onOpenOverlay={setOverlayView}
        onGoNews={() => navigate('/')}
      />

      <p className="endnote">
        <span>指挥台 · ACTION / 03</span>
        <span>复习 {reviewStats?.due ?? '--'} 到期</span>
        <span>{notice ?? '评分即时反馈 · 5 秒可撤销'}</span>
      </p>

      {/* 复习栈页内全屏弹层 (会话/数据/管理三视图, 零新增路由) */}
      <ReviewOverlay
        open={overlayView !== null}
        view={overlayView ?? 'session'}
        onViewChange={setOverlayView}
        onClose={() => setOverlayView(null)}
        onDataChanged={() => { void load(); }}
      />
    </section>
  );
}

export default ActionConsoleView;
