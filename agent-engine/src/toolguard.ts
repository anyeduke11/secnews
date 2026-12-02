/**
 * B1~B4 引擎工具边界 (v0.9.0 V2) — 权威口径 docs/v0.9.0/V0.9.0_PI_SCOPE.md §1
 *
 * - B1 目录 allowlist: 路径型工具 (read/write/edit/ls/grep/find) 的入参 realpath 归属
 *   判定, 防 `../` 与符号链接逃逸; `backend/` 与 `agent-engine/` 源码树恒拒绝。
 * - B2 命令黑名单: bash 入参按 shell 分段后逐段核 argv, 名单来自
 *   `backend/services/command_guard.py::exec_deny_policy_payload` (本文件不另抄一份)。
 * - B4 全工具审计 + 写操作前后快照: 每个工具调用落 gateway-audit.jsonl 两行
 *   (call / result), write|edit 另把**变更前完整内容**落 tool-snapshots/ 供还原。
 *
 * 实现接缝: pi SDK 1.7.0 的 `DefaultResourceLoader({extensionFactories})` + 内联
 * extension 的 `tool_call` 钩子 (返回 `{block:true, reason}` 即拦在工具执行前)。
 * `createAgentSession` 不转发 `baseToolsOverride` / `toolsOptions` (DEV-0463 实测),
 * 故不走替换内建工具那条路。
 *
 * 策略文件缺失 = fail-closed: 路径型工具与 bash 一律拒绝 (见 loadToolPolicy)。
 */
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, readFileSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { dirname, isAbsolute, relative, resolve } from "node:path";
import type { ExtensionAPI, InlineExtension, ToolCallEvent, ToolCallEventResult, ToolResultEvent } from "@earendil-works/pi-coding-agent";

/** commandDeny 段: 与 backend/services/command_guard.py 同名常量一一对应 */
export interface CommandDeny {
  deniedBasenames: string[];
  deniedNetworkBasenames: string[];
  deniedDatabaseBasenames: string[];
  gitDeniedSubcommands: string[];
  gitHardDeniedSubcommands: string[];
  gitDeniedFlags: string[];
  packageDeniedSubcommands: Record<string, string[]>;
  interpreterInlineFlags: Record<string, string[]>;
  dynamicSyntaxMarkers: string[];
  dynamicExecTokens: string[];
  shellSeparators: string[];
}

export interface ToolPolicy {
  version: number;
  repoRoot: string;
  allowedPaths: string[];
  protectedPaths: string[];
  sessionsDir: string;
  auditLog: string;
  snapshotsDir: string;
  snapshotMaxBytes: number;
  commandDeny: CommandDeny;
  /** false = 策略文件缺失/损坏, 路径型工具与 bash 全部拒绝 */
  loaded: boolean;
}

/** 空名单 (缺失时的兜底): loaded=false 时生效, 配合拒绝分支使用 */
const EMPTY_DENY: CommandDeny = {
  deniedBasenames: [],
  deniedNetworkBasenames: [],
  deniedDatabaseBasenames: [],
  gitDeniedSubcommands: [],
  gitHardDeniedSubcommands: [],
  gitDeniedFlags: [],
  packageDeniedSubcommands: {},
  interpreterInlineFlags: {},
  dynamicSyntaxMarkers: [],
  dynamicExecTokens: [],
  shellSeparators: ["&&", "||", ";", "|", "\n", "&"],
};

/** 会话工作目录校验 (PI_SCOPE §0 隐患①): 仓库根内且不落受保护源码树 */
export function resolveSessionCwd(policy: ToolPolicy, requested?: string): string {
  const root = policy.repoRoot;
  const cwd = requested && requested.trim() ? (isAbsolute(requested) ? resolve(requested) : resolve(root, requested)) : resolve(root);
  if (!containsPath(root, cwd)) {
    throw new Error(`session cwd outside repo root: ${cwd}`);
  }
  const protectedHit = policy.protectedPaths.find((p) => containsPath(p, cwd));
  if (protectedHit) {
    throw new Error(`session cwd inside protected tree: ${protectedHit}`);
  }
  return cwd;
}

