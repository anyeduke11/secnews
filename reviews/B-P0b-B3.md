# B-P0b-B3 独立复核（无上下文只读 reviewer）

> **复核对象**：v0.8.10 P0-b B3 — 引擎基座收口（sessionsDir 重定向翻案 + pi SDK 升 1.7.0 + sessionFile 透传）
> **复核人**：独立只读 reviewer（无实现侧上下文，仅凭仓库文件原文 + 自行复算）
> **复核快照**：`HEAD = ba57363`（B2），B3 全部改动位于**未提交工作区**
> **工作区 diff 指纹**：`git diff | shasum -a 256` = `95a45de9a871a907…`（复核期间被实现侧改动过两次：10:00:33 `backend/tests/test_agent_engine.py` +2 用例、10:00:45 `DEV_LOG.md`；此后指纹稳定，全部结论锚定最终快照）
> **复核日期**：2026-11-28
> **约束遵守**：全程只读；唯一写入 = 本文件；仓内脚本/测试产物一律落在 `/tmp`；未读 `reviews/B-P0b-B2.md` 的 reviewer 结论段（仅在核对被推翻事实时读取其「hello 实测」原始证据段与本次被追加的「实现侧补记」段）

---

## 0. 结论速览

| # | 复核项 | 结论 |
|---|--------|------|
| 1 | 翻案成立性（SDK 重定向 + 缓冲语义） | **成立** |
| 2 | SDK 升版正确性 | **部分成立**（lockfile/豁免表成立；`--frozen-lockfile` 不返回 0；「pi CLI 未被改动」**不成立**） |
| 3 | 引擎回归（build/typecheck/test + 变异测试） | **成立** |
| 4 | `sessionFile` 语义正确性 | **部分成立**（「flush 前省略该字段」**不成立**） |
| 5 | Python 侧一致 | **成立**（定向 31 passed，非题面期望的 29 — 实现侧在复核期间又加了 2 个用例） |
| 6 | 文档纠偏完整性 | **部分成立**（3 处口径不成立 + PRD 交付状态未同步） |
| 7 | 架构数字不变 | **成立** |
| 8 | 无数据污染 | **成立** |
| 9 | 全量 pytest | **成立**（0 failed；含时点说明） |
| 10 | 遗留债登记 | **成立**（债务已如实登记未清；脚本行为复算亦成立） |

**最终判断：仍需修复（3 项，均为口径/事实类，非功能缺陷）** — 见 §12。

---

## 1. 翻案成立性（核心）— 结论：**成立**

### 1.1 SDK 源码级证据（1.7.0，装在 `agent-engine/node_modules/`）

`/Users/duke/Documents/hotspot/agent-engine/node_modules/@earendil-works/pi-coding-agent/dist/core/session-manager.js`

```
1341:    static create(cwd, sessionDir, options) {
1342:        const dir = sessionDir ? normalizePath(sessionDir) : getDefaultSessionDir(cwd);
1343:        return new SessionManager(cwd, dir, undefined, true, options);
1344:    }
```
→ 第二参 `sessionsDir` 被采纳为 `sessionDir`；省略时才回落 `getDefaultSessionDir(cwd)`（`~/.pi/agent/sessions/<encoded-cwd>/`）。

```
705:    newSession(options) {
...
725:        if (this.persist) {
726:            const fileTimestamp = timestamp.replace(/[:.]/g, "-");
727:            this.sessionFile = join(this.getSessionDir(), `${fileTimestamp}_${this.sessionId}.jsonl`);
```
→ 会话文件路径 = `join(sessionDir, ...)`，落在**指定目录**内。

```
805:    _hasConversation() {
806:        return this.fileEntries.some((e) => e.type === "message" && (e.message.role === "user" || e.message.role === "assistant"));
807:    }
808:    _persist(entry) {
809:        if (!this.persist || !this.sessionFile) return;
811:        if (!this.flushed) {
812:            if (!this._hasConversation()) return;         // ← 缓冲态直接返回，不建文件
814:            const fd = openSync(this.sessionFile, "wx");  // ← 首个 user/assistant message 才建文件
```
→ **缓冲语义**：`appendCustomEntry` 写入的是 `type:"custom"` 条目（`_hasConversation()` 只认 `type:"message"` 且 role ∈ {user, assistant}），故仅 custom 时全部条目滞留内存、文件不落地。

### 1.2 独立复现脚本（仓外 `/tmp`，未在仓库内落任何文件）

脚本：`/tmp/b3_repro/repro.mjs`（直接 import 已安装的 1.7.0 `dist/index.js`；`cwd` 与 `sessionsDir` **分离**，与引擎生产用法一致）

```
$ cd /tmp/b3_repro && node repro.mjs
cwd          = /var/folders/.../b3-repro-cwd-ceNTTB
sessionsDir  = /var/folders/.../b3-repro-sessions-aBiM4L

--- STEP1 (appendCustomEntry only) ---
getSessionFile()      = .../b3-repro-sessions-aBiM4L/2026-11-28T01-59-14-884Z_01a21fe0-....jsonl
path in sessionsDir?  = true
path in ~/.pi pool?   = false
file exists?          = false
sessionsDir contents  = []

--- STEP2 (after appendMessage) ---
getSessionFile()      = .../b3-repro-sessions-aBiM4L/2026-11-28T01-59-14-884Z_01a21fe0-....jsonl
same path as STEP1?   = true
file exists?          = true
sessionsDir contents  = ["2026-11-28T01-59-14-884Z_01a21fe0-....jsonl"]
file size             = 503
resolved path in dir? = true

--- STEP2 file entries (line count = 3) ---
  type=session
  type=custom customType=hotspot.session
  type=message role=user
header.cwd             = /var/folders/.../b3-repro-cwd-ceNTTB
header.cwd == cwd?     = true

--- ~/.pi default pool file count before/after = -1 / -1 ---
```

**回答复核问项**：
- `appendCustomEntry` 后目标目录为空？**是**（`sessionsDir contents = []`）。
- `getSessionFile()` 是否位于指定 sessionsDir 内（而非 `~/.pi/agent/sessions/`）？**是**（`path in sessionsDir? = true`；`path in ~/.pi pool? = false`）。
- `appendMessage` 后文件是否出现在指定目录内、内容是否完整可回放？**是**（3 行 = header `session` + `custom` + `message`；`header.cwd` 与传入 cwd 一致）。
- 结论：**重定向有效**；空目录成因 = **缓冲语义**（非 SDK 忽略第二参）。

### 1.3 1.6.0 对照复现（验证「1.6.0 起实测有效」这句注释）

仓外装 1.6.0（`/tmp/b3_sdk160`，`npm view @earendil-works/pi-coding-agent@1.6.0 version` → `1.6.0`）后跑同一脚本：

```
$ cd /tmp/b3_sdk160 && node repro160.mjs
SDK version: 1.6.0
STEP1 getSessionFile()    = .../b3-160-sessions-aRC44s/2026-11-28T01-59-46-831Z_....jsonl
STEP1 in sessionsDir?     = true
STEP1 in ~/.pi?           = false
STEP1 file exists?        = false
STEP1 sessionsDir content = []
STEP2 file exists?        = true  same path: true
STEP2 sessionsDir content = ["2026-11-28T01-59-46-831Z_....jsonl"]
STEP2 entry types         = session, custom, message
```
→ 1.6.0 与 1.7.0 行为**完全一致**。`agent-engine/src/runtime.ts:42` 的注释「1.6.0 起实测有效, 1.7.0 维持」**成立**。

### 1.4 端到端旁证（实现侧 e2e 产物，仓内只读复算）

```
$ ls data/agent-sessions/
2026-11-28T01-49-35-087Z_01a21fd7-efee-7533-b693-fa85de2227ee.jsonl
$ wc -l → 7 ；entry types = session / custom(hotspot.session) / model_change /
            thinking_level_change / message(system) / message(user) / message(assistant)
header cwd: /Users/duke/Documents/hotspot/agent-engine
assistant text block: '\n\n收到'
```
→ 真实带 prompt 的引擎会话落 `<repo>/data/agent-sessions/`，**不是** `~/.pi/agent/sessions/`。DEV-0423 / CHANGELOG / PROGRESS 中「7 条 entry、assistant 回复『收到』」的描述与磁盘实物一致。

### 1.5 「`~/.pi` 命中 = 历史文件池干扰」的佐证

```
$ ls ~/.pi/agent/sessions/--Users-duke-Documents-hotspot-- | wc -l → 26955 个条目（历史池）
$ ls -lt ~/.pi/agent/sessions/--Users-duke-Documents-hotspot-- | head -3
2026-11-28T01-58-55-583Z_01a21fe0-...jsonl   11月 28 09:58   ← 系统 pi CLI 自身会话（cwd=hotspot）
```
→ B2 hello 实测时该目录已被上万历史文件占满，「目录里见过 JSONL」不足以证明是本次会话产物。**翻案因果链完整成立**。

---

## 2. SDK 升版正确性 — 结论：**部分成立**

### 2.1 成立部分

```
$ node -e "require('./node_modules/@earendil-works/pi-agent-core/package.json').version" → 1.7.0
   （pi-ai / pi-coding-agent 同为 1.7.0）
$ grep -oE "@earendil-works/[a-z-]+@[0-9]+\.[0-9]+\.[0-9]+" pnpm-lock.yaml | sort -u
@earendil-works/pi-agent-core@1.7.0      @earendil-works/pi-coding-agent@1.7.0
@earendil-works/pi-ai@1.7.0               @earendil-works/pi-codemode@1.7.0
@earendil-works/pi-mcp@1.7.0              @earendil-works/pi-schema@1.7.0
@earendil-works/pi-telemetry@1.7.0        @earendil-works/pi-tui@1.7.0
```
- `package.json` 三直依赖均为 **1.7.0**，与 lockfile importer 段（`specifier: 1.7.0`）一致 ✓
- lockfile 中 **@earendil-works 系列共 8 个包全部 1.7.0**，无 1.6.0 残留 ✓

### 2.2 `pnpm-workspace.yaml` 豁免表 — **成立**（必要且精确）

`agent-engine/pnpm-workspace.yaml` 列 8 条 `@earendil-works/*@1.7.0`，与 lockfile 实际版本**逐条对应**（3 直依赖 + 5 传递）。

**对照实验（去掉豁免表即失败）**：
```
$ /tmp/b3_noyaml: pnpm install --frozen-lockfile   # 仅 package.json + pnpm-lock.yaml
Error: ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION
  ╰─▶ 8 lockfile entries failed verification:
        @earendil-works/pi-agent-core@1.7.0 was published at 2026-11-27T16:53:50.350Z,
          within the minimumReleaseAge cutoff (2026-11-27T02:00:02.072Z)
        @earendil-works/pi-ai@1.7.0 ... pi-codemode ... pi-coding-agent ...
        pi-mcp ... pi-schema ... (共 8 个, 与豁免表一一对应)
```
→ 豁免表**是承重件**，且覆盖完整。`pnpm 12.18.0` 的发布年龄门默认生效（`pnpm config get minimum-release-age` → undefined = 用默认）。

### 2.3 `pnpm install --frozen-lockfile` 是否成功 — **部分不成立**

```
$ /tmp/b3_frozen: pnpm install --frozen-lockfile
✓ Lockfile passes supply-chain policies (verified 13m ago)
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6
REAL_EXIT_WITH_YAML=1        ← 退出码 1，不是 0
```
**对照实验（是否为 B3 引入）**：
```
$ /tmp/b3_old: git show HEAD:agent-engine/{package.json,pnpm-lock.yaml}  # B2 的 1.6.0 lockfile
OLD_1.6.0_LOCKFILE_INSTALL_EXIT=1
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: @google/genai@2.32.0, esbuild@0.28.2, protobufjs@7.6.6
```
→ 失败点是 **pnpm 12 的 build-script 审批策略**，B2 的旧 lockfile **同样 exit 1 且报同样两个包**，故属**既有环境债，非本批引入**；lockfile 本身「通过 supply-chain 策略校验」。但「`pnpm install --frozen-lockfile` 成功」按字面**不成立**（退出码 1），仓库内无 `.npmrc` / `onlyBuiltDependencies` 兜底，新克隆需人工 `pnpm approve-builds`。CI 未覆盖 agent-engine（`.github/workflows/ci.yml` 无 pnpm 步骤）故不会被拦。

### 2.4 「pi CLI（系统）仍为 1.5.2 未被改动」 — **不成立**

```
$ /opt/homebrew/bin/pi --version
1.7.0
$ ls -la /opt/homebrew/bin/pi
lrwxr-xr-x  70  11月 28 09:41  /opt/homebrew/bin/pi -> ../lib/node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js
$ npm ls -g --depth=0 | grep earendil
├── @earendil-works/pi-coding-agent@1.7.0
$ grep -m2 "argv\|title" ~/.npm/_logs/2026-11-28T01_41_21_787Z-debug-0.log
6 verbose title npm install @earendil-works/pi-coding-agent@latest
7 verbose argv "install" "--global" "--prefix" "/opt/homebrew" "@earendil-works/pi-coding-agent@latest"
```
→ **本批窗口内（11月 28 日 09:41）系统 pi CLI 被从 1.5.2 升到 1.7.0**。前置 09:39 的日志是 `npm view @earendil-works/pi-coding-agent versions --json`（查版本），随后即执行全局安装。

