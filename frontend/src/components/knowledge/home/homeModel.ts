/**
 * knowledge/home/homeModel — /knowledge 主页纯函数层 (V9-B5 / DEV-0473)
 *
 * 只做确定性变换 (Rule 5): 图谱环形布局 / 域聚合 / 复习评分键映射 / 展示格式化。
 * 不在此发请求、不读 localStorage —— 数据由 KnowledgeHomePage 从真实 API 拉取后传入。
 */
import type { ReviewItem } from '../../../api/action';
import type { KnowledgeGraphPayload } from '../../../api/knowledge';

export type GraphNode = KnowledgeGraphPayload['nodes'][number];
export type GraphEdge = KnowledgeGraphPayload['edges'][number];

export interface Point {
  x: number;
  y: number;
  r: number;
}

/**
 * 确定性环形布局 — 不引第三方力导向库 (Rule 2):
 * 节点按 count 降序取前 max 个, 半径按 count 相对最大值缩放 9~22px。
 * 同输入同输出 (测试可锁), 无随机数。
 */
export function ringLayout(nodes: GraphNode[], width = 760, height = 520, max = 26): Map<string, Point> {
  const picked = [...nodes].sort((a, b) => b.count - a.count).slice(0, max);
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) / 2 - 48;
  const maxCount = picked.reduce((m, n) => Math.max(m, n.count), 1);
  const out = new Map<string, Point>();
  picked.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / Math.max(picked.length, 1) - Math.PI / 2;
    out.set(n.id, {
      x: Math.round(cx + radius * Math.cos(angle)),
      y: Math.round(cy + radius * Math.sin(angle)),
      r: Math.round(9 + 13 * (n.count / maxCount)),
    });
  });
  return out;
}

/** 只保留两端都在布局内的边 (被截断节点的边不画, 避免悬空线) */
export function visibleEdges(edges: GraphEdge[], layout: Map<string, Point>): GraphEdge[] {
  return edges.filter(e => layout.has(e.source) && layout.has(e.target));
}

export interface DomainBucket {
  domain: string;
  nodes: number;
  items: number;
}

/** 领域云: 按 graph 节点的 domain 聚合节点数与出现次数 (真实数据, 非静态清单) */
export function domainBuckets(nodes: GraphNode[]): DomainBucket[] {
  const map = new Map<string, DomainBucket>();
  for (const n of nodes) {
    const domain = n.domain?.trim() || '未归域';
    const bucket = map.get(domain) ?? { domain, nodes: 0, items: 0 };
    bucket.nodes += 1;
    bucket.items += n.count;
    map.set(domain, bucket);
  }
  return [...map.values()].sort((a, b) => b.items - a.items);
}

/** 复习队列行 (enrich=1 时后端附加 title/url/category/excerpt) */
export interface ReviewCardItem extends ReviewItem {
  title?: string | null;
  url?: string | null;
  category?: string | null;
  excerpt?: string | null;
  source_found?: boolean;
}

/**
 * 键盘评分映射 (demo 的知识卡 1/2/3 键 → Anki 语义):
 * 1 = 遗忘 → SM-2 grade 0; 2 = 记得 → 3; 3 = 熟练 → 5。
 * 只认这三键, 其余返回 null (不静默给分, Rule 12)。
 */
export const GRADE_KEYS: Record<string, number> = { '1': 0, '2': 3, '3': 5 };

export function gradeFromKey(key: string): number | null {
  return Object.prototype.hasOwnProperty.call(GRADE_KEYS, key) ? GRADE_KEYS[key] : null;
}

/** 卡片正面标题: enrich 命中用 title, 未命中回落到实体 id (如实暴露, 不编造) */
export function cardTitle(item: ReviewCardItem): string {
  return item.title?.trim() || item.entity_id;
}

/** 到期时间展示 (本地 YYYY-MM-DD HH:mm); 空值返回「—」 */
export function formatDue(dueAt: string | null | undefined): string {
  if (!dueAt) return '—';
  const d = new Date(dueAt);
  if (Number.isNaN(d.getTime())) return dueAt;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** 主线占比展示 (hub-stats mainline_ratio 0~1), null → 「—」 */
export function ratioText(ratio: number | null | undefined): string {
  return ratio == null ? '—' : `${(ratio * 100).toFixed(2)}%`;
}
