/**
 * v1.0 Case 端到端 API 客户端 (T08) + Judgment 客户端 (T11).
 *
 * 与后端 backend/api/case_api.py + judgment_api.py 对齐.
 * 路径前缀 /api/v1/cases + /api/v1/judgments.
 * 复用 lib/api 统一封装 (apiFetch / getJSON / postJSON), 错误透传后端 message.
 *
 * 类型从 domain/v1_0.ts 引 (与 Pydantic Case/Judgment 模型 codegen 一致).
 */

import type {
  Case, CasePriority, CaseStatus, CaseOwnerRole,
  Judgment, EvidenceRef,
  Artifact as DomainArtifact,
  ArtifactFormat, ArtifactKind, ArtifactStatus, VerificationResult,
} from '../domain/v1_0';
import { getJSON, postJSON } from '../lib/api';

// 枚举一律取自 codegen 真源 (backend/domain/v1_0_models.py), 不在本文件手写副本。
export type { ArtifactFormat, ArtifactKind, ArtifactStatus, VerificationResult };

// ---------------------------------------------------------------------------
// Response shapes (后端 {version, item} / {items, total})
// ---------------------------------------------------------------------------
export interface ApiVersioned<T> {
  version: string;
  item: T;
}

export interface ApiList<T> {
  version: string;
  items: T[];
  total: number;
}

// ---------------------------------------------------------------------------
// Request body
// ---------------------------------------------------------------------------
export interface CreateCaseBody {
  title: string;
  question: string;
  goal?: string;
  scope?: string;
  priority?: CasePriority;
  due_at?: string;
  subject_id?: string;
  owner_role?: CaseOwnerRole;
  tags?: string[];
  related_subject_ids?: string[];
  related_signal_ids?: string[];
  related_case_ids?: string[];
  source?: string;
}


export interface CloseCaseBody {
  expected_revision: number;
}

// ---------------------------------------------------------------------------
// List query (多 status / priority 用 FastAPI Query 重复键)
// ---------------------------------------------------------------------------
export interface ListCasesQuery {
  status?: CaseStatus[];
  priority?: CasePriority[];
  owner_role?: CaseOwnerRole;
  subject_id?: string;
  limit?: number;
  offset?: number;
}

function buildQuery(q: Record<string, unknown>): string {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  const s = params.toString();
  return s ? `?${s}` : '';
}

// ---------------------------------------------------------------------------
// 5 端点
// ---------------------------------------------------------------------------
export function listCases(q: ListCasesQuery = {}): Promise<ApiList<Case>> {
  return getJSON<ApiList<Case>>(`/api/v1/cases${buildQuery(q as Record<string, unknown>)}`);
}

export function getCase(id: string): Promise<ApiVersioned<Case>> {
  return getJSON<ApiVersioned<Case>>(`/api/v1/cases/${encodeURIComponent(id)}`);
}

export function createCase(body: CreateCaseBody): Promise<ApiVersioned<Case>> {
  return postJSON<ApiVersioned<Case>>('/api/v1/cases', body);
}

export function closeCase(id: string, body: CloseCaseBody): Promise<ApiVersioned<Case>> {
  return postJSON<ApiVersioned<Case>>(`/api/v1/cases/${encodeURIComponent(id)}/close`, body);
}

// ===========================================================================
// T11 Judgment 端到端 (SK-02 cve-impact-brief)
// ===========================================================================

// 证据资料 (cve-impact-brief 提交方传入; service 校验 hash)
export interface EvidenceMaterial {
  id: string;
  title?: string;
  content_hash: string;
  summary?: string;
}

export interface ListJudgmentsQuery {
  case_id: string;
  status?: 'draft' | 'published' | 'superseded' | 'retracted';
  claim_type?: 'finding' | 'assessment' | 'recommendation' | 'warning' | 'hypothesis';
  limit?: number;
  offset?: number;
}

export interface PublishJudgmentBody {
  expected_revision: number;
}

export function listJudgments(q: ListJudgmentsQuery): Promise<ApiList<Judgment>> {
  // v1.0 C04 R13 修复: URLSearchParams 一次构建, 避免 `?case_id=ID?limit=50` 双 ?
  // 旧实现: `?case_id=${case_id}${buildQuery(rest)}` → `?case_id=ID?limit=50`
  //   (buildQuery 返 `?limit=50`, 与 `?case_id=ID` 拼出双 `?`)
  // 修复: case_id 与 rest 一起入 URLSearchParams.set, 一次 toString 出单 `?`
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  return getJSON<ApiList<Judgment>>(`/api/v1/judgments?${params.toString()}`);
}

