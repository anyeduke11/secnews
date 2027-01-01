/**
 * v0.8.10 P4 场景化建议 API 客户端 — 对齐 backend/api/advice_api.py。
 *
 * 路径前缀 /api/v1/advice; 列表返回 {version, items, counts},
 * 变更返回 {version, advice} / {version, items, failed}。
 * v0.8.12 B3 追加: adopt (FR-P1-01 采纳并立项) / suppressions 查询与回转 (FR-P0-03)。
 * 复用 lib/api 统一封装, 错误透传后端 message。
 */

import { getJSON, postJSON } from '../lib/api';

export type AdviceType = 'protection' | 'detection' | 'emergency';
export type AdviceStatus = 'draft' | 'confirmed' | 'dismissed';

/** FR-12 advice 角色质检结论 (POST /api/v1/advice/{id}/qa)。 */
export interface AdviceQaResult {
  advice_id?: string;
  session_key?: string;
  role?: string;
  skill?: string;
  /** 持久化 body.qa（旧行）可能缺该键 —— 只在明确 false 时按失败展示。 */
  ok?: boolean;
  verdict: 'pass' | 'needs_fix' | 'reject' | null;
  issues: string[];
  summary: string | null;
  error?: string | null;
  mode?: string | null;
  checked_at?: string;
}

/** 三类建议正文 — 每类一个区块 (items + rationale + 风险标注) */
export interface AdviceBody {
  type: AdviceType;
  items: string[];
  rationale: string | null;
  /** 服务端确定性风险标注 (detection=AI 草稿需验证 / emergency=仅限授权环境) */
  notice?: string | null;
  /** FR-12: 已保存的最近一次 AI 质检结论 (成功质检时合入 body_json["qa"]) */
  qa?: AdviceQaResult;
}

export interface AdviceDraft {
  id: string;
  profile_ref: string;
  intel_ref: string;
  knowledge_refs: string[];
  advice_type: AdviceType;
  body: AdviceBody;
  match_score: number;
  /** v0.11.0 FR-3 门禁三态化: trial 区间 (0.3≤score<0.5) 生成但标低相关, 1=低相关 */
  low_relevance: number;
  /** v0.11.0 FR-2: 生成该建议实际成功的 LLM provider (未标注/旁路=null, 不伪造) */
  provider: string | null;
  status: AdviceStatus;
  case_id: string | null;
  created_at: string;
  updated_at: string;
  allowed_actions: string[];
}

export interface AdviceListResponse {
  version: string;
  items: AdviceDraft[];
  /** "status:type" → count */
  counts: Record<string, number>;
}

export interface AdviceResponse {
  version: string;
  advice: AdviceDraft;
}

export interface GenerateAdviceResponse {
  version: string;
  items: AdviceDraft[];
  failed: boolean;
}

export interface ListAdviceParams {
  status?: AdviceStatus;
  advice_type?: AdviceType;
  profile_ref?: string;
  intel_ref?: string;
  limit?: number;
  offset?: number;
}

function buildQuery(params: Record<string, string | number | boolean | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') qs.set(key, String(value));
  }
  const text = qs.toString();
  return text ? `?${text}` : '';
}

export function listAdvice(params: ListAdviceParams = {}): Promise<AdviceListResponse> {
  return getJSON<AdviceListResponse>(`/api/v1/advice${buildQuery({ ...params })}`);
}

export function generateAdvice(
  intelRef: string,
  profileRef?: string,
): Promise<GenerateAdviceResponse> {
  return postJSON<GenerateAdviceResponse>('/api/v1/advice/generate', {
    intel_ref: intelRef,
    profile_ref: profileRef,
  });
}

/** 批量生成 (≤10 条/次, 后端幂等锚防重复; DEV-0441)。 */
export interface GenerateAdviceBatchResponse {
  version: string;
  processed: number;
  created: number;
  failed: string[];
}

export function generateAdviceBatch(
  profileRef?: string,
  limit = 10,
): Promise<GenerateAdviceBatchResponse> {
  return postJSON<GenerateAdviceBatchResponse>('/api/v1/advice/generate-batch', {
    profile_ref: profileRef,
    limit,
  });
}

export function confirmAdvice(id: string): Promise<AdviceResponse> {
  return postJSON<AdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/confirm`, {});
}

export function dismissAdvice(id: string, reason?: string): Promise<AdviceResponse> {
  return postJSON<AdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/dismiss`, reason ? { reason } : {});
}

// escalateAdvice 已随 v0.11.0 FR-5 退役 (端点 410): 立项并入审批一屏步骤①。

/** FR-P1-01 采纳并立项 (confirm+escalate 组合)。escalate 失败 = HTTP 200 + ok:false + retry:true。 */
export interface AdoptAdviceResponse {
  version: string;
  ok: boolean;
  phase: 'done' | 'confirm' | 'escalate';
  retry: boolean;
  error: string | null;
  advice: AdviceDraft;
}

