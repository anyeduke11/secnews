# F5 独立复核 — 前端视觉重做 R0-R5 (B-VISUAL-R5)

- 复核时间: 2026-11-30 22:05 (Asia/Shanghai)
- 复核方式: 无上下文独立只读 reviewer。仅凭仓库文件原文 + 自行复算（grep / git diff / git show / npx vitest），不采信 `.trae/documents/` 计划文档与 DEV_LOG 的结论。
- 基线: HEAD = `491e84c`；工作区含视觉批与 DEV-0440/0441 API 批混合未 commit 改动，逐文件内容判定归属。

---

## A1. `data-theme` attribute 全站只落 light/dark/paper — **成立**

**命令 1（全仓写入点枚举）**
```
grep -rn "setAttribute('data-theme'" frontend/   # 及 data-theme|dataset.theme 全量扫描
```
输出仅两处写入点：
- `frontend/index.html:18` — 内联 IIFE
- `frontend/src/contexts/ThemeContext.tsx:73` — Provider effect

其余命中均为 CSS 选择器/测试断言/注释；`hooks/useThemeColors.ts:51` 只是 MutationObserver **读取** attribute，不写入。

**命令 2（两处映射逻辑逐读）**
- `ThemeContext.tsx:31-33`：`resolveTheme(mode, sysDark) => mode === 'system' ? (sysDark ? 'dark' : 'light') : mode`，返回类型 `ResolvedTheme = 'dark' | 'light' | 'paper'`（L15）；L73 写入的是 `resolved`。意图（含 system）只进 `localStorage`（L74），state 初始化（L60）与 `theme-changed` 事件（L92/L96）均白名单校验四值。
- `index.html:13-18`：先白名单校验（非法值→`'light'`），`system` 按 `prefers-color-scheme` 映射为 `dark|light` 后才 `setAttribute`。'system' 字面量在两处都不可能到达 attribute。

**命令 3（实证）**
```
cd frontend && npx vitest run src/contexts/ThemeContext.test.tsx src/shell/AppShell.test.tsx src/routes/__tests__/nav4_shell.test.tsx
→ Test Files 3 passed (3), Tests 76 passed (76)
```
其中 ThemeContext.test.tsx 直接断言 `storage='system' + OS dark → data-theme=dark`（attribute 非 system）。

---

## A2. 壳守卫未被削弱 — **成立**

**命令 1（it/test 计数 工作区 vs HEAD）**
```
grep -cE '\b(it|test)\(' frontend/src/routes/__tests__/nav4_shell.test.tsx frontend/src/shell/AppShell.test.tsx
git show HEAD:<同两文件> | grep -cE '\b(it|test)\('
```
输出：nav4_shell `50 / 50`；AppShell `10 / 10`。计数持平。

**命令 2（diff 内容防"计数持平但断言弱化"）**
```
git diff -- frontend/src/routes/__tests__/nav4_shell.test.tsx frontend/src/shell/AppShell.test.tsx
```
- `nav4_shell.test.tsx`：工作区无 diff（git status 亦未列出该文件为 M）→ 未触碰。
- `AppShell.test.tsx`：仅主题 describe 块由三态轮换改为四态轮换，**净增** 2 条 `expect(localStorage)` 断言与 1 个轮换步骤（paper→system→light），无删除断言。

**命令 3（实证）**：同 A1 vitest 运行，两文件 60 用例全绿。

---

## A3. 硬编码色值清偿 — **成立（附一条正则误报备注）**

**命令 1（按主张原样复算）**
```
grep -rEn '#[0-9a-fA-F]{3,8}\b|rgba?\([0-9]' frontend/src/components --include='*.tsx' --include='*.ts' \
  | grep -vE '\.test\.(tsx|ts):' | grep -vE 'var\(--[a-zA-Z0-9-]+,\s*[^)]*\)'
```
命中 7 个文件（24 行）。其中 `frontend/src/components/v1/CaseDetailPage.tsx:59` 的命中是 HTML 实体 `&#123;caseId&#125;`（`#123` 被 hex 模式误捕），**不是色值**，且该文件无 token-exception 注释——若按主张字面"剩余命中全部位于带注释文件"，此文件构成反例；按"硬编码色值"实质口径则为误报。

