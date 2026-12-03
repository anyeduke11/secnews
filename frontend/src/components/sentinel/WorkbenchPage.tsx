import { SentinelShell } from '../../shell/AppShell';
import { PersonalAgentWorkbench } from './PersonalAgentWorkbench';

/**
 * /work — card-based Personal Agent workstation.
 * This route is a self-contained interactive demo with local state.
 */
export function WorkbenchPage() {
  return (
    <SentinelShell layer="work">
      <PersonalAgentWorkbench />
    </SentinelShell>
  );
}

export default WorkbenchPage;
