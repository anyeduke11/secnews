/**
 * builtin_fetch — 受控只读取数工具 (V0.8.11 B1 / R3)。
 *
 * 三重闸 (缺一即拒, 且不发请求):
 *   ① 端点白名单: 只认后端声明的 registry (`AGENT_ENGINE_TOOL_REGISTRY` 指向的 JSON),
 *      登记即强制 GET-only —— 非 GET 条目在装载时被丢弃, 写方法不可能进白名单;
 *      registry 缺失 / 损坏 / 空表 → 零端点 = 拒绝一切取数 (fail-closed)。
 *   ② INTERNAL_HOSTS: 目标 host 只允许回环 (127.0.0.1 / localhost / ::1), 外部地址不可达;
 *      重定向用 manual, 3xx 直接判失败, 不给跳外网的机会。
 *   ③ 响应 ≤ MAX_FETCH_BYTES (64KB), 超出截断并标注 truncated。
 *
 * 审计: 与出站网关同一 JSONL 通道 (默认 data/agent-engine/gateway-audit.jsonl),
 * 只落端点/主机/状态/字节数/截断标志, 不落响应原文 (GW-4 纪律)。
 */
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { defineTool, type ToolDefinition } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

export const TOOL_NAME = "builtin_fetch";
export const REGISTRY_ENV = "AGENT_ENGINE_TOOL_REGISTRY";
export const BACKEND_BASE_URL_ENV = "AGENT_ENGINE_BACKEND_BASE_URL";
export const AUDIT_LOG_ENV = "AGENT_ENGINE_AUDIT_LOG";
export const DEFAULT_BACKEND_BASE_URL = "http://127.0.0.1:8000";
/** R3: 只允许回环 —— 白名单之外的主机名一律拒绝 */
export const INTERNAL_HOSTS: ReadonlySet<string> = new Set(["127.0.0.1", "localhost", "::1"]);
/** R3: 单次取数响应上限 */
export const MAX_FETCH_BYTES = 64 * 1024;
export const DEFAULT_TIMEOUT_MS = 10_000;

export interface ToolEndpoint {
  id: string;
  method: string;
  path: string;
  description?: string;
  /** 允许透传的 query 参数名; 未声明的参数一律丢弃 */
  params?: string[];
}

export interface FetchOptions {
  baseUrl: string;
  timeoutMs?: number;
  /** B-4: 后端 API token; 非空时以 Authorization Bearer 附带 (空 = 后端关闭态不带) */
  token?: string;
}

export interface FetchOutcome {
  ok: boolean;
  endpoint: string;
  host: string;
  path: string;
  status: number;
  bytes: number;
  truncated: boolean;
  text: string;
  error?: string;
}

export type FetchImpl = (input: string, init?: RequestInit) => Promise<Response>;

/** 默认审计文件: <repo>/data/agent-engine/gateway-audit.jsonl (与后端 outbound 同路径) */
export function defaultAuditLog(): string {
  return fileURLToPath(new URL("../../data/agent-engine/gateway-audit.jsonl", import.meta.url));
}

function toEndpoint(raw: unknown): ToolEndpoint | null {
  if (typeof raw !== "object" || raw === null) return null;
  const v = raw as Record<string, unknown>;
  if (typeof v.id !== "string" || !v.id.trim()) return null;
  if (typeof v.path !== "string" || !v.path.startsWith("/")) return null;
  const method = typeof v.method === "string" ? v.method.toUpperCase() : "";
  // 登记即强制 GET-only: 任何非 GET 条目不进白名单 (写方法无法通过 registry 放开)
  if (method !== "GET") return null;
  const params = Array.isArray(v.params)
    ? v.params.filter((p): p is string => typeof p === "string" && Boolean(p.trim()))
    : undefined;
  return {
    id: v.id.trim(),
    method: "GET",
    path: v.path,
    ...(typeof v.description === "string" ? { description: v.description } : {}),
    ...(params && params.length ? { params } : {}),
  };
}

