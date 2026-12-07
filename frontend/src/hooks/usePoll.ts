/**
 * usePoll — 带 Page Visibility 门控的轮询 (v0.9.0 R3 D-2, DEV-0515)
 *
 * 审计口径: 全站 11 处 setInterval 轮询无可见性门控 (最密 5s/2s),
 * 后台标签页持续打后端。本 hook 统一收口:
 *  - 标签页 hidden: 停止定时器 (零请求, 省电省连接);
 *  - 恢复 visible: 重启定时; `immediate: true` 时另补跑一次;
 *  - intervalMs 传 null/0 表示暂停 (如 TaskMonitor 的 autoRefresh 开关)。
 *
 * 非 usePoll 场景 (手动 setTimeout 任务轮询) 可用 `isPollable()`
 * 在 tick 首行门控: hidden 时跳过本轮但保留循环。
 */
import { useEffect, useRef } from 'react';

/** 当前是否值得发起轮询请求 (SSR 安全; document 不存在视为可轮询) */
export function isPollable(): boolean {
  return typeof document === 'undefined' || !document.hidden;
}

export interface UsePollOptions {
  /**
   * true: start (挂载可见 / 恢复可见) 时立即跑一次 fn —— 适合替换
   * 「mount 首拉 + interval」两段式位点 (ActiveAlertsBanner / PipelineView)。
   * false (默认): 纯定时 tick —— 适合本就有独立首拉 effect、或只需定时兜底的
   * 位点 (SentinelHomePage 轮询 / TaskMonitor autoRefresh), 避免挂载双拉。
   */
  immediate?: boolean;
}

export function usePoll(
  fn: () => void,
  intervalMs: number | null | undefined,
  { immediate = false }: UsePollOptions = {},
): void {
  const fnRef = useRef(fn);
  fnRef.current = fn;

  useEffect(() => {
    if (!intervalMs || intervalMs <= 0) return;
    let timer: ReturnType<typeof setInterval> | null = null;
    const start = () => {
      if (timer) return;
      if (immediate) fnRef.current(); // 恢复可见时补一次, 数据不落后
      timer = setInterval(() => {
        if (isPollable()) fnRef.current();
      }, intervalMs);
    };
    const stop = () => {
      if (timer) {
        clearInterval(timer);
        timer = null;
      }
    };
    const onVisibility = () => {
      if (document.hidden) stop();
      else start();
    };
    if (isPollable()) start();
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      stop();
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [intervalMs]);
}

export default usePoll;
