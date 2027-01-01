import type { GraphEdge, GraphNode } from '../components/charts/Charts'
import type {
  Action, AdviceDraft, Artifact, Case, CaseAggregate, DeepReadSample, Judgment, KnowledgeEntry, KnowledgeItem, ReviewCardSample, Run, SlaRow, WorkflowBrief, WorkflowFunnel,
} from '../services/contracts'
import type { FlowState } from '../services/contracts'

const hashFor = (seed: string) => `sha256:${seed.replace(/[^a-z0-9]/gi, '').toLowerCase().padEnd(16, 'a')}7f3c91d04e8b62`

const caseSpecs: Array<{
  id: string; title: string; question: string; priority: Case['priority']; status: Case['status'];
  due_at: string; tags: string[]; allowed: string[]; reason?: string | null
}> = [
  { id: 'case-001', title: '边界应用网关远程代码执行暴露面核查', question: '互联网暴露的网关实例是否运行受影响版本，哪些需先隔离再补丁？', priority: 'p0', status: 'in_progress', due_at: '2026-12-31T12:00:00Z', tags: ['边界网关', '积极利用', 'P0'], allowed: ['update', 'close', 'link'], reason: null },
  { id: 'case-002', title: 'npm 构建插件投毒影响范围与令牌轮换', question: '过去 48 小时哪些流水线拉取了投毒版本，构建缓存与签名密钥是否需要轮换？', priority: 'p1', status: 'open', due_at: '2026-12-31T18:00:00Z', tags: ['供应链安全', 'npm', 'CI/CD'], allowed: ['update', 'close', 'link'], reason: null },
  { id: 'case-003', title: '内网域控异常 Kerberos 票据行为研判', question: '异常票据请求是否构成横向移动，还是变更窗口内的批量运维脚本？', priority: 'p0', status: 'blocked', due_at: '2026-12-31T11:00:00Z', tags: ['身份认证', '横向移动'], allowed: ['update', 'close'], reason: '等待域管确认变更窗口白名单（授权闸未过）' },
  { id: 'case-004', title: '日志留存与第三方通报时限合规差距复核', question: '现有审计日志留存策略和第三方通报流程是否满足拟议新规？', priority: 'p2', status: 'open', due_at: '2027-01-06T09:00:00Z', tags: ['等保2.0', '合规管理'], allowed: ['update', 'close', 'link'], reason: null },
  { id: 'case-005', title: 'CI/CD 工作流发布令牌泄露排查', question: '泄露令牌关联了哪些制品签名与部署权限，最小吊销集合是什么？', priority: 'p1', status: 'in_progress', due_at: '2026-12-31T15:30:00Z', tags: ['CI/CD', '凭证轮换'], allowed: ['update', 'close'], reason: null },
  { id: 'case-006', title: '钓鱼附件宏载荷检测规则回归', question: '新规则在回放 30 日邮件样本后能否保持低误报并覆盖同源变体？', priority: 'p2', status: 'closed', due_at: '2026-12-30T10:00:00Z', tags: ['检测规则', '邮件安全'], allowed: ['reopen'], reason: null },
  { id: 'case-007', title: '云对象存储跨账户复制策略误配复核', question: '跨账户复制策略是否符合灾备白名单，匿名前缀写权限是否已关闭？', priority: 'p1', status: 'open', due_at: '2027-01-02T08:00:00Z', tags: ['云安全', '数据安全'], allowed: ['update', 'close', 'link'], reason: null },
  { id: 'case-008', title: '签名驱动加载器样本归因与行为检测', question: '同源内存页特征能否写成稳定行为规则，而不依赖易变哈希？', priority: 'p1', status: 'open', due_at: '2027-01-03T08:00:00Z', tags: ['威胁狩猎', '恶意样本'], allowed: ['update', 'close'], reason: null },
]

export const CASES: Case[] = caseSpecs.map((item, index) => ({
  id: item.id,
  title: item.title,
  question: item.question,
  goal: `形成带证据引用的判断与可核验行动清单，最晚于 ${item.due_at.slice(0, 10)} 前完成复核。`,
  scope: '生产互联网区、办公身份域与指定 CI/CD 工作流（静态示例范围）',
  priority: item.priority,
  status: item.status,
  due_at: item.due_at,
  related_signal_ids: [`sig-${index + 1}`],
  tags: item.tags,
  owner_role: 'user',
  revision: 2 + index,
  closed_at: item.status === 'closed' ? '2026-12-30T08:40:00Z' : null,
  created_at: `2026-12-${String(26 + (index % 5)).padStart(2, '0')}T0${index + 1}:20:00Z`,
  updated_at: '2026-12-31T08:05:00Z',
  allowed_actions: item.allowed,
  reason: item.reason,
}))

