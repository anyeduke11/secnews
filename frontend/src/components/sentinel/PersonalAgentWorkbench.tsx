import { Icon } from '../../primitives/Icon';
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import './personal-agent.css';

type ViewKey = 'overview' | 'intel' | 'knowledge' | 'actions';
type ItemKind = 'intel' | 'knowledge' | 'action';
type Severity = 'high' | 'medium' | 'low';
type ActionStatus = 'pending' | 'running' | 'done';

type IntelItem = {
  id: string;
  title: string;
  summary: string;
  source: string;
  time: string;
  severity: Severity;
  confidence: number;
  tags: string[];
  evidence: string[];
  recommendation: string;
};

type KnowledgeItem = {
  id: string;
  title: string;
  category: string;
  summary: string;
  source: string;
  updated: string;
  mastery: number;
  links: string[];
};

type ActionItem = {
  id: string;
  title: string;
  summary: string;
  status: ActionStatus;
  due: string;
  owner: string;
  progress: number;
  steps: string[];
  source: string;
};

type Selection = { kind: ItemKind; id: string } | null;

const intelItems: IntelItem[] = [
  {
    id: 'intel-1',
    title: '针对企业 VPN 的凭证填充攻击出现新变种',
    summary: '攻击者正在复用历史泄露凭证，优先扫描未启用 MFA 的远程接入设备。该手法与近期多个制造行业告警相关。',
    source: 'CISA · 厂商通告',
    time: '18 分钟前',
    severity: 'high',
    confidence: 92,
    tags: ['身份安全', 'VPN', '凭证攻击'],
    evidence: ['CISA AA26-317A', '内部 SIEM 近 24h 失败登录增长 38%', '3 台边界设备未强制 MFA'],
    recommendation: '立即核查 VPN 失败登录峰值，临时收紧境外 IP 访问，并为运维账号补齐 MFA。',
  },
  {
    id: 'intel-2',
    title: '开源依赖投毒事件波及 CI/CD 构建链',
    summary: '多个高星构建工具包发布异常版本，安装脚本会读取 CI 环境变量。暂未发现内网命中，但研发构建环境需要优先排查。',
    source: 'GitHub Advisory',
    time: '1 小时前',
    severity: 'medium',
    confidence: 86,
    tags: ['供应链', 'CI/CD', '开源'],
    evidence: ['GHSA-8f31-x2v7', '内部 SBOM 命中 2 个间接依赖', '构建 Agent 拥有生产只读密钥'],
    recommendation: '锁定受影响版本，轮换 CI 令牌，并检查近 7 天构建日志中的异常外联。',
  },
  {
    id: 'intel-3',
    title: '欧洲数据监管机构更新跨境传输审计口径',
    summary: '新指南补充了 SaaS 分包方、日志留存与数据回传的证明要求，可能影响现有海外云服务的合规证据链。',
    source: 'EDPB · 监管动态',
    time: '3 小时前',
    severity: 'low',
    confidence: 78,
    tags: ['数据合规', '跨境', '审计'],
    evidence: ['EDPB Guidelines 02/2026', '现有 4 家海外 SaaS 分包方', '数据地图上次更新于 93 天前'],
    recommendation: '将分包方清单与数据流图纳入季度复核，并补充一份可审计的跨境传输说明。',
  },
];

const initialKnowledge: KnowledgeItem[] = [
  {
    id: 'knowledge-1',
    title: 'VPN 凭证攻击排查清单',
    category: '实战手册',
    summary: '从失败登录基线、MFA 覆盖、设备暴露面到账号锁定策略的分步排查路径。',
    source: '内部沉淀',
    updated: '今天 09:20',
    mastery: 82,
    links: ['intel-1', 'action-1'],
  },
  {
    id: 'knowledge-2',
    title: 'CI/CD 供应链风险治理框架',
    category: '方法框架',
    summary: '覆盖依赖准入、构建隔离、密钥最小权限和异常外联检测的治理框架。',
    source: '安全工程',
    updated: '昨天 18:40',
    mastery: 68,
    links: ['intel-2'],
  },
  {
    id: 'knowledge-3',
    title: '跨境数据流动证据链模板',
    category: '合规模板',
    summary: '用于整理分包方、数据类别、传输机制与留存证明的标准化模板。',
    source: '隐私合规',
    updated: '12 月 1 日',
    mastery: 74,
    links: ['intel-3'],
  },
];