export function publishJudgment(
  id: string, body: PublishJudgmentBody
): Promise<ApiVersioned<Judgment>> {
  return postJSON<ApiVersioned<Judgment>>(
    `/api/v1/judgments/${encodeURIComponent(id)}/publish`, body
  );
}

// ===========================================================================
// T12 Action / Run / Artifact 端到端 (SK-03 inspection-materials + 验收)
// ===========================================================================

// Action
export type ActionStatus =
  | 'planned' | 'approved' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'rejected';

export interface Action {
  id: string;
  case_id: string;
  judgment_id: string;
  title: string;
  scope?: string | null;
  plan: string;
  plan_hash: string;
  tool_versions?: Record<string, string>;
  expected_artifacts?: string[];
  success_criteria?: string | null;
  expires_at?: string | null;
  status: ActionStatus;
  approved_by?: string | null;
  approved_at?: string | null;
  rejection_reason?: string | null;
  revision: number;
  allowed_actions?: string[];
  reason?: string | null;
  created_at: string;
  updated_at: string;
}

export type RunStatus = 'queued' | 'claimed' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'timed_out';
export type RunProtocol = 'dsh' | 'pi' | 'direct' | 'mock';
export type RunTriggerSource = 'user' | 'agent' | 'system' | 'scheduled' | 'webhook';

export interface RunStep {
  seq: number;
  tool: string;
  started_at: string;
  finished_at?: string | null;
  input_hash: string;
  output_hash?: string | null;
  status: 'ok' | 'error' | 'skipped';
  error?: string | null;
  duration_ms: number;
}

export interface Run {
  id: string;
  action_id: string;
  attempt: number;
  skill_id?: string | null;
  protocol: RunProtocol;
  trigger_source: RunTriggerSource;
  idempotency_key: string;
  status: RunStatus;
  inputs?: Record<string, unknown>;
  steps?: RunStep[];
  budget_tokens?: number | null;
  budget_seconds?: number | null;
  started_at?: string | null;
  finished_at?: string | null;
  duration_ms?: number | null;
  result_excerpt?: string | null;
  error?: string | null;
  artifact_ids?: string[];
  revision: number;
  allowed_actions?: string[];
  reason?: string | null;
  created_at: string;
  updated_at: string;
}

/**
 * 产物 (HTTP 响应形状)。
 * 继承 codegen 真源后仅收敛两处响应态差异, 字段增删自动跟随真源:
 * - `status` / `revision`: 后端 `_artifact_to_dict` 恒返回必填值 (真源是模型默认值口径, 故为可选);
 * - `reason`: 响应专属字段 (`artifact_api.py::_artifact_to_dict`), 模型无此字段。
 */
export interface Artifact extends Omit<DomainArtifact, 'status' | 'revision'> {
  status: ArtifactStatus;
  revision: number;
  reason?: string | null;
}

export interface GenerateActionBody {
  case_id: string;
  judgment_id: string;
  title: string;
  subject_name: string;
  cve_id: string;
  scope?: string;
  evidence_materials?: EvidenceMaterial[];
  submitted_by?: string;
}

export interface GenerateActionResponse {
  version: string;
  item: Action;
  idempotent_replay: boolean;
}

export interface ListActionsQuery {
  case_id: string;
  status?: ActionStatus;
  judgment_id?: string;
  limit?: number;
  offset?: number;
}

export interface StateChangeBody {
  expected_revision: number;
}

export interface StartActionBody extends StateChangeBody {
  idempotency_key: string;
  protocol?: RunProtocol;
  trigger_source?: RunTriggerSource;
  skill_id?: string;
}

export interface StartActionResponse {
  version: string;
  item: Action;
  run: Run;
  replayed: boolean;
}

export interface ListRunsQuery {
  action_id: string;
  status?: RunStatus;
  limit?: number;
  offset?: number;
}


export interface VerifyArtifactBody {
  verified_by: string;
  verified_result?: VerificationResult;
  /** v0.8.5 D2 (R09 API 层): 客户端 CAS — 不符 409 E_CONFLICT */
  expected_revision?: number;
}