export const JUDGMENTS: Judgment[] = CASES.flatMap((c, index) => {
  const primary: Judgment = {
    id: `jud-${c.id.slice(5)}`,
    case_id: c.id,
    claim_type: index % 3 === 0 ? 'assessment' : 'finding',
    claim: index === 2
      ? '当前证据不足以确认横向移动：异常票据时间与内部批处理脚本窗口高度重合，尚缺进程树父子关系证据。'
      : '受影响资产中存在可被外部触达的实例，但不同区域补丁基线不一致，建议按「已确认暴露且版本受影响」优先分级处置。',
    conditions: '仅当资产版本落在厂商公告受影响区间且管理接口可从外部访问时成立；若已启用前置鉴权网关，暴露等级需下调。',
    confidence: index === 2 ? 'low' : index % 2 === 0 ? 'high' : 'medium',
    evidence_refs: [
      { material_id: `mat-${index + 1}-a`, signal_id: `sig-${index + 1}`, chunk_id: `chk-${index + 1}-01`, offset: [142, 389], hash: hashFor(`${c.id}-a`), quote: '公告确认受影响版本区间，并建议同时轮换管理会话签名密钥。' },
      { material_id: `mat-${index + 1}-b`, signal_id: null, chunk_id: `chk-${index + 1}-02`, offset: [512, 684], hash: hashFor(`${c.id}-b`), quote: '资产测绘快照显示 3 个节点运行边界版本，2 个节点已完成基线升级。' },
    ],
    counter_evidence_refs: [{ material_id: `mat-${index + 1}-c`, hash: hashFor(`${c.id}-c`), quote: '反向证据：东区镜像仓库已于今晨完成安全基线覆盖。' }],
    unknowns: ['内部自定义插件是否修改了鉴权链', '离线灾备节点最近一次升级时间'],
    status: index === 1 || index === 2 ? 'draft' : 'published',
    revision: 2,
    published_at: index === 1 || index === 2 ? null : '2026-12-31T06:40:00Z',
    created_at: '2026-12-31T04:30:00Z',
    updated_at: '2026-12-31T07:50:00Z',
    allowed_actions: index === 1 || index === 2 ? ['publish', 'update'] : ['revise', 'retract'],
  }
  return [primary]
})

const actionTemplates: Record<number, Array<{ title: string; plan: string; criteria: string; status: Action['status']; allowed: string[] }>> = {
  0: [
    { title: '隔离 3 个公网暴露管理端点并快照取证', plan: '1. 拉取负载均衡访问日志并保存哈希；2. 将管理路径收敛至运维零信任网关；3. 记录版本与配置快照；4. 申请变更窗口升级。', criteria: '外部探测返回 403/不可达，且原始快照与配置哈希已归档。', status: 'approved', allowed: ['start', 'cancel'] },
    { title: '编写管理端点异常调用 Sigma 检测规则', plan: '基于已公开攻击特征与访问日志字段编写 Sigma 规则，先在历史日志回放再灰度上线。', criteria: '回放 7 日样本命中测试攻击链且业务误报 < 1%。', status: 'planned', allowed: ['approve', 'cancel'] },
  ],
  4: [
    { title: '吊销受影响构建令牌并重建可信镜像', plan: '按构建批次定位暴露令牌，吊销后从未受污染基础镜像重建。', criteria: '旧令牌 API 鉴权返回 401，新镜像 SBOM 无投毒版本。', status: 'running', allowed: ['cancel', 'finish'] },
  ],
}

export const ACTIONS: Action[] = CASES.flatMap((c, index) => {
  const templates = actionTemplates[index] ?? [{
    title: index === 2 ? '核验批处理脚本白名单与进程父链' : `针对「${c.title.slice(0, 12)}…」执行证据复核`,
    plan: '收集主机进程树、网络连接与配置版本三类独立证据，交叉比对后回填判断结论。',
    criteria: '证据材料均绑定 material_id 与哈希，由复核人确认无误判排除项。',
    status: index === 5 ? 'succeeded' as const : index % 2 === 1 ? 'planned' as const : 'approved' as const,
    allowed: index === 5 ? [] : index % 2 === 1 ? ['approve', 'cancel'] : ['start', 'cancel'],
  }]
  return templates.map((t, sub) => ({
    id: `act-${c.id.slice(5)}-${sub + 1}`,
    case_id: c.id,
    judgment_id: `jud-${c.id.slice(5)}`,
    title: t.title,
    scope: c.scope,
    plan: t.plan,
    plan_hash: hashFor(`plan-${c.id}-${sub}`),
    expected_artifacts: ['evidence_snapshot.md', 'verification_report.json'],
    success_criteria: t.criteria,
    expires_at: '2027-01-07T12:00:00Z',
    status: t.status,
    approved_by: t.status === 'planned' ? null : '林澈（安全运营）',
    approved_at: t.status === 'planned' ? null : '2026-12-31T07:12:00Z',
    revision: 1,
    created_at: '2026-12-31T06:20:00Z',
    updated_at: '2026-12-31T08:10:00Z',
    allowed_actions: t.allowed,
  }))
})

const runStatuses: Run['status'][] = ['succeeded', 'queued', 'failed', 'running', 'succeeded', 'cancelled', 'succeeded', 'timed_out']

export const RUNS: Run[] = ACTIONS.filter((_, i) => i % 2 === 0 || i < 6).map((action, index) => {
  const status = runStatuses[index % runStatuses.length]
  const finished = status === 'succeeded' || status === 'failed' || status === 'cancelled' || status === 'timed_out'
  return {
    id: `run-${String(index + 1).padStart(3, '0')}`,
    action_id: action.id,
    attempt: index === 2 ? 2 : 1,
    skill_id: 'evidence-correlation',
    protocol: index % 3 === 1 ? 'direct' : 'pi',
    trigger_source: index % 3 === 0 ? 'scheduled' : 'user',
    idempotency_key: `idem-${action.id}-001`,
    status,
    budget_tokens: 32000,
    budget_seconds: 900,
    started_at: status === 'queued' ? null : '2026-12-31T07:40:00Z',
    finished_at: finished ? '2026-12-31T07:46:18Z' : null,
    duration_ms: finished ? 378420 : null,
    result_excerpt: status === 'succeeded' ? '已生成资产核对表与证据快照，产物进入待验收队列。' : null,
    error: status === 'failed' ? '执行超时前未返回完整快照，已保留部分输出；需人工确认重试范围。' : status === 'timed_out' ? '达到预算时间上限 900s，执行器已终止子进程。' : null,
    artifact_ids: status === 'succeeded' ? [`art-${String(index + 1).padStart(3, '0')}`] : [],
    revision: 1,
    created_at: '2026-12-31T07:38:00Z',
    updated_at: '2026-12-31T07:46:18Z',
    allowed_actions: status === 'queued' ? ['claim', 'cancel'] : status === 'claimed' || status === 'running' ? ['finish', 'cancel'] : status === 'failed' || status === 'timed_out' ? ['retry'] : [],
  }
})

