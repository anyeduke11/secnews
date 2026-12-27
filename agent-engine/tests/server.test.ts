import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { afterEach, describe, expect, it } from "vitest";
import type { AgentRuntime, CreateSessionInput, CreatedSession, RuntimeEvent } from "../src/runtime.js";
import { createServer as createEngineServer } from "../src/server.js";
import { SessionStore } from "../src/sessionStore.js";

const TOKEN = "test-token";

/** fake runtime：prompt 挂起直到 finish()，用来验证 running 状态与 409 */
class FakeRuntime implements AgentRuntime {
  private readonly pending = new Map<string, (retryFailed: boolean) => void>();
  private counter = 0;

  /** 记录 createSession 入参, 用于断言 session/systemPrompt 透传 */
  readonly inputs: CreateSessionInput[] = [];

  async createSession(input: CreateSessionInput): Promise<CreatedSession> {
    this.counter += 1;
    this.inputs.push(input);
    const id = `fake-${this.counter}-${input.role}`;
    // 对齐生产语义: SessionManager.create 即确定 JSONL 路径, 创建即返回 (文件尚未落盘)
    // 续接语义: sessionFile 命中既有 JSONL 时沿用该文件, resumed=true
    return {
      id,
      sessionFile: input.sessionFile ?? this.fileOf(id),
      resumed: Boolean(input.sessionFile),
      tools: input.tools ?? ["read", "bash"],
    };
  }

  private fileOf(id: string): string {
    return `/tmp/sessions/${id}.jsonl`;
  }

  prompt(sessionId: string, text: string, onEvent: (event: RuntimeEvent) => void): Promise<void> {
    onEvent({ type: "agent_start", payload: {} });
    onEvent({ type: "message_end", payload: { message: { role: "user", content: text } } });
    return new Promise<void>((resolve) => {
      this.pending.set(sessionId, (retryFailed) => {
        if (retryFailed) {
          onEvent({ type: "auto_retry_end", payload: { success: false, attempt: 3, finalError: "boom" } });
        }
        onEvent({ type: "agent_end", payload: { messages: [], willRetry: false } });
        onEvent({ type: "agent_settled", payload: { aborted: false } });
        resolve();
      });
    });
  }

  getSessionFile(sessionId?: string): string | undefined {
    return sessionId ? this.fileOf(sessionId) : undefined;
  }

  async deleteSession(): Promise<void> {}

  async disposeAll(): Promise<void> {}

  finish(sessionId: string): void {
    this.pending.get(sessionId)?.(false);
    this.pending.delete(sessionId);
  }

  /** 模拟 SDK 重试耗尽：auto_retry_end success:false 后 prompt 正常 resolve */
  finishWithRetryFailure(sessionId: string): void {
    const done = this.pending.get(sessionId);
    if (!done) throw new Error(`session ${sessionId} is not running`);
    done(true);
    this.pending.delete(sessionId);
  }
}

interface Harness {
  runtime: FakeRuntime;
  server: ReturnType<typeof createServer>;
  base: string;
}

const openServers: Array<ReturnType<typeof createServer>> = [];

async function startHarness(): Promise<Harness> {
  const runtime = new FakeRuntime();
  const server = createEngineServer({
    runtime,
    store: new SessionStore(),
    token: TOKEN,
    version: "0.1.0-test",
    sdkVersion: "1.6.0",
  });
  openServers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;
  return { runtime, server, base: `http://127.0.0.1:${port}` };
}

function auth(extra: Record<string, string> = {}): Record<string, string> {
  return { authorization: `Bearer ${TOKEN}`, ...extra };
}

async function call(base: string, path: string, init?: RequestInit) {
  const res = await fetch(base + path, init);
  const text = await res.text();
  return { status: res.status, body: text ? JSON.parse(text) : undefined };
}