export interface AcceptArtifactBody {
  accepted_by: string;
  accepted_note?: string;
  expected_revision?: number;
}

export interface RejectArtifactBody {
  rejected_by: string;
  reason: string;
  expected_revision?: number;
}

export interface ListArtifactsQuery {
  run_id: string;
  status?: ArtifactStatus;
  limit?: number;
  offset?: number;
}

export function listActions(q: ListActionsQuery): Promise<ApiList<Action>> {
  // v1.0 C04 R13 修复: 同 listJudgments, 走 URLSearchParams 一次构建
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  return getJSON<ApiList<Action>>(`/api/v1/actions?${params.toString()}`);
}

export function generateAction(body: GenerateActionBody): Promise<GenerateActionResponse> {
  return postJSON<GenerateActionResponse>('/api/v1/actions/generate', body);
}

export function approveAction(id: string, body: StateChangeBody): Promise<ApiVersioned<Action>> {
  return postJSON<ApiVersioned<Action>>(`/api/v1/actions/${encodeURIComponent(id)}/approve`, body);
}

export function startAction(id: string, body: StartActionBody): Promise<StartActionResponse> {
  return postJSON<StartActionResponse>(`/api/v1/actions/${encodeURIComponent(id)}/start`, body);
}

export function cancelAction(id: string, body: StateChangeBody): Promise<ApiVersioned<Action>> {
  return postJSON<ApiVersioned<Action>>(`/api/v1/actions/${encodeURIComponent(id)}/cancel`, body);
}

// R-1 人工回执 (v0.8.9, D4 裁决: direct 执行体 = 人) — run 生命周期 CAS 迁移
export function claimRun(id: string): Promise<ApiVersioned<Run>> {
  return postJSON<ApiVersioned<Run>>(`/api/v1/runs/${encodeURIComponent(id)}/claim`, {});
}

export function startRun(id: string): Promise<ApiVersioned<Run>> {
  return postJSON<ApiVersioned<Run>>(`/api/v1/runs/${encodeURIComponent(id)}/start`, {});
}

export interface RunFinishBody {
  outcome: 'done' | 'failed' | 'cancelled' | 'timeout' | 'needs_human';
  result_excerpt?: string | null;
  error?: string | null;
}

export function finishRun(id: string, body: RunFinishBody): Promise<ApiVersioned<Run>> {
  return postJSON<ApiVersioned<Run>>(`/api/v1/runs/${encodeURIComponent(id)}/finish`, body);
}

export function cancelRun(id: string, body: { reason?: string | null } = {}): Promise<ApiVersioned<Run>> {
  return postJSON<ApiVersioned<Run>>(`/api/v1/runs/${encodeURIComponent(id)}/cancel`, body);
}

// C1-2: action 收口 (running → succeeded/failed, 须关联 run 终态)
export function finishAction(
  id: string,
  body: { expected_revision: number; succeeded: boolean; reason?: string | null },
): Promise<ApiVersioned<Action>> {
  return postJSON<ApiVersioned<Action>>(`/api/v1/actions/${encodeURIComponent(id)}/finish`, body);
}

export function listRuns(q: ListRunsQuery): Promise<ApiList<Run>> {
  // v1.0 C04 R13 修复: 同 listJudgments, 走 URLSearchParams 一次构建
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  return getJSON<ApiList<Run>>(`/api/v1/runs?${params.toString()}`);
}

export function listArtifacts(q: ListArtifactsQuery): Promise<ApiList<Artifact>> {
  // v1.0 C04 R13 修复: 同 listJudgments, 走 URLSearchParams 一次构建
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  return getJSON<ApiList<Artifact>>(`/api/v1/artifacts?${params.toString()}`);
}

export function verifyArtifact(id: string, body: VerifyArtifactBody): Promise<ApiVersioned<Artifact>> {
  return postJSON<ApiVersioned<Artifact>>(`/api/v1/artifacts/${encodeURIComponent(id)}/verify`, body);
}

export function acceptArtifact(id: string, body: AcceptArtifactBody): Promise<ApiVersioned<Artifact>> {
  return postJSON<ApiVersioned<Artifact>>(`/api/v1/artifacts/${encodeURIComponent(id)}/accept`, body);
}

export function rejectArtifact(id: string, body: RejectArtifactBody): Promise<ApiVersioned<Artifact>> {
  return postJSON<ApiVersioned<Artifact>>(`/api/v1/artifacts/${encodeURIComponent(id)}/reject`, body);
}