/**
 * 装载端点白名单。文件缺失 / JSON 非法 / 结构不符 → 空表 (fail-closed: 无可取端点)。
 * 同 id 后登记者胜出, 保证 registry 是端点的唯一真相源。
 */
export function loadRegistry(env: NodeJS.ProcessEnv = process.env): ToolEndpoint[] {
  const file = (env[REGISTRY_ENV] ?? "").trim();
  if (!file) return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return [];
  }
  const list = Array.isArray(parsed)
    ? parsed
    : Array.isArray((parsed as { endpoints?: unknown })?.endpoints)
      ? ((parsed as { endpoints: unknown[] }).endpoints)
      : [];
  const byId = new Map<string, ToolEndpoint>();
  for (const item of list) {
    const ep = toEndpoint(item);
    if (ep) byId.set(ep.id, ep);
  }
  return [...byId.values()];
}

export function resolveEndpoint(registry: readonly ToolEndpoint[], id: string): ToolEndpoint | undefined {
  return registry.find((e) => e.id === id);
}

/** 一致性自检: 白名单里出现非 GET 即装载逻辑被绕过, 立即抛错而不是放行 */
export function assertNoWriteEndpoint(registry: readonly ToolEndpoint[]): void {
  const bad = registry.filter((e) => e.method !== "GET").map((e) => e.id);
  if (bad.length) throw new Error(`registry contains non-GET endpoints: ${bad.join(", ")}`);
}

/** 只拼白名单内声明过的参数名; 值统一 encode, 空白/undefined 丢弃 */
export function buildQuery(endpoint: ToolEndpoint, params?: Record<string, unknown>): string {
  const allowed = new Set(endpoint.params ?? []);
  const pairs: string[] = [];
  for (const [key, value] of Object.entries(params ?? {})) {
    if (!allowed.has(key) || value === undefined || value === null) continue;
    pairs.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
  }
  return pairs.length ? `?${pairs.join("&")}` : "";
}

function refuse(endpoint: string, host: string, path: string, error: string): FetchOutcome {
  return { ok: false, endpoint, host, path, status: 0, bytes: 0, truncated: false, text: "", error };
}

/**
 * 白名单取数核心 (与 SDK 工具壳解耦, 便于单测注入 fetchImpl)。
 * 任何校验失败都以 ok=false + error 返回, 不抛异常、不发请求。
 */
