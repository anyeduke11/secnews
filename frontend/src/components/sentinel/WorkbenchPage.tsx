/**
 * WorkbenchPage — /work 工作台 (V9-B4 / DEV-0472, 设计源 demo `#page-workbench`)
 *
 * V9 结构: pagehead → 双 tab (今日简报 / 本周行动) → 两个 tab 内容。
 * 数据全部真实接线, 零 localStorage mock:
 *  - 今日简报   GET /api/v1/workflow/briefs (body_md 真实 AI 简报 + stats)
 *  - 运行分析   POST /api/v1/workflow/briefs/generate (demo「运行分析」的真实对应)
 *  - 上下文/输入 GET /api/hotspots (真实头条 + top3)
 *  - 行动清单   GET /api/v1/advice (草稿建议 + counts)
 *  - 四步工作流 usePipe().pipe.funnel (kl:* 真实计数)
 *  - 本周行动   GET /api/v1/workflow/slas
 *  - 能力验证   hotspots.total / knowledge since total / advice draft / reviews due
 *  - 能力证据   GET /api/v1/workbench/kpi (WorkbenchKpiPanel)
 * 既有 NAV3 能力区块卡 / KPI / 已挡条目全部保留 (挂在本周行动 tab)。
 *
 * 已登记偏离 (DEV-0472): demo 的「沉淀到知识库」按钮无对应真实端点 (v1 知识写入需
 * case/judgment/action/cve 四元组, 与简报不匹配) → 不实现假按钮; 「成长报告」drawer
 * (本地统计) → 跳既有 /report; 「AI 分析置信度」→ 真实「情报确认率」代理指标。
 */
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { listAdvice, type AdviceDraft } from '../../api/advice';
import { listHotspots } from '../../api/hotspots';
import { listKnowledgeItems } from '../../api/knowledge';
import { listDueReviews } from '../../api/action';
import {
  generateWorkflowBrief, listWorkflowBriefs, listWorkflowSlas,
  type SlaRow, type WorkflowBrief,
} from '../../api/workflow';
import type { HotspotItem } from '../../types';
import { fetchIngested24h, fetchPipe } from '../../shell/pipe';
import type { PipeSnapshot } from '../../shell/types';
import { SentinelShell } from '../../shell/AppShell';
import { trackNav } from '../../lib/navTrack';
import { sumAdviceCounts } from './work/workModel';
import { WorkBriefTab } from './work/WorkBriefTab';
import { WorkActionTab, type AbilityCell } from './work/WorkActionTab';
import './sentinel.css';

type WorkTab = 'brief' | 'actions';