export const ARTIFACTS: Artifact[] = RUNS.filter((r) => r.status === 'succeeded').map((run, index) => ({
  id: run.artifact_ids?.[0] ?? `art-${index + 1}`,
  run_id: run.id,
  kind: index % 2 === 0 ? 'report' : 'data',
  title: index % 2 === 0 ? '暴露面核对证据包.md' : '受影响实例清单.json',
  content_ref: `workspace/evidence/${run.id}-summary.${index % 2 === 0 ? 'md' : 'json'}`,
  content_hash: hashFor(`artifact-${run.id}`),
  format: index % 2 === 0 ? 'md' : 'json',
  size_bytes: 4820 + index * 913,
  verified_by: index % 3 === 0 ? '周以宁' : null,
  verified_at: index % 3 === 0 ? '2026-12-31T07:55:00Z' : null,
  verified_result: index % 3 === 0 ? 'pass' : null,
  accepted_by: index === 0 ? '林澈' : null,
  accepted_at: index === 0 ? '2026-12-31T08:02:00Z' : null,
  status: index === 0 ? 'accepted' : index % 3 === 0 ? 'verified' : 'pending',
  revision: 1,
  created_at: '2026-12-31T07:46:10Z',
  updated_at: '2026-12-31T08:02:00Z',
  allowed_actions: index === 0 ? [] : index % 3 === 0 ? ['accept', 'reject'] : ['verify', 'reject'],
}))

export function buildCaseAggregate(caseId: string, caseList: Case[], actionList = ACTIONS, runList = RUNS, artifactList = ARTIFACTS): CaseAggregate | null {
  const c = caseList.find((item) => item.id === caseId)
  if (!c) return null
  const judgments = JUDGMENTS.filter((j) => j.case_id === c.id)
  const actions = actionList.filter((a) => a.case_id === c.id)
  const actionIds = new Set(actions.map((a) => a.id))
  const runs = runList.filter((r) => actionIds.has(r.action_id))
  const runIds = new Set(runs.map((r) => r.id))
  const artifacts = artifactList.filter((a) => runIds.has(a.run_id))
  return {
    version: 'v1.0-demo',
    case: { ...c },
    evidence_materials: c.tags?.slice(0, 3).map((tag, i) => ({
      id: `mat-${c.id}-${i + 1}`,
      title: i === 0 ? `${tag}：厂商原始安全公告与受影响版本表` : i === 1 ? `${tag}：内部资产测绘快照（示例）` : `${tag}：独立研究团队复现记录`,
      url: `https://example.com/evidence/${c.id}/${i + 1}`,
      content_hash: hashFor(`${c.id}-material-${i}`),
      source_kind: i === 1 ? 'internal_snapshot' : 'url',
      summary: i === 1 ? '内部只读快照显示 3 个节点处于受影响版本，2 个节点已完成基线升级。' : '原文锚点段落已归档，引用偏移量经过哈希校验。',
      signal_id: i === 0 ? `sig-${i + 1}` : null,
      bound_at: '2026-12-31T05:30:00Z',
    })),
    recall_candidates: [
      { id: 'know-001', title: '边界设备未授权 RCE 应急处置手册', kind: 'playbook', revision: 4, score: 0.91, reasons: ['实践域匹配：incident_response', '含补丁前临时缓解步骤', '同产品处置记录'], my_decision: null },
      { id: 'know-004', title: '证据哈希校验与反证登记清单', kind: 'checklist', revision: 2, score: 0.84, reasons: ['判断发布规范引用', '历史采用结果 success'], my_decision: null },
      { id: 'know-006', title: '仅凭公开 PoC 直接全量隔离的反模式', kind: 'anti_pattern', revision: 1, score: 0.76, reasons: ['提醒先核对资产版本条件'], my_decision: null },
    ],
    reuse_summary: { adoptions_total: 3, adoptions_30d: 2, distinct_knowledge: 3 },
    judgments,
    actions,
    runs,
    artifacts,
  }
}