/** target 等于 root 或在 root 之内 */
export function containsPath(root: string, target: string): boolean {
  const rel = relative(resolve(root), resolve(target));
  return rel === "" || (!!rel && !rel.startsWith("..") && !isAbsolute(rel));
}

export interface PathVerdict {
  ok: boolean;
  path: string;
  reason?: string;
}

/** B1: 单个路径入参归属判定 (词法 + realpath 两段) */
export function judgePath(policy: ToolPolicy, sessionCwd: string, raw: string): PathVerdict {
  const abs = isAbsolute(raw) ? resolve(raw) : resolve(sessionCwd, raw);
  if (!policy.loaded) return { ok: false, path: abs, reason: "tool-policy.json 缺失, 路径型工具 fail-closed 拒绝" };
  if (!containsPath(policy.repoRoot, abs)) return { ok: false, path: abs, reason: `越出仓库根 ${policy.repoRoot}` };
  const protectedHit = policy.protectedPaths.find((p) => containsPath(p, abs));
  if (protectedHit) return { ok: false, path: abs, reason: `命中受保护目录 ${protectedHit}` };
  if (!policy.allowedPaths.some((p) => containsPath(p, abs))) {
    return { ok: false, path: abs, reason: `不在 B1 allowlist (${policy.allowedPaths.length} 项) 内` };
  }
  // 符号链接逃逸: 真实路径 (文件或最近已存在祖先) 仍须落在 allowlist 内且不落保护目录
  const real = realpathOrNull(abs) ?? realpathNearestAncestor(abs);
  if (real) {
    const escaped =
      policy.protectedPaths.some((p) => containsPath(realpathOrNull(p) ?? p, real)) ||
      !policy.allowedPaths.some((p) => containsPath(realpathOrNull(p) ?? p, real));
    if (escaped) return { ok: false, path: abs, reason: `符号链接解析后逃逸到 ${real}` };
  }
  return { ok: true, path: abs };
}

function realpathOrNull(target: string): string | null {
  try {
    return realpathSync(target);
  } catch {
    return null;
  }
}

function realpathNearestAncestor(target: string): string | null {
  let cursor = target;
  for (let i = 0; i < 12; i += 1) {
    const parent = dirname(cursor);
    if (parent === cursor) break;
    const real = realpathOrNull(parent);
    if (real) return resolve(real, relative(parent, cursor));
    cursor = parent;
  }
  return null;
}

/** 按 shell 分段符切段 (引号内不分段), 与 Python 侧 _split_on_separators 同语义 */
export function splitSegments(command: string, separators: string[]): string[] {
  const parts: string[] = [];
  let buf = "";
  let quote: string | null = null;
  for (let i = 0; i < command.length; i += 1) {
    const ch = command[i] as string;
    if (quote) {
      buf += ch;
      if (ch === quote) quote = null;
      continue;
    }
    if (ch === "'" || ch === '"') {
      quote = ch;
      buf += ch;
      continue;
    }
    const two = command.slice(i, i + 2);
    if (separators.includes(two)) {
      parts.push(buf);
      buf = "";
      i += 1;
      continue;
    }
    if (separators.includes(ch)) {
      parts.push(buf);
      buf = "";
      continue;
    }
    buf += ch;
  }
  parts.push(buf);
  return parts.map((p) => p.trim()).filter(Boolean);
}

/** 极简 shlex: 只处理成对引号, 用于黑名单核对 (不还原转义) */
export function tokenize(segment: string): string[] {
  const tokens: string[] = [];
  let buf = "";
  let quote: string | null = null;
  let started = false;
  for (const ch of segment) {
    if (quote) {
      if (ch === quote) quote = null;
      else buf += ch;
      continue;
    }
    if (ch === "'" || ch === '"') {
      quote = ch;
      started = true;
      continue;
    }
    if (/\s/.test(ch)) {
      if (started || buf) tokens.push(buf);
      buf = "";
      started = false;
      continue;
    }
    buf += ch;
    started = true;
  }
  if (started || buf) tokens.push(buf);
  return tokens;
}

function baseName(exe: string): string {
  return exe.replace(/\\/g, "/").split("/").pop() ?? exe;
}

/** python3.12 → python3 (与 Python 侧 _interp_family 对齐) */
function interpreterFamily(base: string): string {
  const stem = base.split(".")[0] as string;
  return stem === "python" || stem === "python3" ? stem : base;
}

