/**
 * KnowledgePage — 4 大领域知识管理 (薄壳)
 *
 * V9-B5 (DEV-0473): `/knowledge` index 不再是「重定向到 import」, 改为渲染
 * V9 主页 KnowledgeHomePage (四视图 tab); 子路由 (import/process/compile/compound/…)
 * 仍走 KnowledgeLayout (旧骨架 + Outlet), 路由树不变。
 *
 * 4 大领域子路由:
 *  - /knowledge          → V9 主页 (知识图谱 / 知识体系 / LLM-Wiki / 知识卡片)
 *  - /knowledge/import   → 信息导入 (KnowledgeImport)
 *  - /knowledge/process  → 处理数据 (KnowledgeProcess)
 *  - /knowledge/compile  → 知识库编译 (KnowledgeCompile)
 *  - /knowledge/compound → 知识复利 (KnowledgeCompound)
 */
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { getKnowledgeHealth } from '../api/knowledge';
import { KnowledgeLayout } from './knowledge/KnowledgeLayout';
import { KnowledgeHomePage } from './knowledge/home/KnowledgeHomePage';
import type { KnowledgeAreaKey } from './knowledge/KnowledgeTabs';

interface KnowledgePageProps {
  onBack?: () => void; // 兼容旧 props, 实际由 KnowledgeLayout 内部 useGoBack 处理
}

/** index 判定: '/knowledge' 或 '/knowledge/' (忽略 query/hash) */
export function isKnowledgeIndex(pathname: string): boolean {
  return pathname === '/knowledge' || pathname === '/knowledge/';
}

export function KnowledgePage(_props: KnowledgePageProps) {
  const { pathname } = useLocation();
  // 抓取各领域条目数 (用于 tab 卡片右上角徽标)。失败时静默跳过, 不影响渲染。
  const [counts, setCounts] = useState<Partial<Record<KnowledgeAreaKey, number | null>>>({});

  useEffect(() => {
    let cancelled = false;
    getKnowledgeHealth()
      .then(data => {
        if (cancelled || !data) return;
        // 健康度接口给的是 total_items, process 标签显示
        const next: Partial<Record<KnowledgeAreaKey, number | null>> = {
          process: data.total_items ?? null,
        };
        setCounts(prev => ({ ...prev, ...next }));
      })
      .catch(() => { /* 静默失败 */ });
    return () => { cancelled = true; };
  }, []);

  if (isKnowledgeIndex(pathname)) return <KnowledgeHomePage />;
  return <KnowledgeLayout areaCounts={counts} />;
}