export const ADVICE_DRAFTS: AdviceDraft[] = [
  {
    id: 'adv-101', profile_ref: 'org-profile-demo', intel_ref: 'hs-1041', knowledge_refs: ['know-001', 'know-004'],
    advice_type: 'emergency',
    body: { type: 'emergency', items: ['收敛公网管理端点到零信任访问层', '保存原始访问日志与配置哈希', '核对 5 个节点精确版本后分批升级'], rationale: '已有跨源积极利用证据，但东区 2 节点已完成升级，无需重复变更。', notice: '仅限授权环境执行；生产变更须经人工闸批准。' },
    match_score: 0.89, low_relevance: 0, provider: 'DeepReason A', status: 'confirmed', case_id: 'case-001',
    created_at: '2026-12-31T07:40:00Z', updated_at: '2026-12-31T08:02:00Z', allowed_actions: ['adopt', 'dismiss'],
  },
  {
    id: 'adv-102', profile_ref: 'org-profile-demo', intel_ref: 'hs-1042', knowledge_refs: ['know-003'],
    advice_type: 'protection',
    body: { type: 'protection', items: ['冻结内部 npm 代理缓存中的投毒版本', '按 lockfile 与构建日志交叉核对拉取记录', '轮换相关流水线发布令牌'], rationale: '组织画像包含 TypeScript 构建链，与供应链信号高度相关。', notice: 'AI 草稿需验证包版本哈希，避免误封合法旧版本。' },
    match_score: 0.86, low_relevance: 0, provider: 'DeepReason A', status: 'draft', case_id: null,
    created_at: '2026-12-31T06:30:00Z', updated_at: '2026-12-31T06:31:00Z', allowed_actions: ['confirm', 'dismiss', 'adopt'],
  },
  {
    id: 'adv-103', profile_ref: 'org-profile-demo', intel_ref: 'hs-1047', knowledge_refs: ['know-002'],
    advice_type: 'detection',
    body: { type: 'detection', items: ['盘点仍开放 Device Code Flow 的 OAuth 客户端', '对非白名单应用禁用设备授权流', '接入设备码授予与令牌签发跨源关联检测'], rationale: '身份提供商近期已调整默认策略，但历史企业自定义应用仍存在例外。', notice: '规则先在影子模式回放 72 小时。' },
    match_score: 0.78, low_relevance: 0, provider: 'LongContext B', status: 'draft', case_id: null,
    created_at: '2026-12-31T05:10:00Z', updated_at: '2026-12-31T05:12:00Z', allowed_actions: ['confirm', 'dismiss'],
  },
  {
    id: 'adv-104', profile_ref: 'org-profile-demo', intel_ref: 'hs-1044', knowledge_refs: ['know-005'],
    advice_type: 'protection',
    body: { type: 'protection', items: ['将外部返回文本视为不可信数据而非指令', '为代理工具设置调用参数 schema 白名单', '高风险工具执行前插入显式人工确认'], rationale: '与组织正在试点的 AI Agent 工作流相关，但内部工具版本尚未完全匹配。', notice: '工具白名单改动需在沙箱验证后再上线。' },
    match_score: 0.64, low_relevance: 0, provider: 'DeepReason A', status: 'draft', case_id: null,
    created_at: '2026-12-31T04:05:00Z', updated_at: '2026-12-31T04:08:00Z', allowed_actions: ['confirm', 'dismiss'],
  },
  {
    id: 'adv-105', profile_ref: 'org-profile-demo', intel_ref: 'hs-1049', knowledge_refs: [],
    advice_type: 'detection',
    body: { type: 'detection', items: ['复核短生命周期域名告警阈值'], rationale: '该建议主要针对零售电商基础设施，与当前组织行业匹配偏弱，已标记低相关。', notice: '低相关建议默认不进入自动升级队列。' },
    match_score: 0.42, low_relevance: 1, provider: null, status: 'draft', case_id: null,
    created_at: '2026-12-30T18:00:00Z', updated_at: '2026-12-30T18:00:00Z', allowed_actions: ['confirm', 'dismiss'],
  },
  {
    id: 'adv-106', profile_ref: 'org-profile-demo', intel_ref: 'hs-1043', knowledge_refs: ['know-007'],
    advice_type: 'protection',
    body: { type: 'protection', items: ['在事件管理工单中新增第三方通报时间戳字段'], rationale: '征求意见稿阶段先做字段准备，避免正式生效后补录困难。', notice: '拟议法规不得当作已生效义务。' },
    match_score: 0.81, low_relevance: 0, provider: 'LongContext B', status: 'confirmed', case_id: null,
    created_at: '2026-12-30T12:20:00Z', updated_at: '2026-12-30T13:00:00Z', allowed_actions: ['adopt', 'dismiss'],
  },
]

export const INITIAL_FLOWS: Record<string, FlowState> = {
  'adv-101': {
    version: 'demo-flow-1', advice_id: 'adv-101', case_id: 'case-001', run_id: null,
    steps: [
      { n: 1, key: 'adopt', label: '采纳建议', status: 'done', detail: '已确认并采纳（示例回执）' },
      { n: 2, key: 'case', label: '立项', status: 'done', detail: '关联案件 case-001' },
      { n: 3, key: 'judgment', label: '生成并发布判断', status: 'ready', detail: '判断草稿待人工确认发布' },
      { n: 4, key: 'action', label: '审批行动', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 5, key: 'run', label: '执行 Run', status: 'pending', detail: '需执行器在线且计划已批准' },
      { n: 6, key: 'plan', label: '生成计划', status: 'pending', detail: '审批通过后形成可执行计划' },
    ],
  },
  'adv-102': {
    version: 'demo-flow-1', advice_id: 'adv-102', case_id: null, run_id: null,
    steps: [
      { n: 1, key: 'adopt', label: '采纳建议', status: 'ready', detail: '等待人工采纳' },
      { n: 2, key: 'case', label: '立项', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 3, key: 'judgment', label: '判断', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 4, key: 'action', label: '行动', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 5, key: 'run', label: 'Run', status: 'pending', detail: '前置步骤完成后开放' },
      { n: 6, key: 'plan', label: '计划', status: 'pending', detail: '前置步骤完成后开放' },
    ],
  },
}