const initialActions: ActionItem[] = [
  {
    id: 'action-1',
    title: '核查 VPN 账号 MFA 覆盖',
    summary: '导出近 30 天活跃 VPN 账号，识别未绑定 MFA 的高权限账号并推动加固。',
    status: 'running',
    due: '今天 17:00',
    owner: '林舟',
    progress: 60,
    steps: ['拉取活跃账号清单', '识别高权限未绑定账号', '提交加固工单'],
    source: 'intel-1',
  },
  {
    id: 'action-2',
    title: '轮换 CI 构建令牌',
    summary: '对命中受影响依赖的 2 条构建流水线执行令牌轮换，并补充临时监控规则。',
    status: 'pending',
    due: '明天 12:00',
    owner: '林舟',
    progress: 0,
    steps: ['确认受影响流水线', '轮换只读令牌', '复核构建日志'],
    source: 'intel-2',
  },
  {
    id: 'action-3',
    title: '更新数据分包方清单',
    summary: '补充海外 SaaS 分包方的最新数据流与留存说明，形成季度审计证据。',
    status: 'done',
    due: '12 月 2 日',
    owner: '林舟',
    progress: 100,
    steps: ['收集分包方信息', '更新数据地图', '归档审计说明'],
    source: 'intel-3',
  },
];

const priorities = [
  { kind: 'intel' as const, id: 'intel-1', index: '01', title: '确认 VPN 凭证攻击是否影响内网', meta: '高优先级 · 18 分钟前' },
  { kind: 'action' as const, id: 'action-1', index: '02', title: '完成运维账号 MFA 覆盖核查', meta: '执行中 · 今天 17:00 截止' },
  { kind: 'knowledge' as const, id: 'knowledge-2', index: '03', title: '复核 CI/CD 供应链治理框架', meta: '知识复习 · 预计 8 分钟' },
];

const viewLabels: Record<ViewKey, string> = {
  overview: '今日概览',
  intel: '情报',
  knowledge: '知识',
  actions: '行动',
};

const severityLabels: Record<Severity, string> = {
  high: '高风险',
  medium: '中风险',
  low: '低风险',
};

const statusLabels: Record<ActionStatus, string> = {
  pending: '待确认',
  running: '执行中',
  done: '已完成',
};

function findIntel(id: string) {
  return intelItems.find(item => item.id === id);
}

