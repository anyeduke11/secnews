import { existsSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { SessionManager } from "@earendil-works/pi-coding-agent";
import { describe, expect, it } from "vitest";
import { readPersistedEvents, SessionStore } from "../src/sessionStore.js";

describe("JSONL 持久化", () => {
  it("SDK 缓冲语义: 仅 appendCustomEntry 不落盘, 首个 message flush 才创建文件", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "agent-engine-sessions-"));
    const manager = SessionManager.create(sessionsDir, sessionsDir);
    manager.appendCustomEntry("hotspot.session", { role: "analyst" });

    // 缓冲态: 预期路径可取 (位于重定向目录), 但文件未创建 — B2 hello 实测误诊的根源
    const pending = manager.getSessionFile();
    expect(pending).toBeDefined();
    expect(pending!.startsWith(sessionsDir)).toBe(true);
    expect(existsSync(pending!)).toBe(false);

    // 首个 message 触发 flush: header + custom entry + message 完整落盘可回放
    manager.appendMessage({ role: "user", content: "hello", timestamp: Date.now() });
    const sessionFile = manager.getSessionFile()!;
    expect(existsSync(sessionFile)).toBe(true);

    // 断言 header / custom / message 三类条目都在 (注释不虚于断言)
    const raw = readFileSync(sessionFile, "utf8");
    const types = raw
      .split("\n")
      .filter((line) => line.trim())
      .map((line) => (JSON.parse(line) as { type: string }).type);
    expect(types).toContain("session");
    expect(types).toContain("custom");
    expect(types).toContain("message");

    const events = readPersistedEvents(sessionFile);
    expect(events).toHaveLength(1);
  });

  it("SessionManager 目录重定向到 tmp，事件可从 JSONL 回读", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "agent-engine-sessions-"));
    const manager = SessionManager.create(sessionsDir, sessionsDir);
    manager.appendCustomEntry("hotspot.session", { role: "analyst" });
    manager.appendMessage({ role: "user", content: "hello", timestamp: Date.now() });

    const sessionFile = manager.getSessionFile();
    expect(sessionFile).toBeDefined();
    expect(sessionFile!.startsWith(sessionsDir)).toBe(true);
    expect(existsSync(sessionFile!)).toBe(true);

    const events = readPersistedEvents(sessionFile!);
    expect(events).toHaveLength(1);
    expect(events[0]).toMatchObject({ seq: 1, type: "message_end" });
    expect((events[0]!.payload as { message: { role: string } }).message.role).toBe("user");
  });

  it("SessionManager.open 续接既有 JSONL: 上下文可读回 (session_key 多轮的地基)", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "agent-engine-sessions-"));
    const manager = SessionManager.create(sessionsDir, sessionsDir);
    manager.appendCustomEntry("hotspot.session", { role: "analyst" });
    manager.appendMessage({ role: "user", content: "第一轮: CVE-2024-1234", timestamp: Date.now() });
    // AssistantMessage 契约要求 content 为 block 数组 + api/provider/model/usage/stopReason
    // (D-1 CI typecheck 门补齐时发现, DEV-0510)
    manager.appendMessage({
      role: "assistant",
      content: [{ type: "text", text: "已记录" }],
      api: "openai-completions",
      provider: "openai",
      model: "test-model",
      usage: {
        input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0,
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 },
      },
      stopReason: "stop",
      timestamp: Date.now(),
    });
    const sessionFile = manager.getSessionFile()!;
    const firstSessionId = manager.getSessionId();

    // 重建 (进程重启 / 内存态丢失) 后按文件续接: 同一 session id, 历史消息在 LLM 上下文里
    const reopened = SessionManager.open(sessionFile, sessionsDir, sessionsDir);
    expect(reopened.getSessionId()).toBe(firstSessionId);
    const context = reopened.buildSessionContext() as { messages: { role: string; content: unknown }[] };
    const texts = JSON.stringify(context.messages);
    expect(texts).toContain("CVE-2024-1234");
    expect(texts).toContain("已记录");

    // 续接后追加消息仍落同一文件 (多轮累积)
    reopened.appendMessage({ role: "user", content: "第二轮: 影响面", timestamp: Date.now() });
    expect(readFileSync(sessionFile, "utf8")).toContain("第二轮: 影响面");
  });

  it("内存事件为空时 SessionStore 回读持久化文件", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "agent-engine-sessions-"));
    const manager = SessionManager.create(sessionsDir, sessionsDir);
    manager.appendMessage({ role: "user", content: "persisted", timestamp: Date.now() });

    const store = new SessionStore();
    store.create({ id: "s-1", role: "analyst" });
    store.setSessionFile("s-1", manager.getSessionFile());

    expect(store.eventsFor("s-1")).toHaveLength(1);
    expect(store.eventsFor("unknown")).toEqual([]);
  });

  it("内存事件优先，不回读文件", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "agent-engine-sessions-"));
    const manager = SessionManager.create(sessionsDir, sessionsDir);
    manager.appendMessage({ role: "user", content: "persisted", timestamp: Date.now() });

    const store = new SessionStore();
    store.create({ id: "s-2", role: "analyst" });
    store.setSessionFile("s-2", manager.getSessionFile());
    store.appendEvent("s-2", "agent_start", {});

    const events = store.eventsFor("s-2");
    expect(events).toHaveLength(1);
    expect(events[0]).toMatchObject({ seq: 1, type: "agent_start" });
  });
});

describe("工具事件别名", () => {
  it("SDK 实名 tool_execution_* 映射为服务契约 tool_call/tool_result, 并保留原始名", async () => {
    const { toSessionEvent } = await import("../src/types.js");

    expect(toSessionEvent("tool_execution_start", { toolCallId: "c1", toolName: "read" })).toEqual({
      type: "tool_call",
      payload: { toolCallId: "c1", toolName: "read", rawType: "tool_execution_start" },
    });
    expect(toSessionEvent("tool_execution_update", { toolCallId: "c1", partialResult: "x" })).toEqual({
      type: "tool_call_update",
      payload: { toolCallId: "c1", partialResult: "x", rawType: "tool_execution_update" },
    });
    // 非对象 payload 也要能被承载, 不能静默丢事件
    expect(toSessionEvent("tool_execution_end", "done")).toEqual({
      type: "tool_result",
      payload: { rawType: "tool_execution_end", data: "done" },
    });
  });
});

describe("未知事件类型", () => {
  it("保留原始事件名，type 记为 unknown", async () => {
    const { toSessionEvent } = await import("../src/types.js");
    expect(toSessionEvent("agent_start", { a: 1 })).toEqual({ type: "agent_start", payload: { a: 1 } });
    expect(toSessionEvent("brand_new_event", { b: 2 })).toEqual({
      type: "unknown",
      payload: { rawType: "brand_new_event", data: { b: 2 } },
    });
  });
});