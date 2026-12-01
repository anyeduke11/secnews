/**
 * SentinelActionPage — 行动域布局壳 (B4 / v0.8.11 NAV3 拆分)
 *
 * 原 11 区块单页按 spec §4 拆为 3 子路由 (复用 KnowledgeLayout Outlet 先例):
 *  - /action          → ActionQueueView     队列 (审批/案件/建议/判读)
 *  - /action/overview → ActionOverviewView  执行与工作流总览
 *  - /action/console  → ActionConsoleView   指挥台 (四段执行/副驾/复习栈)
 * 本文件只保留三件事: NAV3 壳 (layer=work, 'action' 兼容别名由 normalizeLayer 归一)、
 * 心跳条「今日收录」取数、<Outlet />。旧 /action 直达仍有效 (index 路由)。
 */
import { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { getSecNewsStats } from '../../api/secnews';
import { SentinelShell } from '../../shell/AppShell';
import './sentinel.css';
import './sentinel-action.css';

export function SentinelActionPage() {
  const [newToday, setNewToday] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    getSecNewsStats<{ new_today?: number }>()
      .then(st => {
        if (alive && st && typeof st.new_today === 'number') setNewToday(st.new_today);
      })
      .catch(() => { /* 心跳条该格回退 '…」 */ });
    return () => { alive = false; };
  }, []);

  return (
    <SentinelShell layer="work" ingested={newToday}>
      <Outlet />
    </SentinelShell>
  );
}

export default SentinelActionPage;
