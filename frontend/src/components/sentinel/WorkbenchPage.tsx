/**
 * WorkbenchPage — /work 工作台 (V9-B4 / DEV-0472, 设计源 demo `#page-workbench`)
 *
 * V9 结构: pagehead → 双 tab (今日简报 / 本周行动) → 两个 tab 内容。
 * 数据全部真实接线, 零 localStorage mock:
 *  - 今日简报   GET /api/v1/workflow/briefs (body_md 真实 AI 简报 + stats)
 *  - 运行分析   POST /api/v1/workflow/briefs/generate
 *  - 上下文/输入 GET /api/hotspots
 *  - 行动清单   GET /api/v1/advice
 *  - 四步工作流 usePipe().pipe.funnel
 *  - 本周行动   GET /api/v1/workflow/slas
 *  - 能力验证   hotspots / knowledge / advice / reviews 真实计数
 *  - 能力证据   GET /api/v1/workbench/kpi
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { listAdvice, type AdviceDraft } from '../../api/advice';
import { listHotspots } from '../../api/hotspots';
import { listKnowledgeItems } from '../../api/knowledge';
import { listDueReviews } from '../../api/action';
import {
  generateWorkflowBrief, listWorkflowBriefs, listWorkflowSlas,
  type SlaRow, type WorkflowBrief,
} from '../../api/workflow';
import type { HotspotItem } from '../../types';
import { fetchRolling24h, usePipe } from '../../shell/pipe';
import { SentinelShell } from '../../shell/AppShell';
import { trackNav } from '../../lib/navTrack';
import { sumAdviceCounts } from './work/workModel';
import { WorkBriefTab } from './work/WorkBriefTab';
import { WorkActionTab, type AbilityCell } from './work/WorkActionTab';
import { DailyCockpit } from './work/DailyCockpit';
import { ApprovalStepper } from './work/ApprovalStepper';
import './sentinel.css';
import { useTablistNav, tabIdOf, panelIdOf } from '../../hooks/useTablistNav';

type WorkTab = 'brief' | 'actions';

// D-5 (DEV-0514): tablist 键盘导航键序
const WORK_TAB_KEYS: WorkTab[] = ['brief', 'actions'];

function errText(e: unknown, fallback: string): string {
  return e instanceof Error && e.message ? e.message : fallback;
}

/**
 * 异步加载竞态守卫: 每次发起请求递增编号, 只有最新一次请求的结果允许写入状态;
 * 组件卸载后的过期响应同样丢弃, 避免旧响应覆盖重试后的新状态。
 */
function useRequestGuard(): () => () => boolean {
  const seqRef = useRef(0);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);
  return useCallback(() => {
    const id = ++seqRef.current;
    return () => mountedRef.current && id === seqRef.current;
  }, []);
}

export function WorkbenchPage() {
  // SentinelShell 内部的 PipeProvider 位于本组件子树之下, 页面状态组件需作为
  // children 渲染才能通过 usePipe() 读到壳层共享的严格/宽容管道状态 (避免首载重复拉取)。
  return (
    <SentinelShell layer="work">
      <WorkbenchContent />
    </SentinelShell>
  );
}

