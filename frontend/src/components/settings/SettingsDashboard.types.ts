/**
 * settings/SettingsDashboard — 接口类型 / 快速跳转常量。
 *
 * 拆分自 SettingsDashboard.tsx, 仅承载类型与常量, 无运行时逻辑.
 */
import type { SectionKey } from './sections';

export interface Props {
  onJump: (cat: SectionKey) => void;
}

export interface HealthPayload {
  ok?: boolean;
  version?: string;
  status?: string;
  uptime_s?: number;
  db?: {
    ok: boolean;
    latency_ms: number;
    size_mb?: number;
    hotspots_count?: number;
    error?: string;
  };
  scheduler?: {
    ok: boolean;
    jobs?: string[];
    error?: string;
  };
  collectors?: {
    last_run?: string;
    watchdog_recoveries_24h?: number;
  };
  cache?: { hit_rate?: number };
}

export interface StatsPayload {
  total_hotspots?: number;
  collect_runs_24h?: number;
  success_rate_24h?: number;
  avg_collect_duration_ms?: number;
  last_fallback_at?: string | null;
}

export interface SourcesHealth {
  total?: number;
  healthy?: number;
  warning?: number;
  dead?: number;
}

// V9-B6 (DEV-0474): 快捷跳转随 demo 8 项 IA 重排 (旧 general/models/collection/network/ops
// 已退役, 深链兼容见 sections.tsx LEGACY_CAT_MAP)
export const QUICK_JUMPS: Array<{ cat: SectionKey; label: string; key: string; note: string }> = [
  { cat: 'profile', label: '个人画像', key: 'profile', note: '主题/模式/兴趣画像' },
  { cat: 'ai', label: 'AI 分析引擎', key: 'ai', note: 'Provider/密钥/场景模型' },
  { cat: 'sources', label: '情报源管理', key: 'sources', note: '信源/质量/门禁/代理' },
  { cat: 'notify', label: '通知与输出', key: 'notify', note: '导出动作/拒收日志' },
  { cat: 'tasks', label: '定时任务', key: 'tasks', note: 'Job 运行态/失败重跑' },
];