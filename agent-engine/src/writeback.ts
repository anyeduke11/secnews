/**
 * builtin_act — v0.11.0 FR-9 受控写回工具 (C5, 与 builtin_fetch 的 GET-only 红线平行)。
 *
 * 四重闸 (缺一即拒, 且不发请求):
 *   ① 开关闸: `AGENT_ENGINE_WRITEBACK` 未显式 ="1" → 零写回操作 (fail-closed,
 *      与 AGENT_ENGINE_TOOLS=none 同纪律; 后端 supervisor 关闭态连 env 都不注入)。
 *   ② 白名单闸: 只认后端物化的 write-ops.json (`AGENT_ENGINE_WRITE_OPS`),
 *      装载时逐条过滤 —— 非 POST / 带查询串 / 模板占位不符 → 丢弃; 文件缺失或
 *      损坏 → 空表 (Python 侧 read_write_ops 同规则, 两侧双保险)。
 *   ③ 防注入闸: id 路径段值必须匹配 `^[A-Za-z0-9_-]{1,64}$` 才允许拼路径;
 *      body 只透传 op 声明过的参数名 (未声明一律丢弃, 同 buildQuery 纪律)。
 *   ④ 回环闸: 目标 host 只允许 INTERNAL_HOSTS; 重定向 manual, 3xx 直接判失败。
 *
 * 审计: 与取数同一 JSONL 通道, `kind:"writeback"`; 只落 op/路径/状态/字节数,
 * 不落请求体与响应原文 (GW-4 口径)。
 */
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { dirname } from "node:path";
import { defineTool, type ToolDefinition } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";
import { DEFAULT_BACKEND_BASE_URL, INTERNAL_HOSTS, MAX_FETCH_BYTES, type FetchImpl } from "./builtins.js";

export const WRITE_TOOL_NAME = "builtin_act";
export const WRITEBACK_ENV = "AGENT_ENGINE_WRITEBACK";
export const WRITE_OPS_ENV = "AGENT_ENGINE_WRITE_OPS";
export const DEFAULT_WRITE_TIMEOUT_MS = 10_000;

/** id 路径段值域 (与 write_ops_registry.py::_ID_VALUE_RE 完全一致) */
export const ID_VALUE_RE = /^[A-Za-z0-9_-]{1,64}$/;

export interface WriteOp {
  id: string;
  method: "POST";
  path_template: string;
  id_param: string;
  description?: string;
  body_params?: string[];
}

export interface WriteOptions {
  baseUrl: string;
  timeoutMs?: number;
  token?: string;
}

export interface WriteOutcome {
  ok: boolean;
  op: string;
  host: string;
  path: string;
  status: number;
  bytes: number;
  truncated: boolean;
  text: string;
  error?: string;
}

/** 默认写回白名单文件: agentDir/write-ops.json (后端 agentdir.ensure_agent_dir 物化) */
export function defaultWriteOpsPath(agentDir: string): string {
  return `${agentDir.replace(/\/+$/, "")}/write-ops.json`;
}