export async function performFetch(
  registry: readonly ToolEndpoint[],
  options: FetchOptions,
  endpointId: string,
  params?: Record<string, unknown>,
  fetchImpl: FetchImpl = (input, init) => globalThis.fetch(input, init),
): Promise<FetchOutcome> {
  const endpoint = resolveEndpoint(registry, endpointId);
  let base: URL;
  try {
    base = new URL(options.baseUrl || DEFAULT_BACKEND_BASE_URL);
  } catch {
    return refuse(endpointId, "", "", `invalid base url: ${options.baseUrl}`);
  }
  if (!endpoint) {
    return refuse(endpointId, base.hostname, "", `endpoint "${endpointId}" not in whitelist`);
  }
  if (endpoint.method !== "GET") {
    return refuse(endpointId, base.hostname, endpoint.path, `endpoint "${endpointId}" is not read-only`);
  }
  if (base.protocol !== "http:" && base.protocol !== "https:") {
    return refuse(endpointId, base.hostname, endpoint.path, `unsupported protocol ${base.protocol}`);
  }
  if (!INTERNAL_HOSTS.has(base.hostname)) {
    return refuse(endpointId, base.hostname, endpoint.path, `host "${base.hostname}" is not internal`);
  }

  const url = new URL(endpoint.path, base);
  const query = buildQuery(endpoint, params);
  const finalUrl = `${url.origin}${url.pathname}${query}`;
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;

  try {
    const resp = await fetchImpl(finalUrl, {
      method: "GET",
      redirect: "manual",
      signal: AbortSignal.timeout(timeoutMs),
      headers: {
        accept: "application/json, text/plain;q=0.9",
        ...(options.token ? { authorization: `Bearer ${options.token}` } : {}),
      },
    });
    // 3xx 不跟随: 重定向目标不受白名单/回环约束, 一律判失败
    if (resp.status >= 300) {
      return { ...refuse(endpointId, url.hostname, endpoint.path, `redirect ${resp.status} not followed`), status: resp.status };
    }
    const reader = resp.body?.getReader();
    if (!reader) {
      return { ok: true, endpoint: endpointId, host: url.hostname, path: endpoint.path, status: resp.status, bytes: 0, truncated: false, text: "" };
    }
    const decoder = new TextDecoder();
    const chunks: string[] = [];
    let bytes = 0;
    let truncated = false;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes >= MAX_FETCH_BYTES) {
        const room = Math.max(0, MAX_FETCH_BYTES - (bytes - value.byteLength));
        chunks.push(decoder.decode(value.subarray(0, room), { stream: false }));
        truncated = true;
        await reader.cancel().catch(() => undefined);
        break;
      }
      chunks.push(decoder.decode(value, { stream: true }));
    }
    if (!truncated) chunks.push(decoder.decode());
    return {
      ok: resp.ok,
      endpoint: endpointId,
      host: url.hostname,
      path: endpoint.path,
      status: resp.status,
      bytes,
      truncated,
      text: chunks.join(""),
      ...(resp.ok ? {} : { error: `HTTP ${resp.status}` }),
    };
  } catch (err) {
    return refuse(endpointId, url.hostname, endpoint.path, `fetch failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

/** 审计行: 只落元数据, 响应内容不进审计 (GW-4 口径) */
export function auditFetch(outcome: FetchOutcome, auditPath: string = defaultAuditLog()): void {
  const line = JSON.stringify({
    ts: new Date().toISOString(),
    action: "agent_engine.tool.fetch",
    endpoint: outcome.endpoint,
    host: outcome.host,
    path: outcome.path,
    status: outcome.status,
    bytes: outcome.bytes,
    truncated: outcome.truncated,
    ok: outcome.ok,
    ...(outcome.error ? { error: outcome.error } : {}),
  });
  try {
    mkdirSync(dirname(auditPath), { recursive: true, mode: 0o700 });
    appendFileSync(auditPath, `${line}\n`, { mode: 0o600 });
  } catch {
    // 审计不可写不阻断取数本身; 出站网关侧仍有自身审计
  }
}

const fetchParams = Type.Object({
  endpoint: Type.String({ description: "白名单端点 id (见 tools-registry.json)" }),
  params: Type.Optional(
    Type.Record(Type.String(), Type.Union([Type.String(), Type.Number(), Type.Boolean()]), {
      description: "query 参数 (仅端点声明过的参数名生效)",
    }),
  ),
});

/** 组装 builtin_fetch 工具定义; registry 为空时不应注册 (调用方保证 fail-closed) */
export function createBuiltinFetchTool(
  registry: readonly ToolEndpoint[],
  options: FetchOptions,
  auditPath: string = defaultAuditLog(),
): ToolDefinition {
  const ids = registry.map((e) => e.id);
  return defineTool({
    name: TOOL_NAME,
    label: "读取内部端点",
    description: `只读取数工具。仅可访问后端声明的 GET 白名单端点 (${ids.join(", ") || "无"}), 回环地址限定, 响应上限 64KB。`,
    parameters: fetchParams,
    async execute(_toolCallId, args) {
      const outcome = await performFetch(registry, options, args.endpoint, args.params as Record<string, unknown> | undefined);
      auditFetch(outcome, auditPath);
      const text = outcome.ok
        ? outcome.text + (outcome.truncated ? "\n\n[truncated: 响应超过 64KB]" : "")
        : `[拒绝取数] ${outcome.error}`;
      return {
        content: [{ type: "text", text }],
        details: {
          endpoint: outcome.endpoint,
          path: outcome.path,
          status: outcome.status,
          bytes: outcome.bytes,
          truncated: outcome.truncated,
          ok: outcome.ok,
          ...(outcome.error ? { error: outcome.error } : {}),
        },
      };
    },
  });
}
