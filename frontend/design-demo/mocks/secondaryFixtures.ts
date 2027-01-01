export interface RejectionLogItem {
  id: string
  title: string
  source: string
  rule: string
  stage: 'L0' | 'L1' | 'L2'
  reason: string
  rejected_at: string
  replayable: boolean
}

export interface DeadLetterItem {
  id: string
  url: string
  source: string
  stage: string
  error_code: string
  attempts: number
  first_failed_at: string
  last_failed_at: string
}

export interface TokenLedgerItem {
  id: string
  scope: string
  used_tokens: number
  budget_tokens: number
  cost_cny: number
  window: string
  status: string
}

export interface CveRow {
  id: string
  product: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  cvss: number
  epss: number
  kev: boolean
  published_at: string
  status: string
}

export interface ComplianceRow {
  control_id: string
  title: string
  coverage: 'compliant' | 'partial' | 'gap' | 'na'
  evidence_count: number
  owner: string
  note: string
}

export interface EventCandidate {
  id: string
  event_type: string
  technique_id: string
  technique_name: string
  title: string
  confidence: number
  source: string
  status: 'pending' | 'approved' | 'rejected'
  reject_reason?: string
  created_at: string
}

export interface ReportIssue {
  id: string
  period: 'daily' | 'weekly' | 'monthly'
  title: string
  date_label: string
  summary: string
  highlights: string[]
  metrics: { intake: number; confirmed: number; closed_cases: number; adoption: number }
  status: string
}

export interface ContentDraft {
  id: string
  title: string
  type: string
  updated_at: string
  status: 'draft' | 'review' | 'scheduled'
  body: string
}

export interface AuditLogRow {
  id: string
  time: string
  actor: string
  action: string
  target: string
  result: string
  ip_ref: string
}

export interface DirtyDataRow {
  id: string
  category: string
  count: number
  sample_ref: string
  risk: '低' | '中' | '高'
  suggested_action: string
}

export interface OpsRunLedgerItem {
  id: string
  job: string
  started_at: string
  duration_ms: number
  status: 'succeeded' | 'failed' | 'partial'
  detail: string
}

export interface DashboardExtras {
  rejections: RejectionLogItem[]
  deadLetters: DeadLetterItem[]
  tokenLedger: TokenLedgerItem[]
  cveList: CveRow[]
  complianceByFramework: Record<string, ComplianceRow[]>
  eventCandidates: EventCandidate[]
  reportIssues: ReportIssue[]
  contentDrafts: ContentDraft[]
  auditLogs: AuditLogRow[]
  dirtyData: DirtyDataRow[]
  opsRuns: OpsRunLedgerItem[]
  fulltextSections: Array<{ title: string; body: string; anchor: string }>
  pipelineStages: Array<{ key: string; label: string; count: number; rate: number; avg_ms: number; note: string }>
}

