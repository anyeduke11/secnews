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
  "tool_execution_start",
  "tool_execution_update",
  "tool_execution_end",
  "error",
]);

/**
 * PI SDK 真实工具事件名 → 服务契约事件名。
 * SDK 1.7.0 只发 `tool_execution_*`，计划文档写的是 `tool_call`/`tool_result`；
 * 在此做一次显式桥接，避免上游契约与 SDK 实现各改一处后静默漂移。
 */
const TOOL_EVENT_ALIASES: Record<string, string> = {
  tool_execution_start: "tool_call",
  tool_execution_update: "tool_call_update",
  tool_execution_end: "tool_result",
};

/**
 * 把 SDK 事件映射为服务事件。
 * 工具事件按 TOOL_EVENT_ALIASES 改名，原始名保留在 payload.rawType（可追溯）；
 * 未知类型不丢弃：统一 type 记为 "unknown"，原始事件名放进 payload.rawType。
 */
export function toSessionEvent(type: string, payload: unknown): { type: string; payload: unknown } {
  const alias = TOOL_EVENT_ALIASES[type];
  if (alias) {
    const isPlainObject = typeof payload === "object" && payload !== null && !Array.isArray(payload);
    return {
      type: alias,
      payload: isPlainObject ? { ...payload, rawType: type } : { rawType: type, data: payload },
    };
  }
  if (KNOWN_EVENT_TYPES.has(type)) {
    return { type, payload };
  }
  return { type: "unknown", payload: { rawType: type, data: payload } };
}