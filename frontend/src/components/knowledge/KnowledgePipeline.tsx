/**
 * KnowledgePipeline — 知识流水线 (v0.9.0 R2 · C-2 / D6 合并页)
 *
 * 审计卡 4 选项 A: 把 4 个加工页 (导入 / 处理 / 编译 / 复利) 合并为一条带步骤条的
 * 「知识流水线」页 — 去掉原先每页重复的 KnowledgeLayout 头部 + 4 卡片导航,
 * 单一头部 + 步骤条承载全部步骤; 旧 /knowledge/{import,process,compile,compound}
 * 深链保留重定向到 ?step=<key> (routes/index.tsx LegacyKnowledgeRedirect)。
 *
 * 步骤真源: KNOWLEDGE_AREAS (KnowledgeTabs) — 配色 accent / 标题 / 描述与旧页一致。
 */
import { useSearchParams } from 'react-router-dom';
import type React from 'react';
import { PageHeader } from '../../primitives/PageHeader';
import { KNOWLEDGE_AREAS, type KnowledgeAreaKey } from './KnowledgeTabs';
import { KnowledgeImport } from './KnowledgeImport';
import { KnowledgeProcess } from './KnowledgeProcess';
import { KnowledgeCompile } from './KnowledgeCompile';
import { KnowledgeCompound } from './KnowledgeCompound';

const STEP_KEYS: KnowledgeAreaKey[] = ['import', 'process', 'compile', 'compound'];

/** 解析 ?step=, 非法值回退第一步 (导入) */
export function resolveStep(raw: string | null): KnowledgeAreaKey {
  return raw && (STEP_KEYS as string[]).includes(raw) ? (raw as KnowledgeAreaKey) : 'import';
}

const STEP_BODY: Record<KnowledgeAreaKey, () => React.ReactElement> = {
  import: () => <KnowledgeImport />,
  process: () => <KnowledgeProcess />,
  compile: () => <KnowledgeCompile />,
  compound: () => <KnowledgeCompound />,
};

export function KnowledgePipeline() {
  const [params, setParams] = useSearchParams();
  const step = resolveStep(params.get('step'));
  const area = KNOWLEDGE_AREAS.find(a => a.key === step) ?? KNOWLEDGE_AREAS[0];

  return (
    <div
      className="space-y-4"
      data-testid="knowledge-pipeline"
      data-step={step}
      style={{ '--area-accent': area.accentVar } as React.CSSProperties}
    >
      <PageHeader
        kicker="PIPELINE"
        title="知识流水线"
        description="导入 → 处理 → 编译 → 复利：一条主链完成知识从进来到产出。"
      />

      {/* 步骤条 — 4 步合并后的唯一导航 (旧 4 卡片头部已收编) */}
      <nav
        className="grid grid-cols-2 sm:grid-cols-4 gap-2"
        aria-label="知识流水线步骤"
        data-testid="knowledge-pipeline-steps"
      >
        {KNOWLEDGE_AREAS.map((a, i) => {
          const active = a.key === step;
          return (
            <button
              key={a.key}
              type="button"
              onClick={() => setParams({ step: a.key }, { replace: true })}
              data-step-key={a.key}
              data-active={active ? 'true' : 'false'}
              aria-current={active ? 'step' : undefined}
              className="focus-ring text-left rounded-[var(--radius-md)] px-3 py-2 transition-colors"
              style={{
                backgroundColor: active ? 'color-mix(in srgb, var(--area-accent) 10%, transparent)' : 'var(--bg-elevated)',
                border: `1px solid ${active ? 'color-mix(in srgb, var(--area-accent) 45%, transparent)' : 'var(--border-color)'}`,
              }}
            >
              <span className="flex items-center gap-2">
                <span
                  className="text-meta font-mono px-1.5 py-0.5 rounded"
                  style={{
                    color: 'var(--area-accent)',
                    border: '1px solid color-mix(in srgb, var(--area-accent) 40%, transparent)',
                  }}
                >
                  0{i + 1}
                </span>
                <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                  {a.title}
                </span>
              </span>
              <span className="block text-[11px] mt-1" style={{ color: 'var(--text-secondary)' }}>
                {a.description}
              </span>
            </button>
          );
        })}
      </nav>

      {/* 当前步骤正文 — 复用既有 4 个加工页组件, 内容不重写 */}
      <section data-testid={`knowledge-pipeline-body-${step}`}>
        {STEP_BODY[step]()}
      </section>
    </div>
  );
}