export const DASHBOARD_EXTRAS: DashboardExtras = {
  rejections: [
    { id: 'rj-01', title: '某品牌路由器漏洞「震惊全网」营销转载', source: '自媒体聚合站 A', rule: '标题党与无正文聚合页降权', stage: 'L1', reason: '无原始公告链接，正文仅 183 字且含 4 处推广跳转', rejected_at: '2026-12-31T08:14:00Z', replayable: true },
    { id: 'rj-02', title: '安全产品年度促销优惠合集', source: '商业资讯 RSS', rule: '非安全营销软文过滤', stage: 'L1', reason: '营销意图得分 0.92，无漏洞/威胁事实增量', rejected_at: '2026-12-31T08:05:00Z', replayable: true },
    { id: 'rj-03', title: '重复 CVE-2026-43817 社区快讯', source: '社区聚合源 C', rule: 'URL 主键去重与规范域归一', stage: 'L0', reason: '规范化 URL 与批次 #4820 已入库条目一致', rejected_at: '2026-12-31T07:58:00Z', replayable: false },
    { id: 'rj-04', title: '转载：边界网关补丁延迟说明（无署名）', source: '资讯镜像站 B', rule: '仅转载无新增事实降权', stage: 'L1', reason: '与厂商原文相似度 0.97，未提供新增版本信息', rejected_at: '2026-12-31T07:44:00Z', replayable: true },
    { id: 'rj-05', title: '含内网 IP 与内部主机名的排障帖', source: '公开论坛', rule: '内网地址与未公开 IOC 防误发', stage: 'L0', reason: '正文包含未脱敏内部网段与域账号命名规则，转人工复核', rejected_at: '2026-12-31T07:31:00Z', replayable: false },
    { id: 'rj-06', title: 'AI 安全课程付费推广软文', source: '博客园转载', rule: '非安全营销软文过滤', stage: 'L1', reason: '课程导购文本占比 78%，无技术验证细节', rejected_at: '2026-12-31T06:52:00Z', replayable: true },
  ],
  deadLetters: [
    { id: 'dl-01', url: 'https://example.com/blog/research-post-42', source: '先知社区', stage: 'fulltext_extract', error_code: 'SELECTOR_EMPTY_09', attempts: 3, first_failed_at: '2026-12-31T05:40:00Z', last_failed_at: '2026-12-31T07:40:00Z' },
    { id: 'dl-02', url: 'https://example.com/reports/pdf-brief-18', source: '安全研究简报 PDF', stage: 'pdf_parse', error_code: 'PDF_ENCRYPTED_03', attempts: 2, first_failed_at: '2026-12-31T06:12:00Z', last_failed_at: '2026-12-31T07:12:00Z' },
    { id: 'dl-03', url: 'https://example.com/api/advisory/8821', source: '厂商 API 适配器', stage: 'http_fetch', error_code: 'UPSTREAM_502_RETRY_EXHAUSTED', attempts: 5, first_failed_at: '2026-12-31T04:30:00Z', last_failed_at: '2026-12-31T06:45:00Z' },
    { id: 'dl-04', url: 'https://example.com/thread/forum-post-991', source: '安全论坛', stage: 'quality_l1', error_code: 'ADAPTER_SCHEMA_CHANGED', attempts: 3, first_failed_at: '2026-12-30T21:15:00Z', last_failed_at: '2026-12-31T06:15:00Z' },
  ],
  tokenLedger: [
    { id: 'tk-1', scope: 'deep_read · DeepReason A', used_tokens: 184620, budget_tokens: 260000, cost_cny: 11.42, window: '今日 00:00–16:30', status: 'healthy' },
    { id: 'tk-2', scope: 'classify · FastClassify C', used_tokens: 96240, budget_tokens: 140000, cost_cny: 2.18, window: '今日 00:00–16:30', status: 'healthy' },
    { id: 'tk-3', scope: 'extract · Extract D', used_tokens: 51480, budget_tokens: 60000, cost_cny: 3.64, window: '今日 00:00–16:30', status: 'warning' },
    { id: 'tk-4', scope: 'judgment_draft · DeepReason A', used_tokens: 32840, budget_tokens: 90000, cost_cny: 2.06, window: '今日 00:00–16:30', status: 'healthy' },
  ],
  cveList: [
    { id: 'CVE-2026-43817', product: 'EdgeGateway 7.x 管理端', severity: 'critical', cvss: 9.8, epss: 0.876, kev: true, published_at: '2026-12-30T18:00:00Z', status: '活跃利用样本' },
    { id: 'CVE-2026-44102', product: 'HyperVisor Manager 4.2', severity: 'critical', cvss: 9.1, epss: 0.642, kev: false, published_at: '2026-12-31T01:20:00Z', status: '补丁已发布' },
    { id: 'CVE-2026-41987', product: 'KubeAdmission Plus', severity: 'high', cvss: 8.2, epss: 0.318, kev: false, published_at: '2026-12-30T12:40:00Z', status: '配置可缓解' },
    { id: 'CVE-2026-40915', product: 'MailGateway Parser', severity: 'high', cvss: 8.6, epss: 0.294, kev: false, published_at: '2026-12-29T20:10:00Z', status: 'PoC 公开样本' },
    { id: 'CVE-2026-39844', product: 'OAuth Broker 2.8', severity: 'medium', cvss: 6.8, epss: 0.142, kev: false, published_at: '2026-12-29T08:05:00Z', status: '配置基线核查' },
    { id: 'CVE-2026-38219', product: 'ImageMagick Fork', severity: 'medium', cvss: 6.5, epss: 0.094, kev: false, published_at: '2026-12-28T15:30:00Z', status: '依赖升级建议' },
  ],
  complianceByFramework: {
    '等保 2.0 三级': [
      { control_id: '8.1.4.1', title: '安全审计：审计记录覆盖关键用户行为与安全事件', coverage: 'compliant', evidence_count: 7, owner: '平台运维组', note: '集中日志平台留存 185 天，覆盖 23 类核心系统' },
      { control_id: '8.1.3.2', title: '访问控制：远程管理采用加密通道并限制来源地址', coverage: 'partial', evidence_count: 5, owner: '网络运营组', note: '3 台边界设备管理口仍允许公网直连，已立项整改' },
      { control_id: '8.1.5.4', title: '恶意代码防范：边界与主机防护规则库及时更新', coverage: 'compliant', evidence_count: 11, owner: '安全运营组', note: '自动更新成功率 99.1%，滞后节点有告警闭环' },
      { control_id: '8.1.10.2', title: '供应链管理：外包服务商安全事件通报时限明确', coverage: 'gap', evidence_count: 2, owner: '采购与法务', note: '部分存量合同未写明 4 小时通报条款' },
      { control_id: '8.1.9.3', title: '应急预案：定期开展跨部门实战化演练并留存记录', coverage: 'compliant', evidence_count: 6, owner: '应急指挥组', note: '最近一次桌面+实操演练于 2026-12-12 完成' },
    ],
    'ISO/IEC 27001': [
      { control_id: 'A.5.24', title: '信息安全事件管理规划与准备', coverage: 'compliant', evidence_count: 8, owner: 'CISO 办公室', note: '事件分级手册与 RACI 已年度复审' },
      { control_id: 'A.5.25', title: '信息安全事件评估与决策', coverage: 'compliant', evidence_count: 4, owner: '安全运营组', note: '判断发布与证据哈希引用链可追溯' },
      { control_id: 'A.8.19', title: '信息安全的软件开发与外包获取控制', coverage: 'partial', evidence_count: 3, owner: '研发效能组', note: 'SBOM 自动采集覆盖 78.6% 活跃仓库' },
      { control_id: 'A.8.8', title: '技术漏洞管理：识别、评估与修复闭环', coverage: 'partial', evidence_count: 9, owner: '漏洞管理组', note: 'P1 修复及时率 91.3%，仍有 1 条超 SLA' },
      { control_id: 'A.5.19', title: '供应商关系中的信息安全', coverage: 'gap', evidence_count: 2, owner: '采购与法务', note: '供应链第三方通报证据字段待上线' },
    ],
    '金融数据安全对标': [
      { control_id: 'FIN-DS-07', title: '数据分级分类与敏感字段目录维护', coverage: 'compliant', evidence_count: 12, owner: '数据治理组', note: '核心库表分类标签覆盖率 94.2%' },
      { control_id: 'FIN-DS-12', title: '第三方数据共享审批与水印溯源', coverage: 'partial', evidence_count: 5, owner: '数据安全组', note: '离线文件外发审批已接入，API 共享台账待补齐' },
      { control_id: 'FIN-DS-18', title: '安全事件报告与监管沟通证据留存', coverage: 'gap', evidence_count: 1, owner: '合规科技组', note: '拟议新规时间戳字段处于预研草稿状态' },
    ],
  },
  eventCandidates: [
    { id: 'ev-01', event_type: 'supply_chain', technique_id: 'T1195.002', technique_name: 'Compromise Software Supply Chain', title: 'npm 构建插件 postinstall 阶段外传 CI 环境变量', confidence: 0.94, source: 'GitHub Security Lab', status: 'pending', created_at: '2026-12-31T06:40:00Z' },
    { id: 'ev-02', event_type: 'credential_access', technique_id: 'T1528', technique_name: 'Steal Application Access Token', title: '构建流水线发布令牌在镜像层历史中被提取', confidence: 0.88, source: 'CI/CD 异常监测', status: 'pending', created_at: '2026-12-31T06:10:00Z' },
    { id: 'ev-03', event_type: 'credential_access', technique_id: 'T1078', technique_name: 'Valid Accounts', title: '设备码流程签发令牌后出现异常 IP 段资源访问', confidence: 0.79, source: 'IdP 审计关联', status: 'pending', created_at: '2026-12-31T05:45:00Z' },
    { id: 'ev-04', event_type: 'execution', technique_id: 'T1059.007', technique_name: 'JavaScript', title: '构建脚本动态加载混淆 JS 并连接短域名', confidence: 0.91, source: 'EDR 行为遥测', status: 'pending', created_at: '2026-12-31T05:20:00Z' },
    { id: 'ev-05', event_type: 'persistence', technique_id: 'T1053.005', technique_name: 'Scheduled Task', title: '域管批处理窗口内创建计划任务（疑似运维脚本）', confidence: 0.56, source: '主机日志', status: 'pending', created_at: '2026-12-31T04:50:00Z' },
    { id: 'ev-06', event_type: 'command_control', technique_id: 'T1071.001', technique_name: 'Web Protocols', title: '样本回连心跳周期 173 秒伴小体积加密负载', confidence: 0.84, source: 'NDR 流量分析', status: 'pending', created_at: '2026-12-31T03:30:00Z' },
    { id: 'ev-07', event_type: 'supply_chain', technique_id: 'T1195.001', technique_name: 'Compromise Software Dependencies', title: '依赖代理缓存命中已撤回包版本', confidence: 0.97, source: '包仓库审计', status: 'approved', created_at: '2026-12-30T23:10:00Z' },
    { id: 'ev-08', event_type: 'defense_evasion', technique_id: 'T1550.002', technique_name: 'Pass the Hash', title: '服务账户哈希直接认证事件（待排除备份软件）', confidence: 0.63, source: '域控日志', status: 'rejected', reject_reason: '确认为已登记的备份客户端指纹', created_at: '2026-12-30T21:00:00Z' },
  ],
  reportIssues: [
    { id: 'rp-d-1231', period: 'daily', title: '安全运营日报 · 12 月 31 日', date_label: '2026-12-31 16:30', summary: '今日完成采集 214 条，门禁放行后确认 14 条高价值情报；新增 2 个 P0/P1 行动立项，1 项历史 SLA 出现逾期。', highlights: ['边界网关公网实例已完成管理面收敛方案确认', 'npm 构建链排查覆盖 42 个活跃仓库，发现 3 条受影响构建记录', '域控异常票据研判因等待变更白名单授权而阻塞'], metrics: { intake: 214, confirmed: 14, closed_cases: 3, adoption: 2 }, status: 'published' },
    { id: 'rp-d-1230', period: 'daily', title: '安全运营日报 · 12 月 30 日', date_label: '2026-12-30 18:00', summary: '供应链投毒预警占据今日主线，跨源印证后平均研判耗时降至 18.4 分钟。', highlights: ['完成 OAuth 设备流资产盘点', '更新应急处置手册 know-001 至 r4'], metrics: { intake: 189, confirmed: 13, closed_cases: 5, adoption: 4 }, status: 'published' },
    { id: 'rp-d-1229', period: 'daily', title: '安全运营日报 · 12 月 29 日', date_label: '2026-12-29 18:00', summary: 'AI 代理间接提示注入研究增多，安全测试组启动内部沙箱复现。', highlights: ['沙箱禁用未审批工具后复现链中断', '完成 4 条 Sigma 规则历史回放'], metrics: { intake: 176, confirmed: 11, closed_cases: 4, adoption: 1 }, status: 'published' },
    { id: 'rp-w-52', period: 'weekly', title: '威胁情报与行动周报 · 第 52 周', date_label: '2026-12-28 — 2026-12-31', summary: '本周门禁放行率稳定在 73.3%，供应链与身份认证两类信号转化立项比例最高。', highlights: ['共处置 23 个立项案件，闭环 17 个（73.9%）', '知识复用带来 6 次明确采纳决策，2 次直接缩短处置路径', '7 日告警噪声较上周下降 14.6%'], metrics: { intake: 1264, confirmed: 94, closed_cases: 17, adoption: 6 }, status: 'published' },
    { id: 'rp-w-51', period: 'weekly', title: '威胁情报与行动周报 · 第 51 周', date_label: '2026-12-21 — 2026-12-27', summary: '云对象存储策略类情报占比上升，跨账号复制策略基线完成首轮全量核查。', highlights: ['清理 3 个非必要跨账号复制信任', '发布 2 篇云安全 checklist'], metrics: { intake: 1182, confirmed: 81, closed_cases: 15, adoption: 3 }, status: 'published' },
    { id: 'rp-m-12', period: 'monthly', title: '安全知识运营月报 · 2026 年 12 月', date_label: '2026-12-01 — 2026-12-31', summary: '月度知识库新增发布 76 条原则/剧本/清单，情报到行动的追溯证据链覆盖率达 86.2%。', highlights: ['K1：21.6% 的已确认情报在一周内沉淀为可检索知识', 'K2：78.4% 已完成 Run 具备完整产物与验收回执', 'K3：知识采用记录 31 次，成功反馈占比 67.7%'], metrics: { intake: 5318, confirmed: 412, closed_cases: 68, adoption: 31 }, status: 'published' },
  ],
  contentDrafts: [
    { id: 'cd-1', title: '给 SOC 新人的边界 RCE 快速研判清单', type: '实战清单', updated_at: '2026-12-31T06:30:00Z', status: 'draft', body: '## 先看什么\n先核对受影响精确版本、管理面暴露路径和是否已有跨源积极利用证据。' },
    { id: 'cd-2', title: '12 月供应链投毒复盘：缓存比下架更慢', type: '复盘文章', updated_at: '2026-12-30T14:20:00Z', status: 'review', body: '包仓库下架不代表企业内部代理缓存与镜像层已清除。本文整理三层缓存排查方法。' },
    { id: 'cd-3', title: 'ATT&CK T1078 有效账户狩猎手册', type: '知识卡片集', updated_at: '2026-12-28T09:15:00Z', status: 'scheduled', body: '围绕身份源、令牌签发与资源访问三侧日志构建可解释的关联规则。' },
  ],
  auditLogs: [
    { id: 'au-1', time: '2026-12-31T08:24:12Z', actor: 'lin.che', action: 'judgment.publish', target: 'jud-001', result: '允许 · 证据 3/3 哈希一致', ip_ref: '10.20.4.*' },
    { id: 'au-2', time: '2026-12-31T08:19:44Z', actor: 'zhou.yn', action: 'artifact.accept', target: 'art-001', result: '允许 · 验收通过', ip_ref: '10.20.7.*' },
    { id: 'au-3', time: '2026-12-31T08:11:03Z', actor: 'agent.pi-session', action: 'tool.execute', target: 'shell.run', result: '拒绝 · AGENT_ENGINE_TOOLS=none', ip_ref: '127.0.0.*' },
    { id: 'au-4', time: '2026-12-31T08:04:51Z', actor: 'system.scheduler', action: 'candidate.auto_confirm', target: 'ic-03', result: '拒绝 · gate_status=pending', ip: '', ip_ref: 'internal' } as unknown as AuditLogRow,
    { id: 'au-5', time: '2026-12-31T07:52:18Z', actor: 'settings.admin', action: 'feature_gate.update', target: 'info_filter', result: '允许 · 写入配置并标记重启提示', ip_ref: '10.20.1.*' },
  ],
  dirtyData: [
    { id: 'dd-1', category: '孤儿溯源素材（case 已归档超 180 天）', count: 142, sample_ref: 'material_id=mat-88c1…', risk: '低', suggested_action: '仅迁移冷存索引，不删除原始哈希' },
    { id: 'dd-2', category: 'URL 规范化后重复但主键未合并',  count: 37, sample_ref: 'utm_source 参数残留', risk: '中', suggested_action: '生成合并预览，保留最早入库时间' },
    { id: 'dd-3', category: 'concept 名称空串或纯标点', count: 19, sample_ref: 'concept.slug=""', risk: '低', suggested_action: '软归档异常概念并解除无效边' },
    { id: 'dd-4', category: '失败任务缺少结构化 error_code', count: 6, sample_ref: 'ops_runs.error 为自由文本', risk: '中', suggested_action: '补充 code 映射，不改写原始 error 字段' },
  ],
  opsRuns: [
    { id: 'ops-9201', job: 'run_auto_execute_tick', started_at: '2026-12-31T08:20:00Z', duration_ms: 350, status: 'succeeded', detail: '扫描 queued 2 条；1 条 plan 未批准跳过，0 真实派发' },
    { id: 'ops-9200', job: 'intel_extraction_job', started_at: '2026-12-31T08:10:00Z', duration_ms: 945, status: 'failed', detail: '锚点抓取超时 2 条；失败项保持 error 未确认' },
    { id: 'ops-9199', job: 'knowledge_publish_tick', started_at: '2026-12-31T08:00:00Z', duration_ms: 8910, status: 'succeeded', detail: '发布 draft→published 3 条，保留修订快照' },
    { id: 'ops-9198', job: 'collect_run_once', started_at: '2026-12-31T07:45:00Z', duration_ms: 31020, status: 'partial', detail: '36/38 源成功；NVD 限流、先知选择器空结果已入死信' },
  ],
  fulltextSections: [
    { title: '一、原始通报背景', anchor: 'sec-bg', body: '厂商安全响应中心于协调披露窗口后发布正式安全公告，确认其边界应用网关产品的身份认证前置解析模块在处理特定编码请求体时存在类型混淆。公告指出，无需有效会话即可触达该解析入口。\n\n公告附录列出了受影响主版本与精确补丁构建号，并特别说明部分早期长期支持分支不在默认自动升级通道内。这与单纯依赖“主版本大于某值即安全”的判断口径存在差异。' },
    { title: '二、公开验证细节与攻击条件', anchor: 'sec-condition', body: '两份独立研究报告复现了请求链：攻击载荷首先经公开转发端口抵达管理路由，随后触发内部对象反序列化。复现环境要求目标实例启用了默认管理扩展，且反向代理未对特定请求方法做额外限制。\n\n值得注意的是，其中一家研究团队指出，在开启严格请求体签名验证后，原始 PoC 失效。这为临时缓解提供了比直接断网更细粒度的选项。' },
    { title: '三、与本组织资产条件的映射', anchor: 'sec-map', body: '将内部 CMDB 与运行时版本指纹交叉比对后，5 个公网边界节点中有 3 个构建号低于厂商修复版本，另外 2 个已在昨日夜间维护窗口完成升级。剩余 3 个节点中，有 1 个启用了自定义前置插件，其实际拦截效果尚未经攻击样本回放验证。\n\n因此，本次判断把“构建号受影响 + 公网管理路径可达”作为一级筛选条件，把“自定义插件防护有效性”列为待验证未知项，而不是默认假设已免疫。' },
  ],
  pipelineStages: [
    { key: 'ingest', label: '导入采集', count: 1482, rate: 100, avg_ms: 840, note: '去重后候选 URL 总数' },
    { key: 'process', label: '全文与实体处理', count: 1086, rate: 73.3, avg_ms: 1860, note: 'L0–L2 门禁放行并抽取实体' },
    { key: 'compile', label: '编译入库', count: 214, rate: 19.7, avg_ms: 3420, note: '进入知识候选与编译队列' },
    { key: 'publish', label: '审核发布', count: 76, rate: 35.5, avg_ms: 1240, note: '已发布 v1 知识版本' },
    { key: 'compound', label: '采用复利', count: 31, rate: 40.8, avg_ms: 260, note: '30 日内明确采用决策' },
  ],
}
