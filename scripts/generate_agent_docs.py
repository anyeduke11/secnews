#!/usr/bin/env python3
"""generate_agent_docs.py — 指令文件单一源门禁 (v0.9.0 B-7)

背景
----
技术原则六「指令文件单一源」: AGENTS.md 是现行规则的唯一主人, CLAUDE.md 的
同一规则块须由它生成, 保证「两文件规则差异 = 0」
(docs/audit/FULLSITE_AUDIT_2026-12-05.md §6.2)。

机制
----
根 AGENTS.md 与 CLAUDE.md 各含一段由下列标记包围的「共享执行规则」:

    <!-- SHARED-RULES:START -->
    ... (由 AGENTS.md 主副本生成, CLAUDE.md 副本禁止手改) ...
    <!-- SHARED-RULES:END -->

- `--check` (默认): 比较两文件的块内容, 不一致 → exit 1 (CI 阻断); 缺标记 → exit 2。
- `--fix`: 把 AGENTS.md 的块原样写入 CLAUDE.md (生成), 幂等。

用法
----
    python scripts/generate_agent_docs.py --check   # CI / 本地门禁
    python scripts/generate_agent_docs.py --fix     # 根 AGENTS.md 改动后同步
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "AGENTS.md"
CLAUDE = ROOT / "CLAUDE.md"

START = "<!-- SHARED-RULES:START -->"
END = "<!-- SHARED-RULES:END -->"
_BLOCK = re.compile(re.escape(START) + r"(.*?)" + re.escape(END), re.DOTALL)


def extract_block(path: Path) -> str | None:
    """返回两标记之间的正文 (不含标记); 缺文件/缺标记返回 None。"""
    if not path.exists():
        return None
    m = _BLOCK.search(path.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def check() -> int:
    agents_block = extract_block(AGENTS)
    claude_block = extract_block(CLAUDE)
    if agents_block is None:
        print(f"ERROR: {AGENTS.name} 缺少 {START} / {END} 标记", file=sys.stderr)
        return 2
    if claude_block is None:
        print(f"ERROR: {CLAUDE.name} 缺少 {START} / {END} 标记", file=sys.stderr)
        return 2
    if agents_block.strip() != claude_block.strip():
        print(
            "MISMATCH: AGENTS.md 与 CLAUDE.md 的共享规则块不一致 "
            "(运行 `python scripts/generate_agent_docs.py --fix` 同步)",
            file=sys.stderr,
        )
        return 1
    print("OK: AGENTS.md 与 CLAUDE.md 共享规则块一致")
    return 0


def fix() -> int:
    agents_block = extract_block(AGENTS)
    if agents_block is None:
        print(f"ERROR: {AGENTS.name} 缺少 {START} / {END} 标记", file=sys.stderr)
        return 2
    if not CLAUDE.exists():
        print(f"ERROR: {CLAUDE.name} 不存在", file=sys.stderr)
        return 2
    text = CLAUDE.read_text(encoding="utf-8")
    if not _BLOCK.search(text):
        print(f"ERROR: {CLAUDE.name} 缺少 {START} / {END} 标记", file=sys.stderr)
        return 2
    new_text = _BLOCK.sub(lambda _m: START + agents_block + END, text, count=1)
    if new_text == text:
        print("OK: CLAUDE.md 共享规则块已与 AGENTS.md 一致 (无变更)")
        return 0
    CLAUDE.write_text(new_text, encoding="utf-8")
    print("FIXED: 已把 AGENTS.md 共享规则块写入 CLAUDE.md")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="AGENTS.md ↔ CLAUDE.md 共享规则块单一源门禁")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="校验两文件规则块一致 (默认)")
    g.add_argument("--fix", action="store_true", help="从 AGENTS.md 生成 CLAUDE.md 规则块")
    args = ap.parse_args()
    return fix() if args.fix else check()


if __name__ == "__main__":
    raise SystemExit(main())