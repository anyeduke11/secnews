/**
 * KnowledgePipeline — C-2 (v0.9.0 R2 / D6) 合并页守卫
 *
 * 意图: 4 个加工页合并为一条带步骤条的知识流水线 —
 *  - 步骤由 ?step= 决定, 非法值回退「导入」;
 *  - 步骤条 4 项可切换 (导入/处理/编译/复利), 当前步 aria-current="step";
 *  - 正文复用既有 4 个组件 (此处 mock, 只验证编排, 不测子页数据)。
 */
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';

vi.mock('./KnowledgeImport', () => ({ KnowledgeImport: () => <div data-testid="body-import" /> }));
vi.mock('./KnowledgeProcess', () => ({ KnowledgeProcess: () => <div data-testid="body-process" /> }));
vi.mock('./KnowledgeCompile', () => ({ KnowledgeCompile: () => <div data-testid="body-compile" /> }));
vi.mock('./KnowledgeCompound', () => ({ KnowledgeCompound: () => <div data-testid="body-compound" /> }));

import { KnowledgePipeline, resolveStep } from './KnowledgePipeline';

function renderAt(url: string) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/knowledge/pipeline" element={<KnowledgePipeline />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('KnowledgePipeline — 4 加工页合并为步骤条', () => {
  it('resolveStep: 合法值透传, 非法/空回退 import', () => {
    expect(resolveStep('compile')).toBe('compile');
    expect(resolveStep('nope')).toBe('import');
    expect(resolveStep(null)).toBe('import');
  });

  it('?step=process 渲染处理步 + 4 项步骤条 + 当前步 aria-current', () => {
    renderAt('/knowledge/pipeline?step=process');
    expect(screen.getByTestId('knowledge-pipeline')).toHaveAttribute('data-step', 'process');
    expect(screen.getByTestId('body-process')).toBeInTheDocument();
    const steps = screen.getByTestId('knowledge-pipeline-steps');
    expect(steps.querySelectorAll('button')).toHaveLength(4);
    expect(steps.querySelector('[data-step-key="process"]')).toHaveAttribute('aria-current', 'step');
    expect(steps.querySelector('[data-step-key="import"]')).not.toHaveAttribute('aria-current');
  });

  it('点击步骤条切换正文 (不经路由重定向)', () => {
    renderAt('/knowledge/pipeline?step=import');
    expect(screen.getByTestId('body-import')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('knowledge-pipeline-steps').querySelector('[data-step-key="compound"]') as HTMLElement);
    expect(screen.getByTestId('body-compound')).toBeInTheDocument();
    expect(screen.queryByTestId('body-import')).toBeNull();
  });

  it('无 ?step 默认第一步 (导入)', () => {
    renderAt('/knowledge/pipeline');
    expect(screen.getByTestId('body-import')).toBeInTheDocument();
  });
});
