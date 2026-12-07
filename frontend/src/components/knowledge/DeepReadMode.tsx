/**
 * DeepReadMode — 深度阅读模式
 *
 * 路由: /knowledge/deep-read/:id
 *
 * 双栏布局:
 *  左 (主): 文章全文 (标题 + 正文 + 元数据)
 *  右 (侧栏): LifecycleProgress + 相关概念 + 推荐条目
 *
 * B5 续拆: 容器只保留路由参数 / 状态 / 取数与注意力埋点编排;
 * 纯类型 → deepReadModeModel.ts, 展示区块 → DeepReadHeader / DeepReadArticle / DeepReadSidebar。
 */
import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getKnowledgeItem, getKnowledgeItemChunks, getRecommendedKnowledge, KnowledgeApiError, postAttentionEvent } from '../../api/knowledge';
import type { AttentionEventPayload } from '../../api/knowledge';
import { DeepReadArticle } from './DeepReadArticle';
import { DeepReadHeader } from './DeepReadHeader';
import { DeepReadSidebar } from './DeepReadSidebar';
import type { ChunkInfo, DeepReadItem, RecommendResponse, RecommendResult } from './deepReadModeModel';
import { AsyncState } from '../../primitives/AsyncState';
import { useToast } from '../../primitives/Toast';

