/** 会话生命周期状态：running 期间拒绝重复 prompt 与删除 */
export type SessionStatus = "idle" | "running" | "error";

/** 统一事件结构，seq 为单个会话内的自增序号 */
export interface SessionEvent {
  seq: number;
  ts: number;
  type: string;
  payload: unknown;
}

const KNOWN_EVENT_TYPES = new Set([
  "agent_start",
  "turn_start",
  "message_start",
  "message_end",
  "message_update",
  "turn_end",
  "agent_end",
  "agent_settled",
  "auto_retry_start",
  "auto_retry_end",
  "error",
]);

/**
 * 把 SDK 事件映射为服务事件。
 * 未知类型不丢弃：统一 type 记为 "unknown"，原始事件名放进 payload.rawType。
 */
export function toSessionEvent(type: string, payload: unknown): { type: string; payload: unknown } {
  if (KNOWN_EVENT_TYPES.has(type)) {
    return { type, payload };
  }
  return { type: "unknown", payload: { rawType: type, data: payload } };
}