- **仓库内确实无 CLI 升级改动** ✓（`grep -rn "npm install -g|npm i -g|--global --prefix|pi-coding-agent@latest"` 在仓内代码/脚本/配置中零命中；命中项全部落在 `llm-wiki-2.0/feed/*.md` 的新闻正文与 `.venv/` 第三方目录）。
- 但 `DEV-0423` / `docs/CHANGELOG.md`（B3 段）/ `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（B3 升版补记）三处均写「**pi CLI（系统）仍锁 1.5.2 未动**」，与事实相反。
- 连带风险：ai_hub 的 pi provider 走系统 CLI（`backend/services/ai_hub/pi_transport.py:60` `cmd = ["pi", "-p", "--mode", "json"]`），而该锁版本表自身的升级纪律写明「**升级须重跑 ai_hub pi 冒烟**」——本批无任何 ai_hub pi 冒烟记录。CLI 形态未破（`pi --help` 实证 1.7.0 仍支持 `--print, -p` 与 `--mode <mode>: text (default), json, or rpc`），但「未动」的声明须改为「已于 2026-11-28 09:41 升至 1.7.0，ai_hub pi 通道冒烟待补」。

---

## 3. 引擎回归 — 结论：**成立**

```
$ cd agent-engine && pnpm build      → tsc，exit 0
$ pnpm typecheck                     → tsc --noEmit -p tsconfig.test.json，exit 0
$ pnpm test
 ✓ tests/config.test.ts     (4 tests)
 ✓ tests/persistence.test.ts (5 tests)
 ✓ tests/server.test.ts     (14 tests)
 Test Files  3 passed (3)
      Tests  23 passed (23)
```
→ **23 = B1 的 21 + 新增 2** ✓（新增 = `persistence.test.ts` 缓冲语义用例 + `server.test.ts` sessionFile 透传用例）。

### 3.1 变异测试（断言真能失败吗？）

在 `/tmp/b3_mut`（仓外副本 + 软链 node_modules）中删掉 `src/server.ts` 的透传逻辑：
```python
s2 = s.replace('    ...(record.sessionFile ? { sessionFile: record.sessionFile } : {}),\n', '')
```
```
$ cd /tmp/b3_mut && npx vitest run
 FAIL  tests/server.test.ts > 会话端点 > sessionFile 透传：runtime 未落盘时省略，已落盘时创建/列表/详情均带
AssertionError: expected undefined to be '/tmp/sessions/fake-1-analyst.jsonl'
 ❯ tests/server.test.ts:275:39
 Test Files  1 failed | 2 passed (3)
      Tests  1 failed | 22 passed (23)
```
→ 新增断言**非恒真**，删除实现即红 ✓。

### 3.2 三点保留（非阻断，其中两点已被本批自披露）

1. **`config.test.ts` 的版本断言结构上恒真**：
   ```ts
   const locked = createRequire(import.meta.url)("../package.json").dependencies["@earendil-works/pi-agent-core"];
   expect(config.sdkVersion).toBe(locked);
   ```
   而 `src/config.ts:39-41` 的 `sdkVersion()` 读的正是**同一个 package.json 同一字段** → 该断言在任何实现下都成立，**对版本漂移零保护**（「版本漂移即红」的硬约束已被放弃）。DEV-0423 潜在风险③ 已如实登记该取舍 → **披露成立**。
2. **`persistence.test.ts` 新用例是 SDK 行为特征化测试**，不测 hotspot 自有代码；其注释称「header + custom entry + message 完整落盘可回放」，但断言只有 `expect(entries).toHaveLength(1)` —— `readPersistedEvents` 只保留 `type:"message"` 条目，**header 与 custom 未被断言**。仓外补验 3 条 entry 确实齐全（§1.2），故这是**注释强于断言**，非功能缺陷。
3. 附带：`persistence.test.ts` 用 `SessionManager.create(sessionsDir, sessionsDir)`（cwd 与 sessionsDir 相同），与生产形态（cwd=项目目录、sessionsDir=data 目录）不同；生产形态已由 §1.2 复现覆盖。

---

## 4. `sessionFile` 语义正确性 — 结论：**部分成立**

### 4.1 成立部分

- **创建/列表/详情三处一致** ✓：`agent-engine/src/server.ts:59`（POST 201）、`:63`（GET list）、`:108`（GET detail）三处均走 `sessionView(record)`。
- **旧消费者不受影响** ✓：
  - `backend/agent_engine/client.py` 的 `_request()` 直接 `resp.json()` 原样返回 dict，不裁剪字段；
  - `backend/api/agent_engine_api.py` 的 `_call()` 原样返回，路由签名 `-> dict[str, Any]`，无 Pydantic 响应模型过滤；
  - `backend/tests/test_agent_engine.py::test_create_session_passthrough` 已加 `sessionFile` 透传断言并通过。

### 4.2 「flush 前省略该字段」 — **不成立**

真实 SDK runtime 在 create 瞬间**就会**返回路径：

```
agent-engine/src/runtime.ts:83
    return session.sessionFile ?? session.sessionManager.getSessionFile();

SDK dist/core/agent-session.js:1312-1315
    /** Current session file path, or undefined if sessions are disabled */
    get sessionFile() { return this.sessionManager.getSessionFile(); }

SDK dist/core/session-manager.js:725-728 (newSession, persist=true)
    this.sessionFile = join(this.getSessionDir(), `${fileTimestamp}_${this.sessionId}.jsonl`);
```
→ `SessionManager.create()` 即建 `persist=true` 实例，`newSession()` 在**任何条目写入前**就确定了 `sessionFile`；`getSessionFile()` 返回它，**与 flush 无关**。故 `POST /v1/sessions` 的 201 响应**一定含** `sessionFile`，且此时文件尚未创建。

**该结论被本批自身的 e2e 证据证伪**：DEV-0423「测试验证」段写「`POST /v1/sessions` 201 (`sessionFile` 字段已透传)」。

**受影响的 5 处表述**（均应改为「创建即返回预期路径（文件在首个 prompt 后才创建）」）：
- `agent-engine/src/server.ts:142` 注释「创建瞬间为缓冲态, **路径未生成则省略**」—— 路径其实**已生成**；
- `docs/CHANGELOG.md` B3 段「flush 前省略该字段」；
- `PROGRESS.md` B3 段「`sessionFile` 字段透传（创建/列表/详情三处，**flush 前省略**）」；
- DEV-0423「核心变更」段「契约新增字段 `sessionFile` (可选, **仅 flush 后出现** — 旧消费者不受影响)」；
- `reviews/B-P0b-B2.md` 实现侧补记「引擎 `sessionFile` 字段透传（flush 前省略）」。

**为什么单测是绿的**：`agent-engine/tests/server.test.ts` 的 `FakeRuntime` 被写成 `exposeSessionFile = false` 时 `getSessionFile()` 返回 `undefined`——这与真实 runtime 行为**不符**（真实 runtime 永远有路径）。该用例因此固化了一个**生产中不存在的行为**，属「测试通过但不代表生产语义」。

**影响评估**：纯语义/文档正确性问题。字段值本身正确（prompt 后文件即在 `<repo>/data/agent-sessions/`），旧消费者不受影响，不构成功能缺陷或安全缺陷。

---

## 5. Python 侧一致 — 结论：**成立**

- `backend/agent_engine/config.py` docstring（第 6–10 行）已改为：
  > 「pi SDK 1.6.0/1.7.0 实测 `SessionManager.create(cwd, sessionsDir)` **重定向有效**（B2 记录的风险① 为误诊, DEV-0423 复现翻案）；落盘为 SDK **缓冲语义** —— 首个 message 条目 (prompt 回合) flush 时文件才创建, 创建瞬间仅返回预期路径。回放路径以引擎响应 **`sessionFile` 字段为准**（B3 起透传）。」
  → 三要素（重定向有效 + 缓冲语义 + 以 sessionFile 为准）齐备 ✓
- `backend/tests/test_agent_engine.py::test_create_session_passthrough` 存在 `sessionFile` 断言并有效：
  ```python
  stub = _StubClient(result={"id":"s1","role":"sec","status":"idle",
                             "sessionFile":"/repo/data/agent-sessions/s1.jsonl"})
  ...
  assert r.json()["sessionFile"] == "/repo/data/agent-sessions/s1.jsonl"
  ```
- 定向复跑：
  ```
  $ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q
  29 passed, 1 warning in 2.59s      ← 第一次复跑（09:58 快照）
  $ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q
  31 passed, 1 warning in 2.72s      ← 第二次复跑（10:00:33 实现侧新增 2 用例后）
  ```
  → **31 passed**。题面期望的「29 passed」对应 10:00:33 之前的快照；实现侧在复核期间新增了 `test_sessions_dir_env_honored` / `test_supervisor_env_injects_sessions_dir_to_child`（HEAD 版本无这两个用例：`git show HEAD:backend/tests/test_agent_engine.py | grep -c "def test_"` = 29 → 当前 31），DEV-0423 已同步改为「31 passed」✓。
- `ruff check backend/agent_engine/ backend/tests/test_agent_engine.py` → **All checks passed!** ✓

---

## 6. 文档纠偏完整性 — 结论：**部分成立**

### 6.1 成立部分

| 检查点 | 结果 |
|---|---|
| DEV-0422「实现思路」翻案括注 | ✓ 该行改写为「sessionsDir 重定向有效性初判有误（B2 原记 best-effort/SDK 不采纳，经 DEV-0423 复现翻案：重定向实测有效，空目录系 SDK 缓冲语义…）」 |
| DEV-0422「测试验证」翻案括注 | ✓ 段末追加「**〔B3 翻案 2026-11-28, DEV-0423〕** 该判断有误：本 hello 仅 create 未 prompt…（1.6.0/1.7.0），B2 误因是 hello 未发 prompt」 |
| DEV-0422「潜在风险①」翻案括注 | ✓ 改为「①**sessionsDir 重定向 SDK 不采纳**〔已由 DEV-0423 翻案关闭：重定向实测有效（1.6.0/1.7.0）…〕」 |
| DEV-0423 条目完整性 | ✓ 问题描述 / 实现思路 / 核心变更 / 测试验证 / 潜在风险（5 条）/ 关联 六段齐备 |
| DEV_LOG_INDEX.md 已加 DEV-0423 行 | ✓（表格首行；`关联文件` 被脚本 `one_line()` 截断至 120 字符，与既有行同构） |
| `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` | ✓ 风险① 标〔**已关闭**, 见上方翻案段〕+ 独立「〔B3 翻案 2026-11-28, DEV-0423〕」段（含误因、1.6.0/1.7.0 双证、e2e 7 条 entry 描述） |
| `docs/CHANGELOG.md` B2 + B3 两段 | ✓ 均在 `[Unreleased]` 下，B2 段亦补齐 |
| `PROGRESS.md` B3 段 | ✓ 活跃段新增，含翻案结论 + 架构数字不变 + 复核指针 |
| `AGENTS.md` SDK 口径 | ✓ 「SDK @earendil-works/* **1.7.0**, B3 经 DEV-0423 升版」 |
| `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md` | ✓ 锁版本表 3 行升至 1.7.0 + 独立「〔B3 升版补记 2026-11-28, DEV-0423〕」段 |
| `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` | ✓ B1 行版本改 1.7.0 并注明「B1 交付时为 1.6.0，B3 经 DEV-0423 升版并回归验证」 |
| `reviews/B-P0b-B2.md` 实现侧补记 | ✓ 追加「实现侧补记」段，明确「不修改上方 reviewer 原始结论」，符合 DEV 号不复用/历史不静默改写纪律 |

### 6.2 不成立 / 需修正部分

1. **「pi CLI 仍锁 1.5.2 未动」× 3 处** → 事实相反（详见 §2.4）：
   - `DEV_LOG.md` DEV-0423「实现思路」末「(pi CLI 仍锁 1.5.2 未动, 与引擎 SDK 相互独立)」；
   - `docs/CHANGELOG.md` B3 段「pi CLI（系统）仍锁 1.5.2 未动」；
   - `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md` B3 补记「**pi CLI（系统）仍锁 1.5.2 未动**（ai_hub pi transport 未回归…）」；
   同文件锁版本表首行「**pi CLI（系统）1.5.2**（`/opt/homebrew/bin/pi`）」亦已过期。
2. **「flush 前省略该字段」× 4 处** → 见 §4.2。
3. **权威 PRD 交付状态未同步**：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 实施状态行仍写
   > 「…**P0-b B2 引擎基座已交付**（DEV-0422…）；**后续 B3+ 待启动**；…」
   本批交付的正是 B3，而 PRD 只改了第 48 行的 SDK 版本。AGENTS.md 明定「所有设计/计划/PRD 变更必须同步更新本文档」与「先更新 PRD 再更新其他文档」，故实施状态行须补 B3（DEV-0423）交付事实。
4. **DEV_LOG / DEV_LOG_INDEX 条数口径三处互斥（轻微）**：
   - `DEV_LOG.md` 头部「本文件只保留最近 **49** 条 DEV 记录」
   - `DEV_LOG_INDEX.md` 头部「`DEV_LOG.md` 保留最近 **50** 条全文」+「共 **289** 条」
   - 实测：主文件 **52** 条；`docs/devlog/archive-DEV-0420_DEV-0188.md` **244** 条 → 合计 **296** ≠ 289；索引表格行数 289 与其自述一致但与实际条数差 7。
   （偏差部分源于 AGENTS.md 已登记的历史编号重复缺陷，但「289/50/49」三处口径仍应统一。）
5. **DEV-0423 风险⑤ 的字节数**：记「主文件现 52 条 / **139,768 B**」，实测 `wc -c DEV_LOG.md` = **140,934 B**（差 1,166 B，系测量时点早于该条目最后一次改写）。条数 52 属实。

---

## 7. 架构数字不变 — 结论：**成立**

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
EXIT=0

$ git diff HEAD --stat -- backend/api/ backend/extensions/ backend/main.py backend/config/
（空输出 —— 注册面零改动）
```
→ 与题面期望的 `{"jobs":48,"collectors":19,"routers":87,"services":138,"core_routers":66}` **完全一致** ✓。
本批 Python 侧改动仅 `backend/agent_engine/config.py`（docstring）与 `backend/tests/test_agent_engine.py`（测试），不触及 router/service 注册面 ✓。

