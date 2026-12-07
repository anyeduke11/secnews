/**
 * SentinelHomeAux — 资讯页容器的辅助片段 (D7 收口时抽出, 用于守住容器 ≤300 行约束)
 *
 * - `RailWithPipe`: 必须是独立组件 —— 在 SentinelHomePage 函数体内调用 usePipe
 *   会落在 Provider 之外, 永远读到 null。
 *
 * v0.9.0 B-6: `SignalPanelLazy`（受管信号完整面板）随 signals 下线一并移除。
 */
import { SentinelRail } from './SentinelRail';
import { usePipe } from '../../shell/pipe';
import type { QualitySummaryRaw } from './feed/feedModel';

export function RailWithPipe({ quality }: { quality: QualitySummaryRaw | null }) {
  const { pipe } = usePipe();
  return <SentinelRail sources={pipe?.sources ?? []} quality={quality} />;
}