export function adoptAdvice(id: string): Promise<AdoptAdviceResponse> {
  return postJSON<AdoptAdviceResponse>(`/api/v1/advice/${encodeURIComponent(id)}/adopt`, {});
}

/** FR-12 质检: 对草稿跑 advice 角色 × advisor-qa skill 质检 (失败也返回 200 + ok:false)。 */
export function qaAdvice(id: string): Promise<{ version: string; result: AdviceQaResult }> {
  return postJSON<{ version: string; result: AdviceQaResult }>(
    `/api/v1/advice/${encodeURIComponent(id)}/qa`,
    {},
  );
}

/** FR-P0-03 阻断记录 (advice_suppressions 行, migration 145 schema)。 */
export type SuppressDecision = 'no_relevant_profile' | 'no_profile' | 'other';
export type SuppressJudgedBy = 'ai' | 'literal_fallback';

export interface AdviceSuppression {
  id: number;
  intel_ref: string;
  candidate_profiles: string[];
  decision: SuppressDecision;
  reason_summary: string | null;
  judged_by: SuppressJudgedBy;
  reverted: boolean;
  created_at: string;
}

export interface SuppressionListResponse {
  version: string;
  /** 后端归一的查询日 (YYYY-MM-DD, UTC; 缺省=今天) */
  date: string;
  items: AdviceSuppression[];
}

export interface ListSuppressionsParams {
  date?: string;
  include_reverted?: boolean;
  limit?: number;
}

/** 按日查看「已挡条目」(AC-06, /work 已挡区数据源); 缺省 date=今天 UTC。 */
export function listSuppressions(params: ListSuppressionsParams = {}): Promise<SuppressionListResponse> {
  return getJSON<SuppressionListResponse>(
    `/api/v1/advice/suppressions${buildQuery({ ...params })}`,
  );
}

export interface RevertSuppressionResponse {
  version: string;
  reverted: boolean;
  suppression: AdviceSuppression | null;
}

/** 「我不同意」回转: 置 reverted=1, 行不删 (审计留行)。 */
export function revertSuppression(id: number): Promise<RevertSuppressionResponse> {
  return postJSON<RevertSuppressionResponse>(`/api/v1/advice/suppressions/${id}/revert`, {});
}

// ---------------------------------------------------------------------------
// v0.11.0 FR-5 审批一屏 (approval_flow_api)
// ---------------------------------------------------------------------------
export type FlowStepKey = 'adopt' | 'case' | 'judgment' | 'action' | 'run' | 'plan';
export type FlowStepStatus = 'ready' | 'done' | 'failed' | 'pending';

export interface FlowStep {
  n: number;
  key: FlowStepKey;
  label: string;
  status: FlowStepStatus;
  detail: string;
}

export interface FlowState {
  version: string;
  advice_id: string;
  case_id: string | null;
  run_id: string | null;
  steps: FlowStep[];
}

/** 后端 POST /{id}/flow/advance 的真实形状：{version, step, ok, artifact, detail, flow:{...}}。 */
export interface AdvanceFlowResult {
  version: string;
  step: FlowStepKey;
  ok: boolean;
  artifact: { type: string; id: string } | null;
  detail: string;
  flow: FlowState;
}

/** 兼容解包后供组件使用的扁平静态形状（由 AdvanceFlowResult 派生）。 */
export interface AdvanceFlowResponse extends FlowState {
  step: FlowStepKey;
  ok: boolean;
  artifact: { type: string; id: string } | null;
  detail: string;
}

/** 六步三态 (stepper 数据源, 只读派生, 刷新可恢复)。 */
export function getAdviceFlow(id: string): Promise<FlowState> {
  return getJSON<FlowState>(`/api/v1/advice/${encodeURIComponent(id)}/flow`);
}

/** 执行一步决策闸; 业务拒绝 4xx {step, reason}, LLM 降级按原语义 (424/503)。 */
export async function advanceAdviceFlow(id: string, step: FlowStepKey): Promise<AdvanceFlowResponse> {
  const raw = await postJSON<AdvanceFlowResult>(
    `/api/v1/advice/${encodeURIComponent(id)}/flow/advance`, { step });
  // 真实响应把六步状态放在 flow 下；兼容旧扁平形状以防半升级期间读错。
  const state = raw.flow ?? (raw as unknown as FlowState);
  return {
    ...state,
    // 后端 flow_state() 只返回 advice_id/case_id/run_id/steps, version 在信封顶层
    version: state.version ?? raw.version,
    step: raw.step,
    ok: raw.ok,
    artifact: raw.artifact,
    detail: raw.detail,
  };
}
