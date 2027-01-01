import {
  ACTIONS, ADVICE_DRAFTS, ARTIFACTS, CASES, DEEP_READ, GRAPH_EDGES, GRAPH_NODES,
  INITIAL_FLOWS, KNOWLEDGE_ITEMS, REVIEW_CARDS, RUNS, SLA_ROWS, V1_KNOWLEDGE, WORKFLOW_BRIEF, WORKFLOW_FUNNEL,
  buildCaseAggregate,
} from '../mocks/domainFixtures'
import {
  ALERT_RULES, DIGEST, FEATURE_GATES, HISTORY_BATCHES, HOTSPOTS, INTEL_CANDIDATES, PROFILE, PROVIDERS,
  QUALITY_RULES, SCHEDULED_JOBS, SOURCES, TAGS,
} from '../mocks/intelFixtures'
import { DASHBOARD_EXTRAS, type DashboardExtras } from '../mocks/secondaryFixtures'
import type {
  Action, ActionResult, AdviceDraft, AlertRuleSample, Artifact, Case, CaseAggregate, DeepReadSample,
  DigestSample, FeatureGateSample, FlowAdvanceResult, FlowState, HistoryBatchSample, HotspotItem,
  HotspotListEnvelope, HotspotQuery, IntelCandidateSample, KnowledgeEntry, KnowledgeItem, ListEnvelope,
  ProfileSample, ProviderSample, QualityRuleSample, ReviewCardSample, Run, ScheduledJobSample, SlaRow,
  SourceStatusSample, TagSample, WorkbenchDataSource, WorkflowBrief, WorkflowFunnel,
} from './contracts'

const clone = <T>(value: T): T => structuredClone(value)
const DEMO_WRITE_TIME = '2026-12-31T08:28:00Z'

function makeDefaultFlow(adviceId: string): FlowState {
  return {
    version: 'demo-flow-1',
    advice_id: adviceId,
    case_id: null,
    run_id: null,
    steps: [
      { n: 1, key: 'adopt', label: '采纳建议', status: 'ready', detail: '等待人工采纳' },
      { n: 2, key: 'case', label: '立项', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 3, key: 'judgment', label: '生成并发布判断', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 4, key: 'action', label: '审批行动', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 5, key: 'run', label: '执行 Run', status: 'pending', detail: '需连接真实执行器' },
      { n: 6, key: 'plan', label: '生成计划', status: 'pending', detail: '前置步骤完成后开放' },
    ],
  }
}

/**
 * 仅驻内存的演示适配器。写操作不持久化、不触发执行器、不生成虚构执行回执。
 * 未来接入后端时以同签名的 HTTPDataSource 替换本类即可。
 */
export class MockWorkbenchDataSource implements WorkbenchDataSource {
  readonly mode = 'mock' as const
  readonly connected = false

  private cases: Case[] = []
  private actions: Action[] = []
  private runs: Run[] = []
  private artifacts: Artifact[] = []
  private advice: AdviceDraft[] = []
  private flows: Record<string, FlowState> = {}
  private candidates: IntelCandidateSample[] = []
  private reviews: ReviewCardSample[] = []
  private tags: TagSample[] = []

  constructor() {
    this.reset()
  }

  /** 清空所有会话内变更，恢复初始静态夹具。 */
  reset(): void {
    this.cases = clone(CASES)
    this.actions = clone(ACTIONS)
    this.runs = clone(RUNS)
    this.artifacts = clone(ARTIFACTS)
    this.advice = clone(ADVICE_DRAFTS)
    this.flows = clone(INITIAL_FLOWS)
    this.candidates = clone(INTEL_CANDIDATES)
    this.reviews = clone(REVIEW_CARDS)
    this.tags = clone(TAGS)
  }

  async listHotspots(query: HotspotQuery = {}): Promise<HotspotListEnvelope> {
    const keyword = query.keyword?.trim().toLowerCase() ?? ''
    const filtered = HOTSPOTS.filter((item) => {
      if (keyword && !`${item.title} ${item.summary ?? ''} ${item.source}`.toLowerCase().includes(keyword)) return false
      if (query.channel && query.channel !== 'all' && item.category !== query.channel) return false
      if (query.intelDomain && query.intelDomain !== 'all' && item.intel_domain !== query.intelDomain) return false
      if (query.securityOnly && item.intel_domain === 'other') return false
      return true
    }).sort((a, b) => (b.score ?? 0) - (a.score ?? 0))
    const offset = Math.max(0, Number.parseInt(query.cursor ?? '0', 10) || 0)
    const limit = query.limit ?? 12
    const items = filtered.slice(offset, offset + limit)
    return {
      version: 'demo-hotspots-1',
      items: clone(items as HotspotItem[]),
      total: filtered.length,
      next_cursor: offset + limit < filtered.length ? String(offset + limit) : null,
      fetched_at: '2026-12-31T08:20:00Z',
    }
  }