const contains = (list: string[], value: string) => list.includes(value);

/** B2: 整条 shell 命令的拒绝原因; 放行返回 null */
export function denyCommandReason(policy: ToolPolicy, command: string): string | null {
  if (!command.trim()) return null;
  if (!policy.loaded) return "tool-policy.json 缺失, bash 工具 fail-closed 拒绝";
  const deny = policy.commandDeny;
  for (const marker of deny.dynamicSyntaxMarkers) {
    if (command.includes(marker)) return `${marker} 动态语法无法静态解析 (fail-closed)`;
  }
  for (const segment of splitSegments(command, deny.shellSeparators)) {
    const tokens = tokenize(segment);
    if (!tokens.length) continue;
    for (let i = 0; i < tokens.length; i += 1) {
      const tok = tokens[i] as string;
      if (contains(deny.dynamicExecTokens, tok)) return `${tok} 动态执行无法静态解析`;
      if (tok === "." && i === 0) return "dot-source (. file) 动态加载无法静态解析";
    }
    const reason = denyArgvReason(deny, tokens);
    if (reason) return reason;
  }
  return null;
}

/** B2: 单段 argv 的拒绝原因 (名单核对), 放行返回 null */
export function denyArgvReason(deny: CommandDeny, argv: string[]): string | null {
  const base = baseName(argv[0] as string);
  const family = interpreterFamily(base);
  const head = argv.slice(0, 3).join(" ");
  if (contains(deny.deniedBasenames, base)) return `可执行文件 '${base}' 属 B2 黑名单 (删除/覆盖/提权/进程控制): ${head}`;
  if (contains(deny.deniedNetworkBasenames, base)) return `外联工具 '${base}' 被 B2 拒绝: 出网只经后端出站网关 (D1=a): ${head}`;
  if (contains(deny.deniedDatabaseBasenames, base)) return `数据库客户端 '${base}' 被 B2 拒绝: 写库必须经 repo/API: ${head}`;
  if (base === "git") {
    const lowered = argv.slice(1).map((t) => t.toLowerCase());
    const sub = lowered.find((t) => !t.startsWith("-")) ?? "";
    if (contains(deny.gitDeniedSubcommands, sub)) {
      if (contains(deny.gitHardDeniedSubcommands, sub)) return `git ${sub} 属历史/远端破坏性写操作, B2 拒绝`;
      const flag = lowered.find((t) => contains(deny.gitDeniedFlags, t)) ?? "";
      if (flag) return `git ${sub} 携带 ${flag} 强制作废参数, B2 拒绝`;
    }
  }
  const pkgSubs = deny.packageDeniedSubcommands[base] ?? deny.packageDeniedSubcommands[family];
  if (pkgSubs) {
    const sub = (argv.slice(1).find((t) => !t.startsWith("-")) ?? "").toLowerCase();
    if (contains(pkgSubs, sub)) return `${base} ${sub} 改变运行环境 (包安装/卸载), B2 拒绝`;
  }
  const inlineFlags = deny.interpreterInlineFlags[base] ?? deny.interpreterInlineFlags[family];
  if (inlineFlags) {
    const hit = argv.slice(1).find((t) => contains(inlineFlags, t)) ?? "";
    if (hit) return `${base} ${hit} 内联代码绕过 argv 静态分析, B2 拒绝`;
  }
  return null;
}

// --------------------------------------------------------------------------
// B4: 审计 + 快照
// --------------------------------------------------------------------------

interface FileSummary {
  exists: boolean;
  sha256?: string;
  bytes?: number;
}

function summarize(path: string, maxBytes: number): { summary: FileSummary; content?: Buffer; oversize?: boolean } {
  if (!existsSync(path)) return { summary: { exists: false } };
  let size = 0;
  try {
    size = statSync(path).size;
  } catch {
    return { summary: { exists: true } };
  }
  try {
    const buf = readFileSync(path);
    const sha256 = createHash("sha256").update(buf).digest("hex");
    if (size > maxBytes) return { summary: { exists: true, sha256, bytes: size }, oversize: true };
    return { summary: { exists: true, sha256, bytes: size }, content: buf };
  } catch {
    return { summary: { exists: true, bytes: size }, oversize: false };
  }
}

