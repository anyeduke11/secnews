/**
 * ActionOverviewView — /action/overview 执行总览 (B4 拆分, v0.8.11 spec §4)
 *
 * 两块总览: 工作流总览 (漏斗/积压/SLA/日报) + 执行与验收总览 (SK-03/04)。
 * 面板自取数、自渲染折叠态, 本视图只做组合, 零新增 API。
 */
import { ExecOverviewPanel } from '../../v1/panels/ExecOverviewPanel';
import { WorkflowOverviewPanel } from '../workflow/WorkflowOverviewPanel';
import '../sentinel.css';
import '../sentinel-action.css';

export function ActionOverviewView() {
  return (
    <section className="ac-scr" aria-label="执行总览：工作流与验收">
      <h1 className="text-xl font-bold mb-4" style={{ color: 'var(--text-primary)' }}>执行总览</h1>
      {/* v0.8.10 P5 能力区块: 工作流总览 (可折叠: 漏斗/积压/SLA/日报) */}
      <WorkflowOverviewPanel />

      {/* v0.8.5 能力区块: 执行与验收总览 (SK-03/04, 待批准/运行中/待验收; → /cases/:id?section=actions) */}
      <ExecOverviewPanel />

      <p className="endnote">
        <span>执行总览 · ACTION / 02</span>
        <span>队列见 /action</span>
        <span>指挥台见 /action/console</span>
      </p>
    </section>
  );
}

export default ActionOverviewView;
