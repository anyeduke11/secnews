import {
  createAgentSession,
  DefaultResourceLoader,
  SessionManager,
  type AgentSession,
} from "@earendil-works/pi-coding-agent";
import { toSessionEvent } from "./types.js";

export interface RuntimeEvent {
  type: string;
  payload: unknown;
}

/**
 * HTTP 层只依赖这个接口，测试可注入 fake runtime，
 * 不触网、不消耗 token、不需要模型凭据。
 */
export interface AgentRuntime {
  createSession(input: { role: string; cwd: string }): Promise<{ id: string; sessionFile?: string }>;
  prompt(sessionId: string, text: string, onEvent: (event: RuntimeEvent) => void): Promise<void>;
  getSessionFile(sessionId: string): string | undefined;
  deleteSession(sessionId: string): Promise<void>;
  disposeAll(): Promise<void>;
}

/** role 通过 appendSystemPrompt 注入，不改写 SDK 自带的基础系统提示（工具说明保留） */
export function roleSystemPrompt(role: string): string {
  return `当前会话角色为「${role}」。请始终以该角色身份作答，保持简洁、可执行。`;
}

export interface SdkAgentRuntimeOptions {
  sessionsDir: string;
  /** pi agentDir (models.json / settings.json / auth.json); D1=a: 模型经本机出站网关 */
  agentDir: string;
  /** 工具白名单; 未配置时不传, 沿用 SDK 默认工具集 */
  tools?: string[];
}

export class SdkAgentRuntime implements AgentRuntime {
  private readonly sessions = new Map<string, AgentSession>();

  constructor(private readonly options: SdkAgentRuntimeOptions) {}

  async createSession(input: { role: string; cwd: string }): Promise<{ id: string; sessionFile?: string }> {
    // SessionManager.create 的第二个参数把 JSONL 重定向到指定目录 (1.6.0 起实测有效, 1.7.0 维持)。
    // 落盘时机为 SDK 缓冲语义: appendCustomEntry 仅入缓冲, 首个 message 条目 (prompt 回合) 才 flush 创建文件;
    // 创建瞬间即返回预期路径 (文件尚未落盘), flush 后路径不变 —— 即路径不以 flush 后回读为准。
    const sessionManager = SessionManager.create(input.cwd, this.options.sessionsDir);
    // role 作为会话元信息写入 JSONL (随首个 message flush 一并落盘)
    sessionManager.appendCustomEntry("hotspot.session", { role: input.role });

    const resourceLoader = new DefaultResourceLoader({
      cwd: input.cwd,
      agentDir: this.options.agentDir,
      appendSystemPrompt: [roleSystemPrompt(input.role)],
    });
    await resourceLoader.reload();

    const { session } = await createAgentSession({
      cwd: input.cwd,
      agentDir: this.options.agentDir,
      sessionManager,
      resourceLoader,
      // tools 只在显式配置白名单时传入; 空数组会禁用 MCP 工具, 与 "未配置" 不等价
      ...(this.options.tools && this.options.tools.length > 0 ? { tools: this.options.tools } : {}),
    });
    this.sessions.set(session.sessionId, session);
    return { id: session.sessionId, sessionFile: this.getSessionFile(session.sessionId) };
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