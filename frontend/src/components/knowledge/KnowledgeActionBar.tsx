/**
 * KnowledgeActionBar — 知识·执行按钮组 (v0.5 c4 hotspot 竞争方案)
 *
 * 6 个执行按钮，每个映射到现有 /api 端点或路由跳转：
 *  - 出题复习     → /knowledge/review (ReviewMode 复用 SM-2 抽认卡)
 *  - 概念卡       → /knowledge/process (KnowledgeProcess 概念详情)
 *  - 写日报周报   → /api/digests/generate (POST) 触发 ai_hub 日报
 *  - 转 Case       → POST /api/v1/cases 快捕立项 (R-13 替代链收尾 C5-6:
 *                    原「转待办 /api/todos」已退役, 改建 Case 并跳 /action)
 *  - KL 进度可视化 → /knowledge/compile (LifecycleProgress 复用)
 *  - 研判流打通   → /knowledge/process (KnowledgeProcess KL 阶段详情)
 *
 * 设计意图 (2026-08-23 owner 拍板)：
 *  hotspot 仓库内的独立运行方案，与 dsh-SecNews 仓库的 AI 按钮组并列存在，
 *  作为竞争案例。不调 dsh / 不走 MCP / 不依赖外部 monorepo，
 *  全部经 hotspot 现有后端 /api/* 端点（最小化新代码）。
 *
 * 设计边界：
 *  - 纯前端按钮条组件，不引入新 store / 不发新 API
 *  - 每个按钮要么跳路由，要么 fetch 既有 /api/* 端点
 *  - 复用 Icon / 现有 mode / 现有面板
 */
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Icon } from '../../primitives/Icon';
import type { IconName } from '../icons/iconNames';
import { postActionEndpoint } from '../../api/action';

export interface ActionButton {
  key: string;
  label: string;
  description: string;
  /** Semantic icon from the shared registry. */
  icon: IconName;
  /** 路由跳转 */
  to?: string;
  /** 调 /api/* (POST) */
  apiEndpoint?: string;
  /** api 调用方法 */
  apiMethod?: 'POST' | 'GET';
  /** api 调用 body (JSON) */
  apiBody?: Record<string, unknown>;
  /** 成功后是否显示 toast */
  showToast?: boolean;
  /** 成功后跳转路由 (C5-6: 转 Case 成功 → /action 处置) */
  redirectTo?: string;
  /** accent 颜色 (CSS var) */
  accent: 'ai' | 'info' | 'startup' | 'success' | 'warning';
  /** 置灰 (端点未就绪); 点击无动作, description 作 tooltip */
  disabled?: boolean;
}

export const KNOWLEDGE_ACTION_BUTTONS: ActionButton[] = [
  {
    key: 'review',
    label: '出题复习',
    description: 'SM-2 抽认卡，到期条目复习',
    to: '/knowledge/review',
    icon: 'check-check',
    accent: 'success',
  },
  {
    key: 'concept-card',
    label: '概念卡',
    description: '查看概念详情 + 关联条目',
    to: '/knowledge/pipeline?step=process',
    icon: 'file-text',
    accent: 'info',
  },
  {
    key: 'digest',
    label: '写日报周报',
    description: 'POST /api/digests/generate',
    apiEndpoint: '/api/digests/generate',
    apiMethod: 'POST',
    apiBody: { item_ids: [], summary: '' },
    showToast: true,
    icon: 'file-chart-column',
    accent: 'startup',
  },
  {
    key: 'todo',
    label: '转 Case',
    description: 'POST /api/v1/cases 快捕立项 → /action 处置',
    apiEndpoint: '/api/v1/cases',
    apiMethod: 'POST',
    apiBody: {
      title: '从知识管理转 Case',
      question: '从知识管理转 Case：待补充研究问题与范围',
      source: 'knowledge',
      tags: ['from-knowledge'],
    },
    showToast: true,
    redirectTo: '/action',
    icon: 'clipboard-check',
    accent: 'warning',
  },
  {
    key: 'kl-progress',
    label: 'KL 进度',
    description: 'LifecycleProgress 可视化',
    to: '/knowledge/pipeline?step=compile',
    icon: 'clock',
    accent: 'ai',
  },
  {
    key: 'judge-flow',
    label: '研判流',
    description: 'KL T1-T4 阶段推进',
    to: '/knowledge/pipeline?step=process',
    icon: 'activity',
    accent: 'ai',
  },
];

