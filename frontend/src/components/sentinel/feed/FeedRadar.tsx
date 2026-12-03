/**
 * FeedRadar — V9-B3 资讯雷达区块 (DEV-0471)
 *
 * 设计源: docs/sentinel-v9-linked-demo.zip page-intel
 * (.source-alert / .daily-progress / .overview(.signal-card + .radar-wrap) / .reg-strip)。
 * demo 与 PRD 自冲突以 demo 为准 (owner 裁决⑥); @1440 层叠生效值与色值令牌化近似全录 DEV-0471。
 *
 * 数据接线 (全部只读 GET, key 前缀 'feed:' 随首页轮询统一失效):
 *  - GET /api/secnews/stats                      今日新增 / 分类 Top (radar 卡)
 *  - GET /api/digests?limit=100                  今日简报条数 (闭环「输出」步)
 *  - GET /api/kl/pipeline/stats (经 usePipe)     闭环「解读/沉淀」步 (kl:link / kl:publish)
 *  - GET /api/hotspots?intel_domain=compliance_regulatory  监管雷达 3 卡
 *
 * 口径偏离留痕 (fail loud, 详见 DEV-0471):
 *  - demo 闭环 done 态用 mock target(3/3/1/1/1) 判定, 后端无对应端点 → 简化为 count>0;
 *  - 「行动」步 = 待处置告警数 (页面既有 alertCount 态), 非 demo 的 actionDone;
 *  - 监管卡「生效日期」后端无字段 → 以发布/采集时间 relTime 兜底, title 注明口径;
 *  - demo .flowbar (5 步横条) 不实现: 属页内第二导航, 与壳 .sn-subtabs 冲突
 *    (frontend/src/AGENTS.md 壳层硬规则)。
 */
import { useNavigate } from 'react-router-dom';
import { getSecNewsStats } from '../../../api/secnews';
import { listDigests } from '../../../api/knowledge';
import { listHotspots } from '../../../api/hotspots';
import { trackInterest } from '../../../lib/interest';
import { useQuery } from '../../../hooks/useQuery';
import { usePipe } from '../../../shell/pipe';
import type { HotspotItem } from '../../../types';
import { plainSummary } from '../../../types';
import { labelOf, relTime, safeHref } from './feedModel';

/** GET /api/secnews/stats 消费面 (backend/secnews_dashboard.py L243-276) */
interface RadarStats {
  new_today?: number;
  top_categories?: { category?: string; cnt?: number }[];
}

/** GET /api/digests 行消费面 — 仅取今日计数所需字段 */
interface DigestRow {
  created_at?: string | null;
}

