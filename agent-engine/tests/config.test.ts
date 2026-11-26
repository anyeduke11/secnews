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
    expect(config.sdkVersion).toBe("1.6.0");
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

  it("非法端口抛错", () => {
    expect(() => loadConfig({ AGENT_ENGINE_TOKEN: "devtest", AGENT_ENGINE_PORT: "abc" })).toThrow();
  });
});