function WorkbenchContent() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { pipe, loading: pipeLoading, error: pipeError, errorTrace: pipeErrorTrace, reload: reloadPipe } = usePipe();
  // PRD §5.5 生产工作台追加批次: `?tab=` 透传 (兼容 tab=action / 历史 tab=actions), URL 即视图状态
  const tabParam = searchParams.get('tab');
  const tab: WorkTab = tabParam === 'action' || tabParam === 'actions' ? 'actions' : 'brief';
  const setTab = useCallback((next: WorkTab) => {
    setSearchParams(prev => {
      const params = new URLSearchParams(prev);
      if (next === 'actions') params.set('tab', 'action');
      else params.delete('tab');
      return params;
    }, { replace: true });
  }, [setSearchParams]);
  const onTablistKeyDown = useTablistNav<WorkTab>({
    keys: WORK_TAB_KEYS,
    active: tab,
    onSelect: setTab,
    tabId: k => tabIdOf('work', k),
  });
  const [briefs, setBriefs] = useState<WorkflowBrief[]>([]);
  const [briefLoading, setBriefLoading] = useState(true);
  const [briefError, setBriefError] = useState<string | null>(null);
  const [hotspots, setHotspots] = useState<HotspotItem[]>([]);
  const [hotspotsLoading, setHotspotsLoading] = useState(true);
  const [hotspotsError, setHotspotsError] = useState<string | null>(null);
  const [todayIntel, setTodayIntel] = useState<number | null>(null);
  const [intelLoading, setIntelLoading] = useState(true);
  const [intelError, setIntelError] = useState<string | null>(null);
  const [advice, setAdvice] = useState<AdviceDraft[]>([]);
  const [adviceCounts, setAdviceCounts] = useState<Record<string, number> | null>(null);
  const [adviceLoading, setAdviceLoading] = useState(true);
  const [adviceError, setAdviceError] = useState<string | null>(null);
  const [knowledgeTotal, setKnowledgeTotal] = useState<number | null>(null);
  const [knowledgeLoading, setKnowledgeLoading] = useState(true);
  const [knowledgeError, setKnowledgeError] = useState<string | null>(null);
  const [reviewsDue, setReviewsDue] = useState<number | null>(null);
  const [reviewsLoading, setReviewsLoading] = useState(true);
  const [reviewsError, setReviewsError] = useState<string | null>(null);
  const [slas, setSlas] = useState<SlaRow[]>([]);
  const [slasLoading, setSlasLoading] = useState(true);
  const [slaError, setSlaError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const nextBriefRequest = useRequestGuard();
  const nextAdviceRequest = useRequestGuard();
  const nextSlaRequest = useRequestGuard();
  const nextHotspotsRequest = useRequestGuard();
  const nextIntelRequest = useRequestGuard();
  const nextKnowledgeRequest = useRequestGuard();
  const nextReviewsRequest = useRequestGuard();

  const loadBriefs = useCallback(async () => {
    const isCurrent = nextBriefRequest();
    setBriefLoading(true);
    setBriefError(null);
    try {
      const res = await listWorkflowBriefs(7);
      if (!isCurrent()) return;
      setBriefs(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      if (!isCurrent()) return;
      setBriefs([]);
      setBriefError(e instanceof Error ? e.message : '今日简报加载失败');
    } finally {
      if (isCurrent()) setBriefLoading(false);
    }
  }, [nextBriefRequest]);

  const loadAdvice = useCallback(async () => {
    const isCurrent = nextAdviceRequest();
    setAdviceLoading(true);
    setAdviceError(null);
    try {
      const res = await listAdvice({ status: 'draft', limit: 5 });
      if (!isCurrent()) return;
      setAdvice(Array.isArray(res.items) ? res.items : []);
      setAdviceCounts(res.counts ?? null);
    } catch (e) {
      if (!isCurrent()) return;
      // 诚实状态 (P1): 请求失败必须显示错误 + 可重试, 不得伪装成「暂无待确认建议」
      setAdvice([]);
      setAdviceCounts(null);
      setAdviceError(errText(e, '行动建议加载失败'));
    } finally {
      if (isCurrent()) setAdviceLoading(false);
    }
  }, [nextAdviceRequest]);

  const loadSlas = useCallback(async () => {
    const isCurrent = nextSlaRequest();
    setSlasLoading(true);
    setSlaError(null);
    try {
      const res = await listWorkflowSlas({ limit: 8 });
      if (!isCurrent()) return;
      setSlas(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      if (!isCurrent()) return;
      setSlas([]);
      setSlaError(errText(e, 'SLA 队列加载失败'));
    } finally {
      if (isCurrent()) setSlasLoading(false);
    }
  }, [nextSlaRequest]);

  const loadHotspots = useCallback(async () => {
    const isCurrent = nextHotspotsRequest();
    setHotspotsLoading(true);
    setHotspotsError(null);
    try {
      const res = await listHotspots({ limit: 3 });
      if (!isCurrent()) return;
      setHotspots(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      if (!isCurrent()) return;
      setHotspots([]);
      setHotspotsError(errText(e, '资讯输入加载失败'));
    } finally {
      if (isCurrent()) setHotspotsLoading(false);
    }
  }, [nextHotspotsRequest]);

  // 能力验证三项各自独立加载/重试: 单格失败只重拉该端点, 不再整链重拉三项 context。
  const loadTodayIntel = useCallback(async () => {
    const isCurrent = nextIntelRequest();
    setIntelLoading(true);
    setIntelError(null);
    try {
      const value = await fetchRolling24h();
      if (!isCurrent()) return;
      setTodayIntel(value);
    } catch (e) {
      if (!isCurrent()) return;
      setTodayIntel(null);
      setIntelError(errText(e, '今日情报计数加载失败'));
    } finally {
      if (isCurrent()) setIntelLoading(false);
    }
  }, [nextIntelRequest]);

  const loadKnowledgeTotal = useCallback(async () => {
    const isCurrent = nextKnowledgeRequest();
    setKnowledgeLoading(true);
    setKnowledgeError(null);
    try {
      const res = await listKnowledgeItems({ limit: 1 });
      if (!isCurrent()) return;
      setKnowledgeTotal(res.total ?? 0);
    } catch (e) {
      if (!isCurrent()) return;
      setKnowledgeTotal(null);
      setKnowledgeError(errText(e, '知识库计数加载失败'));
    } finally {
      if (isCurrent()) setKnowledgeLoading(false);
    }
  }, [nextKnowledgeRequest]);

  const loadReviewsDue = useCallback(async () => {
    const isCurrent = nextReviewsRequest();
    setReviewsLoading(true);
    setReviewsError(null);
    try {
      const res = await listDueReviews(50);
      if (!isCurrent()) return;
      setReviewsDue(Array.isArray(res.items) ? res.items.length : 0);
    } catch (e) {
      if (!isCurrent()) return;
      setReviewsDue(null);
      setReviewsError(errText(e, '到期复习加载失败'));
    } finally {
      if (isCurrent()) setReviewsLoading(false);
    }
  }, [nextReviewsRequest]);

  useEffect(() => {
    void loadBriefs();
    void loadAdvice();
    void loadSlas();
    void loadHotspots();
    void loadTodayIntel();
    void loadKnowledgeTotal();
    void loadReviewsDue();
  }, [loadBriefs, loadAdvice, loadSlas, loadHotspots, loadTodayIntel, loadKnowledgeTotal, loadReviewsDue]);

  const runAnalysis = useCallback(async () => {
    setRunning(true);
    setRunError(null);
    try {
      await generateWorkflowBrief();
      await loadBriefs();
      reloadPipe();
      setTab('brief');
    } catch (e) {
      setRunError(e instanceof Error ? e.message : '生成简报失败');
    } finally {
      setRunning(false);
    }
  }, [loadBriefs, reloadPipe, setTab]);

  const brief = briefs[0] ?? null;
  const ability: AbilityCell[] = [
    {
      label: '今日情报', value: todayIntel, note: '滚动 24h 收录',
      loading: intelLoading, error: intelError, onRetry: loadTodayIntel,
    },
    {
      label: '知识库条目', value: knowledgeTotal, note: '全量总数',
      loading: knowledgeLoading, error: knowledgeError, onRetry: loadKnowledgeTotal,
    },
    {
      label: '待确认建议',
      value: adviceCounts ? sumAdviceCounts(adviceCounts, 'draft') : null,
      note: 'advice 草稿',
      loading: adviceLoading,
      error: adviceError,
      onRetry: loadAdvice,
    },
    {
      label: '到期复习', value: reviewsDue, note: 'SM-2 队列',
      loading: reviewsLoading, error: reviewsError, onRetry: loadReviewsDue,
    },
  ];

  const goAction = useCallback((adviceId?: string) => {
    trackNav('card_click', {
      target: adviceId ? `advice:${adviceId}` : 'work_action', path: '/action', layer: 'work',
    });
    // 交互闭环: 带上 advice_id, /action 建议队列据此定位并高亮该条建议
    navigate(adviceId ? `/action?advice_id=${encodeURIComponent(adviceId)}` : '/action');
  }, [navigate]);

  return (
    <section className="sn-work" aria-label="工作台">
        <div className="sn-pagehead">
          <div>
            <div className="sn-eyebrow dim">AI OPERATIONS / 02</div>
            <h1>AI 解读<span className="sn-dot-accent">.</span></h1>
            <p>从发现信号到掌握能力，在一条连续工作流中完成阅读、理解与实践。</p>
          </div>
          <div className="sn-head-actions">
            <button type="button" className="sn-ghostbtn" onClick={() => navigate('/')}>返回资讯</button>
            <button type="button" className="sn-ghostbtn" onClick={() => navigate('/report')}>报告</button>
            <button type="button" className="sn-primary-btn" disabled={running} onClick={() => void runAnalysis()}>
              {running ? '分析中…' : '运行分析'}
            </button>
          </div>
        </div>
        {runError && <p className="sn-run-error" role="alert">{runError}</p>}

        {/* v0.10.0 FR-1: 今日三件事（待研判/待执行/待复用） */}
        <DailyCockpit />

        {/* v0.11.0 FR-5: 审批一屏六步 stepper (8跳→1屏, 每步人工闸+回执+审计) */}
        <ApprovalStepper />

        <div className="sn-work-tabs" role="tablist" aria-label="工作台视图" onKeyDown={onTablistKeyDown}>
          <button
            type="button"
            id={tabIdOf('work', 'brief')}
            role="tab"
            aria-selected={tab === 'brief'}
            aria-controls={panelIdOf('work', 'brief')}
            tabIndex={tab === 'brief' ? 0 : -1}
            className={`sn-work-tab ${tab === 'brief' ? 'active' : ''}`}
            onClick={() => setTab('brief')}
          >今日简报</button>
          <button
            type="button"
            id={tabIdOf('work', 'actions')}
            role="tab"
            aria-selected={tab === 'actions'}
            aria-controls={panelIdOf('work', 'actions')}
            tabIndex={tab === 'actions' ? 0 : -1}
            className={`sn-work-tab ${tab === 'actions' ? 'active' : ''}`}
            onClick={() => setTab('actions')}
          >本周行动</button>
        </div>

        <div role="tabpanel" id={panelIdOf('work', tab)} aria-labelledby={tabIdOf('work', tab)}>
        {tab === 'brief' ? (
          <WorkBriefTab
            brief={brief}
            briefLoading={briefLoading}
            briefError={briefError}
            onRetryBrief={loadBriefs}
            hotspots={hotspots}
            hotspotsLoading={hotspotsLoading}
            hotspotsError={hotspotsError}
            onRetryHotspots={loadHotspots}
            advice={advice}
            adviceCounts={adviceCounts}
            adviceLoading={adviceLoading}
            adviceError={adviceError}
            onRetryAdvice={loadAdvice}
            pipe={pipeError || pipeLoading ? null : pipe}
            pipeLoading={pipeLoading}
            pipeError={pipeError}
            pipeErrorTrace={pipeErrorTrace}
            onRetryPipe={reloadPipe}
            onOpenHotspot={id => navigate(`/deep/hotspot/${id}`)}
            onGoIntel={() => navigate('/')}
            onGoAction={goAction}
          />
        ) : (
          <WorkActionTab
            advice={advice}
            adviceCounts={adviceCounts}
            adviceLoading={adviceLoading}
            adviceError={adviceError}
            onRetryAdvice={loadAdvice}
            slas={slas}
            slasLoading={slasLoading}
            slaError={slaError}
            onRetrySlas={loadSlas}
            ability={ability}
            knowledgeTotal={knowledgeTotal}
            onGoAction={goAction}
          />
        )}
        </div>
    </section>
  );
}

export default WorkbenchPage;