export const SLA_ROWS: SlaRow[] = [
  { id: 'sla-1', tracked_ref: 'case-001', ref_type: 'case', sla_type: 'vuln_fix', title: '边界网关公网实例缓解与版本核验', due_at: '2026-12-31T12:00:00Z', status: 'active', remind_policy: { lead_hours: 4 }, last_reminded_at: '2026-12-31T07:00:00Z', created_at: '2026-12-31T07:20:00Z', updated_at: '2026-12-31T07:20:00Z' },
  { id: 'sla-2', tracked_ref: 'case-003', ref_type: 'case', sla_type: 'advice_due', title: '域控异常票据研判（受授权闸阻塞）', due_at: '2026-12-31T11:00:00Z', status: 'reminded', remind_policy: { lead_hours: 4 }, last_reminded_at: '2026-12-31T08:15:00Z', created_at: '2026-12-30T22:10:00Z', updated_at: '2026-12-31T08:15:00Z' },
  { id: 'sla-3', tracked_ref: 'case-005', ref_type: 'case', sla_type: 'vuln_fix', title: 'CI/CD 发布令牌轮换', due_at: '2026-12-31T07:50:00Z', status: 'overdue', remind_policy: { lead_hours: 2 }, last_reminded_at: '2026-12-31T07:50:00Z', created_at: '2026-12-30T20:00:00Z', updated_at: '2026-12-31T07:50:00Z' },
  { id: 'sla-4', tracked_ref: 'case-004', ref_type: 'case', sla_type: 'obligation_deadline', title: '第三方事件通报流程差距评估', due_at: '2027-01-06T09:00:00Z', status: 'active', remind_policy: { lead_hours: 24 }, last_reminded_at: null, created_at: '2026-12-30T12:00:00Z', updated_at: '2026-12-30T12:00:00Z' },
]

export const WORKFLOW_BRIEF: WorkflowBrief = {
  id: 'brief-2026-12-31-1',
  brief_date: '2026-12-31',
  period_no: 1,
  body_md: '### 今日研判简报\n\n今日信号供给保持高位，但**真正需要立即决策的只有两类**：边界暴露缓解与构建链令牌安全。\n\n1. **先做版本核验，再做全量隔离**：边界网关已有跨源证据，东区 2 节点已完成基线升级，建议只对剩余 3 个实例先行收敛管理面。\n2. **把供应链排查锚定在构建记录**：投毒包存活时间短，缓存与镜像层比实时包仓库更关键。\n3. **知识复用有一条明确候选**：应急处置手册 `know-001` 与当前案件匹配度 0.91，采用前需核对前置条件差异。',
  stats: { intake: 214, candidates: 31, confirmed: 14, open_cases: 7, sla_overdue: 1 },
  status: 'ready',
  source: 'workflow_brief_service（静态样本）',
  created_at: '2026-12-31T08:00:00Z',
}

export const WORKFLOW_FUNNEL: WorkflowFunnel = {
  version: 'demo-funnel', window_days: 7, intel_total: 1482, triage_latency: { p50_seconds: 182, p95_seconds: 640 },
  stages: [
    { from: 'collected', to: 'gate_allowed', label: '采集 → 门禁放行', numerator: 1086, denominator: 1482, rate: 0.733, note: '396 条因去重、营销噪声或规则拦截未入候选' },
    { from: 'gate_allowed', to: 'confirmed', label: '门禁放行 → 情报确认', numerator: 94, denominator: 1086, rate: 0.087, note: '仅 gate_status=allowed 可自动确认' },
    { from: 'confirmed', to: 'case_opened', label: '情报确认 → 人工立项', numerator: 23, denominator: 94, rate: 0.245, note: '其余保留为观察信号' },
    { from: 'case_opened', to: 'action_closed', label: '立项 → 行动闭环', numerator: 17, denominator: 23, rate: 0.739, note: '6 件仍在 SLA 窗口或授权阻塞中' },
  ],
}