  async getDigest(): Promise<DigestSample> {
    return clone(DIGEST)
  }

  async listCases(query: { status?: string; priority?: string; keyword?: string } = {}): Promise<ListEnvelope<Case>> {
    const keyword = query.keyword?.trim().toLowerCase() ?? ''
    const items = this.cases.filter((item) => {
      if (query.status && query.status !== 'all' && item.status !== query.status) return false
      if (query.priority && query.priority !== 'all' && item.priority !== query.priority) return false
      if (keyword && !`${item.title} ${item.question} ${(item.tags ?? []).join(' ')}`.toLowerCase().includes(keyword)) return false
      return true
    })
    return { version: 'demo-cases-1', items: clone(items), total: items.length }
  }

  async getCaseAggregate(caseId: string): Promise<CaseAggregate | null> {
    return clone(buildCaseAggregate(caseId, this.cases, this.actions, this.runs, this.artifacts))
  }

  async transitionCase(caseId: string, action: string): Promise<Case | null> {
    const target = this.cases.find((item) => item.id === caseId)
    if (!target || !(target.allowed_actions ?? []).includes(action)) return null
    if (action === 'close') {
      target.status = 'closed'
      target.closed_at = DEMO_WRITE_TIME
      target.allowed_actions = ['reopen']
      target.reason = '在演示会话中关闭（未写入后端）'
    } else if (action === 'reopen') {
      target.status = 'open'
      target.closed_at = null
      target.allowed_actions = ['update', 'close', 'link']
      target.reason = null
    }
    target.updated_at = DEMO_WRITE_TIME
    target.revision = (target.revision ?? 1) + 1
    return clone(target)
  }

  async listActions(): Promise<ListEnvelope<Action>> {
    return { version: 'demo-actions-1', items: clone(this.actions), total: this.actions.length }
  }

  async transitionAction(actionId: string, action: string): Promise<Action | null> {
    const target = this.actions.find((item) => item.id === actionId)
    if (!target || !(target.allowed_actions ?? []).includes(action)) return null
    if (action === 'approve') {
      target.status = 'approved'
      target.approved_by = '演示审批人（会话内）'
      target.approved_at = DEMO_WRITE_TIME
      target.allowed_actions = ['start', 'cancel']
    } else if (action === 'cancel') {
      target.status = 'cancelled'
      target.allowed_actions = []
    } else if (action === 'start') {
      target.status = 'running'
      target.allowed_actions = ['cancel']
    }
    target.updated_at = DEMO_WRITE_TIME
    target.revision = (target.revision ?? 1) + 1
    return clone(target)
  }

  async listRuns(): Promise<ListEnvelope<Run>> {
    return { version: 'demo-runs-1', items: clone(this.runs), total: this.runs.length }
  }

  async transitionRun(runId: string, action: 'claim' | 'start' | 'cancel'): Promise<ActionResult & { run?: Run }> {
    const target = this.runs.find((item) => item.id === runId)
    if (!target || !(target.allowed_actions ?? []).includes(action)) {
      return { ok: false, code: 'ACTION_NOT_ALLOWED', message: `当前 Run 的 allowed_actions 不包含 ${action}` }
    }
    if (action === 'start') {
      return { ok: false, code: 'EXECUTOR_UNCONNECTED', message: '演示环境未连接执行器，未启动真实子进程。请先认领或取消队列样本。' }
    }
    if (action === 'claim') {
      target.status = 'claimed'
      target.allowed_actions = ['start', 'cancel']
    } else {
      target.status = 'cancelled'
      target.finished_at = DEMO_WRITE_TIME
      target.allowed_actions = []
    }
    target.updated_at = DEMO_WRITE_TIME
    return { ok: true, message: '已在演示会话更新 Run 状态（未调用后端）', run: clone(target) }
  }

  async listArtifacts(): Promise<ListEnvelope<Artifact>> {
    return { version: 'demo-artifacts-1', items: clone(this.artifacts), total: this.artifacts.length }
  }

