import { pathToFileURL } from "node:url";
import { loadConfig } from "./config.js";
import { SdkAgentRuntime } from "./runtime.js";
import { createServer } from "./server.js";
import { SessionStore } from "./sessionStore.js";

/** 入口逻辑放在函数里：import 本模块不会自动起服务 */
export async function main(): Promise<void> {
  let config;
  try {
    config = loadConfig();
  } catch (err) {
    console.error(`[agent-engine] ${err instanceof Error ? err.message : String(err)}`);
    process.exit(1);
  }

  const runtime = new SdkAgentRuntime({
    sessionsDir: config.sessionsDir,
    agentDir: config.agentDir,
    tools: config.tools,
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
      `[agent-engine] listening on http://${config.host}:${config.port} (version ${config.version}, sessions ${config.sessionsDir}, agentDir ${config.agentDir})`,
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