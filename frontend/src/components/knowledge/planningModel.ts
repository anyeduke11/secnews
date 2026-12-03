/**
 * planningModel — 规划动作面板的纯类型 / 常量 / 计算 (B5 续拆: 从 KnowledgePlanningPanel 抽出)
 *
 * 只放无 React 依赖的内容; 展示区块见 PlanningActionCard.tsx。
 */
import { STAGE_COLORS, STAGE_LABELS } from './LifecycleProgress';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface PlanningAction {
  id: number;
  item_id: string;
  action_type: 'read' | 'review' | 'link' | 'refine' | 'publish';
  priority: number;
  title: string;
  description: string | null;
  current_stage: string | null;
  target_stage: string | null;
  status: string;
  created_at: string;
  completed_at: string | null;
  dismissed_at: string | null;
}

// ---------------------------------------------------------------------------
// Action type config
// ---------------------------------------------------------------------------

// 全站一致性批 (DEV-0475): 旧 Tailwind 默认冷色板 hex (DOM 内联不随主题) →
// L1 语义令牌, 与 KL 阶段色同源 (read=info, review=startup 紫, link=success,
// refine=warning, publish=teal 近似 info)。
export const ACTION_CONFIG: Record<string, { color: string; label: string }> = {
  read:   { color: 'var(--color-info)', label: '阅读' },
  review: { color: 'var(--color-startup)', label: '评审' },
  link:   { color: 'var(--color-success)', label: '关联' },
  refine: { color: 'var(--color-warning)', label: '精炼' },
  publish:{ color: 'var(--color-info)', label: '发布' },
};

// ---------------------------------------------------------------------------
// Pure calculations
// ---------------------------------------------------------------------------

/** 优先级徽章配色 (>=8 红 / >=5 橙 / 其余灰) */
export function priorityBadgeStyle(priority: number) {
  // 全站一致性批 (DEV-0475): Tailwind 默认色板 hex → 语义令牌
  return {
    backgroundColor: priority >= 8
      ? 'color-mix(in srgb, var(--color-error) 14%, transparent)'
      : priority >= 5
        ? 'color-mix(in srgb, var(--color-warning) 14%, transparent)'
        : 'color-mix(in srgb, var(--text-muted) 14%, transparent)',
    color: priority >= 8
      ? 'var(--color-error)'
      : priority >= 5
        ? 'var(--color-warning)'
        : 'var(--text-muted)',
  };
}

/** 阶段标签 (无阶段 → '—') */
export function stageLabel(stage: string | null) {
  if (!stage) return '—';
  return STAGE_LABELS[stage] || stage;
}

/** 阶段配色 (无阶段 → 次要文字色) */
export function stageColor(stage: string | null) {
  if (!stage) return 'var(--text-muted)';
  return STAGE_COLORS[stage] || 'var(--text-muted)';
}
