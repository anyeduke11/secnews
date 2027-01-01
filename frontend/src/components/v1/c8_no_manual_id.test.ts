/**
 * C-8 (v0.9.0 R2) 守卫: 行动/建议/知识采用流不得要求手填 ID。
 *
 * 验收 (审计 C-8 / W-3): 手填 ID 输入框 = 0 — 目标对象一律从上下文带入或下拉选择。
 */
import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const ROOT = resolve(__dirname, '../../..');

const files = [
  'src/components/sentinel/advice/AdviceQueuePanel.tsx',
  'src/components/v1/V1PrototypeKnowledgeCard.tsx',
  'src/components/v1/V1PrototypeKnowledgeView.tsx',
];

describe('C-8: 手填 ID 输入框 = 0', () => {
  for (const f of files) {
    it(`${f} 不含手填 ID 的输入/弹窗`, () => {
      const src = readFileSync(resolve(ROOT, f), 'utf-8');
      // 自由文本 ID 输入 (placeholder 含 ID) 与浏览器 prompt 手填均禁止
      expect(src).not.toMatch(/placeholder=["'][^"']*\bID\b/);
      expect(src).not.toMatch(/prompt\(\s*['"][^'"]*案件 ID/);
    });
  }

  it('建议生成入口以「已确认情报」下拉 + ?intel_ref= 上下文带入', () => {
    const src = readFileSync(resolve(ROOT, files[0]), 'utf-8');
    expect(src).toContain('advice-intel-select');
    // 运行期 query 变化也要生效 (同页导航/前进后退), 统一走 useUrlSearchParam 读取
    expect(src).toContain("useUrlSearchParam('intel_ref')");
    expect(src).toContain('listIntelItems');
  });

  it('知识采用/记结果以案件下拉选择', () => {
    const src = readFileSync(resolve(ROOT, files[1]), 'utf-8');
    expect(src).toContain('adopt-case-select');
    expect(src).toContain('record-outcome-case');
  });
});
