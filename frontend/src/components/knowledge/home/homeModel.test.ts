/**
 * homeModel 纯函数测试 (V9-B5 / DEV-0473) — Rule 9: 锁业务语义
 *  - 环形布局确定性 (同输入同输出) + count 缩放
 *  - 被截断节点的边不得悬空
 *  - 领域云按真实 domain 聚合, null 归「未归域」
 *  - 1/2/3 键 → SM-2 0/3/5 (Anki 语义), 其它键必须返回 null 不静默给分
 */
import { describe, expect, it } from 'vitest';
import {
  cardTitle, domainBuckets, formatDue, gradeFromKey, ratioText, ringLayout, visibleEdges,
  type ReviewCardItem,
} from './homeModel';
import type { GraphNode } from './homeModel';

const node = (id: string, count: number, domain: string | null = 'security'): GraphNode => ({
  id, label: id.toUpperCase(), domain, count, wiki: 'local', type: 'concept',
});

describe('ringLayout — 确定性布局', () => {
  it('同输入同输出, 半径随 count 单调不减', () => {
    const nodes = [node('a', 1), node('b', 10), node('c', 5)];
    const l1 = ringLayout(nodes);
    const l2 = ringLayout(nodes);
    expect([...l1.entries()]).toEqual([...l2.entries()]);
    expect(l1.get('b')!.r).toBeGreaterThan(l1.get('a')!.r);
    expect(l1.get('c')!.r).toBeGreaterThan(l1.get('a')!.r);
    // 全部落在画布内
    for (const p of l1.values()) {
      expect(p.x).toBeGreaterThan(0);
      expect(p.x).toBeLessThan(760);
      expect(p.y).toBeGreaterThan(0);
      expect(p.y).toBeLessThan(520);
    }
  });

  it('超过上限时按 count 降序截断 (小节点先出局)', () => {
    const nodes = Array.from({ length: 30 }, (_, i) => node(`n${i}`, i));
    const layout = ringLayout(nodes, 760, 520, 26);
    expect(layout.size).toBe(26);
    expect(layout.has('n0')).toBe(false); // count 最小被截断
    expect(layout.has('n29')).toBe(true);
  });
});

describe('visibleEdges — 不画悬空边', () => {
  it('只保留两端都在布局内的边', () => {
    const layout = ringLayout([node('a', 3), node('b', 2)], 760, 520, 1); // 只剩 a
    const edges = [
      { source: 'a', target: 'b', weight: 2, type: 'related' as const },
      { source: 'a', target: 'a', weight: 1, type: 'related' as const },
    ];
    expect(visibleEdges(edges, layout)).toHaveLength(1);
    expect(visibleEdges(edges, layout)[0].target).toBe('a');
  });
});

describe('domainBuckets — 真实域聚合', () => {
  it('按 domain 累计节点与同现次数, 按同现数降序; null → 未归域', () => {
    const buckets = domainBuckets([
      node('a', 5, 'identity'), node('b', 3, 'identity'),
      node('c', 9, 'supply'), node('d', 1, null),
    ]);
    // supply 同现 9 > identity 8 → 排前面 (同现数是主排序键, 与节点数无关)
    expect(buckets).toEqual([
      { domain: 'supply', nodes: 1, items: 9 },
      { domain: 'identity', nodes: 2, items: 8 },
      { domain: '未归域', nodes: 1, items: 1 },
    ]);
  });
});

describe('gradeFromKey — 1/2/3 → SM-2', () => {
  it('1=遗忘(0) / 2=记得(3) / 3=熟练(5), 其它键 null (不静默给分)', () => {
    expect(gradeFromKey('1')).toBe(0);
    expect(gradeFromKey('2')).toBe(3);
    expect(gradeFromKey('3')).toBe(5);
    expect(gradeFromKey('4')).toBeNull();
    expect(gradeFromKey(' ')).toBeNull();
    expect(gradeFromKey('a')).toBeNull();
  });
});

describe('展示格式化', () => {
  it('enrich 命中用 title, 未命中回落 entity_id (不编造)', () => {
    const base: ReviewCardItem = {
      id: 'r1', entity_type: 'hotspot', entity_id: 'h9', easiness: 2.5, interval: 1,
      repetitions: 0, due_at: '2026-12-03T01:00:00Z', last_grade: null,
      last_reviewed_at: null, created_at: '', updated_at: '',
    };
    expect(cardTitle({ ...base, title: '钓鱼攻击' })).toBe('钓鱼攻击');
    expect(cardTitle(base)).toBe('h9');
  });

  it('formatDue 用本地时间, 空值 —; ratioText null → —', () => {
    expect(formatDue(null)).toBe('—');
    expect(formatDue('2026-12-03T01:02:00')).toMatch(/^2026-12-03 01:02$/);
    expect(ratioText(0.8842)).toBe('88.42%');
    expect(ratioText(null)).toBe('—');
  });
});
