/**
 * SourceSettings — 自定义信源管理 + 自动刷新间隔 (V2 哨兵化)
 *
 * Phase 1B 拆自原 SettingsPanel.tsx; V2 三个 st-section:
 *   1. 数据源健康 (healthStats + deadSources 明细)
 *   2. 信源管理 (新增/启用/禁用/探测/删除) — SourceItem 嵌入保留
 *   3. 自动刷新 (useRefreshInterval hook 单一写入口 + 回调)
 */
import { useState, useEffect, useCallback } from 'react';
import { REFRESH_INTERVAL_OPTIONS, useRefreshInterval } from '../../hooks/useRefreshInterval';
import { SourceItem, SourceItemData } from './SourceItem';
import { getApiErrorMessage } from '../../lib/api';
import {
  addCustomSource,
  deleteCustomSource,
  getSourceHealthV2,
  getSourceStats,
  listCustomSources,
  reprobeCustomSource,
  resetSourceHealth,
  toggleCustomSource,
} from '../../api/sources';
import { StatusBadge } from '../../primitives/StatusBadge';
import { useConfirm } from '../../primitives/Confirm';
import { DataTable, type DataTableColumn } from '../../primitives/DataTable';

interface SourceSettingsProps {
  open: boolean;
  onRefreshIntervalChange?: (minutes: number) => void;
}

type SourceMessage = { type: 'ok' | 'error'; text: string } | null;

