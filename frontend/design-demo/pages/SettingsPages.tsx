import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button, RouterButton } from '../components/ui/Actions'
import { Checkbox, SearchInput, SegmentedControl, SelectField, Switch, TextAreaField, TextField } from '../components/ui/Inputs'
import { Badge, Divider, Progress, StatusBadge, Tag } from '../components/ui/Status'
import {
  Card, CodeBlock, DataTable, Disclosure, KeyValueList, MetricCard, PageHeader, SectionHeader, Steps, Toolbar,
  type Column,
} from '../components/ui/DataDisplay'
import { Alert, DegradedBanner, ErrorState, PageSkeleton } from '../components/ui/Feedback'
import { Drawer, Modal } from '../components/ui/Overlays'
import { Icon, type IconName } from '../components/ui/Icon'
import { useToast } from '../components/ui/Toast'
import { GateBoundary, ScenarioBoundary } from '../app/ScenarioBoundary'
import { useAsyncData } from '../app/useAsyncData'
import { useDemoContext } from '../app/useDemoContext'
import { useDataSource } from '../services/useDataSource'
import type {
  AlertRuleSample, DashboardExtras, FeatureGateSample, HotspotItem, ProfileSample, ProviderSample,
  QualityRuleSample, ScheduledJobSample, SourceStatusSample,
} from '../services/contracts'
import { formatDateTime, formatFullDateTime } from '../lib/format'

const LOCAL_ONLY_NOTE = '仅演示会话状态，未写入后端'
const CONFIRM_PHRASE = '确认演示'

type SettingsCat = 'overview' | 'profile' | 'knowledge' | 'sources' | 'ai' | 'polling' | 'notify' | 'tasks' | 'data'

const LEGACY_CAT_MAP: Record<string, SettingsCat> = {
  general: 'profile',
  collection: 'sources',
  network: 'sources',
  models: 'ai',
  ops: 'notify',
}

const SETTINGS_CATS: readonly SettingsCat[] = ['overview', 'profile', 'knowledge', 'sources', 'ai', 'polling', 'notify', 'tasks', 'data']

const SETTINGS_NAV: Array<{ key: SettingsCat; label: string; icon: IconName; hint: string }> = [
  { key: 'overview', label: '总览体检', icon: 'grid', hint: '运行态健康摘要与常用入口' },
  { key: 'profile', label: '个人画像与许可', icon: 'user', hint: '偏好、组织画像、新手引导与 License' },
  { key: 'knowledge', label: '知识管理运行态', icon: 'book', hint: 'Pi 引擎 fail-closed 与 KL 队列' },
  { key: 'sources', label: '情报源管理', icon: 'radar', hint: '信源、质量过滤、代理与 MCP' },
  { key: 'ai', label: 'AI 引擎与 Feature Gates', icon: 'cpu', hint: '模型池、断路器与扩展开关' },
  { key: 'polling', label: '轮询策略', icon: 'clock', hint: '采集间隔、并发与 SSE' },
  { key: 'notify', label: '通知与输出', icon: 'bell', hint: 'CSV 导出、拒收日志与告警通道' },
  { key: 'tasks', label: '定时任务', icon: 'calendar', hint: '告警规则、调度 job 与运行账本' },
  { key: 'data', label: '数据与隐私', icon: 'database', hint: '存储分层、保留策略与维护预演' },
]

function resolveSettingsCat(raw: string | null): SettingsCat {
  if (!raw) return 'overview'
  const candidate = LEGACY_CAT_MAP[raw] ?? raw
  return (SETTINGS_CATS as readonly string[]).includes(candidate) ? (candidate as SettingsCat) : 'overview'
}

type RejectionRow = DashboardExtras['rejections'][number]
type DirtyRow = DashboardExtras['dirtyData'][number]
type AuditRow = DashboardExtras['auditLogs'][number]
type OpsRunRow = DashboardExtras['opsRuns'][number]
type LicenseMode = 'trial' | 'active' | 'expired'
type WorkMode = 'focus' | 'standard' | 'brief'
type ToolsMode = 'none' | 'read_only'

function isValidHttpUrl(raw: string): boolean {
  const trimmed = raw.trim()
  if (!/^https?:\/\//i.test(trimmed)) return false
  try {
    const parsed = new URL(trimmed)
    return (parsed.protocol === 'http:' || parsed.protocol === 'https:') && parsed.hostname.length > 0
  } catch {
    return false
  }
}

function isNonNegativeNumber(raw: string): boolean {
  return raw.trim() !== '' && Number.isFinite(Number(raw)) && Number(raw) >= 0
}

function isValidPort(raw: string): boolean {
  const n = Number(raw)
  return raw.trim() !== '' && Number.isInteger(n) && n >= 1 && n <= 65535
}

function downloadLocalBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.rel = 'noopener'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    succeeded: '已成功',
    failed: '失败',
    running: '运行中',
    partial: '部分完成',
    closed: '闭合（正常）',
    half_open: '半开（试探）',
    open: '断开（熔断）',
  }
  return map[status] ?? status
}

function riskTone(risk: string): 'critical' | 'warning' | 'info' {
  if (risk === '高') return 'critical'
  if (risk === '中') return 'warning'
  return 'info'
}

interface ConfirmPhraseModalProps {
  open: boolean
  title: string
  description: string
  confirmLabel: string
  onClose: () => void
  onConfirm: () => void
  children?: ReactNode
}

function ConfirmPhraseModal({ open, title, description, confirmLabel, onClose, onConfirm, children }: ConfirmPhraseModalProps) {
  const [text, setText] = useState('')
  const mismatch = text.length > 0 && text !== CONFIRM_PHRASE
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      description={description}
      size="md"
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>取消</Button>
          <Button variant="danger" disabled={text !== CONFIRM_PHRASE} onClick={onConfirm}>{confirmLabel}</Button>
        </>
      }
    >
      <div className="stack">
        {children}
        <TextField
          label="输入确认短语"
          required
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={CONFIRM_PHRASE}
          autoComplete="off"
          hint={`请在输入框准确输入「${CONFIRM_PHRASE}」，未一致前确认按钮保持禁用`}
          error={mismatch ? '输入内容与「确认演示」不一致，请逐字核对' : undefined}
        />
        {mismatch ? <p className="critical-text text-xs">校验未通过：必须与「确认演示」完全一致（当前长度 {text.length}）。</p> : null}
      </div>
    </Modal>
  )
}

const ONBOARDING_STEPS = [
  { key: 'welcome', label: '欢迎', detail: '定位与边界' },
  { key: 'profile', label: '组织画像', detail: '团队与合规范围' },
  { key: 'llm', label: '模型配置', detail: 'env-only 密钥' },
  { key: 'interests', label: '兴趣方向', detail: '关注领域权重' },
  { key: 'triage', label: '研判分流', detail: '人工闸与漏斗' },
] as const

function OnboardingWizardModal({ open, profile, onClose }: { open: boolean; profile: ProfileSample; onClose: () => void }) {
  const { toast } = useToast()
  const [stepIndex, setStepIndex] = useState(0)
  const [wizardLlm, setWizardLlm] = useState('pool-default')
  const [wizardDomains, setWizardDomains] = useState<string[]>(profile.focus_domains)

  const finish = (skipped: boolean) => {
    toast({
      title: skipped ? '已跳过新手引导' : '新手引导已完成',
      description: skipped
        ? `已执行跳过完成，OnboardingWizard 流程提前结束。${LOCAL_ONLY_NOTE}。`
        : `5 步流程（welcome → profile → llm → interests → triage）已完成。${LOCAL_ONLY_NOTE}。`,
      tone: skipped ? 'info' : 'success',
    })
    onClose()
  }

  const step = ONBOARDING_STEPS[stepIndex]

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="OnboardingWizard 新手引导（重播演示）"
      description="五步引导仅重播交互流程，不修改后端个人画像或模型配置"
      size="lg"
      footer={
        <div className="split">
          <div className="cluster cluster--tight">
            <Button variant="ghost" onClick={onClose}>关闭</Button>
            <Button variant="outline" onClick={() => finish(true)}>跳过完成</Button>
          </div>
          <div className="cluster cluster--tight">
            <Button variant="outline" disabled={stepIndex === 0} onClick={() => setStepIndex((i) => Math.max(0, i - 1))}>上一步</Button>
            {stepIndex < ONBOARDING_STEPS.length - 1 ? (
              <Button variant="primary" onClick={() => setStepIndex((i) => Math.min(ONBOARDING_STEPS.length - 1, i + 1))}>下一步</Button>
            ) : (
              <Button variant="primary" leadingIcon="check" onClick={() => finish(false)}>完成引导</Button>
            )}
          </div>
        </div>
      }
    >
      <div className="stack">
        <Steps items={ONBOARDING_STEPS.map((s) => ({ key: s.key, label: s.label, detail: s.detail }))} current={stepIndex} />
        <Card title={`${stepIndex + 1}/5 · ${step.label}`} subtitle={`步骤 key：${step.key}`}>
          {step.key === 'welcome' ? (
            <div className="stack stack--sm">
              <p>欢迎使用 SecNews 安全情报研判工作台。平台以「情报 → 证据 → 判断 → 行动 → 回执」为主线，所有自动化环节保留人工闸。</p>
              <p className="secondary text-sm">本向导为只读流程演示：可点击「下一步」逐页查看，或直接「跳过完成」。</p>
            </div>
          ) : null}
          {step.key === 'profile' ? (
            <KeyValueList
              items={[
                { label: '角色定位', value: profile.role },
                { label: '所属团队', value: profile.team },
                { label: '默认组织', value: profile.org_name },
                { label: '行业属性', value: profile.industry },
              ]}
            />
          ) : null}
          {step.key === 'llm' ? (
            <div className="stack stack--sm">
              <SelectField
                label="场景模型池选择（演示）"
                value={wizardLlm}
                onChange={(e) => setWizardLlm(e.target.value)}
                options={[
                  { value: 'pool-default', label: '使用系统默认模型池映射' },
                  { value: 'pool-local', label: '优先本地回退模型（离线演练）' },
                ]}
              />
              <Alert tone="info" title="密钥 env-only 原则">模型密钥只通过环境变量名引用注入，向导与设置页均不收集密钥明文。</Alert>
            </div>
          ) : null}
          {step.key === 'interests' ? (
            <div className="stack stack--sm">
              <p className="secondary text-sm">勾选你在本步骤关注的方向（仅改向导内本地状态）：</p>
              <div className="grid grid--2">
                {profile.focus_domains.map((domain) => (
                  <Checkbox
                    key={domain}
                    label={domain}
                    checked={wizardDomains.includes(domain)}
                    onChange={(e) => {
                      const checked = e.target.checked
                      setWizardDomains((prev) => checked ? [...prev, domain] : prev.filter((d) => d !== domain))
                    }}
                  />
                ))}
              </div>
            </div>
          ) : null}
          {step.key === 'triage' ? (
            <div className="stack stack--sm">
              <p>默认分流策略：L0 去重与敏感信息过滤 → L1 相关性门禁 → L2 价值加权 → 人工确认后进入案件研判。</p>
              <Badge tone="accent">已完成全部 5 步预览，可点击「完成引导」或「跳过完成」</Badge>
            </div>
          ) : null}
        </Card>
      </div>
    </Modal>
  )
}

/* ------------------------------- Overview ------------------------------- */

function OverviewPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(
    () => Promise.all([source.listSources(), source.listJobs(), source.listProviders(), source.getDashboardExtras()]),
    [source, resetVersion],
  )
  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '总览体检样本加载失败'} onRetry={query.reload} />
  const [sources, jobs, providers, extras] = query.data
  const onlineSources = sources.filter((s) => s.status === 'online').length
  const healthyProviders = providers.filter((p) => p.status === 'healthy').length
  const failedJobs = jobs.filter((j) => j.last_status === 'failed').length
  const unreadRules = extras.rejections.length

  return <OverviewLoaded onlineSources={onlineSources} totalSources={sources.length} healthyProviders={healthyProviders} totalProviders={providers.length} failedJobs={failedJobs} rejectionCount={unreadRules} />
}

function OverviewLoaded({ onlineSources, totalSources, healthyProviders, totalProviders, failedJobs, rejectionCount }: {
  onlineSources: number
  totalSources: number
  healthyProviders: number
  totalProviders: number
  failedJobs: number
  rejectionCount: number
}) {
  const [searchParams, setSearchParams] = useSearchParams()
  const goCat = (cat: SettingsCat) => {
    const next = new URLSearchParams(searchParams)
    next.set('cat', cat)
    setSearchParams(next)
  }
  const score = Math.max(0, 100 - failedJobs * 4 - (totalSources - onlineSources) * 2)
  const shortcuts: Array<{ cat: SettingsCat; title: string; desc: string; icon: IconName }> = [
    { cat: 'profile', title: '个人画像与许可', desc: '组织画像、兴趣权重、License 三态与新手引导', icon: 'user' },
    { cat: 'sources', title: '情报源与 MCP', desc: '信源健康、L0–L2 过滤、代理设置与 21 个 MCP 工具', icon: 'radar' },
    { cat: 'ai', title: 'AI 引擎与开关', desc: '模型池、断路器状态与 9 个 Feature Gates', icon: 'cpu' },
    { cat: 'tasks', title: '定时任务与告警', desc: '调度 job 账本、告警规则未读与手动触发边界', icon: 'calendar' },
  ]

  return (
    <div className="stack stack--lg">
      <SectionHeader title="总览体检" subtitle="跨模块运行态一屏速览；跳转按钮直接切换 URL 的 cat 参数" />
      <Card title="平台健康摘要卡" subtitle="基于当前演示数据源汇总的健康快照（非生产监控告警）" actions={<Badge tone={score >= 90 ? 'success' : 'warning'} dot>综合评分 {score}</Badge>}>
        <div className="stack">
          <Progress value={score} label="演示环境健康度" tone={score >= 90 ? 'accent' : 'warning'} />
          <div className="grid grid--4 stat-grid">
            <MetricCard label="在线情报源" value={`${onlineSources}/${totalSources}`} icon="radar" tone={onlineSources === totalSources ? 'accent' : 'warning'} note="来源 listSources()" />
            <MetricCard label="健康模型 Provider" value={`${healthyProviders}/${totalProviders}`} icon="cpu" tone="accent" note="来源 listProviders()" />
            <MetricCard label="最近失败 job" value={failedJobs} icon="clock" tone={failedJobs > 0 ? 'warning' : 'neutral'} note="重点样本任务账本" />
            <MetricCard label="L0–L2 拒收样本" value={rejectionCount} icon="filter" note="近批次过滤拒收记录" />
          </div>
        </div>
      </Card>

      <div>
        <SectionHeader title="常用分区快捷跳转" subtitle="点击卡片按钮切换到对应设置分区" level={3} />
        <div className="grid grid--4 settings-shortcut-grid">
          {shortcuts.map((item) => (
            <Card
              key={item.cat}
              title={item.title}
              subtitle={item.desc}
              footer={<Button size="sm" variant="outline" trailingIcon="arrow-right" onClick={() => goCat(item.cat)}>进入 {item.cat}</Button>}
            >
              <div className="cluster"><Icon name={item.icon} size={22} /><Badge tone="neutral">cat={item.cat}</Badge></div>
            </Card>
          ))}
        </div>
      </div>

      <Card title="后端运行态摘要（静态快照）" subtitle="以下运行参数为静态说明快照，非实时探针返回值" actions={<Badge tone="neutral">静态快照</Badge>}>
        <div className="stack">
          <KeyValueList
            items={[
              { label: 'API 运行方式', value: 'FastAPI · 127.0.0.1:8000（静态快照，未连接）', mono: true },
              { label: '数据库引擎', value: 'SQLite（HOT / WARM / COLD 分层）', mono: true },
              { label: '调度器状态', value: 'APScheduler 样本 · 本演示未启动真实调度', mono: true },
              { label: 'Feature Gates 规模', value: '9 个扩展 gate（默认开 8 / 兼容 mcp 本体独立）' },
              { label: '核心路由边界', value: 'core router 白名单常驻，扩展按 gate 条件注册' },
              { label: 'Pi 执行闸', value: 'AGENT_ENGINE_TOKEN + AGENT_ENGINE_TOOLS 双 fail-closed' },
            ]}
          />
          <div className="cluster">
            <Button size="sm" variant="soft" onClick={() => goCat('knowledge')}>查看知识运行态</Button>
            <Button size="sm" variant="soft" onClick={() => goCat('polling')}>调整轮询策略</Button>
            <Button size="sm" variant="soft" onClick={() => goCat('data')}>前往数据维护预演</Button>
            <RouterButton to="/secnews/observability" size="sm" variant="outline">打开系统观测</RouterButton>
          </div>
        </div>
      </Card>
    </div>
  )
}