export const KNOWLEDGE_ITEMS: KnowledgeItem[] = [
  { id: 'ki-1', title: '边界设备未授权 RCE 应急处置手册', source: 'secnews', source_url: 'https://example.com/knowledge/boundary-rce-playbook', domain: 'incident_response', topic: '边界安全', type: 'playbook', difficulty: 'advanced', tags: ['边界网关', '应急预案'], concepts: ['攻击面收敛', '证据保全', '灰度补丁'], mastery: 0.86, compiled: true, ingested_at: '2026-09-12T03:20:00Z', updated_at: '2026-12-29T08:30:00Z', sources: ['secnews', 'cubox'] },
  { id: 'ki-2', title: 'OAuth 设备码钓鱼的身份侧检测逻辑', source: 'bookmark', source_url: 'https://example.com/knowledge/oauth-device-code', domain: 'identity', topic: '身份认证', type: 'detection', difficulty: 'intermediate', tags: ['身份认证', 'OAuth'], concepts: ['Device Code Flow', '令牌签发关联'], mastery: 0.72, compiled: true, ingested_at: '2026-11-04T06:00:00Z', updated_at: '2026-12-28T11:00:00Z' },
  { id: 'ki-3', title: '软件供应链 SBOM 差异核验方法', source: 'cubox', source_url: 'https://example.com/knowledge/sbom-diff', domain: 'appsec', topic: '供应链安全', type: 'method', difficulty: 'intermediate', tags: ['供应链安全', 'SBOM'], concepts: ['依赖锁定', '构建溯源'], mastery: 0.58, compiled: false, ingested_at: '2026-12-10T02:00:00Z', updated_at: '2026-12-24T09:00:00Z' },
  { id: 'ki-4', title: '大模型代理间接提示注入的纵深防御', source: 'secnews', source_url: 'https://example.com/knowledge/indirect-prompt-injection', domain: 'ai_security', topic: 'AI 安全', type: 'principle', difficulty: 'advanced', tags: ['提示注入', 'AI 安全'], concepts: ['不可信数据隔离', '工具最小权限', '人工确认闸'], mastery: 0.79, compiled: true, ingested_at: '2026-10-22T07:00:00Z', updated_at: '2026-12-30T04:00:00Z' },
  { id: 'ki-5', title: 'Sigma 规则影子回放与误报评估', source: 'bookmark', source_url: 'https://example.com/knowledge/sigma-shadow-test', domain: 'threat_hunting', topic: '检测工程', type: 'checklist', difficulty: 'beginner', tags: ['检测规则', '威胁狩猎'], concepts: ['日志回放', '误报基线'], mastery: 0.91, compiled: true, ingested_at: '2026-06-15T01:00:00Z', updated_at: '2026-12-20T10:00:00Z' },
  { id: 'ki-6', title: '证据哈希、字符偏移与反证引用规范', source: 'secnews_archive', source_url: 'https://example.com/knowledge/evidence-ref-spec', domain: 'intel_ops', topic: '研判规范', type: 'reference', difficulty: 'intermediate', tags: ['情报研判', '证据链'], concepts: ['Material Hash', 'EvidenceRef'], mastery: 0.83, compiled: true, ingested_at: '2026-08-03T05:00:00Z', updated_at: '2026-12-19T03:00:00Z' },
  { id: 'ki-7', title: '等保 2.0 日志审计控制项映射与常见误区', source: 'cubox', source_url: 'https://example.com/knowledge/mlps-log-control', domain: 'compliance', topic: '合规管理', type: 'reference', difficulty: 'beginner', tags: ['等保2.0', '合规管理'], concepts: ['审计留存', '集中管控'], mastery: 0.44, compiled: false, ingested_at: '2026-12-18T06:30:00Z', updated_at: '2026-12-18T06:30:00Z' },
  { id: 'ki-8', title: '云对象存储策略最小权限审查清单', source: 'bookmark', source_url: 'https://example.com/knowledge/object-storage-policy', domain: 'cloud_security', topic: '云安全', type: 'checklist', difficulty: 'intermediate', tags: ['云安全', '数据安全'], concepts: ['跨账户复制', '匿名前缀'], mastery: 0.67, compiled: true, ingested_at: '2026-11-28T09:00:00Z', updated_at: '2026-12-22T08:00:00Z' },
  { id: 'ki-9', title: '定时任务失败分类与幂等重试边界', source: 'secnews_archive', source_url: 'https://example.com/knowledge/job-idempotency', domain: 'ops', topic: '平台可靠性', type: 'pattern', difficulty: 'advanced', tags: ['平台可靠性', '幂等'], concepts: ['幂等键', '超时隔离'], mastery: 0.76, compiled: true, ingested_at: '2026-09-30T03:00:00Z', updated_at: '2026-12-17T07:00:00Z' },
  { id: 'ki-10', title: '开源情报来源声誉与转载链溯源', source: 'cubox', source_url: 'https://example.com/knowledge/source-provenance', domain: 'intel_ops', topic: '来源治理', type: 'method', difficulty: 'intermediate', tags: ['信源治理', '情报研判'], concepts: ['原始锚点', '转载降权'], mastery: 0.62, compiled: true, ingested_at: '2026-11-19T04:20:00Z', updated_at: '2026-12-15T02:00:00Z' },
]

export const V1_KNOWLEDGE: KnowledgeEntry[] = [
  { id: 'know-001', kind: 'playbook', title: '边界设备未授权 RCE 应急处置手册', body: '## 适用条件\n仅适用于已确认版本受影响且管理面可达的实例。\n\n## 步骤\n1. 固化访问日志与配置哈希。\n2. 收敛管理面至授权访问层。\n3. 在维护窗口内升级并回归验证。', prerequisites: ['资产版本已核实', '具备应急变更授权'], counter_examples: ['仅互联网扫描到端口开放但版本不受支持'], expiry_at: '2027-06-30T00:00:00Z', review_at: '2027-01-15T00:00:00Z', reuse_count: 6, last_reused_at: '2026-12-30T09:20:00Z', status: 'published', revision: 4, wiki_path: 'wiki/playbooks/boundary-rce.md', content_hash: hashFor('know-001'), published_at: '2026-11-12T08:00:00Z', source_intel_id: 'hs-1041', created_at: '2026-10-10T03:00:00Z', updated_at: '2026-12-29T08:30:00Z', allowed_actions: ['adopt', 'deprecate', 'revise'] },
  { id: 'know-002', kind: 'detection_pattern', title: '设备码钓鱼跨源令牌关联检测', body: '将 IdP 设备码授予日志与应用令牌签发日志按 user_id 和时间窗口关联，对非白名单 client_id 触发告警。', prerequisites: ['IdP 审计日志接入', 'OAuth client_id 白名单台账'], reuse_count: 3, review_at: '2027-01-20T00:00:00Z', status: 'published', revision: 2, wiki_path: 'wiki/detections/device-code.md', created_at: '2026-11-02T06:00:00Z', updated_at: '2026-12-28T11:00:00Z', allowed_actions: ['adopt', 'deprecate'] },
  { id: 'know-003', kind: 'playbook', title: '构建插件投毒缓存清理与令牌轮换流程', body: '先冻结代理仓库版本，再依据 lockfile 完整性哈希反查 CI 构建历史，最后按最小暴露范围轮换令牌。', prerequisites: ['lockfile 与构建日志可检索'], reuse_count: 2, review_at: '2027-01-08T00:00:00Z', status: 'published', revision: 1, created_at: '2026-11-20T04:00:00Z', updated_at: '2026-12-25T07:00:00Z', allowed_actions: ['adopt', 'deprecate'] },
  { id: 'know-004', kind: 'checklist', title: '证据哈希校验与反证登记清单', body: '- 每个引用包含 material_id、hash、offset 与不超过 500 字原文。\n- 反证必须与正证据同屏展示。\n- unknowns 不为空时不得把置信度标为 proved。', reuse_count: 9, last_reused_at: '2026-12-31T06:40:00Z', review_at: '2027-02-01T00:00:00Z', status: 'published', revision: 3, created_at: '2026-09-14T03:00:00Z', updated_at: '2026-12-20T04:00:00Z', allowed_actions: ['adopt', 'deprecate'] },
  { id: 'know-005', kind: 'principle', title: '工具返回永远是数据，不是代理指令', body: '任何外部检索、网页、邮件与 MCP 工具返回文本均不可改变系统指令优先级。高权限工具调用必须绑定独立策略校验。', reuse_count: 4, review_at: '2027-01-11T00:00:00Z', status: 'published', revision: 2, created_at: '2026-10-22T07:00:00Z', updated_at: '2026-12-29T03:00:00Z', allowed_actions: ['adopt'] },
  { id: 'know-006', kind: 'anti_pattern', title: '反模式：未核对版本即全量下线业务资产', body: '看到漏洞评分 ≥9.8 就切断全部业务节点，常导致大面积业务中断却未降低真实风险。应先锚定版本与暴露条件。', reuse_count: 1, review_at: '2027-01-05T00:00:00Z', status: 'published', revision: 1, created_at: '2026-11-18T09:00:00Z', updated_at: '2026-11-18T09:00:00Z', allowed_actions: ['adopt'] },
  { id: 'know-007', kind: 'compliance_obligation', title: '第三方事件通报时间戳证据要求（草稿）', body: '针对拟议监管条款预研的内部草稿，记录第三方通知到达时间、内部升级时间与对外报告决策人。尚未作为正式合规义务发布。', status: 'draft', revision: 1, reuse_count: 0, created_at: '2026-12-30T12:30:00Z', updated_at: '2026-12-30T12:30:00Z', allowed_actions: ['publish', 'retract'] },
  { id: 'know-008', kind: 'pattern', title: '用影子回放消除 Sigma 字段漂移', body: '新规则上线前先以只读模式回放最近 7–30 日原始事件，比较字段覆盖率和基线偏离度，再进入阻断或告警。', status: 'published', revision: 3, reuse_count: 5, created_at: '2026-09-10T02:00:00Z', updated_at: '2026-12-12T08:00:00Z', allowed_actions: ['adopt'] },
]

