"""零消费端点冻结清单 — 只读审计 (C-5, v0.9.0 R2).

口径 (与 docs/audit/FULLSITE_AUDIT_2026-12-05.md P2-BE 对齐):
- 端点全集 = 生产 app 的 OpenAPI 面 (``backend.main.app.openapi()["paths"]``,
  path+method 逐 operation 计数 — 含聚合 include 的带前缀子路由);
- 「有消费」= 前端生产源码 (``frontend/src/**/*.ts(x)``, 排除 *.test.*)
  或仓内运维脚本 (``scripts/**``) 中出现的 ``/api`` 字面量可匹配该端点;
- 匹配保守化 (宁可多算消费, 不误杀): 参数段 ``{x}`` 视为通配; 字面量
  截断到 ``${`` 前 (动态拼接的前缀), 端点路径以该前缀开头即算消费。

只读: 仅文件读取 + 应用装配 (不写 DB、不改任何文件); 恒 exit 0。

用法::

    python scripts/audit_zero_consumption_endpoints.py            # 人类可读
    python scripts/audit_zero_consumption_endpoints.py --json     # 机器可读
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONSUMER_GLOBS = (
    (ROOT / "frontend" / "src", ("*.ts", "*.tsx")),
    (ROOT / "scripts", ("*.py", "*.sh")),
    # runbook/admin 文档中的 curl/运维面 = 运维消费证据 (审计未证实项 #5 的口径)
    (ROOT / "docs", ("RUNBOOK.md", "ADMIN_MANUAL.md", "V0.8_USER_GUIDE.md")),
)
_SKIP_TEST = re.compile(r"\.(test|spec)\.(ts|tsx)$")


def _iter_files(base: Path, patterns: tuple[str, ...]):
    if not base.exists():
        return
    seen: set[Path] = set()
    for pat in patterns:
        for p in base.rglob(pat):
            if p in seen or "node_modules" in p.parts or "__pycache__" in p.parts:
                continue
            if _SKIP_TEST.search(p.name):
                continue
            seen.add(p)
            yield p


def scan_endpoints() -> list[dict]:
    """生产 app OpenAPI 面 → (path, method) operation 清单。"""
    sys.path.insert(0, str(ROOT))
    from backend.main import app  # noqa: PLC0415 — 惰性导入: 装配生产路由面

    endpoints: list[dict] = []
    for path, ops in sorted(app.openapi()["paths"].items()):
        segs = [s for s in path.strip("/").split("/") if s]
        domain = segs[1] if len(segs) > 1 and segs[0] == "api" else (segs[0] if segs else "root")
        for method in sorted(ops):
            endpoints.append({
                "path": path,
                "method": method.upper(),
                "module": domain,
            })
    return endpoints


_LITERAL_RE = re.compile(r"(/api[/A-Za-z0-9_{}$\-.:]*)")
_DYNAMIC_CUT = re.compile(r"\$\{.*$")


def _strip_comments(text: str, suffix: str) -> str:
    """剥离注释再提取字面量 — 文档/注释里写的路径不是消费证据。"""
    if suffix in (".ts", ".tsx"):
        text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
        # 行注释需前置空白/行首, 避免误伤 https://
        text = re.sub(r"(^|[\s;])//[^\n]*", r"\1", text, flags=re.M)
    elif suffix in (".py", ".sh"):
        text = re.sub(r"(^|\s)#[^\n]*", r"\1", text, flags=re.M)
    return text


def scan_consumers() -> list[tuple[str, bool]]:
    """采集消费字面量 [(路径, 是否动态前缀)]。

    动态前缀 (原串含 ``${...}``) 允许按前缀匹配端点; 静态字面量必须
    精确匹配 (参数段通配), 否则 ``/api`` 或 ``/api/v1`` 这类基址会把
    整个子树误判为「有消费」。
    """
    literals: list[tuple[str, bool]] = []
    seen: set[tuple[str, bool]] = set()
    for base, patterns in CONSUMER_GLOBS:
        for f in _iter_files(base, patterns):
            try:
                text = _strip_comments(
                    f.read_text(encoding="utf-8", errors="ignore"), f.suffix
                )
            except OSError:
                continue
            for m in _LITERAL_RE.finditer(text):
                raw = m.group(1)
                dynamic = False
                # 截断到查询串/锚点/动态拼接前
                for sep in ("?", "#"):
                    raw = raw.split(sep, 1)[0]
                if "${" in raw:
                    raw = _DYNAMIC_CUT.sub("", raw)
                    dynamic = True
                raw = raw.rstrip("/") or raw
                if raw.startswith("/api") and (raw, dynamic) not in seen:
                    seen.add((raw, dynamic))
                    literals.append((raw, dynamic))
    return literals


def _endpoint_pattern(path: str) -> re.Pattern:
    """`{param}` → 单段通配; 其余字符转义。"""
    parts = re.split(r"(\{[^}]+\})", path)
    out = []
    for part in parts:
        if part.startswith("{") and part.endswith("}"):
            out.append(r"[^/]+")
        else:
            out.append(re.escape(part))
    return re.compile("^" + "".join(out) + "$")


def is_consumed(endpoint: str, literals: list[tuple[str, bool]]) -> bool:
    pattern = _endpoint_pattern(endpoint)
    ep_norm = endpoint.rstrip("/") or "/"
    for lit, dynamic in literals:
        lit_norm = lit.rstrip("/") or "/"
        if pattern.match(lit_norm):
            return True
        # 仅动态前缀 (模板串截断) 允许前缀匹配: /api/x/ ⇒ /api/x/{id}
        if dynamic and lit_norm.startswith("/api") and (
            ep_norm == lit_norm or ep_norm.startswith(lit_norm + "/")
        ):
            return True
    return False


def static_prefix(path: str) -> str:
    """端点静态前缀 (到第一个 { 前, 去尾斜杠) — 审计基线口径。"""
    cut = path.split("{", 1)[0].rstrip("/")
    return cut or "/"


def scan_frontend_text() -> str:
    """前端非测试源码全文 (剥注释) — 审计基线「静态前缀 0 次出现」口径。"""
    chunks: list[str] = []
    base, patterns = CONSUMER_GLOBS[0]
    for f in _iter_files(base, patterns):
        try:
            chunks.append(_strip_comments(f.read_text(encoding="utf-8", errors="ignore"), f.suffix))
        except OSError:
            continue
    return "\n".join(chunks)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument(
        "--match-mode",
        choices=("strict", "baseline"),
        default="strict",
        help="strict=精确/动态前缀匹配 (默认); baseline=审计原口径 (前端静态前缀 0 次出现)",
    )
    args = ap.parse_args()

    endpoints = scan_endpoints()
    if args.match_mode == "baseline":
        text = scan_frontend_text()
        zero = [ep for ep in endpoints if static_prefix(ep["path"]) not in text]
    else:
        literals = scan_consumers()
        zero = [ep for ep in endpoints if not is_consumed(ep["path"], literals)]

    by_module: dict[str, int] = defaultdict(int)
    for ep in zero:
        by_module[ep["module"]] += 1
    zero.sort(key=lambda e: (e["module"], e["path"]))

    summary = {
        "match_mode": args.match_mode,
        "endpoints_total": len(endpoints),
        "consumed": len(endpoints) - len(zero),
        "zero_consumption": len(zero),
        "zero_by_module": dict(sorted(by_module.items(), key=lambda kv: -kv[1])),
        "zero_endpoints": zero,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"口径: {summary['match_mode']}")
        print(f"端点总数: {summary['endpoints_total']}")
        print(f"有消费:   {summary['consumed']}")
        print(f"零消费:   {summary['zero_consumption']}")
        print("\n零消费按模块:")
        for mod, cnt in summary["zero_by_module"].items():
            print(f"  {mod}: {cnt}")
        print("\n零消费端点清单:")
        for ep in zero:
            print(f"  [{ep['method']}] {ep['path']}  (域: {ep['module']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
