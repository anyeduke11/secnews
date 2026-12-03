# V9-B6 / DEV-0474 独立复核 — 视角 B（IA 迁移完整性 / 深链 / 测试有效性 / 门禁）

> 复核对象：工作区未提交变更（`git status --short` 见 §9）。只读复核，未修改仓内文件（唯本文件）。
> 变异副本：`/tmp/v9b6B/frontend`（rsync 工作区副本 + node_modules 软链），未触碰仓库。
> 不采信 DEV_LOG / CHANGELOG 的结论，下列均为自算。

## 逐条结论

### 1. 面板零丢失盘点 — 成立

基线 `git show HEAD:frontend/src/components/settings/SettingsPage.tsx` 渲染 21 个面板，新版全部存在，**零丢失**：

| 原区段 | 原面板 | 新区段 |
|---|---|---|
| overview | SettingsDashboard | overview |
| general | ModeSwitcher / GeneralSettings / PracticeDomainsCard / ContentPreferencesCard / OrgProfileCard | profile（全 5 个） |
| general | RuntimeVisibilityCard / FeatureGatesCard | knowledge / ai（分拆） |
| models | ModelsSettings | ai |
| collection | CollectionScheduleInfo | polling |
| collection | QualitySettings / SourceSettings / InfoFilterCard | sources |
| collection | KLQueueCard / AutoIntakeCard | knowledge |
| network | ProxySettings / MCPSettingsCard | sources |
| ops | OpsRunsPanel | tasks |
| ops | DatabaseMaintenance | data |
| ops | ExportActionsCard / RejectionLogCard | notify |

**未出现在新版的面板 = 0。** 新版 9 项分支逐一对照：profile 5 卡 / knowledge 3 卡 / sources 5 卡 / ai 2 卡 / polling 1 / notify 2 / tasks 1 / data 1 / overview dashboard，无空壳分支。

### 2. 旧 cat 深链全量 — 成立（2 条存在语义衰减，见 §建议）

仓库内运行时 `?cat=` 重定向共 4 条（`frontend/src/routes/index.tsx`）：

| 来源 | 链接 | 旧落点 | 新落点（resolveSection） | 语义卡片 |
|---|---|---|---|---|
| L76 `/sentinel/settings` | `?cat=general` | general | profile | 主题/模式/兴趣 ✓；**RuntimeVisibility / FeatureGates 不再出现**（迁 knowledge / ai） |
| L158 `/quality/rejection` | `?cat=ops` | ops | notify | **RejectionLogCard ✓**（需求所指卡片在）；OpsRunsPanel / DatabaseMaintenance 不在 |
| L175 `/secnews/image` | `?cat=models` | models | ai | ModelsSettings ✓ |
| L178 `/secnews/settings` | `?cat=collection` | collection | sources | Source/Quality/InfoFilter ✓；调度→polling、KL/AutoIntake→knowledge |

其余为测试/注释/文档字符串（`nav4_shell.test.tsx:506`、`QualityDashboardPage.test.tsx`、`ROUTE_REGISTRY.md`、`design/_research/*`、`design/redesign-v1/assets/js/*`、`MaintPage.tsx` 注释的 `?cat=maintenance` 旧实现同样回落 overview，非回归）。运行时路径全部不白屏，`/quality/rejection` 的核心诉求（拒收日志）成立。

### 3. 删除项残留 — 成立

`SECTION_GROUP_LABELS` / `SectionGroup` / `SectionDef.group` 全仓（`frontend/src`）检索仅剩 `sections.tsx:10` 一句历史注释；`settings-group-*` testid 无任何消费者。`sections` 的导入方仅 `SettingsPage.tsx` / `SettingsDashboard.types.ts` / `sections.test.ts`，均不引用 group。无残留。

### 4. 面板防御修复正确性 — 成立