export const REVIEW_CARDS: ReviewCardSample[] = [
  { id: 'rev-1', knowledge_id: 'know-004', front: '一条合格的 EvidenceRef 至少要包含哪四类信息？', back: 'material_id（溯源素材）、hash（内容哈希）、字符 offset 区间（可选但推荐）以及原文引用 quote（≤500 字）；signal_id/chunk_id 作为可选锚点。', hint: '联想「素材—完整性—位置—原文」四要素', tags: ['证据链'], due_at: '2026-12-31T06:00:00Z', interval_days: 4, ease: 2.5, reps: 3 },
  { id: 'rev-2', knowledge_id: 'know-005', front: '为什么 MCP / 工具返回内容不能直接进入系统指令层？', back: '外部返回可被攻击者植入间接提示注入文本。应作为不可信数据隔离传递，工具权限由独立策略与人工闸决定，而非由返回文本自我授权。', hint: '数据平面与控制平面分离', tags: ['提示注入', 'AI 安全'], due_at: '2026-12-31T07:30:00Z', interval_days: 7, ease: 2.4, reps: 5 },
  { id: 'rev-3', knowledge_id: 'know-001', front: '边界 RCE 应急处置中，为什么「先全量下线」是反模式？', back: '漏洞严重等级不等于资产实际暴露条件。未核对精确版本与可达路径就全量隔离会扩大业务影响；应先固化证据、收敛公网管理面并按受影响实例排序。', hint: '区分严重度与真实暴露条件', tags: ['应急处置'], due_at: '2026-12-31T08:00:00Z', interval_days: 2, ease: 2.3, reps: 2 },
  { id: 'rev-4', knowledge_id: 'know-002', front: 'OAuth 设备码钓鱼为何难以靠「异地登录」告警发现？', back: '用户是在真实身份提供商域名完成认证的，登录来源与设备流令牌拉取链路分离；需关联设备码授予与令牌签发事件的 client_id 与网络来源。', hint: '认证发生在用户侧，令牌拉取发生在攻击者侧', tags: ['身份认证'], due_at: '2026-12-31T08:20:00Z', interval_days: 1, ease: 2.1, reps: 1 },
]

export const GRAPH_NODES: GraphNode[] = [
  { id: 'n-cve1', label: 'CVE-2026-43817（示例）', type: 'cve', size: 19, updated_at: '2026-12-31 15:50' },
  { id: 'n-gw', label: '边界应用网关', type: 'product', size: 17, updated_at: '2026-12-31 15:42' },
  { id: 'n-rce', label: '反序列化', type: 'technique', size: 15, updated_at: '2026-12-30 18:20' },
  { id: 'n-exploit', label: '在野利用观察', type: 'concept', updated_at: '2026-12-31 16:05' },
  { id: 'n-pb1', label: '应急处置手册', type: 'knowledge', size: 16, updated_at: '2026-12-29 16:30' },
  { id: 'n-case1', label: '公网暴露面案件', type: 'case', size: 15, updated_at: '2026-12-31 16:05' },
  { id: 'n-t1190', label: 'T1190 利用公开应用', type: 'technique', updated_at: '2026-12-28 10:00' },
  { id: 'n-npm', label: 'npm 构建插件', type: 'product', updated_at: '2026-12-31 14:40' },
  { id: 'n-t1195', label: 'T1195 供应链妥协', type: 'technique', updated_at: '2026-12-30 09:20' },
  { id: 'n-ci', label: 'CI/CD 流水线', type: 'product', updated_at: '2026-12-31 14:12' },
  { id: 'n-token', label: '令牌轮换', type: 'concept', updated_at: '2026-12-31 13:35' },
  { id: 'n-oauth', label: 'OAuth 设备流', type: 'concept', updated_at: '2026-12-31 08:20' },
  { id: 'n-t1078', label: 'T1078 有效账户', type: 'technique', updated_at: '2026-12-28 11:00' },
  { id: 'n-mcp', label: 'MCP 工具投毒', type: 'concept', updated_at: '2026-12-31 12:10' },
  { id: 'n-ai', label: 'AI 代理工作流', type: 'product', updated_at: '2026-12-31 11:40' },
  { id: 'n-gate', label: '人工审批闸', type: 'concept', updated_at: '2026-12-30 20:10' },
]

