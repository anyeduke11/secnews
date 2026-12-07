/**
 * settings/SettingsDashboard — 设置首屏 · 哨兵式体检面板 (V2)
 *
 * 用途:
 *  - 默认 cat=overview, 不点进各分类也能看到"系统还好吗"
 *  - 4 张冷启动真检查卡 (LLM 密钥 / 引擎 / 信源 / 采集) + 5 张区段跳转 tile + 版本/运行状态卡
 *  - v0.9.0 B-6 (2026-12-06): 旧 DB/密钥/调度卡改为按真实状态判红绿的真检查项, 空库时 4 项均可见
 *  - v0.9.0 B-5 (2026-12-06): 移除 PRD 式说明段与原始接口路径; 开发者模式默认关, 关闭时隐藏技术值
 *  - 借 settings-shell.css 的 st-card / st-cellgrid / st-tilegrid (状态徽章走 L1 StatusBadge)
 *
 * 数据源 (与哨兵面板一致, 直接 fetch 而非 usePipe):
 *  - GET /api/health        → db.ok / scheduler.jobs / collectors / version / status
 *  - GET /api/sources/health → 源健康概览
 *  - GET /api/stats         → 24h collect_runs / hotspots 总数 / 平均耗时
 *  - 密钥: 2026-11-19 密钥域退役, 固定显示 ENV (模型密钥仅从环境变量读取)
 *
 * 不在 V2 范围:
 *  - 实时 SSE 推送 (复用现有 /api/observability/stream, 后续按需接入)
 *  - 历史趋势图 (留 v0.8 — 当前只渲染 4 个核心数字)
 */
import { Icon } from '../../primitives/Icon';
import { useEffect, useState } from 'react';
import { DevOnly } from '../../primitives/DevOnly';
import { useDevMode, writeDevMode } from '../../hooks/useDevMode';
import { getAgentEngineStatus, getHealth, getLlmStatus, getSourcesHealth, getStats } from '../../api/settings';
import type { AgentEngineStatus, LlmStatus } from '../../api/settings';
import { QUICK_JUMPS } from './SettingsDashboard.types';
import type { HealthPayload, Props, StatsPayload, SourcesHealth } from './SettingsDashboard.types';
import { fmtInt, fmtMs, fmtPct, fmtUptime } from './SettingsDashboard.format';
import { StatusBadge } from '../../primitives/StatusBadge';

