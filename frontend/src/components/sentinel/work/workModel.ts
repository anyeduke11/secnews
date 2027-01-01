/**
 * work/workModel — /work 工作台的纯函数层 (V9-B4 / DEV-0472)
 *
 * 只做确定性变换 (Rule 5): markdown 轻解析 / 漏斗→四步状态 / 置信度代理指标 / runlog。
 * 不在此处发请求、不读 localStorage —— 数据全部由 WorkbenchPage 从真实 API 拉取后传入。
 */

/** 简报中一个 `## 标题` 分节 */
export interface BriefBlock {
  title: string;
  lines: string[];
}

export interface ParsedBrief {
  /** 文档一级标题 (`# 工作流日报 …`); 后端 body_md 首行恒为 H1, 剥壳后单独返回, 不把 `#` 原样漏给用户 */
  title: string | null;
  /** 第一个 `##` 之前的导语 (后端 header / fallback 提示) */
  preamble: string[];
  blocks: BriefBlock[];
}

/**
 * 轻量 markdown 解析 — 只覆盖后端 workflow_brief_service 真实产出的子集:
 * `# ` 文档标题 / `## ` 分节 / `- ` 列表 / 其余非空行按段落。
 * 可选加粗标记 `**x**` 剥壳 (无富文本渲染器)。
 */
export function parseBrief(bodyMd: string): ParsedBrief {
  let title: string | null = null;
  const preamble: string[] = [];
  const blocks: BriefBlock[] = [];
  for (const raw of (bodyMd || '').split('\n')) {
    const line = raw.trim();
    if (!line) continue;
    const clean = line.replace(/\*\*(.+?)\*\*/g, '$1');
    if (clean.startsWith('# ')) {
      if (title === null) title = clean.slice(2).trim();
      continue;
    }
    if (clean.startsWith('## ')) {
      blocks.push({ title: clean.slice(3).trim(), lines: [] });
      continue;
    }
    const target = blocks.length ? blocks[blocks.length - 1].lines : preamble;
    target.push(clean);
  }
  return { title, preamble, blocks };
}

/** 简报正文纯文本长度 (阅读时长估算用, 300 字/分钟) */
export function readingMinutes(bodyMd: string): number {
  const chars = (bodyMd || '').replace(/\s+/g, '').length;
  return Math.max(1, Math.round(chars / 300));
}

export type StageState = 'done' | 'active' | 'pending';

export interface WorkStage {
  key: string;
  label: string;
  desc: string;
  state: StageState;
  count: number | null;
}

/** pipeline funnel 的单项 (pipe.tsx 的 PipeSnapshot.funnel 口径) */
export interface FunnelItem {
  stage: string;
  count: number;
}

const funnelCount = (funnel: FunnelItem[] | null, stage: string): number | null =>
  funnel?.find(f => f.stage === stage)?.count ?? null;

/**
 * demo 四步 (信号采集 / 语义理解 / 知识沉淀 / 行动建议) ← 真实 KL 五阶段映射:
 *  - 信号采集 = kl:raw
 *  - 语义理解 = kl:refine + kl:link
 *  - 知识沉淀 = kl:structure + kl:publish
 *  - 行动建议 = 建议总数 (advice counts)
 * 状态: 第一个计数为 0 的步骤 = active, 之后 pending, 之前 done; null (无数据) 一律 pending。
 */
export function workStages(funnel: FunnelItem[] | null, adviceTotal: number | null): WorkStage[] {
  const raw = funnelCount(funnel, 'kl:raw');
  const refine = funnelCount(funnel, 'kl:refine');
  const link = funnelCount(funnel, 'kl:link');
  const structure = funnelCount(funnel, 'kl:structure');
  const publish = funnelCount(funnel, 'kl:publish');
  const semantic = refine === null && link === null ? null : (refine ?? 0) + (link ?? 0);
  const knowledge =
    structure === null && publish === null ? null : (structure ?? 0) + (publish ?? 0);

  const defs: { key: string; label: string; desc: string; count: number | null }[] = [
    { key: 'collect', label: '信号采集', desc: '聚合多源资讯，自动去重与分级', count: raw },
    { key: 'understand', label: '语义理解', desc: '提取实体、技战术与影响范围', count: semantic },
    { key: 'sediment', label: '知识沉淀', desc: '关联历史事件，生成结构化简报', count: knowledge },
    { key: 'advice', label: '行动建议', desc: '基于资产指纹生成响应任务', count: adviceTotal },
  ];

  // 线性流程语义: 前面的空档会阻断后续步骤 (funnel 有建议但 refine=0 视为数据滞后, 不标 done)
  let blocked = false;
  return defs.map(d => {
    if (d.count === null) return { ...d, state: 'pending' as StageState };
    if (blocked) return { ...d, state: 'pending' as StageState };
    if (d.count > 0) return { ...d, state: 'done' as StageState };
    // 第一个空档 = 当前进行中的步骤, 其后一律 pending
    blocked = true;
    return { ...d, state: 'active' as StageState };
  });
}

