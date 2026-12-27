import { createServer as createHttpServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import { HttpError, isAuthorized, readJsonBody } from "./guard.js";
import type { AgentRuntime } from "./runtime.js";
import type { SessionStore } from "./sessionStore.js";

export interface ServerDeps {
  runtime: AgentRuntime;
  store: SessionStore;
  token: string;
  version: string;
  sdkVersion: string;
}

const SESSION_ID_PATH = /^\/v1\/sessions\/([^/]+)$/;
const PROMPT_PATH = /^\/v1\/sessions\/([^/]+)\/prompt$/;
/** 后端组装的系统提示词上限 (AE_SYSTEM_PREFIX + skill 正文); 超限 400 而非截断, 不静默 */
const MAX_SYSTEM_PROMPT_CHARS = 32_000;

/** 构造 HTTP 服务但不 listen，便于测试直接拿到 server 实例 */
export function createServer(deps: ServerDeps): Server {
  return createHttpServer((req, res) => {
    handle(deps, req, res).catch((err: unknown) => {
      if (res.headersSent) {
        res.end();
        return;
      }
      sendError(res, err);
    });
  });
}

async function handle(deps: ServerDeps, req: IncomingMessage, res: ServerResponse): Promise<void> {
  const { store, runtime } = deps;
  const path = new URL(req.url ?? "/", "http://127.0.0.1").pathname;

  // /health 免鉴权
  if (req.method === "GET" && path === "/health") {
    sendJson(res, 200, {
      status: "ok",
      version: deps.version,
      sessions: store.size(),
      sdkVersion: deps.sdkVersion,
    });
    return;
  }

  // 其余端点一律先鉴权（含未知路径），不匹配 401
  if (!isAuthorized(req.headers.authorization, deps.token)) {
    throw new HttpError(401, "unauthorized");
  }

  if (path === "/v1/sessions") {
    if (req.method === "POST") {
      const body = await readJsonBody(req);
      const input = asObject(body, "body");
      const role = asNonEmptyString(input.role, "role");
      // cwd 缺省交给 runtime 按 toolPolicy.repoRoot 锚定 (§0 隐患①: 原先回落 process.cwd()
      // = 引擎自身源码树); 显式传入仍要求非空, 越界由 runtime 以 400 拒绝
      const cwd = input.cwd === undefined ? undefined : asNonEmptyString(input.cwd, "cwd");
      // session: 既有 JSONL 路径 → 续接上下文; systemPrompt: 后端组装的前缀 + skill 正文
      const sessionFile = input.session === undefined ? undefined : asNonEmptyString(input.session, "session");
      const systemPrompt = input.systemPrompt === undefined ? undefined : asSystemPrompt(input.systemPrompt);
      // v0.11.0 卡 A: 按会话工具装配 (省略 = 引擎级白名单; [] = 零工具; 越权由 runtime 400)
      const tools = input.tools === undefined ? undefined : asStringArray(input.tools, "tools");
      const created = await runtime.createSession({ role, cwd, sessionFile, systemPrompt, tools });
      const record = store.create({ id: created.id, role });
      store.setSessionFile(created.id, created.sessionFile);
      sendJson(res, 201, {
        ...sessionView(record),
        resumed: created.resumed,
        ...(created.tools ? { tools: created.tools } : {}),
      });
      return;
    }
    if (req.method === "GET") {
      sendJson(res, 200, { sessions: store.list().map(sessionView) });
      return;
    }
    throw new HttpError(404, "not found");
  }

  const promptMatch = PROMPT_PATH.exec(path);
  if (promptMatch && req.method === "POST") {
    const id = promptMatch[1] as string;
    const record = requireSession(store, id);
    if (record.status === "running") {
      throw new HttpError(409, `session ${id} already has a running prompt`);
    }
    const body = await readJsonBody(req);
    const text = asNonEmptyString(asObject(body, "body").text, "text");

    store.setStatus(id, "running");
    sendJson(res, 202, { status: "running" });

    // SDK 在重试耗尽时仍让 prompt resolve，需按 auto_retry_end 的 success 判定终态
    let retryFailed = false;
    void runtime
      .prompt(id, text, (event) => {
        store.appendEvent(id, event.type, event.payload);
        if (event.type === "auto_retry_end" && isRetryFailure(event.payload)) retryFailed = true;
      })
      .then(() => {
        store.setSessionFile(id, runtime.getSessionFile(id));
        if (store.get(id)) store.setStatus(id, retryFailed ? "error" : "idle");
      })
      .catch((err: unknown) => {
        if (!store.get(id)) return;
        store.appendEvent(id, "error", { message: errorMessage(err) });
        store.setStatus(id, "error");
      });
    return;
  }

  const sessionMatch = SESSION_ID_PATH.exec(path);
  if (sessionMatch) {
    const id = sessionMatch[1] as string;
    if (req.method === "GET") {
      const record = requireSession(store, id);
      store.setSessionFile(id, runtime.getSessionFile(id));
      sendJson(res, 200, {
        ...sessionView(record),
        events: store.eventsFor(id),
      });
      return;
    }
    if (req.method === "DELETE") {
      const record = requireSession(store, id);
      if (record.status === "running") {
        throw new HttpError(409, `session ${id} is running and cannot be deleted`);
      }
      await runtime.deleteSession(id);
      store.remove(id);
      res.writeHead(204);
      res.end();
      return;
    }
    throw new HttpError(404, "not found");
  }

  throw new HttpError(404, "not found");
}

function sessionView(record: {
  id: string;
  role: string;
  createdAt: number;
  status: string;
  sessionFile?: string;
}) {
  return {
    id: record.id,
    role: record.role,
    createdAt: new Date(record.createdAt).toISOString(),
    status: record.status,
    // SDK 语义: SessionManager.create 即在 newSession 时确定 JSONL 路径, 故创建即返回预期路径;
    // 但文件本身在首个 message 条目 (prompt 回合) flush 后才创建 — 路径存在 ≠ 文件已落盘
    ...(record.sessionFile ? { sessionFile: record.sessionFile } : {}),
  };
}

function requireSession(store: SessionStore, id: string) {
  const record = store.get(id);
  if (!record) throw new HttpError(404, `session ${id} not found`);
  return record;
}

function asObject(value: unknown, field: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new HttpError(400, `${field} must be a JSON object`);
  }
  return value as Record<string, unknown>;
}

