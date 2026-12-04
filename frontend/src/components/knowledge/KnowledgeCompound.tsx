/**
 * KnowledgeCompound — 知识复利子页面
 *
 * 学习、掌握、产出:
 *  - 学习路径 (LearningPanel)
 *  - 掌握度雷达图 (MasteryGauge)
 *  - 创作日历 (ContentCalendar)
 *  - 草稿箱 (ContentDraftList)
 */
import React from 'react';
import { LearningPanel } from '../LearningPanel';
import { MasteryGauge } from '../MasteryGauge';
import { ContentCalendar } from '../ContentCalendar';
import { ContentDraftList } from '../ContentDraftList';
import { KnowledgeCompoundingDashboard } from './KnowledgeCompoundingDashboard'; // P3-5 挂载
import { KnowledgePlanningPanel } from './KnowledgePlanningPanel'; // P3-5 挂载
import { Icon } from '../../primitives/Icon';
import { KNOWLEDGE_AREAS } from './KnowledgeTabs';

export function KnowledgeCompound() {
  const area = KNOWLEDGE_AREAS.find(a => a.key === 'compound')!;

  return (
    <div
      className="space-y-4"
      style={
        {
          '--area-accent': area.accentVar,
        } as React.CSSProperties
      }
      data-area-page="compound"
    >
      {/* 顶部 hero — 复利理念 */}
      <section
        className="rounded-[var(--radius-md)] p-3.5"
        style={{
          backgroundColor: 'var(--bg-elevated)',
          border: '1px solid var(--border-color)',
          borderLeft: '3px solid var(--area-accent)',
        }}
      >
        <div className="flex items-start gap-3">
          <div
            className="w-9 h-9 rounded-md flex items-center justify-center shrink-0"
            style={{
              backgroundColor: 'color-mix(in srgb, var(--area-accent) 12%, transparent)',
              color: 'var(--area-accent)',
            }}
          >
            <Icon name="trending-up" size={18} />
          </div>
          <div className="flex-1 min-w-0">
            <h3 className="text-sm font-bold mb-0.5" style={{ color: 'var(--text-primary)' }}>
              知识复利 · 学习、掌握、产出
            </h3>
            <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              从「输入」到「产出」的价值闭环：学习路径驱动掌握度，积累到阈值后转化为创作草稿，最终沉淀为可复用的方法论。
            </p>
          </div>
        </div>
      </section>

      {/* 学习路径 + 掌握度 */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div
          className="rounded-[var(--radius-md)] p-3.5 lg:col-span-2"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
        >
          <h3
            className="text-sm font-semibold flex items-center gap-2 mb-2"
            style={{ color: 'var(--text-primary)' }}
          >
            <span
              className="w-5 h-5 rounded-sm flex items-center justify-center"
              style={{
                backgroundColor: 'color-mix(in srgb, var(--area-accent) 14%, transparent)',
                color: 'var(--area-accent)',
              }}
            >
              <Icon name="check-check" size={11} />
            </span>
            学习路径
          </h3>
          <LearningPanel />
        </div>

        <div
          className="rounded-[var(--radius-md)] p-3.5"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
        >
          <h3
            className="text-sm font-semibold flex items-center gap-2 mb-2"
            style={{ color: 'var(--text-primary)' }}
          >
            <span
              className="w-5 h-5 rounded-sm flex items-center justify-center"
              style={{
                backgroundColor: 'color-mix(in srgb, var(--area-accent) 14%, transparent)',
                color: 'var(--area-accent)',
              }}
            >
              <Icon name="star" size={11} />
            </span>
            掌握度
          </h3>
          <MasteryGauge />
        </div>
      </section>

      {/* 创作日历 */}
      <section>
        <div
          className="rounded-[var(--radius-md)] p-3.5"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
        >
          <h3
            className="text-sm font-semibold flex items-center gap-2 mb-2"
            style={{ color: 'var(--text-primary)' }}
          >
            <span
              className="w-5 h-5 rounded-sm flex items-center justify-center"
              style={{
                backgroundColor: 'color-mix(in srgb, var(--area-accent) 14%, transparent)',
                color: 'var(--area-accent)',
              }}
            >
              <Icon name="calendar-days" size={11} />
            </span>
            创作日历
          </h3>
          <ContentCalendar />
        </div>
      </section>

      {/* 草稿箱 */}
      <section>
        <div
          className="rounded-[var(--radius-md)] p-3.5"
          style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
        >
          <h3
            className="text-sm font-semibold flex items-center gap-2 mb-2"
            style={{ color: 'var(--text-primary)' }}
          >
            <span
              className="w-5 h-5 rounded-sm flex items-center justify-center"
              style={{
                backgroundColor: 'color-mix(in srgb, var(--area-accent) 14%, transparent)',
                color: 'var(--area-accent)',
              }}
            >
              <Icon name="file-text" size={11} />
            </span>
            草稿箱
          </h3>
          <ContentDraftList />
        </div>
      </section>

      {/* P3-5: 复利仪表盘 (KL 触发器健康度 + 阶段分布) + 规划动作 —
          此前两组件仅被测试引用, 文档承诺的复利入口从未挂载 */}
      <section
        className="rounded-[var(--radius-md)] p-3.5"
        style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
      >
        <KnowledgeCompoundingDashboard />
      </section>
      <section
        className="rounded-[var(--radius-md)] p-3.5"
        style={{ backgroundColor: 'var(--bg-elevated)', border: '1px solid var(--border-color)' }}
      >
        <KnowledgePlanningPanel />
      </section>
    </div>
  );
}
