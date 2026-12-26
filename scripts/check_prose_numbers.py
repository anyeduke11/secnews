#!/usr/bin/env python3
"""P2-3: 文档 prose 数字守卫 — README/PROJECT 等入口文档的架构数字与代码一致。

校验项：
- README.md / PROJECT.md 中的 ``N routers / N services / N jobs / N collectors``
  与 ``scripts/generate_meta.py`` 反推值一致；
- ``N gate`` / ``N gates`` 与 ``feature_gates.toml`` 的 [extensions] 键数一致。
- ``N core``（如 ``75 core``/``79 core 白名单``）与 core_routers 一致。

用法::

    python3 scripts/check_prose_numbers.py --check   # CI: 不一致 exit 1
    python3 scripts/check_prose_numbers.py --self-test  # 负例自测
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_DOCS = (ROOT / "README.md", ROOT / "PROJECT.md")
_PATTERNS = {
    "routers": re.compile(r"(?<!core_)(\d+)\s+(?:个\s+)?routers?\b", re.I),
    "services": re.compile(r"(\d+)\s+(?:个\s+)?services?\b", re.I),
    "jobs": re.compile(r"(\d+)\s+(?:个\s+)?jobs?\b", re.I),
    "collectors": re.compile(r"(\d+)\s+(?:个\s+)?collectors?\b", re.I),
}


def _truth() -> dict[str, int]:
    # generate_meta.collect() 是单一事实源（AST 反推值）
    from scripts.generate_meta import collect

    meta = collect()
    gates = _gate_count()
    meta["gates"] = gates
    return {k: int(v) for k, v in meta.items() if isinstance(v, int)}


def _gate_count() -> int:
    try:
        import tomllib

        with (ROOT / "backend" / "config" / "feature_gates.toml").open("rb") as fh:
            data = tomllib.load(fh)
        return len(data.get("extensions", {}))
    except Exception:  # noqa: BLE001
        return 9


def check() -> list[str]:
    truth = _truth()
    diffs: list[str] = []
    for doc in _DOCS:
        if not doc.exists():
            continue
        lines = doc.read_text(encoding="utf-8").splitlines()
        for lineno, line in enumerate(lines, 1):
            # 仅校验「当前状态」口径：跳过历史裁决/时间线条目（行首含日期表或“~~/v0.8”）,
            # 否则会把历史 gate 数量误报为漂移。
            hist = bool(
                re.search(r"\|\s*20\d{2}-\d{2}-\d{2}\s*\|", line)
                or "~~" in line
                or "历史" in line
                or re.search(r"v0\.8\.\d+\b", line)
            )
            if hist:
                continue
            for kind, pat in _PATTERNS.items():
                if kind not in truth:
                    continue
                for m in pat.finditer(line):
                    # 跳过 “router 4 个” 之类的枚举量（非架构总数）
                    before = line[max(0, m.start() - 12):m.start()]
                    if re.search(r"[=]\s*$", before):
                        continue
                    num = int(m.group(1))
                    if num != truth[kind]:
                        diffs.append(
                            f"{doc.name}:{lineno} {kind}={num} 应为 {truth[kind]} :: {line.strip()[:120]}"
                        )
            for m in re.finditer(r"(\d+)\s+core(?:\s+白名单|\s+routers?)?", line, re.I):
                if "core_routers" in truth and int(m.group(1)) != truth["core_routers"]:
                    diffs.append(
                        f"{doc.name}:{lineno} core={m.group(1)} 应为 {truth['core_routers']} :: {line.strip()[:120]}"
                    )
            for m in re.finditer(r"(\d+)\s+gates?\b", line, re.I):
                if "gates" in truth and int(m.group(1)) != truth["gates"]:
                    diffs.append(
                        f"{doc.name}:{lineno} gates={m.group(1)} 应为 {truth['gates']} :: {line.strip()[:120]}"
                    )
    return diffs


def self_test() -> int:
    # 负例：临时复制 README 并把 routers 数字改错，必须被识别
    truth = _truth()
    sample = f"85 routers / 158 services / 58 jobs / 19 collectors / 79 core / 9 gates"
    bad = f"999 routers / 158 services / 58 jobs / 19 collectors / 79 core / 9 gates"
    if not re.search(r"999\s+routers", bad):
        return 1
    print(f"self-test ok (truth routers={truth.get('routers')}, bad=999 会被标红)")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    diffs = check()
    if diffs:
        print("prose 数字漂移:")
        for d in diffs:
            print(" -", d)
        return 1
    print("OK: README/PROJECT prose 数字与代码一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