---

## 8. 无数据污染 — 结论：**成立**

```
$ git status --porcelain
 M AGENTS.md            M DEV_LOG.md        M DEV_LOG_INDEX.md   M PROGRESS.md
 M agent-engine/package.json  M agent-engine/pnpm-lock.yaml
 M agent-engine/src/runtime.ts M agent-engine/src/server.ts
 M agent-engine/tests/{config,persistence,server}.test.ts
 M backend/agent_engine/config.py  M backend/tests/test_agent_engine.py
 M docs/CHANGELOG.md  M docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
 M docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md
 M docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md  M docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md
 M reviews/B-P0b-B2.md
?? agent-engine/pnpm-workspace.yaml
（20 项，无 data/agent-sessions/、无 agent-engine/dist/）

$ git check-ignore -v data/agent-sessions/x.jsonl agent-engine/dist/main.js
.gitignore:35:data/agent-sessions/   data/agent-sessions/x.jsonl
.gitignore:102:agent-engine/dist/   agent-engine/dist/main.js
```
→ 磁盘上确有 e2e 产物 `data/agent-sessions/2026-11-28T01-49-35-087Z_*.jsonl`（129 KB）与 `agent-engine/dist/`，但**均被 .gitignore 排除**，未进入改动面 ✓。

---

## 9. 全量 pytest — 结论：**成立**

**第一轮**（09:57 启动，收集时点早于 10:00:33 的测试新增）：
```
$ .venv/bin/python3 -m pytest backend/tests/ -q
4669 passed, 5 skipped, 1 warning in 705.30s (0:11:45)
EXIT=0
```
→ **0 failed**，与基线（4669 passed / 5 skipped）一致。但 pytest 在启动时完成用例收集，10:00:33 新增的 2 个 `test_agent_engine.py` 用例**未被本轮收集**（B2 基线亦为 4669 → 本轮计数不含新用例）。

**第二轮**（对最终快照 `95a45de9a871a907` 重跑）：
```
$ .venv/bin/python3 -m pytest backend/tests/ -q
4671 passed, 5 skipped, 1 warning in 558.80s (0:09:18)
EXIT=0
```
→ **4671 passed / 5 skipped / 0 failed**（4669 基线 + 本批新增 2 个 Python 用例，自洽）。

**定向补跑**（含新用例）：`backend/tests/test_agent_engine.py` = **31 passed / 0 failed** ✓（§5）。

---

## 10. 遗留债登记 — 结论：**成立**

- DEV-0423 潜在风险⑤ 如实登记了既有拆分债：主文件 52 条 / >120KB，越过 AGENTS.md「超 50 条或超 120KB 须重拆」阈值；并给出 `split_devlog.py --project . --dry-run` 的实测结论。
- **我独立复算该脚本行为描述 = 成立**：
  ```
  $ python3 ~/.ai-usage/scripts/split_devlog.py --project . --dry-run --verbose
  · hotspot   [dry] 将切分 52 条 → 保留 49 条，归档 3 条
      archive: /Users/duke/Documents/hotspot/docs/devlog/archive-DEV-0423_DEV-0421.md
      devlog_before: 140934   devlog_after: 123436
  ```
  源码复核（`~/.ai-usage/scripts/split_devlog.py`）：`parse_entries` 产出的 `entries` 在主文件内为**新→旧**序；`plan_split`（L89-102）从尾（最旧）向头（最新）累积字节，`cut` 落在**最旧可容纳下标**；随后 `keep_entries = entries[cut:]`（L172）落在**旧侧**、`archive_entries = entries[:cut]`（L173）落在**新侧** → 脚本确实会**归档最新 3 条（DEV-0423~DEV-0421）、把最旧 49 条留在主文件**，与「DEV_LOG.md 只保留最近条目全文」相反。DEV-0423 的描述（「`plan_split` 从条目尾部(旧)累积字节, `keep_entries=entries[cut:]` 落的却是旧侧」）**准确**。
  （`--dry-run` 在脚本 L222-233 提前 return，实测 `git status` 确认 `DEV_LOG.md` / `DEV_LOG_INDEX.md` 未被脚本改动。）
- 债务**已登记未清**，且明确「本批不改动、亦不执行此破坏性拆分, 待 owner 决定修脚本还是手工归置」→ 属**显式登记**，非静默忽略 ✓。

---

## 11. 最终快照复核记录（收尾复算）

```
$ cd /Users/duke/Documents/hotspot && git diff | shasum -a 256 | cut -c1-16
95a45de9a871a907                       （与 §0 声明的复核快照一致）
$ cd agent-engine && pnpm build / pnpm typecheck / pnpm test
  → build exit 0 / typecheck exit 0 / Test Files 3 passed, Tests 23 passed (23)
$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q
  → 31 passed
$ python3 scripts/generate_meta.py --check   → OK (48/19/87/138/66) exit 0
$ python3 scripts/harness_analyze.py --check  → exit 0（errors 0 / warnings 5，warnings 为既有项）
$ .venv/bin/python3 -m ruff check backend/agent_engine/ backend/tests/test_agent_engine.py
  → All checks passed!
$ .venv/bin/python3 -m pytest backend/tests/ -q   （最终快照第二轮）
  → 4671 passed, 5 skipped in 558.80s, EXIT=0
```

---

## 12. 最终判断：**仍需修复（3 项，均为口径/事实类，不阻断代码正确性）**

### 必须修（提交前）

| # | 项 | 位置 | 修法 |
|---|---|---|---|
| F1 | **「pi CLI 仍锁 1.5.2 未动」与事实不符**（系统 CLI 已于 2026-11-28 09:41 升至 1.7.0，npm 日志实证） | `DEV_LOG.md` DEV-0423 实现思路 · `docs/CHANGELOG.md` B3 段 · `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（锁版本表首行 + B3 补记） | 改为「pi CLI 已于 2026-11-28 由 1.5.2 升至 1.7.0（宿主环境变更，非仓库改动）；**ai_hub pi 通道冒烟待补**（该表自身纪律：升级须重跑 ai_hub pi 冒烟）」；建议补跑一次 `pi -p --mode json` 冒烟或显式登记为待办 |
| F2 | **「flush 前省略该字段」与真实 runtime 行为不符**（create 201 一定带 `sessionFile`；本批 e2e 证据亦自证） | `agent-engine/src/server.ts:142` 注释 · `docs/CHANGELOG.md` B3 段 · `PROGRESS.md` B3 段 · DEV-0423 核心变更 · `reviews/B-P0b-B2.md` 实现侧补记 | 统一改为「创建即返回预期路径；**文件**在首个 prompt 的 message flush 后才创建」；并考虑把 `FakeRuntime` 默认改为「返回路径但文件不存在」以对齐生产语义（否则该用例固化生产不存在的行为） |
| F3 | **权威 PRD 实施状态未同步 B3 交付** | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49`（「后续 B3+ 待启动」） | 在实施状态行补「**P0-b B3 已交付**（DEV-0423，2026-11-28；sessionsDir 重定向翻案关闭 + SDK 1.6.0→1.7.0 + sessionFile 透传；架构数字不变）」 |

### 建议修（不阻断）

| # | 项 | 位置 |
|---|---|---|
| S1 | DEV_LOG / DEV_LOG_INDEX 条数口径三处互斥（49 / 50 / 实际 52；索引总条数 289 vs 实际 296） | `DEV_LOG.md` 头部 · `DEV_LOG_INDEX.md` 头部 |
| S2 | DEV-0423 风险⑤ 字节数 139,768 → 实测 140,934 | `DEV_LOG.md` DEV-0423 |
| S3 | `pnpm install --frozen-lockfile` 在 pnpm 12 下 exit 1（ERR_PNPM_IGNORED_BUILDS，**既有债**，B2 同款）；新克隆需人工 `pnpm approve-builds`；CI 未覆盖 agent-engine | `agent-engine/`（可加 `onlyBuiltDependencies` 或 CI 步骤） |
| S4 | `persistence.test.ts` 注释称「header + custom + message 完整落盘」但只断言 message 计数；`config.test.ts` 版本断言结构上恒真（零漂移保护，已由风险③披露） | `agent-engine/tests/persistence.test.ts:20-24` · `agent-engine/tests/config.test.ts:15-21` |

### 依据小结

- **翻案本体成立且证据链完整**：SDK 源码（`session-manager.js:1341-1343 / 725-728 / 805-828`）+ 仓外 1.7.0 与 1.6.0 双版本独立复现 + 仓内 e2e JSONL 实物（7 条 entry、落 `data/agent-sessions/`、非 `~/.pi`）三方互证。B2 风险①确为**误诊**，闭合合理。
- **升版与测试面成立**：三包 1.7.0 齐一、lockfile 8 包全 1.7.0、豁免表承重且精确（去掉即 ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION）；引擎 build/typecheck/23 tests 全绿，新增断言经变异测试可红。
- **无架构面改动、无数据污染、Python 定向 31 passed、全量 pytest 4671 passed / 5 skipped / 0 failed**。
- **未达「可安全提交」的唯一原因是 3 处事实性口径错误**（F1/F2/F3）——它们不改变代码行为，但会让下一个读者按错误前提做决策（尤其 F1：把一次宿主级 CLI 升级记成「未动」，同时漏掉 ai_hub pi 通道的冒烟义务）。修掉 F1–F3 后，本批可安全提交。

---

## 修复复验（2026-11-28）