function asNonEmptyString(value: unknown, field: string): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new HttpError(400, `${field} must be a non-empty string`);
  }
  return value;
}

/** 字符串数组字段 (允许空数组); 非数组或含非字符串项 → 400 (不静默丢弃) */
function asStringArray(value: unknown, field: string): string[] {
  if (!Array.isArray(value)) {
    throw new HttpError(400, `${field} must be an array of strings`);
  }
  return value.map((item, index) => asNonEmptyString(item, `${field}[${index}]`));
}

function asSystemPrompt(value: unknown): string {
  if (typeof value !== "string" || !value.trim()) {
    throw new HttpError(400, "systemPrompt must be a non-empty string");
  }
  if (value.length > MAX_SYSTEM_PROMPT_CHARS) {
    throw new HttpError(400, `systemPrompt exceeds ${MAX_SYSTEM_PROMPT_CHARS} chars`);
  }
  return value;
}

function isRetryFailure(payload: unknown): boolean {
  return typeof payload === "object" && payload !== null && (payload as { success?: unknown }).success === false;
}

function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err);
}

function sendJson(res: ServerResponse, status: number, body: unknown): void {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "content-length": Buffer.byteLength(payload),
  });
  res.end(payload);
}

function sendError(res: ServerResponse, err: unknown): void {
  const status = err instanceof HttpError ? err.status : 500;
  const payload = JSON.stringify({ detail: { message: errorMessage(err) } });
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "content-length": Buffer.byteLength(payload),
  });
  res.end(payload);
}