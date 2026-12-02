/**
 * RuntimeVisibilityCard — 引擎运行态可见卡 (v0.9.0 V4-2, PRD §3.6 静默失败 #1/#2)
 *
 * 为什么需要这张卡:
 *  - #1 AGENT_ENGINE_TOKEN 缺失时 supervisor fail-closed 拒 spawn, 生成回落 ai_hub,
 *       `v1_runs` 看不出差别 — 此前只有后端日志与 /api/agent-engine/status 知道,
 *       界面无任何入口。本卡直接展示 running / token_configured / entry_exists /
 *       last_error, 未运行即红字 (理由来自后端 last_error)。
 *  - #2 两套执行开关互不呼应: feature gate `agent_engine` (控制面: 路由注册 +
 *       autostart + job 调度) 与 config.pi_executor_enabled (执行体二次确认:
 *       execution_runner 真实执行) 分属不同子系统, 同时为真才实际执行 — 本卡并列
 *       展示两个开关, 消除「引擎可用」误判。
 *
 * 数据源: GET /api/agent-engine/status (supervisor 快照 + 两开关, 见 agent_engine_api.py)。
 * gate 关闭时控制面路由不注册 → 404, 本卡按「未注册」红字处理, 与网络故障区分。
 */
import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../../lib/api';
import { getAgentEngineStatus } from '../../api/settings';
import type { AgentEngineStatus } from '../../api/settings';
import { StatusBadge } from '../../primitives/StatusBadge';

function Row({ label, desc, on }: { label: string; desc: string; on: boolean }) {
  return (
    <div className="st-rule">
      <div>
        <p className="st-label">{label}</p>
        <p className="st-desc">{desc}</p>
      </div>
      <div className="st-ctrl">
        <StatusBadge tone={on ? 'ok' : 'risk'} dot>{on ? 'ON' : 'OFF'}</StatusBadge>
      </div>
    </div>
  );
}

export function RuntimeVisibilityCard() {
  const [snap, setSnap] = useState<AgentEngineStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notRegistered, setNotRegistered] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    setNotRegistered(false);
    getAgentEngineStatus()
      .then(d => setSnap(d))
      .catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 404) setNotRegistered(true);
        else setError(e instanceof Error ? e.message : '读取失败');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  const running = snap?.running === true;
  const tokenOk = snap?.token_configured === true;
  const entryOk = snap?.entry_exists === true;
  const gateOn = snap?.gate_enabled === true;
  const executorOn = snap?.pi_executor_enabled === true;

  return (
    <div className="st-card" data-testid="runtime-visibility-card">
      <h3>运行态 · Pi 引擎</h3>
      <p className="st-raildesc">
        引擎是否真的在运行以本卡为准 — 降级时 <code>v1_runs</code> 看不出差别。
        两个开关分属不同子系统：<code>agent_engine</code> 是控制面（路由注册 / autostart / job），
        <code>pi_executor_enabled</code> 是执行体二次确认（execution_runner），同时为真才实际执行。
      </p>
      <div className="flex items-center gap-2 mb-2 mt-2">
        <button type="button" className="st-btn ghost" onClick={load} disabled={loading}>
          {loading ? '读取中…' : '刷新'}
        </button>
        <span className="st-raildesc">
          POST /api/agent-engine/start 可手动拉起；前置不满足返回 409 + 原因
        </span>
      </div>
      {notRegistered ? (
        <p className="st-info bad" role="alert" data-testid="engine-route-missing">
          控制面路由未注册（404）：feature gate <code>agent_engine</code> 关闭时引擎 API 不注册、
          autostart 与 job 均不执行。此状态在重启后端后仍为红，直到 gate 重新开启。
        </p>
      ) : error ? (
        <p className="st-info bad" role="alert">无法读取引擎状态：{error}</p>
      ) : snap === null ? (
        <p className="st-raildesc">载入中…</p>
      ) : (
        <>
          {!running && (
            <p className="st-info bad mb-2" role="alert" data-testid="engine-not-running">
              引擎未运行：
              {snap.last_error ||
                (!tokenOk
                  ? 'AGENT_ENGINE_TOKEN 未配置（fail-closed 拒绝 spawn）'
                  : !entryOk
                    ? '引擎产物缺失（先 cd agent-engine && pnpm build）'
                    : '原因未回报（可查后端日志）')}
              。未运行时 AI 生成走 ai_hub 直调，<code>v1_runs</code> 不区分引擎与降级。
            </p>
          )}
          {!gateOn && (
            <p className="st-info bad mb-2" role="alert">
              控制面 gate <code>agent_engine</code> 当前为关闭（运行时读数）：路由注册是启动快照仍可访问，
              重启后端后 404，autostart 与 job 均不执行。
            </p>
          )}
          <div>
            <Row
              label="控制面 gate agent_engine"
              desc="路由注册 + autostart + job 调度（启动快照；改后需重启后端）"
              on={gateOn}
            />
            <Row
              label="执行体 pi_executor_enabled"
              desc="execution_runner 二次确认；与 gate 同时为真才实际执行"
              on={executorOn}
            />
            <Row label="子进程 running" desc="受管 node 子进程（supervisor 快照）" on={running} />
            <Row
              label="AGENT_ENGINE_TOKEN"
              desc="缺失 → fail-closed 拒绝 spawn（不等于「引擎可用」）"
              on={tokenOk}
            />
            <Row
              label="引擎产物 entry"
              desc="agent-engine/dist/main.js 是否存在（缺失需先 pnpm build）"
              on={entryOk}
            />
          </div>
          {snap.pid != null && (
            <p className="st-raildesc mt-2">pid {snap.pid}</p>
          )}
        </>
      )}
    </div>
  );
}

export default RuntimeVisibilityCard;
