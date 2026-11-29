import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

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
  /** 工具白名单 (AGENT_ENGINE_TOOLS 逗号分隔); undefined = 沿用 SDK 默认工具集 */
  tools?: string[];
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

  // 未设置或全为空白项 → undefined: 不向 SDK 传 tools, 保持其默认工具集;
  // 显式传空数组会禁用 MCP 工具, 语义不同, 不能作为 "未配置" 的兜底。
  const rawTools = (env.AGENT_ENGINE_TOOLS ?? "").split(",").map((t) => t.trim()).filter(Boolean);

  return {
    host: HOST,
    port,
    token,
    sessionsDir,
    agentDir,
    ...(rawTools.length > 0 ? { tools: rawTools } : {}),
    version: engineVersion(),
    sdkVersion: sdkVersion(),
  };
}