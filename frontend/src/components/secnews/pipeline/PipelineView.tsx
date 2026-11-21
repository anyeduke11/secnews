/**
 * PipelineView — 管线观测台
 *
 * 展示 KL 管线五阶段漏斗 + 书签存活三态 + 队列/死信表 + token 台账。
 * v0.7 Batch ⑨ B9-1: 接入 i18n (pipeline.* namespace)
 * B11 (2026-11-21): loading / error 两态收敛到 L1 原语 AsyncState（骨架 + 显式错误 + 重试，
 * 原实现 error 态无重试入口）；stats 就绪后的区块组合逐字保留。
 */
import { useState, useEffect } from 'react';
import { ApiError } from '../../../lib/api';
import { getSecNewsPipeline } from '../../../api/secnews';
import { SecNewsHeader } from '../layout/SecNewsHeader';
import { AliveCard } from './AliveCard';
import { FunnelBar, type StageThroughput } from './FunnelBar';
import { QueueCard } from './QueueCard';
import { TokenLedger } from './TokenLedger';
import { SourceMatrixCard } from './SourceMatrixCard';
import { useI18n } from '../../../contexts/I18nContext';
import { AsyncState } from '../../../primitives/AsyncState';

interface PipelineStats {
  funnel: Array<{ stage: string; count: number }>;
  /** 治理 T3 吞吐口径 (近 7d kl_transition 事件流) — 旧后端缺省, 可选 */
  throughput?: StageThroughput | null;
  queue: { pending: number; running: number; error: number };
  errors: Array<{
    id: number;
    item_id: string;
    stage: string;
    attempts: number;
    last_error: string;
    updated_at: string;
  }>;
  alive: { total: number; alive: number; dead: number; unknown: number };
  ledger: Array<{ model: string; calls: number; total_tokens: number }>;
}

export function PipelineView() {
  const { t } = useI18n();
  const [stats, setStats] = useState<PipelineStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchStats = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getSecNewsPipeline<PipelineStats>();
      setStats(data);
    } catch (e) {
      setError(e instanceof ApiError
        ? `${t('pipeline.data_load_failed')} (${e.status})`
        : t('pipeline.data_load_failed_network'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchStats(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);
  useEffect(() => {
    const timer = window.setInterval(fetchStats, 30_000);
    return () => window.clearInterval(timer);
  }, []);

  if (loading && !stats) {
    return (
      <div className="p-4">
        <AsyncState status="loading" skeletonRows={5} />
      </div>
    );
  }

  return (
    <div>
      <SecNewsHeader title={t('pipeline.title')} onRefresh={fetchStats} refreshing={loading} />
      {error && !loading && !stats && (
        <AsyncState
          status="error"
          errorMessage={error}
          onRetry={fetchStats}
        />
      )}
      {stats && (
        <div className="flex flex-col gap-4">
          <FunnelBar funnel={stats.funnel} throughput={stats.throughput ?? null} />
          <SourceMatrixCard />
          <AliveCard alive={stats.alive} onSwept={fetchStats} />
          <QueueCard queue={stats.queue} errors={stats.errors} />
          <TokenLedger />
        </div>
      )}
    </div>
  );
}
