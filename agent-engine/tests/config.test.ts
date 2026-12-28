import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";
import { DEFAULT_PORT, loadConfig, MissingTokenError } from "../src/config.js";

describe("配置加载", () => {
  it("缺少 AGENT_ENGINE_TOKEN 时 fail-closed 抛错", () => {
    expect(() => loadConfig({})).toThrow(MissingTokenError);
    expect(() => loadConfig({ AGENT_ENGINE_TOKEN: "   " })).toThrow(MissingTokenError);
  });

  it("默认端口 3211 且只监听回环地址", () => {
    const config = loadConfig({ AGENT_ENGINE_TOKEN: "devtest" });
    expect(config.port).toBe(DEFAULT_PORT);
    expect(config.host).toBe("127.0.0.1");
  });

  it("sdkVersion 跟随已安装的 SDK, 三个 @earendil 包版本一致", () => {
    const config = loadConfig({ AGENT_ENGINE_TOKEN: "devtest" });

    // 已安装版本: 直读 node_modules 下各包的 package.json (纯 ESM 包无 CJS exports 条件,
    // require.resolve 不可用; pnpm 布局下该路径为指向 .pnpm 真实目录的符号链接)
    const installedVersion = (pkg: string): string => {
      const manifest = new URL(`../node_modules/${pkg}/package.json`, import.meta.url);
      const data = JSON.parse(readFileSync(manifest, "utf8")) as { name?: string; version?: string };
      expect(data.name).toBe(pkg);
      return data.version as string;
    };

    // 1) 声明版本 (package.json) = 已安装版本 (node_modules) — 锁文件漂移即红
    const declared = (
      createRequire(import.meta.url)("../package.json") as { dependencies: Record<string, string> }
    ).dependencies["@earendil-works/pi-agent-core"];
    expect(config.sdkVersion).toBe(declared);
    expect(installedVersion("@earendil-works/pi-agent-core")).toBe(declared);

    // 2) 三个直依赖同版本 — 跨包版本漂移即红
    expect(installedVersion("@earendil-works/pi-ai")).toBe(declared);
    expect(installedVersion("@earendil-works/pi-coding-agent")).toBe(declared);
  });

  it("env 可覆盖端口与 sessions 目录", () => {
    const config = loadConfig({
      AGENT_ENGINE_TOKEN: "devtest",
      AGENT_ENGINE_PORT: "4000",
      AGENT_ENGINE_SESSIONS_DIR: "/tmp/custom-sessions",
    });
    expect(config.port).toBe(4000);
    expect(config.sessionsDir).toBe("/tmp/custom-sessions");
  });

  it("默认 agentDir 落在 data/agent-engine/agent/ (与后端物料化目录一致)", () => {
    const config = loadConfig({ AGENT_ENGINE_TOKEN: "devtest" });
    expect(config.agentDir).toContain("data/agent-engine/agent");
    expect(config.agentDir.startsWith("/")).toBe(true);
  });

  it("env 可覆盖 agentDir (supervisor 注入同名校验)", () => {
    const config = loadConfig({
      AGENT_ENGINE_TOKEN: "devtest",
      AGENT_ENGINE_AGENT_DIR: "/tmp/b4-agent",
    });
    expect(config.agentDir).toBe("/tmp/b4-agent");
  });

  it("非法端口抛错", () => {
    expect(() => loadConfig({ AGENT_ENGINE_TOKEN: "devtest", AGENT_ENGINE_PORT: "abc" })).toThrow();
  });

  it("AGENT_ENGINE_TOOLS 逗号列表解析为白名单 (去空白)", () => {
    const config = loadConfig({
      AGENT_ENGINE_TOKEN: "devtest",
      AGENT_ENGINE_TOOLS: " read , bash ,, grep ",
    });
    expect(config.tools).toEqual(["read", "bash", "grep"]);
  });

  it("AGENT_ENGINE_TOOLS 未设置 / 'none' / 全空白一律解析为空数组 (fail-closed 无工具)", () => {
    // 空数组 = SDK allowedToolNames 空列表 = 不暴露任何工具; 绝不落到默认 [read, bash, edit, write]
    expect(loadConfig({ AGENT_ENGINE_TOKEN: "devtest" }).tools).toEqual([]);
    expect(loadConfig({ AGENT_ENGINE_TOKEN: "devtest", AGENT_ENGINE_TOOLS: "none" }).tools).toEqual([]);
    expect(loadConfig({ AGENT_ENGINE_TOKEN: "devtest", AGENT_ENGINE_TOOLS: " , " }).tools).toEqual([]);
  });

  it("取数凭据: 默认用只读 fetch token; 显式 opt-in 的 admin token 优先", () => {
    const fetchOnly = loadConfig({
      AGENT_ENGINE_TOKEN: "devtest",
      AGENT_ENGINE_FETCH_TOKEN: "fetch-tok",
    });
    expect(fetchOnly.backendToken).toBe("fetch-tok");
    const both = loadConfig({
      AGENT_ENGINE_TOKEN: "devtest",
      AGENT_ENGINE_FETCH_TOKEN: "fetch-tok",
      HOTSPOT_API_TOKEN: "admin-tok",
    });
    expect(both.backendToken).toBe("admin-tok");
    expect(loadConfig({ AGENT_ENGINE_TOKEN: "devtest" }).backendToken).toBe("");
  });
});