/* ------------------------------- Profile -------------------------------- */

interface OrgProfileItem {
  id: string
  name: string
  industry: string
  compliance: string
}

function ProfilePanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getProfile(), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '个人画像加载失败'} onRetry={query.reload} />
  return <ProfileLoaded key={resetVersion} profile={query.data} />
}

function ProfileLoaded({ profile }: { profile: ProfileSample }) {
  const { toast } = useToast()
  const [mode, setMode] = useState<WorkMode>('standard')
  const [focusSelected, setFocusSelected] = useState<string[]>(profile.focus_domains)
  const [practiceSelected, setPracticeSelected] = useState<string[]>(profile.practice_domains)

  const [orgs, setOrgs] = useState<OrgProfileItem[]>([
    { id: 'org-default', name: profile.org_name, industry: profile.industry, compliance: profile.compliance_scope.join('、') },
  ])
  const [editingOrgId, setEditingOrgId] = useState<string | null>(null)
  const [orgModalOpen, setOrgModalOpen] = useState(false)
  const [orgName, setOrgName] = useState('')
  const [orgIndustry, setOrgIndustry] = useState('')
  const [orgCompliance, setOrgCompliance] = useState('')
  const [orgNameError, setOrgNameError] = useState('')

  const [wizardOpen, setWizardOpen] = useState(false)

  const [licenseState, setLicenseState] = useState<LicenseMode>(profile.license_status)
  const [licenseModalOpen, setLicenseModalOpen] = useState(false)
  const [licenseCode, setLicenseCode] = useState('')
  const [licenseError, setLicenseError] = useState('')

  const practiceLabels: Record<string, string> = {
    incident_response: '应急响应',
    threat_hunting: '威胁狩猎',
    appsec: '应用安全',
    ai_security: 'AI 安全',
  }

  const toggleInList = (list: string[], value: string, checked: boolean) => checked ? [...list, value] : list.filter((v) => v !== value)

  const openNewOrg = () => {
    setEditingOrgId(null)
    setOrgName('')
    setOrgIndustry('')
    setOrgCompliance('')
    setOrgNameError('')
    setOrgModalOpen(true)
  }

  const openEditOrg = (org: OrgProfileItem) => {
    setEditingOrgId(org.id)
    setOrgName(org.name)
    setOrgIndustry(org.industry)
    setOrgCompliance(org.compliance)
    setOrgNameError('')
    setOrgModalOpen(true)
  }

  const saveOrg = () => {
    if (!orgName.trim()) {
      setOrgNameError('组织名不能为空，请填写有效的组织名称')
      return
    }
    const item: OrgProfileItem = {
      id: editingOrgId ?? `org-local-${orgs.length + 1}-${Date.now().toString(36)}`,
      name: orgName.trim(),
      industry: orgIndustry.trim() || '未填写行业',
      compliance: orgCompliance.split(/[、,，]/).map((s) => s.trim()).filter(Boolean).join('、') || '未配置合规范围',
    }
    setOrgs((prev) => editingOrgId ? prev.map((o) => (o.id === editingOrgId ? item : o)) : [...prev, item])
    setOrgModalOpen(false)
    toast({ title: editingOrgId ? '组织画像已更新（本地）' : '组织画像已新建（本地）', description: `「${item.name}」已保存到当前会话列表。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  const activateLicense = () => {
    if (licenseCode.trim().length < 12) {
      setLicenseError('激活码长度至少 12 个字符（此处仅为格式演示校验，非真实密钥）')
      return
    }
    setLicenseState('active')
    setLicenseModalOpen(false)
    setLicenseCode('')
    setLicenseError('')
    toast({ title: 'License 已切换为已激活（演示）', description: `激活码仅做长度校验，未向任何许可服务器验证。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  return (
    <div className="stack stack--lg">
      <SectionHeader
        title="个人画像与许可"
        subtitle={`${profile.role} · ${profile.team}`}
        action={<Button variant="primary" leadingIcon="refresh" onClick={() => setWizardOpen(true)}>重播新手引导 OnboardingWizard</Button>}
      />

      <Card title="主题与模式偏好" subtitle="外观主题在本演示包中固定，不提供任何切换器">
        <div className="stack">
          <Switch label="浅色唯一主题（固定）" checked disabled onCheckedChange={() => undefined} description="本演示包采用浅色唯一主题，不提供主题切换" />
          <Divider />
          <div className="stack stack--sm">
            <span className="field__label">工作模式偏好</span>
            <SegmentedControl<WorkMode>
              ariaLabel="工作模式偏好"
              value={mode}
              onChange={setMode}
              options={[
                { value: 'focus', label: '专注研判' },
                { value: 'standard', label: '标准运营' },
                { value: 'brief', label: '轻量摘要' },
              ]}
            />
            <p className="muted text-xs">当前本地模式：{mode === 'focus' ? '专注研判（收敛通知与次要面板）' : mode === 'standard' ? '标准运营（默认完整工作台）' : '轻量摘要（优先简报与要点）'}</p>
          </div>
        </div>
      </Card>

      <Card title="兴趣与内容偏好" subtitle="勾选关注领域与业务实践域（本地 state），保存时仅弹出演示回执" actions={<Badge tone="neutral">本地偏好</Badge>}>
        <div className="stack">
          <div>
            <p className="field__label">关注领域（focus_domains）</p>
            <div className="grid grid--3 mt-xs">
              {profile.focus_domains.map((domain) => (
                <Checkbox
                  key={domain}
                  label={domain}
                  checked={focusSelected.includes(domain)}
                  onChange={(e) => setFocusSelected((prev) => toggleInList(prev, domain, e.target.checked))}
                />
              ))}
            </div>
          </div>
          <div>
            <p className="field__label">内容实践偏好（practice_domains）</p>
            <div className="grid grid--4 mt-xs">
              {profile.practice_domains.map((code) => (
                <Checkbox
                  key={code}
                  label={practiceLabels[code] ?? code}
                  description={code}
                  checked={practiceSelected.includes(code)}
                  onChange={(e) => setPracticeSelected((prev) => toggleInList(prev, code, e.target.checked))}
                />
              ))}
            </div>
          </div>
          <div className="cluster cluster--tight">
            <span className="secondary text-xs">已选标签：</span>
            {focusSelected.length === 0 && practiceSelected.length === 0 ? <span className="muted text-xs">暂未勾选</span> : null}
            {focusSelected.map((d) => <Tag key={`f-${d}`}>{d}</Tag>)}
            {practiceSelected.map((d) => <Tag key={`p-${d}`}>{practiceLabels[d] ?? d}</Tag>)}
          </div>
          <div className="cluster">
            <Button variant="primary" onClick={() => toast({ title: '画像偏好已保存（本地）', description: `模式 ${mode} · 关注领域 ${focusSelected.length} 项 · 实践域 ${practiceSelected.length} 项。${LOCAL_ONLY_NOTE}。`, tone: 'success' })}>保存画像偏好</Button>
          </div>
        </div>
      </Card>

      <Card
        title="OrgProfile 组织画像"
        subtitle="组织画像决定合规基线、资产语境与研判口径；支持本地新建与编辑"
        actions={<Button size="sm" variant="primary" leadingIcon="plus" onClick={openNewOrg}>新建组织画像</Button>}
      >
        <DataTable<OrgProfileItem>
          caption="组织画像列表"
          rowKey="id"
          rows={orgs}
          columns={[
            { key: 'name', header: '组织名', render: (r) => <strong>{r.name}</strong> },
            { key: 'industry', header: '行业属性', render: (r) => r.industry },
            { key: 'compliance', header: '合规范围', render: (r) => <span className="text-sm">{r.compliance}</span> },
            { key: 'actions', header: '操作', align: 'right', render: (r) => <Button size="sm" variant="outline" onClick={() => openEditOrg(r)}>编辑</Button> },
          ]}
        />
      </Card>

      <Card title="License 许可状态" subtitle="三态切换演示：许可校验在演示中完全由本地 state 驱动" actions={<Button size="sm" variant="outline" leadingIcon="key" onClick={() => { setLicenseCode(''); setLicenseError(''); setLicenseModalOpen(true) }}>输入激活码激活</Button>}>
        <div className="stack">
          <SegmentedControl<LicenseMode>
            ariaLabel="License 状态切换"
            value={licenseState}
            onChange={setLicenseState}
            options={[
              { value: 'trial', label: 'trial 试用' },
              { value: 'active', label: 'active 已激活' },
              { value: 'expired', label: 'expired 已过期' },
            ]}
          />
          {licenseState === 'trial' ? (
            <Alert tone="info" title={`当前为试用 License · 剩余 ${profile.license_days_left} 天`}>
              试用期剩余 9 天（样本 license_days_left={profile.license_days_left}），开放完整研判流程演示，到期后自动降级为只读免费层。
            </Alert>
          ) : null}
          {licenseState === 'active' ? (
            <Alert tone="success" title="License 已激活">
              已激活状态：全部高级研判、模型池与组织合规模板均已解锁（仅前端演示标记，非真实授权凭证）。
            </Alert>
          ) : null}
          {licenseState === 'expired' ? (
            <Alert tone="warning" title="License 已过期 · 当前为只读免费层" action={<Button size="sm" variant="outline" onClick={() => setLicenseModalOpen(true)}>去激活</Button>}>
              只读免费层限制：可查看既有资讯与知识库，禁止新建判断发布、批量导出与组织画像写入。
            </Alert>
          ) : null}
        </div>
      </Card>

      <Modal
        open={orgModalOpen}
        onClose={() => setOrgModalOpen(false)}
        title={editingOrgId ? '编辑组织画像（OrgProfile）' : '新建组织画像（OrgProfile）'}
        description="表单只更新当前页面内存列表，不调用后端组织画像接口"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOrgModalOpen(false)}>取消</Button>
            <Button variant="primary" onClick={saveOrg}>保存组织画像</Button>
          </>
        }
      >
        <div className="stack">
          <TextField label="组织名" required value={orgName} onChange={(e) => { setOrgName(e.target.value); if (e.target.value.trim()) setOrgNameError('') }} error={orgNameError || undefined} placeholder="例如：远川安全运营中心" />
          <TextField label="行业属性" value={orgIndustry} onChange={(e) => setOrgIndustry(e.target.value)} placeholder="例如：金融科技 / 云基础设施" />
          <TextField label="合规范围（用顿号或逗号分隔）" value={orgCompliance} onChange={(e) => setOrgCompliance(e.target.value)} placeholder="例如：等保2.0三级、ISO/IEC 27001" />
        </div>
      </Modal>

      {wizardOpen ? <OnboardingWizardModal open profile={profile} onClose={() => setWizardOpen(false)} /> : null}

      <Modal
        open={licenseModalOpen}
        onClose={() => setLicenseModalOpen(false)}
        title="输入 License 激活码（非真实密钥）"
        description="此处只做最少 12 字符的本地格式校验，不会连接许可服务器，也不校验真实密钥"
        footer={
          <>
            <Button variant="ghost" onClick={() => setLicenseModalOpen(false)}>取消</Button>
            <Button variant="primary" onClick={activateLicense}>激活</Button>
          </>
        }
      >
        <div className="stack">
          <TextField
            label="激活码"
            required
            value={licenseCode}
            onChange={(e) => { setLicenseCode(e.target.value); if (e.target.value.trim().length >= 12) setLicenseError('') }}
            placeholder="DEMO-LICENSE-XXXX-0000"
            hint="非真实密钥：随便输入不少于 12 个字符的演示字符串即可激活本地状态"
            error={licenseError || undefined}
          />
          <Alert tone="info" title="切勿输入真实生产密钥">本演示包不存储、不传输任何输入内容，刷新或重置演示即恢复初始 trial 状态。</Alert>
        </div>
      </Modal>
    </div>
  )
}

/* ------------------------------- Knowledge ------------------------------ */

function KnowledgePanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '知识运行态样本加载失败'} onRetry={query.reload} />
  return <KnowledgeLoaded key={resetVersion} extras={query.data} />
}

