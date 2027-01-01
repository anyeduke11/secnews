/**
 * workModel 纯函数测试 (V9-B4 / DEV-0472) — Rule 9:
 * 断言锁的是业务语义 (为什么), 不是实现细节:
 *  - 简报分节基于后端真实 body_md 结构, 加粗剥壳防止前端露出 `**`
 *  - 四步状态表达「当前卡在哪个阶段」, 空档之前为 done、之后为 pending
 *  - 置信度是真实确认率代理, 无统计时必须显示「—」而不是编一个数字
 *  - runlog 的 ok 直接决定 ✓/⚠, 源有 dead 必须变警告
 */
import { describe, expect, it } from 'vitest';
import {
  adviceDoneRatio, confidenceOf, parseBrief, readingMinutes, runlogLines, workStages,
} from './workModel';

describe('parseBrief — 后端 workflow_brief_service body_md 结构', () => {
  const body = [
    '> ⚠ 本期 AI 摘要不可用 (fallback)',
    '## 摘要',
    '攻击者正从漏洞利用转向身份与供应链。',
    '',
    '## 链路漏斗',
    '- 资讯→情报确认率: **62.5%** (5/8)',
    '- 建议→Case 升格率: 20.0% (1/5)',
    '## 当日动作',
    '- confirmed 情报 3 / 新增建议 2',
  ].join('\n');

  it('按 ## 分节, 导语与列表行各归其位, 加粗标记剥壳', () => {
    const parsed = parseBrief(body);
    expect(parsed.title).toBeNull();
    expect(parsed.preamble).toEqual(['> ⚠ 本期 AI 摘要不可用 (fallback)']);
    expect(parsed.blocks.map(b => b.title)).toEqual(['摘要', '链路漏斗', '当日动作']);
    expect(parsed.blocks[1].lines[0]).toBe('- 资讯→情报确认率: 62.5% (5/8)');
    // 不得残留 markdown 标记 (前端无富文本渲染器)
    expect(body).toContain('**');
    expect(parsed.blocks.flatMap(b => b.lines).join('')).not.toContain('**');
  });

  it('后端真实 body_md 首行 `# 工作流日报 …` 归入 title, 不把 `#` 原样漏进正文', () => {
    const real = [
      '# 工作流日报 2027-01-01 (第 3 期)',
      '',
      '## 摘要',
      '本期链路稳定。',
    ].join('\n');
    const parsed = parseBrief(real);
    expect(parsed.title).toBe('工作流日报 2027-01-01 (第 3 期)');
    expect(parsed.preamble).toEqual([]);
    expect(parsed.blocks.map(b => b.title)).toEqual(['摘要']);
    expect(parsed.blocks[0].lines).toEqual(['本期链路稳定。']);
    // 重复 H1 只取首个, 其余不混入正文
    const dup = parseBrief('# 一\n# 二\n正文');
    expect(dup.title).toBe('一');
    expect(dup.preamble).toEqual(['正文']);
  });

  it('空正文不抛错, 返回空结构 (空态由组件兜底)', () => {
    expect(parseBrief('')).toEqual({ title: null, preamble: [], blocks: [] });
  });
});

describe('workStages — 真实 funnel 计数 → demo 四步状态', () => {
  const funnel = [
    { stage: 'kl:raw', count: 12 },
    { stage: 'kl:deduped', count: 9 },
    { stage: 'kl:refine', count: 0 },
    { stage: 'kl:link', count: 0 },
    { stage: 'kl:structure', count: 0 },
    { stage: 'kl:publish', count: 0 },
  ];

  it('第一个空档 = active, 之前 done, 之后 pending (锁「卡在哪」语义)', () => {
    const stages = workStages(funnel, 0);
    expect(stages.map(s => s.state)).toEqual(['done', 'active', 'pending', 'pending']);
    expect(stages[0].count).toBe(12);
    expect(stages[1].count).toBe(0); // refine+link 合并
  });

  it('funnel 缺失 (null) 一律 pending, 不假装已完成', () => {
    expect(workStages(null, null).map(s => s.state)).toEqual(['pending', 'pending', 'pending', 'pending']);
  });

  it('建议总数来自 advice 真实计数而非 funnel', () => {
    const stages = workStages(funnel, 3);
    expect(stages[3].count).toBe(3);
    expect(stages[3].state).toBe('pending'); // 前面还有空档 → 行动建议未开始
  });
});

describe('confidenceOf — demo 置信度的真实代理指标', () => {
  it('按信息确认率分档, note 带分子分母与主干 span', () => {
    const c = confidenceOf({
      funnel: { stages: [{ rate: 0.625, numerator: 5, denominator: 8 }] },
      trunk_span_24h: 14,
    });
    expect(c.label).toBe('中');
    expect(c.ratio).toBe(0.625);
    expect(c.note).toContain('62.5%');
    expect(c.note).toContain('(5/8)');
    expect(c.note).toContain('14');
  });

  it('无统计 → label「—」而不是编造比例 (fail loud)', () => {
    expect(confidenceOf(null)).toEqual({ label: '—', ratio: null, note: '简报尚未包含漏斗统计' });
  });
});

describe('runlogLines — 真实管道计数', () => {
  it('源有 dead 时第一行 ok=false (渲染为 ⚠), 队列有 error 同样告警', () => {
    const lines = runlogLines({
      total: 19, dead: 2,
      funnel: [{ stage: 'kl:raw', count: 7 }, { stage: 'kl:deduped', count: 5 }, { stage: 'kl:link', count: 0 }],
      queue: { pending: 1, running: 0, error: 3 },
    });
    expect(lines[0].text).toContain('19 sources registered');
    expect(lines[0].text).toContain('2 dead');
    expect(lines[0].ok).toBe(false);
    expect(lines.find(l => l.text.includes('knowledge graph linked'))?.ok).toBe(false);
    expect(lines.at(-1)?.ok).toBe(false);
  });

  it('null 管道 → 空数组 (不渲染假日志)', () => {
    expect(runlogLines(null)).toEqual([]);
  });
});

describe('adviceDoneRatio / readingMinutes', () => {
  it('完成率 = confirmed / (confirmed + draft), 键 = 后端真实的 status:type', () => {
    expect(adviceDoneRatio({ 'confirmed:detection': 3, 'draft:detection': 1 }))
      .toEqual({ done: 3, total: 4, pct: 75 });
    // 回归锁: 后端 counts 是 `"{status}:{type}"` 复合键, flat 键 `{draft:5}` 必须不生效
    expect(adviceDoneRatio({ draft: 5 })).toEqual({ done: 0, total: 0, pct: 0 });
    expect(adviceDoneRatio(null)).toEqual({ done: 0, total: 0, pct: 0 });
  });

  it('阅读时长按 300 字/分钟, 最少 1 分钟', () => {
    expect(readingMinutes('一'.repeat(600))).toBe(2);
    expect(readingMinutes('')).toBe(1);
  });
});