export interface GuardContext {
  sessionId: string;
  role: string;
  cwd: string;
}

interface PendingCall {
  toolName: string;
  target?: string;
  before?: FileSummary;
  snapshotFile?: string;
  oversize?: boolean;
  startedAt: number;
}

/** 从工具入参提取需要 B1 校验的路径 (返回空数组 = 无路径入参) */
export function pathArguments(toolName: string, input: Record<string, unknown>): string[] {
  if (toolName === "read" || toolName === "write" || toolName === "edit") {
    return typeof input.path === "string" ? [input.path] : [];
  }
  if (toolName === "ls" || toolName === "grep" || toolName === "find") {
    // path 缺省 = 会话 cwd (已被 resolveSessionCwd 校验过), 显式给出才需判定
    return typeof input.path === "string" ? [input.path] : [];
  }
  return [];
}

export interface ToolGuard {
  beforeCall(event: ToolCallEvent): ToolCallEventResult | undefined;
  afterCall(event: ToolResultEvent): void;
}

export function createToolGuard(policy: ToolPolicy, ctx: GuardContext): ToolGuard {
  const pending = new Map<string, PendingCall>();
  const audit = (record: Record<string, unknown>) => appendAudit(policy.auditLog, { session: ctx.sessionId, role: ctx.role, ...record });

  return {
    beforeCall(event) {
      const input = (event.input ?? {}) as Record<string, unknown>;
      const startedAt = Date.now();
      // bash: 先过 B2 名单, 再落审计 (命令摘要, 不含输出内容)
      if (event.toolName === "bash") {
        const command = typeof input.command === "string" ? input.command : "";
        const reason = denyCommandReason(policy, command);
        audit({
          action: "agent_engine.tool.call",
          tool: "bash",
          toolCallId: event.toolCallId,
          cwd: ctx.cwd,
          command: command.slice(0, 200),
          decision: reason ? "block" : "allow",
          ...(reason ? { reason } : {}),
        });
        if (reason) return { block: true, reason: `B2 命令黑名单: ${reason}` };
        pending.set(event.toolCallId, { toolName: "bash", startedAt });
        return undefined;
      }
      const targets = pathArguments(event.toolName, input);
      if (!targets.length) {
        // 非路径型工具 (含 builtin_fetch 等自定义工具): 只记审计, 边界由各自白名单负责
        audit({
          action: "agent_engine.tool.call",
          tool: event.toolName,
          toolCallId: event.toolCallId,
          cwd: ctx.cwd,
          decision: "allow",
          note: "no-path-argument",
        });
        pending.set(event.toolCallId, { toolName: event.toolName, startedAt });
        return undefined;
      }
      for (const raw of targets) {
        const verdict = judgePath(policy, ctx.cwd, raw);
        if (!verdict.ok) {
          audit({
            action: "agent_engine.tool.call",
            tool: event.toolName,
            toolCallId: event.toolCallId,
            cwd: ctx.cwd,
            target: raw,
            decision: "block",
            reason: verdict.reason,
          });
          return { block: true, reason: `B1 目录边界: ${verdict.reason}` };
        }
      }
      const first = targets[0] as string;
      const resolved = judgePath(policy, ctx.cwd, first).path as string;
      const isWrite = event.toolName === "write" || event.toolName === "edit";
      const rec: PendingCall = { toolName: event.toolName, target: resolved, startedAt };
      if (isWrite) {
        const snap = summarize(resolved, policy.snapshotMaxBytes);
        rec.before = snap.summary;
        rec.oversize = snap.oversize;
        if (snap.content && snap.summary.exists) rec.snapshotFile = writeSnapshot(policy, event.toolCallId, resolved, snap.content);
      }
      audit({
        action: "agent_engine.tool.call",
        tool: event.toolName,
        toolCallId: event.toolCallId,
        cwd: ctx.cwd,
        target: resolved,
        decision: "allow",
        ...(isWrite && rec.before ? { before: rec.before, ...(rec.snapshotFile ? { snapshotFile: rec.snapshotFile } : {}) } : {}),
        ...(rec.oversize ? { snapshotSkipped: `oversize > ${policy.snapshotMaxBytes}B` } : {}),
      });
      pending.set(event.toolCallId, rec);
      return undefined;
    },

    afterCall(event) {
      const rec = pending.get(event.toolCallId);
      if (!rec) return;
      pending.delete(event.toolCallId);
      const record: Record<string, unknown> = {
        action: "agent_engine.tool.result",
        tool: event.toolName,
        toolCallId: event.toolCallId,
        ok: !event.isError,
        durationMs: Date.now() - rec.startedAt,
      };
      if (rec.target) {
        const after = summarize(rec.target, policy.snapshotMaxBytes).summary;
        record.target = rec.target;
        record.after = after;
        record.changed = !!rec.before && (rec.before.sha256 ?? "") !== (after.sha256 ?? "");
        if (rec.snapshotFile) record.snapshotFile = rec.snapshotFile;
      }
      audit(record);
    },
  };
}

