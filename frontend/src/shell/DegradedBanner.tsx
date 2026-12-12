/**
 * v0.11.0 FR-2 — 全站 AI 降级横幅 (D17=a: 降级是一等产品状态)。
 *
 * 挂载于唯一壳 SentinelShell 主列顶部 (AppShell)，四个一级菜单恒可见。
 * 数据源 = GET /api/observability/llm/health 顶层 degraded_mode
 * (backend/services/llm_degraded_mode.py 单一判定)，前端只透传展示、
 * 不复刻阈值 (v0.10.0 R4 双口径教训)。
 *
 * 诚实约束: active 才渲染; 横幅只陈述「哪些 AI 能力暂不可用/质量受限」，
 * 不承诺修复时限; 关闭仅对本页浏览会话生效 (不持久化, 状态变化后重现)。
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchLlmHealth, type DegradedModeStatus } from '../api/llmHealth';

const REFRESH_MS = 5 * 60_000; // 低频轮询: 降级是小时级状态, 不给后端加压

export function DegradedBanner() {
  const [dm, setDm] = useState<DegradedModeStatus | null>(null);
  const [dismissed, setDismissed] = useState(false);
  const dead = useRef(false);

  const load = useCallback(() => {
    fetchLlmHealth()
      .then((res) => {
        if (!dead.current) setDm(res.degraded_mode ?? null);
      })
      .catch(() => {
        /* 读取失败不臆测降级 (fail-quiet: 设置页面板有显式错误态) */
      });
  }, []);

  useEffect(() => {
    dead.current = false;
    load();
    const t = setInterval(load, REFRESH_MS);
    return () => {
      dead.current = true;
      clearInterval(t);
    };
  }, [load]);

  if (!dm?.active || dismissed) return null;
  const allDown = !dm.available && !dm.indeterminate;
  return (
    <div
      role="status"
      data-testid="ai-degraded-banner"
      className="sn-degraded-banner"
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        padding: '8px 12px',
        marginBottom: 12,
        borderRadius: 8,
        fontSize: 13,
        background: 'color-mix(in srgb, var(--sn-amber, var(--color-warning)) 14%, transparent)',
        border: '1px solid color-mix(in srgb, var(--sn-amber, var(--color-warning)) 40%, transparent)',
        color: 'var(--sn-ink-1, var(--text-primary))',
      }}
    >
      <span aria-hidden style={{ color: 'var(--sn-amber, var(--color-warning))', fontWeight: 700 }}>⚠</span>
      <span>
        <strong>AI 降级模式</strong>
        {allDown
          ? '：当前无可用模型通道，建议生成、深度阅读等 AI 功能暂不可用；采集、知识库检索等非 AI 能力不受影响。'
          : dm.indeterminate
            ? '：AI 通道健康状态无法确认，部分 AI 功能可能不可用或质量受限（判定异常时如实存疑，不断言通道全断）。'
            : '：部分模型通道受限，AI 产出质量可能下降并已在结果上标注。'}
        {dm.registered?.reason ? `（${dm.registered.reason}）` : ''}
      </span>
      <button
        type="button"
        aria-label="关闭降级提示"
        data-testid="ai-degraded-dismiss"
        onClick={() => setDismissed(true)}
        style={{ marginLeft: 'auto', background: 'none', border: 'none', cursor: 'pointer', color: 'inherit', fontSize: 12 }}
      >
        收起
      </button>
    </div>
  );
}
