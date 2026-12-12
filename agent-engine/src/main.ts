import { pathToFileURL } from "node:url";
import { createBuiltinFetchTool, loadRegistry, TOOL_NAME } from "./builtins.js";
import { defaultRepoRoot, loadConfig } from "./config.js";
import { SdkAgentRuntime } from "./runtime.js";
import { createServer } from "./server.js";
import { SessionStore } from "./sessionStore.js";
import { loadToolPolicy } from "./toolguard.js";
import { createBuiltinActTool, loadWriteOps, WRITEBACK_ENV, WRITE_TOOL_NAME } from "./writeback.js";

/** 入口逻辑放在函数里：import 本模块不会自动起服务 */
export async function main(): Promise<void> {
  let config;
  try {
    config = loadConfig();
  } catch (err) {
    console.error(`[agent-engine] ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
  }

  // builtin_fetch 双闸: tools 白名单点名 + registry 有端点, 缺一则不注册该工具。
  // registry 空表 = 拒绝一切取数, 故"封工具"只需后端清空 tools-registry.json。
  const wantsFetch = config.tools.includes(TOOL_NAME);
  const registry = wantsFetch ? loadRegistry() : [];
  if (wantsFetch && registry.length === 0) {
    console.warn(`[agent-engine] ${TOOL_NAME} 已点名但端点白名单为空 (${config.toolRegistryPath}) — 该工具不注册`);
  }
  // B1~B4: 策略来自后端物化的 tool-policy.json; loaded=false = 路径/bash 工具全拒 (fail-closed)
  const toolPolicy = loadToolPolicy(config.toolPolicyPath, defaultRepoRoot());
  // FR-9 builtin_act 三闸: tools 白名单点名 + WRITEBACK=1 + write-ops.json 有条目,
  // 缺一不注册 (loadWriteOps 自带开关闸, 关闭态即使误留文件也返回空表)。
  const wantsAct = config.tools.includes(WRITE_TOOL_NAME) && config.writebackEnabled;
  const writeOps = wantsAct ? loadWriteOps() : [];
  if (config.tools.includes(WRITE_TOOL_NAME) && !config.writebackEnabled) {
    console.warn(`[agent-engine] ${WRITE_TOOL_NAME} 已点名但 ${WRITEBACK_ENV} != "1" — 该工具不注册 (fail-closed)`);
  } else if (wantsAct && writeOps.length === 0) {
    console.warn(`[agent-engine] ${WRITE_TOOL_NAME} 已点名但写回白名单为空 (${config.writeOpsPath}) — 该工具不注册`);
  }
  const customTools = [
    ...(wantsFetch && registry.length
      ? [
          createBuiltinFetchTool(registry, {
            baseUrl: config.backendBaseUrl,
            token: config.backendToken,
            timeoutMs: Number(process.env.AGENT_ENGINE_FETCH_TIMEOUT_MS ?? 10_000),
          }, config.auditLogPath),
        ]
      : []),
    ...(wantsAct && writeOps.length
      ? [
          createBuiltinActTool(writeOps, {
            baseUrl: config.backendBaseUrl,
            token: config.backendToken,
            timeoutMs: Number(process.env.AGENT_ENGINE_WRITE_TIMEOUT_MS ?? 10_000),
          }, config.auditLogPath),
        ]
      : []),
  ];
  const runtime = new SdkAgentRuntime({
    sessionsDir: config.sessionsDir,
    agentDir: config.agentDir,
    tools: config.tools,
    toolPolicy,
    ...(customTools.length ? { customTools } : {}),
  });
  const store = new SessionStore();
  const server = createServer({
    runtime,
    store,
    token: config.token,
    version: config.version,
    sdkVersion: config.sdkVersion,
  });

  server.listen(config.port, config.host, () => {
    console.log(
      `[agent-engine] listening on http://${config.host}:${config.port} (version ${config.version}, sessions ${config.sessionsDir}, agentDir ${config.agentDir}, tools ${config.tools.join(",") || "none"}, fetch endpoints ${registry.length}, write ops ${writeOps.length})`,
    );
    // B1 边界可见化: 策略缺失或 allowlist 为空都要显式说, 不静当成「已放开」
    console.log(
      `[agent-engine] tool-guard policy=${toolPolicy.loaded ? "loaded" : "MISSING(fail-closed)"} ` +
        `allowedPaths=${toolPolicy.allowedPaths.length ? toolPolicy.allowedPaths.join(",") : "none"}`,
    );
  });

  const shutdown = () => {
    server.closeAllConnections();
    server.close(() => {
      void runtime.disposeAll().finally(() => process.exit(0));
    });
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}

const invokedDirectly = process.argv[1] !== undefined && import.meta.url === pathToFileURL(process.argv[1]).href;
if (invokedDirectly) {
  void main();
}