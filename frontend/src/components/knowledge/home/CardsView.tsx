/**
 * knowledge/home/CardsView — 知识卡片视图 (V9-B5 / DEV-0473, demo `#hub-cards`)
 *
 * 真实数据: GET /api/reviews/due?enrich=1 (title/url/category/excerpt) +
 * POST /api/reviews/{type}/{id}/grade (SM-2 评分)。
 * 交互 (demo): 点击卡片 / 空格翻面; 1/2/3 键评分 (遗忘/记得/熟练 → 0/3/5)。
 * demo 的 Anki TSV 导出与「6 张卡片」计数无真实导出端点 → 不实现 (登记偏离)。
 */
import { Icon } from '../../../primitives/Icon';
import { AsyncState } from '../../../primitives/AsyncState';
import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { submitReviewGrade } from '../../../api/action';
import { cardTitle, formatDue, gradeFromKey, type ReviewCardItem } from './homeModel';

export function CardsView({ cards, loading, loadError, onRetry, onGraded }: {
  cards: ReviewCardItem[];
  loading: boolean;
  loadError?: string | null;
  onRetry?: () => void;
  /** 评分成功后由页面刷新队列与统计 (本视图不自行重建数据) */
  onGraded: () => void;
}) {
  const navigate = useNavigate();
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const card = cards[index] ?? null;
  // 评分并发锁: state 是异步的, 同帧连点会双提交 → ref 同步锁
  const busyRef = useRef(false);

  // 队列变化时收敛索引 (评分后 cards 变短)
  useEffect(() => {
    if (index >= cards.length) setIndex(Math.max(0, cards.length - 1));
  }, [cards.length, index]);

  const grade = async (value: number) => {
    if (!card || busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      await submitReviewGrade(card.entity_type, card.entity_id, value);
      setFlipped(false);
      onGraded();
    } catch (e) {
      setError(e instanceof Error ? e.message : '评分提交失败');
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  };

  // 键盘 (空格翻面 / 1 2 3 评分): ref 持最新闭包, 监听只挂一次, 避免每次渲染重挂
  const latest = useRef({ card, grade });
  latest.current = { card, grade };
  useEffect(() => {
    const onKey = (ev: KeyboardEvent) => {
      const { card: c, grade: g } = latest.current;
      if (!c) return;
      const target = ev.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA')) return;
      if (ev.code === 'Space') {
        ev.preventDefault();
        setFlipped(f => !f);
        return;
      }
      const gradeValue = gradeFromKey(ev.key);
      if (gradeValue !== null) {
        ev.preventDefault();
        void g(gradeValue);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  if (loading) return <AsyncState status="loading" skeletonRows={3} />;
  if (loadError) return <AsyncState status="error" errorMessage={loadError} onRetry={onRetry} />;
  if (cards.length === 0) {
    return (
      <div className="sn-kb-empty-block">
        <p>今天没有到期卡片 — 间隔重复会在该复习时提醒你。</p>
        <button type="button" className="sn-ghostbtn" onClick={() => navigate('/knowledge/library')}>去编目挑选</button>
      </div>
    );
  }

  return (
    <div>
      <div className="sn-kb-review-banner">
        <div className="sn-kb-review-icon" aria-hidden><Icon name="refresh-cw" size={18} /></div>
        <div className="sn-kb-review-info">
          <strong>今天有 {cards.length} 张知识卡等待复习</strong>
          <small>间隔重复 + 主动回忆，让资讯真正变成长久记忆。</small>
        </div>
        <span className="mono sn-kb-review-progress">{index + 1} / {cards.length}</span>
      </div>

      <div className="sn-kb-toolbar">
        <div className="sn-kb-filters">
          <span className="sn-kb-filter active">全部到期</span>
          <span className="sn-kb-filter-hint">点击卡片翻面 · 空格翻面 · 1 遗忘 / 2 记得 / 3 熟练</span>
        </div>
        <div className="sn-kb-pager">
          <button type="button" className="sn-ghostbtn" disabled={index === 0} onClick={() => { setFlipped(false); setIndex(i => Math.max(0, i - 1)); }}>上一张</button>
          <button type="button" className="sn-ghostbtn" disabled={index >= cards.length - 1} onClick={() => { setFlipped(false); setIndex(i => Math.min(cards.length - 1, i + 1)); }}>下一张</button>
        </div>
      </div>

      {error && <p className="sn-kb-error" role="alert">{error}</p>}

      {/* 不用 <button>: 聚焦时原生 space→click 会与窗口 keydown 双触发 (翻两次 = 无反应)。
          用 div role=button + 自己处理 Enter/Space, 与全局快捷键同源。 */}
      <div
        role="button"
        tabIndex={0}
        className={`sn-kb-card ${flipped ? 'flipped' : ''}`}
        onClick={() => setFlipped(f => !f)}
        onKeyDown={ev => {
          if (ev.key === 'Enter' || ev.code === 'Space') {
            ev.preventDefault();
            setFlipped(f => !f);
          }
        }}
        aria-label={flipped ? '翻转回问题' : '翻转看答案'}
      >
        <small className="mono">{card!.entity_type} · 到期 {formatDue(card!.due_at)}</small>
        {!flipped ? (
          <strong className="sn-kb-card-q">{cardTitle(card!)}</strong>
        ) : (
          <span className="sn-kb-card-a">
            <span>{card!.excerpt || '该卡片暂无摘要 — 打开原文查看完整内容。'}</span>
            {card!.url && <span className="mono sn-kb-card-url">{card!.url}</span>}
          </span>
        )}
        <span className="sn-kb-card-hint mono">{flipped ? '空格翻回 · 1 遗忘 / 2 记得 / 3 熟练' : '点击或空格翻面'}</span>
      </div>

      <div className="sn-kb-grade-row">
        {[{ key: '1', label: '遗忘', grade: 0 }, { key: '2', label: '记得', grade: 3 }, { key: '3', label: '熟练', grade: 5 }].map(g => (
          <button
            key={g.key}
            type="button"
            className="sn-ghostbtn"
            disabled={busy}
            onClick={() => void grade(g.grade)}
          >
            <span className="mono">{g.key}</span> {g.label}
          </button>
        ))}
      </div>
    </div>
  );
}
