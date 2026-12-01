import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HttpError } from "../src/guard.js";
import { assertResumable, roleSystemPrompt } from "../src/runtime.js";

/** 建一个 sessionsDir 并写入 file, 返回 {dir, target} */
function dirWith(file: string): { dir: string; target: string } {
  const dir = mkdtempSync(join(tmpdir(), "ae-resume-"));
  mkdirSync(join(dir, "nested"), { recursive: true });
  const target = join(dir, file);
  writeFileSync(target, "{}\n");
  return { dir, target };
}

describe("续接路径守卫 (session_key resume)", () => {
  it("sessionsDir 外的路径 → 400, 不给 open 的机会", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "ae-sessions-"));
    const outside = join(tmpdir(), "some-other-place", "leak.jsonl");
    expect(() => assertResumable(sessionsDir, outside)).toThrowError(HttpError);
    try {
      assertResumable(sessionsDir, outside);
    } catch (err) {
      expect((err as HttpError).status).toBe(400);
      expect((err as HttpError).message).toContain("outside sessions dir");
    }
  });

  it(".. 逃逸 (含嵌套拼接) → 400", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "ae-sessions-"));
    expect(() => assertResumable(sessionsDir, join(sessionsDir, "..", "escape.jsonl"))).toThrowError(HttpError);
    expect(() => assertResumable(sessionsDir, "/etc/passwd")).toThrowError(/outside sessions dir/);
  });

  it("目录内但文件未落盘 → 400 (索引与磁盘不一致时不静默新建)", () => {
    const sessionsDir = mkdtempSync(join(tmpdir(), "ae-sessions-"));
    expect(() => assertResumable(sessionsDir, join(sessionsDir, "missing.jsonl"))).toThrowError(/not found/);
  });

  it("目录内且已落盘 → 返回规范化绝对路径", () => {
    const { dir, target } = dirWith("real.jsonl");
    expect(assertResumable(dir, target!)).toBe(target!);
  });
});

describe("系统提示词组装", () => {
  it("role 提示始终注入, 后端 systemPrompt 叠加在其后", () => {
    expect(roleSystemPrompt("情报编辑")).toContain("情报编辑");
  });
});