/** 快照落盘: <snapshotsDir>/<YYYY-MM-DD>/<toolCallId>.before — 完整原内容, 可直接覆盖还原 */
function writeSnapshot(policy: ToolPolicy, toolCallId: string, target: string, content: Buffer): string | undefined {
  const safeId = toolCallId.replace(/[^A-Za-z0-9._-]/g, "_").slice(0, 80);
  const dir = resolve(policy.snapshotsDir, new Date().toISOString().slice(0, 10));
  const file = resolve(dir, `${safeId}.before`);
  try {
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    writeFileSync(file, content, { mode: 0o600 });
    writeFileSync(`${file}.json`, JSON.stringify({ target, bytes: content.length, ts: new Date().toISOString() }, null, 2) + "\n", { mode: 0o600 });
    return file;
  } catch {
    return undefined;
  }
}

/** 审计写入: 与后端 outbound.append_audit / builtins.auditFetch 同通道同口径 (仅元数据) */
export function appendAudit(auditPath: string, record: Record<string, unknown>): void {
  const line = JSON.stringify({ ts: new Date().toISOString(), ...record });
  try {
    mkdirSync(dirname(auditPath), { recursive: true, mode: 0o700 });
    appendFileSync(auditPath, `${line}\n`, { mode: 0o600 });
  } catch {
    // 审计失败不阻断工具执行 (出站网关侧仍有自身审计), 与 builtins.ts 一致
  }
}

/** 读取策略文件; 缺失/损坏 → loaded:false 的 fail-closed 策略 */
export function loadToolPolicy(path: string, repoRoot: string): ToolPolicy {
  const fallback: ToolPolicy = {
    version: 0,
    repoRoot,
    allowedPaths: [],
    protectedPaths: [`${repoRoot}/backend`, `${repoRoot}/agent-engine`],
    sessionsDir: "",
    auditLog: "",
    snapshotsDir: "",
    snapshotMaxBytes: 0,
    commandDeny: EMPTY_DENY,
    loaded: false,
  };
  try {
    const raw = JSON.parse(readFileSync(path, "utf8")) as Partial<ToolPolicy> & { commandDeny?: CommandDeny };
    return {
      ...fallback,
      ...raw,
      repoRoot: raw.repoRoot ?? repoRoot,
      allowedPaths: Array.isArray(raw.allowedPaths) ? raw.allowedPaths : [],
      protectedPaths: Array.isArray(raw.protectedPaths) ? raw.protectedPaths : fallback.protectedPaths,
      commandDeny: { ...EMPTY_DENY, ...(raw.commandDeny ?? {}) },
      snapshotMaxBytes: raw.snapshotMaxBytes ?? 0,
      auditLog: raw.auditLog ?? "",
      snapshotsDir: raw.snapshotsDir ?? "",
      loaded: true,
    };
  } catch {
    return fallback;
  }
}

/** 内联 extension: 由 runtime.ts 注入 DefaultResourceLoader({extensionFactories}) */
export function guardExtension(policy: ToolPolicy, ctx: GuardContext): InlineExtension {
  return {
    name: "hotspot-tool-guard",
    factory: (pi: ExtensionAPI) => {
      const guard = createToolGuard(policy, ctx);
      pi.on("tool_call", (event) => guard.beforeCall(event));
      pi.on("tool_result", (event) => guard.afterCall(event));
    },
  };
}