export function SettingsDashboard({ onJump }: Props) {
  const devMode = useDevMode();
  const [health, setHealth] = useState<HealthPayload | null>(null);
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const [sources, setSources] = useState<SourcesHealth | null>(null);
  const [llm, setLlm] = useState<LlmStatus | null>(null);
  const [engine, setEngine] = useState<AgentEngineStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const fetches: Array<Promise<unknown>> = [
      getHealth<unknown>().catch(() => null),
      getStats<unknown>().catch(() => null),
      getSourcesHealth<unknown>().catch(() => null),
      getLlmStatus().catch(() => null),
      getAgentEngineStatus().catch(() => null),
    ];
    Promise.all(fetches).then(([h, st, src, llmStatus, engineStatus]) => {
      if (cancelled) return;
      setHealth(h as HealthPayload);
      setStats(st as StatsPayload);
      setLlm((llmStatus as LlmStatus | null) ?? null);
      setEngine((engineStatus as AgentEngineStatus | null) ?? null);
      // /api/sources/health 是数组 — 聚合
      if (Array.isArray(src)) {
        const arr = src as Array<{ status?: string }>;
        setSources({
          total: arr.length,
          healthy: arr.filter(x => x.status === 'healthy').length,
          warning: arr.filter(x => x.status === 'warning').length,
          dead: arr.filter(x => x.status === 'dead').length,
        });
      } else {
        setSources(null);
      }
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, []);

  // v0.9.0 B-6: 4 项冷启动真检查 — 每项按真实状态判红绿, 空库 (无数据) 时为红
  const llmKeyReady = !!llm && ((llm.key_source != null && llm.key_source !== 'none') || llm.effective_provider === 'ollama');
  const llmTone: 'mint' | 'red' | 'amber' = !llm ? (loading ? 'amber' : 'red') : llmKeyReady ? 'mint' : 'red';
  const llmLabel = !llm ? (loading ? '…' : '状态不可用') : llmKeyReady ? '已就绪' : '缺密钥';
  const llmNote = llm
    ? `${llm.effective_provider ?? '--'} · key ${llm.key_source ?? 'unknown'}`
    : loading ? '加载中' : '状态不可用';

  const engineTone: 'mint' | 'red' | 'amber' = !engine ? (loading ? 'amber' : 'red') : engine.running ? 'mint' : 'red';
  const engineLabel = !engine
    ? (loading ? '…' : '状态不可用')
    : engine.running ? '运行中'
      : engine.token_configured === false ? '缺 TOKEN'
        : engine.gate_enabled === false ? '未启用'
          : '未运行';
  const engineNote = !engine
    ? (loading ? '加载中' : '状态不可用')
    : engine.running ? `pid ${engine.pid ?? '--'}`
      : engine.last_error ? `错误: ${String(engine.last_error).slice(0, 48)}`
        : `token ${engine.token_configured === false ? '缺失' : '就绪'} · gate ${engine.gate_enabled ? '开' : '关'}`;

  const sourcesTone: 'mint' | 'red' | 'amber' = !sources
    ? (loading ? 'amber' : 'red')
    : (sources.total ?? 0) > 0 && (sources.healthy ?? 0) > 0 ? 'mint' : 'red';
  const sourcesLabel = !sources ? (loading ? '…' : '无数据') : `${sources.healthy ?? 0}/${sources.total ?? 0} 存活`;
  const sourcesNote = !sources
    ? (loading ? '加载中' : '无可用源健康数据')
    : `降级 ${sources.warning ?? 0} · 死亡 ${sources.dead ?? 0}`;

  const collectRuns = stats?.collect_runs_24h ?? 0;
  const collectTone: 'mint' | 'red' | 'amber' = !stats
    ? (loading ? 'amber' : 'red')
    : collectRuns > 0
      ? ((stats.success_rate_24h == null || stats.success_rate_24h >= 0.8) ? 'mint' : 'amber')
      : 'red';
  const collectLabel = !stats ? (loading ? '…' : '无数据') : `${fmtInt(collectRuns)} 次`;
  const collectNote = !stats
    ? (loading ? '加载中' : '状态不可用')
    : `成功率 ${fmtPct(stats.success_rate_24h)} · 平均 ${fmtMs(stats.avg_collect_duration_ms)}`;

  return (
    <div className="space-y-3" data-testid="settings-dashboard">
      {/* 4 项冷启动真检查 — st-cellgrid (v0.9.0 B-6: 真实状态判红绿 + 一键跳转) */}
      <section className="st-cellgrid" aria-label="冷启动真检查">
        <article className="st-cell" data-testid="dash-check-llm">
          <span className="st-cellk">LLM 密钥</span>
          <span className={`st-cellv ${llmTone}`}>{llmLabel}</span>
          <span className="st-cellnote">{llmNote}</span>
          <button type="button" className="st-btn ghost" onClick={() => onJump('ai')} data-testid="dash-check-llm-jump">
            <Icon name="arrow-right" size={12} />去配置
          </button>
        </article>

        <article className="st-cell" data-testid="dash-check-engine">
          <span className="st-cellk">AGENT 引擎</span>
          <span className={`st-cellv ${engineTone}`}>{engineLabel}</span>
          <span className="st-cellnote">{engineNote}</span>
          <button type="button" className="st-btn ghost" onClick={() => onJump('ai')} data-testid="dash-check-engine-jump">
            <Icon name="arrow-right" size={12} />去配置
          </button>
        </article>

        <article className="st-cell" data-testid="dash-check-sources">
          <span className="st-cellk">信源</span>
          <span className={`st-cellv ${sourcesTone}`}>{sourcesLabel}</span>
          <span className="st-cellnote">{sourcesNote}</span>
          <button type="button" className="st-btn ghost" onClick={() => onJump('sources')} data-testid="dash-check-sources-jump">
            <Icon name="arrow-right" size={12} />去查看
          </button>
        </article>

        <article className="st-cell" data-testid="dash-check-collect">
          <span className="st-cellk">COLLECT 24h</span>
          <span className={`st-cellv ${collectTone}`}>{collectLabel}</span>
          <span className="st-cellnote">{collectNote}</span>
          <button type="button" className="st-btn ghost" onClick={() => onJump('tasks')} data-testid="dash-check-collect-jump">
            <Icon name="arrow-right" size={12} />去查看
          </button>
        </article>
      </section>

      {/* 5 区段快速跳转 — st-tilegrid */}
      <section aria-label="区段跳转">
        <h3 style={{ fontFamily: 'var(--sn-mono)', fontSize: 'var(--sn-fs-h3)', fontWeight: 500, margin: '4px 0 8px', color: 'var(--sn-ink)' }}>
          快速跳转
        </h3>
        <div className="st-tilegrid">
          {QUICK_JUMPS.map(t => (
            <button
              key={t.key}
              type="button"
              className="st-tile"
              onClick={() => onJump(t.cat)}
              aria-label={`跳转 ${t.label}`}
              data-testid={`dash-tile-${t.key}`}
            >
              <p className="st-tile-label">{t.label}</p>
              <DevOnly><p className="st-tile-key">cat={t.cat}</p></DevOnly>
              <span className="st-tile-note">{t.note}</span>
            </button>
          ))}
        </div>
      </section>

      {/* 显示偏好 — v0.9.0 B-5: 开发者模式 (关闭时隐藏原始接口/字段等技术值) */}
      <section className="st-section" aria-label="显示偏好" data-testid="dash-dev-mode">
        <h3>显示偏好</h3>
        <label className="st-cellnote" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={devMode}
            onChange={e => writeDevMode(e.target.checked)}
            data-testid="dev-mode-toggle"
          />
          开发者模式（显示原始接口路径与内部字段, 排障时再打开）
        </label>
      </section>

      {/* 版本与运行状态 — 吸收自原 About 区块 */}
      <section className="st-section" aria-label="版本与运行状态" data-testid="dash-version">
        <h3>版本与运行状态</h3>
        <p className="st-section-desc">
          数据在服务运行时自动刷新, 故障上报时截图附上。
        </p>
        <div className="st-section-body">
          <div className="st-cellgrid">
            <div className="st-cell" data-testid="dash-version-tag">
              <span className="st-cellk">版本</span>
              <span className="st-cellv sm">{health?.version ?? '--'}</span>
              <span className="st-cellnote">当前运行版本</span>
            </div>
            <div className="st-cell" data-testid="dash-version-status">
              <span className="st-cellk">运行状态</span>
              <StatusBadge tone={health?.ok ? 'ok' : 'warn'} dot>{health?.ok ? '在线' : '状态未知'}
              </StatusBadge>
            </div>
            <div className="st-cell" data-testid="dash-version-uptime">
              <span className="st-cellk">已运行</span>
              <span className="st-cellv sm">{fmtUptime(health?.uptime_s)}</span>
            </div>
          </div>
        </div>
      </section>

      {/* 源健康概览 — st-section */}
      <section className="st-section" aria-label="源健康">
        <h3>源健康概览</h3>
        <p className="st-section-desc">
          当前所有信源的存活/降级/死亡计数, 点击下方卡片可跳到采集区段查看详情。
        </p>
        <div className="st-section-body">
          {!sources ? (
            <p className="st-cellnote">无可用源健康数据</p>
          ) : (
            <div className="st-cellgrid">
              <div className="st-cell">
                <span className="st-cellk">TOTAL</span>
                <span className="st-cellv sm">{fmtInt(sources.total)}</span>
              </div>
              <div className="st-cell">
                <span className="st-cellk">HEALTHY</span>
                <span className="st-cellv sm mint">{fmtInt(sources.healthy)}</span>
              </div>
              <div className="st-cell">
                <span className="st-cellk">WARNING</span>
                <span className="st-cellv sm amber">{fmtInt(sources.warning)}</span>
              </div>
              <div className="st-cell">
                <span className="st-cellk">DEAD</span>
                <span className="st-cellv sm red">{fmtInt(sources.dead)}</span>
              </div>
            </div>
          )}
          <div>
            <button
              type="button"
              className="st-btn ghost"
              onClick={() => onJump('sources')}
            >
              <Icon name="arrow-right" size={12} />查看采集区段
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

export default SettingsDashboard;
