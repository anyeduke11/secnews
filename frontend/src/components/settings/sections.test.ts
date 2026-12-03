/**
 * sections — 设置导航信息架构契约 (V9-B6 / DEV-0474)
 * 断言意图: 导航项是产品 IA 契约 —
 *  - demo 8 项必须一项不缺 (个人画像/知识管理/情报源管理/AI 分析引擎/
 *    轮询策略/通知与输出/定时任务/数据与隐私), 顺序与 demo 一致;
 *  - 总览体检首屏保留在首位 (既有功能, 登记偏离);
 *  - 旧 ?cat= 深链必须仍可解析 (general/collection/network/models/ops),
 *    否则外部旧链接与 /quality/rejection → ?cat=ops 会落到空页。
 */
import { describe, it, expect } from 'vitest';
import { LEGACY_CAT_MAP, resolveSection, SECTIONS } from './sections';

describe('settings sections — V9 八项 IA', () => {
  it('demo 8 项一项不缺且顺序一致 (总览置首)', () => {
    expect(SECTIONS.map(s => s.key)).toEqual([
      'overview',
      'profile', 'knowledge', 'sources', 'ai', 'polling', 'notify', 'tasks', 'data',
    ]);
    const labels = SECTIONS.filter(s => s.key !== 'overview').map(s => s.label);
    expect(labels).toEqual([
      '个人画像', '知识管理', '情报源管理', 'AI 分析引擎',
      '轮询策略', '通知与输出', '定时任务', '数据与隐私',
    ]);
  });

  it('每项都有图标与描述 (导航不出现空行)', () => {
    for (const s of SECTIONS) {
      expect(s.icon).toBeTruthy();
      expect((s.desc ?? '').length).toBeGreaterThan(0);
    }
  });

  it('旧 cat 深链全部可解析, 未知回落 overview', () => {
    expect(resolveSection('general')).toBe('profile');
    expect(resolveSection('collection')).toBe('sources');
    expect(resolveSection('network')).toBe('sources');
    expect(resolveSection('models')).toBe('ai');
    // /quality/rejection → /settings?cat=ops 指向拒收日志, 拒收日志在通知与输出
    expect(resolveSection('ops')).toBe('notify');
    expect(resolveSection('nope')).toBe('overview');
    expect(resolveSection(null)).toBe('overview');
    // 新 key 直通
    expect(resolveSection('data')).toBe('data');
    // 兼容表不得指向不存在的新项
    const keys = new Set(SECTIONS.map(s => s.key));
    for (const target of Object.values(LEGACY_CAT_MAP)) expect(keys.has(target)).toBe(true);
  });
});
