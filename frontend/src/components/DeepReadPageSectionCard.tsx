// 拆分自 DeepReadPage.tsx: 单节折叠卡 (SectionCard) + 分节图标/色调映射 +
// LLM 正文的最小 markdown 清理。折叠态是卡内局部 state, 其余纯展示。
import { Icon } from '../primitives/Icon';
import type { IconName } from './icons/iconNames';
import { useState } from 'react';
import { DeepReadSection, DeepReadTone } from '../types';

/** 语义三色锁 → 图标描边色 */
const TONE_COLOR: Record<DeepReadTone, string> = {
  mint: 'var(--color-success)',
  amber: 'var(--color-warning)',
  red: 'var(--color-error)',
};

/** 已知分节的语义图标; 未命中用 info, 保证后端加节不需要改前端 */
const ICON_BY_KEY: Record<string, IconName> = {
  key_takeaways: 'list-checks',
  next_actions: 'check-circle',
  evidence_gaps: 'alert-triangle',
  impact_ioc: 'layers',
  exploit_conditions: 'zap',
  remediation: 'shield-check',
  attack_surface: 'crosshair',
  mitigation: 'shield',
  detection: 'eye',
  capability_boundary: 'sliders-horizontal',
  cost_alternatives: 'circle-dollar-sign',
  regulation_points: 'file-text',
  applicability: 'users',
  obligations_timeline: 'calendar-days',
  penalty: 'alert-triangle',
  tender_card: 'file-text',
  qualification: 'badge-check',
  scoring: 'chart-line',
  key_dates: 'calendar-days',
  positioning: 'target',
  adoption_cost: 'circle-dollar-sign',
  license_risk: 'shield-check',
  biz_signal: 'trending-up',
  playbook: 'circle-play',
  pitfalls: 'circle-x',
  facts: 'list-checks',
  system_impact: 'monitor',
  watch: 'eye',
  context: 'info',
  significance: 'zap',
  what: 'info',
  why_matters: 'activity',
  how_react: 'check-check',
  strengths_opp: 'trending-up',
  weak_threat: 'trending-down',
  who_when: 'users',
  scope_bound: 'crosshair',
  summary: 'list-checks',
  impact: 'layers',
  relations: 'link',
  risks: 'alert-triangle',
};

const DEFAULT_ICON: IconName = 'info';

/**
 * LLM 正文里的 markdown 强调标记在本 UI 是纯文本渲染 (全仓无 markdown 依赖,
 * 也不该为剥几个符号引入带 XSS 面的渲染库), 这里做最小化清理。
 */
function stripInlineMarkdown(text: string): string {
  return text
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^\s*#{1,6}\s+/gm, '');
}

export function SectionCard({ section }: { section: DeepReadSection }) {
  const [open, setOpen] = useState(true);
  const icon = ICON_BY_KEY[section.key] || DEFAULT_ICON;
  const stroke = TONE_COLOR[section.tone] || TONE_COLOR.mint;

  return (
    <div
      style={{
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-md, 8px)',
        background: 'var(--bg-card)',
        overflow: 'hidden',
      }}
    >
      <button
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 'var(--space-2, 8px)',
          width: '100%',
          padding: 'var(--space-3, 12px) var(--space-4, 16px)',
          border: 'none',
          background: 'color-mix(in srgb, var(--bg-elevated) 80%, transparent)',
          color: 'var(--text-primary)',
          cursor: 'pointer',
          fontSize: 14,
          fontWeight: 600,
          lineHeight: 1.4,
          textAlign: 'left',
        }}
      >
        <Icon name={icon} size={16} style={{ color: stroke }} />
        <span style={{ flex: 1 }}>{section.title}</span>
        <Icon name="chevron-down" size={14} style={{
            transform: open ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform 0.15s ease',
          }} />
      </button>

      {open && (
        <div
          style={{
            padding: 'var(--space-4, 16px)',
            borderTop: '1px solid var(--border-color)',
            whiteSpace: 'pre-wrap',
            wordBreak: 'break-word',
            lineHeight: 1.7,
            fontSize: 14,
            color: 'var(--text-secondary)',
            minHeight: 48,
          }}
        >
          {section.body.trim()
            ? stripInlineMarkdown(section.body)
            : <span style={{ color: 'var(--text-muted)' }}>本节暂无内容</span>}
        </div>
      )}
    </div>
  );
}