- `ModelPoolPanel`：`snap.platforms ?? []`、`snap.agent_channels ?? []`、`p.models?.[0]` — 字段缺失时降级为空列表，`!snap`（fetch 失败）仍走「模型池不可用」提示，**未掩盖请求错误**。
- `PracticeDomainsCard`：`recs.recommended ?? []` → `pendingRecs=[]`，推荐区不渲染，非错误掩盖。
- 最小复现（`/tmp/v9b6B`，fetch 对 `/api/llm/pool`、`/api/interest/domains/recommendations` 返回 `{}`）：
  - 修复版：`2 passed`（panel 渲染、无 agent 行、无 interest-advisor）。
  - 反向变异（撤回 4 处 `?? []`）：`2 failed`，证明原代码在该输入下确会崩溃，修复不是无因防御。
- 备注：后端 `backend/services/ai_hub/pool.py:159-160` 恒返回 `platforms` / `agent_channels`，该「字段缺失」输入来自新增 `SettingsPage.test.tsx` 的兜底 mock（未知端点一律 `{}`），非线上可观测缺陷（见 §建议）。

### 5. 测试有效性变异 — 部分不成立（M4 未变红）

| 变异 | 结果 | 证据 |
|---|---|---|
| M1 profile/knowledge 顺序对调 | **变红** | `2 failed`（sections.test「顺序一致」+ SettingsPage.test「导航顺序固定」） |
| M2 `LEGACY_CAT_MAP.ops = 'data'` | **变红** | `2 failed`（sections.test 旧 cat 可解析 + SettingsPage.test `?cat=ops → 通知与输出`） |
| M3 `setActiveSection` 空操作 | **变红** | `1 failed`（SettingsPage.test「点击 AI 分析引擎 → 内容区切换」） |
| M4 从 ai 分支删 `<FeatureGatesCard />` | **不变红** | 全量 `120 passed / 825 passed`（`/tmp` 全跑）。覆盖缺口：无任何测试断言 ai 区段内容，各 8 项的「非空壳」均未被机械校验。 |

（M4 首次跑出现的 `nav4_shell` UNIMPLEMENTED 失败是 `/tmp` 缺 `docs/UNIMPLEMENTED.md` 的副本伪影，软链 docs 后消失，与变异无关。）

### 6. 测试断言质量（Rule 9）— 成立（有弱断言，见下）

- `sections.test.ts`：顺序/标签逐项相等 + 映射目标存在性，强。
- `SettingsPage.test.tsx`：导航顺序强；「点击切换」用 `queryByText('快速跳转')===null` 作为「已换区段」的代理断言，弱于直接断言「能力开关」出现；只覆盖 AI 一支，其余 7 项点击无覆盖（M4 缺口根因）。
- 深链用例用 `document.querySelector('.sn-set-navitem.active')`（类选择器），能反映高亮但依赖样式类名，韧性一般；未断言落点内容卡片。
- `SettingsDashboard.test.tsx` 改动仅替换 tile testid，断言存在性，可接受；`QUICK_JUMPS` 的 `cat: SectionKey` 由 TS 编译期约束，类型层已防断链。

### 7. 行数约束 — 成立（组件全部 ≤300；CSS 超为既有）

`frontend/src/AGENTS.md` **无「单文件 ≤300 行」规则**（全文检索无命中；≤300 系 `docs/FRONTEND_REWRITE_V1_PLAN.md` 的历史重构口径）。按该口径逐文件：`SettingsPage.tsx` 172 / `sections.tsx` 123 / `SettingsPage.test.tsx` 91 / `sections.test.ts` 48 / `SettingsDashboard.tsx` 222 / `.types.ts` 58 / `.test.tsx` 174 / `ModelPoolPanel.tsx` 191 / `PracticeDomainsCard.tsx` 232。`settings-shell.css` 433 行（本批 +53，基线已 380 行，属既有超限，非本批引入）。

### 8. 门禁复跑 — 成立

| 门 | 结果 |
|---|---|
| `npx vitest run` | `Test Files 120 passed (120)` / `Tests 825 passed (825)` — 与声称一致 |
| `npx tsc --noEmit` | 退出 0 |
| `npx vite build --logLevel error` | 退出 0（仅 caniuse-lite 6 个月旧提示） |
| `python3 scripts/generate_meta.py --check` | 退出 0，`OK`（56/19/93/147，AGENTS 7/7 一致） |

### 9. git 卫生 — 成立（需补登 2 个新文件）