function toOp(raw: unknown): WriteOp | null {
  if (typeof raw !== "object" || raw === null) return null;
  const v = raw as Record<string, unknown>;
  if (typeof v.id !== "string" || !v.id.trim()) return null;
  if (typeof v.path_template !== "string") return null;
  const method = typeof v.method === "string" ? v.method.toUpperCase() : "";
  // 装载即强制 POST-only: GET/DELETE 等一切非 POST 条目不进白名单
  if (method !== "POST") return null;
  const tpl = v.path_template;
  if (!tpl.startsWith("/") || /[?#]/.test(tpl)) return null;
  const idParam = typeof v.id_param === "string" ? v.id_param : "";
  if (idParam) {
    const expect = `{${idParam}}`;
    if (tpl.split(expect).length - 1 !== 1 || tpl.split("{").length - 1 !== 1) return null;
  } else if (tpl.includes("{") || tpl.includes("}")) {
    return null;
  }
  const bodyParams = Array.isArray(v.body_params)
    ? v.body_params.filter((p): p is string => typeof p === "string" && Boolean(p.trim()))
    : [];
  return {
    id: v.id.trim(),
    method: "POST",
    path_template: tpl,
    id_param: idParam,
    ...(typeof v.description === "string" ? { description: v.description } : {}),
    body_params: bodyParams,
  };
}

/**
 * 装载写回白名单。开关未显式 ="1" / 文件缺失 / JSON 非法 → 空表 (fail-closed)。
 * 与 Python 侧 read_write_ops 同一过滤规则 (双保险: 后端物化一次, 引擎装载再滤一次)。
 */
export function loadWriteOps(env: NodeJS.ProcessEnv = process.env): WriteOp[] {
  if ((env[WRITEBACK_ENV] ?? "").trim() !== "1") return [];
  const file = (env[WRITE_OPS_ENV] ?? "").trim();
  if (!file) return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return [];
  }
  const list = Array.isArray((parsed as { ops?: unknown })?.ops) ? ((parsed as { ops: unknown[] }).ops) : [];
  const byId = new Map<string, WriteOp>();
  for (const item of list) {
    const op = toOp(item);
    if (op) byId.set(op.id, op);
  }
  return [...byId.values()];
}

/** 一致性自检: 白名单里出现非 POST 即装载逻辑被绕过, 立即抛错而不是放行 */
export function assertNoReadOp(ops: readonly WriteOp[]): void {
  const bad = ops.filter((e) => (e as { method: string }).method !== "POST").map((e) => e.id);
  if (bad.length) throw new Error(`write-ops contains non-POST entries: ${bad.join(", ")}`);
}

/** 严格校验 id 值后拼路径; 非法值抛错 (与 Python render_path 同规则) */
export function renderPath(op: WriteOp, idValue = ""): string {
  if (!op.id_param) {
    if (idValue) throw new Error(`${op.id} 无路径参数, 不得传 id`);
    return op.path_template;
  }
  if (!ID_VALUE_RE.test(idValue)) {
    throw new Error(`id 值含非法字符, 拒绝拼路径: ${JSON.stringify(idValue)}`);
  }
  return op.path_template.replace(`{${op.id_param}}`, idValue);
}

/** 只透传 op 声明过的 body 参数名; 未声明键一律丢弃 */
export function buildBody(op: WriteOp, body?: Record<string, unknown>): Record<string, unknown> {
  const allowed = new Set(op.body_params ?? []);
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(body ?? {})) {
    if (!allowed.has(key) || value === undefined) continue;
    out[key] = value;
  }
  return out;
}

function refuse(op: string, host: string, path: string, error: string): WriteOutcome {
  return { ok: false, op, host, path, status: 0, bytes: 0, truncated: false, text: "", error };
}

/**
 * 白名单写回核心 (与 SDK 工具壳解耦, 便于单测注入 fetchImpl)。
 * 任何校验失败都以 ok=false + error 返回, 不抛异常、不发请求。
 */
