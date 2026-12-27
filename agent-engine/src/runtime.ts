import { existsSync } from "node:fs";
import { isAbsolute, relative, resolve, sep } from "node:path";
import {
  createAgentSession,
  DefaultResourceLoader,
  SessionManager,
  type AgentSession,
  type ToolDefinition,
} from "@earendil-works/pi-coding-agent";
import { HttpError } from "./guard.js";
import { guardExtension, resolveSessionCwd, type GuardContext, type ToolPolicy } from "./toolguard.js";
import { toSessionEvent } from "./types.js";

export interface RuntimeEvent {
  type: string;
  payload: unknown;
}

export interface CreateSessionInput {
  role: string;
  /** 会话工作目录: 省略时由 toolPolicy.repoRoot 决定 (B1/§0 隐患①: 不再回落 process.cwd) */
  cwd?: string;
  /** 既有会话 JSONL 路径: 命中则续接上下文 (session_key 多轮 / 崩溃重建) */
  sessionFile?: string;
  /** 后端组装的系统提示词 (AE_SYSTEM_PREFIX + skill 正文), 追加在 role 提示之后 */
  systemPrompt?: string;
  /**
   * 按会话收窄工具白名单 (v0.11.0 卡 A): 必须是引擎级 `tools` 的子集; 越权 → 400。
   * 省略 = 沿用引擎级白名单 (旧调用语义不变); `[]` = 本会话零工具 (纯文本提取等场景)。
   */
  tools?: string[];
}

export interface CreatedSession {
  id: string;
  sessionFile?: string;
  /** true = 续接既有 JSONL; false = 新建 */
  resumed: boolean;
  /** 本会话实际装配的工具名 (引擎级白名单按会话收窄后的结果) */
  tools?: string[];
}

/**
 * HTTP 层只依赖这个接口，测试可注入 fake runtime，
 * 不触网、不消耗 token、不需要模型凭据。
 */
export interface AgentRuntime {
  createSession(input: CreateSessionInput): Promise<CreatedSession>;
  prompt(sessionId: string, text: string, onEvent: (event: RuntimeEvent) => void): Promise<void>;
  getSessionFile(sessionId: string): string | undefined;
  deleteSession(sessionId: string): Promise<void>;
  disposeAll(): Promise<void>;
}

/**
 * 续接路径校验 (纯函数, 便于单测): 必须落在 sessionsDir 内且文件已落盘。
 * 越界 → 400; 不存在 → 400 (索引声称有文件却没有 = 状态不一致, 不静默降级)。
 */
export function assertResumable(sessionsDir: string, sessionFile: string): string {
  const dir = resolve(sessionsDir);
  const target = isAbsolute(sessionFile) ? resolve(sessionFile) : resolve(dir, sessionFile);
  const rel = relative(dir, target);
  if (!rel || rel.startsWith("..") || isAbsolute(rel)) {
    throw new HttpError(400, "session file outside sessions dir");
  }
  if (!existsSync(target)) {
    throw new HttpError(400, `session file not found: ${target.split(sep).pop() ?? target}`);
  }
  return target;
}

/** 会话 cwd 解析: B1 校验失败按 400 返回 (客户端传了非法 cwd 是调用方错误, 不是引擎故障) */
function sessionCwdOr400(policy: ToolPolicy, requested?: string): string {
  try {
    return resolveSessionCwd(policy, requested);
  } catch (err) {
    throw new HttpError(400, err instanceof Error ? err.message : String(err));
  }
}

/** role 通过 appendSystemPrompt 注入，不改写 SDK 自带的基础系统提示（工具说明保留） */
export function roleSystemPrompt(role: string): string {
  return `当前会话角色为「${role}」。请始终以该角色身份作答，保持简洁、可执行。`;
}

/**
 * 按会话工具装配 (v0.11.0 卡 A): 会话声明的 tools 只能**收窄**引擎级白名单。
 *
 * - `requested === undefined` → 原样返回引擎级白名单 (旧调用语义不变);
 * - `requested` 含引擎级白名单以外的名字 → 400 (不静默放宽: 会话不能借参数绕过
 *   `AGENT_ENGINE_TOOLS` 的 fail-closed 白名单);
 * - 返回去重保序后的子集; `[]` = 本会话零工具 (SDK `tools: []` → 请求体不含 tools,
 *   走 ai_hub 无工具通道)。
 */
export function resolveSessionTools(
  engineTools: readonly string[],
  requested: readonly string[] | undefined,
): string[] {
  if (requested === undefined) return [...engineTools];
  const allowed = new Set(engineTools);
  const unknown = [...new Set(requested)].filter((name) => !allowed.has(name));
  if (unknown.length > 0) {
    throw new HttpError(
      400,
      `session tools not allowed by engine whitelist: ${unknown.join(", ")}`,
    );
  }
  return [...new Set(requested)];
}

export interface SdkAgentRuntimeOptions {
  sessionsDir: string;
  /** pi agentDir (models.json / settings.json / auth.json); D1=a: 模型经本机出站网关 */
  agentDir: string;
  /** 工具白名单; 未配置视为 `[]` = 不暴露任何工具 (fail-closed) */
  tools?: string[];
  /** 网关自定义工具 (如 builtin_fetch); 仅在 tools 白名单显式点名时才随会话注册 */
  customTools?: ToolDefinition[];
  /** B1~B4 工具边界策略 (backend/agent_engine/agentdir.py 物化); 未注入 = 不挂 guard */
  toolPolicy?: ToolPolicy;
}