export interface Confidence {
  label: '高' | '中' | '低' | '—';
  ratio: number | null;
  note: string;
}

/**
 * 置信度代理指标 (demo「AI 分析置信度」为本地 mock, 真实后端无该字段):
 * 取简报 stats.funnel 第一段「资讯→情报确认率」+ 近 24h 主干 span 数作分母说明。
 * 这是已登记偏离 (DEV-0472) —— 不编造置信度, 只暴露真实可算的确认率。
 */
export function confidenceOf(stats: Record<string, unknown> | null): Confidence {
  const funnel = stats?.funnel as { stages?: { rate?: number | null; numerator?: number; denominator?: number }[] } | undefined;
  const first = funnel?.stages?.[0];
  const rate = typeof first?.rate === 'number' ? first.rate : null;
  if (rate === null) return { label: '—', ratio: null, note: '简报尚未包含漏斗统计' };
  const num = first?.numerator ?? 0;
  const den = first?.denominator ?? 0;
  const label = rate >= 0.8 ? '高' : rate >= 0.5 ? '中' : '低';
  const span = typeof stats?.trunk_span_24h === 'number' ? stats.trunk_span_24h : null;
  const note = `资讯→情报确认率 ${(rate * 100).toFixed(1)}% (${num}/${den})`
    + (span !== null ? ` · 近 24h 主干 span ${span} 次` : '');
  return { label, ratio: rate, note };
}

export interface RunlogLine {
  text: string;
  ok: boolean;
}

/** runlog = 真实管道计数拼装 (demo 的固定四行文案为 mock, 此处全部换真实数) */
export function runlogLines(pipe: {
  total?: number;
  dead?: number;
  funnel?: FunnelItem[] | null;
  queue?: { pending: number; running: number; error: number } | null;
} | null): RunlogLine[] {
  if (!pipe) return [];
  const lines: RunlogLine[] = [];
  const total = pipe.total ?? 0;
  const dead = pipe.dead ?? 0;
  lines.push({ text: `${total} sources registered${dead ? ` · ${dead} dead` : ''}`, ok: dead === 0 });
  const raw = funnelCount(pipe.funnel ?? null, 'kl:raw');
  const dedup = funnelCount(pipe.funnel ?? null, 'kl:deduped');
  const link = funnelCount(pipe.funnel ?? null, 'kl:link');
  if (raw !== null) lines.push({ text: `${raw} signals collected`, ok: raw > 0 });
  if (dedup !== null) lines.push({ text: `${dedup} signals deduplicated`, ok: dedup > 0 });
  if (link !== null) lines.push({ text: `${link} knowledge graph linked`, ok: link > 0 });
  const q = pipe.queue;
  if (q) lines.push({ text: `queue pending ${q.pending} · running ${q.running} · error ${q.error}`, ok: q.error === 0 });
  return lines;
}

/**
 * 后端 advice counts 的真实键 = `"{status}:{advice_type}"` (advice_service.py
 * `counts[f"{row['status']}:{row['advice_type']}"]`), 不是 `counts.draft`。
 * 取 `counts.draft` 会恒 undefined → 待确认数恒「—」/ 完成率恒 0/0 (F5 复核 V9-B4-B #1)。
 */
export function sumAdviceCounts(counts: Record<string, number> | null, status: string): number {
  if (!counts) return 0;
  let n = 0;
  for (const [key, value] of Object.entries(counts)) {
    if (key.startsWith(`${status}:`)) n += value;
  }
  return n;
}

/** 建议完成率 (demo mini-progress 的 actionPercentInline 真实版) */
export function adviceDoneRatio(counts: Record<string, number> | null): { done: number; total: number; pct: number } {
  const confirmed = sumAdviceCounts(counts, 'confirmed');
  const draft = sumAdviceCounts(counts, 'draft');
  const total = confirmed + draft;
  return { done: confirmed, total, pct: total ? Math.round((confirmed / total) * 100) : 0 };
}