> **复核范围**：仅复算上轮 §12 的 F1/F2/F3/S1/S2/S3/S4 + 复跑门禁；不重做完整 13 项复核。
> **复验快照**：`HEAD = ba57363`（B2），B3 改动仍在未提交工作区；`git diff | shasum -a 256` = `c2e3c43e992e51c7…`（复验全程指纹稳定，未再被改动）。
> **约束遵守**：全程只读；唯一写入 = 本文件追加段；仓外脚本/产物一律落 `/tmp`；未读其他 reviews/*.md 的结论。

### 结论速览

| 项 | 结论 | 一句话依据 |
|---|------|-----------|
| **F1** pi CLI 口径 | **部分成立** | 3/4 处已改 + 冒烟独立复跑 PASS，但 `docs/CHANGELOG.md:8` 旧句「pi CLI（系统）仍锁 1.5.2 未动」**残留**（同段 L10 已加新句 → 同段自相矛盾） |
| **F2** sessionFile 语义 | **部分成立** | 代码注释 + 测试 + 3/4 文档已改；但 `agent-engine/src/runtime.ts:44` 仍写「sessionFile 以 flush 后的回读为准」+ `DEV_LOG.md:16` 仍写「flush 前该字段省略」 |
| **F3** PRD 实施状态 | **成立** | `PRD:49` 已补 B3 交付行 + 「后续 B4+ 待启动」 |
| **S1** 条数口径 | **部分成立** | 三处数字已互洽（52 / 52 / 296+289），但归因错误（差额 7 的真因是 7 个**复合 header** 非重复编号）+ DEV_LOG.md 头部并存「50 条」残片 |
| **S2** 字节数 | **成立** | 声明 141,708 B vs 实测 141,810 B，差 +102 B（正常续写增长，已由「随条目续写增长」括注覆盖） |
| **S3** pnpm frozen-lockfile | **成立** | 干净克隆 exit 0 + 仓内 exit 0 + 零 Ignored build scripts；`allowBuilds` 实为承重键（`onlyBuiltDependencies` 在 pnpm 12 无效） |
| **S4** 断言弱于注释 | **成立** | persistence 补三类断言 + config 改为「声明=实装+三包一致」，两处变异测试均可红；引擎 24 passed |

**最终整体结论：仍需修复（4 项残留，均为口径/归因类，不涉及代码行为缺陷）** — 见 §14。

---

### F1 — 「pi CLI 仍锁 1.5.2 未动」与事实不符 → **部分成立**

**成立部分（3/4 处已改）**：

```
$ grep -n "pi CLI" docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md
12:| **pi CLI（系统）** | **1.7.0**（`/opt/homebrew/bin/pi`；**2026-11-28 09:41 由 1.5.2 升至此版本** —
   宿主环境 `npm install -g` 变更，仓库内零改动） | … | §2 实测证据为 1.5.2 期；升级后已补 ai_hub pi
   通道冒烟（PASS, 7.98s）；进一步升级须重跑 ai_hub pi 冒烟；agent_bridge `--mode rpc` 通道仍在 |

20:- **〔B3 升版补记 2026-11-28, DEV-0423〕** … **系统 pi CLI 亦于同日 09:41 由 1.5.2 升至 1.7.0**
   （宿主环境 `npm install -g` 变更, 仓库零改动）—— 按本表「升级须重跑 ai_hub pi 冒烟」纪律, 已补跑:
   `backend.services.ai_hub.pi_transport.run_pi_print("只回复两个字：收到")` → **PASS**（7.98s, 输出「收到」）。
```
✓ 锁版本表首行 + B3 补记段 —— 两处均已改为「1.7.0 + 宿主环境变更 + 已补冒烟」。

```
DEV_LOG.md:16（实现思路 ⑤ 末）
  … 锁版本登记表升版补记 (系统 pi CLI 同日 09:41 由 1.5.2 升至 1.7.0 — **宿主环境变更, 非仓库改动**,
  ai_hub pi 通道冒烟已补跑通过, 见风险⑥)。
DEV_LOG.md:19（新增风险⑥）
  ⑥**宿主级 pi CLI 升版（非仓库改动）** — 系统 `pi` CLI 于 2026-11-28 09:41 由 1.5.2 升至 **1.7.0**
  （`npm install -g @earendil-works/pi-coding-agent@latest`, npm 日志实证; 仓库内零改动, 但影响
  ai_hub 的 pi provider —— `backend/services/ai_hub/pi_transport.py` 走 `pi -p --mode json`）。
  按锁版本表自身纪律「升级须重跑 ai_hub pi 冒烟」, 本批已补冒烟: `run_pi_print("只回复两个字：收到")`
  → **PASS**（7.98s, 输出「收到」）。
```
✓ DEV_LOG 两处（实现思路末 + 新增风险⑥）—— 已改，且风险⑥ 完整登记了 npm 日志证据 + ai_hub 影响面 + 冒烟结果。

**我独立复跑 ai_hub pi 通道冒烟（验证「PASS」结论非自述）**：

```
$ .venv/bin/python3 -c "
from backend.services.ai_hub.pi_transport import run_pi_print
out=run_pi_print('只回复两个字：收到', '')
print(repr(out)); print('RESULT=', 'PASS' if out and '收到' in out else 'FAIL')"
AI_HUB_PI_SMOKE_OUTPUT= '\n\n收到'
RESULT= PASS
```
→ 冒烟结论**成立**（本机实测 3.47s，输出「收到」；实现侧记的 7.98s 为其自身计时，二者均为 PASS）。
（注：`run_pi_print(prompt, model, timeout_seconds=60)` 两参必填，处置摘要里写的单参调用 `run_pi_print("只回复两个字：收到")` 会 `TypeError`；实测须传 `model=""`。文档里记的是函数名+目的，不影响结论。）

**事实复核（宿主环境变更成立）**：
```
$ /opt/homebrew/bin/pi --version → 1.7.0
$ ls -l /opt/homebrew/bin/pi → 11月 28 09:41  → ../lib/node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js
$ stat -f "%Sm %N" /opt/homebrew/lib/node_modules/@earendil-works/pi-coding-agent/package.json
   2026-11-28 09:41:23
```
✓ 升级时刻（09:41）与文档所述一致。

**不成立部分（1/4 处残留）**：

```
$ sed -n '8p' docs/CHANGELOG.md
- **SDK 升版**: `@earendil-works/pi-{agent-core,ai,coding-agent}` **1.6.0 → 1.7.0**（owner 裁决 B3
  一并本批）+ `pnpm-lock.yaml` 重生；pi CLI（系统）仍锁 1.5.2 未动      ← ← ← 旧口径残留

$ sed -n '10p' docs/CHANGELOG.md
- **宿主环境变更（非仓库改动）**: 系统 `pi` CLI 于 2026-11-28 09:41 由 1.5.2 升至 **1.7.0**；按锁版本表
  纪律已补跑 ai_hub pi 通道冒烟（`run_pi_print` → PASS，7.98s，输出「收到」）    ← ← ← 新口径已加
```
→ 处置摘要在 CHANGELOG 的动作是「**新增**一条「宿主环境变更」bullet」，**未删除**同一 B3 段 L8 里的旧句
「pi CLI（系统）仍锁 1.5.2 未动」。两行相距 2 行、同一段落内，**自相矛盾**。
`git diff -- docs/CHANGELOG.md` 显示该行是 `+` 新增行（本批整体新增的 B3 段），即矛盾句与新句同为本批产物。

**复算点命中**（任务给的 `grep -rn "仍锁 1.5.2\|未动" …` 确证）：
```
$ grep -rn "仍锁 1.5.2" DEV_LOG.md docs/CHANGELOG.md docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md
docs/CHANGELOG.md:8: … ；pi CLI（系统）仍锁 1.5.2 未动
```
（其余「未动」命中均为无关条目：`DEV_LOG.md:180/233/277/284/288/291/330` 的「未动代码」、`docs/CHANGELOG.md:135/155/330` 的历史批次描述。）

---

### F2 — 「flush 前省略该字段」与真实 runtime 行为不符 → **部分成立**

**成立部分**：

```
$ sed -n '141,143p' agent-engine/src/server.ts
    // SDK 语义: SessionManager.create 即在 newSession 时确定 JSONL 路径, 故创建即返回预期路径;
    // 但文件本身在首个 message 条目 (prompt 回合) flush 后才创建 — 路径存在 ≠ 文件已落盘
```
✓ 代码注释已改为「路径存在 ≠ 文件已落盘」的准确表述。

```
$ git diff -- agent-engine/tests/server.test.ts
-  async createSession(input: { role: string }): Promise<{ id: string }> {
+  async createSession(input: { role: string }): Promise<{ id: string; sessionFile?: string }> {
     this.counter += 1;
-    return { id: `fake-${this.counter}-${input.role}` };
+    const id = `fake-${this.counter}-${input.role}`;
+    // 对齐生产语义: SessionManager.create 即确定 JSONL 路径, 创建即返回 (文件尚未落盘)
+    return { id, sessionFile: this.fileOf(id) };
...
-  getSessionFile(): string | undefined { return undefined; }
+  getSessionFile(sessionId?: string): string | undefined {
+    return sessionId ? this.fileOf(sessionId) : undefined;
+  }

+  it("sessionFile 透传：创建即返回预期路径（文件在首个 prompt 后才创建），列表/详情一致", async () => {
+    expect(created.status).toBe(201);
+    expect(created.body.sessionFile).toBe(`/tmp/sessions/${created.body.id}.jsonl`);
+    expect(list.body.sessions[0].sessionFile).toBe(created.body.sessionFile);
+    expect(detail.body.sessionFile).toBe(created.body.sessionFile);
```
✓ `exposeSessionFile` 开关已删除，FakeRuntime 恒返回路径，用例名与断言已对齐生产语义。

**文档 4 处**：
```
$ grep -o "sessionFile[^）]*" PROGRESS.md | head -1
sessionFile` 字段透传（创建/列表/详情三处；**创建即返回预期路径**，文件本身在首个 prompt 的 message flush 后才创建
$ grep -o "sessionFile[^。]*" reviews/B-P0b-B2.md | head -1
sessionFile` 字段透传（创建即返回预期路径 — SDK 在 `newSession` 时即定路径；文件本身在首个 prompt 的 message flush 后才创建）
$ sed -n '17p' DEV_LOG.md | grep -o "契约新增字段 .*旧消费者不受影响)"
契约新增字段 `sessionFile` (**创建即返回预期路径** — SDK `SessionManager.create` 在 `newSession` 时即定路径; 但**文件**在首个 message 条目 flush 后才创建; 旧消费者不受影响)
docs/CHANGELOG.md:9  →  **创建即返回预期路径** — SDK 在 `newSession` 时即定路径，文件本身在首个 prompt 的 message flush 后才创建
```
✓ PROGRESS.md / reviews/B-P0b-B2.md / DEV-0423「核心变更」/ CHANGELOG —— 4 处均已改。

**不成立部分（2 处残留）**：

```
$ sed -n '44p' agent-engine/src/runtime.ts
    // 创建瞬间 getSessionFile() 返回预期路径但文件不存在, 故 sessionFile 以 flush 后的回读为准。
```
→ 「sessionFile **以 flush 后的回读为准**」正是被推翻的旧语义（路径在 create 时即确定，不以 flush 后回读为准）。`runtime.ts` 本批已被改动（另两行注释已更新），但这一行未同步。**代码注释仍会误导下一个读者**。

```
$ sed -n '16p' DEV_LOG.md | grep -o "flush 前该字段省略[^)]*)"
flush 前该字段省略, 避免暴露未落盘的预期路径
```
→ DEV-0423「实现思路 ③」仍写「flush 前该字段省略」，与同条目「核心变更」段（已改为「创建即返回预期路径」）**同条目内自相矛盾**。

**复算点命中**（任务给的 grep 因 zsh glob 报错，改用 Grep 工具）：
```
$ grep -rn "flush 前省略|仅 flush 后出现|路径未生成则省略|flush 前该字段省略" . --include=*.md --include=*.ts
DEV_LOG.md:16:                          … flush 前该字段省略, 避免暴露未落盘的预期路径 …
reviews/B-P0b-B3.md:19/271/291-295/353: （本复核件自身引用，非缺陷）
```
→ 排除本复核件后命中 1 处（DEV_LOG.md:16）+ runtime.ts:44（措辞为「以 flush 后的回读为准」，不在该 grep 词表内，但语义同类）。

**变异测试（断言真能失败）**：
```
$ /tmp/b3_close_mut: 删掉 src/server.ts 的 sessionView 透传
FAIL  tests/server.test.ts > 会话端点 > sessionFile 透传：创建即返回预期路径（文件在首个 prompt 后才创建），列表/详情一致
AssertionError: expected undefined to be '/tmp/sessions/fake-1-analyst.jsonl'
 ❯ tests/server.test.ts:260:38
 Test Files  1 failed | 2 passed (3)
      Tests  1 failed | 23 passed (24)
```
✓ 断言非恒真，删实现即红。

---

### F3 — 权威 PRD 实施状态未同步 B3 → **成立**

```
$ sed -n '49p' docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
- **实施状态（2026-11-28）**: … **P0-b B2 引擎基座已交付**（DEV-0422…）；**P0-b B3 引擎基座收口已交付**
  （DEV-0423，2026-11-28；sessionsDir 重定向「未生效」翻案关闭 = SDK 缓冲语义；pi SDK 1.6.0→1.7.0 +
  `sessionFile` 透传；架构数字不变）；后续 B4+ 待启动；实施计划 = …
```
✓ B3 交付行已补 + 「后续 B4+ 待启动」已替换原「后续 B3+ 待启动」。

---

### S1 — 条数口径三处互斥 → **部分成立**

**成立部分（三处数字已互洽）**：
```
$ grep -n "只保留最近" DEV_LOG.md | head -2
3:> **本文件只保留最近 50 条 DEV 记录。**                       ← 残片（见下）
6:> **本文件只保留最近 52 条 DEV 记录（上限 50 条 / 120KB —— 当前已越线，拆分债见 DEV-0423 风险⑤）。
$ sed -n '3p;5p' DEV_LOG_INDEX.md
> 共 296 条（主文件 52 + 归档 244；索引表 289 行 —— 差额 7 为历史编号重复的独立条目，见 AGENTS.md
  「DEV 号唯一性」历史缺陷）；最后更新 2026-11-28 10:35。
> `DEV_LOG.md` 保留最近 52 条全文（上限 50 条，已越线），其余见 `docs/devlog/`。
```
✓ 主文件 52 / 索引头 52 / 296 总额 —— 与实测一致（`grep -c "^## \[DEV-" DEV_LOG.md` = 52；`grep -c "^| \[DEV-" DEV_LOG_INDEX.md` = 289）。

**不成立部分（2 处）**：

1. **归因错误**：索引头称「差额 7 为**历史编号重复**的独立条目」。我按 `split_devlog.py` 同款 `ENTRY_RE` 复算：
```
$ python3 (ENTRY_RE 与 split_devlog.py 完全一致)
归档 naive grep 计数 : 244
归档 脚本 ENTRY_RE 计数: 237
差额 (= 脚本跳过的复合 header 数): 7
   跳过: ## [DEV-0257..0262] v0.8.6 P0-7~P0-12 止血批次 …
   跳过: ## [DEV-0142~0145] v1.0 T08+T09+T10+T07 监督批次 …
   跳过: ## [DEV-0176b] / [DEV-0176c] / [DEV-0176d] / [DEV-0176e] / [DEV-0176f] …

$ 唯一编号 vs 总条目
解析到的总条目: 289   唯一编号: 268   编号重复条目: 21
```
→ 差额 7 的真因 = **7 个复合/范围/带字母后缀的 header 不被脚本 `ENTRY_RE` 解析**（如 `DEV-0257..0262`、`DEV-0176b`），**与「编号重复」无关**。
反向证据：**编号重复（21 条）恰恰不产生行数差** —— 重复编号在索引表里各占一行（实测 `grep -c "^| \[DEV-0179\]"` = 2、`DEV-0180` = 3），故 289 索引行 == 289 解析条目数（主 52 + 归档 237）。
→ 归因写成「历史编号重复」会让读者去找错的方向（真实重复是 21 条，差额来源是 7 条复合 header）。

2. **DEV_LOG.md 头部残片未清**：第 3 行「本文件只保留最近 **50** 条 DEV 记录」与第 6 行「**52** 条」并存。
```
$ git show HEAD:DEV_LOG.md | grep -n "只保留最近"
3:> **本文件只保留最近 50 条 DEV 记录。**
6:> **本文件只保留最近 49 条 DEV 记录（上限 50 条 / 120KB）。
```
→ 该双 header 在 HEAD（=B2）**已存在**（50 与 49 并存），非本批引入；但本批修 S1 时只改了第 6 行、第 3 行残片未动 → 现在变成「50 与 52 并存」，**三处互斥的问题从 49/50 变成了 50/52**，未真正收敛。第 3 行的残片链接还指向 `archive-DEV-0420_DEV-0187.md`（与实际存在的 `..._0188.md` 不符）且被截断。

---

### S2 — DEV-0423 风险⑤ 字节数 → **成立**

```
$ grep -o "实测 [0-9,]* B" DEV_LOG.md
实测 141,708 B
$ wc -c DEV_LOG.md
141810
```
→ 声明 141,708 B vs 实测 141,810 B，差 **+102 B**（0.07%）；条目自身已括注「随条目续写增长」→ 口径成立，差异在容许范围（复验期间 DEV_LOG.md 自身有微调）。

---

### S3 — `pnpm install --frozen-lockfile` exit 1 → **成立**

**干净克隆模拟（仓外，仓内零新文件）**：
```
$ /tmp/b3_close_clone: 仅拷 package.json + pnpm-lock.yaml + pnpm-workspace.yaml
$ pnpm install --frozen-lockfile
✓ Lockfile passes supply-chain policies (verified 43m ago)
Packages: +164
.../node_modules/protobufjs postinstall$ node scripts/postinstall
.../node_modules/protobufjs postinstall: Done
+ @earendil-works/pi-agent-core 1.7.0
+ @earendil-works/pi-ai 1.7.0
+ @earendil-works/pi-coding-agent 1.7.0
Done in 845ms using pnpm v12.18.0
CLEAN_CLONE_EXIT=0
$ grep -c "Ignored build scripts" out.log → 0
```
✓ **exit 0**，零 Ignored build scripts，postinstall 正常执行。

**仓内原位复算**：
```
$ cd agent-engine && pnpm install --frozen-lockfile
✓ Lockfile passes supply-chain policies (verified 43m ago)
Lockfile is up to date, resolution step is skipped
Done in 22ms using pnpm v12.18.0
REPO_INPLACE_EXIT=0
```
✓ exit 0。

**承重键独立验证（处置摘要与文件实现不一致，以文件为准）**：
处置摘要称用 `onlyBuiltDependencies`，但 `agent-engine/pnpm-workspace.yaml` 实际用的是 `allowBuilds:` 映射。对照实验：
```
$ /tmp/b3_noallow: 去掉 allowBuilds 块
WITHOUT_ALLOWBUILDS_EXIT=1
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6

$ /tmp/b3_onlybuilt: 把 allowBuilds 换成 onlyBuiltDependencies 列表
ONLYBUILTDEP_EXIT=1
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6
```
→ **pnpm 12.18.0 下只有 `allowBuilds` 生效，`onlyBuiltDependencies` 无效**。文件实现正确（用 `allowBuilds`），处置摘要的键名描述与文件不符，但**结果成立**。
另：处置摘要称「pnpm 12 不再读取 package.json 的 `pnpm` 字段，该字段已从 agent-engine/package.json 移除」——实测 `git show HEAD:agent-engine/package.json` 显示**该字段从未存在**，故「已移除」是误记（无实质影响，package.json 当前无 `pnpm` 字段）。

---

### S4 — 断言弱于注释 / 版本断言零漂移保护 → **成立**

**persistence 用例补断言**（三类 entry 全覆盖）：
```
$ git diff -- agent-engine/tests/persistence.test.ts
+    // 断言 header / custom / message 三类条目都在 (注释不虚于断言)
+    const raw = readFileSync(sessionFile, "utf8");
+    const types = raw.split("\n").filter((line) => line.trim())
+      .map((line) => (JSON.parse(line) as { type: string }).type);
+    expect(types).toContain("session");
+    expect(types).toContain("custom");
+    expect(types).toContain("message");
```
✓ 注释不再强于断言。

**config 版本断言改为「声明 = 实装 + 三包一致」**：
```
+  it("sdkVersion 跟随已安装的 SDK, 三个 @earendil 包版本一致", () => {
+    const installedVersion = (pkg: string): string => {
+      const manifest = new URL(`../node_modules/${pkg}/package.json`, import.meta.url);
+      const data = JSON.parse(readFileSync(manifest, "utf8")) as { name?: string; version?: string };
+      expect(data.name).toBe(pkg);
+      return data.version as string;
+    };
+    const declared = (createRequire(import.meta.url)("../package.json") as { dependencies: Record<string, string> })
+      .dependencies["@earendil-works/pi-agent-core"];
+    expect(config.sdkVersion).toBe(declared);
+    expect(installedVersion("@earendil-works/pi-agent-core")).toBe(declared);
+    expect(installedVersion("@earendil-works/pi-ai")).toBe(declared);
+    expect(installedVersion("@earendil-works/pi-coding-agent")).toBe(declared);
```
✓ 声明≠实装即红、跨包漂移即红；并用 `data.name` 断言排除「读到了别的包」这一误判路径。

**变异测试**：
```
$ /tmp/b3_close_mut2: 把 package.json 声明版本改成 1.6.0
FAIL  tests/config.test.ts > 配置加载 > sdkVersion 跟随已安装的 SDK, 三个 @earendil 包版本一致
AssertionError: expected '1.7.0' to be '1.6.0'
 ❯ tests/config.test.ts:35
 Test Files  1 failed | 2 passed (3)
      Tests  1 failed | 23 passed (24)
```
✓ 新断言可红。

**引擎测试数**：
```
$ cd agent-engine && pnpm test
 ✓ tests/config.test.ts     (5 tests)
 ✓ tests/persistence.test.ts (5 tests)
 ✓ tests/server.test.ts     (14 tests)
 Test Files  3 passed (3)
      Tests  24 passed (24)
```
✓ **24 passed**（B1 的 21 + B3 的 3）。

---

### 门禁复算

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
META_EXIT=0

$ python3 scripts/harness_analyze.py --check → HARNESS_EXIT=0（errors 0 / warnings 5，既有）

$ .venv/bin/python3 -m ruff check backend/ scripts/ → All checks passed!（RUFF_EXIT=0）

$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q → 31 passed（7.96s）

$ cd agent-engine && pnpm build → exit 0
$ pnpm typecheck → exit 0
$ pnpm test → 24 passed (24)

$ .venv/bin/python3 -m pytest backend/tests/ -q → 4671 passed, 5 skipped, 1 warning in 792.37s (0:13:12)  EXIT=0
```
→ **全量 4671 passed / 5 skipped / 0 failed**（= 4669 基线 + 本批 2 个 Python 新增用例，自洽）。
→ 复验快照 `c2e3c43e992e51c7` 全程稳定；`git status` 仅 21 项（含复核件本身 + `agent-engine/pnpm-workspace.yaml`），无数据污染。

---

### 14. 最终整体结论：**仍需修复（4 项残留）**

本轮 F3/S2/S3/S4 四项**完全闭合**；F1/F2 从「事实错误」推进到「局部残留」；S1 从「三处互斥」推进到「数字互洽但归因错误 + 一处残片」。所有残留均为**口径/归因类文字问题，不改变任何代码行为、不影响任何门禁数字**。

| # | 残留项 | 位置 | 修法 |
|---|--------|------|------|
| R1 | 「pi CLI（系统）仍锁 1.5.2 未动」旧句与同段新句矛盾 | `docs/CHANGELOG.md:8`（同段 L10 已有正确句） | 删除 L8 句末「；pi CLI（系统）仍锁 1.5.2 未动」，或改为「pi CLI（系统）同日 09:41 升至 1.7.0，见下条」 |
| R2 | 「sessionFile 以 flush 后的回读为准」旧语义 | `agent-engine/src/runtime.ts:44` | 改为「创建瞬间即返回预期路径（文件尚未落盘），flush 后路径不变」 |
| R3 | 「flush 前该字段省略」旧语义（与同条目「核心变更」段矛盾） | `DEV_LOG.md:16`（实现思路 ③） | 改为「创建即返回预期路径（文件在首个 message flush 后才创建）」 |
| R4 | 差额 7 归因错误 + 头部 50/52 并存 | `DEV_LOG_INDEX.md:3` 归因句 · `DEV_LOG.md:3` 残片 | 归因改为「差额 7 = 7 个复合/范围/字母后缀 header（DEV-0257..0262 / DEV-0142~0145 / DEV-0176b~f）不被脚本 `ENTRY_RE` 解析；另有 21 条编号重复（各占一行，不产生行数差）」；删 `DEV_LOG.md` 第 3-4 行残片 |

**判定依据**：R1~R4 均为文档/注释措辞，不涉及功能路径；但 R1 会让读者在同一段内读到两个互斥事实、R2/R3 会把已被证伪的旧语义继续留在代码注释与台账里、R4 会把排查方向指错。修掉这 4 处（均为单行/单句编辑）后，本批可安全提交。代码与门禁层面本批已无阻断项。

### 终验（2026-11-28 10:55）

> **复核范围**：仅复算上轮 §14 的 R1/R2/R3/R4 + 门禁复跑 + `pnpm-workspace.yaml` 键名对照实验；不重做完整复核。
> **终验快照**：`HEAD = ba57363`（B2），B3 改动仍在未提交工作区；`git diff | shasum -a 256` = `95b5699372681f69…`（终验全程指纹稳定）。
> **约束遵守**：全程只读；唯一写入 = 本文件追加段；仓外脚本/产物一律落 `/tmp`。

#### 结论速览

| 项 | 结论 | 一句话依据 |
|---|------|-----------|
| **R1** CHANGELOG 旧句矛盾 | **成立** | L8 已改「系统 pi CLI 同日亦升至 1.7.0（见下条）」；同段供应链 bullet 键名亦已订正为 `allowBuilds` |
| **R2** runtime.ts 旧语义 | **成立** | `runtime.ts:44` 已改「创建瞬间即返回预期路径 (文件尚未落盘), flush 后路径不变 —— 即路径不以 flush 后回读为准」 |
| **R3** DEV_LOG 实现思路 ③ | **成立** | 已改「**创建即返回预期路径** — SDK 在 `newSession` 时即定路径, 但**文件**在首个 message 条目 (prompt 回合) flush 后才创建」 |
| **R4** 归因 + 头部残片 | **成立** | 索引头归因已重写（复合 header 7 条 + 编号重复 21 条，数字复算全对）；DEV_LOG 头部残片已删，只剩一条 52 条口径 |
| **R5**（新发现）S4 文档回声滞后 | **不成立** | S4 已把 `config.test.ts` 改为「声明=实装+三包同版本，漂移即红」，但 DEV_LOG 风险③/实现思路④/测试验证 与 PROGRESS.md 仍写「跟随 lockfile / 23 passed」 |
| **R6**（新发现）`pnpm-workspace.yaml` 未入关联文件 | **不成立** | DEV-0423「关联文件」行未列该新建文件；「核心变更」虽提「pnpm-workspace.yaml 新建」，但关联清单与实际改动面不一致 |

**最终整体结论：仍需修复（R5 / R6 两项，均为台账回声滞后，不涉及代码行为）** — 见 §15。

---

#### R1 — CHANGELOG 旧句与新句矛盾 → **成立**

```
$ sed -n '8p' docs/CHANGELOG.md
- **SDK 升版**: `@earendil-works/pi-{agent-core,ai,coding-agent}` **1.6.0 → 1.7.0**（owner 裁决 B3
  一并本批）+ `pnpm-lock.yaml` 重生；系统 pi CLI 同日亦升至 1.7.0（见下条「宿主环境变更」）
```
✓ 旧句「pi CLI（系统）仍锁 1.5.2 未动」已删除，改为与 L10「宿主环境变更」条交叉引用；同段不再自相矛盾。

**附带订正（供应链 bullet 键名）**：
```
$ sed -n '11p' docs/CHANGELOG.md
- **供应链可复现性**: 新增 `agent-engine/pnpm-workspace.yaml`（`minimumReleaseAgeExclude` 豁免 8 个
  @earendil 包 + `allowBuilds` 放行 esbuild/protobufjs postinstall —— pnpm 12.18.0 仅认 `allowBuilds`，
  旧的 `onlyBuiltDependencies` 无效）→ 干净克隆 `pnpm install --frozen-lockfile` **exit 0**（此前 pnpm 12
  以 ERR_PNPM_IGNORED_BUILDS 令其 exit 1）
```
✓ 键名 `onlyBuiltDependencies` → `allowBuilds` 已订正，与 `agent-engine/pnpm-workspace.yaml` 实际内容一致（见 R4 对照实验）。

---

#### R2 — `runtime.ts` 「以 flush 后的回读为准」 → **成立**

```
$ sed -n '42,44p' agent-engine/src/runtime.ts
    // 落盘时机为 SDK 缓冲语义: appendCustomEntry 仅入缓冲, 首个 message 条目 (prompt 回合) 才 flush 创建文件;
    // 创建瞬间即返回预期路径 (文件尚未落盘), flush 后路径不变 —— 即路径不以 flush 后回读为准。
```
✓ 已改为准确表述（路径在 create 时即确定，flush 不改变路径）。与 `agent-engine/src/server.ts:141-142`
（「创建即返回预期路径 … 路径存在 ≠ 文件已落盘」）口径一致。

---

#### R3 — DEV_LOG 实现思路 ③「flush 前该字段省略」 → **成立**

```
$ DEV_LOG.md:13（实现思路 ③）
③**引擎语义显式化** — `sessionView` 透传 `sessionFile` (创建/列表/详情三处；**创建即返回预期路径** —
SDK 在 `newSession` 时即定路径, 但**文件**在首个 message 条目 (prompt 回合) flush 后才创建),
`runtime.ts` 注释改为「appendCustomEntry 仅入缓冲, 首个 message flush 才建文件」
```
✓ 已改；与同条目「核心变更」段（DEV_LOG.md:14，「契约新增字段 `sessionFile` (**创建即返回预期路径** …)」）
不再矛盾。

---

#### R4 — 归因错误 + DEV_LOG 头部 50/52 并存 → **成立**

**归因已重写**：
```
$ sed -n '3p' DEV_LOG_INDEX.md
> 共 289 条（主文件 52 + 归档 237 = 脚本 `ENTRY_RE` 可解析条目数；差额 7 = 归档中 7 个复合/范围/字母
  后缀 header（`DEV-0257..0262` / `DEV-0142~0145` / `DEV-0176b~f`）不被该正则解析，非重复编号所致；
  另有 21 条编号重复条目各占一行、不产生行数差）；最后更新 2026-11-28 10:50。
```
✓ 三项数字全部经我独立复算核对一致：
```
$ 主文件条目: 52   归档 naive: 244   归档脚本可解析: 237   跳过复合 header: 7
$ 总条目: 289   唯一编号: 268   编号重复: 21   索引表行数: 289
```
→ 52 + 237 = 289 = 索引行数 ✓；差额 7 = 复合 header ✓；编号重复 21 条不产生行数差 ✓。
**归因方向已从「编号重复导致」纠正为「复合 header 不被正则解析」，与我的独立复算完全吻合。**

**头部残片已删**：
```
$ grep -n "只保留最近" DEV_LOG.md
3:> **本文件只保留最近 52 条 DEV 记录（上限 50 条 / 120KB —— 当前已越线，拆分债见 DEV-0423 风险⑤）。**
16:- **潜在风险**: …（风险段正文，非头部）
$ sed -n '1,8p' DEV_LOG.md
(空行)
(空行)
> **本文件只保留最近 52 条 DEV 记录（上限 50 条 / 120KB —— 当前已越线，拆分债见 DEV-0423 风险⑤）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见
  [`docs/devlog/archive-DEV-0420_DEV-0188.md`](docs/devlog/archive-DEV-0420_DEV-0188.md)。
```
✓ 第 3-4 行旧残片（「只保留最近 50 条」+ 指向不存在 `_0187.md` 的截断链接）已删除；头部现只剩一条口径，
链接指向的文件实测存在（`ls docs/devlog/` → 仅 `archive-DEV-0420_DEV-0188.md`）。

---

#### R5（新发现）— S4 的文档回声滞后 → **不成立**

**代码侧已正确**（S4 上轮已成立，本轮复核确认仍在）：
```
$ sed -n '18,40p' agent-engine/tests/config.test.ts
  it("sdkVersion 跟随已安装的 SDK, 三个 @earendil 包版本一致", () => {
    ...
    // 1) 声明版本 (package.json) = 已安装版本 (node_modules) — 锁文件漂移即红
    expect(config.sdkVersion).toBe(declared);
    expect(installedVersion("@earendil-works/pi-agent-core")).toBe(declared);
    // 2) 三个直依赖同版本 — 跨包版本漂移即红
    expect(installedVersion("@earendil-works/pi-ai")).toBe(declared);
    expect(installedVersion("@earendil-works/pi-coding-agent")).toBe(declared);
```
→ **漂移保护已恢复**（上轮 S4 修复成果），故「失去版本漂移即红」的旧风险表述已不成立。

**但四处文档仍写旧状态**：
```
$ sed -n '16p' DEV_LOG.md | grep -o "③\`config.test.ts\`[^；]*"
③`config.test.ts` 断言改为跟随 lockfile — 失去「版本漂移即红」的硬约束, 改由 lockfile 变更本身进 diff 承担
        ↑ 与代码现状相反：断言已对齐已安装 SDK，漂移保护已恢复

$ sed -n '13p' DEV_LOG.md | grep -o "\`config.test.ts\` 的 [^;]*"
`config.test.ts` 的 `sdkVersion` 断言由硬编码 `1.6.0` 改为读取 lockfile 值 (断言机制而非版本值, 后续升版不再红)
        ↑ 描述的是 S4 修复「之前」的中间形态

$ sed -n '30p' PROGRESS.md | grep -o "config.test.ts[^；]*。"
config.test.ts` 版本断言改为跟随 lockfile。
        ↑ 同上

$ sed -n '15p' DEV_LOG.md | grep -o "pnpm test[^)]*passed[^)]*)"
pnpm test` **23 passed** (3 文件; 较 B1 的 21 新增 2 用例)
        ↑ 实测 24 passed（B1 的 21 + 新增 3 用例）
```
对照 **正确口径**（`docs/CHANGELOG.md:12` 已更新）：
```
config.test.ts` 版本断言改为对齐**已安装** SDK（声明=实装+三包同版本，漂移即红） → 引擎 vitest 24 passed
```
→ CHANGELOG 与 `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md:20`（「24 vitest passed」）已正确，
但 **DEV_LOG（3 处）+ PROGRESS.md（1 处）滞后**。其中 DEV_LOG 风险③ 是**语义相反**（声称失去漂移保护，
实际已恢复），最容易被后续读者当作现存风险采信。

---

#### R6（新发现）— `pnpm-workspace.yaml` 未列入 DEV-0423 关联文件 → **不成立**

```
$ sed -n '11p' DEV_LOG.md
- **关联文件**: 修改 `agent-engine/package.json` · `agent-engine/pnpm-lock.yaml` · … · `reviews/B-P0b-B2.md`;
  新建 `reviews/B-P0b-B3.md`
```
→ `agent-engine/pnpm-workspace.yaml`（本批**新建**文件，`git status` 显示为 `??`）**未列入关联文件清单**。
虽在「核心变更」段（DEV_LOG.md:14）提到「`pnpm-workspace.yaml` 新建 (供应链豁免表)」，
但 AGENTS.md「DEV_LOG 联动」要求关联文件与实际改动面一致；且该文件承载 S3 的全部修复（供应链豁免 + allowBuilds），
未入清单会让复核者按清单漏查。

---

#### `pnpm-workspace.yaml` 键名对照实验（仓外 /tmp 干净克隆）

三份变体（各含 `package.json` + `pnpm-lock.yaml` + 不同 `pnpm-workspace.yaml`）：

```
$ /tmp/b3f_allow（allowBuilds 映射，即当前文件形态）
=== /tmp/b3f_allow EXIT=0 ===
Done in 1.4s using pnpm v12.18.0

$ /tmp/b3f_only（仅把 allowBuilds 换成 onlyBuiltDependencies 列表）
=== /tmp/b3f_only EXIT=1 ===
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6

$ /tmp/b3f_none（两个键都去掉）
=== /tmp/b3f_none EXIT=1 ===
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6
```
✓ **当前文件形态（`allowBuilds`）是承重的**；`onlyBuiltDependencies` 与全删均 exit 1。文件内注释
（「注: pnpm 12.18.0 仅认 allowBuilds; 旧的 onlyBuiltDependencies 无效 (对照实测 exit 1)」）与实测一致。
另：「本块由 `pnpm approve-builds --all --yes` 生成」—— 佐证 pnpm 12 的工具链确实产出 `allowBuilds` 形态。

---

#### 门禁复跑

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
META_EXIT=0

$ python3 scripts/harness_analyze.py --check → HARNESS_EXIT=0

$ .venv/bin/python3 -m ruff check backend/ scripts/ → All checks passed!（RUFF_EXIT=0）

$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q → 31 passed（8.37s）

$ cd agent-engine && pnpm build → exit 0
$ pnpm typecheck → exit 0
$ pnpm test → Test Files 3 passed (3) / Tests 24 passed (24)

$ .venv/bin/python3 -m pytest backend/tests/ -q → 4671 passed, 5 skipped, 1 warning in 692.24s (0:11:32)  EXIT=0
```
→ **全量 4671 passed / 5 skipped / 0 failed**（独立复跑，与实现侧自报 4671/5/0 一致）。

**残留扫**（任务给的 grep 词表；排除本复核件自身）：
```
$ grep -rn "仍锁 1\.5\.2|flush 前该字段省略|flush 前省略|以 flush 后的回读为准|只保留最近 50 条" \
      DEV_LOG.md DEV_LOG_INDEX.md docs/ CHANGELOG.md PROGRESS.md AGENTS.md agent-engine/src/ backend/
→ 除 reviews/B-P0b-B3.md 自身（历史引用）外，零命中
```
✓ R1~R4 的目标词表已全部清零。**但同一轮扫描暴露了 R5/R6（词表未覆盖的残留）**，见上。

---

#### 15. 最终整体结论：**仍需修复（R5 / R6 两项台账回声滞后）**

R1~R4 四项**全部闭合**，且 R4 的归因经我独立复算确认**完全正确**（52 + 237 = 289 = 索引行数；差额 7 = 复合 header；编号重复 21 条不产生行数差）。代码、供应链、门禁三层均无阻断项：引擎 24 passed、Python 定向 31 passed、全量 **4671 passed / 5 skipped / 0 failed**、`generate_meta --check` / `harness_analyze --check` / `ruff` 全 exit 0、`pnpm install --frozen-lockfile` 干净克隆 exit 0 且 `allowBuilds` 经对照实验确认为承重键。

剩余两项**均为台账回声滞后，不影响任何代码行为、不影响任何门禁数字**：

| # | 残留项 | 位置 | 修法 |
|---|--------|------|------|
| R5 | S4 修复的文档回声滞后：代码已恢复漂移保护，台账仍称「跟随 lockfile / 失去版本漂移即红 / 23 passed」 | `DEV_LOG.md:13`（实现思路 ④）· `DEV_LOG.md:15`（测试验证「23 passed」）· `DEV_LOG.md:16`（风险③，语义相反）· `PROGRESS.md:30` | 三处改为「断言对齐已安装 SDK（声明=实装+三包同版本，漂移即红）」；测试验证改「24 passed（B1 的 21 + 新增 3）」；风险③改写为「已恢复漂移保护（DEV-0423 S4）」或删除 |
| R6 | 本批新建文件 `agent-engine/pnpm-workspace.yaml` 未列入 DEV-0423「关联文件」清单 | `DEV_LOG.md:11` | 在「新建」段补 `agent-engine/pnpm-workspace.yaml`（承载 S3 全部修复） |

**判定依据**：R5 的风险③是**语义相反**的表述（声称丢失的约束实际已恢复），会被后续读者当作现存风险采信；R6 使复核者按清单漏查 S3 的承重文件。两者均为单行/单句编辑，修掉后本批**可安全提交**。代码与门禁层面本批已无阻断项。

### 提交前最终确认（2026-11-28 11:05）

> **复核范围**：仅复算上轮 §15 的 R5 / R6 + 门禁复跑 + 改动面复算；不重做完整复核。
> **本轮快照**：`HEAD = ba57363`（B2），B3 改动仍在未提交工作区；`git diff | shasum -a 256` = `36acd3cdc7169e5c…`（全程指纹稳定）。
> **约束遵守**：全程只读；唯一写入 = 本文件追加段；仓外脚本/产物一律落 `/tmp`。

#### 结论速览

| 项 | 结论 | 一句话依据 |
|---|------|-----------|
| **R5** S4 文档回声滞后 | **部分成立** | 4 个子项中 3 项已改（风险③ / 测试验证 24 passed / PROGRESS.md），**「实现思路」④ 未改**（仍写「改为读取 lockfile 值 … 后续升版不再红」），同段另有「fake runtime 可开关」失效表述 |
| **R6** `pnpm-workspace.yaml` 未入关联文件 | **成立** | DEV-0423「关联文件」已补 `agent-engine/pnpm-workspace.yaml`（含供应链策略说明）；清单 21 项与实际改动面 **完全一致**（缺 0 / 多 0） |

**最终整体结论：仍需修复（1 项残留 R5-b，同段附带 1 处失效表述，均为台账措辞，不涉及代码行为）** — 见 §16。

---

#### R5 — S4 文档回声滞后 → **部分成立**

**已闭合的 3 个子项**：

```
$ DEV_LOG.md:16（潜在风险 ③）
③`config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本）— 版本漂移即红,
跨包漂移即红 (S4 修复后已恢复该硬约束)
✓ 与代码现状一致；「失去漂移保护」的语义相反表述已消除

$ DEV_LOG.md:15（测试验证）
pnpm test` **24 passed** (3 文件; 较 B1 的 21 新增 3 用例)
✓ 与实测 24 passed 一致

$ PROGRESS.md:30（B3 段）
`config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本，版本漂移即红）
✓ 与 CHANGELOG.md:12 口径一致
```

**未闭合的子项（处置摘要称已改，实测未改）**：

```
$ DEV_LOG.md:13（实现思路 ④）— 实测原文
④**测试固化** — `persistence.test.ts` 新增「缓冲态 vs flush 态」双断言用例;
`config.test.ts` 的 `sdkVersion` 断言由硬编码 `1.6.0` 改为读取 lockfile 值
(断言机制而非版本值, 后续升版不再红);
`server.test.ts` 新增 `sessionFile` 透传用例 (fake runtime 可开关); …
```
→ 处置摘要称此处已改为「版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本）」，
但仓内实测**仍是「改为读取 lockfile 值 (断言机制而非版本值, 后续升版不再红)」**——与代码现状相反
（`agent-engine/tests/config.test.ts:18-39` 实为「声明 == 实装 + 三包同版本」，漂移保护**已恢复**）。

**同段附带 1 处失效表述**（同一行 `DEV_LOG.md:13`）：
```
`server.test.ts` 新增 `sessionFile` 透传用例 (fake runtime 可开关)
```
→ `agent-engine/tests/server.test.ts` 已在 F2 修复中**删除 `exposeSessionFile` 开关**（实测
`grep -n "exposeSessionFile" agent-engine/tests/server.test.ts` → 无命中），FakeRuntime 现恒返回路径，
「可开关」描述的是被废弃的中间形态。

**为何任务给的残留扫词表未命中**：词表为 `跟随 lockfile|23 passed|23 vitest|失去「版本漂移即红」`，
而本处实际措辞是「**读取** lockfile 值」+「后续升版不再红」，**不在词表内**。实测：

```
$ grep -rn "跟随 lockfile|23 passed|23 vitest|失去「版本漂移即红」" \
      DEV_LOG.md DEV_LOG_INDEX.md PROGRESS.md docs/CHANGELOG.md docs/v0.8.10/ agent-engine/ backend/
→ 零命中
```
→ **词表清零 ≠ 残留清零**。我改用更宽的词表（含「读取 lockfile 值」「后续升版不再红」「fake runtime 可开关」）
才定位到该行：

```
$ grep -rn "读取 lockfile 值|后续升版不再红|fake runtime 可开关|可开关" .
DEV_LOG.md:13:  … `config.test.ts` 的 `sdkVersion` 断言由硬编码 `1.6.0` 改为读取 lockfile 值
                 (断言机制而非版本值, 后续升版不再红); … `server.test.ts` 新增 `sessionFile` 透传用例
                 (fake runtime 可开关); …
reviews/B-P0b-B3.md:1004: （本复核件自身的历史引用，非缺陷）
```

---

#### R6 — `pnpm-workspace.yaml` 未入关联文件 → **成立**

```
$ DEV_LOG.md:11（关联文件）
- **关联文件**: 修改 `agent-engine/package.json` · `agent-engine/pnpm-lock.yaml` ·
  `agent-engine/src/{server,runtime}.ts` · `agent-engine/tests/{config,persistence,server}.test.ts` ·
  `backend/agent_engine/config.py` · `backend/tests/test_agent_engine.py` · `DEV_LOG.md` ·
  `DEV_LOG_INDEX.md` · `AGENTS.md` · `PROGRESS.md` · `docs/CHANGELOG.md` ·
  `docs/v0.8.10/{V0.8.10_IMPLEMENTATION_PLAN,P0_PI_VERIFICATION_2026-11-21}.md` ·
  `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` ·
  `reviews/B-P0b-B2.md`; 新建 `agent-engine/pnpm-workspace.yaml` (供应链策略:
  `minimumReleaseAgeExclude` 8 包豁免 + `allowBuilds` 放行 esbuild/protobufjs) · `reviews/B-P0b-B3.md`
```
✓ 新建文件已入清单，并附供应链策略说明（两处配置键与 `agent-engine/pnpm-workspace.yaml` 实际内容一致）。

**清单 vs 实际改动面机械比对**（脚本展开 `{a,b}` 后比对）：
```
清单列出的文件数: 21（另有 2 个反引号内为配置键名，非文件路径）
实际改动文件数  : 21
清单缺实际改动  : (无)
清单多出(不存在): (无)
```
→ **完全一致** ✓。

---

#### 改动面与数据污染复算

```
$ git status --porcelain | nl
 1  M AGENTS.md                              12  M backend/tests/test_agent_engine.py
 2  M DEV_LOG.md                             13  M docs/CHANGELOG.md
 3  M DEV_LOG_INDEX.md                       14  M docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
 4  M PROGRESS.md                            15  M docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md
 5  M agent-engine/package.json              16  M docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md
 6  M agent-engine/pnpm-lock.yaml            17  M docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md
 7  M agent-engine/src/runtime.ts            18  M reviews/B-P0b-B2.md
 8  M agent-engine/src/server.ts             19  ?? agent-engine/pnpm-workspace.yaml
 9  M agent-engine/tests/config.test.ts      20  ?? reviews/B-P0b-B3.md
10  M agent-engine/tests/persistence.test.ts 21
11  M agent-engine/tests/server.test.ts
```
→ **21 项**（19 修改 + 2 新建），与题面期望一致 ✓。

```
$ git status --porcelain | grep -E "data/agent-sessions|agent-engine/dist"
→ (无输出)  ✓ 无数据污染
```

**附：S1 / S2 一致性回归**（本轮未再被改动，顺带复核仍成立）：
```
主文件条目: 52   索引表行数: 289   DEV_LOG_INDEX 头: 共 289 条（主文件 52 + 归档 237 …）
风险⑤ 声明 141,708 B  vs  实测 141,872 B（+164 B，条目续写增长，括注已覆盖）
```

---

#### 门禁复跑

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
META_EXIT=0

$ python3 scripts/harness_analyze.py --check → HARNESS_EXIT=0

$ .venv/bin/python3 -m ruff check backend/ scripts/ → All checks passed!（RUFF_EXIT=0）

$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q → 31 passed（2.30s）

$ cd agent-engine && pnpm build → exit 0
$ pnpm typecheck → exit 0
$ pnpm test → Test Files 3 passed (3) / Tests 24 passed (24)

$ .venv/bin/python3 -m pytest backend/tests/ -q → 4671 passed, 5 skipped, 1 warning in 789.38s (0:13:09)  EXIT=0
```
→ 全量 **4671 passed / 5 skipped / 0 failed**（独立复跑，与实现侧自报一致）。

---

#### 16. 最终整体结论：**仍需修复（1 项残留 R5-b + 同段附带 1 处失效表述）**

R6 **完全闭合**（关联文件清单与 21 项改动面机械比对零差异）。R5 的 4 个子项中 **3 项闭合**
（潜在风险③ / 测试验证 24 passed / PROGRESS.md），**「实现思路」④ 未改**。代码、供应链、门禁三层
本批已无阻断项：引擎 24 passed、Python 定向 31 passed、全量 4671 passed / 5 skipped / 0 failed、
`generate_meta --check` / `harness_analyze.py --check` / `ruff` 全 exit 0。

| # | 残留项 | 位置 | 修法 |
|---|--------|------|------|
| R5-b | 「实现思路」④ 仍描述 S4 修复**之前**的中间形态：断言「改为读取 lockfile 值 (断言机制而非版本值, 后续升版不再红)」——与代码（声明 == 实装 + 三包同版本，漂移即红）相反 | `DEV_LOG.md:13` | 改为「`config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本）」 |
| R5-b′ | 同段「`server.test.ts` 新增 `sessionFile` 透传用例 (fake runtime 可开关)」——`exposeSessionFile` 开关已在 F2 修复中删除，FakeRuntime 现恒返回路径 | `DEV_LOG.md:13` | 改为「`server.test.ts` 新增 `sessionFile` 透传用例 (FakeRuntime 恒返回路径, 对齐生产语义)」 |

**判定依据**：两项均为**同一行**内的台账措辞滞后，不影响代码行为、不影响任何门禁数字；但 R5-b 的表述
与代码现状**相反**（声称「后续升版不再红」，实际漂移即红），会被后续读者按错误前提判断版本护栏是否存在。
修掉该行两处措辞后，本批**可安全提交**。附一条方法论提醒：本次残留逃过任务给定词表
（`跟随 lockfile` vs 实际 `读取 lockfile 值`），收尾复验的 grep 词表需覆盖同义改写，或直接以
「与代码现状逐句对读」为准。

---

### 收尾确认（2026-11-28 11:15）

> **复核范围**：仅复算 §16 遗留的 R5-b / R5-b′ + 宽词表残留扫 + 门禁复跑 + 改动面自洽；不重做完整复核。
> **本轮快照**：`HEAD = ba57363`（B2），B3 改动仍在未提交工作区；复核前后 `git status --porcelain` = 21 项、`git diff | shasum -a 256` = `8cbef2f803005d0bb47dea4c1066c61bc15d5f2b07f913a83f81e82427deb74c`（指纹全程稳定，全程未改 git 状态）。
> **约束遵守**：全程只读；唯一写入 = 本文件追加段；仓外脚本/产物一律落 `/tmp`（`/tmp/b3-cmp2.py` / `/tmp/b3-r5.py` / `/tmp/b3-clean-clone/` / `/tmp/b3-negctl/` / `/tmp/b3-negctl2/` / `/tmp/b3-full-pytest.log`）。

#### 结论速览

| 项 | 结论 | 一句话依据 |
|---|------|-----------|
| **R5-b** `DEV_LOG.md:13` 实现思路 ④ 旧措辞 | **成立** | 期望句**逐字命中**（字节级 `in` 判定 True）；旧措辞「读取 lockfile 值」「后续升版不再红」在 `DEV_LOG.md` 全文均已清零；代码侧 `config.test.ts` 断言确为「声明 == 实装 + 三包同版本」 |
| **R5-b′** 同段「fake runtime 可开关」 | **成立** | 期望句逐字命中；`grep -rn "exposeSessionFile" agent-engine/ backend/ docs/` → **零命中**；`FakeRuntime.createSession` 恒 `return { id, sessionFile: this.fileOf(id) }`，无开关 |
| **宽词表残留扫** | **成立** | 词表 7 项在 9 个指定范围内**零失效残留**；`漂移即红` 5 处命中**均属正确口径**；`23 passed` 仅命中被排除的历史归档且与 agent-engine vitest 计数无关 |
| **门禁复跑** | **成立** | 6 项门禁全部 exit 0，数字与题面期望**逐项吻合**；全量 pytest **独立复跑 4671 passed / 5 skipped / 0 failed** |
| **改动面自洽** | **成立** | 21 项（19 改 + 2 新建）；`data/agent-sessions/` 与 `agent-engine/dist/` 均被 .gitignore 覆盖且不入 status；DEV-0423 关联文件清单与实际改动面**机械比对零差异**；`pnpm-workspace.yaml` 两段各自经**隔离负控**证明 load-bearing |

**最终整体结论：可安全提交。**

---

#### 1. R5-b — `DEV_LOG.md:13` 实现思路 ④ 旧措辞 → **成立**

**文档侧（字节级判定，非目视）**：

```
$ python3 /tmp/b3-r5.py
DEV_LOG.md:13 长度 = 1206
R5-b  期望句在 DEV_LOG.md:13 = True
R5-b' 期望句在 DEV_LOG.md:13 = True
旧措辞『读取 lockfile 值』残留 = False
旧措辞『后续升版不再红』残留 = False
旧措辞『fake runtime 可开关』残留 = False
```

逐字原文（`DEV_LOG.md:13` ④ 段）：

```
④**测试固化** — `persistence.test.ts` 新增「缓冲态 vs flush 态」双断言用例; `config.test.ts` 的
`sdkVersion` 断言由硬编码 `1.6.0` 改为对齐**已安装** SDK (声明 == 实装 + 三包同版本 → 版本漂移即红,
后续升版仍受保护); `server.test.ts` 新增 `sessionFile` 透传用例 (fake runtime 恒返回路径, 对齐生产语义:
创建即有路径); Python `test_agent_engine.py` 补 `sessionFile` 透传断言; …
```

→ 与题面「现应为」文本**逐字一致**（含全角括号 `(` `)` 与 `→` 箭头），旧措辞 3 项在 `DEV_LOG.md` 全文均 False。

**代码侧（文档与代码一致性核对）** — `agent-engine/tests/config.test.ts:18-40`：

```ts
it("sdkVersion 跟随已安装的 SDK, 三个 @earendil 包版本一致", () => {
  const installedVersion = (pkg: string): string => { …读 node_modules/<pkg>/package.json… };
  // 1) 声明版本 (package.json) = 已安装版本 (node_modules) — 锁文件漂移即红
  const declared = (createRequire(import.meta.url)("../package.json")).dependencies["@earendil-works/pi-agent-core"];
  expect(config.sdkVersion).toBe(declared);
  expect(installedVersion("@earendil-works/pi-agent-core")).toBe(declared);
  // 2) 三个直依赖同版本 — 跨包版本漂移即红
  expect(installedVersion("@earendil-works/pi-ai")).toBe(declared);
  expect(installedVersion("@earendil-works/pi-coding-agent")).toBe(declared);
});
```

→ 断言**确为**「声明（package.json）== 实装（node_modules）+ 三包同版本」，即文档所称「版本漂移即红, 后续升版仍受保护」。**文档与代码一致 ✓**。
（`src/config.ts:39-41` `sdkVersion()` 读 `package.json` 的 `dependencies["@earendil-works/pi-agent-core"]`，故 `config.sdkVersion` 恒等于 `declared` —— 断言第一行成立。）

---

#### 2. R5-b′ — 同段「fake runtime 可开关」→ **成立**

```
$ grep -rn "exposeSessionFile" agent-engine/ backend/ docs/   # 排除 node_modules
→ 零命中（EXIT=1）
```

`agent-engine/tests/server.test.ts:16-25` 实测原文：

```ts
async createSession(input: { role: string }): Promise<{ id: string; sessionFile?: string }> {
  this.counter += 1;
  const id = `fake-${this.counter}-${input.role}`;
  // 对齐生产语义: SessionManager.create 即确定 JSONL 路径, 创建即返回 (文件尚未落盘)
  return { id, sessionFile: this.fileOf(id) };
}

private fileOf(id: string): string {
  return `/tmp/sessions/${id}.jsonl`;
}
```

→ `FakeRuntime` **确无 `exposeSessionFile` 开关**，`createSession` **恒返回路径**；`getSessionFile(sessionId?)` 亦恒按 id 返回路径（无 id 时 `undefined`）。文档所述「fake runtime 恒返回路径, 对齐生产语义: 创建即有路径」与代码**一致 ✓**。

生产侧语义对齐核验（`agent-engine/src/server.ts:56-59 / 106 / 130-145`）：`create` → `store.setSessionFile(created.id, created.sessionFile)` → `sessionView(record)`；`GET /v1/sessions/:id` → `store.setSessionFile(id, runtime.getSessionFile(id))` → `sessionView(record)`；列表走同一 `sessionView`。**创建 / 列表 / 详情三处透传齐备 ✓**。

---

#### 3. 宽词表残留扫 → **成立**

词表：`读取 lockfile 值` / `后续升版不再红` / `fake runtime 可开关` / `跟随 lockfile` / `23 passed` / `23 vitest` / `漂移即红`

**指定范围逐范围命中**（排除 `reviews/B-P0b-B3.md` 自身与 `docs/devlog/archive-*` 历史归档）：

```
DEV_LOG.md       → 2 行命中（均为「漂移即红」）
DEV_LOG_INDEX.md → 零命中
PROGRESS.md      → 1 行命中（「漂移即红」）
AGENTS.md        → 零命中
docs/            → 4 行命中（CHANGELOG.md:12「漂移即红」×1；docs/devlog/archive-DEV-0420_DEV-0188.md:1779/1929/2616「23 passed」×3）
agent-engine/    → 2 行命中（tests/config.test.ts:30「锁文件漂移即红」/ :37「跨包版本漂移即红」）
backend/         → 零命中
```

**逐条判读**：

- **失效词「读取 lockfile 值」「后续升版不再红」「fake runtime 可开关」「跟随 lockfile」→ 全域零命中 ✓**（含 `docs/devlog/` 非归档文件、`llm-wiki-2.0/`）。
- **`漂移即红` 5 处 → 全部属正确口径，非残留 ✓**：
  ```
  DEV_LOG.md:13  →  …改为对齐**已安装** SDK (声明 == 实装 + 三包同版本 → 版本漂移即红, 后续升版仍受保护)
  DEV_LOG.md:16  →  ③`config.test.ts` 版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本）— 版本漂移即红, 跨包漂移即红
  PROGRESS.md:30 →  …版本断言改为对齐**已安装** SDK（声明 == 实装 + 三包同版本，版本漂移即红）。
  docs/CHANGELOG.md:12 → …（声明=实装+三包同版本，漂移即红）
  agent-engine/tests/config.test.ts:30,37 → 代码内注释（锁文件漂移即红 / 跨包版本漂移即红）
  ```
  语义均与代码实际断言强度（**声明 == 实装 + 三包同版本 → 任一漂移即红**）一致。
- **`23 passed` / `23 vitest` → 仅命中被明确排除的 `docs/devlog/archive-DEV-0420_DEV-0188.md`**，且逐条核对**与 agent-engine vitest 计数无关**：
  ```
  archive:1779 →  …文件 23 passed; 全量回归 5368 passed / 9 skipped   ← 旧 Python 批
  archive:1929 →  …深读族 **23 passed**                                ← 旧 DeepRead 批
  archive:2616 →  定向 test_pi_transport 23 passed / …                 ← 旧 ai_hub 批
  ```
  该归档文件最后修改于 `e8c7afd`（P0-a 收口，早于 B3），本批未触碰，且与「B3 引擎 vitest = 24」无任何口径冲突。**B3 作用域内 `23 passed` / `23 vitest` 零命中 ✓**。

**仓级兜底扫**（超出题面 9 范围，覆盖全仓，排除 `node_modules/.git/dist/.venv` / 本文件 / `archive-*`）：

```
$ grep -rn -E '读取 lockfile 值|后续升版不再红|fake runtime 可开关|跟随 lockfile|23 passed|23 vitest' . \
    --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=dist --exclude-dir=.venv \
    --exclude='B-P0b-B3.md' --exclude='archive-*'
→ 零命中
```

→ **残留扫通过 ✓**

---

#### 4. 门禁复跑 → **成立**

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
EXIT=0                       ← 与题面期望字典逐字段吻合 ✓

$ python3 scripts/harness_analyze.py --check
{"errors": [], "summary": {"skills": 17, "errors": 0, "warnings": 5, "waivers": 5, "long_skill_threshold": 500}}
EXIT=0                       ← errors 0；5 warnings 全为 baseline pre-policy 豁免（brandkit / design-taste-frontend / image-to-code / imagegen-frontend-mobile / imagegen-frontend-web），非本批引入 ✓

$ .venv/bin/ruff check backend/ scripts/
All checks passed!
EXIT=0

$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q
31 passed, 1 warning in 12.91s       ← 与题面期望 31 passed 吻合 ✓
   (warning = StarletteDeprecationWarning，fastapi/testclient.py，第三方库提示，与本批无关)

$ cd agent-engine && pnpm build       → exit 0（tsc）
$ pnpm typecheck                      → exit 0（tsc --noEmit -p tsconfig.test.json）
$ pnpm test
  ✓ tests/config.test.ts      (5 tests)
  ✓ tests/persistence.test.ts (5 tests)
  ✓ tests/server.test.ts      (14 tests)
  Test Files  3 passed (3)   Tests  24 passed (24)      ← 与题面期望 24 passed 吻合 ✓

$ .venv/bin/python3 -m pytest backend/tests/ -q --tb=short     ← 独立复跑（未采信实现侧自报）
4671 passed, 5 skipped, 1 warning in 847.17s (0:14:07)   EXIT=0
```

→ 全量 **4671 passed / 5 skipped / 0 failed**，与实现侧自报数字**完全一致**（耗时 14:07 vs 实现侧 12m52s，均在同一量级）✓。

---

#### 5. 改动面自洽 → **成立**

**5.1 改动面 21 项 + 无数据污染**

```
$ git status --porcelain | wc -l
21                                  ← 19 修改 + 2 新建 ✓ 与题面一致

$ git status --porcelain | grep -E "data/agent-sessions|agent-engine/dist"
→ 零命中 ✓

$ git check-ignore -v data/agent-sessions/x.jsonl agent-engine/dist/main.js
.gitignore:35:data/agent-sessions/    data/agent-sessions/x.jsonl
.gitignore:102:agent-engine/dist/      agent-engine/dist/main.js
```

→ 两目录**确实存在于磁盘**（`data/agent-sessions/2026-11-28T01-49-35-087Z_01a21fd7-….jsonl` 为 B3 端到端实测产物；`agent-engine/dist/` 为 `pnpm build` 产物），但**均被 .gitignore 覆盖**，不入 status、不污染提交 ✓。

**5.2 DEV-0423「关联文件」清单 vs 实际改动面（机械比对）**

脚本 `/tmp/b3-cmp2.py` 展开 `{server,runtime}` / `{config,persistence,server}` / `{V0.8.10_IMPLEMENTATION_PLAN,P0_PI_VERIFICATION_2026-11-21}` 花括号后逐项比对：

```
清单列出的文件数: 21
实际改动文件数  : 21
MISSING (实际有清单无): 无
EXTRA   (清单有实际无): 无
机械比对结论: 零差异
```

清单 21 项 = `AGENTS.md` · `DEV_LOG.md` · `DEV_LOG_INDEX.md` · `PROGRESS.md` · `agent-engine/package.json` · `agent-engine/pnpm-lock.yaml` · `agent-engine/pnpm-workspace.yaml`(新建) · `agent-engine/src/{runtime,server}.ts` · `agent-engine/tests/{config,persistence,server}.test.ts` · `backend/agent_engine/config.py` · `backend/tests/test_agent_engine.py` · `docs/CHANGELOG.md` · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` · `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md` · `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` · `reviews/B-P0b-B2.md` · `reviews/B-P0b-B3.md`(新建) —— **恰好覆盖全部 21 项，无多列、无漏列 ✓**。

（注：清单行内另有 2 个反引号包裹的**配置键名** `minimumReleaseAgeExclude` / `allowBuilds`，非文件路径，脚本已按「含 `/` 或扩展名」规则排除，不构成漏列。）

**5.3 `agent-engine/pnpm-workspace.yaml` 两段结构 + 干净克隆可复现性**

文件实际内容（`agent-engine/pnpm-workspace.yaml`，21 行）：

```yaml
minimumReleaseAgeExclude:            # 8 个 @earendil 1.7.0
  - '@earendil-works/pi-agent-core@1.7.0'     - '@earendil-works/pi-ai@1.7.0'
  - '@earendil-works/pi-codemode@1.7.0'      - '@earendil-works/pi-coding-agent@1.7.0'
  - '@earendil-works/pi-mcp@1.7.0'           - '@earendil-works/pi-schema@1.7.0'
  - '@earendil-works/pi-telemetry@1.7.0'     - '@earendil-works/pi-tui@1.7.0'
allowBuilds:
  esbuild: true
  protobufjs: true
```

**豁免表与 lockfile 逐条对齐**：

```
$ grep -o "@earendil-works/[a-z-]*@[0-9.]*" agent-engine/pnpm-lock.yaml | sort -u
@earendil-works/pi-agent-core@1.7.0   @earendil-works/pi-ai@1.7.0
@earendil-works/pi-codemode@1.7.0     @earendil-works/pi-coding-agent@1.7.0
@earendil-works/pi-mcp@1.7.0          @earendil-works/pi-schema@1.7.0
@earendil-works/pi-telemetry@1.7.0    @earendil-works/pi-tui@1.7.0
```

→ 豁免表 **8 个包逐条等于 lockfile 实际版本**，无多列/无漏列 ✓。

**干净克隆模拟（仓外 `/tmp`，仓库内零新文件）**：

```
$ rsync -a --exclude 'node_modules' --exclude 'dist' agent-engine/ /tmp/b3-clean-clone/agent-engine/
$ cd /tmp/b3-clean-clone/agent-engine && rm -rf node_modules
$ pnpm install --frozen-lockfile
✓ Lockfile passes supply-chain policies (verified 6h ago)
Lockfile is up to date, resolution step is skipped
+ @earendil-works/pi-agent-core 1.7.0
+ @earendil-works/pi-ai 1.7.0
+ @earendil-works/pi-coding-agent 1.7.0
.../node_modules/protobufjs postinstall$ node scripts/postinstall
.../node_modules/protobufjs postinstall: Done
Done in 842ms using pnpm v12.18.0
INSTALL_EXIT=0
```

→ **exit 0 ✓**（pnpm 12.18.0 / node v26.4.0，与锁版本表登记的环境一致）。

**两段隔离负控**（分别证明两段各自 load-bearing，非整体偶然通过）：

```
# 负控 A：整表删除
$ rm -f pnpm-workspace.yaml && pnpm install --frozen-lockfile
NEGCTL_EXIT=1
Error: ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION

# 负控 B：仅保留 minimumReleaseAgeExclude，剥除 allowBuilds 段
$ pnpm install --frozen-lockfile
NEGCTL2_EXIT=1
Error: ERR_PNPM_IGNORED_BUILDS
  ╰─▶ Ignored build scripts: esbuild@0.28.2, protobufjs@7.6.6
```

→ 两段**各自**为 exit 0 的必要条件，且文件内注释对两段的错误码描述（`ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION` / `ERR_PNPM_IGNORED_BUILDS`）与实测**逐字吻合** ✓。

**5.4 台账数字口径抽验（顺带回归）**

`DEV_LOG.md:15` 声明 `pnpm test` **24 passed**（实测 24 ✓）、Python 定向 **31 passed**（B2 的 29 + B3 新增 2：实测 31 ✓，新增用例名 `test_sessions_dir_env_honored` / `test_supervisor_env_injects_sessions_dir_to_child` 在 `backend/tests/test_agent_engine.py` diff 中确认存在 ✓）；全量 pytest 数字在 DEV_LOG 中**未自报**（原文「全量 backend pytest / meta --check / harness --check 见本批复核文件」），无自评风险 ✓。

---

#### 6. 最终整体结论：**可安全提交**

| 复核项 | 结论 |
|--------|------|
| R5-b `DEV_LOG.md:13` 实现思路 ④ 旧措辞 | **成立**（已修正，字节级一致 + 代码侧断言核对通过） |
| R5-b′ 同段「fake runtime 可开关」 | **成立**（已修正；`exposeSessionFile` 全域零命中，FakeRuntime 恒返回路径） |
| 宽词表残留扫 | **成立**（失效词 4 项全域零命中；`漂移即红` 5 处均正确口径；`23 passed` 仅命中被排除的历史归档且与本批无关） |
| 门禁复跑 | **成立**（6 项全 exit 0；`generate_meta` 字典逐字段吻合；引擎 24 / Python 定向 31 / 全量 4671·5 skipped·0 failed 独立复跑一致） |
| 改动面自洽 | **成立**（21 项；无数据污染；关联文件清单机械比对零差异；`pnpm-workspace.yaml` 两段经隔离负控证明必要，干净克隆 `--frozen-lockfile` exit 0） |

§16 遗留的 R5-b 与 R5-b′ **均已闭合**，无新增残留项，无阻断缺陷。代码、供应链、门禁、改动面四层本批均无阻断项，**本批可安全提交**。

**非阻断备注（不构成修复项，仅登记）**：

1. `agent-engine/pnpm-workspace.yaml` 注释称 `allowBuilds` 段「由 `pnpm approve-builds --all --yes` 生成」——该**出处声明**无法只读复算；但段内键名与取值（`esbuild: true` / `protobufjs: true`）已由负控 B 实测证明为 exit 0 的必要条件，**功能性无疑问**。
2. `docs/devlog/archive-DEV-0420_DEV-0188.md` 仍留有 3 处 `23 passed`（旧批 Python 用例计数），属**明确排除的历史归档**，且本批未触碰（最后修改 `e8c7afd`，早于 B3），无需处理。
3. `DEV_LOG` 拆分债（风险⑤，主文件 52 条 / ≈142KB 越 50 条·120KB 阈值）与 `split_devlog.py` 切分方向缺陷，属**独立批次**事项，与本批收尾无关（沿用 §15/§16 既有登记）。

**方法论留痕**：本轮沿用上轮提醒 —— 残留扫词表须覆盖同义改写；本轮额外补做**仓级兜底扫**（超出题面 9 个指定范围）与**两段隔离负控**，以证伪「整表偶然通过」。`漂移即红` 一词经上下文判读属正确口径，未按字面残留误报。