  async transitionArtifact(artifactId: string, action: 'verify' | 'accept' | 'reject'): Promise<Artifact | null> {
    const target = this.artifacts.find((item) => item.id === artifactId)
    if (!target || !(target.allowed_actions ?? []).includes(action)) return null
    target.status = action === 'verify' ? 'verified' : action === 'accept' ? 'accepted' : 'rejected'
    target.allowed_actions = action === 'verify' ? ['accept', 'reject'] : []
    target.updated_at = DEMO_WRITE_TIME
    if (action === 'accept') target.accepted_by = '演示复核人（未重算哈希）'
    if (action === 'verify') target.verified_by = '演示核验标记（未重算哈希）'
    return clone(target)
  }

  async listAdvice(): Promise<{ version: string; items: AdviceDraft[]; counts: Record<string, number> }> {
    const counts: Record<string, number> = {}
    this.advice.forEach((item) => {
      const key = `${item.status}:${item.advice_type}`
      counts[key] = (counts[key] ?? 0) + 1
    })
    return { version: 'demo-advice-1', items: clone(this.advice), counts }
  }

  async advanceAdviceFlow(adviceId: string): Promise<FlowAdvanceResult | null> {
    const exists = this.advice.some((item) => item.id === adviceId)
    if (!exists) return null
    const flow = clone(this.flows[adviceId] ?? makeDefaultFlow(adviceId))
    const current = flow.steps.find((step) => step.status === 'ready' || step.status === 'failed')
    if (!current) {
      this.flows[adviceId] = flow
      return { flow, advanced: false, message: '当前流程没有可推进的就绪步骤' }
    }
    if (current.key === 'run') {
      current.detail = '演示环境未连接执行器，拒绝伪造 Run 回执'
      flow.steps.forEach((s) => { if (s.key === 'plan' && s.status === 'pending') s.status = 'pending' })
      this.flows[adviceId] = flow
      return { flow, advanced: false, message: '真实 Run 需要执行器与 Token 闸门；演示保持在执行闸前' }
    }
    current.status = 'done'
    current.detail = '会话内演示确认（未写入后端）'
    const next = flow.steps.find((step) => step.n === current.n + 1)
    if (next && next.status === 'pending') next.status = 'ready'
    if (current.key === 'adopt') {
      const item = this.advice.find((a) => a.id === adviceId)
      if (item) item.status = 'confirmed'
    }
    flow.version = `demo-flow-${Date.now()}`
    this.flows[adviceId] = flow
    return { flow, advanced: true, message: `已在会话内推进「${current.label}」（未写入后端）` }
  }

  async getAdviceFlow(adviceId: string): Promise<FlowState | null> {
    if (!this.advice.some((item) => item.id === adviceId)) return null
    return clone(this.flows[adviceId] ?? makeDefaultFlow(adviceId))
  }

  async setAdviceStatus(adviceId: string, status: AdviceDraft['status']): Promise<AdviceDraft | null> {
    const target = this.advice.find((item) => item.id === adviceId)
    if (!target) return null
    target.status = status
    target.updated_at = DEMO_WRITE_TIME
    target.allowed_actions = status === 'draft' ? ['confirm', 'dismiss', 'adopt'] : status === 'confirmed' ? ['adopt', 'dismiss'] : []
    return clone(target)
  }

  async listKnowledgeItems(): Promise<ListEnvelope<KnowledgeItem>> {
    return { version: 'demo-knowledge-items-1', items: clone(KNOWLEDGE_ITEMS), total: KNOWLEDGE_ITEMS.length }
  }

  async listV1Knowledge(): Promise<ListEnvelope<KnowledgeEntry>> {
    return { version: 'demo-v1-knowledge-1', items: clone(V1_KNOWLEDGE), total: V1_KNOWLEDGE.length }
  }

  async listSources(): Promise<SourceStatusSample[]> {
    return clone(SOURCES)
  }

  async listGates(): Promise<FeatureGateSample[]> {
    return clone(FEATURE_GATES)
  }

  async listProviders(): Promise<ProviderSample[]> {
    return clone(PROVIDERS)
  }

  async listJobs(): Promise<ScheduledJobSample[]> {
    return clone(SCHEDULED_JOBS)
  }

  async listQualityRules(): Promise<QualityRuleSample[]> {
    return clone(QUALITY_RULES)
  }