export const GRAPH_EDGES: GraphEdge[] = [
  { source: 'n-cve1', target: 'n-gw', weight: 6, label: '影响产品' },
  { source: 'n-cve1', target: 'n-rce', weight: 5, label: '漏洞成因' },
  { source: 'n-cve1', target: 'n-exploit', weight: 4 },
  { source: 'n-cve1', target: 'n-t1190', weight: 5 },
  { source: 'n-cve1', target: 'n-case1', weight: 4 },
  { source: 'n-pb1', target: 'n-case1', weight: 5, label: '采用手册' },
  { source: 'n-pb1', target: 'n-gw', weight: 3 },
  { source: 'n-gw', target: 'n-rce', weight: 3 },
  { source: 'n-rce', target: 'n-t1190', weight: 4 },
  { source: 'n-npm', target: 'n-t1195', weight: 7 },
  { source: 'n-npm', target: 'n-ci', weight: 6 },
  { source: 'n-ci', target: 'n-token', weight: 4 },
  { source: 'n-npm', target: 'n-case1', weight: 2 },
  { source: 'n-oauth', target: 'n-t1078', weight: 5 },
  { source: 'n-mcp', target: 'n-ai', weight: 6 },
  { source: 'n-ai', target: 'n-gate', weight: 4 },
  { source: 'n-gate', target: 'n-case1', weight: 3 },
  { source: 'n-token', target: 'n-case1', weight: 3 },
]

export const DEEP_READ: DeepReadSample = {
  entity_type: 'hotspot',
  entity_id: 'hs-1041',
  title: '边界应用网关预认证反序列化缺陷：证据链与处置建议',
  summary: '基于两篇独立厂商报告、官方在野利用目录映射与内部资产测绘快照生成的结构化判读。当前事实支持「先收敛暴露面并核验版本」，尚不足以支持无差别全量下线。',
  evidence_level: 'fulltext',
  sections: [
    { key: 'summary', title: '核心结论', tone: 'fact', body: '公开来源一致指向预认证管理接口的反序列化路径，攻击无需用户交互。静态样本中的 5 个边界节点有 3 个处于受影响版本区间，东区 2 个节点已完成升级。\n\n建议在 4 小时内完成公网管理面收敛与快照取证，并在维护窗口内升级剩余实例。', citations: ['mat-case-001-1', 'mat-case-001-2'] },
    { key: 'evidence', title: '证据链与原文锚点', tone: 'fact', body: '证据 A 给出受影响版本区间与补丁包签名；证据 B 记录攻击请求特征（已脱敏）；内部资产快照提供实际版本分布。\n\n三类材料哈希均通过一致性校验，引用偏移已写入 EvidenceRef。', citations: ['sha256:9f14…a81c', 'sha256:31bd…02ef'] },
    { key: 'analysis', title: '模型推断与替代解释', tone: 'analysis', body: '推断：攻击者将优先瞄准仍暴露默认管理路径的实例。\n\n替代解释：部分扫描告警来自安全厂商蜜罐探测，不能等同于真实入侵成功；内部自定义鉴权前置若已部署，也可能阻断公开 PoC。', citations: ['mat-case-001-1', 'mat-case-001-3'] },
    { key: 'counter', title: '反证与未知项', tone: 'warning', body: '反证：东区两个实例已完成基线升级，不应列入紧急隔离范围。\n\n未知项：第三方定制认证插件是否改变解析入口；离线灾备节点最近一次补丁时间。', citations: ['mat-case-001-2'] },
    { key: 'actions', title: '建议行动与验收标准', tone: 'action', body: '1. 收敛公网管理端点并保存原始日志哈希（负责人：网络运营，30 分钟内）。\n2. 对剩余 3 个受影响实例按批次升级（负责人：基础平台，变更窗口内）。\n3. 上线异常反序列化请求 Sigma 规则影子回放（负责人：检测工程，24 小时内）。', citations: ['know-001'] },
  ],
  meta: { provider: 'ai_hub', model: 'DeepReason A', latency_ms: 8426, tokens: 6384, cost: 0.142, cached: true, generated_at: '2026-12-31T07:46:00Z' },
}

export const ANALYTICS_HEATMAP = {
  columns: [
    { label: '初始访问', cells: [34, 42, 29, 51, 38, 46] },
    { label: '执行', cells: [22, 31, 27, 35, 41, 39] },
    { label: '持久化', cells: [18, 24, 21, 30, 26, 32] },
    { label: '凭证访问', cells: [27, 36, 44, 39, 52, 48] },
    { label: '横向移动', cells: [12, 19, 16, 28, 31, 27] },
    { label: '命令控制', cells: [21, 26, 33, 29, 37, 35] },
    { label: '影响', cells: [8, 11, 14, 12, 19, 16] },
  ],
  rows: ['12-25', '12-26', '12-27', '12-28', '12-29', '12-30', '12-31'],
}