export async function performWrite(
  ops: readonly WriteOp[],
  options: WriteOptions,
  opId: string,
  args: { id?: string; body?: Record<string, unknown> },
  fetchImpl: FetchImpl = (input, init) => globalThis.fetch(input, init),
): Promise<WriteOutcome> {
  const op = ops.find((e) => e.id === opId);
  let base: URL;
  try {
    base = new URL(options.baseUrl || DEFAULT_BACKEND_BASE_URL);
  } catch {
    return refuse(opId, "", "", `invalid base url: ${options.baseUrl}`);
  }
  if (!op) return refuse(opId, base.hostname, "", `write op "${opId}" not in whitelist`);
  let path: string;
  try {
    path = renderPath(op, (args.id ?? "").trim());
  } catch (err) {
    return refuse(opId, base.hostname, "", err instanceof Error ? err.message : String(err));
  }
  if (base.protocol !== "http:" && base.protocol !== "https:") {
    return refuse(opId, base.hostname, path, `unsupported protocol ${base.protocol}`);
  }
  if (!INTERNAL_HOSTS.has(base.hostname)) {
    return refuse(opId, base.hostname, path, `host "${base.hostname}" is not internal`);
  }

  const url = new URL(path, base);
  const body = buildBody(op, args.body);
  const timeoutMs = options.timeoutMs ?? DEFAULT_WRITE_TIMEOUT_MS;

  try {
    const resp = await fetchImpl(url.toString(), {
      method: "POST",
      redirect: "manual",
      signal: AbortSignal.timeout(timeoutMs),
      headers: {
        "content-type": "application/json",
        accept: "application/json",
        ...(options.token ? { authorization: `Bearer ${options.token}` } : {}),
      },
      body: JSON.stringify(body),
    });
    // 3xx 不跟随: 重定向目标不受白名单/回环约束, 一律判失败
    if (resp.status >= 300) {
      return { ...refuse(opId, url.hostname, path, `redirect ${resp.status} not followed`), status: resp.status };
    }
    const reader = resp.body?.getReader();
    if (!reader) {
      return { ok: true, op: opId, host: url.hostname, path, status: resp.status, bytes: 0, truncated: false, text: "" };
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
      op: opId,
      host: url.hostname,
      path,
      status: resp.status,
      bytes,
      truncated,
      text: chunks.join(""),
      ...(resp.ok ? {} : { error: `HTTP ${resp.status}` }),
    };
  } catch (err) {
    return refuse(opId, url.hostname, path, `writeback failed: ${err instanceof Error ? err.message : String(err)}`);
  }
}

/** 审计行: kind=writeback; 只落元数据, 请求体/响应内容不进审计 (GW-4) */
export function auditWrite(outcome: WriteOutcome, auditPath: string): void {
  const line = JSON.stringify({
    ts: new Date().toISOString(),
    action: "agent_engine.tool.writeback",
    kind: "writeback",
    op: outcome.op,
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
    // 审计不可写不阻断写回本身; 后端端点自身另有审计留痕
  }
}

const actParams = Type.Object({
  op: Type.String({ description: "白名单写回操作 id (见 write-ops.json)" }),
  id: Type.Optional(Type.String({ description: "路径 id 值 (仅模板 op 需要, ^[A-Za-z0-9_-]{1,64}$)" })),
  body: Type.Optional(
    Type.Record(Type.String(), Type.Unknown(), { description: "请求体 (仅 op 声明过的参数名生效)" }),
  ),
});

/** 组装 builtin_act 工具定义; ops 为空时不应注册 (调用方保证 fail-closed) */
export function createBuiltinActTool(
  ops: readonly WriteOp[],
  options: WriteOptions,
  auditPath: string,
): ToolDefinition {
  const ids = ops.map((e) => e.id);
  return defineTool({
    name: WRITE_TOOL_NAME,
    label: "受控写回",
    description: `受控写回工具。仅可调用后端登记的 POST 白名单操作 (${ids.join(", ") || "无"}), 回环地址限定, 逐操作审计。`,
    parameters: actParams,
    async execute(_toolCallId, args) {
      const outcome = await performWrite(
        ops,
        options,
        args.op,
        { id: args.id, body: args.body as Record<string, unknown> | undefined },
      );
      auditWrite(outcome, auditPath);
      const text = outcome.ok
        ? `[写回成功] ${outcome.op} → ${outcome.status}\n${outcome.text}${outcome.truncated ? "\n\n[truncated: 响应超过 64KB]" : ""}`
        : `[拒绝写回] ${outcome.error}`;
      return {
        content: [{ type: "text", text }],
        details: {
          op: outcome.op,
          path: outcome.path,
          status: outcome.status,
          bytes: outcome.bytes,
          ok: outcome.ok,
          ...(outcome.error ? { error: outcome.error } : {}),
        },
      };
    },
  });
}
