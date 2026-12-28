import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { DEFAULT_BACKEND_BASE_URL } from "./builtins.js";
import { defaultWriteOpsPath } from "./writeback.js";

export const DEFAULT_PORT = 3211;
/** 只监听回环地址，不暴露到局域网 */
export const HOST = "127.0.0.1";

export interface EngineConfig {
  host: string;
  port: number;
  token: string;
  sessionsDir: string;
  /** pi 的 agentDir: models.json / settings.json / auth.json 所在目录 (由后端物料化) */
  agentDir: string;
  /** 工具白名单 (AGENT_ENGINE_TOOLS 逗号分隔); 空数组 = 不暴露任何工具 (fail-closed 默认) */
  tools: string[];
  /** builtin_fetch 端点白名单文件 (后端 agentdir 物化的 tools-registry.json) */
  toolRegistryPath: string;
  /** builtin_fetch 取数的后端基址 (必须是回环地址, 由 builtins.INTERNAL_HOSTS 二次把关) */
  backendBaseUrl: string;
  /** B-4: 后端 API token (supervisor 注入已解析值; 空 = 后端鉴权关闭态, fetch 不带凭据) */
  backendToken: string;
  /** 取数审计 JSONL (与出站网关同一通道) */
  auditLogPath: string;
  /** B1~B4 工具边界策略文件 (后端 agentdir.write_tool_policy 物化) */
  toolPolicyPath: string;
  /** FR-9 受控写回显式开关 (AGENT_ENGINE_WRITEBACK === "1"; 缺省关, fail-closed) */
  writebackEnabled: boolean;
  /** FR-9 写回白名单文件 (后端 agentdir.ensure_agent_dir 仅开启时物化) */
  writeOpsPath: string;
  version: string;
  sdkVersion: string;
}

/** 缺少 token 时进程必须 fail-closed 退出，用独立错误类型便于入口区分退出码 */
export class MissingTokenError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "MissingTokenError";
  }
}

interface PackageInfo {
  version: string;
  dependencies: Record<string, string>;
}

function readPackageInfo(): PackageInfo {
  return JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8")) as PackageInfo;
}

export function engineVersion(): string {
  return readPackageInfo().version;
}

/** sdkVersion 直接读 package.json 里锁定的依赖版本，不硬编码 */
export function sdkVersion(): string {
  return readPackageInfo().dependencies["@earendil-works/pi-agent-core"] ?? "unknown";
}

/** 默认落盘目录：<repo>/data/agent-sessions/（dist 与 src 同相对路径） */
export function defaultSessionsDir(): string {
  return fileURLToPath(new URL("../../data/agent-sessions/", import.meta.url));
}

/**
 * 默认 agentDir：<repo>/data/agent-engine/agent/。
 * 目录内容由 backend/agent_engine/agentdir.py::ensure_agent_dir 生成（provider 指向本机出站网关），
 * 引擎侧只消费不生成，避免网关地址在两处各写一份。
 */
export function defaultAgentDir(): string {
  return fileURLToPath(new URL("../../data/agent-engine/agent/", import.meta.url));
}

/** 默认端点白名单文件: agentDir/tools-registry.json (由后端 agentdir.ensure_agent_dir 物化) */
export function defaultToolRegistryPath(agentDir: string): string {
  return `${agentDir.replace(/\/+$/, "")}/tools-registry.json`;
}

/** 默认审计文件: <repo>/data/agent-engine/gateway-audit.jsonl (与后端 outbound 同路径) */
export function defaultAuditLog(): string {
  return fileURLToPath(new URL("../../data/agent-engine/gateway-audit.jsonl", import.meta.url));
}

/** 仓库根 (src 与 dist 同相对深度): B1 allowlist 与受保护源码树的锚定目录 */
export function defaultRepoRoot(): string {
  return fileURLToPath(new URL("../../", import.meta.url));
}

/** 默认 B1~B4 策略文件: agentDir/tool-policy.json (后端 agentdir.write_tool_policy 物化) */
export function defaultToolPolicyPath(agentDir: string): string {
  return `${agentDir.replace(/\/+$/, "")}/tool-policy.json`;
}

export function loadConfig(env: NodeJS.ProcessEnv = process.env): EngineConfig {
  const token = (env.AGENT_ENGINE_TOKEN ?? "").trim();
  if (!token) {
    throw new MissingTokenError("AGENT_ENGINE_TOKEN is required; refusing to start without auth (fail-closed)");
  }

  const rawPort = (env.AGENT_ENGINE_PORT ?? "").trim();
  const port = rawPort ? Number(rawPort) : DEFAULT_PORT;
  if (!Number.isInteger(port) || port <= 0 || port > 65535) {
    throw new Error(`AGENT_ENGINE_PORT must be a valid TCP port, got "${rawPort}"`);
  }

  const sessionsDir = (env.AGENT_ENGINE_SESSIONS_DIR ?? "").trim() || defaultSessionsDir();
  const agentDir = (env.AGENT_ENGINE_AGENT_DIR ?? "").trim() || defaultAgentDir();

  // fail-closed: 未配置 / "none" / 全空白 → 空数组 = 不暴露任何工具 (SDK allowedToolNames 语义)。
  // 只有显式逗号白名单才放开, 杜绝默认落到 SDK 的 [read, bash, edit, write] 编码工具集。
  const rawTools = (env.AGENT_ENGINE_TOOLS ?? "").split(",").map((t) => t.trim()).filter(Boolean);
  const tools = rawTools.length === 1 && rawTools[0].toLowerCase() === "none" ? [] : rawTools;

  return {
    host: HOST,
    port,
    token,
    sessionsDir,
    agentDir,
    tools,
    toolRegistryPath: (env.AGENT_ENGINE_TOOL_REGISTRY ?? "").trim() || defaultToolRegistryPath(agentDir),
    backendBaseUrl: (env.AGENT_ENGINE_BACKEND_BASE_URL ?? "").trim() || DEFAULT_BACKEND_BASE_URL,
    // B-4 (DEV-0518): 后端默认 token 启用后, builtin_fetch 须带 Bearer 才能取数。
    // v0.11.0 P1: supervisor 默认注入 scope 受限的只读 fetch token
    // (AGENT_ENGINE_FETCH_TOKEN); 显式 opt-in 的 admin token (HOTSPOT_API_TOKEN)
    // 优先 — builtin_act 写回仍需它。
    backendToken:
      (env.HOTSPOT_API_TOKEN ?? "").trim() || (env.AGENT_ENGINE_FETCH_TOKEN ?? "").trim(),
    auditLogPath: (env.AGENT_ENGINE_AUDIT_LOG ?? "").trim() || defaultAuditLog(),
    // B1~B4 策略文件 (缺失时 loadToolPolicy 回落 fail-closed, 见 toolguard.ts)
    toolPolicyPath: (env.AGENT_ENGINE_TOOL_POLICY ?? "").trim() || defaultToolPolicyPath(agentDir),
    // FR-9: 写回默认关 —— 仅显式 "1" 开启 (与 supervisor 注入纪律一致)
    writebackEnabled: (env.AGENT_ENGINE_WRITEBACK ?? "").trim() === "1",
    writeOpsPath: (env.AGENT_ENGINE_WRITE_OPS ?? "").trim() || defaultWriteOpsPath(agentDir),
    version: engineVersion(),
    sdkVersion: sdkVersion(),
  };
}