// ===========================================================================
// T13 Knowledge 端到端 (SK-04/05/06 知识发布/复用/复查)
// ===========================================================================

// Knowledge
export type KnowledgeKind = 'principle' | 'pattern' | 'anti_pattern' | 'reference' | 'playbook' | 'checklist'
  // v0.8.10 P3: 情报沉淀链新增 3 值 (与 domain/v1_0.ts 一致)
  | 'intel_brief' | 'detection_pattern' | 'compliance_obligation';
export type KnowledgeStatus = 'draft' | 'published' | 'deprecated' | 'retracted';

export interface Knowledge {
  id: string;
  kind: KnowledgeKind;
  title: string;
  body: string;
  prerequisites?: string[];
  counter_examples?: string[];
  evidence_refs?: EvidenceRef[];
  expiry_at?: string | null;
  review_at?: string | null;
  status: KnowledgeStatus;
  revision: number;
  wiki_path?: string | null;
  content_hash?: string | null;
  published_at?: string | null;
  /** v0.8.10 P3: 溯源情报 ID (情报沉淀链产物) */
  source_intel_id?: string | null;
  deprecation_reason?: string | null;
  replacement_knowledge_id?: string | null;
  retraction_reason?: string | null;
  allowed_actions?: string[];
  reason?: string | null;
  created_at: string;
  updated_at: string;
}


export interface GenerateKnowledgeResponse {
  version: string;
  item: Knowledge;
  idempotent_replay: boolean;
}

export interface ListKnowledgeQuery {
  case_id?: string;  // T15.5: 可选, None 走 listAll 全局
  status?: KnowledgeStatus;
  kind?: KnowledgeKind;
  limit?: number;
  offset?: number;
}

export interface DeprecateKnowledgeBody extends StateChangeBody {
  reason: string;
  replacement_knowledge_id?: string;
}

export interface RetractKnowledgeBody extends StateChangeBody {
  reason: string;
}

export interface ReuseReceipt {
  // C12 R16.5: derived_from 不计 reuse, total=0 起算; 弃用 by_judgment/by_action
  total: number;            // decision=adopted 计数 (新知识从 0 起算)
  by_decision: { adopted?: number; skipped?: number; rejected?: number; [k: string]: number | undefined };
  by_outcome: { success?: number; partial?: number; failure?: number; unknown?: number; [k: string]: number | undefined };
  recent_30d: number;       // 30 天内 adoptions 数
}

export interface ReuseReceiptResponse {
  version: string;
  knowledge_id: string;
  receipt: ReuseReceipt;
}

// C12 R16.2: 知识采用 (adopted_by 物理表 v1_knowledge_adoptions)
export interface ConditionDiff {
  field: string;             // 字段名 (prereq1, counter_X, 等)
  expected: string;          // 知识建立时的预期
  actual: string;            // 当前 case 实际条件
  severity?: 'match' | 'mismatch' | 'partial';
}

export interface Adoption {
  id: number;
  knowledge_id: string;
  knowledge_revision: number;
  case_id: string;
  decision: 'adopted' | 'skipped' | 'rejected';
  condition_diff_json: ConditionDiff[];
  outcome: 'success' | 'partial' | 'failure' | 'unknown' | null;
  outcome_note: string | null;
  adopted_at: string;
  adopted_by: string | null;
  decided_by: string;
}

export interface AdoptKnowledgeBody {
  case_id: string;             // 26-char ULID
  decision: 'adopted' | 'skipped' | 'rejected';
  condition_diff: ConditionDiff[];
  decided_by: string;          // ≤64
  adopted_by?: string;         // ≤64, optional
}

export interface OutcomeKnowledgeBody {
  case_id: string;
  outcome: 'success' | 'partial' | 'failure' | 'unknown';
  outcome_note?: string;
}



export function listKnowledge(q: ListKnowledgeQuery): Promise<ApiList<Knowledge>> {
  // v1.0 C04 R13 修复: URLSearchParams 一次构建, 处理 case_id 可选 (T15.5)
  // 旧实现: 字面拼 `?case_id=ID` + buildQuery(rest) 返 `?limit=50` → 双 `?`
  // 修复: case_id 与 rest 一起入 URLSearchParams, 自动处理可选
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      v.forEach((item) => params.append(k, String(item)));
    } else {
      params.set(k, String(v));
    }
  }
  const qs = params.toString();
  return getJSON<ApiList<Knowledge>>(`/api/v1/knowledge${qs ? "?" + qs : ""}`);
}