**命令 2（排除实体后复算 + 逐文件核注释）**
```
... | grep -vE '&#[0-9]+;'          # 剩 6 文件 23 行
grep -n 'token-exception' <6文件>
```
剩余 6 文件全部含 `token-exception` 注释，逐文件确认：
| 文件 | 命中数 | token-exception 注释行 |
|---|---|---|
| knowledge/planningModel.ts | 10 | L31 |
| knowledge/LifecycleProgress.tsx | 5 | L19 |
| knowledge/compoundingDashboardModel.ts | 5 | L45 |
| components/TodoItem.tsx | 2 | L139（紧邻 L141-142 rgba 阴影） |
| components/report/utils.tsx | 2 | L41 |
| knowledge/KnowledgeCompoundingDashboard.tsx | 1 | L41 |

结论按色值实质口径判**成立**；备注：复核命令应追加 `grep -vE '&#[0-9]+;'` 消噪，CaseDetailPage 命中为 `&#123;` 实体非色值。

---

## A4. tokens.css 别名层零新色值 + light 核心值与 demo 一致 — **成立**

**命令 1（R1 别名块 diff）**
```
git diff -- frontend/src/tokens/tokens.css
```
R1 新增 11 行（tokens.css L73-83）：`--bg/--card/--hover/--cat-sec/--cat-ai/--cat-fin/--cat-startup/--cat-bid/--cat-general/--cat-github/--cat-tech`，全部为 `var(--既有token)` 纯转发，diff 中零色值字面量。

**命令 2（light 三值核对 demo）**
```
grep -nE -- '--bg:|--ink:|--mint:' design/redesign-v1/assets/css/style.css   # light 块 L25-29
grep -nE -- '--bg-primary:|--ink:|--mint:' frontend/src/tokens/tokens.css     # light :root 块 L190/204/212
```
| 值 | demo light | 仓内 light | 一致 |
|---|---|---|---|
| --bg | `#edf1f7` | `--bg-primary: #edf1f7` | ✓ |
| --ink | `#14294a` | `--ink: #14294a` | ✓ |
| --mint | `#04785c` | `--mint: #04785c` | ✓ |

加验 `--card #ffffff`、`--hover #e2e9f3` 亦一致。仓内 light mint 与 demo 相同，无需差异报告。

---

## A5. API/数据层零改动（视觉批） — **成立**

**命令 1（改动统计）**
```
git diff --stat -- backend/ frontend/src/api/ frontend/src/hooks/
```
输出：`frontend/src/hooks/` **零文件**；`frontend/src/api/` 仅 advice.ts (+18)、knowledgeIntake.ts (+14)；backend/ 8 文件（advice_api / v1_knowledge_intake_api / extensions / scheduler×2 / tests×2 等）。

**命令 2（文件级内容判批，工作区混合两批未 commit）**
```
git diff -- frontend/src/api/advice.ts frontend/src/api/knowledgeIntake.ts
```
两文件新增内容均为**批量端点函数**（`generateAdviceBatch` / `generateKnowledgeBatch` + 响应 interface），注释显式标注 `DEV-0441`，路径对应后端 `/api/v1/advice/generate-batch`、`/api/v1/knowledge/intake/generate-batch`；佐证：新增未跟踪文件 `backend/tests/test_advice_intake_batch_api.py`。无任何样式/视觉内容混入。backend 改动同属该 API 批，非视觉批。`frontend/src/routes/ROUTE_REGISTRY.md` diff (+2/-1) 属主张允许的文档类。

结论：视觉批 R0-R5 对 `frontend/src/api`、`frontend/src/hooks` 零触碰；api 下的改动可内容级归因到 DEV-0441 批（即主张的豁免项）。

---

## 总结

A1 成立 / A2 成立 / A3 成立（附注：主张原命令会误捕 `&#123;` HTML 实体于 CaseDetailPage.tsx，非色值，消噪后 6 个命中文件全部带 token-exception 注释）/ A4 成立 / A5 成立。实证：相关 3 个测试文件 76 用例全绿。无阻断项；唯一建议是 A3 类清偿 grep 应排除数字 HTML 实体模式。