export class SdkAgentRuntime implements AgentRuntime {
  private readonly sessions = new Map<string, AgentSession>();

  constructor(private readonly options: SdkAgentRuntimeOptions) {}

  async createSession(input: CreateSessionInput): Promise<CreatedSession> {
    // v0.11.0 卡 A: 按会话工具装配 — 会话只能收窄引擎级白名单 (越权 400, 先于任何资源创建)
    const allowed = resolveSessionTools(this.options.tools ?? [], input.tools);
    const policy = this.options.toolPolicy;
    // B1/§0 隐患①: 会话 cwd 由策略锚定 (缺省 = repoRoot), 越界或落在源码树 → 400
    const cwd = policy ? sessionCwdOr400(policy, input.cwd) : (input.cwd?.trim() ? input.cwd : process.cwd());
    const systemPrompt = input.systemPrompt?.trim();
    const guardCtx: GuardContext = { sessionId: "", role: input.role, cwd };
    const resourceLoader = new DefaultResourceLoader({
      cwd,
      agentDir: this.options.agentDir,
      // role 提示在前, 后端组装的 AE_SYSTEM_PREFIX + skill 正文在后 (SDK 基础提示不动)
      appendSystemPrompt: [roleSystemPrompt(input.role), ...(systemPrompt ? [systemPrompt] : [])],
      // B1~B4: 内联 extension 在 tool_call 前拦截 (越界路径 / 黑名单命令), 并落审计与快照
      ...(policy ? { extensionFactories: [guardExtension(policy, guardCtx)] } : {}),
    });
    await resourceLoader.reload();

    let sessionManager: SessionManager;
    let resumed = false;
    if (input.sessionFile) {
      // 续接既有 JSONL: 上下文由文件重建, 不重复写 hotspot.session 元信息
      const target = assertResumable(this.options.sessionsDir, input.sessionFile);
      sessionManager = SessionManager.open(target, this.options.sessionsDir, cwd);
      resumed = true;
    } else {
      // SessionManager.create 的第二个参数把 JSONL 重定向到指定目录 (1.6.0 起实测有效, 1.7.0 维持)。
      // 落盘时机为 SDK 缓冲语义: appendCustomEntry 仅入缓冲, 首个 message 条目 (prompt 回合) 才 flush 创建文件;
      // 创建瞬间即返回预期路径 (文件尚未落盘), flush 后路径不变 —— 即路径不以 flush 后回读为准。
      sessionManager = SessionManager.create(cwd, this.options.sessionsDir);
      // role 作为会话元信息写入 JSONL (随首个 message flush 一并落盘)
      sessionManager.appendCustomEntry("hotspot.session", { role: input.role });
    }

    const customTools = (this.options.customTools ?? []).filter((t) => allowed.includes(t.name));
    const { session } = await createAgentSession({
      cwd,
      agentDir: this.options.agentDir,
      sessionManager,
      resourceLoader,
      // tools 恒传 (fail-closed): 空数组 = 不暴露任何工具; 显式白名单才放开
      tools: allowed,
      // 自定义工具同样受 tools 白名单约束: 未被点名 (含 tools=[] 默认态) 则一个都不注册
      ...(customTools.length ? { customTools } : {}),
    });
    // guard 的审计需要 sessionId, 而它只在会话建好后已知; ctx 按引用注入故此处赋值即刻生效
    guardCtx.sessionId = session.sessionId;
    this.sessions.set(session.sessionId, session);
    return {
      id: session.sessionId,
      sessionFile: this.getSessionFile(session.sessionId),
      resumed,
      // 本会话实际激活 (向模型声明) 的工具名 — 已按引擎级白名单 ∩ 已注册工具求交
      tools: session.getActiveToolNames(),
    };
  }

  async prompt(sessionId: string, text: string, onEvent: (event: RuntimeEvent) => void): Promise<void> {
    const session = this.sessions.get(sessionId);
    if (!session) throw new Error(`unknown session ${sessionId}`);
    const unsubscribe = session.subscribe((event) => {
      const { type, ...rest } = event;
      onEvent(toSessionEvent(type, rest));
    });
    try {
      // AgentSession.prompt 在整轮 agent 运行结束后才 resolve（不阻塞 HTTP，由调用方异步处理）
      await session.prompt(text);
    } finally {
      unsubscribe();
    }
  }

  getSessionFile(sessionId: string): string | undefined {
    const session = this.sessions.get(sessionId);
    if (!session) return undefined;
    return session.sessionFile ?? session.sessionManager.getSessionFile();
  }

  async deleteSession(sessionId: string): Promise<void> {
    const session = this.sessions.get(sessionId);
    if (!session) return;
    session.dispose();
    this.sessions.delete(sessionId);
  }

  async disposeAll(): Promise<void> {
    for (const session of this.sessions.values()) session.dispose();
    this.sessions.clear();
  }
}