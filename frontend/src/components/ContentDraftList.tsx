import { useState, useEffect, useCallback, useRef } from 'react';
import type { ContentDraft } from '../types';
import {
  createContentDraft,
  deleteContentDraft,
  getContentDraftContent,
  listContentDrafts,
} from '../api/shared';
import { useAbortGuard } from '../hooks/useAbortGuard';

export function ContentDraftList() {
  const [drafts, setDrafts] = useState<ContentDraft[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [expandedContent, setExpandedContent] = useState<string>('');
  const [loadingContent, setLoadingContent] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ title: '', content: '' });
  const dead = useAbortGuard(); // P1-7 竞态守卫: 卸载后不写状态
  // D-2 (DEV-0515): 序号守卫 — create/delete 触发的多次 loadDrafts/展开可乱序
  // 返回, 过期响应不得覆盖更新的列表与正文。
  const listSeqRef = useRef(0);
  const expandSeqRef = useRef(0);

  const loadDrafts = useCallback(() => {
    const seq = ++listSeqRef.current;
    setLoading(true);
    setError(null);
    listContentDrafts<ContentDraft>()
      .then(data => {
        if (dead.current || seq !== listSeqRef.current) return;
        setDrafts(data.drafts || []);
        setLoading(false);
      })
      .catch(e => {
        if (dead.current || seq !== listSeqRef.current) return;
        setError(e?.message || String(e));
        setLoading(false);
      });
  }, [dead]);

  useEffect(() => {
    loadDrafts();
  }, [loadDrafts]);

  const handleExpand = (id: number) => {
    const seq = ++expandSeqRef.current;
    if (expandedId === id) {
      setExpandedId(null);
      return;
    }
    setExpandedId(id);
    setLoadingContent(true);
    getContentDraftContent(id)
      .then(data => {
        if (dead.current || seq !== expandSeqRef.current) return;
        setExpandedContent(data.content || '');
        setLoadingContent(false);
      })
      .catch(e => {
        if (dead.current || seq !== expandSeqRef.current) return;
        setExpandedContent(`加载失败: ${e?.message || String(e)}`);
        setLoadingContent(false);
      });
  };

  const handleCreate = () => {
    if (!form.title.trim()) return;
    createContentDraft({ title: form.title.trim(), content: form.content })
      .then(() => {
        if (dead.current) return;
        setForm({ title: '', content: '' });
        setShowForm(false);
        loadDrafts();
      })
      .catch(e => {
        if (dead.current) return;
        setError(e?.message || String(e));
      });
  };

  const handleDelete = (id: number) => {
    deleteContentDraft(id)
      .then(() => {
        if (dead.current) return;
        if (expandedId === id) setExpandedId(null);
        loadDrafts();
      })
      .catch(e => {
        if (dead.current) return;
        setError(e?.message || String(e));
      });
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <span className="text-meta" style={{ color: 'var(--text-muted)' }}>
          草稿 ({drafts.length})
        </span>
        <button
          onClick={() => setShowForm(!showForm)}
          className="btn-ghost px-2 py-0.5 text-meta"
          style={{ color: 'var(--color-ai)' }}
        >
          {showForm ? '取消' : '+ 新建'}
        </button>
      </div>

      {error && (
        <p className="text-meta mb-1" style={{ color: 'var(--color-error)' }}>{error}</p>
      )}

      {showForm && (
        <div className="mb-2 p-2 rounded-[var(--radius-sm)]" style={{ backgroundColor: 'var(--bg-hover)' }}>
          <input
            type="text"
            placeholder="草稿标题"
            value={form.title}
            onChange={e => setForm({ ...form, title: e.target.value })}
            className="w-full mb-1 px-2 py-1 text-meta rounded-[var(--radius-sm)]"
            style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)', color: 'var(--text-primary)' }}
          />
          <textarea
            placeholder="Markdown 内容…"
            value={form.content}
            onChange={e => setForm({ ...form, content: e.target.value })}
            rows={4}
            className="w-full mb-1 px-2 py-1 text-meta rounded-[var(--radius-sm)] resize-y"
            style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)', color: 'var(--text-primary)', fontFamily: 'monospace' }}
          />
          <button
            onClick={handleCreate}
            disabled={!form.title.trim()}
            className="btn-ghost px-2 py-0.5 text-meta w-full"
            style={{ color: 'var(--color-ai)', opacity: form.title.trim() ? 1 : 0.5 }}
          >
            保存草稿
          </button>
        </div>
      )}

      {loading ? (
        <p className="text-meta" style={{ color: 'var(--text-muted)' }}>加载中…</p>
      ) : drafts.length === 0 ? (
        <p className="text-meta" style={{ color: 'var(--text-muted)' }}>暂无草稿</p>
      ) : (
        <div className="space-y-1 max-h-48 overflow-auto">
          {drafts.map(d => (
            <div key={d.id} className="rounded-[var(--radius-sm)]" style={{ backgroundColor: 'var(--bg-hover)' }}>
              <div
                className="flex items-center gap-2 p-1.5 cursor-pointer"
                onClick={() => handleExpand(d.id)}
              >
                <span
                  className="px-1 py-0.5 rounded text-meta shrink-0"
                  style={{
                    backgroundColor: d.status === 'final' ? 'var(--color-success)' : d.status === 'archived' ? 'var(--text-muted)' : 'var(--color-ai)',
                    color: 'var(--text-on-color)',
                  }}
                >
                  {d.status}
                </span>
                <span className="flex-1 truncate text-meta" style={{ color: 'var(--text-primary)' }} title={d.title}>
                  {d.title}
                </span>
                <span className="text-meta shrink-0" style={{ color: 'var(--text-muted)' }}>
                  {new Date(d.updated_at).toLocaleDateString('zh-CN')}
                </span>
                <button
                  onClick={(e) => { e.stopPropagation(); handleDelete(d.id); }}
                  className="text-meta px-1 shrink-0"
                  style={{ color: 'var(--color-error)' }}
                  title="删除"
                >
                  ×
                </button>
              </div>
              {expandedId === d.id && (
                <pre
                  className="text-meta whitespace-pre-wrap p-1.5 max-h-32 overflow-auto"
                  style={{ color: 'var(--text-primary)', fontFamily: 'monospace', borderTop: '1px solid var(--border-color)' }}
                >
                  {loadingContent ? '加载中…' : expandedContent}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
