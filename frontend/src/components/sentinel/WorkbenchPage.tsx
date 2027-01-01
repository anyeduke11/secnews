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
import { useCallback, useEffect, useState } from 'react';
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
import { fetchRolling24h, fetchPipeStrict } from '../../shell/pipe';
import type { PipeSnapshot } from '../../shell/types';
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

export function WorkbenchPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [pipe, setPipe] = useState<PipeSnapshot | null>(null);
  const [pipeLoading, setPipeLoading] = useState(true);
  const [pipeError, setPipeError] = useState<string | null>(null);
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
  const [intelError, setIntelError] = useState<string | null>(null);
  const [advice, setAdvice] = useState<AdviceDraft[]>([]);
  const [adviceCounts, setAdviceCounts] = useState<Record<string, number> | null>(null);
  const [adviceLoading, setAdviceLoading] = useState(true);
  const [adviceError, setAdviceError] = useState<string | null>(null);
  const [knowledgeTotal, setKnowledgeTotal] = useState<number | null>(null);
  const [knowledgeError, setKnowledgeError] = useState<string | null>(null);
  const [reviewsDue, setReviewsDue] = useState<number | null>(null);
  const [reviewsError, setReviewsError] = useState<string | null>(null);
  const [slas, setSlas] = useState<SlaRow[]>([]);
  const [slasLoading, setSlasLoading] = useState(true);
  const [slaError, setSlaError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  const loadBriefs = useCallback(async () => {
    setBriefLoading(true);
    setBriefError(null);
    try {
      const res = await listWorkflowBriefs(7);
      setBriefs(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      setBriefError(e instanceof Error ? e.message : '今日简报加载失败');
    } finally {
      setBriefLoading(false);
    }
  }, []);

  const loadAdvice = useCallback(async () => {
    setAdviceLoading(true);
    setAdviceError(null);
    try {
      const res = await listAdvice({ status: 'draft', limit: 5 });
      setAdvice(Array.isArray(res.items) ? res.items : []);
      setAdviceCounts(res.counts ?? null);
    } catch (e) {
      // 诚实状态 (P1): 请求失败必须显示错误 + 可重试, 不得伪装成「暂无待确认建议」
      setAdvice([]);
      setAdviceCounts(null);
      setAdviceError(errText(e, '行动建议加载失败'));
    } finally {
      setAdviceLoading(false);
    }
  }, []);

  const loadSlas = useCallback(async () => {
    setSlasLoading(true);
    setSlaError(null);
    try {
      const res = await listWorkflowSlas({ limit: 8 });
      setSlas(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      setSlas([]);
      setSlaError(errText(e, 'SLA 队列加载失败'));
    } finally {
      setSlasLoading(false);
    }
  }, []);

  const loadHotspots = useCallback(async () => {
    setHotspotsLoading(true);
    setHotspotsError(null);
    try {
      const res = await listHotspots({ limit: 3 });
      setHotspots(Array.isArray(res.items) ? res.items : []);
    } catch (e) {
      setHotspots([]);
      setHotspotsError(errText(e, '资讯输入加载失败'));
    } finally {
      setHotspotsLoading(false);
    }
  }, []);

  const loadPipe = useCallback(async () => {
    setPipeLoading(true);
    setPipeError(null);
    try {
      const snapshot = await fetchPipeStrict();
      setPipe(snapshot);
    } catch (e) {
      // 诚实状态: fetchPipe 的上游失败不得被静默吞成 0 条源/空漏斗
      setPipe(null);
      setPipeError(errText(e, '分析工作流状态加载失败'));
    } finally {
      setPipeLoading(false);
    }
  }, []);

  const loadContext = useCallback(async () => {
    setIntelError(null);
    setKnowledgeError(null);
    setReviewsError(null);
    const [ki, rv, ing] = await Promise.allSettled([
      listKnowledgeItems({ limit: 1 }),
      listDueReviews(50),
      fetchRolling24h(),
    ]);
    if (ki.status === 'fulfilled') { setKnowledgeTotal(ki.value.total ?? 0); setKnowledgeError(null); }
    else { setKnowledgeTotal(null); setKnowledgeError(errText(ki.reason, '知识库计数加载失败')); }
    if (rv.status === 'fulfilled') {
      setReviewsDue(Array.isArray(rv.value.items) ? rv.value.items.length : 0);
      setReviewsError(null);
    } else { setReviewsDue(null); setReviewsError(errText(rv.reason, '到期复习加载失败')); }
    if (ing.status === 'fulfilled') { setTodayIntel(ing.value); setIntelError(null); }
    else { setTodayIntel(null); setIntelError(errText(ing.reason, '今日情报计数加载失败')); }
  }, []);

  useEffect(() => {
    void loadBriefs();
    void loadPipe();
    void loadAdvice();
    void loadSlas();
    void loadHotspots();
    void loadContext();
  }, [loadBriefs, loadPipe, loadAdvice, loadSlas, loadHotspots, loadContext]);

  const runAnalysis = useCallback(async () => {
    setRunning(true);
    setRunError(null);
    try {
      await generateWorkflowBrief();
      await loadBriefs();
      void loadPipe();
      setTab('brief');
    } catch (e) {
      setRunError(e instanceof Error ? e.message : '生成简报失败');
    } finally {
      setRunning(false);
    }
  }, [loadBriefs, loadPipe, setTab]);

  const brief = briefs[0] ?? null;
  const ability: AbilityCell[] = [
    { label: '今日情报', value: todayIntel, note: '滚动 24h 收录', error: intelError, onRetry: loadContext },
    { label: '知识库条目', value: knowledgeTotal, note: '全量总数', error: knowledgeError, onRetry: loadContext },
    {
      label: '待确认建议',
      value: adviceCounts ? sumAdviceCounts(adviceCounts, 'draft') : null,
      note: 'advice 草稿',
      error: adviceError,
      onRetry: loadAdvice,
    },
    { label: '到期复习', value: reviewsDue, note: 'SM-2 队列', error: reviewsError, onRetry: loadContext },
  ];

  const goAction = useCallback((adviceId?: string) => {
    trackNav('card_click', {
      target: adviceId ? `advice:${adviceId}` : 'work_action', path: '/action', layer: 'work',
    });
    // 交互闭环: 带上 advice_id, /action 建议队列据此定位并高亮该条建议
    navigate(adviceId ? `/action?advice_id=${encodeURIComponent(adviceId)}` : '/action');
  }, [navigate]);

  return (
    <SentinelShell layer="work">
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
            pipe={pipe}
            pipeLoading={pipeLoading}
            pipeError={pipeError}
            onRetryPipe={loadPipe}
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
    </SentinelShell>
  );
}

export default WorkbenchPage;