export function getKnowledgeReuse(id: string): Promise<ReuseReceiptResponse> {
  return getJSON<ReuseReceiptResponse>(`/api/v1/knowledge/${encodeURIComponent(id)}/reuse`);
}

export function publishKnowledge(id: string, body: StateChangeBody): Promise<ApiVersioned<Knowledge>> {
  return postJSON<ApiVersioned<Knowledge>>(`/api/v1/knowledge/${encodeURIComponent(id)}/publish`, body);
}

export function deprecateKnowledge(id: string, body: DeprecateKnowledgeBody): Promise<ApiVersioned<Knowledge>> {
  return postJSON<ApiVersioned<Knowledge>>(`/api/v1/knowledge/${encodeURIComponent(id)}/deprecate`, body);
}

export function retractKnowledge(id: string, body: RetractKnowledgeBody): Promise<ApiVersioned<Knowledge>> {
  return postJSON<ApiVersioned<Knowledge>>(`/api/v1/knowledge/${encodeURIComponent(id)}/retract`, body);
}

// C12 R16: 知识采用 (adopted_by) + 结果记录 + 召回
export function adoptKnowledge(id: string, body: AdoptKnowledgeBody): Promise<ApiVersioned<Adoption>> {
  return postJSON<ApiVersioned<Adoption>>(`/api/v1/knowledge/${encodeURIComponent(id)}/adopt`, body);
}

export function recordKnowledgeOutcome(id: string, body: OutcomeKnowledgeBody): Promise<ApiVersioned<Adoption>> {
  return postJSON<ApiVersioned<Adoption>>(`/api/v1/knowledge/${encodeURIComponent(id)}/outcome`, body);
}

// ===========================================================================
// T14 Skill Registry v1 (6 SK 受管能力包 + 旧 20 ID 状态)
// ===========================================================================

export type SkillV1Status = 'v1_active' | 'legacy_v0' | 'deprecated';

export interface SkillV1Target {
  type: 'ServiceTarget' | 'ApiTarget';
  module?: string;
  class_name?: string | null;
  method?: string | null;
  path?: string | null;
}

export interface SkillV1 {
  id: string;
  name: string;
  desc: string;
  category: 'operations' | 'compliance' | 'analysis' | 'report';
  skill_type: 'A' | 'B' | 'C' | 'D' | 'E';
  target: SkillV1Target | null;
  prompt_template?: string | null;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  runner: 'builtin' | 'pi' | 'claude-code' | 'codex';
  timeout_seconds: number;
  feature_gate: string;
  default_enabled: boolean;
  requires_gate_check: string[] | null;
  version: string;
  status: SkillV1Status;
  manifest_path: string | null;
}


// ===========================================================================
// T15 Signal API (Intel 入口真实化, 复用 T05 v1_signals)
// ===========================================================================

export interface V1Signal {
  id: string;
  subject_id: string;
  material_id: string;
  summary: string;
  occurred_at: string;
  confidence: 'verified' | 'likely' | 'unverified' | 'retracted';
  status: 'verified' | 'likely' | 'unverified';
  subject_name?: string;
}

export interface ListSignalsQuery {
  case_id?: string;
  days?: number;
  limit?: number;
  subject_id?: string;
}

export function listSignals(q: ListSignalsQuery = {}): Promise<ApiList<V1Signal>> {
  return getJSON<ApiList<V1Signal>>(`/api/v1/signals${buildQuery(q as Record<string, unknown>)}`);
}

// ===========================================================================
// C11 R19: Case 聚合端点 (1 次拉齐 case + judgments + actions + runs + artifacts)
// 替代旧 N+1 模式 (getCase + listJudgments + listActions + N×listRuns + N×M×listArtifacts)
// 旧实现每次打开 CaseDetail 触发 1+1+1+N+N×M = 3+N+N×M 次请求, 业务规模下 50 个 action + 5 runs/action
// 触发 50+250=300 次往返. 新模式固定 1 次, 服务端聚合 + 异常隔离 (单 run 拉取失败不阻断其他).
// ===========================================================================

