/**
 * 按会话工具装配 (v0.11.0 卡 A — 「不需要工具的会话不装工具」)。
 *
 * 钉住根因链上的四点 (docs/v0.11.0/ROOT_CAUSE_AND_CANDIDATE_REVIEW_2026-12-27.md §1.1):
 * 1. 引擎级白名单 (AGENT_ENGINE_TOOLS) 下的会话默认装配工具; 会话声明 `tools: []` 后,
 *    pi SDK 发往网关的请求体 **不含 tools 键** → 走 ai_hub 无工具流式通道 (pi 可用),
 *    不再撞「工具回合白名单 provider ∩ route_gate 放行集 = 空集」;
 * 2. 缺省 `tools` 仍装配引擎级白名单 (旧调用语义不变, 带工具的会话不受影响);
 * 3. 会话 tools 只能收窄不能越权: 不在引擎级白名单里的名字 → 400 (不静默放宽);
 * 4. 从带工具的旧转录续接 (resume) 且声明 `tools: []` 时, 请求体同样无 tools 键。
 *
 * 用真实 SdkAgentRuntime + 本机 stub provider 跑离线 (不触网/不耗 token)。
 */
import { createServer as createHttpServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { HttpError } from "../src/guard.js";
import { resolveSessionTools, SdkAgentRuntime } from "../src/runtime.js";

const openServers: Server[] = [];
afterEach(() => {
  for (const server of openServers.splice(0)) server.close();
});

interface StubProvider {
  url: string;
  /** 每次 /chat/completions 收到的原始 JSON body */
  bodies: Array<Record<string, unknown>>;
}

async function startStubProvider(): Promise<StubProvider> {
  const bodies: Array<Record<string, unknown>> = [];
  const server = createHttpServer((req, res) => {
    let raw = "";
    req.on("data", (chunk: Buffer) => (raw += chunk));
    req.on("end", () => {
      try {
        bodies.push(JSON.parse(raw) as Record<string, unknown>);
      } catch {
        bodies.push({ __unparsed: raw.slice(0, 200) });
      }
      res.writeHead(200, { "content-type": "text/event-stream" });
      const frame = (delta: Record<string, unknown>, finish: string | null) =>
        `data: ${JSON.stringify({
          id: "stub-1",
          object: "chat.completion.chunk",
          created: 1,
          model: "stub-model",
          choices: [{ index: 0, delta, finish_reason: finish }],
        })}\n\n`;
      res.write(frame({ role: "assistant", content: '{"summary":"ok","confidence":0.9}' }, null));
      res.write(frame({}, "stop"));
      res.write("data: [DONE]\n\n");
      res.end();
    });
  });
  openServers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;
  return { url: `http://127.0.0.1:${port}/v1`, bodies };
}

function makeDirs(url: string): { base: string; agentDir: string; sessionsDir: string } {
  const base = mkdtempSync(join(tmpdir(), "ae-session-tools-"));
  const agentDir = join(base, "agent");
  const sessionsDir = join(base, "sessions");
  mkdirSync(agentDir, { recursive: true });
  mkdirSync(sessionsDir, { recursive: true });
  writeFileSync(
    join(agentDir, "models.json"),
    JSON.stringify({
      providers: {
        hotspot: {
          name: "stub",
          baseUrl: url,
          api: "openai-completions",
          apiKey: "loopback",
          models: [{ id: "stub-model", name: "stub-model", contextWindow: 128000, maxTokens: 8192 }],
        },
      },
    }),
  );
  writeFileSync(
    join(agentDir, "settings.json"),
    JSON.stringify({ defaultProvider: "hotspot", defaultModel: "stub-model" }),
  );
  writeFileSync(join(agentDir, "auth.json"), "{}");
  writeFileSync(join(agentDir, "models-store.json"), "{}");
  return { base, agentDir, sessionsDir };
}

/** 从 OpenAI 兼容请求体里取工具名 (兼容 {function:{name}} 与裸 name) */
function toolNames(body: Record<string, unknown> | undefined): string[] | undefined {
  const tools = body?.tools as Array<{ function?: { name?: string }; name?: string }> | undefined;
  if (tools === undefined) return undefined;
  return tools.map((t) => t.function?.name ?? t.name ?? "?");
}

async function runTurn(
  rt: SdkAgentRuntime,
  input: { role: string; systemPrompt?: string; sessionFile?: string; tools?: string[] },
  cwd: string,
): Promise<{ id: string; sessionFile?: string; tools?: string[]; resumed: boolean }> {
  const created = await rt.createSession({ cwd, ...input });
  await rt.prompt(created.id, "## 待提炼资讯\n标题: x\n摘要: y", () => {});
  return created;
}

const ENGINE_TOOLS = ["read", "bash", "edit"];

describe("resolveSessionTools — 按会话工具装配 (纯函数)", () => {
  it("未指定 tools → 沿用引擎级白名单 (旧调用语义不变)", () => {
    expect(resolveSessionTools(ENGINE_TOOLS, undefined)).toEqual(ENGINE_TOOLS);
  });

  it("tools: [] → 本会话零工具", () => {
    expect(resolveSessionTools(ENGINE_TOOLS, [])).toEqual([]);
  });

  it("白名单子集 → 按子集装配 (去重保序)", () => {
    expect(resolveSessionTools(ENGINE_TOOLS, ["read", "read"])).toEqual(["read"]);
  });

  it("越权 (不在引擎级白名单里) → HttpError 400, 不静默放宽", () => {
    let err: unknown;
    try {
      resolveSessionTools(ENGINE_TOOLS, ["read", "write"]);
    } catch (e) {
      err = e;
    }
    expect(err).toBeInstanceOf(HttpError);
    expect((err as HttpError).status).toBe(400);
    expect((err as HttpError).message).toContain("write");
  });

  it("引擎级白名单为空时只允许零工具", () => {
    expect(resolveSessionTools([], [])).toEqual([]);
    expect(() => resolveSessionTools([], ["read"])).toThrowError(HttpError);
  });
});

describe("SdkAgentRuntime 按会话工具装配 — 请求体实证", () => {
  it("tools: [] → 请求体不含 tools 键 (无工具回合成交, 不走白名单工具 provider)", async () => {
    const provider = await startStubProvider();
    const { base, agentDir, sessionsDir } = makeDirs(provider.url);
    const rt = new SdkAgentRuntime({ sessionsDir, agentDir, tools: ENGINE_TOOLS });

    const created = await runTurn(rt, { role: "intel", systemPrompt: "只输出 JSON", tools: [] }, base);
    expect(created.tools).toEqual([]);
    expect(provider.bodies).toHaveLength(1);
    expect("tools" in provider.bodies[0]!).toBe(false);
    await rt.disposeAll();
  }, 20_000);

  it("缺省 tools → 请求体仍带引擎级白名单工具 (带工具的会话行为不变)", async () => {
    const provider = await startStubProvider();
    const { base, agentDir, sessionsDir } = makeDirs(provider.url);
    const rt = new SdkAgentRuntime({ sessionsDir, agentDir, tools: ENGINE_TOOLS });

    const created = await runTurn(rt, { role: "analyst" }, base);
    expect(created.tools).toEqual(ENGINE_TOOLS);
    expect(provider.bodies).toHaveLength(1);
    expect(toolNames(provider.bodies[0])).toEqual(ENGINE_TOOLS);
    await rt.disposeAll();
  }, 20_000);

  it("续接带工具的旧转录 + tools: [] → 请求体不含 tools (SDK 自动发 toolsRemoved)", async () => {
    const provider = await startStubProvider();
    const { base, agentDir, sessionsDir } = makeDirs(provider.url);
    const rt = new SdkAgentRuntime({ sessionsDir, agentDir, tools: ENGINE_TOOLS });

    const first = await runTurn(rt, { role: "intel" }, base);
    expect(toolNames(provider.bodies[0])).toEqual(ENGINE_TOOLS);
    expect(first.sessionFile).toBeDefined();
    await rt.disposeAll();

    const rt2 = new SdkAgentRuntime({ sessionsDir, agentDir, tools: ENGINE_TOOLS });
    const resumed = await runTurn(
      rt2,
      { role: "intel", sessionFile: first.sessionFile, tools: [] },
      base,
    );
    expect(resumed.resumed).toBe(true);
    expect(provider.bodies).toHaveLength(2);
    expect("tools" in provider.bodies[1]!).toBe(false);
    await rt2.disposeAll();
  }, 20_000);

  it("会话 tools 越权 → createSession 抛 HttpError 400 (不创建会话)", async () => {
    const provider = await startStubProvider();
    const { base, agentDir, sessionsDir } = makeDirs(provider.url);
    const rt = new SdkAgentRuntime({ sessionsDir, agentDir, tools: ENGINE_TOOLS });

    await expect(
      rt.createSession({ role: "intel", cwd: base, tools: ["write"] }),
    ).rejects.toMatchObject({ status: 400 });
    expect(provider.bodies).toHaveLength(0);
    await rt.disposeAll();
  }, 20_000);
});
