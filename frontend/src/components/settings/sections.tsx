/**
 * settings/sections — 设置页面区段定义
 *
 * V9-B6 (2026-12-03, DEV-0474): 导航按 demo `#page-settings` 的 8 项平铺
 * (个人画像 / 知识管理 / 情报源管理 / AI 分析引擎 / 轮询策略 / 通知与输出 /
 *  定时任务 / 数据与隐私) + 既有「总览」体检首屏置首 (demo 无此项, 不删以免
 *  SettingsDashboard 功能丢失, 登记偏离)。
 *
 * 平铺而非分组: demo settings-nav 是 8 项平铺无组标签; 原 4 组 6 cat
 * 的分组层随之退役 (group / SECTION_GROUP_LABELS 无消费者后删除)。
 *
 * 旧 cat 深链兼容: ?cat=general|collection|network|models|ops 经 LEGACY_CAT_MAP
 * 映射到新项 (routes/settings 旧链接、/quality/rejection → ?cat=ops 等不改)。
 *
 * 内容归组 (真实面板, 零新造):
 *   profile  — ModeSwitcher + GeneralSettings + PracticeDomainsCard + ContentPreferencesCard + OrgProfileCard
 *   knowledge— RuntimeVisibilityCard + KLQueueCard + AutoIntakeCard
 *   sources  — SourceSettings + QualitySettings + InfoFilterCard + ProxySettings + MCPSettingsCard
 *   ai       — ModelsSettings + FeatureGatesCard
 *   polling  — CollectionScheduleInfo (采集间隔与调度)
 *   notify   — ExportActionsCard + RejectionLogCard
 *   tasks    — OpsRunsPanel (定时任务运行态)
 *   data     — DatabaseMaintenance (维护/清理/危险区)
 */
import React from 'react';
import { Icon } from '../../primitives/Icon';

export type SectionKey =
  | 'overview'
  | 'profile'
  | 'knowledge'
  | 'sources'
  | 'ai'
  | 'polling'
  | 'notify'
  | 'tasks'
  | 'data';

export interface SectionDef {
  key: SectionKey;
  label: string;
  icon: React.ReactNode;
  desc?: string;
  /** B1 (DEV-0192): 内容版式提示 — form=单列全宽 (默认); mixed=宽屏 ≥2 列多卡网格 */
  layout?: 'form' | 'mixed';
}

export const SECTIONS: SectionDef[] = [
  {
    key: 'overview',
    label: '总览',
    icon: <Icon size={12}><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /></Icon>,
    desc: '体检 · 版本 · 快速跳转',
  },
  {
    key: 'profile',
    label: '个人画像',
    icon: <Icon size={12}><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="12" cy="7" r="4" /></Icon>,
    desc: '主题 / 模式 / 兴趣 / 组织画像',
    layout: 'mixed',
  },
  {
    key: 'knowledge',
    label: '知识管理',
    icon: <Icon size={12}><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></Icon>,
    desc: '运行态 / KL 队列 / 自动入库',
    layout: 'mixed',
  },
  {
    key: 'sources',
    label: '情报源管理',
    icon: <Icon size={12}><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" /></Icon>,
    desc: '信源 / 质量 / 门禁 / 代理 / MCP',
    layout: 'mixed',
  },
  {
    key: 'ai',
    label: 'AI 分析引擎',
    icon: <Icon size={12}><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M9 9h6v6H9z" /><path d="M9 2v2M15 2v2M9 20v2M15 20v2M2 9h2M2 15h2M20 9h2M20 15h2" /></Icon>,
    desc: 'Provider / 密钥 / 场景模型 / 能力开关',
    layout: 'mixed',
  },
  {
    key: 'polling',
    label: '轮询策略',
    icon: <Icon size={12}><path d="M23 4v6h-6" /><path d="M1 20v-6h6" /><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" /></Icon>,
    desc: '采集间隔 / 调度窗口',
  },
  {
    key: 'notify',
    label: '通知与输出',
    icon: <Icon size={12}><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></Icon>,
    desc: '导出动作 / 拒收日志',
  },
  {
    key: 'tasks',
    label: '定时任务',
    icon: <Icon size={12}><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></Icon>,
    desc: 'Job 运行态 / 失败重跑',
  },
  {
    key: 'data',
    label: '数据与隐私',
    icon: <Icon size={12}><ellipse cx="12" cy="5" rx="9" ry="3" /><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" /><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" /></Icon>,
    desc: '数据库维护 / 清理 / 危险区',
  },
];

/** 旧 ?cat= 深链 → 新项 (routes 与 /quality/rejection 等旧链接不改) */
export const LEGACY_CAT_MAP: Record<string, SectionKey> = {
  general: 'profile',
  collection: 'sources',
  network: 'sources',
  models: 'ai',
  ops: 'notify',
};

/** 解析 ?cat= —— 新 key 直通, 旧 key 走兼容映射, 未知回落 overview */
export function resolveSection(cat: string | null | undefined): SectionKey {
  if (!cat) return 'overview';
  if (SECTIONS.some(s => s.key === cat)) return cat as SectionKey;
  return LEGACY_CAT_MAP[cat] ?? 'overview';
}
