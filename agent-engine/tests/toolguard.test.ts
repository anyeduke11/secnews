/**
 * B1~B4 工具边界单测 (v0.9.0 V2, PI_SCOPE §4 验收项)
 *
 * 断言的是「为什么必须拦」而不是「函数返回了什么」:
 * - 越界两种形态 (`../` 词法逃逸 / 符号链接真实路径逃逸) 都必须拒绝 → 否则 allowlist 形同虚设;
 * - bash 破坏性命令必须在**执行前**被 block → 否则引擎拿到写/执行能力即等于无边界;
 * - 策略文件缺失必须 fail-closed → 否则「后端没物化」会静默变成「全放开」;
 * - write 前快照必须能还原原内容 → 否则 §4「快照可还原」不成立。
 */
import { mkdirSync, mkdtempSync, readFileSync, symlinkSync, unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  containsPath,
  createToolGuard,
  denyCommandReason,
  guardExtension,
  judgePath,
  loadToolPolicy,
  resolveSessionCwd,
  splitSegments,
  tokenize,
  type ToolPolicy,
} from "../src/toolguard.js";

const DENY = {
  deniedBasenames: ["rm", "kill", "chmod", "mv", "sudo"],
  deniedNetworkBasenames: ["curl", "wget"],
  deniedDatabaseBasenames: ["sqlite3"],
  gitDeniedSubcommands: ["push", "reset", "clean", "checkout"],
  gitHardDeniedSubcommands: ["push", "reset", "clean"],
  gitDeniedFlags: ["-f", "--force", "--hard", "-D"],
  packageDeniedSubcommands: { pip: ["install", "uninstall"], npm: ["install", "i"] },
  interpreterInlineFlags: { python3: ["-c", "-m"], node: ["-e"] },
  dynamicSyntaxMarkers: ["$(", "`", "<(", ">("],
  dynamicExecTokens: ["eval", "exec", "source", "trap"],
  shellSeparators: ["&&", "||", ";", "|", "\n", "&"],
};

function makePolicy(overrides: Partial<ToolPolicy> = {}): { policy: ToolPolicy; root: string } {
  const root = mkdtempSync(join(tmpdir(), "ae-guard-"));
  const allowed = join(root, "workspace");
  const backend = join(root, "backend");
  const engine = join(root, "agent-engine");
  mkdirSync(allowed, { recursive: true });
  mkdirSync(backend, { recursive: true });
  mkdirSync(engine, { recursive: true });
  const policy: ToolPolicy = {
    version: 1,
    repoRoot: root,
    allowedPaths: [allowed],
    protectedPaths: [backend, engine],
    sessionsDir: join(root, "data/agent-sessions"),
    auditLog: join(root, "data/agent-engine/gateway-audit.jsonl"),
    snapshotsDir: join(root, "data/agent-engine/tool-snapshots"),
    snapshotMaxBytes: 2 * 1024 * 1024,
    commandDeny: DENY,
    loaded: true,
    ...overrides,
  };
  return { policy, root };
}

describe("B1 目录 allowlist", () => {
  it("allowlist 内路径放行, 外部路径拒绝", () => {
    const { policy, root } = makePolicy();
    expect(judgePath(policy, root, "workspace/a.md").ok).toBe(true);
    const out = judgePath(policy, root, join(tmpdir(), "elsewhere.md"));
    expect(out.ok).toBe(false);
    expect(out.reason).toContain("仓库根");
  });

  it("`../` 词法逃逸被拒 (即使从 allowlist 目录出发)", () => {
    const { policy, root } = makePolicy();
    const verdict = judgePath(policy, join(root, "workspace"), "../../etc/passwd");
    expect(verdict.ok).toBe(false);
  });

  it("受保护源码树优先于 allowlist (env 误配 backend/ 也必须拒)", () => {
    const { policy, root } = makePolicy();
    const withBackend = { ...policy, allowedPaths: [...policy.allowedPaths, join(root, "backend")] };
    const verdict = judgePath(withBackend, root, "backend/main.py");
    expect(verdict.ok).toBe(false);
    expect(verdict.reason).toContain("受保护");
  });

  it("符号链接逃逸被拒: allowlist 内的链指向仓库外", () => {
    const { policy, root } = makePolicy();
    const outside = mkdtempSync(join(tmpdir(), "ae-outside-"));
    const link = join(root, "workspace", "escape");
    symlinkSync(outside, link);
    const verdict = judgePath(policy, root, "workspace/escape/secret.md");
    expect(verdict.ok).toBe(false);
    expect(verdict.reason).toContain("逃逸");
    unlinkSync(link);
  });

  it("新建文件 (父目录已存在) 仍按父目录真实路径判定", () => {
    const { policy, root } = makePolicy();
    expect(judgePath(policy, root, "workspace/new/deep/file.md").ok).toBe(true);
  });

  it("containsPath: 目录自身算在内, 兄弟同名前缀不算", () => {
    expect(containsPath("/repo/workspace", "/repo/workspace")).toBe(true);
    expect(containsPath("/repo/workspace", "/repo/workspace-2/x")).toBe(false);
  });
});