interface KnowledgeActionBarProps {
  /** 自定义按钮集合 (测试用) */
  buttons?: ActionButton[];
  /** 紧凑布局 (默认 false = 标准) */
  compact?: boolean;
}

export function KnowledgeActionBar({ buttons = KNOWLEDGE_ACTION_BUTTONS, compact = false }: KnowledgeActionBarProps) {
  const navigate = useNavigate();
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const handleClick = async (btn: ActionButton) => {
    if (busyKey || btn.disabled) return;
    if (btn.to) {
      navigate(btn.to);
      return;
    }
    if (btn.apiEndpoint) {
      setBusyKey(btn.key);
      try {
        // 非 2xx 由 apiFetch 抛错 → 与原非 ok 分支同样以 toast 呈现
        const data = await postActionEndpoint<{ item?: { id?: string } }>(
          btn.apiEndpoint,
          btn.apiMethod ?? 'POST',
          btn.apiBody || undefined,
        );
        if (btn.showToast) {
          // C5-6: 创建类端点返回 {item:{id}} 时 toast 带实体 id (POST /api/v1/cases)
          const entityId = data?.item?.id;
          setToast(entityId ? `${btn.label} 已创建（${entityId}）` : `${btn.label} 已触发`);
          setTimeout(() => setToast(null), 2500);
        }
        if (btn.redirectTo) navigate(btn.redirectTo);
      } catch (e) {
        // fail-loud: 失败显式报错, 不静默、不跳转
        setToast(`${btn.label} 失败: ${(e as Error).message}`);
        setTimeout(() => setToast(null), 2500);
      } finally {
        setBusyKey(null);
      }
    }
  };

  return (
    <div
      className="knowledge-action-bar mb-4"
      data-testid="knowledge-action-bar"
      style={{
        backgroundColor: 'var(--bg-elevated)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-md)',
        padding: compact ? '8px 12px' : '12px 16px',
      }}
    >
      <div className="flex items-center gap-2 mb-2">
        <span
          className="text-meta font-bold uppercase tracking-wider px-1.5 py-0.5 rounded"
          style={{
            color: 'var(--text-muted)',
            backgroundColor: 'var(--bg-hover)',
            fontFamily: 'var(--font-mono)',
          }}
        >
          c4 · hotspot 独立方案
        </span>
        <span className="text-meta" style={{ color: 'var(--text-muted)' }}>
          知识·执行按钮组（与 dsh-SecNews P3 并列竞争）
        </span>
      </div>

      <div className={`flex flex-wrap gap-2 ${compact ? '' : 'gap-3'}`}>
        {buttons.map(btn => {
          const accentVar = `var(--color-${btn.accent})`;
          const isBusy = busyKey === btn.key;
          return (
            <button
              key={btn.key}
              type="button"
              data-button-key={btn.key}
              disabled={!!busyKey || !!btn.disabled}
              onClick={() => handleClick(btn)}
              className="focus-ring"
              title={btn.description}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: compact ? '4px 10px' : '6px 14px',
                borderRadius: 'var(--radius-sm)',
                fontSize: '12px',
                fontWeight: 500,
                color: isBusy ? 'var(--text-muted)' : accentVar,
                backgroundColor: `color-mix(in srgb, ${accentVar} 8%, transparent)`,
                border: `1px solid color-mix(in srgb, ${accentVar} 40%, transparent)`,
                cursor: btn.disabled ? 'not-allowed' : busyKey ? 'wait' : 'pointer',
                opacity: btn.disabled ? 0.45 : busyKey && !isBusy ? 0.5 : 1,
                transition: 'all var(--duration-fast) var(--ease-out)',
              }}
            >
              <Icon name={btn.icon} size={12} />
              <span>{btn.label}</span>
              {isBusy && (
                <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>...</span>
              )}
            </button>
          );
        })}
      </div>

      {toast && (
        <div
          role="status"
          aria-live="polite"
          style={{
            marginTop: '8px',
            padding: '6px 10px',
            borderRadius: 'var(--radius-sm)',
            fontSize: '11px',
            color: 'var(--text-secondary)',
            backgroundColor: 'var(--bg-hover)',
            border: '1px solid var(--border-color)',
          }}
        >
          {toast}
        </div>
      )}
    </div>
  );
}

export default KnowledgeActionBar;