/**
 * SecNewsAnalyze — 研判视图 (workbench/AnalyzeView 并入 SecNews)
 *
 * URL 导入 (POST /api/kl/import/url) + 自由文本 LLM 研判 (evaluate 单轨)。
 * 反馈契约: 每条请求独立 error state, 失败显式呈现。
 * dsh 双轨段已随 2026-11-21 A5 裁决 (dsh 退役) 移除, 生成走 ai_hub (pi 主力)。
 */
import { Icon } from '../../../primitives/Icon';
import { SecNewsHeader } from '../layout/SecNewsHeader';
import { useState } from 'react';
import { ApiError } from '../../../lib/api';
import {
  evaluateContent,
  importKnowledgeUrl,
} from '../../../api/secnews';
import type { EvalResult, ImportResult } from '../../../api/secnews';

export function SecNewsAnalyze() {
  const [url, setUrl] = useState('');
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const [analyzeInput, setAnalyzeInput] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [evalResult, setEvalResult] = useState<EvalResult | null>(null);
  const [evalError, setEvalError] = useState<string | null>(null);

  const handleImport = async () => {
    if (!url.trim()) return;
    setImporting(true);
    setImportResult(null);
    setImportError(null);
    try {
      const d = await importKnowledgeUrl(url.trim());
      setImportResult(d);
    } catch (e) {
      setImportError(e instanceof ApiError
        ? `导入失败 (${e.status})`
        : '导入失败: 网络或后端不可达');
    } finally {
      setImporting(false);
    }
  };

  const handleAnalyze = async () => {
    if (!analyzeInput.trim()) return;
    setAnalyzing(true);
    setEvalResult(null);
    setEvalError(null);
    try {
      let d: EvalResult & { ok?: boolean };
      try {
        d = await evaluateContent(analyzeInput, 'deep');
      } catch (e) {
        if (e instanceof ApiError) {
          setEvalError(`LLM 评测失败 (${e.status})`);
          return; // finally 仍会复位 analyzing
        }
        throw e; // 网络失败 → 外层统一 '研判失败: 网络或后端不可达'
      }
      if (d.ok === false) {
        setEvalError(String(d.error || 'LLM 调用失败'));
      } else {
        setEvalResult(d);
      }
    } catch {
      setEvalError('研判失败: 网络或后端不可达');
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="space-y-3 max-w-[var(--read-w)]">
      <SecNewsHeader title="安全研判" />
      {/* URL 导入 */}
      <section className="p-3 rounded-[var(--radius-sm)]" style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}>
        <h3 className="text-xs font-mono font-semibold mb-2" style={{ color: 'var(--text-primary)' }}>URL 导入</h3>
        <div className="flex items-center gap-2">
          <input
            aria-label="URL"
            value={url}
            onChange={e => setUrl(e.target.value)}
            placeholder="https://..."
            className="flex-1 px-2 py-1 text-xs font-mono rounded"
            style={{ backgroundColor: 'var(--bg-hover)', border: '1px solid var(--border-color)', color: 'var(--text-primary)' }}
          />
          <button onClick={handleImport} disabled={importing || !url.trim()}
            className="btn-secondary text-meta px-3 py-1">
            {importing ? '导入中...' : '导入'}
          </button>
        </div>
        {importError && (
          <p className="mt-2 text-meta font-mono" style={{ color: 'var(--color-error)' }}>{importError}</p>
        )}
        {importResult && (
          <p className="mt-2 text-meta font-mono" style={{ color: 'var(--color-success)' }}>
            <Icon name="check-circle" size={12} /> {importResult.id} · {importResult.title}
          </p>
        )}
      </section>

      {/* 深度研判 */}
      <section className="p-3 rounded-[var(--radius-sm)]" style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}>
        <h3 className="text-xs font-mono font-semibold mb-2" style={{ color: 'var(--text-primary)' }}>
          深度研判 (LLM · ai_hub)
        </h3>
        <textarea
          aria-label="待研判文本"
          value={analyzeInput}
          onChange={e => setAnalyzeInput(e.target.value)}
          placeholder="粘贴待研判的文本..."
          rows={4}
          className="w-full px-2 py-1.5 text-[11px] font-mono rounded resize-y"
          style={{ backgroundColor: 'var(--bg-hover)', border: '1px solid var(--border-color)', color: 'var(--text-primary)' }}
        />
        <button onClick={handleAnalyze} disabled={analyzing || !analyzeInput.trim()}
          className="btn-secondary text-meta px-3 py-1 mt-2">
          {analyzing ? '研判中...' : '开始研判'}
        </button>

        {(evalError || evalResult) && (
          <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div className="p-2 rounded text-meta font-mono"
              style={{ backgroundColor: 'var(--bg-hover)', border: '1px solid var(--border-color)' }}>
              <div style={{ color: 'var(--text-muted)' }}>LLM evaluate</div>
              {evalError && <div className="mt-1" style={{ color: 'var(--color-error)' }}>{evalError}</div>}
              {evalResult && (
                <>
                  <div className="mt-1 text-base font-bold" style={{ color: 'var(--accent)' }}>
                    score: {evalResult.score}
                  </div>
                  {evalResult.reasoning && (
                    <div className="mt-1" style={{ color: 'var(--text-secondary)' }}>{evalResult.reasoning}</div>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