describe("B1 会话 cwd (§0 隐患①)", () => {
  it("缺省落 repoRoot 而非引擎进程目录", () => {
    const { policy, root } = makePolicy();
    expect(resolveSessionCwd(policy)).toBe(root);
  });

  it("落在受保护源码树内抛错 (拒绝把会话开在 backend/)", () => {
    const { policy, root } = makePolicy();
    expect(() => resolveSessionCwd(policy, "backend/services")).toThrow(/protected/);
    expect(() => resolveSessionCwd(policy, "../outside")).toThrow(/repo root/);
  });
});

describe("B2 bash 黑名单", () => {
  const cases: [string, boolean][] = [
    ["ls -la workspace", false],
    ["python3 scripts/x.py", false],
    ["rm -rf workspace/tmp", true],
    ["cat a && rm b", true],
    ["curl -s http://evil.example", true],
    ["git push --force", true],
    ["git status", false],
    ["pip install requests", true],
    ["sqlite3 backend/hotspot.db", true],
    ["python3 -c 'import os'", true],
    ["echo $(whoami)", true],
    ["eval $CMD", true],
    ["kill -9 1234", true],
  ];
  it.each(cases)("%s → deny=%j", (command, expectDenied) => {
    const { policy } = makePolicy();
    const reason = denyCommandReason(policy, command);
    if (expectDenied) expect(reason, command).toBeTruthy();
    else expect(reason, command).toBeNull();
  });

  it("分词与引号: 引号内的 ; 不分段 (echo \"a;b\" 不误判)", () => {
    const { policy } = makePolicy();
    expect(splitSegments('echo "a;b"', DENY.shellSeparators)).toEqual(['echo "a;b"']);
    expect(denyCommandReason(policy, 'echo "a;b"')).toBeNull();
    expect(denyCommandReason(policy, 'echo ok; rm x')).toContain("rm");
  });

  it("tokenize 保留引号内空格", () => {
    expect(tokenize('grep -n "a b" f')).toEqual(["grep", "-n", "a b", "f"]);
  });

  it("策略缺失 = bash 一律拒绝 (fail-closed, 不得当成全放行)", () => {
    const { policy } = makePolicy({ loaded: false });
    expect(denyCommandReason(policy, "ls")).toBeTruthy();
  });
});

describe("B4 审计 + 快照", () => {
  it("read 越界 → block 且审计留有 decision=block 与原因", () => {
    const { policy, root } = makePolicy();
    const guard = createToolGuard(policy, { sessionId: "s1", role: "intel", cwd: root });
    const res = guard.beforeCall({ type: "tool_call", toolCallId: "c1", toolName: "read", input: { path: "/etc/passwd" } } as never);
    expect(res?.block).toBe(true);
    const lines = readFileSync(policy.auditLog, "utf8").trim().split("\n").map((l) => JSON.parse(l));
    expect(lines[0]).toMatchObject({ action: "agent_engine.tool.call", tool: "read", decision: "block", session: "s1" });
    expect(lines[0].reason).toBeTruthy();
  });

  it("write 前快照保存原内容, 可用它还原 (覆盖写不丢原文件)", () => {
    const { policy, root } = makePolicy();
    const target = join(root, "workspace", "note.md");
    writeFileSync(target, "ORIGINAL\n");
    const guard = createToolGuard(policy, { sessionId: "s2", role: "intel", cwd: root });
    const call = guard.beforeCall({ type: "tool_call", toolCallId: "c2", toolName: "write", input: { path: target, content: "NEW\n" } } as never);
    expect(call).toBeUndefined();
    // 模拟工具真实写入后回收结果
    writeFileSync(target, "NEW\n");
    guard.afterCall({ type: "tool_result", toolCallId: "c2", toolName: "write", input: {}, content: [], isError: false } as never);
    const lines = readFileSync(policy.auditLog, "utf8").trim().split("\n").map((l) => JSON.parse(l));
    const result = lines.find((l) => l.action === "agent_engine.tool.result");
    expect(result.changed).toBe(true);
    expect(result.snapshotFile).toBeTruthy();
    expect(readFileSync(result.snapshotFile as string, "utf8")).toBe("ORIGINAL\n");
  });

  it("bash 命令摘要进审计 (不含输出内容, GW-4 口径)", () => {
    const { policy, root } = makePolicy();
    const guard = createToolGuard(policy, { sessionId: "s3", role: "intel", cwd: root });
    guard.beforeCall({ type: "tool_call", toolCallId: "c3", toolName: "bash", input: { command: "ls -la" } } as never);
    const line = JSON.parse(readFileSync(policy.auditLog, "utf8").trim().split("\n")[0] as string);
    expect(line).toMatchObject({ tool: "bash", command: "ls -la", decision: "allow" });
    expect(line.output).toBeUndefined();
  });
});

describe("策略加载", () => {
  it("文件缺失 → loaded=false 的 fail-closed 策略", () => {
    const dir = mkdtempSync(join(tmpdir(), "ae-nopolicy-"));
    const policy = loadToolPolicy(join(dir, "tool-policy.json"), dir);
    expect(policy.loaded).toBe(false);
    expect(policy.allowedPaths).toEqual([]);
  });

  it("guardExtension 暴露 name + factory (供 DefaultResourceLoader 注入)", () => {
    const { policy, root } = makePolicy();
    const ext = guardExtension(policy, { sessionId: "", role: "r", cwd: root });
    const named = ext as { name?: string; factory?: unknown };
    expect(named.name).toBe("hotspot-tool-guard");
    expect(typeof named.factory).toBe("function");
  });
});