`git status --short`：11 改 + 4 未跟踪。需入提交：`frontend/src/components/settings/SettingsPage.test.tsx`（新测试）、`docs/devlog/archive-DEV-0461_DEV-0461.md`（DEV_LOG 拆分产物，应与 DEV_LOG/INDEX 同提交）。按任务口径排除：`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip`（72K，未 ignore）。`_v9shots/` 已被 `.gitignore:203` 覆盖（`git status --ignored` 显示 `!!`），`frontend/dist`、`coverage` 亦 ignore。无其它可疑路径。

### 10. 断链（导航 9 项 + 5 快捷卡）— 成立

`SettingsDashboard` 的 `QUICK_JUMPS` = profile / ai / sources / notify / tasks，源健康按钮 `onJump('sources')`；`Props.onJump: (cat: SectionKey) => void` 由 TS 保证只能是 SECTIONS 内 key，9 项 nav 的 `setActiveSection(s.key)` 同理。`renderContent` 对 9 个 key 全部有分支。逐项验证无断链。

## 必须修复

1. **M4 测试覆盖缺口（阻断）**：`FeatureGatesCard` 从 ai 分支删除后全量仍 825 绿。至少补一条「切到 AI 分析引擎后出现『能力开关』」或「8 个区段逐一渲染出非空内容」的断言，让「8 项无空壳」成为机械可验证契约而非自述。
2. **文档 IA 漂移（阻断，按 AGENTS「spec 漂移禁止」）**：`frontend/src/routes/ROUTE_REGISTRY.md:65` 仍写 `/settings … 6 配置分区（overview/general/models/collection/network/ops）`，与现 9 项 IA 冲突，需同提交更新。

## 建议但不阻断

- 旧深链语义衰减：`?cat=general` 不再含 RuntimeVisibilityCard/FeatureGatesCard；`?cat=ops` 不再含 OpsRunsPanel/DatabaseMaintenance。代码路径上 `general`/`ops` 的既有用途（`/sentinel/settings` 泛设置、`/quality/rejection` 拒收日志）均仍满足；但 `design/_research/prd-capabilities.md`、`design/redesign-v1/assets/js/registry.js` 中「能力开关 → ?cat=general」「失败面板 → ?cat=ops」已不直达，如需保留可按用途增补细粒度 legacy key（如 `gates`/`runs`）或改文档链接。
- 死 CSS：`settings-shell.css` 保留 `.st-snav-group` / `.st-sidenav-item` / `.st-snav-*`（原分组导航样式），组件已不再输出这些类，可清理（不影响功能）。
- 注释准确性：`settings-shell.css` V9-B6 头注释称「令牌全部走 settings-shell.css 内已定义」，但 `--sn-bg-card` / `--sn-lime` 仅定义在 `shell/shell.css` 的 `.sentinel` 作用域（页面在壳内可继承，运行无碍），注释与事实不符。
- `SettingsDashboard.types.ts` 文件末尾缺换行（diff 有 `\ No newline at end of file`）。
- `PracticeDomainsCard` 仅防御 `recommended`；若后端返回 `{recommended:[...]}` 而缺 `reasons`，`recs.reasons[d]` 仍会崩（后端契约要求 `reasons`，风险低，非本批范围）。
- 生产防御由测试 mock 形状驱动：后端 `pool.py` 恒返回两数组，建议把 `SettingsPage.test.tsx` 的兜底 mock 改为返回最小合法形状，避免未来继续为「不可能输入」在生产代码加分支（Rule 2/5）。

## 我无法判定的缺口

- 无法确认 8 项 IA 与 demo `#page-settings` 的逐项文案/顺序是否 100% 一致：本复核未解压 `docs/sentinel-v9-linked-demo.zip`，仅以 `sections.tsx` 与测试自述的 8 项标签为准。
- 无法判定 1440px 真实渲染下新 `.sn-set-*` 的视觉效果（无视觉基线，jsdom 不渲染样式）；仅确认类名与令牌能解析。
- 无法判定 `settings-shell.css` 中 `--sn-bg-card`/`--sn-lime` 在「设置页脱离 `.sentinel` 单独渲染」场景的降级表现（当前路由恒在壳内，未复现该场景）。