function AgentContextDrawer({ selection, knowledge, actions, onClose, onSaveIntel, onCreateAction, onAdvanceAction }: {
  selection: NonNullable<Selection>;
  knowledge: KnowledgeItem[];
  actions: ActionItem[];
  onClose: () => void;
  onSaveIntel: (id: string) => void;
  onCreateAction: (id: string) => void;
  onAdvanceAction: (id: string) => void;
}) {
  const intel = selection.kind === 'intel' ? findIntel(selection.id) : undefined;
  const note = selection.kind === 'knowledge' ? knowledge.find(item => item.id === selection.id) : undefined;
  const action = selection.kind === 'action' ? actions.find(item => item.id === selection.id) : undefined;
  const title = intel?.title ?? note?.title ?? action?.title ?? '上下文详情';
  const summary = intel?.summary ?? note?.summary ?? action?.summary ?? '';
  const evidence = intel?.evidence ?? (note ? [`关联情报：${note.links.map(id => findIntel(id)?.title ?? id).join('；')}`, `最近更新：${note.updated}`] : action ? [`来源：${findIntel(action.source)?.title ?? action.source}`, `负责人：${action.owner}`, `截止时间：${action.due}`] : []);
  const saved = selection.kind === 'intel' && knowledge.some(item => item.id === `knowledge-${selection.id}`);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  return (
    <div className="pa-drawer-layer" role="presentation">
      <button className="pa-drawer-scrim" type="button" aria-label="关闭详情" onClick={onClose} />
      <aside className="pa-drawer" role="dialog" aria-modal="true" aria-labelledby="pa-drawer-title">
        <div className="pa-drawer-head">
          <div>
            <span className="pa-kicker">AGENT CONTEXT</span>
            <h2 id="pa-drawer-title">{title}</h2>
          </div>
          <button type="button" className="pa-icon-button" onClick={onClose} aria-label="关闭">×</button>
        </div>

        <div className="pa-drawer-body">
          <p className="pa-drawer-summary">{summary}</p>

          {intel && (
            <div className="pa-drawer-meta">
              <span className={`pa-severity ${intel.severity}`}>{severityLabels[intel.severity]}</span>
              <span>{intel.source}</span>
              <span>{intel.time}</span>
            </div>
          )}

          {note && (
            <div className="pa-drawer-meta">
              <span className="pa-neutral-tag">{note.category}</span>
              <span>{note.source}</span>
              <span>{note.updated}</span>
            </div>
          )}

          {action && (
            <div className="pa-drawer-meta">
              <span className={`pa-status ${action.status}`}>{statusLabels[action.status]}</span>
              <span>{action.owner}</span>
              <span>{action.due}</span>
            </div>
          )}

          <section className="pa-drawer-section pa-drawer-card">
            <div className="pa-section-label">Agent 判断</div>
            {intel ? (
              <>
                <div className="pa-confidence"><span>置信度</span><strong>{intel.confidence}%</strong></div>
                <div className="pa-meter"><i style={{ width: `${intel.confidence}%` }} /></div>
                <p>{intel.recommendation}</p>
              </>
            ) : note ? (
              <p>该知识条目已关联 {note.links.length} 条情报。掌握度 {note.mastery}%，建议在下一次复盘时补充一个内部案例。</p>
            ) : action ? (
              <>
                <div className="pa-confidence"><span>执行进度</span><strong>{action.progress}%</strong></div>
                <div className="pa-meter"><i style={{ width: `${action.progress}%` }} /></div>
                <ol className="pa-step-list">
                  {action.steps.map((step, index) => <li key={step}><span>{String(index + 1).padStart(2, '0')}</span>{step}</li>)}
                </ol>
              </>
            ) : null}
          </section>

          <section className="pa-drawer-section pa-drawer-card">
            <div className="pa-section-label">证据与来源</div>
            <ul className="pa-evidence-list">{evidence.map(item => <li key={item}>{item}</li>)}</ul>
          </section>
        </div>

        <div className="pa-drawer-actions">
          {intel && (
            <>
              <button type="button" className="pa-button secondary" onClick={() => onSaveIntel(intel.id)}>{saved ? '已沉淀到知识' : '沉淀为知识'}</button>
              <button type="button" className="pa-button primary" onClick={() => onCreateAction(intel.id)}>转为行动</button>
            </>
          )}
          {note && <button type="button" className="pa-button primary" onClick={onClose}>返回工作台</button>}
          {action && action.status !== 'done' && (
            <button type="button" className="pa-button primary" onClick={() => onAdvanceAction(action.id)}>{action.status === 'pending' ? '确认执行' : '标记完成'}</button>
          )}
          {action?.status === 'done' && <span className="pa-complete-note">该行动已有完成回执</span>}
        </div>
      </aside>
    </div>
  );
}

/** DEV-0483: 问候称呼 — 首次打开提交一次, localStorage 持久化; 已有值即不再出表单 (无修改入口)。 */
const NAME_KEY = 'hotspot-work-name';