export function WorkbenchPage() {
  const navigate = useNavigate();
  // 页面组件体在 PipeProvider 之外 (壳内子树才可读 context), 四步状态需自拉心跳快照
  const [pipe, setPipe] = useState<PipeSnapshot | null>(null);
  const [tab, setTab] = useState<WorkTab>('brief');
  const [briefs, setBriefs] = useState<WorkflowBrief[]>([]);
  const [briefLoading, setBriefLoading] = useState(true);
  const [hotspots, setHotspots] = useState<HotspotItem[]>([]);
  const [todayIntel, setTodayIntel] = useState<number | null>(null);
  const [advice, setAdvice] = useState<AdviceDraft[]>([]);
  const [adviceCounts, setAdviceCounts] = useState<Record<string, number> | null>(null);
  const [knowledgeTotal, setKnowledgeTotal] = useState<number | null>(null);
  const [reviewsDue, setReviewsDue] = useState<number | null>(null);
  const [slas, setSlas] = useState<SlaRow[]>([]);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  const loadBriefs = useCallback(async () => {
    try {
      const res = await listWorkflowBriefs(7);
      setBriefs(Array.isArray(res.items) ? res.items : []);
    } catch {
      setBriefs([]);
    } finally {
      setBriefLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    void loadBriefs();
    void fetchPipe().then(p => { if (alive) setPipe(p); }).catch(() => {});
    Promise.allSettled([
      // 上下文/分析输入 = 7d top3 (工作台需要比 24h 更宽的上下文; 「今日情报」格单独走 24h)
      listHotspots({ limit: 3 }),
      listAdvice({ status: 'draft', limit: 5 }),
      // knowledge/items 的 total = count_items(domain), **不含 since 过滤** (api/knowledge_items.py)
      // → 只能当「知识库条目总数」, 不能声称「近 7 日新增」(F5 复核 V9-B4-B #2)
      listKnowledgeItems({ limit: 1 }),
      listDueReviews(50),
      listWorkflowSlas({ limit: 8 }),
      // 今日情报格必须 24h 口径 (hotspots 默认 time_range=7d)
      fetchIngested24h(),
    ]).then(([hs, ad, ki, rv, sl, ing]) => {
      if (!alive) return;
      if (hs.status === 'fulfilled') {
        setHotspots(Array.isArray(hs.value.items) ? hs.value.items : []);
      }
      if (ad.status === 'fulfilled') {
        setAdvice(Array.isArray(ad.value.items) ? ad.value.items : []);
        setAdviceCounts(ad.value.counts ?? null);
      }
      if (ki.status === 'fulfilled') setKnowledgeTotal(ki.value.total ?? 0);
      if (rv.status === 'fulfilled') setReviewsDue(Array.isArray(rv.value.items) ? rv.value.items!.length : 0);
      if (sl.status === 'fulfilled') setSlas(Array.isArray(sl.value.items) ? sl.value.items : []);
      if (ing.status === 'fulfilled') setTodayIntel(ing.value);
    });
    return () => { alive = false; };
  }, [loadBriefs]);

  /** demo「运行分析」= 真实生成今日简报 (POST generate, 幂等命中既有则 created=false) */
  const runAnalysis = useCallback(async () => {
    setRunning(true);
    setRunError(null);
    try {
      await generateWorkflowBrief();
      await loadBriefs();
      // 生成后漏斗计数可能变化, 重拉心跳 (四步状态数据源)
      void fetchPipe().then(setPipe).catch(() => {});
      setTab('brief');
    } catch (e) {
      setRunError(e instanceof Error ? e.message : '生成简报失败');
    } finally {
      setRunning(false);
    }
  }, [loadBriefs]);

  const brief = briefs[0] ?? null;
  const ability: AbilityCell[] = [
    { label: '今日情报', value: todayIntel, note: '24h 收录' },
    { label: '知识库条目', value: knowledgeTotal, note: '全量总数' },
    { label: '待确认建议', value: adviceCounts ? sumAdviceCounts(adviceCounts, 'draft') : null, note: 'advice 草稿' },
    { label: '到期复习', value: reviewsDue, note: 'SM-2 队列' },
  ];

  /** 能力区块埋点 (原 WorkbenchPage advice 卡片的 card_click 承接, F5 复核 V9-B4-B #4) */
  const goAction = useCallback((adviceId?: string) => {
    trackNav('card_click', {
      target: adviceId ? `advice:${adviceId}` : 'work_action', path: '/action', layer: 'work',
    });
    navigate('/action');
  }, [navigate]);

  return (
    <SentinelShell layer="work">
      <section className="sn-work" aria-label="工作台">
        {/* pagehead (demo `#page-workbench` 头部) */}
        <div className="sn-pagehead">
          <div>
            <div className="sn-eyebrow dim">AI OPERATIONS / 02</div>
            <h1>AI 解读<span className="sn-dot-accent">.</span></h1>
            <p>从发现信号到掌握能力，在一条连续工作流中完成阅读、理解与实践。</p>
          </div>
          <div className="sn-head-actions">
            <button type="button" className="sn-ghostbtn" onClick={() => navigate('/')}>返回资讯</button>
            <button type="button" className="sn-ghostbtn" onClick={() => navigate('/report')}>成长报告</button>
            <button type="button" className="sn-primary-btn" disabled={running} onClick={() => void runAnalysis()}>
              {running ? '分析中…' : '运行分析'}
            </button>
          </div>
        </div>
        {runError && <p className="sn-run-error" role="alert">{runError}</p>}

        <div className="sn-work-tabs" role="tablist" aria-label="工作台视图">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'brief'}
            className={`sn-work-tab ${tab === 'brief' ? 'active' : ''}`}
            onClick={() => setTab('brief')}
          >今日简报</button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'actions'}
            className={`sn-work-tab ${tab === 'actions' ? 'active' : ''}`}
            onClick={() => setTab('actions')}
          >本周行动</button>
        </div>

        {tab === 'brief' ? (
          <WorkBriefTab
            brief={brief}
            briefLoading={briefLoading}
            hotspots={hotspots}
            advice={advice}
            adviceCounts={adviceCounts}
            pipe={pipe}
            onOpenHotspot={id => navigate(`/deep/hotspot/${id}`)}
            onGoIntel={() => navigate('/')}
            onGoAction={goAction}
          />
        ) : (
          <WorkActionTab
            advice={advice}
            adviceCounts={adviceCounts}
            slas={slas}
            ability={ability}
            knowledgeTotal={knowledgeTotal}
            onGoAction={goAction}
          />
        )}
      </section>
    </SentinelShell>
  );
}

export default WorkbenchPage;