export function DeepReadMode() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [item, setItem] = useState<DeepReadItem | null>(null);
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [recommendations, setRecommendations] = useState<RecommendResult[]>([]);
  const [recommendLoading, setRecommendLoading] = useState(false);
  const [chunks, setChunks] = useState<ChunkInfo[]>([]);
  const [chunksLoading, setChunksLoading] = useState(false);
  const [attentionError, setAttentionError] = useState(false);
  const toast = useToast();
  const toastRef = useRef(toast);
  const pendingAttentionRef = useRef<AttentionEventPayload[]>([]);
  const mountedRef = useRef(true);
  toastRef.current = toast;

  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  const queueAttentionFailure = useCallback((payload: AttentionEventPayload) => {
    pendingAttentionRef.current.push(payload);
    if (mountedRef.current) setAttentionError(true);
  }, []);

  const retryAttention = useCallback(async (): Promise<boolean> => {
    const pending = pendingAttentionRef.current.splice(0);
    if (pending.length === 0) {
      if (mountedRef.current) setAttentionError(false);
      return true;
    }
    const results = await Promise.allSettled(pending.map(postAttentionEvent));
    const failed = pending.filter((_, index) => results[index].status === 'rejected');
    pendingAttentionRef.current.push(...failed);
    if (mountedRef.current) setAttentionError(failed.length > 0);
    return failed.length === 0;
  }, []);

  const showDwellFailure = useCallback((payload: AttentionEventPayload) => {
    queueAttentionFailure(payload);
    toastRef.current.show({
      type: 'warning',
      message: '阅读时长未能保存，不影响当前阅读。',
      action: {
        label: '重试',
        onClick: () => {
          void retryAttention().then(ok => {
            if (!ok) {
              toastRef.current.show({ type: 'warning', message: '阅读时长仍未保存，可稍后重试。' });
            }
          });
        },
      },
    });
  }, [queueAttentionFailure, retryAttention]);

  // 加载主条目
  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setItem(null);
    setContent('');
    setAttentionError(false);
    pendingAttentionRef.current = [];

    getKnowledgeItem(id)
      .then(data => {
        if (cancelled) return;
        setItem(data);
        setContent(data.content || '');
      })
      .catch(e => {
        // 404 语义保留: 条目不存在 (客户端 KnowledgeApiError.status) 与请求失败区分展示
        if (!cancelled) {
          setError(e instanceof KnowledgeApiError && e.status === 404 ? '条目未找到' : (e?.message || '加载失败'));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    // P3-2: 深度阅读埋点 — view + dwell (卸载时) + scroll (节流)
    // 注意力数据此前为 0 (前端从未 POST /api/attention/events → 热力图/评分空转)
    // 字段契约见 attention_scorer: dwell_seconds / depth_pct
    const startTs = Date.now();
    postAttentionEvent({ item_id: id, event_type: 'view', detail_json: { source: 'deep-read' } })
      .catch(() => { if (!cancelled) queueAttentionFailure({ item_id: id, event_type: 'view', detail_json: { source: 'deep-read' } }); });

    let lastScrollSent = 0;
    const onScroll = () => {
      const now = Date.now();
      if (now - lastScrollSent < 5000) return; // 节流 5s
      lastScrollSent = now;
      const el = document.scrollingElement || document.documentElement;
      const maxScroll = el.scrollHeight - el.clientHeight;
      const depthPct = maxScroll > 0 ? Math.round((el.scrollTop / maxScroll) * 100) : 0;
      if (depthPct >= 10) {
        postAttentionEvent({ item_id: id, event_type: 'scroll', detail_json: { depth_pct: depthPct } })
          .catch(() => { if (!cancelled) queueAttentionFailure({ item_id: id, event_type: 'scroll', detail_json: { depth_pct: depthPct } }); });
      }
    };
    window.addEventListener('scroll', onScroll, { passive: true });

    return () => {
      cancelled = true;
      window.removeEventListener('scroll', onScroll);
      const dwellMs = Date.now() - startTs;
      if (dwellMs > 3000) {
        const dwellPayload: AttentionEventPayload = {
          item_id: id,
          event_type: 'dwell',
          detail_json: { dwell_seconds: Math.round(dwellMs / 1000) },
        };
        postAttentionEvent(dwellPayload).catch(() => showDwellFailure(dwellPayload));
      }
    };
  }, [id, queueAttentionFailure, showDwellFailure]);

  // 加载推荐条目
  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setRecommendLoading(true);

    // 非 2xx 由 apiFetch 抛错 → 与原 `if (!r.ok) return` 同为静默放弃推荐
    getRecommendedKnowledge<RecommendResponse>(id, 5)
      .then(data => {
        if (!cancelled) setRecommendations(data.items || []);
      })
      .catch(() => { /* 推荐失败静默忽略 */ })
      .finally(() => {
        if (!cancelled) setRecommendLoading(false);
      });

    return () => { cancelled = true; };
  }, [id]);

  // 加载 chunks
  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setChunksLoading(true);
    setChunks([]);

    getKnowledgeItemChunks(id)
      .then(data => {
        if (!cancelled) setChunks(data.chunks || []);
      })
      .catch(() => { /* chunks 加载失败静默忽略 */ })
      .finally(() => {
        if (!cancelled) setChunksLoading(false);
      });

    return () => { cancelled = true; };
  }, [id]);

  if (!id) {
    return (
      <div className="flex items-center justify-center py-16" style={{ color: 'var(--text-muted)' }}>
        <span className="text-sm">缺少条目 ID</span>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <DeepReadHeader item={item} onBack={() => navigate('/knowledge/compile')} />

      {/* 错误状态 */}
      {error && (
        <div
          className="rounded-[var(--radius-md)] p-3 text-xs"
          style={{
            backgroundColor: 'color-mix(in srgb, var(--color-error) 12%, transparent)',
            border: '1px solid var(--color-error)',
            color: 'var(--color-error)',
          }}
        >
          {error}
        </div>
      )}

      {attentionError && (
        <div
          className="rounded-[var(--radius-md)] p-3 text-xs flex items-center justify-between gap-3"
          style={{
            backgroundColor: 'color-mix(in srgb, var(--color-warning) 12%, transparent)',
            border: '1px solid var(--color-warning)',
            color: 'var(--color-warning)',
          }}
          role="status"
        >
          <span>学习记录暂时无法保存，不影响阅读。</span>
          <button type="button" className="sn-ghostbtn" onClick={retryAttention}>重试</button>
        </div>
      )}

      {/* 加载状态 (B15: spinner → AsyncState 骨架, 信息量更高) */}
      {loading && <AsyncState status="loading" skeletonRows={6} />}

      {/* 双栏主体 */}
      {/* C-3 (v0.9.0 R2): 「仅元数据」不进深读 — 显式阻断并说明原因 (不喂空壳给后续研判) */}
      {!loading && !error && item?.content_tier === 'stub' && (
        <div
          className="rounded-[var(--radius-md)] p-6 text-center space-y-2"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
          data-testid="deep-read-stub-blocked"
        >
          <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            该条目仅含元数据，不进入深读
          </p>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            内容完整度分级为「仅元数据」(&lt;200B)。先补全原文或回到知识流水线重新导入后再深读。
          </p>
          <button type="button" className="sn-ghostbtn" onClick={() => navigate('/knowledge/pipeline?step=import')}>
            去知识流水线
          </button>
        </div>
      )}

      {!loading && !error && item && item.content_tier !== 'stub' && (
        <div className="flex gap-3 items-start">
          {/* 左侧主栏: 文章全文 */}
          <DeepReadArticle item={item} content={content} chunks={chunks} chunksLoading={chunksLoading} />

          {/* 右侧侧栏 */}
          <DeepReadSidebar
            item={item}
            recommendations={recommendations}
            recommendLoading={recommendLoading}
            onOpen={(rid) => navigate(`/knowledge/deep-read/${rid}`)}
          />
        </div>
      )}

      {/* 空状态: ID 有效但条目不存在 (由 error 覆盖, 此为兜底) */}
      {!loading && !error && !item && (
        <div
          className="rounded-[var(--radius-md)] p-6 text-center"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
        >
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            条目未找到
          </p>
        </div>
      )}
    </div>
  );
}
