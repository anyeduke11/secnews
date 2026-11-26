import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { SessionManager } from "@earendil-works/pi-coding-agent";
import { describe, expect, it } from "vitest";
import { readPersistedEvents, SessionStore } from "../src/sessionStore.js";

describe("JSONL 持久化", () => {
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