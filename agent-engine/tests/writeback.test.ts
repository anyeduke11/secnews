import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  ID_VALUE_RE,
  WRITEBACK_ENV,
  WRITE_OPS_ENV,
  assertNoReadOp,
  buildBody,
  defaultWriteOpsPath,
  loadWriteOps,
  performWrite,
  renderPath,
  type WriteOp,
} from "../src/writeback.js";
import type { FetchImpl } from "../src/builtins.js";

function writeOpsFile(body: unknown): string {
  const dir = mkdtempSync(join(tmpdir(), "ae-writeops-"));
  const file = join(dir, "write-ops.json");
  writeFileSync(file, typeof body === "string" ? body : JSON.stringify(body));
  return file;
}

const ACK: WriteOp = {
  id: "alerts.ack",
  method: "POST",
  path_template: "/api/observability/alerts/{alert_id}/ack",
  id_param: "alert_id",
  body_params: ["note"],
};
const REG: WriteOp = {
  id: "artifact.register",
  method: "POST",
  path_template: "/api/v1/artifacts",
  id_param: "",
  body_params: ["run_id", "kind", "title"],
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

describe("FR-9 装载闸 (默认关 + 双保险过滤)", () => {
  it("开关未显式 =1 → 空表, 即使白名单文件存在 (fail-closed)", () => {
    const file = writeOpsFile({ ops: [ACK] });
    expect(loadWriteOps({ [WRITE_OPS_ENV]: file })).toEqual([]);
    expect(loadWriteOps({ [WRITEBACK_ENV]: "0", [WRITE_OPS_ENV]: file })).toEqual([]);
    expect(loadWriteOps({ [WRITEBACK_ENV]: "true", [WRITE_OPS_ENV]: file })).toEqual([]);
  });

  it("开启但文件缺失 / JSON 非法 / 结构不符 → 空表", () => {
    expect(
      loadWriteOps({ [WRITEBACK_ENV]: "1", [WRITE_OPS_ENV]: join(tmpdir(), "definitely-missing-ops.json") }),
    ).toEqual([]);
    expect(loadWriteOps({ [WRITEBACK_ENV]: "1", [WRITE_OPS_ENV]: writeOpsFile("not json") })).toEqual([]);
    expect(loadWriteOps({ [WRITEBACK_ENV]: "1", [WRITE_OPS_ENV]: writeOpsFile({ ops: "broken" }) })).toEqual([]);
  });

  it("非 POST / 查询串 / 模板不符 条目装载时被丢弃 (与 Python read_write_ops 同规则)", () => {
    const file = writeOpsFile({
      ops: [
        ACK,
        REG,
        { id: "bad.get", method: "GET", path_template: "/api/x", id_param: "" },
        { id: "bad.delete", method: "DELETE", path_template: "/api/x", id_param: "" },
        { id: "bad.query", method: "POST", path_template: "/api/x?a=1", id_param: "" },
        { id: "bad.rel", method: "POST", path_template: "api/x", id_param: "" },
        { id: "bad.tpl", method: "POST", path_template: "/api/{a}/{b}", id_param: "a" },
        { id: "bad.ph", method: "POST", path_template: "/api/{ghost}/x", id_param: "" },
        { id: "", method: "POST", path_template: "/api/x", id_param: "" },
      ],
    });
    const ops = loadWriteOps({ [WRITEBACK_ENV]: "1", [WRITE_OPS_ENV]: file });
    expect(ops.map((o) => o.id)).toEqual(["alerts.ack", "artifact.register"]);
    assertNoReadOp(ops);
  });
});

describe("FR-9 路径渲染闸 (防注入)", () => {
  it("合法 id 值拼路径; 结构字符一律抛错", () => {
    expect(renderPath(ACK, "01ABCdef_9")).toBe("/api/observability/alerts/01ABCdef_9/ack");
    for (const bad of ["../../etc/passwd", "a/b", "a?b=1", "a#f", "a b", "", "x".repeat(65), "1' OR '1'=1", "%2F"]) {
      expect(() => renderPath(ACK, bad)).toThrow();
    }
    expect(ID_VALUE_RE.test("OK-1_2")).toBe(true);
  });

  it("静态 op 拒收 id; 模板 op 缺 id 报错", () => {
    expect(renderPath(REG)).toBe("/api/v1/artifacts");
    expect(() => renderPath(REG, "x")).toThrow(/无路径参数/);
    expect(() => renderPath(ACK, "")).toThrow(/非法字符/);
  });
});

describe("FR-9 写回执行闸 (越界一律拒且不发请求)", () => {
  it("白名单外 op → 拒绝, 零请求", async () => {
    const f = fakeFetch(() => new Response("should not be fetched"));
    const out = await performWrite([ACK], { baseUrl: "http://127.0.0.1:8000" }, "alerts.delete", { id: "1" }, f.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("not in whitelist");
    expect(f.urls).toEqual([]);
  });

  it("外部 host → 拒绝, 零请求", async () => {
    const f = fakeFetch(() => new Response("nope"));
    const out = await performWrite([ACK], { baseUrl: "https://example.com" }, "alerts.ack", { id: "7" }, f.impl);
    expect(out.ok).toBe(false);
    expect(out.error).toContain("not internal");
    expect(f.urls).toEqual([]);
  });

  it("注入 id 值 → 拒绝在发请求前", async () => {
    const f = fakeFetch(() => new Response("nope"));
    const out = await performWrite([ACK], { baseUrl: "http://127.0.0.1:8000" }, "alerts.ack", { id: "../x" }, f.impl);
    expect(out.ok).toBe(false);
    expect(f.urls).toEqual([]);
  });

  it("成功路径: POST + Bearer + body 只透传声明参数", async () => {
    const f = fakeFetch(() => new Response(JSON.stringify({ ok: true }), { status: 200 }));
    const out = await performWrite(
      [ACK],
      { baseUrl: "http://127.0.0.1:8000", token: "tk" },
      "alerts.ack",
      { id: "42", body: { note: "triaged", sneaky_admin: true } },
      f.impl,
    );
    expect(out.ok).toBe(true);
    expect(out.status).toBe(200);
    expect(f.urls[0]).toBe("http://127.0.0.1:8000/api/observability/alerts/42/ack");
    const init = f.inits[0];
    expect(init.method).toBe("POST");
    expect(init.redirect).toBe("manual");
    expect((init.headers as Record<string, string>).authorization).toBe("Bearer tk");
    expect(JSON.parse(String(init.body))).toEqual({ note: "triaged" });
  });

  it("3xx 不跟随判失败; 4xx/5xx → ok=false 带状态", async () => {
    const r3 = await performWrite([ACK], { baseUrl: "http://127.0.0.1:8000" }, "alerts.ack", { id: "1" },
      fakeFetch(() => new Response("", { status: 302 })).impl);
    expect(r3.ok).toBe(false);
    expect(r3.error).toContain("redirect 302");
    const r4 = await performWrite([ACK], { baseUrl: "http://127.0.0.1:8000" }, "alerts.ack", { id: "1" },
      fakeFetch(() => new Response("{}", { status: 402 })).impl);
    expect(r4.ok).toBe(false);
    expect(r4.status).toBe(402);
  });
});

describe("FR-9 body 过滤与审计", () => {
  it("buildBody 只留声明过的键, undefined 丢弃", () => {
    expect(buildBody(REG, { run_id: "r1", kind: "report", evil: 1, title: undefined })).toEqual({
      run_id: "r1",
      kind: "report",
    });
  });

  it("审计行 kind=writeback, 不落请求体/响应原文", async () => {
    const dir = mkdtempSync(join(tmpdir(), "ae-wb-audit-"));
    const audit = join(dir, "gateway-audit.jsonl");
    const f = fakeFetch(() => new Response("SECRET-RESPONSE-BODY", { status: 200 }));
    const out = await performWrite(
      [ACK],
      { baseUrl: "http://127.0.0.1:8000" },
      "alerts.ack",
      { id: "9", body: { note: "PRIVATE-NOTE" } },
      f.impl,
    );
    const { auditWrite } = await import("../src/writeback.js");
    auditWrite(out, audit);
    const line = JSON.parse(readFileSync(audit, "utf8").trim());
    expect(line.kind).toBe("writeback");
    expect(line.op).toBe("alerts.ack");
    expect(line.status).toBe(200);
    expect(line.bytes).toBe(Buffer.byteLength("SECRET-RESPONSE-BODY"));
    const raw = readFileSync(audit, "utf8");
    expect(raw).not.toContain("SECRET-RESPONSE-BODY");
    expect(raw).not.toContain("PRIVATE-NOTE");
  });

  it("defaultWriteOpsPath 落在 agentDir 内且与文件名约定一致", () => {
    expect(defaultWriteOpsPath("/repo/data/agent-engine/agent/")).toBe("/repo/data/agent-engine/agent/write-ops.json");
  });
});