  async listReviewCards(): Promise<ReviewCardSample[]> {
    return clone(this.reviews)
  }

  async gradeReview(cardId: string, grade: number): Promise<ReviewCardSample | null> {
    if (!Number.isInteger(grade) || grade < 0 || grade > 5) return null
    const target = this.reviews.find((item) => item.id === cardId)
    if (!target) return null
    target.reps += 1
    target.interval_days = grade >= 4 ? Math.max(2, Math.round(target.interval_days * target.ease)) : grade === 3 ? Math.max(1, Math.round(target.interval_days * 1.2)) : 1
    target.ease = Math.max(1.3, Number((target.ease + (grade - 3) * 0.08).toFixed(2)))
    target.due_at = grade >= 3 ? '2027-01-03T08:00:00Z' : '2026-12-31T20:00:00Z'
    this.reviews = [...this.reviews.filter((item) => item.id !== cardId), target]
    return clone(target)
  }

  async listTags(): Promise<TagSample[]> {
    return clone(this.tags)
  }

  async listIntelCandidates(): Promise<IntelCandidateSample[]> {
    return clone(this.candidates)
  }

  /** 与 DEV-0613 一致：仅 gate_status === 'allowed' 允许确认。 */
  async confirmIntelCandidate(id: string): Promise<ActionResult & { item?: IntelCandidateSample }> {
    const target = this.candidates.find((item) => item.id === id)
    if (!target) return { ok: false, code: 'NOT_FOUND', message: '候选不存在' }
    if (target.gate_status !== 'allowed') {
      return { ok: false, code: 'INTEL_GATE_NOT_ALLOWED', message: `gate_status=${target.gate_status} 不在自动/人工确认白名单内` }
    }
    target.confirmed = true
    return { ok: true, message: '已在演示会话标记确认（未写入后端）', item: clone(target) }
  }

  async rejectIntelCandidate(id: string, reason: string): Promise<ActionResult & { item?: IntelCandidateSample }> {
    const target = this.candidates.find((item) => item.id === id)
    if (!target) return { ok: false, code: 'NOT_FOUND', message: '候选不存在' }
    if (!reason.trim()) return { ok: false, code: 'REASON_REQUIRED', message: '驳回原因不能为空' }
    target.confirmed = false
    target.rejected_reason = reason.trim()
    return { ok: true, message: '已记录演示驳回原因（审计留痕样式）', item: clone(target) }
  }

  async getDeepRead(entityType: string, entityId: string): Promise<DeepReadSample> {
    const sample = clone(DEEP_READ)
    sample.entity_type = entityType
    sample.entity_id = entityId
    const hotspot = HOTSPOTS.find((h) => h.id === entityId)
    if (hotspot) {
      sample.title = hotspot.title
      sample.summary = hotspot.summary ?? sample.summary
    }
    const knowledge = V1_KNOWLEDGE.find((k) => k.id === entityId)
    if (knowledge) {
      sample.title = knowledge.title
      sample.summary = `知识条目 ${knowledge.kind} · 修订版本 r${knowledge.revision ?? 1} · ${knowledge.status === 'published' ? '已发布' : '草稿'}`
      sample.sections[0].body = knowledge.body
    }
    return sample
  }

  async listHistory(): Promise<HistoryBatchSample[]> {
    return clone(HISTORY_BATCHES)
  }

  async listAlerts(): Promise<AlertRuleSample[]> {
    return clone(ALERT_RULES)
  }

  async getProfile(): Promise<ProfileSample> {
    return clone(PROFILE)
  }

  async getSlaRows(): Promise<SlaRow[]> {
    return clone(SLA_ROWS)
  }

  async getWorkflowBrief(): Promise<WorkflowBrief> {
    return clone(WORKFLOW_BRIEF)
  }

  async getWorkflowFunnel(): Promise<WorkflowFunnel> {
    return clone(WORKFLOW_FUNNEL)
  }

  async getDashboardExtras(): Promise<DashboardExtras> {
    return clone(DASHBOARD_EXTRAS)
  }

  async getGraphSnapshot(): Promise<ReturnType<typeof MockWorkbenchDataSource.graphSnapshot>> {
    return clone(MockWorkbenchDataSource.graphSnapshot())
  }

  static graphSnapshot() {
    return { nodes: clone(GRAPH_NODES), edges: clone(GRAPH_EDGES) }
  }
}