export function SourceSettings({ open, onRefreshIntervalChange }: SourceSettingsProps) {
  const askConfirm = useConfirm();
  const [sources, setSources] = useState<SourceItemData[]>([]);
  const [newUrl, setNewUrl] = useState('');
  const [newName, setNewName] = useState('');
  const [sourceMessage, setSourceMessage] = useState<SourceMessage>(null);
  const [addingSource, setAddingSource] = useState(false);

  // P5-3: 源健康汇总
  const [healthStats, setHealthStats] = useState<{
    total?: number; active?: number; grace?: number;
    stale?: number; dead?: number; unknown?: number; disabled?: number;
  } | null>(null);
  const [deadSources, setDeadSources] = useState<Array<{
    id?: string; name?: string; category?: string; status?: string;
    last_error?: string | null;
  }>>([]);

  /** B12: 失效/滞后源明细列定义 (源+徽章 / 错误 ellipsis / 重置操作; 闭包 resetSource) */
  const deadSourceColumns: DataTableColumn<{ id?: string; name?: string; category?: string; status?: string; last_error?: string | null }>[] = [
    {
      key: 'source',
      header: '源',
      align: 'left',
      render: s => (
        <>
          <span className="st-nm">{s.category}/{s.name}</span>
          <StatusBadge tone={s.status === 'dead' ? 'risk' : 'warn'} dot style={{ marginLeft: 8 }}>{s.status}</StatusBadge>
        </>
      ),
    },
    {
      key: 'error',
      header: '错误',
      align: 'left',
      render: s => (
        <span
          className="block"
          style={{ color: 'var(--sn-ink-3)', maxWidth: 280, overflow: 'hidden', textOverflow: 'ellipsis' }}
          title={s.last_error ?? ''}
        >
          {s.last_error || '—'}
        </span>
      ),
    },
    {
      key: 'action',
      header: '操作',
      align: 'left',
      width: 80,
      render: s => (
        <button type="button" className="st-btn primary" onClick={() => resetSource(s.category || '', s.name || '')}>
          重置
        </button>
      ),
    },
  ];

  useEffect(() => {
    if (!open) return;
    getSourceStats()
      .then(d => setHealthStats(d as NonNullable<typeof healthStats>))
      .catch(() => {});
    getSourceHealthV2()
      .then(d => {
        const all = (d as { sources?: any[] })?.sources ?? [];
        setDeadSources(all.filter((s: any) => s.status === 'dead' || s.status === 'stale'));
      })
      .catch(() => {});
  }, [open]);

  const resetSource = useCallback(async (cat: string, name: string) => {
    if (!(await askConfirm({ title: '重置信源健康度', message: `确定重置信源「${cat}/${name}」的健康度统计?`, danger: true }))) return;
    try {
      await resetSourceHealth(cat, name);
      const d = await getSourceHealthV2();
      const all = (d as { sources?: any[] })?.sources ?? [];
      setDeadSources(all.filter((s: any) => s.status === 'dead' || s.status === 'stale'));
    } catch (e: any) {
      setSourceMessage({ type: 'error', text: `重置失败: ${e?.message || e}` });
    }
  }, [askConfirm]);

  // c6 收敛: 刷新间隔单一写入口 = useRefreshInterval hook (setState + localStorage + 后端同步)
  const { interval: currentInterval, setInterval: setRefreshInterval } = useRefreshInterval();
  const [refreshMessage, setRefreshMessage] = useState<SourceMessage>(null);

  const refreshSources = useCallback(async () => {
    try {
      const d = await listCustomSources();
      setSources((d.sources as unknown as SourceItemData[]) || []);
    } catch { /* 静默 */ }
  }, []);

  useEffect(() => {
    if (!open) return;
    refreshSources();
    setRefreshMessage(null);
  }, [open, refreshSources]);

  const addSource = useCallback(async () => {
    if (!newUrl.trim()) {
      setSourceMessage({ type: 'error', text: 'URL 不能为空' });
      return;
    }
    setAddingSource(true);
    setSourceMessage(null);
    try {
      // apiFetch 非 ok 时抛错 (message 经 getApiErrorMessage 友好化) → 统一走 catch
      const d = await addCustomSource({ url: newUrl.trim(), name: newName.trim() });
      setSourceMessage({
        type: 'ok',
        text: `已添加 (分类=${d.category}, 延迟=${String(d.probe.latency_ms)}ms)`,
      });
      setNewUrl('');
      setNewName('');
      refreshSources();
    } catch (e: any) {
      setSourceMessage({ type: 'error', text: getApiErrorMessage(e) || e?.message || '添加失败' });
    } finally {
      setAddingSource(false);
    }
  }, [newUrl, newName, refreshSources]);

  const deleteSource = useCallback(async (id: number) => {
    if (!(await askConfirm({ title: '删除信源', message: `确定删除 source #${id}?`, danger: true }))) return;
    try {
      await deleteCustomSource(id);
    } catch {}
    refreshSources();
  }, [refreshSources, askConfirm]);

  const toggleSource = useCallback(async (id: number, enabled: boolean) => {
    try {
      await toggleCustomSource(id, enabled);
    } catch {}
    refreshSources();
  }, [refreshSources]);

  const probeSource = useCallback(async (id: number) => {
    try {
      // 统一走 api/sources.ts 收敛端点 (不再裸拼 URL)
      const d = await reprobeCustomSource(id);
      const probe = d.probe as { error?: string; latency_ms?: number } | undefined;
      if (d.status === 'ok') {
        setSourceMessage({ type: 'ok', text: `探测成功: ${probe?.latency_ms}ms` });
      } else {
        setSourceMessage({ type: 'error', text: `探测失败: ${probe?.error || 'unknown'}` });
      }
    } catch {
      setSourceMessage({ type: 'error', text: '探测请求失败' });
    }
    refreshSources();
  }, [refreshSources]);

  return (
    <div className="space-y-3" data-testid="source-settings">
      {/* 数据源健康 */}
      {healthStats && (healthStats.total ?? 0) > 0 && (
        <section className="st-section" aria-label="数据源健康">
          <h3>数据源健康: 共 {healthStats.total} 源</h3>
          <p className="st-section-desc">
            失效源由源级调度器跳过; 可手动重置或等待每日 03:30 探活恢复。
          </p>
          <div className="st-section-body">
            <div className="st-ctrlrow" style={{ gap: 8 }}>
              <StatusBadge tone="ok" dot>活跃 {healthStats.active ?? 0}</StatusBadge>
              {(healthStats.grace ?? 0) > 0 && <StatusBadge tone="neutral" dot>观察 {healthStats.grace}</StatusBadge>}
              {(healthStats.stale ?? 0) > 0 && <StatusBadge tone="warn" dot blink>滞后 {healthStats.stale}</StatusBadge>}
              {(healthStats.dead ?? 0) > 0 && <StatusBadge tone="risk" dot>失效 {healthStats.dead}</StatusBadge>}
              {(healthStats.unknown ?? 0) > 0 && <StatusBadge tone="neutral" dot>待定 {healthStats.unknown}</StatusBadge>}
              {(healthStats.disabled ?? 0) > 0 && <StatusBadge tone="neutral" dot>禁用 {healthStats.disabled}</StatusBadge>}
            </div>
            {deadSources.length > 0 && (
              <DataTable
                columns={deadSourceColumns}
                rows={deadSources}
                rowKey={s => s.id || `${s.category}/${s.name}`}
                rowClassName={s => (s.status === 'dead' ? 'is-warn' : '')}
                stickyHeader={false}
                caption="失效/滞后源明细"
              />
            )}
          </div>
        </section>
      )}

      {/* 信源管理 */}
      <section className="st-section" aria-label="信源管理">
        <h3>信源管理 ({sources.length})</h3>
        <p className="st-section-desc">
          增删改查自定义信源 — 添加时自动探测延迟与分类, 启用/禁用即时生效。
        </p>
        <div className="st-section-body">
          <div className="st-rule">
            <div>
              <p className="st-label">URL</p>
              <p className="st-key">https://example.com/news</p>
            </div>
            <div className="st-ctrl">
              <input
                type="text" value={newUrl} onChange={e => setNewUrl(e.target.value)}
                placeholder="https://example.com/news"
                className="st-input" aria-label="新信源 URL"
                data-testid="source-url-input"
              />
            </div>
          </div>
          <div className="st-rule">
            <div><p className="st-label">名称</p><p className="st-key">可选</p></div>
            <div className="st-ctrl">
              <input
                type="text" value={newName} onChange={e => setNewName(e.target.value)}
                placeholder="名称（可选）"
                className="st-input" aria-label="新信源 名称"
              />
            </div>
          </div>
          <div className="st-actionbar">
            {sourceMessage && (
              <span className={`st-ab-msg ${sourceMessage.type === 'ok' ? 'ok' : 'bad'}`}>{sourceMessage.text}</span>
            )}
            <button type="button" className="st-btn primary" onClick={addSource} disabled={addingSource}>
              {addingSource ? '探测中...' : '添加（自动探测+分类）'}
            </button>
          </div>

          {sources.length === 0 ? (
            <p className="st-cellnote">尚未添加</p>
          ) : (
            <div className="st-section-body">
              {sources.map(s => (
                <SourceItem key={s.id} source={s} onToggle={toggleSource} onProbe={probeSource} onDelete={deleteSource} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 自动刷新 */}
      <section className="st-section" aria-label="自动刷新">
        <h3>自动刷新</h3>
        <p className="st-section-desc">
          设置后立即生效, 下次自动刷新按新间隔进行 (经 useRefreshInterval 写入 localStorage 并同步后端采集频率)。
        </p>
        <div className="st-section-body">
          <div className="st-cellgrid">
            {REFRESH_INTERVAL_OPTIONS.map(opt => {
              const active = currentInterval === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  className={active ? 'st-btn primary' : 'st-btn'}
                  onClick={() => {
                    setRefreshInterval(opt.value);
                    onRefreshIntervalChange?.(opt.value);
                    setRefreshMessage({ type: 'ok', text: `已选择: ${opt.label}` });
                  }}
                  aria-pressed={active}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          {refreshMessage && (
            <p className={`st-cellnote`} style={{ color: refreshMessage.type === 'ok' ? 'var(--sn-mint)' : 'var(--sn-red)' }}>
              {refreshMessage.text}
            </p>
          )}
        </div>
      </section>
    </div>
  );
}

export default SourceSettings;