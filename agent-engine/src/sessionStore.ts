import { existsSync, readFileSync } from "node:fs";
import { parseSessionEntries } from "@earendil-works/pi-coding-agent";
import type { SessionEvent, SessionStatus } from "./types.js";

export interface SessionRecord {
  id: string;
  role: string;
  createdAt: number;
  status: SessionStatus;
  /** SDK SessionManager 产出的 JSONL 文件路径，首个条目落盘后才存在 */
  sessionFile?: string;
  events: SessionEvent[];
}

/**
 * 进程内会话注册表。
 * 事件同时保存在内存；内存为空时（如进程重启后）回读 SDK 的 JSONL 持久化文件。
 */
export class SessionStore {
  private readonly records = new Map<string, SessionRecord>();
  private readonly nextSeq = new Map<string, number>();

  create(input: { id: string; role: string; createdAt?: number }): SessionRecord {
    const record: SessionRecord = {
      id: input.id,
      role: input.role,
      createdAt: input.createdAt ?? Date.now(),
      status: "idle",
      events: [],
    };
    this.records.set(record.id, record);
    this.nextSeq.set(record.id, 1);
    return record;
  }

  get(id: string): SessionRecord | undefined {
    return this.records.get(id);
  }

  list(): SessionRecord[] {
    return [...this.records.values()];
  }

  size(): number {
    return this.records.size;
  }

  remove(id: string): void {
    this.records.delete(id);
    this.nextSeq.delete(id);
  }

  setStatus(id: string, status: SessionStatus): void {
    const record = this.records.get(id);
    if (record) record.status = status;
  }

  setSessionFile(id: string, sessionFile: string | undefined): void {
    const record = this.records.get(id);
    if (record && sessionFile) record.sessionFile = sessionFile;
  }

  appendEvent(id: string, type: string, payload: unknown): SessionEvent | undefined {
    const record = this.records.get(id);
    if (!record) return undefined;
    const seq = this.nextSeq.get(id) ?? 1;
    this.nextSeq.set(id, seq + 1);
    const event: SessionEvent = { seq, ts: Date.now(), type, payload };
    record.events.push(event);
    return event;
  }

  /** 内存事件优先；为空且已落盘时从 JSONL 回读 */
  eventsFor(id: string): SessionEvent[] {
    const record = this.records.get(id);
    if (!record) return [];
    if (record.events.length > 0) return record.events;
    if (!record.sessionFile || !existsSync(record.sessionFile)) return [];
    return readPersistedEvents(record.sessionFile);
  }
}

/**
 * 用 SDK 自带的 parseSessionEntries 解析 JSONL，而不是自造文件格式。
 * 持久化条目只保留消息（message），映射成 message_end 事件用于回读。
 */
export function readPersistedEvents(sessionFile: string): SessionEvent[] {
  const entries = parseSessionEntries(readFileSync(sessionFile, "utf8"));
  const events: SessionEvent[] = [];
  for (const entry of entries) {
    if (entry.type !== "message") continue;
    events.push({
      seq: events.length + 1,
      ts: Date.parse(entry.timestamp) || 0,
      type: "message_end",
      payload: { message: entry.message },
    });
  }
  return events;
}