async function waitForStatus(base: string, id: string, status: string): Promise<void> {
  for (let i = 0; i < 100; i += 1) {
    const res = await call(base, `/v1/sessions/${id}`, { headers: auth() });
    if (res.body.status === status) return;
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  throw new Error(`session ${id} did not reach ${status}`);
}

afterEach(() => {
  for (const server of openServers.splice(0)) server.close();
});

describe("鉴权", () => {
  it("/health 免鉴权返回 200 与版本信息", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/health");
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({ status: "ok", version: "0.1.0-test", sessions: 0, sdkVersion: "1.6.0" });
  });

  it("缺少 Authorization 返回 401 且错误体为 {detail:{message}}", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions");
    expect(res.status).toBe(401);
    expect(typeof res.body.detail.message).toBe("string");
  });

  it("token 错误返回 401", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions", { headers: { authorization: "Bearer wrong" } });
    expect(res.status).toBe(401);
  });
});

describe("会话端点", () => {
  it("创建 / 列表 / 详情主路径", async () => {
    const { base } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    expect(created.status).toBe(201);
    expect(created.body).toMatchObject({ role: "analyst", status: "idle" });
    expect(Number.isNaN(Date.parse(created.body.createdAt))).toBe(false);

    const list = await call(base, "/v1/sessions", { headers: auth() });
    expect(list.status).toBe(200);
    expect(list.body.sessions).toHaveLength(1);
    expect(list.body.sessions[0].id).toBe(created.body.id);

    const detail = await call(base, `/v1/sessions/${created.body.id}`, { headers: auth() });
    expect(detail.status).toBe(200);
    expect(detail.body).toMatchObject({ id: created.body.id, role: "analyst", status: "idle", events: [] });
  });

  it("prompt 返回 202，运行中重复 prompt 与删除均为 409", async () => {
    const { base, runtime } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    const id = created.body.id as string;

    const prompt = await call(base, `/v1/sessions/${id}/prompt`, {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ text: "hello" }),
    });
    expect(prompt.status).toBe(202);
    expect(prompt.body).toEqual({ status: "running" });

    const duplicate = await call(base, `/v1/sessions/${id}/prompt`, {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ text: "again" }),
    });
    expect(duplicate.status).toBe(409);

    const del = await call(base, `/v1/sessions/${id}`, { method: "DELETE", headers: auth() });
    expect(del.status).toBe(409);

    runtime.finish(id);
    await waitForStatus(base, id, "idle");
  });

  it("事件在运行结束后可回读，删除空闲会话返回 204", async () => {
    const { base, runtime } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    const id = created.body.id as string;

    await call(base, `/v1/sessions/${id}/prompt`, {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ text: "hello" }),
    });
    runtime.finish(id);
    await waitForStatus(base, id, "idle");

    const detail = await call(base, `/v1/sessions/${id}`, { headers: auth() });
    const types = detail.body.events.map((event: { type: string }) => event.type);
    expect(types).toContain("agent_start");
    expect(types).toContain("message_end");
    expect(types).toContain("agent_end");
    expect(types).toContain("agent_settled");
    expect(detail.body.events.map((event: { seq: number }) => event.seq)).toEqual([1, 2, 3, 4]);

    const del = await call(base, `/v1/sessions/${id}`, { method: "DELETE", headers: auth() });
    expect(del.status).toBe(204);

    const gone = await call(base, `/v1/sessions/${id}`, { headers: auth() });
    expect(gone.status).toBe(404);
  });

  it("SDK 重试耗尽（auto_retry_end success:false）后状态为 error 且事件保留", async () => {
    const { base, runtime } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    const id = created.body.id as string;

    await call(base, `/v1/sessions/${id}/prompt`, {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ text: "hello" }),
    });
    runtime.finishWithRetryFailure(id);
    await waitForStatus(base, id, "error");

    const detail = await call(base, `/v1/sessions/${id}`, { headers: auth() });
    const retryEnd = detail.body.events.find((event: { type: string }) => event.type === "auto_retry_end");
    expect(retryEnd?.payload).toMatchObject({ success: false });
  });

  it("重复使用 token 创建的会话可并发存在，health 统计会话数", async () => {
    const { base } = await startHarness();
    for (const role of ["analyst", "engineer"]) {
      await call(base, "/v1/sessions", {
        method: "POST",
        headers: auth({ "content-type": "application/json" }),
        body: JSON.stringify({ role }),
      });
    }
    const health = await call(base, "/health");
    expect(health.body.sessions).toBe(2);
  });

  it("sessionFile 透传：创建即返回预期路径（文件在首个 prompt 后才创建），列表/详情一致", async () => {
    const { base } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    expect(created.status).toBe(201);
    // 生产语义: SessionManager.create 即确定路径, 故 201 响应一定带 sessionFile
    expect(created.body.sessionFile).toBe(`/tmp/sessions/${created.body.id}.jsonl`);

    const list = await call(base, "/v1/sessions", { headers: auth() });
    expect(list.body.sessions[0].sessionFile).toBe(created.body.sessionFile);

    const detail = await call(base, `/v1/sessions/${created.body.id}`, { headers: auth() });
    expect(detail.body.sessionFile).toBe(created.body.sessionFile);
  });

  it("session 续接透传: body.session → runtime.sessionFile, 响应 resumed=true 且沿用原文件", async () => {
    const { base, runtime } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst", session: "/tmp/sessions/old.jsonl", systemPrompt: "你是情报编辑" }),
    });
    expect(created.status).toBe(201);
    expect(created.body).toMatchObject({ sessionFile: "/tmp/sessions/old.jsonl", resumed: true });
    expect(runtime.inputs[0]).toMatchObject({ role: "analyst", sessionFile: "/tmp/sessions/old.jsonl", systemPrompt: "你是情报编辑" });
  });

  it("不带 session/systemPrompt 的旧调用保持原语义 (resumed=false)", async () => {
    const { base, runtime } = await startHarness();
    const created = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    expect(created.body.resumed).toBe(false);
    expect(runtime.inputs[0].sessionFile).toBeUndefined();
    expect(runtime.inputs[0].systemPrompt).toBeUndefined();
  });

  it("systemPrompt 空白 / 超 32000 字符 → 400 (不静默截断)", async () => {
    const { base } = await startHarness();
    const blank = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst", systemPrompt: "   " }),
    });
    expect(blank.status).toBe(400);

    const huge = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst", systemPrompt: "x".repeat(32_001) }),
    });
    expect(huge.status).toBe(400);
  });

  it("tools 透传: 省略不带字段 (旧语义), [] 原样下发, 响应回显本会话工具", async () => {
    const { base, runtime } = await startHarness();
    const legacy = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "analyst" }),
    });
    expect(legacy.status).toBe(201);
    expect(runtime.inputs[0].tools).toBeUndefined();
    expect(legacy.body.tools).toEqual(["read", "bash"]);

    const off = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "intel", tools: [] }),
    });
    expect(off.status).toBe(201);
    expect(runtime.inputs[1].tools).toEqual([]);
    expect(off.body.tools).toEqual([]);
  });

  it("tools 形状非法 (非数组 / 含空白或非字符串项) → 400", async () => {
    const { base, runtime } = await startHarness();
    for (const bad of ["read", [""], ["   "], [1], [null]]) {
      const res = await call(base, "/v1/sessions", {
        method: "POST",
        headers: auth({ "content-type": "application/json" }),
        body: JSON.stringify({ role: "intel", tools: bad }),
      });
      expect(res.status).toBe(400);
    }
    expect(runtime.inputs).toHaveLength(0);
  });
});

describe("错误与边界", () => {
  it("未知路径返回 404", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/nope", { headers: auth() });
    expect(res.status).toBe(404);
    expect(typeof res.body.detail.message).toBe("string");
  });

  it("未知会话返回 404", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions/missing", { headers: auth() });
    expect(res.status).toBe(404);
  });

  it("非法 JSON 返回 400", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: "{oops",
    });
    expect(res.status).toBe(400);
    expect(typeof res.body.detail.message).toBe("string");
  });

  it("缺少 role 返回 400", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({}),
    });
    expect(res.status).toBe(400);
  });

  it("body 超过 256KB 返回 413", async () => {
    const { base } = await startHarness();
    const res = await call(base, "/v1/sessions", {
      method: "POST",
      headers: auth({ "content-type": "application/json" }),
      body: JSON.stringify({ role: "a", cwd: "x".repeat(300 * 1024) }),
    });
    expect(res.status).toBe(413);
    expect(typeof res.body.detail.message).toBe("string");
  });
});