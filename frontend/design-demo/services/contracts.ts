import type { HotspotItem, KnowledgeItem } from '../../src/types'
import type { Case, Judgment } from '../../src/domain/v1_0'
import type { Action, Artifact, Knowledge, Run } from '../../src/api/v1'
import type { AdviceDraft, FlowState, FlowStep } from '../../src/api/advice'
import type { CaseAggregate } from '../../src/api/v1'
import type { SlaRow, WorkflowBrief, WorkflowFunnel } from '../../src/api/workflow'

import type { DashboardExtras } from '../mocks/secondaryFixtures'
export type { DashboardExtras } from '../mocks/secondaryFixtures'

export type {
  HotspotItem, KnowledgeItem, Case, Judgment, Action, Run, Artifact, Knowledge,
  AdviceDraft, FlowState, FlowStep, CaseAggregate, SlaRow, WorkflowBrief, WorkflowFunnel,
}

export type DemoScenario = 'normal' | 'loading' | 'empty' | 'error' | 'degraded'

export const SCENARIO_OPTIONS: Array<{ value: DemoScenario; label: string; description: string }> = [
  { value: 'normal', label: '正常样本', description: '完整示例数据与常规交互' },
  { value: 'loading', label: '加载骨架', description: '布局稳定的内容占位态' },
  { value: 'empty', label: '空态', description: '筛选无结果与零数据状态' },
  { value: 'error', label: '接口异常', description: '非 2xx 错误与重试反馈' },
  { value: 'degraded', label: '降级运行', description: 'LLM 不可用时的显式降级说明' },
]

export type KnowledgeEntry = Knowledge & { reuse_count?: number; last_reused_at?: string | null }

export interface GraphNodeRecord {
  id: string
  label: string
  type: string
  entity_type?: string
  size?: number
  updated_at?: string
  x?: number
  y?: number
}

export interface GraphEdgeRecord {
  source: string
  target: string
  label?: string
  weight?: number
}

export interface ListEnvelope<T> {
  version: string
  items: T[]
  total: number
}

export interface HotspotQuery {
  keyword?: string
  channel?: string
  intelDomain?: string
  timeRange?: string
  securityOnly?: boolean
  limit?: number
  cursor?: string
}

export interface HotspotListEnvelope extends ListEnvelope<HotspotItem> {
  next_cursor: string | null
  fetched_at: string
}

export interface DigestSample {
  id: string
  period: string
  summary: string
  summary_md: string
  summary_mode: 'llm' | 'llm_failed' | 'llm_unavailable' | 'no_input' | null
  item_ids: string[]
  created_at: string
  count: number
}

export interface SourceStatusSample {
  id: string
  name: string
  kind: 'rss' | 'api' | 'html' | 'manual'
  url: string
  enabled: boolean
  status: 'online' | 'degraded' | 'offline' | 'paused'
  last_success_at: string
  success_rate: number
  avg_latency_ms: number
  items_24h: number
  consecutive_failures: number
  note: string
}

export interface FeatureGateSample {
  key: string
  label: string
  description: string
  enabled: boolean
  scope: 'router+job' | 'job' | 'router'
  affects: string
  compat?: boolean
}

export interface ProviderSample {
  id: string
  name: string
  tier: 'deep' | 'light' | 'fallback'
  enabled: boolean
  status: 'healthy' | 'degraded' | 'not_evaluated'
  success_rate: number | null
  p95_ms: number | null
  scenarios: string[]
  circuit_state: 'closed' | 'half_open' | 'open'
  env_ref: string
}

export interface ScheduledJobSample {
  id: string
  name: string
  schedule: string
  enabled: boolean
  gate?: string
  last_run_at: string
  last_status: 'succeeded' | 'failed' | 'running'
  duration_ms: number
  next_run_at: string
  runs_24h: number
}

export interface QualityRuleSample {
  id: string
  name: string
  stage: 'L0' | 'L1' | 'L2'
  enabled: boolean
  hits_24h: number
  mode: 'block' | 'review' | 'tag'
}

export interface ReviewCardSample {
  id: string
  knowledge_id: string
  front: string
  back: string
  hint: string
  tags: string[]
  due_at: string
  interval_days: number
  ease: number
  reps: number
}

export interface TagSample {
  id: string
  label: string
  type: string
  count: number
  created_at: string
}

export type IntelGateStatus = 'allowed' | 'pending' | 'error' | 'rejected'

export interface IntelCandidateSample {
  id: string
  hotspot_id: string
  title: string
  source: string
  gate_status: IntelGateStatus
  confidence: number
  reason: string
  created_at: string
  confirmed?: boolean
  rejected_reason?: string
}