function KnowledgeLoaded({ extras }: { extras: DashboardExtras }) {
  const { featureGates, setFeatureGate } = useDemoContext()
  const { toast } = useToast()
  const gateEnabled = Boolean(featureGates.agent_engine)
  const [tokenConfigured, setTokenConfigured] = useState(false)
  const [toolsMode, setToolsMode] = useState<ToolsMode>('none')
  const [autoIntake, setAutoIntake] = useState(true)

  const stageCount = (key: string, fallback: number) => extras.pipelineStages.find((s) => s.key === key)?.count ?? fallback
  const errorQueueCount = extras.dirtyData.find((d) => d.category.includes('失败任务'))?.count ?? 6

  return (
    <div className="stack stack--lg">
      <SectionHeader title="知识管理运行态" subtitle="Pi 代理引擎运行时可见性、KL 队列水位与自动入库闸门" />

      <Card
        title="RuntimeVisibility · Pi 引擎运行态"
        subtitle="fail-closed 安全契约演示：Token 与工具白名单缺一即拒绝或零暴露"
        actions={<Badge tone={gateEnabled ? 'success' : 'critical'} dot>gate_enabled={String(gateEnabled)}</Badge>}
      >
        <div className="stack">
          <KeyValueList
            items={[
              { label: 'gate_enabled（featureGates.agent_engine）', value: <code className="mono">{String(gateEnabled)}</code> },
              { label: 'AGENT_ENGINE_TOKEN 状态', value: <Badge tone={tokenConfigured ? 'success' : 'critical'}>{tokenConfigured ? '已模拟配置（本地）' : 'missing（未配置）'}</Badge> },
              { label: 'AGENT_ENGINE_TOOLS', value: <code className="mono">{toolsMode}</code> },
              { label: '子进程 spawn 策略', value: '本页面所有操作均不 spawn 子进程' },
            ]}
          />

          {!gateEnabled ? (
            <div className="stack stack--sm">
              <p className="critical-text">agent_engine gate 未开启：/api/agent-engine 扩展路由未注册（HTTP 404）或引擎不可用，请先恢复 gate。</p>
              <Alert tone="critical" title="Pi 引擎路由 404 / 不可用" action={<Button size="sm" variant="outline" onClick={() => setFeatureGate('agent_engine', true)}>在演示中开启 agent_engine</Button>}>
                gate_enabled=false 时后端不注册代理执行桥路由；同时下方 Token 与工具状态也不会被后端消费。
              </Alert>
            </div>
          ) : null}

          {!tokenConfigured ? (
            <div className="stack stack--sm">
              <p className="critical-text">AGENT_ENGINE_TOKEN 缺失，拒绝 spawn（fail-closed）</p>
              <Alert tone="critical" title="AGENT_ENGINE_TOKEN 缺失，拒绝 spawn（fail-closed）">
                服务端缺少 AGENT_ENGINE_TOKEN 时不会启动任何 Pi 子进程；可在下方点击按钮切换本地模拟布尔值观察状态流转。
              </Alert>
            </div>
          ) : (
            <Alert tone="info" title="Token 本地模拟状态已标记为已配置（非真实环境变量）">
              即使 Token 与工具条件均满足，本演示包也不会 spawn 子进程、不会连接 Pi 引擎。
            </Alert>
          )}

          <div className="grid grid--2">
            <Card title="AGENT_ENGINE_TOKEN 本地开关" subtitle="仅切换本地布尔 tokenConfigured">
              <Button
                variant={tokenConfigured ? 'outline' : 'primary'}
                leadingIcon="key"
                onClick={() => {
                  const next = !tokenConfigured
                  setTokenConfigured(next)
                  toast({ title: next ? '已切换为「演示模拟已配置」' : '已恢复 Token missing 状态', description: `本地布尔值 tokenConfigured=${String(next)}，未设置真实环境变量。${LOCAL_ONLY_NOTE}。`, tone: 'info' })
                }}
              >
                {tokenConfigured ? '恢复 missing（未配置）状态' : '演示模拟已配置'}
              </Button>
            </Card>
            <Card title="AGENT_ENGINE_TOOLS 工具闸" subtitle="unset / none 均为零工具暴露">
              <div className="stack stack--sm">
                <SelectField
                  label="AGENT_ENGINE_TOOLS"
                  value={toolsMode}
                  onChange={(e) => setToolsMode(e.target.value as ToolsMode)}
                  options={[
                    { value: 'none', label: 'none（零工具暴露）' },
                    { value: 'read_only', label: 'read_only（只读工具降级）' },
                  ]}
                />
                {toolsMode === 'none' ? (
                  <div className="cluster"><Badge tone="success" icon="lock">零工具暴露</Badge><span className="secondary text-xs">AGENT_ENGINE_TOOLS=none → 不挂载任何工具</span></div>
                ) : (
                  <Alert tone="warning" title="降级提示：AGENT_ENGINE_TOOLS=read_only">
                    仅暴露只读检索工具面，写入、文件修改与 shell 工具全部关闭；仍不 spawn 任何子进程。
                  </Alert>
                )}
              </div>
            </Card>
          </div>

          <p className="muted text-xs">安全声明：以上所有操作只修改 React 本地内存 state / context，不 spawn 子进程、不修改进程环境变量、不写入后端配置文件。</p>
        </div>
      </Card>

      <Card title="KL 队列卡（知识流水线四指标）" subtitle="指标计数取自 getDashboardExtras() 管线样本快照">
        <div className="grid grid--4 stat-grid">
          <MetricCard label="全文与实体处理队列" value={stageCount('process', 1086)} icon="layers" tone="accent" note="pipelineStages.process 样本" />
          <MetricCard label="待编译入库" value={stageCount('compile', 214)} icon="archive" note="pipelineStages.compile 样本" />
          <MetricCard label="待人工审核发布" value={stageCount('publish', 76)} icon="file-check" tone="warning" note="publish 人工闸前队列" />
          <MetricCard label="异常待处理计数" value={errorQueueCount} icon="alert" tone="critical" note="脏数据样本中的失败任务项" />
        </div>
      </Card>

      <Card title="自动入库与发布人工闸" subtitle="自动化每一环留人工闸与审计面">
        <div className="stack">
          <Switch
            label="AutoIntake 自动入库候选"
            description="开启后符合 L0–L2 门禁的候选可自动进入知识编译队列（本地演示状态）"
            checked={autoIntake}
            onCheckedChange={(next) => {
              setAutoIntake(next)
              toast({ title: `AutoIntake 已${next ? '开启' : '关闭'}（本地）`, description: `仅修改本地 state。${LOCAL_ONLY_NOTE}。`, tone: 'info' })
            }}
          />
          <Switch
            label="自动发布"
            description="已强制禁用：知识发布必须经过人工审核闸确认，禁止绕过人工闸自动直发"
            checked={false}
            disabled
            onCheckedChange={() => undefined}
          />
        </div>
      </Card>
    </div>
  )
}

/* -------------------------------- Sources ------------------------------- */

interface McpToolMeta {
  name: string
  category: 'read' | 'write'
  method: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  path: string
  description: string
}

const MCP_TOOLS_STATIC: McpToolMeta[] = [
  { name: 'search_hotspots', category: 'read', method: 'GET', path: '/api/hotspots', description: '搜索 hotspot（关键词、标签与时间范围多维筛选）' },
  { name: 'get_hotspot', category: 'read', method: 'GET', path: '/api/hotspots/{item_id}', description: '获取单条 hotspot 详情' },
  { name: 'list_favorites', category: 'read', method: 'GET', path: '/api/favorites', description: '列出收藏（按时间倒序）' },
  { name: 'search_knowledge', category: 'read', method: 'GET', path: '/api/knowledge/items', description: '搜索 knowledge_items 表（关键词与 lifecycle）' },
  { name: 'get_personal_profile', category: 'read', method: 'GET', path: '/api/profile', description: '获取个人画像（EMA 权重与兴趣分布）' },
  { name: 'wiki_search', category: 'read', method: 'POST', path: '/api/wiki/search', description: '全文检索 llm-wiki 知识条目 chunks（只读检索语义）' },
  { name: 'wiki_read', category: 'read', method: 'GET', path: '/api/wiki/read', description: '读取 llm-wiki 单个 .md 文件全文' },
  { name: 'wiki_graph', category: 'read', method: 'GET', path: '/api/wiki/graph', description: '概念邻接查询（concepts/graph.json BFS）' },
  { name: 'db_trace', category: 'read', method: 'POST', path: '/api/wiki/trace', description: '反查知识条目的事件来源（wiki_events 桥接表）' },
  { name: 'kl_status', category: 'read', method: 'GET', path: '/api/mcp/kl/status', description: '返回 KL pipeline 漏斗、队列、错误与计数' },
  { name: 'list_proposals', category: 'read', method: 'GET', path: '/api/proposals', description: '列出提案账本（提案不等于事实，只读导出）' },
  { name: 'list_runs', category: 'read', method: 'GET', path: '/api/v1/runs', description: '按 action 列出执行 run（run 账本只读）' },
  { name: 'list_artifacts', category: 'read', method: 'GET', path: '/api/v1/artifacts', description: '按 run 列出产物（只读对账面）' },
  { name: 'list_cases', category: 'read', method: 'GET', path: '/api/v1/cases', description: '列出案件队列（status / priority / owner_role 过滤）' },
  { name: 'add_favorite', category: 'write', method: 'POST', path: '/api/favorites/by-hotspot', description: "添加收藏（created_via 自动设为 'mcp'）" },
  { name: 'remove_favorite', category: 'write', method: 'DELETE', path: '/api/favorites/{hotspot_id}', description: '取消收藏' },
  { name: 'add_annotation', category: 'write', method: 'POST', path: '/api/annotations', description: '为 hotspot 或 knowledge_item 添加笔记与标注' },
  { name: 'update_knowledge_item', category: 'write', method: 'PATCH', path: '/api/knowledge/items/{item_id}', description: '更新 knowledge_item 字段（lifecycle / tags / concepts）' },
  { name: 'wiki_write', category: 'write', method: 'POST', path: '/api/wiki/write', description: 'agent 持久产物写回 llm-wiki（经 ai_hub 单写路径）' },
  { name: 'kl_enqueue', category: 'write', method: 'POST', path: '/api/mcp/kl/enqueue', description: '推进单个 knowledge item 到下一阶段（状态机校验）' },
  { name: 'kl_retry', category: 'write', method: 'POST', path: '/api/mcp/kl/retry', description: '重试 KL pipeline 错误任务（可选按 wiki_id 过滤）' },
]

function SourcesPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listSources(), source.listQualityRules()]), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '情报源与质量规则加载失败'} onRetry={query.reload} />
  return <SourcesLoaded key={resetVersion} initialSources={query.data[0]} qualityRules={query.data[1]} />
}

function SourcesLoaded({ initialSources, qualityRules }: { initialSources: SourceStatusSample[]; qualityRules: QualityRuleSample[] }) {
  return (
    <div className="stack stack--lg">
      <SectionHeader title="情报源管理" subtitle="数据源增删与探测边界、质量门禁、代理连通性预检与 MCP 工具面" />
      <SourceSettings initialSources={initialSources} />
      <QualitySettings qualityRules={qualityRules} />
      <div className="grid grid--2">
        <InfoFilterCard qualityRules={qualityRules} />
        <ProxySettings />
      </div>
      <MCPSettingsCard />
    </div>
  )
}

function SourceSettings({ initialSources }: { initialSources: SourceStatusSample[] }) {
  const { toast } = useToast()
  const [sources, setSources] = useState<SourceStatusSample[]>(initialSources)
  const [addOpen, setAddOpen] = useState(false)
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [kind, setKind] = useState<SourceStatusSample['kind']>('rss')
  const [nameError, setNameError] = useState('')
  const [urlError, setUrlError] = useState('')
  const [deleting, setDeleting] = useState<SourceStatusSample | null>(null)

  const addSource = () => {
    let ok = true
    if (!name.trim()) {
      setNameError('数据源名称不能为空')
      ok = false
    } else {
      setNameError('')
    }
    if (!isValidHttpUrl(url)) {
      setUrlError('请输入合法的 http:// 或 https:// 开头的 URL')
      ok = false
    } else {
      setUrlError('')
    }
    if (!ok) return
    const created: SourceStatusSample = {
      id: `src-local-${Date.now().toString(36)}`,
      name: name.trim(),
      kind,
      url: url.trim(),
      enabled: true,
      status: 'paused',
      last_success_at: '',
      success_rate: 0,
      avg_latency_ms: 0,
      items_24h: 0,
      consecutive_failures: 0,
      note: '本地新增信源（未探测、未写入后端）',
    }
    setSources((prev) => [created, ...prev])
    setAddOpen(false)
    setName('')
    setUrl('')
    toast({ title: '情报源已添加（本地）', description: `「${created.name}」已加入本地表格，初始状态为暂停且未做网络探测。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  const confirmDelete = () => {
    if (!deleting) return
    const removed = deleting
    setSources((prev) => prev.filter((s) => s.id !== removed.id))
    setDeleting(null)
    toast({
      title: '情报源已删除（本地列表）',
      description: `已从当前演示列表移除「${removed.name}」。${LOCAL_ONLY_NOTE}。`,
      tone: 'warning',
      actionLabel: '撤销',
      onAction: () => {
        setSources((prev) => (prev.some((s) => s.id === removed.id) ? prev : [removed, ...prev]))
        toast({ title: '已撤销删除', description: `「${removed.name}」已恢复到本地列表（仅演示会话状态，未写入后端）。`, tone: 'info' })
      },
    })
  }

  const probeHealth = (target?: SourceStatusSample) => {
    toast({
      title: '未发出网络探测',
      description: `${target ? `「${target.name}」的` : '全部信源的'}健康探测按钮仅演示交互：演示环境未发出网络探测请求，不伪造成功率或延迟变化。`,
      tone: 'info',
    })
  }

  const columns: Column<SourceStatusSample>[] = [
    { key: 'name', header: '数据源名称', render: (s) => <div><strong>{s.name}</strong><div className="mono text-xs muted wrap-anywhere">{s.url}</div></div> },
    { key: 'kind', header: 'kind', render: (s) => <Badge tone="neutral">{s.kind}</Badge> },
    { key: 'status', header: '状态', render: (s) => <StatusBadge status={s.enabled ? s.status : 'paused'} label={s.enabled ? undefined : '已停用'} /> },
    { key: 'success_rate', header: '成功率', sortValue: (s) => s.success_rate, align: 'right', render: (s) => <span className="mono">{s.success_rate.toFixed(1)}%</span> },
    { key: 'avg_latency_ms', header: '延迟', sortValue: (s) => s.avg_latency_ms, align: 'right', render: (s) => <span className="mono">{s.avg_latency_ms} ms</span> },
    { key: 'last_success_at', header: '最近成功', render: (s) => <span className="mono text-xs">{s.last_success_at ? formatDateTime(s.last_success_at) : '从未成功（新增）'}</span> },
    {
      key: 'actions',
      header: '操作',
      align: 'right',
      render: (s) => (
        <div className="cluster cluster--tight">
          <Button size="sm" variant="outline" onClick={() => probeHealth(s)}>健康探测</Button>
          <Button size="sm" variant="ghost" onClick={() => setDeleting(s)}>删除</Button>
        </div>
      ),
    },
  ]

  return (
    <Card
      title="SourceSettings 数据源列表"
      subtitle={`增删与探测全部在本地 state 完成；外部 URL 仅以纯文本展示，不作为可跳转外链（当前 ${sources.length} 条）`}
      actions={
        <>
          <Button size="sm" variant="outline" leadingIcon="activity" onClick={() => probeHealth()}>全部健康探测</Button>
          <Button size="sm" variant="primary" leadingIcon="plus" onClick={() => { setName(''); setUrl(''); setNameError(''); setUrlError(''); setAddOpen(true) }}>新增数据源</Button>
        </>
      }
      flush
    >
      <div className="p-md"><DataTable<SourceStatusSample> caption="情报源配置表格" rowKey="id" rows={sources} columns={columns} /></div>

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="新增情报源"
        description="支持 RSS / API / HTML / 手动源类型，URL 仅做 http(s) 格式校验"
        footer={
          <>
            <Button variant="ghost" onClick={() => setAddOpen(false)}>取消</Button>
            <Button variant="primary" onClick={addSource}>添加到本地列表</Button>
          </>
        }
      >
        <div className="stack">
          <TextField label="数据源名称 name" required value={name} onChange={(e) => { setName(e.target.value); if (e.target.value.trim()) setNameError('') }} error={nameError || undefined} placeholder="例如：厂商安全公告 RSS" />
          <TextField label="订阅 URL" required value={url} onChange={(e) => { setUrl(e.target.value); if (isValidHttpUrl(e.target.value)) setUrlError('') }} error={urlError || undefined} placeholder="https://example.com/security/feed.xml" hint="必须以 http:// 或 https:// 开头" />
          <SelectField
            label="数据源类型 kind"
            value={kind}
            onChange={(e) => setKind(e.target.value as SourceStatusSample['kind'])}
            options={[
              { value: 'rss', label: 'rss（RSS 订阅）' },
              { value: 'api', label: 'api（API 接口）' },
              { value: 'html', label: 'html（网页抓取）' },
              { value: 'manual', label: 'manual（手动录入）' },
            ]}
          />
        </div>
      </Modal>

      <Modal
        open={deleting !== null}
        onClose={() => setDeleting(null)}
        title="确认删除数据源？"
        description={deleting ? `即将从本地列表移除「${deleting.name}」（${deleting.url}）` : undefined}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleting(null)}>取消</Button>
            <Button variant="danger" onClick={confirmDelete}>确认删除</Button>
          </>
        }
      >
        <Alert tone="warning" title="仅移除演示会话内条目">后端真实配置不受影响，删除后可通过 toast 上的「撤销」按钮恢复。</Alert>
      </Modal>
    </Card>
  )
}

function QualitySettings({ qualityRules }: { qualityRules: QualityRuleSample[] }) {
  const enabledCount = qualityRules.filter((r) => r.enabled).length
  const hits = qualityRules.reduce((sum, r) => sum + r.hits_24h, 0)
  return (
    <Card
      title="QualitySettings 质量门禁摘要"
      subtitle={`共 ${qualityRules.length} 条规则样本，启用 ${enabledCount} 条，24h 累计命中 ${hits} 次`}
      actions={<RouterButton to="/quality" size="sm" variant="outline" trailingIcon="arrow-right">跳转 /quality 质量校对室</RouterButton>}
    >
      <div className="stack">
        <div className="cluster cluster--tight">
          {(['L0', 'L1', 'L2'] as const).map((stage) => (
            <Badge key={stage} tone={stage === 'L0' ? 'critical' : stage === 'L1' ? 'warning' : 'accent'}>
              {stage} 规则 {qualityRules.filter((r) => r.stage === stage).length} 条
            </Badge>
          ))}
          <span className="muted text-xs">L0 去重与敏感信息 · L1 相关性过滤 · L2 价值加权</span>
        </div>
        <DataTable<QualityRuleSample>
          caption="质量规则摘要"
          rowKey="id"
          rows={qualityRules.slice(0, 4)}
          columns={[
            { key: 'name', header: '规则名称', render: (r) => r.name },
            { key: 'stage', header: '阶段', render: (r) => <Badge tone="neutral">{r.stage}</Badge> },
            { key: 'mode', header: '模式', render: (r) => <Badge tone={r.mode === 'block' ? 'critical' : r.mode === 'review' ? 'warning' : 'info'}>{r.mode === 'block' ? '拦截' : r.mode === 'review' ? '复核' : '打标'}</Badge> },
            { key: 'hits_24h', header: '24h 命中', align: 'right', render: (r) => <span className="mono">{r.hits_24h}</span> },
          ]}
        />
        <div className="split">
          <span className="muted text-xs">完整规则编辑与拒收回放在质量校对室进行。</span>
          <Link to="/quality?dry_run=1" className="text-link text-sm">打开 Dry-run 预览（/quality?dry_run=1） →</Link>
        </div>
      </div>
    </Card>
  )
}

function InfoFilterCard({ qualityRules }: { qualityRules: QualityRuleSample[] }) {
  const { featureGates, setFeatureGate } = useDemoContext()
  const enabled = Boolean(featureGates.info_filter)
  return (
    <Card title="InfoFilter 信息过滤开关影响" subtitle="对应 extensions.info_filter gate" actions={<Badge tone={enabled ? 'success' : 'critical'}>{enabled ? 'info_filter 开启' : 'info_filter 关闭'}</Badge>}>
      {enabled ? (
        <div className="stack stack--sm">
          <Alert tone="success" title="过滤门禁在演示中处于启用状态">L0–L2 规则可参与候选预筛；下方预览规则仅作展示，不实时执行过滤。</Alert>
          <div className="cluster cluster--tight">
            {qualityRules.filter((r) => r.enabled).slice(0, 5).map((r) => <Tag key={r.id}>{r.name}</Tag>)}
          </div>
        </div>
      ) : (
        <div className="stack stack--sm">
          <p className="critical-text">info_filter gate 关闭：/api/info-filter 扩展路由未注册（404），过滤规则不会生效。</p>
          <Alert tone="critical" title="InfoFilter 路由不可用" action={<Button size="sm" variant="outline" onClick={() => setFeatureGate('info_filter', true)}>重新开启 info_filter</Button>}>
            关闭 gate 后过滤接口返回 404，候选条目将绕过 L0–L2 过滤直接进入后续管线。
          </Alert>
        </div>
      )}
    </Card>
  )
}

function ProxySettings() {
  const { toast } = useToast()
  const [host, setHost] = useState('127.0.0.1')
  const [port, setPort] = useState('7890')
  const [bypass, setBypass] = useState('localhost,127.0.0.1,.internal')
  const [hostError, setHostError] = useState('')
  const [portError, setPortError] = useState('')
  const [testResult, setTestResult] = useState<{ ok: boolean; text: string } | null>(null)

  const validate = () => {
    const okHost = host.trim().length > 0
    const okPort = isValidPort(port)
    setHostError(okHost ? '' : '代理 host 不能为空')
    setPortError(okPort ? '' : '端口必须是 1–65535 之间的整数')
    return okHost && okPort
  }

  return (
    <Card title="ProxySettings 出站代理" subtitle="代理表单本地校验与模拟测试结果；不修改系统环境变量">
      <div className="stack stack--sm">
        <div className="grid grid--2">
          <TextField label="代理 host" value={host} onChange={(e) => { setHost(e.target.value); setHostError('') }} error={hostError || undefined} placeholder="127.0.0.1" />
          <TextField label="代理 port（1–65535）" type="number" value={port} onChange={(e) => { setPort(e.target.value); setPortError('') }} error={portError || undefined} placeholder="7890" />
        </div>
        <TextField label="bypass 直连名单（逗号分隔）" value={bypass} onChange={(e) => setBypass(e.target.value)} hint="匹配 bypass 的域名或网段不走出站代理" />
        <div className="cluster">
          <Button
            variant="outline"
            onClick={() => {
              const ok = validate()
              if (!ok) {
                setTestResult({ ok: false, text: '本地参数校验未通过：请检查 host 非空且 port 为 1–65535 的整数。' })
                return
              }
              const bypassCount = bypass.split(',').map((s) => s.trim()).filter(Boolean).length
              setTestResult({ ok: true, text: `本地校验通过：代理 ${host.trim()}:${port.trim()} 格式合法，bypass 规则 ${bypassCount} 条。未发出任何代理连接测试网络包。` })
            }}
          >
            本地测试代理
          </Button>
          <Button
            variant="primary"
            onClick={() => {
              if (!validate()) {
                toast({ title: '代理参数校验未通过', description: '请修正 host 与 1–65535 端口后再保存。', tone: 'critical' })
                return
              }
              toast({ title: '代理配置已保存（本地）', description: `已记录 ${host.trim()}:${port.trim()} 到页面本地状态。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
            }}
          >
            保存代理设置
          </Button>
        </div>
        {testResult ? (
          <Alert tone={testResult.ok ? 'success' : 'critical'} title={testResult.ok ? '本地测试结果（未发起网络连接）' : '代理参数校验失败'}>
            {testResult.text}
          </Alert>
        ) : (
          <p className="muted text-xs">点击「本地测试代理」查看本地校验结果；演示不会向代理服务器发起真实 CONNECT 请求。</p>
        )}
      </div>
    </Card>
  )
}

