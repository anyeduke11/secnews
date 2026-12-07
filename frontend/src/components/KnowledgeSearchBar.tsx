import { useCallback, useEffect, useRef, useState } from 'react';
import { searchKnowledge } from '../api/knowledge';
import { Icon } from '../primitives/Icon';

interface SearchResult {
  id: string;
  title: string;
  source: 'hotspot' | 'local';
  url: string;
  score: number;
}

interface KnowledgeSearchBarProps {
  /** 选中结果时的回调 */
  onSelect?: (result: SearchResult) => void;
}

/**
 * Phase 1j Task 10.6: 联邦搜索栏
 *
 * 调用 GET /api/knowledge/search?q=&limit=20 跨 hotspot + local wiki 搜索。
 * 结果按 source 区分颜色（hotspot=蓝 / local=紫）。
 * 300ms debounce + 最小 2 字符触发 + Escape 清除。
 */
export default function KnowledgeSearchBar({ onSelect }: KnowledgeSearchBarProps) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [showResults, setShowResults] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  // D-2 (DEV-0515): 序号守卫 — debounce 只挡触发, 挡不住两个在途请求乱序返回
  // (旧 query 的响应晚到会覆盖新结果), 过期响应一律丢弃。
  const seqRef = useRef(0);

  // Debounced search
  const doSearch = useCallback((q: string) => {
    if (q.trim().length < 2) {
      seqRef.current++; // 使在途请求作废, 避免清空后又被旧响应填满
      setResults([]);
      setShowResults(false);
      return;
    }
    const seq = ++seqRef.current;
    setLoading(true);
    searchKnowledge<{ results?: SearchResult[] }>(q.trim(), 20)
      .then(data => {
        if (seq !== seqRef.current) return;
        setResults(Array.isArray(data?.results) ? data.results : []);
        setShowResults(true);
      })
      .catch(() => {
        if (seq !== seqRef.current) return;
        setResults([]);
        setShowResults(false);
      })
      .finally(() => { if (seq === seqRef.current) setLoading(false); });
  }, []);

  // Input change handler with 300ms debounce
  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setQuery(val);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => doSearch(val), 300);
  };

  // Keyboard: Escape to clear
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      setQuery('');
      setResults([]);
      setShowResults(false);
    }
  };

  // Click outside to close results
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setShowResults(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const handleSelect = (result: SearchResult) => {
    onSelect?.(result);
    setShowResults(false);
    // If result has a URL, open in new tab
    if (result.url) {
      window.open(result.url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div ref={containerRef} className="relative flex-1 max-w-md">
      <div className="relative">
        <input
          type="text"
          value={query}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          placeholder="搜索知识库（hotspot + local）..."
          className="tech-input w-full rounded-[var(--radius-md)] px-3 py-1.5 pl-8 text-xs"
          aria-label="联邦搜索"
        />
        <span
          className="absolute left-2.5 top-1/2 -translate-y-1/2 text-xs"
          style={{ color: 'var(--text-muted)' }}
        >
          <Icon name={loading ? 'loader-circle' : 'search'} size={13} className={loading ? 'animate-spin' : undefined} />
        </span>
      </div>

      {showResults && results.length > 0 && (
        <div
          className="absolute z-50 mt-1 w-full rounded-[var(--radius-md)] shadow-card max-h-80 overflow-y-auto"
          style={{
            backgroundColor: 'var(--bg-elevated)',
            border: '1px solid var(--border-color)',
          }}
        >
          <div className="px-2.5 py-1.5 text-meta border-b" style={{ borderColor: 'var(--border-color)', color: 'var(--text-muted)' }}>
            {results.length} 条结果
          </div>
          <ul>
            {results.map(r => (
              <li key={`${r.source}-${r.id}`}>
                <button
                  onClick={() => handleSelect(r)}
                  className="w-full text-left px-2.5 py-1.5 text-xs hover:bg-[var(--bg-hover)] flex items-center gap-2"
                  style={{ borderBottom: '1px solid var(--border-color)' }}
                >
                  <span
                    className="inline-block px-1.5 py-0.5 rounded text-meta font-medium flex-shrink-0"
                    style={{
                      backgroundColor: r.source === 'local' ? 'color-mix(in srgb, var(--color-startup) 15%, transparent)' : 'color-mix(in srgb, var(--color-info) 15%, transparent)',
                      color: r.source === 'local' ? 'var(--color-startup)' : 'var(--color-info)',
                    }}
                  >
                    {r.source === 'local' ? 'LOCAL' : 'HOTSPOT'}
                  </span>
                  <span
                    className="flex-1 truncate"
                    style={{ color: 'var(--text-primary)' }}
                    title={r.title}
                  >
                    {r.title}
                  </span>
                  <span className="flex-shrink-0 inline-flex items-center gap-1 text-meta" style={{ color: 'var(--text-muted)' }}>
                    <Icon name="star" size={10} />
                    {r.score}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {showResults && results.length === 0 && !loading && (
        <div
          className="absolute z-50 mt-1 w-full rounded-[var(--radius-md)] px-2.5 py-2 text-xs"
          style={{
            backgroundColor: 'var(--bg-elevated)',
            border: '1px solid var(--border-color)',
            color: 'var(--text-muted)',
          }}
        >
          无匹配结果
        </div>
      )}
    </div>
  );
}
