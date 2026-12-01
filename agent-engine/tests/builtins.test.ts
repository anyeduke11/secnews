import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  INTERNAL_HOSTS,
  MAX_FETCH_BYTES,
  assertNoWriteEndpoint,
  auditFetch,
  buildQuery,
  loadRegistry,
  performFetch,
  type FetchImpl,
  type ToolEndpoint,
} from "../src/builtins.js";

function writeRegistry(body: unknown): string {
  const dir = mkdtempSync(join(tmpdir(), "ae-registry-"));
  const file = join(dir, "tools-registry.json");
  writeFileSync(file, typeof body === "string" ? body : JSON.stringify(body));
  return file;
}

const EP: ToolEndpoint = {
  id: "hotspots.list",
  method: "GET",
  path: "/api/hotspots",
  params: ["limit", "category"],
};

function fakeFetch(responder: (url: string, init?: RequestInit) => Response): { impl: FetchImpl; urls: string[]; inits: RequestInit[] } {
  const urls: string[] = [];
  const inits: RequestInit[] = [];
  return {
    urls,
    inits,
    impl: async (url, init) => {
      urls.push(url);
      if (init) inits.push(init);
      return responder(url, init);
    },
  };
}

describe("R3 端点白名单 registry (fail-closed + 登记即 GET-only)", () => {
  it("env 未指向文件 / 文件缺失 / JSON 非法 → 空表 (零端点)", () => {
    expect(loadRegistry({})).toEqual([]);
    expect(loadRegistry({ AGENT_ENGINE_TOOL_REGISTRY: writeRegistry("not json") })).toEqual([]);
    expect(loadRegistry({ AGENT_ENGINE_TOOL_REGISTRY: join(tmpdir(), "definitely-missing-registry.json") })).toEqual([]);
  });

  it("非 GET 条目在装载时被丢弃 —— 写方法进不了白名单", () => {
    const file = writeRegistry({
      endpoints: [
        EP,
        { id: "hotspots.delete", method: "DELETE", path: "/api/hotspots/x" },
        { id: "hotspots.post", method: "post", path: "/api/hotspots" },
        { id: "bad.path", method: "GET", path: "api/hotspots" },
        { method: "GET", path: "/no-id" },
      ],
    });
    const registry = loadRegistry({ AGENT_ENGINE_TOOL_REGISTRY: file });
    expect(registry.map((e) => e.id)).toEqual(["hotspots.list"]);
    expect(registry[0]?.method).toBe("GET");
    assertNoWriteEndpoint(registry);
  });

  it("空 endpoints 数组 = registry 清空即封", () => {
    const file = writeRegistry({ endpoints: [] });
    expect(loadRegistry({ AGENT_ENGINE_TOOL_REGISTRY: file })).toEqual([]);
  });
});

describe("builtin_fetch 取数闸 (越权一律拒且不发请求)", () => {
  it("白名单外端点 id → 拒绝, 零请求", async () => {
    const f = fakeFetch(() => new Response("should not be fetched"));
    const out = await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "knowledge.items", undefined, f.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("not in whitelist");
    expect(f.urls).toEqual([]);
  });

  it("外部 host → 拒绝, 零请求 (INTERNAL_HOSTS 只含回环)", async () => {
    expect(INTERNAL_HOSTS.has("10.0.0.1")).toBe(false);
    const f = fakeFetch(() => new Response("nope"));
    const out = await performFetch([EP], { baseUrl: "https://example.com" }, "hotspots.list", undefined, f.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("not internal");
    expect(f.urls).toEqual([]);
  });

  it("未声明的 query 参数被丢弃, 声明参数按序 encode", async () => {
    const f = fakeFetch(() => Response.json({ total: 0 }));
    await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "hotspots.list", {
      limit: 5,
      category: "安全",
      evil: "$(rm -rf /)",
    }, f.impl);
    expect(f.urls).toHaveLength(1);
    expect(f.urls[0]).toBe("http://127.0.0.1:8000/api/hotspots?limit=5&category=%E5%AE%89%E5%85%A8");
    expect(buildQuery(EP, { evil: "x" })).toBe("");
  });

  it("GET-only: 请求方法恒为 GET 且 redirect manual (不跟随跳转)", async () => {
    const f = fakeFetch(() => new Response("", { status: 302, headers: { location: "http://evil.example/x" } }));
    const out = await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "hotspots.list", undefined, f.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("redirect 302 not followed");
    expect(f.inits[0]?.method).toBe("GET");
    expect(f.inits[0]?.redirect).toBe("manual");
    expect(f.urls).toHaveLength(1); // 只一跳, 不追外网
  });

  it("响应 ≤64KB: 超出截断并标注 truncated", async () => {
    const big = new Uint8Array(MAX_FETCH_BYTES + 4096).fill(0x61);
    const f = fakeFetch(() => new Response(big));
    const out = await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "hotspots.list", undefined, f.impl);
    expect(out.ok).toBe(true);
    expect(out.truncated).toBe(true);
    expect(out.text.length).toBeLessThanOrEqual(MAX_FETCH_BYTES);
  });

  it("正常小响应全量返回", async () => {
    const f = fakeFetch(() => Response.json({ total: 1, items: [{ id: "a" }] }));
    const out = await performFetch([EP], { baseUrl: "http://localhost:8000" }, "hotspots.list", { limit: 1 }, f.impl);
    expect(out.ok).toBe(true);
    expect(out.truncated).toBe(false);
    expect(JSON.parse(out.text).total).toBe(1);
  });

  it("网络失败 / 非 2xx → ok=false 带 error, 不抛", async () => {
    const boom = fakeFetch(() => {
      throw new Error("ECONNREFUSED");
    });
    const out = await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "hotspots.list", undefined, boom.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("ECONNREFUSED");

    const notFound = fakeFetch(() => new Response("{}", { status: 404 }));
    const out2 = await performFetch([EP], { baseUrl: "http://127.0.0.1:8000" }, "hotspots.list", undefined, notFound.impl);
    expect(out2.ok).toBe(false);
    expect(out2.status).toBe(404);
  });
});

describe("取数审计 (GW-4 口径: 只落元数据)", () => {
  it("审计行含端点/状态/字节数, 不含响应正文", () => {
    const file = join(mkdtempSync(join(tmpdir(), "ae-audit-")), "gateway-audit.jsonl");
    auditFetch(
      { ok: true, endpoint: "hotspots.list", host: "127.0.0.1", path: "/api/hotspots", status: 200, bytes: 12, truncated: false, text: "SECRET-BODY" },
      file,
    );
    const line = JSON.parse(readFileSync(file, "utf8").trim());
    expect(line.action).toBe("agent_engine.tool.fetch");
    expect(line.endpoint).toBe("hotspots.list");
    expect(line.bytes).toBe(12);
    expect(readFileSync(file, "utf8")).not.toContain("SECRET-BODY");
  });
});