function MCPSettingsCard() {
  const { featureGates, mcpServerEnabled, setMcpServerEnabled } = useDemoContext()
  const { toast } = useToast()
  const [filter, setFilter] = useState<'all' | 'read' | 'write'>('all')

  const readCount = MCP_TOOLS_STATIC.filter((t) => t.category === 'read').length
  const writeCount = MCP_TOOLS_STATIC.filter((t) => t.category === 'write').length
  const filtered = MCP_TOOLS_STATIC.filter((t) => filter === 'all' || t.category === filter)

  const exportTools = () => {
    const payload = {
      schema: 'secnews-mcp-tools-static/1',
      source: 'backend MCP_TOOLS registry（静态样本导出）',
      total: MCP_TOOLS_STATIC.length,
      read: readCount,
      write: writeCount,
      demo_server_enabled: mcpServerEnabled,
      tools: MCP_TOOLS_STATIC,
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' })
    downloadLocalBlob(blob, 'secnews-mcp-tools-21.json')
    toast({ title: 'MCP 工具 JSON 已导出', description: `已在本地生成并下载 21 个工具的 .json 清单文件（读 ${readCount} 个 + 写 ${writeCount} 个）。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  const columns: Column<McpToolMeta>[] = [
    { key: 'name', header: '工具名称', render: (t) => <code className="mono">{t.name}</code> },
    { key: 'category', header: '读写类型', render: (t) => <Badge tone={t.category === 'read' ? 'info' : 'warning'}>{t.category === 'read' ? '读' : '写'}</Badge> },
    { key: 'description', header: '说明', render: (t) => <span className="text-sm">{t.description}</span> },
    { key: 'route', header: '映射接口', render: (t) => <span className="mono text-xs wrap-anywhere">{t.method} {t.path}</span> },
  ]

  return (
    <Card
      title="MCPSettingsCard · MCP Server 与工具面"
      subtitle="21 个工具静态清单（14 读 7 写），与后端 MCP_TOOLS 注册表一致，不含已退役工具"
      actions={<Button size="sm" variant="primary" leadingIcon="download" onClick={exportTools}>导出工具 JSON</Button>}
    >
      <div className="stack">
        <Alert tone="info" title="mcp gate 是兼容键，MCP 服务本体由独立配置控制">
          <p><code className="mono">feature_gates.toml</code> 中的 <code className="mono">mcp</code> gate 仅为兼容保留键（影响 /api/mcp/* 调试路由语义）；MCP Server 本体是否挂载由独立配置 <code className="mono">config.feature_mcp</code>（<code className="mono">is_mcp_enabled()</code>）控制，两键语义不同源、不可合并。下方开关绑定演示上下文独立的 mcpServerEnabled。</p>
        </Alert>

        <div className="grid grid--2">
          <div className="surface-subtle-box">
            <Switch
              label="MCP Server 本体开关（mcpServerEnabled）"
              description="绑定演示上下文 mcpServerEnabled / setMcpServerEnabled，仅改内存状态"
              checked={mcpServerEnabled}
              onCheckedChange={(next) => {
                setMcpServerEnabled(next)
                toast({ title: `MCP Server 本地开关已${next ? '开启' : '关闭'}`, description: `mcpServerEnabled=${String(next)}。${LOCAL_ONLY_NOTE}，真实服务需重启后端按 config.feature_mcp 挂载。`, tone: 'info' })
              }}
            />
          </div>
          <KeyValueList
            columns={1}
            items={[
              { label: 'extensions.mcp 兼容键（featureGates.mcp）', value: <span className="mono">{String(featureGates.mcp)}</span> },
              { label: 'MCP Server 本体开关（本地演示）', value: <Badge tone={mcpServerEnabled ? 'success' : 'neutral'}>{mcpServerEnabled ? '开启（本地演示）' : '关闭（默认）'}</Badge> },
            ]}
          />
        </div>

        <Toolbar end={<span className="mono text-xs muted">显示 {filtered.length} / {MCP_TOOLS_STATIC.length} 个工具（读 {readCount} 个 · 写 {writeCount} 个）</span>}>
          <SegmentedControl<'all' | 'read' | 'write'>
            ariaLabel="MCP 工具读写筛选"
            size="sm"
            value={filter}
            onChange={setFilter}
            options={[
              { value: 'all', label: '全部', count: 21 },
              { value: 'read', label: '读工具', count: 14 },
              { value: 'write', label: '写工具', count: 7 },
            ]}
          />
        </Toolbar>
        <DataTable<McpToolMeta> caption="MCP 21 个工具静态清单" rowKey="name" rows={filtered} columns={columns} />
      </div>
    </Card>
  )
}

/* ---------------------------------- AI ---------------------------------- */

function AiPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listProviders(), source.listGates()]), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? 'AI 模型池与开关元数据加载失败'} onRetry={query.reload} />
  return <AiLoaded key={resetVersion} initialProviders={query.data[0]} gates={query.data[1]} />
}

function AiLoaded({ initialProviders, gates }: { initialProviders: ProviderSample[]; gates: FeatureGateSample[] }) {
  const { toast } = useToast()
  const [providers, setProviders] = useState<ProviderSample[]>(initialProviders)
  const [scenarioMap, setScenarioMap] = useState<Record<'deep_read' | 'classify' | 'summary', string>>(() => {
    const byTier = (tier: ProviderSample['tier']) => initialProviders.find((p) => p.tier === tier)?.id ?? initialProviders[0]?.id ?? ''
    return { deep_read: byTier('deep'), classify: byTier('light'), summary: byTier('light') }
  })
  const [providerModalOpen, setProviderModalOpen] = useState(false)
  const [provName, setProvName] = useState('')
  const [provEnv, setProvEnv] = useState('')
  const [provNameError, setProvNameError] = useState('')
  const [provEnvError, setProvEnvError] = useState('')

  const envOptions = providers.map((p) => ({ value: p.id, label: `${p.name}（${p.tier} · ${p.id}）` }))

  const columns: Column<ProviderSample>[] = [
    {
      key: 'name',
      header: '模型 / 层级 / 密钥环境变量',
      sortValue: (p) => p.name,
      width: '270px',
      render: (p) => (
        <div className="stack stack--sm">
          <div className="cluster cluster--tight">
            <strong>{p.name}</strong>
            <Badge tone={p.tier === 'deep' ? 'accent' : p.tier === 'light' ? 'info' : 'neutral'}>{p.tier}</Badge>
          </div>
          <div className="mono muted text-2xs">{p.id}</div>
          <div className="mono muted text-2xs">{/^[A-Z][A-Z0-9_]*$/.test(p.env_ref) ? p.env_ref : '本地兼容端点（无 env 密钥引用）'}</div>
        </div>
      ),
    },
    { key: 'success_rate', header: '成功率', sortValue: (p) => p.success_rate ?? -1, align: 'right', render: (p) => <span className="mono">{p.success_rate === null ? '未评估' : `${p.success_rate.toFixed(1)}%`}</span> },
    { key: 'p95_ms', header: 'P95 延迟', sortValue: (p) => p.p95_ms ?? 0, align: 'right', render: (p) => <span className="mono">{p.p95_ms === null ? '—' : `${p.p95_ms} ms`}</span> },
    { key: 'circuit_state', header: '断路器', render: (p) => <Badge tone={p.circuit_state === 'closed' ? 'success' : p.circuit_state === 'half_open' ? 'warning' : 'critical'} dot>{statusLabel(p.circuit_state)}</Badge> },
    { key: 'scenarios', header: '场景标签', width: '170px', render: (p) => <div className="cluster cluster--tight">{p.scenarios.length ? p.scenarios.map((s) => <Tag key={s}>{s}</Tag>) : <span className="muted text-xs">未绑定场景</span>}</div> },
    {
      key: 'actions',
      header: '操作',
      align: 'right',
      render: (p) => (
        <Button size="sm" variant="outline" onClick={() => { setProviders((prev) => prev.map((item) => (item.id === p.id ? { ...item, circuit_state: 'closed' } : item))); toast({ title: '断路器已重置为 closed', description: `已将 ${p.name} 的 circuit_state 本地改为 'closed'。${LOCAL_ONLY_NOTE}。`, tone: 'success' }) }}>重置</Button>
      ),
    },
  ]

  const addProvider = () => {
    const okName = provName.trim().length > 0
    const envName = provEnv.trim()
    const okEnv = /^[A-Z][A-Z0-9_]{2,}$/.test(envName)
    setProvNameError(okName ? '' : '显示名不能为空')
    setProvEnvError(okEnv ? '' : '环境变量名须匹配 ^[A-Z][A-Z0-9_]{2,}$（禁止填写密钥明文）')
    if (!okName || !okEnv) return

    const created: ProviderSample = {
      id: `prov-local-${Date.now().toString(36)}`,
      name: provName.trim(),
      tier: 'light',
      enabled: true,
      status: 'not_evaluated',
      success_rate: null,
      p95_ms: null,
      scenarios: [],
      circuit_state: 'closed',
      env_ref: envName,
    }
    setProviders((prev) => [...prev, created])
    setProviderModalOpen(false)
    setProvName('')
    setProvEnv('')
    toast({ title: 'Provider 已加入本地列表', description: `已保存显示名「${created.name}」与环境变量名 ${created.env_ref}（未评估连通性）。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  return (
    <div className="stack stack--lg">
      <SectionHeader title="AI 引擎与 Feature Gates" subtitle="模型池断路器、场景映射与 9 个扩展 Feature Gates" />

      <Card
        title="模型池（Model Pool）"
        subtitle={`env_ref 仅展示环境变量名引用，永不显示密钥值；断路器重置仅改本地列表（共 ${providers.length} 个 Provider）`}
        actions={<Button size="sm" variant="primary" leadingIcon="plus" onClick={() => { setProvName(''); setProvEnv(''); setProvNameError(''); setProvEnvError(''); setProviderModalOpen(true) }}>添加 Provider</Button>}
        flush
      >
        <div className="p-md"><DataTable<ProviderSample> caption="AI 模型池表格" rowKey="id" rows={providers} columns={columns} /></div>
      </Card>

      <Card
        title="场景模型映射"
        subtitle="为 deep_read / classify / summary 指定模型池 id（本地 state）"
        actions={<Button size="sm" variant="primary" onClick={() => toast({ title: '场景模型映射已保存（本地）', description: `deep_read=${scenarioMap.deep_read}，classify=${scenarioMap.classify}，summary=${scenarioMap.summary}。${LOCAL_ONLY_NOTE}。`, tone: 'success' })}>保存映射</Button>}
      >
        <div className="grid grid--3">
          <SelectField label="deep_read（深度阅读）" value={scenarioMap.deep_read} onChange={(e) => setScenarioMap((prev) => ({ ...prev, deep_read: e.target.value }))} options={envOptions} hint={`模型池 id：${scenarioMap.deep_read}`} />
          <SelectField label="classify（自动分类）" value={scenarioMap.classify} onChange={(e) => setScenarioMap((prev) => ({ ...prev, classify: e.target.value }))} options={envOptions} hint={`模型池 id：${scenarioMap.classify}`} />
          <SelectField label="summary（摘要生成）" value={scenarioMap.summary} onChange={(e) => setScenarioMap((prev) => ({ ...prev, summary: e.target.value }))} options={envOptions} hint={`模型池 id：${scenarioMap.summary}`} />
        </div>
      </Card>

      <FeatureGatesPanel gates={gates} />

      <Modal
        open={providerModalOpen}
        onClose={() => setProviderModalOpen(false)}
        title="添加 Provider（仅收显示名与环境变量名）"
        description="密钥 env-only：平台只记录环境变量名，不在页面、数据库或日志中保存密钥明文"
        footer={
          <>
            <Button variant="ghost" onClick={() => setProviderModalOpen(false)}>取消</Button>
            <Button variant="primary" onClick={addProvider}>添加 Provider</Button>
          </>
        }
      >
        <div className="stack">
          <Alert tone="info" title="禁止填写密钥明文">
            本表单不接收 API Key 明文。密钥须由运维预先配置在服务端环境变量中（env-only），此处仅填写该环境变量的名称引用。
          </Alert>
          <TextField label="显示名" required value={provName} onChange={(e) => { setProvName(e.target.value); if (e.target.value.trim()) setProvNameError('') }} error={provNameError || undefined} placeholder="例如：Internal Reasoning Provider" />
          <TextField label="环境变量名" required value={provEnv} onChange={(e) => { setProvEnv(e.target.value); if (/^[A-Z][A-Z0-9_]{2,}$/.test(e.target.value.trim())) setProvEnvError('') }} error={provEnvError || undefined} hint="格式正则：^[A-Z][A-Z0-9_]{2,}$（如 LLM_PROVIDER_X_KEY）" placeholder="LLM_PROVIDER_X_KEY" autoComplete="off" />
        </div>
      </Modal>
    </div>
  )
}

function FeatureGatesPanel({ gates }: { gates: FeatureGateSample[] }) {
  const { featureGates, setFeatureGate, resetDemo } = useDemoContext()
  const { toast } = useToast()
  return (
    <Card
      title="FeatureGates 扩展开关面板"
      subtitle={`来自 source.listGates() 的 ${gates.length} 个 gate 元数据，enabled 状态实时读取 featureGates[key]`}
      actions={
        <Button
          size="sm"
          variant="outline"
          leadingIcon="refresh"
          onClick={() => {
            resetDemo()
            toast({ title: '已重置为初始样本', description: `已调用 resetDemo()：全部 gate、MCP 本地开关恢复初始，同时演示场景 scenario 也被重置为 normal。${LOCAL_ONLY_NOTE}。`, tone: 'info' })
          }}
        >
          重置为初始样本
        </Button>
      }
    >
      <div className="stack">
        <Alert tone="warning" title="Feature Gate 生效范围说明">
          后端路由注册为启动期快照，修改后需重启后端才改变 HTTP 注册；调度任务按当前 gate 过滤；本演示仅改前端上下文。
        </Alert>
        <div className="grid grid--2">
          {gates.map((gate) => {
            const enabled = featureGates[gate.key] ?? gate.enabled
            return (
              <div key={gate.key} className="surface-subtle-box">
                <Switch
                  label={gate.label}
                  description={gate.description}
                  checked={enabled}
                  onCheckedChange={(next) => setFeatureGate(gate.key, next)}
                />
                <div className="cluster cluster--tight mt-xs">
                  <code className="mono text-xs">{gate.key}</code>
                  <Badge tone="neutral">{gate.scope}</Badge>
                  {gate.compat ? <Badge tone="info">兼容键</Badge> : null}
                </div>
                <p className="muted text-xs mt-xs">影响范围：{gate.affects}</p>
              </div>
            )
          })}
        </div>
        <p className="muted text-xs">提示：点击右上角「重置为初始样本」调用 resetDemo() 时，除了重置全部开关，也会把顶部全局 scenario 重置回 normal。</p>
      </div>
    </Card>
  )
}

/* -------------------------------- Polling ------------------------------- */

const POLLING_BASE_MS = new Date('2026-12-31T00:30:00Z').getTime()

function PollingPanel() {
  const { resetVersion } = useDemoContext()
  return <PollingInner key={resetVersion} />
}

function PollingInner() {
  const { toast } = useToast()
  const [intervalText, setIntervalText] = useState('15')
  const [concurrency, setConcurrency] = useState('4')
  const [sseEnabled, setSseEnabled] = useState(true)

  const trimmed = intervalText.trim()
  const intervalValue = Number(trimmed)
  const intervalValid = trimmed !== '' && Number.isFinite(intervalValue) && intervalValue >= 5 && intervalValue <= 240
  const futureTimes = intervalValid
    ? Array.from({ length: 5 }, (_, i) => formatFullDateTime(new Date(POLLING_BASE_MS + (i + 1) * intervalValue * 60_000).toISOString()))
    : []

  return (
    <div className="stack stack--lg">
      <SectionHeader title="轮询策略" subtitle="采集间隔、调度并发与 SSE 推送偏好（仅本地计算与保存演示）" />
      <div className="grid grid--7-5">
        <Card title="轮询参数表单" subtitle="采集间隔合法范围 5–240 分钟">
          <div className="stack">
            <TextField
              label="采集间隔（分钟）"
              type="number"
              required
              value={intervalText}
              onChange={(e) => setIntervalText(e.target.value)}
              error={intervalValid ? undefined : '采集间隔非法：请输入 5–240 分钟之间的数字'}
              hint="合法范围 5–240 分钟；低于 5 分钟会加重源站与限流压力"
            />
            <SelectField
              label="调度并发数"
              value={concurrency}
              onChange={(e) => setConcurrency(e.target.value)}
              options={[
                { value: '1', label: '1 并发（保守串行）' },
                { value: '2', label: '2 并发' },
                { value: '4', label: '4 并发（推荐默认）' },
                { value: '8', label: '8 并发（高吞吐）' },
              ]}
            />
            <Switch
              label="SSE 实时进度推送"
              description="开启后前端订阅采集与流水线 SSE 事件流（本地偏好）"
              checked={sseEnabled}
              onCheckedChange={setSseEnabled}
            />
            <div className="cluster">
              <Button
                variant="primary"
                onClick={() => {
                  if (!intervalValid) {
                    toast({ title: '轮询参数非法，未保存', description: '采集间隔须为 5–240 之间的数字，请修正后重试。', tone: 'critical' })
                    return
                  }
                  toast({ title: '轮询策略已保存（本地）', description: `间隔 ${intervalValue} 分钟 · 并发 ${concurrency} · SSE ${sseEnabled ? '开启' : '关闭'}。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
                }}
              >
                保存轮询策略
              </Button>
            </div>
          </div>
        </Card>

        <Card title="未来 5 个预计执行时刻" subtitle={`基于固定演示基准时刻 ${formatFullDateTime('2026-12-31T00:30:00Z')}（Asia/Shanghai）实时推算`}>
          {intervalValid ? (
            <ol className="plain-list">
              {futureTimes.map((time, index) => (
                <li key={time} className="surface-subtle-box split">
                  <span className="secondary text-sm">第 {index + 1} 个周期</span>
                  <strong className="mono">{time}</strong>
                </li>
              ))}
            </ol>
          ) : (
            <Alert tone="warning" title="无法计算预计执行时刻">请先输入 5–240 范围内的合法采集间隔。</Alert>
          )}
          <p className="muted text-xs mt-sm">此处只按算术间隔推算时刻，不解析后端真实 cron 表达式，也不会向调度器注册任务。</p>
        </Card>
      </div>
    </div>
  )
}

/* -------------------------------- Notify -------------------------------- */

type ExportColKey = 'title' | 'source' | 'time' | 'score'

function escapeCsvCell(value: string | number): string {
  const raw = String(value)
  const safe = /^[=+\-@]/.test(raw) ? `'${raw}` : raw
  return `"${safe.replace(/"/g, '""')}"`
}

function NotifyPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(
    () => Promise.all([source.getDashboardExtras(), source.listHotspots({ limit: 10 })]),
    [source, resetVersion],
  )
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '通知与导出样本加载失败'} onRetry={query.reload} />
  return <NotifyLoaded key={resetVersion} rejections={query.data[0].rejections} exportItems={query.data[1].items} />
}

function NotifyLoaded({ rejections, exportItems }: { rejections: RejectionRow[]; exportItems: HotspotItem[] }) {
  const { toast } = useToast()
  const [exportCols, setExportCols] = useState<Record<ExportColKey, boolean>>({ title: true, source: true, time: true, score: true })
  const [channels, setChannels] = useState({ webhook: true, email: false, inapp: true })

  const columnDefs: Array<{ key: ExportColKey; label: string; cell: (item: HotspotItem) => string | number }> = [
    { key: 'title', label: '标题', cell: (item) => item.title },
    { key: 'source', label: '来源', cell: (item) => item.source },
    { key: 'time', label: '时间', cell: (item) => formatFullDateTime(item.published_at) },
    { key: 'score', label: '分数', cell: (item) => item.score ?? 0 },
  ]

  const downloadCsv = () => {
    const activeDefs = columnDefs.filter((c) => exportCols[c.key])
    if (activeDefs.length === 0) {
      toast({ title: '未选择任何导出列', description: '请至少勾选标题、来源、时间或分数中的一列。', tone: 'warning' })
      return
    }
    const header = activeDefs.map((c) => escapeCsvCell(c.label)).join(',')
    const lines = exportItems.map((item) => activeDefs.map((c) => escapeCsvCell(c.cell(item))).join(','))
    const csv = [header, ...lines].join('\r\n')
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' })
    downloadLocalBlob(blob, 'secnews-export-demo.csv')
    toast({
      title: 'CSV 已真实生成并开始下载',
      description: `本地 Blob 生成 ${exportItems.length} 行 UTF-8 CSV 文件；不生成伪造 xlsx。${LOCAL_ONLY_NOTE}。`,
      tone: 'success',
    })
  }

  return (
    <div className="stack stack--lg">
      <SectionHeader title="通知与输出" subtitle="真实本地下载 CSV、拒收回放日志查看与告警通道测试边界" />

      <Card title="导出卡（真实本地 CSV 下载）" subtitle="勾选需要导出的列；文件由浏览器本地 Blob 直接生成，不请求后端" actions={<Badge tone="success">CSV 真实可用</Badge>}>
        <div className="stack">
          <div className="grid grid--4">
            {columnDefs.map((c) => (
              <Checkbox key={c.key} label={c.label} checked={exportCols[c.key]} onChange={(e) => setExportCols((prev) => ({ ...prev, [c.key]: e.target.checked }))} />
            ))}
          </div>
          <div className="cluster">
            <Button variant="primary" leadingIcon="download" onClick={downloadCsv}>本地生成并下载 CSV</Button>
          </div>
          <Alert tone="info" title="CSV 与 xlsx 边界说明">
            本演示只真实生成 CSV 文件（带 UTF-8 BOM，Excel 可直接打开），不生成假 xlsx；生产环境的 Excel 导出由服务端接口 <code className="mono">/api/export/xlsx</code> 提供。CSV 使用当前会话的 {exportItems.length} 条资讯样本数据。
          </Alert>
        </div>
      </Card>

      <RejectionLogTable rejections={rejections} />

      <Card title="告警通道" subtitle="通道启用开关本地切换；测试按钮不会向外部地址或邮箱发送消息">
        <div className="stack">
          {([
            { key: 'webhook' as const, label: 'Webhook 通道', desc: '企业 Webhook 机器人推送（演示不配置真实地址）' },
            { key: 'email' as const, label: '邮件通道', desc: 'SMTP 邮件告警投递（演示不连接 SMTP 服务）' },
            { key: 'inapp' as const, label: '站内通知通道', desc: '工作台顶部与待办中心的站内提醒' },
          ]).map((ch) => (
            <div key={ch.key} className="surface-subtle-box split">
              <Switch label={ch.label} description={ch.desc} checked={channels[ch.key]} onCheckedChange={(next) => setChannels((prev) => ({ ...prev, [ch.key]: next }))} />
              <Button size="sm" variant="outline" leadingIcon="send" onClick={() => toast({ title: '测试通道未外发', description: `「${ch.label}」测试消息未外发：未调用任何外部 Webhook、SMTP 或站内推送接口。${LOCAL_ONLY_NOTE}。`, tone: 'info' })}>测试通道</Button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}

function RejectionLogTable({ rejections }: { rejections: RejectionRow[] }) {
  const [keyword, setKeyword] = useState('')
  const [selected, setSelected] = useState<RejectionRow | null>(null)
  const q = keyword.trim().toLowerCase()
  const filtered = rejections.filter((r) => !q || `${r.id} ${r.title} ${r.source} ${r.rule} ${r.reason}`.toLowerCase().includes(q))

  return (
    <Card title="RejectionLog 拒收日志" subtitle={`来源 source.getDashboardExtras() → rejections；点击任意行打开右侧详情抽屉（匹配 ${filtered.length} 条）`} flush>
      <div className="p-md stack">
        <Toolbar end={<span className="muted text-xs">支持标题 / 来源 / 规则 / 原因检索</span>}>
          <SearchInput value={keyword} onChange={(e) => setKeyword(e.target.value)} onClear={() => setKeyword('')} placeholder="搜索拒收标题、规则或原因…" />
        </Toolbar>
        <DataTable<RejectionRow>
          caption="拒收日志表"
          rowKey="id"
          rows={filtered}
          onRowClick={(row) => setSelected(row)}
          columns={[
            { key: 'id', header: 'ID', render: (r) => <code className="mono text-xs">{r.id}</code> },
            { key: 'title', header: '标题', render: (r) => <strong className="text-sm">{r.title}</strong> },
            { key: 'source', header: '来源', render: (r) => r.source },
            { key: 'stage', header: '阶段', render: (r) => <Badge tone={r.stage === 'L0' ? 'critical' : r.stage === 'L1' ? 'warning' : 'accent'}>{r.stage}</Badge> },
            { key: 'rule', header: '命中规则', render: (r) => <span className="text-sm">{r.rule}</span> },
            { key: 'replayable', header: '可回放', render: (r) => <Badge tone={r.replayable ? 'info' : 'neutral'}>{r.replayable ? '可回放' : '不可回放'}</Badge> },
            { key: 'rejected_at', header: '拒收时间', render: (r) => <span className="mono text-xs">{formatDateTime(r.rejected_at)}</span> },
          ]}
        />
      </div>
      <Drawer open={selected !== null} onClose={() => setSelected(null)} title={selected?.title ?? '拒收详情'} description={selected ? `${selected.id} · ${selected.stage} 阶段拒收` : undefined}>
        {selected ? (
          <div className="stack">
            <KeyValueList
              columns={1}
              items={[
                { label: '记录 ID', value: selected.id, mono: true },
                { label: '来源信源', value: selected.source },
                { label: '命中规则', value: selected.rule },
                { label: '拒收阶段', value: selected.stage, mono: true },
                { label: '拒收时间', value: formatFullDateTime(selected.rejected_at), mono: true },
                { label: '回放资格', value: selected.replayable ? '满足回放条件（演示不执行回放）' : '不满足回放条件（去重或敏感信息拦截）' },
              ]}
            />
            <Card title="拒收原因"><p className="text-pretty">{selected.reason}</p></Card>
            <Alert tone="info" title="只读详情说明">此处仅展示静态拒收样本详情；真实重放需在质量校对室调用后端重放接口。</Alert>
          </div>
        ) : null}
      </Drawer>
    </Card>
  )
}

/* -------------------------------- Tasks --------------------------------- */

function TasksPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(
    () => Promise.all([source.listAlerts(), source.listJobs(), source.getDashboardExtras()]),
    [source, resetVersion],
  )
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '告警规则与调度任务加载失败'} onRetry={query.reload} />
  return <TasksLoaded key={resetVersion} initialAlerts={query.data[0]} jobs={query.data[1]} opsRuns={query.data[2].opsRuns} />
}

function TasksLoaded({ initialAlerts, jobs, opsRuns }: { initialAlerts: AlertRuleSample[]; jobs: ScheduledJobSample[]; opsRuns: OpsRunRow[] }) {
  const { toast } = useToast()
  const [alerts, setAlerts] = useState<AlertRuleSample[]>(initialAlerts)
  const [statusFilter, setStatusFilter] = useState('all')
  const [pendingJob, setPendingJob] = useState<ScheduledJobSample | null>(null)

  const totalUnread = alerts.reduce((sum, a) => sum + a.unread, 0)

  const markAllRead = () => {
    const snapshot = alerts.map((a) => a.unread)
    setAlerts((prev) => prev.map((a) => ({ ...a, unread: 0 })))
    toast({
      title: '全部告警规则已标为已读',
      description: `已将未读总数从 ${snapshot.reduce((s, n) => s + n, 0)} 清零。${LOCAL_ONLY_NOTE}。`,
      tone: 'info',
      actionLabel: '撤销',
      onAction: () => {
        setAlerts((prev) => prev.map((a, idx) => ({ ...a, unread: snapshot[idx] ?? a.unread })))
      },
    })
  }

  const filteredJobs = jobs.filter((j) => statusFilter === 'all' || j.last_status === statusFilter)
  const filteredRuns = opsRuns.filter((r) => statusFilter === 'all' || r.status === statusFilter)

  const jobColumns: Column<ScheduledJobSample>[] = [
    { key: 'name', header: '任务名称', render: (j) => <div><strong>{j.name}</strong><div className="mono text-xs muted">{j.id}</div></div> },
    { key: 'schedule', header: '调度计划', render: (j) => <code className="mono text-xs">{j.schedule}</code> },
    { key: 'gate', header: '归属 gate', render: (j) => (j.gate ? <Badge tone="neutral">{j.gate}</Badge> : <span className="muted text-xs">core</span>) },
    { key: 'last_status', header: '上次状态', render: (j) => <StatusBadge status={j.last_status} label={statusLabel(j.last_status)} /> },
    { key: 'last_run_at', header: '上次运行', render: (j) => <span className="mono text-xs">{formatDateTime(j.last_run_at)}</span> },
    { key: 'next_run_at', header: '下次预计', render: (j) => <span className="mono text-xs">{formatDateTime(j.next_run_at)}</span> },
    {
      key: 'actions',
      header: '手动执行',
      align: 'right',
      render: (j) => <Button size="sm" variant="outline" leadingIcon="play" onClick={() => setPendingJob(j)}>手动执行</Button>,
    },
  ]

  const runColumns: Column<OpsRunRow>[] = [
    { key: 'id', header: '运行 ID', render: (r) => <code className="mono text-xs">{r.id}</code> },
    { key: 'job', header: 'Job', render: (r) => <code className="mono text-xs">{r.job}</code> },
    { key: 'started_at', header: '开始时间', render: (r) => <span className="mono text-xs">{formatDateTime(r.started_at)}</span> },
    { key: 'duration_ms', header: '耗时', align: 'right', render: (r) => <span className="mono">{r.duration_ms} ms</span> },
    { key: 'status', header: '状态', render: (r) => <StatusBadge status={r.status} label={statusLabel(r.status)} /> },
    { key: 'detail', header: '账本详情', render: (r) => <span className="text-sm">{r.detail}</span> },
  ]

  return (
    <div className="stack stack--lg">
      <SectionHeader title="定时任务与告警规则" subtitle="任务账本来自 listJobs() 与 getDashboardExtras().opsRuns" />

      <Card
        title="告警规则列表（listAlerts）"
        subtitle={`当前未读告警合计 ${totalUnread} 条；开关与已读状态均为本地 state（共 ${alerts.length} 条规则）`}
        actions={<Button size="sm" variant="primary" leadingIcon="check" onClick={markAllRead}>全部标为已读</Button>}
      >
        <div className="stack">
          {alerts.map((rule) => (
            <div key={rule.id} className="surface-subtle-box">
              <div className="split">
                <Switch
                  compact
                  label={rule.name}
                  description={`${rule.metric} · 阈值 ${rule.threshold} · ${rule.channel}`}
                  checked={rule.enabled}
                  onCheckedChange={(next) => {
                    setAlerts((prev) => prev.map((a) => (a.id === rule.id ? { ...a, enabled: next } : a)))
                  }}
                />
                <div className="cluster cluster--tight">
                  <Badge tone={rule.unread > 0 ? 'warning' : 'neutral'}>未读 {rule.unread}</Badge>
                  <span className="mono text-xs muted">最近触发 {rule.last_triggered_at ? formatDateTime(rule.last_triggered_at) : '从未触发'}</span>
                </div>
              </div>
            </div>
          ))}
          <p className="muted text-xs">提示：切换规则启用开关只改当前会话本地 state（{LOCAL_ONLY_NOTE}）。</p>
        </div>
      </Card>

      <Card title="OpsRuns 与任务账本" subtitle="列表与运行记录共用下方状态筛选器" flush>
        <div className="p-md stack">
          <Toolbar end={<Badge tone="neutral">状态筛选：{statusFilter === 'all' ? '全部' : statusLabel(statusFilter)}</Badge>}>
            <SelectField
              label="运行状态筛选"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              options={[
                { value: 'all', label: '全部状态' },
                { value: 'succeeded', label: '已成功（succeeded）' },
                { value: 'failed', label: '失败（failed）' },
                { value: 'partial', label: '部分完成（partial）' },
                { value: 'running', label: '运行中（running）' },
              ]}
            />
          </Toolbar>

          <SectionHeader level={3} title="定时任务账本（Scheduled Jobs）" subtitle={`这是从 56 个注册 job 中抽取的 12 个重点样本（当前筛选显示 ${filteredJobs.length} 条）`} />
          <DataTable<ScheduledJobSample> caption="定时任务样本表" rowKey="id" rows={filteredJobs} columns={jobColumns} />

          <Divider label="OpsRuns 执行记录账本" />

          <SectionHeader level={3} title="OpsRuns 最近运行记录" subtitle={`来自 getDashboardExtras().opsRuns，共 ${opsRuns.length} 条静态样本（当前筛选显示 ${filteredRuns.length} 条）`} />
          <DataTable<OpsRunRow> caption="OpsRuns 执行账本表" rowKey="id" rows={filteredRuns} columns={runColumns} />
        </div>
      </Card>

      <Modal
        open={pendingJob !== null}
        onClose={() => setPendingJob(null)}
        title={pendingJob ? `手动执行确认：${pendingJob.name}` : '手动执行确认'}
        description="演示环境未连接调度器"
        footer={
          <>
            <Button variant="ghost" onClick={() => setPendingJob(null)}>取消</Button>
            <Button
              variant="primary"
              onClick={() => {
                setPendingJob(null)
                toast({ title: '未触发真实 job', description: '未连接调度器：本次确认没有向任何任务队列投递任务，也没有新增或伪造运行日志。', tone: 'warning' })
              }}
            >
              确认执行（仅演示）
            </Button>
          </>
        }
      >
        <Alert tone="warning" title="未连接调度器，不会写入运行日志">
          当前演示前端未连接后端 APScheduler / 调度进程，确认后不会触发真实 job、不会伪造成功状态，也不会向 OpsRuns 表插入记录。
        </Alert>
      </Modal>
    </div>
  )
}

/* --------------------------------- Data --------------------------------- */

interface RetentionPolicyRow {
  id: string
  tier: string
  scope: string
  retention: string
  action: string
}

const RETENTION_ROWS: RetentionPolicyRow[] = [
  { id: 'ret-hot', tier: 'HOT 热层', scope: '近 30 天采集原文、研判上下文与索引', retention: '30 天滚动窗口', action: '到期归档迁移至 WARM 温层' },
  { id: 'ret-warm', tier: 'WARM 温层', scope: '31–180 天情报摘要、实体与知识引用', retention: '150 天滚动窗口', action: '到期迁移至 COLD 冷存索引' },
  { id: 'ret-cold', tier: 'COLD 冷层', scope: '180 天以上历史批次、审计与证据哈希快照', retention: '3 年合规留存样本', action: '默认保留索引与哈希，物理清档需人工审批' },
  { id: 'ret-cache', tier: '非安全缓存', scope: 'LLM 中间摘要缓存、解析临时片段（非证据）', retention: '7–14 天 TTL', action: '过期后按 dry-run 预览清理' },
]

function DataPanel() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '存储与脏数据样本加载失败'} onRetry={query.reload} />
  return <DatabaseMaintenance key={resetVersion} extras={query.data} />
}

function DatabaseMaintenance({ extras }: { extras: DashboardExtras }) {
  const { toast } = useToast()
  const [pendingDanger, setPendingDanger] = useState<{ title: string; path: string; note: string } | null>(null)
  const [apiPreview, setApiPreview] = useState<{ method: 'POST'; path: string; dry_run: true } | null>(null)

  const dirtyColumns: Column<DirtyRow>[] = [
    { key: 'category', header: '类别', render: (r) => <strong className="text-sm">{r.category}</strong> },
    { key: 'count', header: '影响条数', sortValue: (r) => r.count, align: 'right', render: (r) => <span className="mono">{r.count}</span> },
    { key: 'sample_ref', header: '样本引用', render: (r) => <code className="mono text-xs wrap-anywhere">{r.sample_ref}</code> },
    { key: 'risk', header: '风险', render: (r) => <Badge tone={riskTone(r.risk)}>{r.risk}风险</Badge> },
    { key: 'suggested_action', header: '建议动作', render: (r) => <span className="text-sm">{r.suggested_action}</span> },
  ]

  return (
    <div className="stack stack--lg">
      <SectionHeader title="数据与隐私（DatabaseMaintenance）" subtitle="三库存储分层、保留策略、清理预演与二次确认危险区" />

      <div>
        <div className="split mt-sm">
          <SectionHeader level={3} title="数据库体积与 HOT / WARM / COLD 分层" />
          <Badge tone="neutral">静态样本说明 · 非实时磁盘探测</Badge>
        </div>
        <div className="grid grid--4 stat-grid">
          <MetricCard label="主库总体积（静态样本）" value="26.4" unit="GB" icon="database" tone="accent" note="SQLite 主库 + 分层归档样本合计" />
          <MetricCard label="HOT 热层体积" value="1.8" unit="GB" icon="zap" tone="accent" note="近 30 天活跃数据（样本）" />
          <MetricCard label="WARM 温层体积" value="6.4" unit="GB" icon="layers" note="31–180 天数据（样本）" />
          <MetricCard label="COLD 冷层体积" value="18.2" unit="GB" icon="archive" note="180 天以上归档（样本）" />
        </div>
      </div>

      <Card title="数据保留策略表" subtitle="分层保留口径为静态说明样本，实际保留窗口由后端 retention 配置决定" flush>
        <div className="p-md">
          <DataTable<RetentionPolicyRow>
            caption="数据保留策略表"
            rowKey="id"
            rows={RETENTION_ROWS}
            columns={[
              { key: 'tier', header: '分层', render: (r) => <Badge tone="accent">{r.tier}</Badge> },
              { key: 'scope', header: '数据范围', render: (r) => r.scope },
              { key: 'retention', header: '保留周期', render: (r) => <span className="mono text-xs">{r.retention}</span> },
              { key: 'action', header: '到期处置', render: (r) => <span className="text-sm">{r.action}</span> },
            ]}
          />
        </div>
      </Card>

      <Card title="重复与异常数据清理 dry-run 预览" subtitle="来自 extras.dirtyData 的静态 dry-run 影响预估，未执行任何 DELETE 或 UPDATE" actions={<Badge tone="info">dry_run=true</Badge>} flush>
        <div className="p-md">
          <DataTable<DirtyRow> caption="重复清理 dry-run 预览表" rowKey="id" rows={extras.dirtyData} columns={dirtyColumns} />
        </div>
      </Card>

      <Card
        tone="critical"
        title="危险区（DatabaseMaintenance 维护预演）"
        subtitle="VACUUM 与缓存清理属于磁盘级维护动作，演示中必须二次输入确认短语，且仅展示 API 请求预览"
      >
        <div className="stack">
          <Alert tone="critical" title="未执行任何 SQL、未修改磁盘">
            确认后仅在下方展示生产将调用的 API 调用预览 JSON（dry_run: true），不会发送请求、不会执行 SQL、不会改动磁盘文件，也不会伪造数据库前后体积变化。
          </Alert>
          <div className="cluster">
            <Button variant="danger" leadingIcon="database" onClick={() => setPendingDanger({ title: 'VACUUM 预演', path: '/api/maintenance/vacuum', note: 'VACUUM 会重写 SQLite 数据库文件以回收空闲页；生产执行需停机维护窗口。此处仅生成 dry_run 预览。' })}>VACUUM 预演</Button>
            <Button variant="outline" leadingIcon="refresh" onClick={() => setPendingDanger({ title: '清理过期非安全缓存（预览）', path: '/api/maintenance/cache/cleanup', note: '仅针对 TTL 过期的非安全证据类缓存生成清理预览，不触碰原始情报、证据哈希与审计账本。此处仅生成 dry_run 预览。' })}>清理过期非安全缓存（预览）</Button>
          </div>
        </div>
      </Card>

      {apiPreview ? (
        <Card title="最近一次确认的 API 调用预览结果" subtitle="仅为请求体预演：未发送 HTTP 请求、未执行 SQL、磁盘与上方体积样本保持原值">
          <CodeBlock language="json" title="dry-run request preview" code={JSON.stringify(apiPreview, null, 2)} />
        </Card>
      ) : null}

      {pendingDanger ? (
        <ConfirmPhraseModal
          open
          title={`${pendingDanger.title} · 危险操作确认`}
          description="请输入确认短语完成本地二次确认；确认后只展示 API 调用预览"
          confirmLabel="确认并生成预览（不执行 SQL）"
          onClose={() => setPendingDanger(null)}
          onConfirm={() => {
            const preview = { method: 'POST' as const, path: pendingDanger.path, dry_run: true as const }
            setApiPreview(preview)
            setPendingDanger(null)
            toast({ title: '已生成 API 预览，未执行 SQL', description: `未执行任何 SQL、未修改磁盘、未改变数据库体积。${LOCAL_ONLY_NOTE}。`, tone: 'warning' })
          }}
        >
          <Alert tone="warning" title={pendingDanger.title}>{pendingDanger.note}</Alert>
        </ConfirmPhraseModal>
      ) : null}
    </div>
  )
}

/* ---------------------------- Settings Shell ---------------------------- */

function SettingsContent() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { scenario } = useDemoContext()
  const activeCat = resolveSettingsCat(searchParams.get('cat'))

  const selectCat = (key: SettingsCat) => {
    const next = new URLSearchParams(searchParams)
    next.set('cat', key)
    setSearchParams(next)
  }

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="系统 / 全局设置"
        title="设置中心"
        description="九大分区覆盖个人画像、知识运行态、情报源、AI 引擎、轮询、输出、任务与数据隐私；URL ?cat= 与左侧分区导航同步。"
        breadcrumbs={[{ label: '设置' }]}
        meta={<><Badge tone="neutral">当前分区：{activeCat}</Badge><RouterButton to="/maint" size="sm" variant="outline">维护诊断 /maint</RouterButton><RouterButton to="/secnews/observability" size="sm" variant="outline">系统观测</RouterButton></>}
      />
      {scenario === 'degraded' ? <DegradedBanner reason="演示场景切换为 degraded（LLM 主链不可用）" impact="模型调用成功率与摘要生成口径按降级展示，配置交互仍为本地状态" /> : null}
      <div className="settings-layout">
        <nav className="settings-cat-nav" aria-label="设置分区导航">
          {SETTINGS_NAV.map((item) => (
            <button
              key={item.key}
              type="button"
              className={`settings-cat-nav__item${activeCat === item.key ? ' is-active' : ''}`.trim()}
              aria-current={activeCat === item.key ? 'page' : undefined}
              onClick={() => selectCat(item.key)}
            >
              <Icon name={item.icon} size={16} />
              <span className="settings-cat-nav__label">{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="settings-panel">
          {activeCat === 'overview' ? <OverviewPanel /> : null}
          {activeCat === 'profile' ? <ProfilePanel /> : null}
          {activeCat === 'knowledge' ? <KnowledgePanel /> : null}
          {activeCat === 'sources' ? <SourcesPanel /> : null}
          {activeCat === 'ai' ? <AiPanel /> : null}
          {activeCat === 'polling' ? <PollingPanel /> : null}
          {activeCat === 'notify' ? <NotifyPanel /> : null}
          {activeCat === 'tasks' ? <TasksPanel /> : null}
          {activeCat === 'data' ? <DataPanel /> : null}
        </div>
      </div>
    </div>
  )
}

export function SettingsPage() {
  return (
    <ScenarioBoundary layout="cards" emptyTitle="设置样本在当前场景下为空" emptyDescription="当前演示场景返回零设置样本，可恢复正常示例数据后继续浏览九大分区。">
      <SettingsContent />
    </ScenarioBoundary>
  )
}

/* ------------------------------- MaintPage ------------------------------ */

interface MaintActionMeta {
  key: 'reindex' | 'vacuum' | 'cleanup'
  title: string
  desc: string
  path: string
  icon: IconName
  schedule: string
}

const MAINT_ACTIONS: MaintActionMeta[] = [
  { key: 'reindex', title: '索引维护（REINDEX / ANALYZE）', desc: '重建碎片化索引并刷新 SQLite 查询规划统计信息，仅锁写期间影响写入延迟。', path: '/api/maintenance/reindex', icon: 'layers', schedule: '10 4 * * *（每日 04:10 样本）' },
  { key: 'vacuum', title: 'VACUUM 空间回收', desc: '重写数据库文件回收空闲页；需独占锁，必须在低峰维护窗口人工审批后执行。', path: '/api/maintenance/vacuum', icon: 'database', schedule: '30 3 * * 0（每周日 03:30 样本）' },
  { key: 'cleanup', title: '过期缓存清理', desc: '清理 TTL 过期的非安全中间缓存，保留原始证据哈希、审计日志与知识引用链。', path: '/api/maintenance/cache/cleanup', icon: 'refresh', schedule: '40 4 * * *（每日 04:40 样本）' },
]

export function MaintPage() {
  return (
    <ScenarioBoundary layout="cards" emptyTitle="维护样本为空" emptyDescription="当前演示场景未返回维护样本，可恢复正常示例数据后查看。">
      <MaintContent />
    </ScenarioBoundary>
  )
}

function MaintContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => source.getDashboardExtras(), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="cards" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '维护诊断数据加载失败'} onRetry={query.reload} />
  return <MaintLoaded key={resetVersion} extras={query.data} />
}

function MaintLoaded({ extras }: { extras: DashboardExtras }) {
  const { toast } = useToast()
  const [selectedDirty, setSelectedDirty] = useState<DirtyRow | null>(null)
  const [dirtyDryRun, setDirtyDryRun] = useState<{ category: string; count: number } | null>(null)
  const [pendingAction, setPendingAction] = useState<MaintActionMeta | null>(null)
  const [maintPreview, setMaintPreview] = useState<{ method: 'POST'; path: string; dry_run: true } | null>(null)

  const runDirtyDryRun = (row: DirtyRow) => {
    setDirtyDryRun({ category: row.category, count: row.count })
  }

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="设置 / 维护诊断"
        title="维护与数据库诊断"
        description="面向 SQLite 存储的健康快照、HOT/WARM/COLD 分层、脏数据审计与需二次确认的危险维护动作。"
        breadcrumbs={[{ label: '设置', to: '/settings' }, { label: '维护诊断' }]}
        actions={<RouterButton to="/settings?cat=data" variant="outline" leadingIcon="database">返回数据与隐私设置</RouterButton>}
        meta={<Badge tone="neutral">维护样本快照 · 未连接后端维护接口</Badge>}
      />

      <div className="grid grid--4 stat-grid">
        <MetricCard label="SQLite 完整性" value="ok" icon="database" tone="accent" note="integrity_check 静态样本" />
        <MetricCard label="主库体积" value="1.84" unit="GB" icon="archive" note="secnews.db（静态样本）" />
        <MetricCard label="WAL 日志体积" value="48" unit="MB" icon="file" note="自动 checkpoint 样本" />
        <MetricCard label="磁盘可用余量" value="312" unit="GB" icon="server" note="卷剩余空间（静态样本）" />
      </div>

      <Card title="SQLite 与 HOT / WARM / COLD 存储分层" subtitle="本系统采用 Python + SQLite 存储（无 JVM 堆与运行时指标）；以下为三层静态存储样本">
        <div className="grid grid--3">
          <Card title="HOT 热层" subtitle="hot.sqlite（样本路径）" actions={<Badge tone="accent">0–30 天</Badge>}>
            <div className="stack stack--sm">
              <Progress value={68} label="容量占用（样本）" size="sm" />
              <KeyValueList columns={1} items={[{ label: '样本体积', value: '1.8 GB' }, { label: '主要表', value: 'hotspots / items / events', mono: true }]} />
            </div>
          </Card>
          <Card title="WARM 温层" subtitle="warm.sqlite（样本路径）" actions={<Badge tone="info">31–180 天</Badge>}>
            <div className="stack stack--sm">
              <Progress value={54} label="容量占用（样本）" size="sm" />
              <KeyValueList columns={1} items={[{ label: '样本体积', value: '6.4 GB' }, { label: '主要数据', value: '归档情报摘要与实体引用' }]} />
            </div>
          </Card>
          <Card title="COLD 冷层" subtitle="cold-archive（样本路径）" actions={<Badge tone="neutral">180 天以上</Badge>}>
            <div className="stack stack--sm">
              <Progress value={86} label="容量占用（样本）" size="sm" />
              <KeyValueList columns={1} items={[{ label: '样本体积', value: '18.2 GB' }, { label: '主要数据', value: '只读归档批次与审计快照' }]} />
            </div>
          </Card>
        </div>
      </Card>

      {dirtyDryRun ? (
        <Alert tone="info" title={`Dry-run 预览：预计影响 ${dirtyDryRun.count} 条记录`} onClose={() => setDirtyDryRun(null)}>
          类别：「{dirtyDryRun.category}」。影响计数来自静态样本估算，未写库、未执行 SQL、未修改任何索引。
        </Alert>
      ) : null}

      <Card title="脏数据审计表" subtitle="点击行查看样本引用与建议动作；行内 Dry-run 按钮直接计算本地影响计数预览" flush>
        <div className="p-md">
          <DataTable<DirtyRow>
            caption="脏数据审计表"
            rowKey="id"
            rows={extras.dirtyData}
            onRowClick={(row) => setSelectedDirty(row)}
            columns={[
              { key: 'category', header: '审计类别', render: (r) => <strong className="text-sm">{r.category}</strong> },
              { key: 'count', header: '影响条数', sortValue: (r) => r.count, align: 'right', render: (r) => <span className="mono">{r.count}</span> },
              { key: 'risk', header: '风险等级', render: (r) => <Badge tone={riskTone(r.risk)}>{r.risk}风险</Badge> },
              { key: 'suggested_action', header: '建议动作', render: (r) => <span className="text-sm">{r.suggested_action}</span> },
              { key: 'dry', header: '预览', align: 'right', render: (r) => <Button size="sm" variant="outline" onClick={() => runDirtyDryRun(r)}>Dry-run 预览</Button> },
            ]}
          />
        </div>
      </Card>

      <div>
        <SectionHeader title="数据库维护动作（需二次确认）" subtitle="索引重建、VACUUM 与缓存清理三个动作均要求输入「确认演示」，确认后不执行 SQL" level={3} />
        <div className="grid grid--3 maint-action-grid">
          {MAINT_ACTIONS.map((action) => (
            <Card
              key={action.key}
              title={action.title}
              subtitle={action.desc}
              footer={<Button variant={action.key === 'vacuum' ? 'danger' : 'primary'} leadingIcon={action.icon} onClick={() => setPendingAction(action)}>执行{action.key === 'vacuum' ? ' VACUUM' : '维护'}确认</Button>}
            >
              <KeyValueList columns={1} items={[{ label: '目标接口（预览）', value: `POST ${action.path}`, mono: true }, { label: '定时计划说明', value: action.schedule }]} />
            </Card>
          ))}
        </div>
      </div>

      {maintPreview ? (
        <Card title="维护动作 API 预览（未执行 SQL）" subtitle="仅记录确认后的 dry_run 请求预览，上方指标、脏数据与运行账本均未改变">
          <CodeBlock language="json" title="maintenance request preview" code={JSON.stringify(maintPreview, null, 2)} />
        </Card>
      ) : null}

      <Card title="最近维护运行记录" subtitle="使用 extras.opsRuns 静态账本展示；上方演示确认不会向此表新增记录" flush>
        <div className="p-md">
          <DataTable<OpsRunRow>
            caption="最近维护与调度运行记录表"
            rowKey="id"
            rows={extras.opsRuns}
            columns={[
              { key: 'id', header: '记录 ID', render: (r) => <code className="mono text-xs">{r.id}</code> },
              { key: 'job', header: 'Job 名称', render: (r) => <code className="mono text-xs">{r.job}</code> },
              { key: 'started_at', header: '开始时间', render: (r) => <span className="mono text-xs">{formatDateTime(r.started_at)}</span> },
              { key: 'duration_ms', header: '耗时', align: 'right', render: (r) => <span className="mono">{r.duration_ms} ms</span> },
              { key: 'status', header: '状态', render: (r) => <StatusBadge status={r.status} label={statusLabel(r.status)} /> },
              { key: 'detail', header: '详情', render: (r) => <span className="text-sm">{r.detail}</span> },
            ]}
          />
        </div>
      </Card>

      <Card title="定时调度说明" subtitle="维护任务在后端 scheduler 中的计划窗口（静态说明样本）">
        <div className="stack stack--sm">
          <KeyValueList
            items={MAINT_ACTIONS.map((a) => ({ label: a.title, value: a.schedule, mono: true }))}
          />
          <Alert tone="info" title="调度窗口仅作计划说明">当前演示环境未启动后端调度器，不会因到达上述 cron 时刻而自动执行任何维护 SQL；真实执行需人工审批与维护窗口锁。</Alert>
        </div>
      </Card>

      <Drawer
        open={selectedDirty !== null}
        onClose={() => setSelectedDirty(null)}
        title={selectedDirty?.category ?? '脏数据审计详情'}
        description={selectedDirty ? `记录 ${selectedDirty.id} · ${selectedDirty.risk}风险` : undefined}
        footer={selectedDirty ? <><Button variant="ghost" onClick={() => setSelectedDirty(null)}>关闭</Button><Button variant="primary" onClick={() => runDirtyDryRun(selectedDirty)}>Dry-run 预览</Button></> : undefined}
      >
        {selectedDirty ? (
          <div className="stack">
            <KeyValueList
              columns={1}
              items={[
                { label: '样本引用（sample_ref）', value: <code className="mono wrap-anywhere">{selectedDirty.sample_ref}</code> },
                { label: '估算影响条数', value: `${selectedDirty.count} 条` },
                { label: '风险等级', value: <Badge tone={riskTone(selectedDirty.risk)}>{selectedDirty.risk}风险</Badge> },
              ]}
            />
            <Card title="建议动作（suggested_action）"><p>{selectedDirty.suggested_action}</p></Card>
            <p className="muted text-xs">说明：sample_ref 为静态样本定位引用，用于说明审计命中位置，不是可直接执行的 SQL 条件。</p>
            {dirtyDryRun && dirtyDryRun.category === selectedDirty.category ? (
              <Alert tone="info" title={`Dry-run 影响计数：${dirtyDryRun.count} 条`}>
                按当前样本估算将影响 {dirtyDryRun.count} 条记录；未写库、未执行 SQL，未修改任何数据。
              </Alert>
            ) : null}
          </div>
        ) : null}
      </Drawer>

      {pendingAction ? (
        <ConfirmPhraseModal
          open
          title={`${pendingAction.title} · 二次确认`}
          description="确认后只展示本地预览并弹出说明 toast，绝不执行真实维护 SQL"
          confirmLabel="确认（演示不执行 SQL）"
          onClose={() => setPendingAction(null)}
          onConfirm={() => {
            setMaintPreview({ method: 'POST', path: pendingAction.path, dry_run: true })
            toast({ title: '未执行 SQL', description: `已确认「${pendingAction.title}」演示，但未执行 SQL、未改动索引或磁盘文件。${LOCAL_ONLY_NOTE}。`, tone: 'warning' })
            setPendingAction(null)
          }}
        >
          <Alert tone="warning" title="生产执行风险提示">{pendingAction.desc} 本次确认仅作演示，不连接数据库。</Alert>
        </ConfirmPhraseModal>
      ) : null}
    </div>
  )
}

/* --------------------------- ObservabilityPage -------------------------- */

interface ThresholdValues {
  queue: number
  llm: number
  latency: number
}

const DEFAULT_OBS_TEMPLATE = '【SecNews 系统告警】规则 {{rule_name}} 触发：当前值 {{value}}（阈值 {{threshold}}），请及时前往观测面板核查。'

export function ObservabilityPage() {
  return (
    <GateBoundary gate="secnews" title="系统观测">
      <ScenarioBoundary layout="table" emptyTitle="观测样本为空" emptyDescription="当前场景未返回系统观测数据，可恢复正常示例数据后查看指标与审计。">
        <ObservabilityContent />
      </ScenarioBoundary>
    </GateBoundary>
  )
}

function ObservabilityContent() {
  const source = useDataSource()
  const { resetVersion } = useDemoContext()
  const query = useAsyncData(() => Promise.all([source.listAlerts(), source.getDashboardExtras()]), [source, resetVersion])
  if (query.loading && !query.data) return <PageSkeleton layout="table" />
  if (query.error || !query.data) return <ErrorState description={query.error ?? '系统观测数据加载失败'} onRetry={query.reload} />
  return <ObservabilityLoaded key={resetVersion} initialAlerts={query.data[0]} extras={query.data[1]} />
}

function ObservabilityLoaded({ initialAlerts, extras }: { initialAlerts: AlertRuleSample[]; extras: DashboardExtras }) {
  const { toast } = useToast()
  const [alerts, setAlerts] = useState<AlertRuleSample[]>(initialAlerts)

  const [queueText, setQueueText] = useState('500')
  const [llmText, setLlmText] = useState('85')
  const [latencyText, setLatencyText] = useState('30')
  const [thresholdErrors, setThresholdErrors] = useState<{ queue?: string; llm?: string; latency?: string }>({})
  const [savedThresholds, setSavedThresholds] = useState<ThresholdValues>({ queue: 500, llm: 85, latency: 30 })

  const [testChannel, setTestChannel] = useState('webhook')
  const [template, setTemplate] = useState(DEFAULT_OBS_TEMPLATE)
  const [templateError, setTemplateError] = useState('')
  const [testPreview, setTestPreview] = useState<{ channelLabel: string; body: string } | null>(null)

  const [rejectKeyword, setRejectKeyword] = useState('')
  const [auditKeyword, setAuditKeyword] = useState('')
  const [selectedRejection, setSelectedRejection] = useState<RejectionRow | null>(null)
  const [selectedAudit, setSelectedAudit] = useState<AuditRow | null>(null)

  const unreadTotal = alerts.reduce((sum, a) => sum + a.unread, 0)
  const rulesWithUnread = alerts.filter((a) => a.unread > 0)

  const acknowledgeAll = () => {
    const snapshot = alerts.map((a) => a.unread)
    setAlerts((prev) => prev.map((a) => ({ ...a, unread: 0 })))
    toast({
      title: '已一键确认全部告警（本地）',
      description: `未确认告警数已本地清零。${LOCAL_ONLY_NOTE}。`,
      tone: 'success',
      actionLabel: '撤销',
      onAction: () => {
        setAlerts((prev) => prev.map((a, idx) => ({ ...a, unread: snapshot[idx] ?? a.unread })))
      },
    })
  }

  const saveThresholds = () => {
    const okQueue = isNonNegativeNumber(queueText)
    const okLlm = isNonNegativeNumber(llmText)
    const okLatency = isNonNegativeNumber(latencyText)
    setThresholdErrors({
      queue: okQueue ? undefined : '队列深度阈值须为非负数字',
      llm: okLlm ? undefined : 'LLM 成功率阈值须为非负数字',
      latency: okLatency ? undefined : '延迟阈值须为非负数字',
    })
    if (!okQueue || !okLlm || !okLatency) {
      toast({ title: '阈值校验未通过', description: '所有阈值必须为非负数字，请修正标红字段后再保存。', tone: 'critical' })
      return
    }
    const next = { queue: Number(queueText), llm: Number(llmText), latency: Number(latencyText) }
    setSavedThresholds(next)
    toast({ title: '观测阈值已保存（本地）', description: `队列深度 ${next.queue} · LLM 成功率 ${next.llm}% · 延迟 ${next.latency}s。${LOCAL_ONLY_NOTE}。`, tone: 'success' })
  }

  const channelLabelOf = (key: string) => key === 'webhook' ? '企业 Webhook' : key === 'email' ? '邮件 SMTP' : '站内通知'

  const runChannelTest = () => {
    if (!template.trim()) {
      setTemplateError('消息模板不能为空，请输入非空模板内容')
      setTestPreview(null)
      toast({ title: '消息模板不能为空', description: '请填写非空模板后再点击测试按钮。', tone: 'critical' })
      return
    }
    setTemplateError('')
    setTestPreview({ channelLabel: channelLabelOf(testChannel), body: template.trim() })
  }

  const rq = rejectKeyword.trim().toLowerCase()
  const filteredRejections = extras.rejections.filter((r) => !rq || `${r.id} ${r.title} ${r.source} ${r.rule} ${r.reason}`.toLowerCase().includes(rq))
  const aq = auditKeyword.trim().toLowerCase()
  const filteredAudits = extras.auditLogs.filter((a) => !aq || a.action.toLowerCase().includes(aq))

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="设置 / SecNews 系统观测"
        title="系统观测"
        description="活跃告警、管线阈值、核心运行指标、通道模板预检、拒收回放与审计日志。"
        breadcrumbs={[{ label: '设置', to: '/settings' }, { label: '系统观测' }]}
        meta={<><Badge tone="accent">gate: secnews 已开启</Badge><RouterButton to="/settings?cat=tasks" size="sm" variant="outline">告警规则设置</RouterButton></>}
      />

      {unreadTotal > 0 ? (
        <Alert
          tone="warning"
          title={`活跃告警：当前共有 ${unreadTotal} 条未确认告警`}
          action={<Button size="sm" variant="primary" leadingIcon="check" onClick={acknowledgeAll}>一键确认全部告警</Button>}
        >
          <div className="cluster cluster--tight mt-xs">
            {rulesWithUnread.map((r) => <Badge key={r.id} tone="warning">{r.name} · 未读 {r.unread}</Badge>)}
          </div>
          <p className="mt-xs text-xs">未确认告警数由 source.listAlerts() 各规则的 unread 字段汇总得出；确认操作仅改本地 state。</p>
        </Alert>
      ) : (
        <Alert tone="success" title="当前没有未确认告警" action={<Button size="sm" variant="ghost" onClick={() => setAlerts(initialAlerts)}>恢复样本未读数</Button>}>
          所有样本规则的 unread 计数均已清零（本地会话状态，未写入后端）。
        </Alert>
      )}

      <Disclosure
        title="告警阈值编辑面板"
        defaultOpen
        badge={<Badge tone="neutral">已保存：队列 {savedThresholds.queue} / LLM {savedThresholds.llm}% / 延迟 {savedThresholds.latency}s</Badge>}
      >
        <div className="stack">
          <p className="muted text-xs">阈值只接受非负数字，保存后驻留于当前页面内存 state。</p>
          <div className="grid grid--3">
            <TextField label="队列深度阈值（条）" type="number" value={queueText} onChange={(e) => { setQueueText(e.target.value); setThresholdErrors((p) => ({ ...p, queue: undefined })) }} error={thresholdErrors.queue} />
            <TextField label="LLM 成功率阈值（%）" type="number" value={llmText} onChange={(e) => { setLlmText(e.target.value); setThresholdErrors((p) => ({ ...p, llm: undefined })) }} error={thresholdErrors.llm} />
            <TextField label="延迟阈值（秒）" type="number" value={latencyText} onChange={(e) => { setLatencyText(e.target.value); setThresholdErrors((p) => ({ ...p, latency: undefined })) }} error={thresholdErrors.latency} />
          </div>
          <div className="cluster">
            <Button variant="primary" onClick={saveThresholds}>保存阈值</Button>
          </div>
        </div>
      </Disclosure>

      <Card title="核心运行指标网格" subtitle="8 个核心指标（带样本趋势线 spark），静态样本快照" flush>
        <div className="p-md">
          <div className="grid grid--4 observability-metric-grid">
            <MetricCard label="采集吞吐" value="214" unit="条/批" icon="radar" tone="accent" trendTone="good" spark={[142, 155, 149, 168, 171, 164, 189, 214]} delta="较上一批 +5.2%" />
            <MetricCard label="队列深度" value="186" unit="条" icon="layers" tone="warning" trendTone="neutral" spark={[142, 168, 190, 176, 210, 198, 172, 186]} note={`阈值 ${savedThresholds.queue} 条`} />
            <MetricCard label="LLM 成功率" value="97.4" unit="%" icon="cpu" tone="accent" trendTone="good" spark={[96.2, 97.1, 98.0, 96.8, 97.5, 97.9, 97.2, 97.4]} note={`阈值 ≥ ${savedThresholds.llm}%`} />
            <MetricCard label="P95 延迟" value="8.4" unit="s" icon="clock" trendTone="neutral" spark={[7.2, 8.9, 9.4, 7.8, 8.1, 10.2, 8.8, 8.4]} note={`告警阈值 ${savedThresholds.latency}s`} />
            <MetricCard label="SSE 延迟" value="120" unit="ms" icon="zap" tone="accent" trendTone="good" spark={[180, 165, 142, 150, 131, 126, 118, 120]} delta="推送链路正常（样本）" />
            <MetricCard label="磁盘余量" value="312" unit="GB" icon="database" trendTone="neutral" spark={[340, 336, 332, 329, 325, 320, 315, 312]} note="静态卷余量样本" />
            <MetricCard label="Outbox 积压" value="14" unit="条" icon="send" tone="warning" trendTone="neutral" spark={[4, 9, 6, 12, 18, 11, 9, 14]} note="待分发事件样本计数" />
            <MetricCard label="内存 RSS" value="486" unit="MB" icon="activity" trendTone="neutral" spark={[452, 460, 468, 465, 472, 481, 479, 486]} note="后端进程 RSS 样本" />
          </div>
        </div>
      </Card>

      <Card
        title="通知与告警通道测试"
        subtitle="本地校验消息模板非空并生成预览卡，明确不向外部发送任何消息"
        actions={<Button size="sm" variant="outline" onClick={() => { setTestChannel('webhook'); setTemplate(DEFAULT_OBS_TEMPLATE); setTemplateError(''); setTestPreview(null); toast({ title: '已重置为样本默认', description: `通道与消息模板已恢复初始默认值。${LOCAL_ONLY_NOTE}。`, tone: 'info' }) }}>重置为样本默认</Button>}
      >
        <div className="stack">
          <SelectField
            label="测试通道 channel"
            value={testChannel}
            onChange={(e) => setTestChannel(e.target.value)}
            options={[
              { value: 'webhook', label: '企业 Webhook（本地预检）' },
              { value: 'email', label: '邮件 SMTP（本地预检）' },
              { value: 'inapp', label: '站内通知（本地预检）' },
            ]}
          />
          <TextAreaField
            label="消息模板（支持变量占位说明）"
            rows={4}
            required
            value={template}
            onChange={(e) => { setTemplate(e.target.value); if (e.target.value.trim()) setTemplateError('') }}
            error={templateError || undefined}
            hint="支持 {{rule_name}}、{{value}}、{{threshold}} 等占位文本，本页按原文展示预览"
          />
          <div className="cluster">
            <Button variant="primary" leadingIcon="send" onClick={runChannelTest}>测试通道</Button>
          </div>
          {testPreview ? (
            <Card tone="accent" title="本地结果卡：模板校验通过（未发送外部消息）" subtitle={`目标通道：${testPreview.channelLabel}`}>
              <div className="stack stack--sm">
                <p className="quote-inline wrap-anywhere">{testPreview.body}</p>
                <p className="secondary text-sm">结果说明：已完成非空与格式预检；本演示未发送外部消息，未调用 Webhook、SMTP 或推送服务，也不生成虚假的消息回执 ID。</p>
              </div>
            </Card>
          ) : null}
        </div>
      </Card>

      <div className="grid grid--2 observability-logs-grid">
        <Card title="拒收 / 回放记录" subtitle={`extras.rejections · 可搜索 · 行点击打开详情（匹配 ${filteredRejections.length} 条）`} flush>
          <div className="p-md stack">
            <SearchInput value={rejectKeyword} onChange={(e) => setRejectKeyword(e.target.value)} onClear={() => setRejectKeyword('')} placeholder="搜索拒收标题、来源或规则…" />
            <DataTable<RejectionRow>
              caption="系统观测拒收回放表"
              rowKey="id"
              rows={filteredRejections}
              onRowClick={(row) => setSelectedRejection(row)}
              columns={[
                { key: 'title', header: '标题', render: (r) => <strong className="text-sm">{r.title}</strong> },
                { key: 'stage', header: '阶段', render: (r) => <Badge tone="neutral">{r.stage}</Badge> },
                { key: 'source', header: '来源', render: (r) => <span className="text-xs">{r.source}</span> },
                { key: 'replayable', header: '回放', render: (r) => <Badge tone={r.replayable ? 'info' : 'neutral'}>{r.replayable ? '可回放' : '禁回放'}</Badge> },
              ]}
            />
          </div>
        </Card>

        <Card title="审计日志" subtitle={`extras.auditLogs · 按 action 关键词筛选 · 行点击打开详情（匹配 ${filteredAudits.length} 条）`} flush>
          <div className="p-md stack">
            <SearchInput value={auditKeyword} onChange={(e) => setAuditKeyword(e.target.value)} onClear={() => setAuditKeyword('')} placeholder="按 action 筛选（如 tool、gate、publish）…" ariaLabel="按 action 关键词筛选审计日志" />
            <DataTable<AuditRow>
              caption="系统观测审计日志表"
              rowKey="id"
              rows={filteredAudits}
              onRowClick={(row) => setSelectedAudit(row)}
              columns={[
                { key: 'time', header: '时间', render: (a) => <span className="mono text-xs">{formatDateTime(a.time)}</span> },
                { key: 'actor', header: '操作者', render: (a) => <span className="text-xs">{a.actor}</span> },
                { key: 'action', header: 'action', render: (a) => <code className="mono text-xs">{a.action}</code> },
                { key: 'result', header: '结果', render: (a) => <span className="text-xs">{a.result}</span> },
              ]}
            />
          </div>
        </Card>
      </div>

      <Drawer open={selectedRejection !== null} onClose={() => setSelectedRejection(null)} title={selectedRejection?.title ?? '拒收详情'} description={selectedRejection ? `${selectedRejection.id} · ${selectedRejection.stage}` : undefined}>
        {selectedRejection ? (
          <div className="stack">
            <KeyValueList
              columns={1}
              items={[
                { label: '拒收来源', value: selectedRejection.source },
                { label: '命中规则', value: selectedRejection.rule },
                { label: '拒收时间', value: formatFullDateTime(selectedRejection.rejected_at), mono: true },
                { label: '可回放标记', value: selectedRejection.replayable ? 'replayable = true（可回放候选）' : 'replayable = false（禁止回放）', mono: true },
              ]}
            />
            <Card title="拒收原因详情"><p>{selectedRejection.reason}</p></Card>
          </div>
        ) : null}
      </Drawer>

      <Drawer open={selectedAudit !== null} onClose={() => setSelectedAudit(null)} title={selectedAudit ? `审计详情：${selectedAudit.action}` : '审计详情'} description={selectedAudit ? `记录 ${selectedAudit.id}` : undefined}>
        {selectedAudit ? (
          <KeyValueList
            columns={1}
            items={[
              { label: '时间', value: formatFullDateTime(selectedAudit.time), mono: true },
              { label: '操作者 actor', value: selectedAudit.actor, mono: true },
              { label: '动作 action', value: selectedAudit.action, mono: true },
              { label: '目标 target', value: selectedAudit.target, mono: true },
              { label: '结果 result', value: selectedAudit.result },
              { label: '来源 IP 引用（脱敏）', value: selectedAudit.ip_ref, mono: true },
            ]}
          />
        ) : null}
      </Drawer>
    </div>
  )
}
