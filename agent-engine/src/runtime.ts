import {
  createAgentSession,
  DefaultResourceLoader,
  getAgentDir,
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
}

export class SdkAgentRuntime implements AgentRuntime {
  private readonly sessions = new Map<string, AgentSession>();

  constructor(private readonly options: SdkAgentRuntimeOptions) {}

  async createSession(input: { role: string; cwd: string }): Promise<{ id: string; sessionFile?: string }> {
    // SessionManager.create 的第二个参数可把 JSONL 从 ~/.pi/agent/sessions/ 重定向到指定目录
    const sessionManager = SessionManager.create(input.cwd, this.options.sessionsDir);
    // role 作为会话元信息写入 JSONL（appendCustomEntry 会立即创建文件）
    sessionManager.appendCustomEntry("hotspot.session", { role: input.role });

    const resourceLoader = new DefaultResourceLoader({
      cwd: input.cwd,
      agentDir: getAgentDir(),
      appendSystemPrompt: [roleSystemPrompt(input.role)],
    });
    await resourceLoader.reload();

    const { session } = await createAgentSession({
      cwd: input.cwd,
      sessionManager,
      resourceLoader,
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