export interface GetCaseAggregateQuery {
  judgments_limit?: number;
  actions_limit?: number;
  runs_per_action?: number;
  artifacts_per_run?: number;
}

export interface CaseEvidenceMaterial {
  id: string;
  title: string;
  url: string | null;
  content_hash: string;
  source_kind: string;
  summary: string | null;
  signal_id: string | null;
  bound_at: string | null;
}

export interface KnowledgeRecallCandidate {
  id: string;
  title: string;
  kind: string;
  revision: number;
  score: number;
  reasons: string[];
}

export interface CaseAggregate {
  version: string;
  case: Case;
  /** v0.8.5 D1.2: 立项携带证据 — v1_case_materials JOIN v1_materials */
  evidence_materials?: CaseEvidenceMaterial[];
  /** v0.8.5 D3: SK-05 自动召回 — 已发布知识 × case 文本匹配候选 */
  recall_candidates?: KnowledgeRecallCandidate[];
  /** v0.8.5 D4: 复利卡 — 本 case 知识采用真实计数 (非估算) */
  reuse_summary?: { adoptions_total: number; adoptions_30d: number; distinct_knowledge: number };
  judgments: Judgment[];
  actions: Action[];
  runs: Run[];
  artifacts: Artifact[];
}

export function getCaseAggregate(
  caseId: string,
  q: GetCaseAggregateQuery = {},
): Promise<CaseAggregate> {
  // C11 R19: URLSearchParams 一次构建 (与 listJudgments/listActions 同模式)
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null) continue;
    params.set(k, String(v));
  }
  const qs = params.toString();
  return getJSON<CaseAggregate>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/aggregate${qs ? "?" + qs : ""}`
  );
}

// ---------------------------------------------------------------------------
// ExecutionPlan (v0.8.9 P3 C3-4, L1 计划层) — /api/v1/runs/{id}/plan
// ---------------------------------------------------------------------------
export type PlanStatus = "draft" | "approved" | "rejected";
export type PlanSource = "manual" | "ai_draft";

export interface ExecutionPlanOutput {
  kind: string;
  title: string;
  acceptance_notes?: string;
}

/** 审批通过的执行边界 (approved 后 immutable — 改 plan = 新 run attempt)。 */
export interface ExecutionPlan {
  commands: string[][];
  writable_paths: string[];
  readable_paths: string[];
  network: string[];
  command_timeout_sec: number;
  total_timeout_sec: number;
  output_artifact: ExecutionPlanOutput;
}

export interface ExecutionPlanEnvelope {
  plan: ExecutionPlan;
  status: PlanStatus;
  submitted_by: string;
  submitted_at: string;
  source: PlanSource;
  executor?: string | null;
  approved_by?: string | null;
  approved_at?: string | null;
  reject_reason?: string | null;
  boundary_hash?: string | null;
}

/** 读 plan 信封; 无草稿时后端返回 404 (调用方按空态处理, 非错误)。 */
export function getRunPlan(id: string): Promise<ApiVersioned<ExecutionPlanEnvelope>> {
  return getJSON<ApiVersioned<ExecutionPlanEnvelope>>(
    `/api/v1/runs/${encodeURIComponent(id)}/plan`
  );
}

export function submitRunPlan(
  id: string,
  body: { plan: Record<string, unknown>; submitted_by?: string; source?: PlanSource }
): Promise<ApiVersioned<ExecutionPlanEnvelope>> {
  return postJSON(`/api/v1/runs/${encodeURIComponent(id)}/plan`, body);
}

/** ai_hub 起草 (失败 503 → 调用方改用人工手写兜底)。 */
export function generateRunPlan(
  id: string,
  body: { action_id: string; submitted_by?: string }
): Promise<ApiVersioned<ExecutionPlanEnvelope>> {
  return postJSON(`/api/v1/runs/${encodeURIComponent(id)}/plan/generate`, body);
}

export function approveRunPlan(
  id: string,
  body: { reviewed_by?: string } = {}
): Promise<ApiVersioned<ExecutionPlanEnvelope>> {
  return postJSON(`/api/v1/runs/${encodeURIComponent(id)}/plan/approve`, body);
}

export function rejectRunPlan(
  id: string,
  body: { reason: string; reviewed_by?: string }
): Promise<ApiVersioned<ExecutionPlanEnvelope>> {
  return postJSON(`/api/v1/runs/${encodeURIComponent(id)}/plan/reject`, body);
}