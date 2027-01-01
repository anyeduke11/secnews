export interface ColorToken {
  name: string
  cssVar: `--${string}`
  hex: string
  group: 'surface' | 'ink' | 'accent' | 'status' | 'border'
  usage: string
}

export const COLOR_TOKENS: ColorToken[] = [
  { name: '画布 Canvas', cssVar: '--canvas', hex: '#F3F6F3', group: 'surface', usage: '页面底层背景' },
  { name: '纸面 Surface', cssVar: '--surface', hex: '#FFFFFF', group: 'surface', usage: '卡片、弹窗、抽屉' },
  { name: '次级面 Subtle', cssVar: '--surface-subtle', hex: '#F7F9F7', group: 'surface', usage: '表头与内嵌分组' },
  { name: '静音面 Muted', cssVar: '--surface-muted', hex: '#ECF1EE', group: 'surface', usage: '筛选区与轨道底色' },
  { name: '选中面 Selected', cssVar: '--surface-selected', hex: '#E4F3ED', group: 'surface', usage: '列表与导航选中' },
  { name: '主文字 Ink Strong', cssVar: '--ink-strong', hex: '#15221E', group: 'ink', usage: '标题与关键结论' },
  { name: '正文 Ink', cssVar: '--ink', hex: '#263730', group: 'ink', usage: '正文与表格内容' },
  { name: '次正文 Secondary', cssVar: '--ink-secondary', hex: '#465851', group: 'ink', usage: '辅助说明与字段名' },
  { name: '弱提示 Muted', cssVar: '--ink-muted', hex: '#5B6C65', group: 'ink', usage: '时间戳与来源元信息' },
  { name: '深杉绿 Accent', cssVar: '--accent', hex: '#176B56', group: 'accent', usage: '主按钮、当前态、关键链接' },
  { name: '悬停杉绿 Accent Hover', cssVar: '--accent-hover', hex: '#105644', group: 'accent', usage: '主交互悬停与按下' },
  { name: '杉绿浅底 Accent Soft', cssVar: '--accent-soft', hex: '#E6F3EE', group: 'accent', usage: '选中徽标与轻强调面' },
  { name: '信号青柠 Signal', cssVar: '--signal-lime', hex: '#B8E05C', group: 'accent', usage: '仅图形装饰，不作文字色' },
  { name: '紧急 Critical', cssVar: '--critical', hex: '#A61B14', group: 'status', usage: '严重风险文字' },
  { name: '紧急浅底 Critical Soft', cssVar: '--critical-soft', hex: '#FDECEA', group: 'status', usage: '严重风险徽标底' },
  { name: '高危 High', cssVar: '--high', hex: '#96300E', group: 'status', usage: '高危风险文字' },
  { name: '高危浅底 High Soft', cssVar: '--high-soft', hex: '#FFF0E6', group: 'status', usage: '高危风险徽标底' },
  { name: '关注 Warning', cssVar: '--warning', hex: '#7C4700', group: 'status', usage: '待复核与降级提示' },
  { name: '关注浅底 Warning Soft', cssVar: '--warning-soft', hex: '#FFF3DC', group: 'status', usage: '告警提示底色' },
  { name: '情报 Info', cssVar: '--info', hex: '#1D568F', group: 'status', usage: '外部信息与参考链接' },
  { name: '情报浅底 Info Soft', cssVar: '--info-soft', hex: '#EAF3FC', group: 'status', usage: '事实来源标识底色' },
  { name: '控件边界 Strong Border', cssVar: '--border-strong', hex: '#788981', group: 'border', usage: '输入框与可交互控件轮廓' },
]

export const TYPE_SCALE = [
  { token: '--text-4xl', label: 'Display', size: '36px', sample: '看见信号，留存证据' },
  { token: '--text-3xl', label: 'Heading 1', size: '28px', sample: '安全情报态势与研判队列' },
  { token: '--text-2xl', label: 'Heading 2', size: '22px', sample: '从全文证据到可执行行动' },
  { token: '--text-xl', label: 'Heading 3', size: '18px', sample: 'CVE-2026-48219 供应链投毒研判' },
  { token: '--text-lg', label: 'Body Large', size: '16px', sample: '关键结论先给证据锚点，再给出模型推断。' },
  { token: '--text-sm', label: 'Body Default', size: '14px', sample: '跨源情报已完成实体对齐与 ATT&CK 映射。' },
  { token: '--text-2xs', label: 'Meta Minimum', size: '12px', sample: '2026-12-31 14:32 · CISA KEV · 全文已核验' },
] as const

export const SPACING_TOKENS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16] as const

export const CONTRAST_CHECKS = [
  { label: '主标题 / 纸面', fg: '--ink-strong', bg: '--surface', min: 4.5 },
  { label: '正文 / 画布', fg: '--ink', bg: '--canvas', min: 4.5 },
  { label: '次正文 / 纸面', fg: '--ink-secondary', bg: '--surface', min: 4.5 },
  { label: '弱提示 / 静音面', fg: '--ink-muted', bg: '--surface-muted', min: 4.5 },
  { label: '白字 / 主按钮', fg: '--ink-on-accent', bg: '--accent', min: 4.5 },
  { label: '深杉绿 / 浅杉底', fg: '--accent-contrast-text', bg: '--accent-soft', min: 4.5 },
  { label: '紧急文字 / 紧急浅底', fg: '--critical', bg: '--critical-soft', min: 4.5 },
  { label: '高危文字 / 高危浅底', fg: '--high', bg: '--high-soft', min: 4.5 },
  { label: '关注文字 / 关注浅底', fg: '--warning', bg: '--warning-soft', min: 4.5 },
  { label: '情报文字 / 情报浅底', fg: '--info', bg: '--info-soft', min: 4.5 },
  { label: '控件边界 / 纸面（非文本）', fg: '--border-strong', bg: '--surface', min: 3 },
] as const

export const MOTION_TOKENS = [
  { name: '即时反馈', value: '90ms', usage: '按压态、悬停底色、开关响应' },
  { name: '微交互', value: '160ms', usage: '标签页下划线、徽标状态切换' },
  { name: '面板进出', value: '220ms', usage: '抽屉、弹窗、Toast 位移与透明' },
] as const