export function PersonalAgentWorkbench() {
  const [view, setView] = useState<ViewKey>('overview');
  const [selection, setSelection] = useState<Selection>(null);
  const [knowledge, setKnowledge] = useState(initialKnowledge);
  const [actions, setActions] = useState(initialActions);
  const [command, setCommand] = useState('');
  const [running, setRunning] = useState(false);
  const [agentNote, setAgentNote] = useState('我已同步 19 个情报源，并完成今日风险排序。');
  const [intelFilter, setIntelFilter] = useState<'all' | Severity>('all');
  const [knowledgeQuery, setKnowledgeQuery] = useState('');
  const [toast, setToast] = useState<string | null>(null);
  // 初始渲染即读持久化称呼 (DEV-0483): null = 首次访问, 显示提交表单
  const [userName, setUserName] = useState<string | null>(() => localStorage.getItem(NAME_KEY));
  const [nameDraft, setNameDraft] = useState('');
  const timerRef = useRef<number | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  useEffect(() => () => {
    if (timerRef.current) window.clearTimeout(timerRef.current);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
  }, []);

  const notify = (message: string) => {
    setToast(message);
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToast(null), 2600);
  };

  const openSelection = (kind: ItemKind, id: string) => setSelection({ kind, id });

  const submitName = (e: FormEvent) => {
    e.preventDefault();
    const value = nameDraft.trim();
    if (!value) return;
    localStorage.setItem(NAME_KEY, value);
    setUserName(value);
  };

  const saveIntel = (id: string) => {
    const intel = findIntel(id);
    if (!intel || knowledge.some(item => item.id === `knowledge-${id}`)) return;
    setKnowledge(items => [{
      id: `knowledge-${id}`,
      title: `${intel.title} · 处置要点`,
      category: '情报沉淀',
      summary: intel.recommendation,
      source: intel.source,
      updated: '刚刚',
      mastery: 35,
      links: [id],
    }, ...items]);
    setAgentNote(`已将「${intel.title}」沉淀为知识条目，并建立来源关联。`);
    notify('已沉淀到知识库');
  };

  const createAction = (id: string) => {
    const intel = findIntel(id);
    if (!intel) return;
    if (actions.some(item => item.source === id && item.status !== 'done')) {
      notify('该情报已有进行中的行动');
      return;
    }
    setActions(items => [{
      id: `action-${id}-${items.length}`,
      title: `处置：${intel.title}`,
      summary: intel.recommendation,
      status: 'pending',
      due: '今天 18:00',
      owner: '林舟',
      progress: 0,
      steps: ['确认影响范围', '执行处置动作', '记录回执与证据'],
      source: id,
    }, ...items]);
    setAgentNote('已从情报生成行动草案，等待你确认后执行。');
    setSelection(null);
    setView('actions');
    notify('已生成行动草案');
  };

  const advanceAction = (id: string) => {
    setActions(items => items.map(item => {
      if (item.id !== id) return item;
      if (item.status === 'pending') return { ...item, status: 'running', progress: 35 };
      if (item.status === 'running') return { ...item, status: 'done', progress: 100 };
      return item;
    }));
    setAgentNote('行动状态已更新，回执已写入个人工作记录。');
    notify('行动状态已更新');
  };

  const runCommand = (raw = command) => {
    const value = raw.trim();
    if (!value || running) return;
    setCommand('');
    setRunning(true);
    setAgentNote('正在理解你的目标，并检索相关情报、知识与行动记录…');
    timerRef.current = window.setTimeout(() => {
      const normalized = value.toLowerCase();
      const nextView: ViewKey = /知识|沉淀|复盘|清单/.test(value) ? 'knowledge' : /行动|处置|工单|执行/.test(value) ? 'actions' : /情报|漏洞|攻击|风险/.test(value) ? 'intel' : 'overview';
      setView(nextView);
      setRunning(false);
      setAgentNote(normalized.includes('vpn')
        ? '已定位 VPN 凭证攻击情报、相关排查清单和进行中的 MFA 核查行动。建议优先确认高权限账号。'
        : `已完成「${value}」的上下文整理，并在当前工作区打开最相关的结果。`);
    }, 720);
  };

  const filteredIntel = useMemo(() => intelFilter === 'all' ? intelItems : intelItems.filter(item => item.severity === intelFilter), [intelFilter]);
  const filteredKnowledge = useMemo(() => knowledge.filter(item => `${item.title}${item.category}${item.summary}`.toLowerCase().includes(knowledgeQuery.toLowerCase())), [knowledge, knowledgeQuery]);
  const runningCount = actions.filter(item => item.status === 'running').length;
  const pendingCount = actions.filter(item => item.status === 'pending').length;

  return (
    <>
      <main className="pa-root" id="main-content">
        <header className="pa-pagehead">
          <div>
            <div className="pa-kicker">PERSONAL SECURITY AGENT / 02</div>
            <h1>早上好，{userName ?? '新朋友'}<span>.</span></h1>
            <p>你的个人安全副驾已就位。今天先处理最值得关注的三件事。</p>
            {!userName && (
              <form className="pa-name-form" onSubmit={submitName}>
                <label htmlFor="pa-name-input">初次见面 · 怎么称呼你？</label>
                <div className="pa-name-row">
                  <input
                    id="pa-name-input"
                    value={nameDraft}
                    onChange={e => setNameDraft(e.target.value)}
                    placeholder="输入称呼"
                    maxLength={20}
                    autoComplete="off"
                  />
                  <button type="submit" className="pa-button primary" disabled={!nameDraft.trim()}>保存</button>
                </div>
              </form>
            )}
          </div>
          <div className="pa-head-meta">
            <span className="pa-online"><i /> Agent 在线</span>
            <span className="pa-date">2026.12.03 · THU</span>
          </div>
        </header>

        <section className="pa-hero" aria-label="今日安全摘要">
          <div className="pa-hero-main">
            <span className="pa-hero-kicker">TODAY'S FOCUS</span>
            <h2>先确认风险，<br />再推动行动。</h2>
            <p>19 个情报源已完成同步，识别出 1 个高风险信号、2 项待办行动和 3 条相关知识。</p>
            <button type="button" className="pa-hero-button" onClick={() => openSelection('intel', 'intel-1')}>查看首要风险 <Icon name="arrow-right" size={14} /></button>
          </div>
          <div className="pa-hero-side">
            <div className="pa-hero-number"><strong>03</strong><span>今日优先事项</span></div>
            <div className="pa-hero-stats">
              <div className="pa-hero-stat"><strong>01</strong><span>高风险情报</span></div>
              <div className="pa-hero-stat"><strong>{String(pendingCount + runningCount).padStart(2, '0')}</strong><span>待推进行动</span></div>
              <div className="pa-hero-stat"><strong>{String(knowledge.length).padStart(2, '0')}</strong><span>可用知识条目</span></div>
            </div>
          </div>
        </section>

        <section className="pa-command" aria-label="Agent 指令台">
          <div className="pa-command-top">
            <div><span className="pa-kicker">ASK YOUR AGENT</span><h2>今天想推进什么？</h2></div>
            <span className="pa-command-status">{running ? '正在检索上下文…' : '可调用情报、知识与行动记录'}</span>
          </div>
          <form className="pa-command-form" onSubmit={event => { event.preventDefault(); runCommand(); }}>
            <span className="pa-command-mark" aria-hidden="true">›</span>
            <input value={command} onChange={event => setCommand(event.target.value)} placeholder="例如：分析一下 VPN 凭证攻击风险，并生成处置行动" aria-label="向 Personal Agent 下达指令" />
            <button type="submit" className="pa-command-submit" disabled={running || !command.trim()}>{running ? '处理中' : '发送'}</button>
          </form>
          <div className="pa-quick-prompts">
            <span>快速开始</span>
            {['梳理今日高风险情报', '复盘 VPN 排查清单', '生成 CI/CD 处置行动'].map(prompt => <button key={prompt} type="button" onClick={() => runCommand(prompt)}>{prompt}</button>)}
          </div>
          <div className="pa-agent-note" aria-live="polite"><i /> {agentNote}</div>
        </section>

        <nav className="pa-view-tabs" aria-label="工作台视图">
          {(Object.keys(viewLabels) as ViewKey[]).map(key => (
            <button key={key} type="button" className={view === key ? 'active' : ''} aria-pressed={view === key} onClick={() => setView(key)}>
              {viewLabels[key]}{key === 'actions' && <span>{pendingCount + runningCount}</span>}
            </button>
          ))}
        </nav>

        {view === 'overview' && (
          <div className="pa-overview-grid">
            <section className="pa-panel pa-priority-panel">
              <div className="pa-panel-head"><div><span className="pa-kicker">PRIORITY QUEUE</span><h2>需要你关注</h2></div><span className="pa-muted">按风险与截止时间排序</span></div>
              <div className="pa-priority-list">
                {priorities.map(item => (
                  <button key={`${item.kind}-${item.id}`} type="button" className="pa-priority-item" onClick={() => openSelection(item.kind, item.id)}>
                    <span className="pa-priority-index">{item.index}</span>
                    <span className="pa-priority-copy"><strong>{item.title}</strong><small>{item.meta}</small></span>
                    <Icon name="arrow-right" size={14} className="pa-row-arrow" />
                  </button>
                ))}
              </div>
            </section>

            <section className="pa-panel pa-pulse-panel">
              <div className="pa-panel-head"><div><span className="pa-kicker">AGENT PULSE</span><h2>工作脉搏</h2></div></div>
              <div className="pa-pulse-metrics">
                <div className="pa-pulse-metric"><span>正在执行</span><strong>{runningCount}</strong><small>项</small></div>
                <div className="pa-pulse-metric"><span>等待确认</span><strong>{pendingCount}</strong><small>项</small></div>
                <div className="pa-pulse-metric"><span>今日已沉淀</span><strong>{Math.max(0, knowledge.length - initialKnowledge.length)}</strong><small>条</small></div>
              </div>
              <div className="pa-pulse-callout"><span>建议</span><p>先完成 VPN 账号核查，再处理 CI 令牌轮换。</p></div>
            </section>

            <section className="pa-panel pa-feed-preview">
              <div className="pa-panel-head"><div><span className="pa-kicker">SIGNAL FEED</span><h2>最新情报</h2></div><button type="button" className="pa-text-button" onClick={() => setView('intel')}>查看全部 <Icon name="arrow-right" size={12} /></button></div>
              <div className="pa-signal-list">
                {intelItems.slice(0, 2).map(item => (
                  <button key={item.id} type="button" className="pa-signal-card" onClick={() => openSelection('intel', item.id)}>
                    <span className={`pa-signal-dot ${item.severity}`} />
                    <span><strong>{item.title}</strong><small>{item.source} · {item.time}</small></span>
                    <Icon name="arrow-right" size={14} className="pa-row-arrow" />
                  </button>
                ))}
              </div>
            </section>

            <section className="pa-panel pa-knowledge-preview">
              <div className="pa-panel-head"><div><span className="pa-kicker">KNOWLEDGE LOOP</span><h2>知识在复利</h2></div><button type="button" className="pa-text-button" onClick={() => setView('knowledge')}>进入知识库 <Icon name="arrow-right" size={12} /></button></div>
              <button type="button" className="pa-knowledge-feature" onClick={() => openSelection('knowledge', 'knowledge-1')}>
                <span className="pa-neutral-tag">今日复盘</span><strong>VPN 凭证攻击排查清单</strong><p>已关联 1 条高风险情报，掌握度 82%。</p><span className="pa-progress"><i style={{ width: '82%' }} /></span>
              </button>
            </section>
          </div>
        )}

        {view === 'intel' && (
          <section className="pa-view-section">
            <div className="pa-view-head">
              <div><span className="pa-kicker">INTELLIGENCE</span><h2>情报工作区</h2><p>从信号中提取影响、证据和下一步行动。</p></div>
              <div className="pa-filter-group" aria-label="风险筛选">
                {(['all', 'high', 'medium', 'low'] as const).map(key => (
                  <button key={key} type="button" className={intelFilter === key ? 'active' : ''} onClick={() => setIntelFilter(key)}>{key === 'all' ? '全部' : severityLabels[key]}</button>
                ))}
              </div>
            </div>
            <div className="pa-intel-grid">
              {filteredIntel.map(item => (
                <article key={item.id} className={`pa-intel-card ${item.severity === 'high' ? 'featured' : ''}`}>
                  <button type="button" className="pa-intel-main" onClick={() => openSelection('intel', item.id)}>
                    <div className="pa-intel-meta"><span className={`pa-severity ${item.severity}`}>{severityLabels[item.severity]}</span><span>{item.source}</span><span>{item.time}</span></div>
                    <h3>{item.title}</h3>
                    <p>{item.summary}</p>
                    <div className="pa-tag-row">{item.tags.map(tag => <span key={tag}>{tag}</span>)}</div>
                  </button>
                  <div className="pa-intel-actions">
                    <span>置信度 <strong>{item.confidence}%</strong></span>
                    <button type="button" className="pa-button secondary" onClick={() => saveIntel(item.id)}>沉淀为知识</button>
                    <button type="button" className="pa-button primary" onClick={() => createAction(item.id)}>转为行动</button>
                  </div>
                </article>
              ))}
            </div>
          </section>
        )}

        {view === 'knowledge' && (
          <section className="pa-view-section">
            <div className="pa-view-head">
              <div><span className="pa-kicker">KNOWLEDGE</span><h2>知识沉淀</h2><p>让每一次处置都成为可复用的个人经验。</p></div>
              <input className="pa-search" value={knowledgeQuery} onChange={event => setKnowledgeQuery(event.target.value)} placeholder="搜索知识条目" aria-label="搜索知识条目" />
            </div>
            <div className="pa-knowledge-grid">
              {filteredKnowledge.map(item => (
                <button key={item.id} type="button" className="pa-knowledge-card" onClick={() => openSelection('knowledge', item.id)}>
                  <div className="pa-knowledge-card-top"><span className="pa-neutral-tag">{item.category}</span><span>{item.updated}</span></div>
                  <h3>{item.title}</h3>
                  <p>{item.summary}</p>
                  <div className="pa-knowledge-card-foot"><span>关联 {item.links.length} 条情报</span><span>掌握度 {item.mastery}%</span></div>
                  <span className="pa-progress"><i style={{ width: `${item.mastery}%` }} /></span>
                </button>
              ))}
            </div>
            {filteredKnowledge.length === 0 && <div className="pa-empty">没有匹配的知识条目。试试更短的关键词。</div>}
          </section>
        )}

        {view === 'actions' && (
          <section className="pa-view-section">
            <div className="pa-view-head">
              <div><span className="pa-kicker">ACTION LOOP</span><h2>行动闭环</h2><p>从建议到执行回执，每一步都有迹可循。</p></div>
              <span className="pa-muted">{actions.filter(item => item.status === 'done').length} / {actions.length} 已完成</span>
            </div>
            <div className="pa-action-board">
              {(['pending', 'running', 'done'] as ActionStatus[]).map(status => (
                <div key={status} className="pa-action-column">
                  <div className="pa-column-head"><span className={`pa-status ${status}`}>{statusLabels[status]}</span><strong>{actions.filter(item => item.status === status).length}</strong></div>
                  <div className="pa-column-body">
                    {actions.filter(item => item.status === status).map(item => (
                      <button key={item.id} type="button" className="pa-action-card" onClick={() => openSelection('action', item.id)}>
                        <span className="pa-action-source">{findIntel(item.source)?.tags[0] ?? '安全行动'}</span>
                        <h3>{item.title}</h3>
                        <p>{item.summary}</p>
                        <div className="pa-action-meta"><span>{item.due}</span><span>{item.owner}</span></div>
                        <span className="pa-progress"><i style={{ width: `${item.progress}%` }} /></span>
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        <footer className="pa-footer"><span>SECNEWS · PERSONAL SECURITY AGENT</span><span>本地交互 Demo · 数据仅用于展示</span></footer>
      </main>

      {selection && (
        <AgentContextDrawer
          selection={selection}
          knowledge={knowledge}
          actions={actions}
          onClose={() => setSelection(null)}
          onSaveIntel={saveIntel}
          onCreateAction={createAction}
          onAdvanceAction={advanceAction}
        />
      )}

      {toast && <div className="pa-toast" role="status">{toast}</div>}
    </>
  );
}

export default PersonalAgentWorkbench;