/** 本地日期键 YYYY-MM-DD — 「今日」一律按浏览器时区判定 (与 relTime 同源, 留痕 DEV-0471) */
function localDateKey(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/**
 * 源告警条 — demo .source-alert: 源失联/延迟才出现, 「重试」= pipe.reload 只读重拉
 * (GET /api/sources/health, 非 POST /api/refresh — DEV-0167 自激禁令)。
 */
export function FeedSourceAlert() {
  const { pipe, reload } = usePipe();
  if (!pipe) return null;
  if (pipe.stale <= 0 && pipe.dead <= 0 && pipe.health !== '告警') return null;
  const parts: string[] = [];
  if (pipe.dead > 0) parts.push(`${pipe.dead} 个采集源失联`);
  if (pipe.stale > 0) parts.push(`${pipe.stale} 个源超 2 小时未更新`);
  return (
    <div className="sn-source-alert" role="status">
      <span>采集源异常:{parts.join(' · ')}</span>
      <button
        type="button"
        className="sn-ghostbtn"
        onClick={reload}
        title="只读重拉源健康快照 (GET /api/sources/health), 不触发采集"
      >
        重试
      </button>
    </div>
  );
}

export interface FeedRadarOverviewProps {
  /** 核心信号条目 (首页 feed 第 1 条, 无数据传 null 则整卡缺席) */
  lead: HotspotItem | null;
  /** 待判断 = 未处置资讯告警数 (页面既有态) */
  unread: number;
  /** 跳转资讯流 (复用页面 scrollToStream) */
  onJump: () => void;
}

/**
 * 今日闭环 + 概览双卡 — demo #dailyProgress / .overview:
 * 左 (暗面) 核心信号卡, 右 (lime) 今日新增/待判断 + 分类 bars。
 */
export function FeedRadarOverview({ lead, unread, onJump }: FeedRadarOverviewProps) {
  const navigate = useNavigate();
  const { pipe } = usePipe();
  const stats = useQuery('feed:secnews-stats', () => getSecNewsStats<RadarStats>());
  const digests = useQuery('feed:digests-today', () => listDigests<DigestRow>(100));

  // funnel 为 [{stage,count}] 数组 (backend/kl_pipeline_api.py), 按 stage 取名
  const funnelOf = (stage: string) => pipe?.funnel?.find(f => f.stage === stage)?.count ?? 0;
  const newToday = stats.data?.new_today ?? 0;
  // 后端 created_at 可能带 Z: 直接截字符串前 10 位比的是 UTC 日, 本地 00:00-08:00
  // 生成的简报会被判成「昨天」→ 统一经 Date 解析后按本地日键比对。
  const todayKey = localDateKey(new Date());
  const digestToday = (digests.data?.items ?? []).filter(r => {
    const d = new Date(String(r.created_at ?? ''));
    return !Number.isNaN(d.getTime()) && localDateKey(d) === todayKey;
  }).length;
  // 解读 = 已通过 refine 在链 (kl:link); 沉淀 = 已发布 wiki (kl:publish, 回落 archived 口径)
  const steps: [string, number][] = [
    ['发现', newToday],
    ['解读', funnelOf('kl:link')],
    ['沉淀', funnelOf('kl:publish') || funnelOf('kl:archived')],
    ['行动', unread],
    ['输出', digestToday],
  ];
  const firstPending = steps.findIndex(([, c]) => c <= 0);
  const cats = (stats.data?.top_categories ?? [])
    .filter(c => c && typeof c.category === 'string' && typeof c.cnt === 'number')
    .slice(0, 6);
  const maxCnt = Math.max(1, ...cats.map(c => c.cnt ?? 0));

  return (
    <section className="sn-radar" aria-label="今日闭环与信号概览">
      <div className="sn-daily-progress" role="group" aria-label="今日情报闭环进度">
        {steps.map(([label, count], i) => {
          const cls = count > 0 ? ' is-done' : i === firstPending ? ' is-current' : '';
          return (
            <div key={label} className={`sn-progress-chip${cls}`}>
              <b>{String(i + 1).padStart(2, '0')} {label}</b>
              <span className="pc-count">{count}</span>
            </div>
          );
        })}
      </div>

      <div className="sn-overview">
        {lead ? (
          <article className="sn-signal-card">
            <div className="sn-signal-top">
              <span className="eyebrow">核心信号 · {labelOf(lead.category)}</span>
              <span className="sn-live"><i className="dot" />实时监测</span>
            </div>
            <h3 className="sn-signal-title">
              {(() => {
                const href = safeHref(lead.url);
                return href ? (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={() => trackInterest(lead.id, 'view')}
                  >
                    {lead.title}
                  </a>
                ) : lead.title;
              })()}
            </h3>
            <div className="sn-signal-bottom">
              <button
                type="button"
                className="sn-primary-btn"
                onClick={() => navigate(`/deep/hotspot/${lead.id}`)}
              >
                查看 AI 解读
              </button>
              <span className="sn-signal-meta">
                {lead.source ?? '--'} · {relTime(lead.published_at ?? lead.ingested_at)}
              </span>
            </div>
          </article>
        ) : (
          <article className="sn-signal-card sn-signal-card-empty">
            <span className="eyebrow">核心信号</span>
            <p>暂无条目 — 点击右上「立即采集」拉取一轮资讯。</p>
          </article>
        )}

        <article className="sn-radar-wrap">
          <div>
            <div className="eyebrow">TODAY&apos;S INTAKE</div>
            <div className="sn-radar-num">{newToday}</div>
            <div className="sn-radar-label">今日新增情报，<b>{unread}</b> 条待判断</div>
          </div>
          <div className="sn-radar-bars" aria-label="分类分布">
            {cats.length > 0
              ? cats.map(c => (
                <i
                  key={c.category}
                  style={{ height: `${Math.max(12, Math.round(((c.cnt ?? 0) / maxCnt) * 100))}%` }}
                  title={`${labelOf(String(c.category))} ${c.cnt}`}
                />
              ))
              : <i style={{ height: '12%' }} />}
          </div>
          <button
            type="button"
            className="sn-radar-link"
            onClick={onJump}
            aria-label="进入资讯流"
            title="进入资讯流"
          >
            <svg width="15" height="15" viewBox="0 0 14 14" fill="none" aria-hidden="true">
              <path d="M2.5 7h8M7.5 3.5L11 7l-3.5 3.5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </article>
      </div>
    </section>
  );
}

export interface FeedRegRadarProps {
  /** 「筛合规资讯」→ 页面 setDomain('compliance_regulatory') + 滚动到资讯流 */
  onFilterCompliance: () => void;
}

/**
 * 监管与合规雷达 — demo .reg-strip: 本周 (7d) 归域 compliance_regulatory 的 3 条。
 * eyebrow=来源, strong=标题 (外链白名单), small=摘要, reg-date=发布时间兜底 (无生效日期字段)。
 */
export function FeedRegRadar({ onFilterCompliance }: FeedRegRadarProps) {
  const reg = useQuery('feed:reg-hotspots', () =>
    listHotspots({ intel_domain: 'compliance_regulatory', time_range: '7d', limit: 3 }),
  );
  // demo .reg-strip 为 repeat(3,1fr) 固定三列 → 前端兜底 3 卡上限,
  // 避免后端 limit 未生效时折出第二行破坏雷达带版式。
  const items = (reg.data?.items ?? []).slice(0, 3);
  return (
    <section className="sn-reg-radar" aria-label="监管与合规雷达">
      <div className="sn-reg-head">
        <h3 className="sn-reg-title">监管与合规雷达</h3>
        <span className="sn-reg-hint">本周归域「合规监管」条目 · 日期为采集/发布时间 (后端暂无生效日期字段)</span>
        <button type="button" className="sn-ghostbtn" onClick={onFilterCompliance}>
          筛合规资讯
        </button>
      </div>
      <div className="sn-reg-strip">
        {items.length > 0
          ? items.map(item => {
            const href = safeHref(item.url);
            return (
              <article key={item.id} className="sn-reg-card">
                <span className="eyebrow">{item.source ?? labelOf(item.category)}</span>
                <strong>
                  {href ? (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={() => trackInterest(item.id, 'view')}
                    >
                      {item.title}
                    </a>
                  ) : item.title}
                </strong>
                <small>{plainSummary(item.summary, 90) || '—'}</small>
                <span className="reg-date">{relTime(item.published_at ?? item.ingested_at)}</span>
              </article>
            );
          })
          : (
            <div className="sn-reg-empty">
              {reg.state === 'loading' ? '本周合规监管条目加载中…' : '本周暂无合规监管条目 — 仍可筛选资讯流归域。'}
            </div>
          )}
      </div>
    </section>
  );
}
