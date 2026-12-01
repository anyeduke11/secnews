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
import { toSessionEvent } from "./types.js";

export interface RuntimeEvent {
  type: string;
  payload: unknown;
}

export interface CreateSessionInput {
  role: string;
  cwd: string;
  /** 既有会话 JSONL 路径: 命中则续接上下文 (session_key 多轮 / 崩溃重建) */
  sessionFile?: string;
  /** 后端组装的系统提示词 (AE_SYSTEM_PREFIX + skill 正文), 追加在 role 提示之后 */
  systemPrompt?: string;
}

export interface CreatedSession {
  id: string;
  sessionFile?: string;
  /** true = 续接既有 JSONL; false = 新建 */
  resumed: boolean;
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

/** role 通过 appendSystemPrompt 注入，不改写 SDK 自带的基础系统提示（工具说明保留） */
export function roleSystemPrompt(role: string): string {
  return `当前会话角色为「${role}」。请始终以该角色身份作答，保持简洁、可执行。`;
}

export interface SdkAgentRuntimeOptions {
  sessionsDir: string;
  /** pi agentDir (models.json / settings.json / auth.json); D1=a: 模型经本机出站网关 */
  agentDir: string;
  /** 工具白名单; 未配置视为 `[]` = 不暴露任何工具 (fail-closed) */
  tools?: string[];
  /** 网关自定义工具 (如 builtin_fetch); 仅在 tools 白名单显式点名时才随会话注册 */
  customTools?: ToolDefinition[];
}

export class SdkAgentRuntime implements AgentRuntime {
  private readonly sessions = new Map<string, AgentSession>();

  constructor(private readonly options: SdkAgentRuntimeOptions) {}

  async createSession(input: CreateSessionInput): Promise<CreatedSession> {
    const systemPrompt = input.systemPrompt?.trim();
    const resourceLoader = new DefaultResourceLoader({
      cwd: input.cwd,
      agentDir: this.options.agentDir,
      // role 提示在前, 后端组装的 AE_SYSTEM_PREFIX + skill 正文在后 (SDK 基础提示不动)
      appendSystemPrompt: [roleSystemPrompt(input.role), ...(systemPrompt ? [systemPrompt] : [])],
    });
    await resourceLoader.reload();

    let sessionManager: SessionManager;
    let resumed = false;
    if (input.sessionFile) {
      // 续接既有 JSONL: 上下文由文件重建, 不重复写 hotspot.session 元信息
      const target = assertResumable(this.options.sessionsDir, input.sessionFile);
      sessionManager = SessionManager.open(target, this.options.sessionsDir, input.cwd);
      resumed = true;
    } else {
      // SessionManager.create 的第二个参数把 JSONL 重定向到指定目录 (1.6.0 起实测有效, 1.7.0 维持)。
      // 落盘时机为 SDK 缓冲语义: appendCustomEntry 仅入缓冲, 首个 message 条目 (prompt 回合) 才 flush 创建文件;
      // 创建瞬间即返回预期路径 (文件尚未落盘), flush 后路径不变 —— 即路径不以 flush 后回读为准。
      sessionManager = SessionManager.create(input.cwd, this.options.sessionsDir);
      // role 作为会话元信息写入 JSONL (随首个 message flush 一并落盘)
      sessionManager.appendCustomEntry("hotspot.session", { role: input.role });
    }

    const allowed = this.options.tools ?? [];
    const customTools = (this.options.customTools ?? []).filter((t) => allowed.includes(t.name));
    const { session } = await createAgentSession({
      cwd: input.cwd,
      agentDir: this.options.agentDir,
      sessionManager,
      resourceLoader,
      // tools 恒传 (fail-closed): 空数组 = 不暴露任何工具; 显式白名单才放开
      tools: allowed,
      // 自定义工具同样受 tools 白名单约束: 未被点名 (含 tools=[] 默认态) 则一个都不注册
      ...(customTools.length ? { customTools } : {}),
    });
    this.sessions.set(session.sessionId, session);
    return { id: session.sessionId, sessionFile: this.getSessionFile(session.sessionId), resumed };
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