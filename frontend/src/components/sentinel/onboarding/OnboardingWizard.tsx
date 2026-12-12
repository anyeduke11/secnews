/**
 * OnboardingWizard — v0.11.0 FR-15 首启 5 步向导 (覆盖层, 非新路由 — 壳纪律)。
 *
 * 步骤 (PRD §5 FR-15): ①欢迎+诚实声明 ②画像设置(预置包/自建) ③AI 通道检测
 * ④兴趣域选择 ⑤首次研判引导(→/work)。可跳过、可重入 (/settings 重播卡)。
 * 埋点: 每步进入与最终结局走 nav (card_click, meta.flow='onboarding')。
 * 数据源全部复用既有 API (org-profiles / llm health / interests) — 零新端点。
 */
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { fetchLlmHealth } from '../../../api/llmHealth';
import type { LlmHealthResponse } from '../../../api/llmHealth';
import { createProfile, listProfiles } from '../../../api/orgProfile';
import type { OrgProfile } from '../../../api/orgProfile';
import { getInterests, patchInterests } from '../../../api/settings';
import { trackNav } from '../../../lib/navTrack';
import {
  ONBOARDING_REOPEN_EVENT,
  ONBOARDING_STORAGE_KEY,
  ONBOARDING_STEPS,
  clampStep,
  isLastStep,
  readRecord,
  serializeRecord,
  shouldShow,
} from './onboardingModel';
import type { OnboardingOutcome, OnboardingRecord } from './onboardingModel';

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function OnboardingWizard() {
  const navigate = useNavigate();
  const [record, setRecord] = useState<OnboardingRecord | null>(() =>
    readRecord(localStorage.getItem(ONBOARDING_STORAGE_KEY)));
  const [forceOpen, setForceOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // step② 画像
  const [profiles, setProfiles] = useState<OrgProfile[] | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const [customName, setCustomName] = useState('');
  const [customIndustry, setCustomIndustry] = useState('');
  // step③ AI 通道
  const [health, setHealth] = useState<LlmHealthResponse | null>(null);
  // step④ 兴趣域
  const [validDomains, setValidDomains] = useState<string[]>([]);
  const [pickedDomains, setPickedDomains] = useState<string[]>([]);

  // /settings 重播事件 — 任何页面重新拉起向导
  useEffect(() => {
    const onReopen = () => { setRecord(null); setStep(0); setError(null); setForceOpen(true); };
    window.addEventListener(ONBOARDING_REOPEN_EVENT, onReopen);
    return () => window.removeEventListener(ONBOARDING_REOPEN_EVENT, onReopen);
  }, []);

  const checkHealth = useCallback(() => {
    setHealth(null);
    fetchLlmHealth()
      .then(setHealth)
      .catch(e => setError(`AI 通道检测失败: ${errText(e)} — 稍后可在设置页重试`));
  }, []);

  // 步进数据加载 (进入时拉一次; 失败显示错误可重试, 无静默)
  useEffect(() => {
    if (!shouldShow(record, forceOpen)) return;
    if (step === 1 && profiles === null) {
      listProfiles().then(r => setProfiles(r.items)).catch(e => setError(`画像加载失败: ${errText(e)}`));
    }
    if (step === 2 && health === null && !error) checkHealth();
    if (step === 3 && validDomains.length === 0) {
      getInterests()
        .then(r => { setValidDomains(r.valid_domains ?? []); setPickedDomains(r.domains ?? []); })
        .catch(e => setError(`兴趣域加载失败: ${errText(e)}`));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, record, forceOpen]);

  const finish = (outcome: OnboardingOutcome) => {
    const rec: OnboardingRecord = {
      outcome, atStep: ONBOARDING_STEPS[step].key, at: new Date().toISOString(),
    };
    try { localStorage.setItem(ONBOARDING_STORAGE_KEY, serializeRecord(rec)); } catch { /* 存储满: 本次会话内仍有效 */ }
    setRecord(rec);
    setForceOpen(false);
    trackNav('card_click', { layer: 'onboarding', target: `onboarding_${outcome}`, meta: { flow: 'onboarding', step: rec.atStep } });
  };

  const next = async () => {
    setError(null);
    // 步间副作用: ④→⑤ 前落兴趣域; 失败不推进 (诚实: 不让用户以为已保存)
    // 空选也保存 = 显式清空 (后端支持空数组), 不静默跳过 (R1 P3-3)
    if (step === 3) {
      setBusy(true);
      try { await patchInterests(pickedDomains); } catch (e) { setError(`兴趣域保存失败: ${errText(e)}`); setBusy(false); return; }
      setBusy(false);
    }
    if (isLastStep(step)) { finish('done'); navigate('/work'); return; }
    const n = clampStep(step + 1);
    setStep(n);
    trackNav('card_click', { layer: 'onboarding', target: `onboarding_step${n + 1}`, meta: { flow: 'onboarding' } });
  };

  const submitCustomProfile = async () => {
    if (!customName.trim()) { setError('自建画像需填写名称'); return; }
    setBusy(true); setError(null);
    try {
      const r = await createProfile({ name: customName.trim(), industry: customIndustry.trim() || undefined });
      const list = await listProfiles();
      setProfiles(list.items);
      setPicked(r.profile?.id ?? null);
    } catch (e) {
      setError(`画像创建失败: ${errText(e)}`);
    } finally { setBusy(false); }
  };

  if (!shouldShow(record, forceOpen)) return null;
  const def = ONBOARDING_STEPS[step];
  const presets = (profiles ?? []).filter(p => p.id.startsWith('PRESET') && p.status === 'active');
  const usable = health?.degraded_mode?.usable_providers ?? [];

  return (
    <div className="ob-overlay" data-testid="onboarding-wizard" role="dialog" aria-modal="true"
      style={{ position: 'fixed', inset: 0, zIndex: 90, background: 'rgba(10,12,16,0.72)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
      <div data-testid={`onboarding-step-${def.key}`}
        style={{ width: 'min(560px, 96vw)', maxHeight: '86vh', overflow: 'auto', background: 'var(--bg-elevated, #14171d)', border: '1px solid var(--line)', borderRadius: 12, padding: '20px 24px', color: 'var(--text-primary)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
          {ONBOARDING_STEPS.map((s, i) => (
            <span key={s.key} aria-label={`第${s.n}步`}
              style={{ width: 22, height: 22, borderRadius: '50%', fontSize: 12, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', border: `1px solid ${i <= step ? 'var(--color-success)' : 'var(--line)'}`, color: i <= step ? 'var(--color-success)' : 'var(--text-muted)' }}>
              {i < step ? '✓' : s.n}
            </span>
          ))}
          <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-muted)' }}>{def.n} / {ONBOARDING_STEPS.length}</span>
        </div>
        <h2 style={{ fontSize: 17, margin: '6px 0 2px' }}>{def.title}</h2>
        <p style={{ fontSize: 12, color: 'var(--text-muted)', margin: '0 0 14px' }}>{def.hint}</p>

        {error && (
          <div data-testid="onboarding-error" role="alert" style={{ fontSize: 12.5, padding: '8px 10px', borderRadius: 8, marginBottom: 12, background: 'color-mix(in srgb, var(--color-error) 12%, transparent)', color: 'var(--color-error)' }}>
            {error}
          </div>
        )}

        {step === 0 && (
          <div data-testid="onboarding-honesty" style={{ fontSize: 13, lineHeight: 1.8, border: '1px solid var(--line)', borderRadius: 8, padding: '12px 14px' }}>
            <strong>本地运行 ≠ 数据不出域。</strong><br />
            本工作台单机运行, 数据存于本机 SQLite 与 llm-wiki 目录; 但 AI 调用 (研判/摘要/生成)
            会经你配置的 LLM 通道将<strong>提示词与摘录</strong>发送至对应模型服务商。
            出站行为可在 设置 → 观测/Pi 网关 审计查询。敏感资料请先脱敏再喂给 AI。
          </div>
        )}

        {step === 1 && (
          <div style={{ fontSize: 13 }}>
            {profiles === null ? <div style={{ color: 'var(--text-muted)' }}>画像加载中…</div> : (
              <>
                {presets.length > 0 && (
                  <div style={{ marginBottom: 12 }}>
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 6 }}>预置画像包 (随产品内置):</div>
                    {presets.map(p => (
                      <label key={p.id} data-testid={`onboarding-profile-${p.id}`} style={{ display: 'flex', gap: 8, alignItems: 'baseline', padding: '7px 10px', border: `1px solid ${picked === p.id ? 'var(--color-success)' : 'var(--line)'}`, borderRadius: 8, marginBottom: 6, cursor: 'pointer' }}>
                        <input type="radio" name="ob-profile" checked={picked === p.id} onChange={() => setPicked(p.id)} />
                        <span>{p.name}</span>
                        <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{p.industry ?? ''}</span>
                      </label>
                    ))}
                  </div>
                )}
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 4 }}>或自建画像:</div>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input value={customName} onChange={e => setCustomName(e.target.value)} placeholder="机构名称 *" data-testid="onboarding-profile-name"
                    style={{ flex: 2, padding: '7px 9px', borderRadius: 6, border: '1px solid var(--line)', background: 'transparent', color: 'inherit', fontSize: 12.5 }} />
                  <input value={customIndustry} onChange={e => setCustomIndustry(e.target.value)} placeholder="行业 (可选)" data-testid="onboarding-profile-industry"
                    style={{ flex: 1, padding: '7px 9px', borderRadius: 6, border: '1px solid var(--line)', background: 'transparent', color: 'inherit', fontSize: 12.5 }} />
                  <button type="button" onClick={() => { void submitCustomProfile(); }} disabled={busy} data-testid="onboarding-profile-create"
                    style={{ padding: '7px 12px', borderRadius: 6, border: '1px solid var(--line)', background: 'var(--color-info)', color: 'var(--text-on-success, #fff)', cursor: 'pointer', fontSize: 12.5 }}>创建</button>
                </div>
              </>
            )}
          </div>
        )}

        {step === 2 && (
          <div data-testid="onboarding-llm-status" style={{ fontSize: 13 }}>
            {health === null ? <div style={{ color: 'var(--text-muted)' }}>正在判定通道状态 (读实时健康口径, 不发外呼) …</div> : (
              <>
                {/* PRD「实时显示各 provider 成功率」= 单一数据源 llm/health 的 stats_7d
                    (7 日聚合, 30s 缓存) — 禁止前端自算, 与设置页面板同口径 */}
                <ul style={{ margin: '0 0 10px', padding: 0, listStyle: 'none' }}>
                  {Object.entries(health.providers ?? {}).map(([name, p]) => {
                    const rec = (p ?? {}) as Record<string, unknown>;
                    const s7 = rec.stats_7d as { total?: number; success_rate?: number } | null;
                    const rate = s7 && typeof s7.success_rate === 'number' && (s7.total ?? 0) > 0
                      ? `${Math.round(s7.success_rate * 100)}% (7日)`
                      : s7 && typeof s7.success_rate === 'number' ? '无近期调用' : '—';
                    const allowed = (rec.routing as { allowed?: boolean } | undefined)?.allowed;
                    return (
                      <li key={name} data-testid={`onboarding-llm-row-${name}`} style={{ display: 'flex', justifyContent: 'space-between', gap: 10, padding: '5px 0', borderBottom: '1px solid var(--line)' }}>
                        <span>{name}</span>
                        <span style={{ color: allowed === false ? 'var(--color-error)' : 'var(--text-secondary)' }}>
                          成功率 {rate}
                          {allowed === false ? ' · 路由已隔离' : ''}
                        </span>
                      </li>
                    );
                  })}
                  {Object.keys(health.providers ?? {}).length === 0 && (
                    <li style={{ color: 'var(--text-muted)', fontSize: 12 }}>无 provider 配置 — 可跳过, 在设置 → AI 引擎中补充</li>
                  )}
                </ul>
                <div style={{ color: 'var(--text-muted)', fontSize: 12, lineHeight: 1.7 }}>
                  {usable.length > 0 ? `可用 provider: ${usable.join(' / ')}` : '当前无法确认任何通道可用 — 降级模式下「知」功能 (资讯/知识库) 不受影响, AI 研判类功能暂不可用。'}
                  {health.degraded_mode?.registered && <><br />降级模式已注册: {health.degraded_mode.registered.reason}</>}
                </div>
              </>
            )}
            <button type="button" onClick={checkHealth} style={{ marginTop: 10, fontSize: 12, padding: '5px 10px', borderRadius: 6, border: '1px solid var(--line)', background: 'transparent', color: 'inherit', cursor: 'pointer' }}>重新检测</button>
          </div>
        )}

        {step === 3 && (
          <div data-testid="onboarding-domains" style={{ display: 'flex', flexWrap: 'wrap', gap: 6, fontSize: 12.5 }}>
            {validDomains.map(d => (
              <label key={d} data-testid={`onboarding-domain-${d}`} style={{ padding: '5px 10px', borderRadius: 14, cursor: 'pointer', border: `1px solid ${pickedDomains.includes(d) ? 'var(--color-info)' : 'var(--line)'}`, background: pickedDomains.includes(d) ? 'color-mix(in srgb, var(--color-info) 14%, transparent)' : 'transparent' }}>
                <input type="checkbox" style={{ display: 'none' }} checked={pickedDomains.includes(d)}
                  onChange={() => setPickedDomains(prev => prev.includes(d) ? prev.filter(x => x !== d) : [...prev, d])} />
                {d}
              </label>
            ))}
            {validDomains.length === 0 && <span style={{ color: 'var(--text-muted)' }}>词表加载中…</span>}
          </div>
        )}

        {step === 4 && (
          <div style={{ fontSize: 13, lineHeight: 1.8 }}>
            向导完成。打开 <strong>工作台 (/work)</strong> 的「今日三件事」开始首次研判:
            确认情报 → 生成建议 → 审批一屏走完全链。随时可在 设置 → 个人画像 重播本引导。
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, marginTop: 18 }}>
          <button type="button" data-testid="onboarding-skip" onClick={() => finish('skipped')}
            style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--line)', background: 'transparent', color: 'var(--text-muted)', cursor: 'pointer', fontSize: 13 }}>跳过</button>
          {step > 0 && (
            <button type="button" data-testid="onboarding-back" onClick={() => setStep(clampStep(step - 1))}
              style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid var(--line)', background: 'transparent', color: 'inherit', cursor: 'pointer', fontSize: 13 }}>上一步</button>
          )}
          <button type="button" data-testid="onboarding-next" disabled={busy} onClick={() => { void next(); }}
            style={{ flex: 1, padding: '8px 14px', borderRadius: 8, border: 'none', background: 'var(--color-success)', color: 'var(--text-on-success, #fff)', cursor: busy ? 'wait' : 'pointer', fontSize: 13, fontWeight: 600 }}>
            {busy ? '处理中…' : isLastStep(step) ? '完成 — 进入工作台' : '下一步'}
          </button>
        </div>
      </div>
    </div>
  );
}