export interface DeepReadSample {
  entity_type: string
  entity_id: string
  title: string
  summary: string
  evidence_level: 'fulltext' | 'partial' | 'summary_only'
  sections: Array<{ key: string; title: string; tone: 'fact' | 'analysis' | 'action' | 'warning'; body: string; citations: string[] }>
  meta: {
    provider: string | null
    model: string | null
    latency_ms: number
    tokens: number
    cost: number
    cached: boolean
    generated_at: string
  }
}

export interface HistoryBatchSample {
  batch_no: number
  started_at: string
  finished_at: string
  item_count: number
  new_count: number
  status: 'succeeded' | 'failed' | 'partial'
  archived: boolean
}

export interface AlertRuleSample {
  id: string
  name: string
  metric: string
  threshold: string
  channel: string
  enabled: boolean
  last_triggered_at: string | null
  unread: number
}

export interface ProfileSample {
  role: string
  team: string
  focus_domains: string[]
  practice_domains: string[]
  org_name: string
  industry: string
  compliance_scope: string[]
  license_status: 'trial' | 'active' | 'expired'
  license_days_left: number
}

export interface ActionResult {
  ok: boolean
  code?: string
  message: string
}

export interface FlowAdvanceResult {
  flow: FlowState
  advanced: boolean
  message: string
}

/** 页面唯一数据依赖接口：演示期由 MockWorkbenchDataSource 实现，未来以 HTTP 适配器替换。 */
export interface WorkbenchDataSource {
  readonly mode: 'mock'
  readonly connected: false
  listHotspots(query?: HotspotQuery): Promise<HotspotListEnvelope>
  getDigest(): Promise<DigestSample>
  listCases(query?: { status?: string; priority?: string; keyword?: string }): Promise<ListEnvelope<Case>>
  getCaseAggregate(caseId: string): Promise<CaseAggregate | null>
  transitionCase(caseId: string, action: string): Promise<Case | null>
  listActions(): Promise<ListEnvelope<Action>>
  transitionAction(actionId: string, action: string): Promise<Action | null>
  listRuns(): Promise<ListEnvelope<Run>>
  transitionRun(runId: string, action: 'claim' | 'start' | 'cancel'): Promise<ActionResult & { run?: Run }>
  listArtifacts(): Promise<ListEnvelope<Artifact>>
  transitionArtifact(artifactId: string, action: 'verify' | 'accept' | 'reject'): Promise<Artifact | null>
  listAdvice(): Promise<{ version: string; items: AdviceDraft[]; counts: Record<string, number> }>
  advanceAdviceFlow(adviceId: string): Promise<FlowAdvanceResult | null>
  setAdviceStatus(adviceId: string, status: AdviceDraft['status']): Promise<AdviceDraft | null>
  listKnowledgeItems(): Promise<ListEnvelope<KnowledgeItem>>
  listV1Knowledge(): Promise<ListEnvelope<KnowledgeEntry>>
  listSources(): Promise<SourceStatusSample[]>
  listGates(): Promise<FeatureGateSample[]>
  listProviders(): Promise<ProviderSample[]>
  listJobs(): Promise<ScheduledJobSample[]>
  listQualityRules(): Promise<QualityRuleSample[]>
  listReviewCards(): Promise<ReviewCardSample[]>
  gradeReview(cardId: string, grade: number): Promise<ReviewCardSample | null>
  listTags(): Promise<TagSample[]>
  listIntelCandidates(): Promise<IntelCandidateSample[]>
  confirmIntelCandidate(id: string): Promise<ActionResult & { item?: IntelCandidateSample }>
  rejectIntelCandidate(id: string, reason: string): Promise<ActionResult & { item?: IntelCandidateSample }>
  getDeepRead(entityType: string, entityId: string): Promise<DeepReadSample>
  listHistory(): Promise<HistoryBatchSample[]>
  listAlerts(): Promise<AlertRuleSample[]>
  getProfile(): Promise<ProfileSample>
  getSlaRows(): Promise<SlaRow[]>
  getWorkflowBrief(): Promise<WorkflowBrief>
  getWorkflowFunnel(): Promise<WorkflowFunnel>
  reset?(): void
  getAdviceFlow(adviceId: string): Promise<FlowState | null>
  getDashboardExtras(): Promise<DashboardExtras>
  getGraphSnapshot(): Promise<{ nodes: GraphNodeRecord[]; edges: GraphEdgeRecord[] }>
}
