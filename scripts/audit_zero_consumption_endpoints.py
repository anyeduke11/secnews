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
    python scripts/audit_zero_consumption_endpoints.py --no-fix   # 旧口径 (74, 复现对照)

**v0.11.0 R1 口径修正 (RAZOR 2026-12-26 §1.1 / 决策卡 4=B 前半)** — strict 模式在
原口径之上补两类假阳性修复 (``--no-fix`` 可复现旧 74 口径):
- 假阳性① **常量基址模板**: 前端把基址抽成常量 (如 ``const SOURCES_URL =
  '/api/sources'``), 调用写 ``${SOURCES_URL}/custom`` — 字符串里没有 ``/api``
  字面量, 旧扫描认不出。修法: 先提取 ``const NAME = '/api/...'`` 常量, 把模板
  里的 ``${NAME}`` 还原为字面基址再按模板段匹配 (8 条 sources 端点由此归位)。
- 假阳性② **中段动态参数**: 前端写 ``/api/recommend/knowledge/${id}`` 对端点
  ``GET /api/recommend/{entity_type}/{entity_id}`` — 动态段在中间, 旧口径截断
  到 ``${`` 前得 ``/api/recommend/knowledge`` 无法前缀匹配。修法: 模板按 ``/``
  分段 (``${...}`` 视作单段通配), 与端点段数相等时逐段对齐; 端点 ``{param}``
  段可由模板动态段填充, 或由模板字面段填充**仅当端点该 param 之后全为 param**
  (即 param 是中段动态值, 如 recommend 的 ``knowledge`` 是 entity_type 的取值)。

**非前端消费 9 条** (MCP 工具 7 + builtin_fetch 2) 单列输出: 这些端点的消费方
是 MCP server (``MCP_TOOLS``) 与受管引擎取数白名单 (``tools_registry``), 不是
前端 — 不计入「前端消费」但仍属「有真实消费」, 报告里单列以免误读为零死面。

口径变更须知: 修前 strict=74, 修后 strict=65 (−8 常量基址 −1 中段动态), 二者
**不可混算**; 新快照见 ``docs/audit/zero_consumption_2026-12-26.json``。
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

# 字符串常量声明: const/let/var NAME = '/api/...' (前端基址常量拼接场景)
_CONST_RE = re.compile(
    r"(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*['\"](/api[/A-Za-z0-9_{}$\-.:]*)['\"]"
)
# 反引号模板字面量 (含 ${...}) / 单双引号字符串字面量 (基址或常量)
_TMPL_RE = re.compile(r"`([^`]*)`")
_STR_RE = re.compile(r"['\"](/api[^'\"]*)['\"]")


# 扫描时排除的文件: 审计脚本自身 (含 _NON_FRONTEND_CONSUMERS 与 docstring 的
# /api 样例字面量, 若把自身计入会自污染出「有消费」假阴性) — v0.11.0 R1 修正。
_SELF_PATH = Path(__file__).resolve()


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
            if p.resolve() == _SELF_PATH:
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


# ---------------------------------------------------------------------------
# v0.11.0 R1 口径修正: 常量基址模板 + 中段动态参数 (两类假阳性修复)
# ---------------------------------------------------------------------------
def scan_string_constants() -> dict[str, str]:
    """采集前端 ``const NAME = '/api/...'`` 基址常量 {NAME: base} (仅前端源码)。"""
    constants: dict[str, str] = {}
    base, patterns = CONSUMER_GLOBS[0]
    for f in _iter_files(base, patterns):
        try:
            text = _strip_comments(f.read_text(encoding="utf-8", errors="ignore"), f.suffix)
        except OSError:
            continue
        for m in _CONST_RE.finditer(text):
            constants[m.group(1)] = m.group(2)
    return constants


def _resolve_constants(text: str, constants: dict[str, str]) -> str:
    """把模板里的 ``${NAME}`` (裸标识符) 还原为常量基址字面量。"""
    for name, value in constants.items():
        text = text.replace("${" + name + "}", value)
    return text


def _template_segments(path: str) -> list[str]:
    """模板路径按 ``/`` 分段, ``${...}`` 整块视作单段 (内部斜杠不切分), 丢弃查询/锚点。"""
    out: list[str] = []
    depth = 0
    for i, c in enumerate(path):
        if c == "$" and i + 1 < len(path) and path[i + 1] == "{":
            depth += 1
            out.append("${")
            continue
        if c == "}" and depth > 0:
            depth -= 1
            out.append("}")
            continue
        if c in "?#" and depth == 0:
            break
        out.append(c)
    s = "".join(out)
    segs: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == "$" and i + 1 < n and s[i + 1] == "{":
            depth += 1
            buf.append("${")
            i += 2
            continue
        if c == "}" and depth > 0:
            depth -= 1
            buf.append("}")
            i += 1
            continue
        if c == "/" and depth == 0:
            if buf:
                segs.append("".join(buf))
                buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    if buf:
        segs.append("".join(buf))
    return segs


def scan_frontend_templates() -> list[list[str]]:
    """采集前端模板字面量段列表 (常量已还原), 供段对齐匹配。"""
    constants = scan_string_constants()
    templates: list[list[str]] = []
    base, patterns = CONSUMER_GLOBS[0]
    for f in _iter_files(base, patterns):
        try:
            text = _strip_comments(f.read_text(encoding="utf-8", errors="ignore"), f.suffix)
        except OSError:
            continue
        text = _resolve_constants(text, constants)
        raws = [m.group(1) for m in _TMPL_RE.finditer(text)]
        raws += [m.group(1) for m in _STR_RE.finditer(text)]
        for raw in raws:
            idx = raw.find("/api")
            if idx < 0:
                continue
            segs = _template_segments(raw[idx:])
            if segs and segs[0] == "api":
                templates.append(segs)
    return templates


def _path_segments(path: str) -> list[str]:
    return [s for s in path.strip("/").split("/") if s]


def _is_param(seg: str) -> bool:
    return seg.startswith("{") and seg.endswith("}")


def _seg_match(tmpl: list[str], ep: list[str]) -> bool:
    """模板段 vs 端点段对齐 (段数相等)。

    - 端点 ``{param}`` 段: 可由模板动态段 (``${...}``) 填充; 或由模板字面段填充
      **仅当端点该 param 之后全为 param** (中段动态值, 如 recommend)。
    - 端点字面段: 模板动态段不可冒充 (过松); 模板前缀动态段按字面前缀匹配。
    """
    if len(tmpl) != len(ep):
        return False
    for i, (t, e) in enumerate(zip(tmpl, ep)):
        t_dyn = t.startswith("${")
        if _is_param(e):
            if t_dyn:
                continue
            if all(_is_param(x) for x in ep[i + 1:]):
                continue
            return False
        # 端点字面段
        if t_dyn:
            return False
        if "${" in t:  # 字面前缀 + 动态后缀
            if not e.startswith(t.split("${", 1)[0]):
                return False
            continue
        if t != e:
            return False
    return True


def is_consumed_v2(
    endpoint: str,
    literals: list[tuple[str, bool]],
    templates: list[list[str]],
) -> bool:
    """旧口径 (is_consumed) 或 R1 新增的模板段对齐匹配命中即算消费。"""
    if is_consumed(endpoint, literals):
        return True
    ep_segs = _path_segments(endpoint)
    return any(_seg_match(t, ep_segs) for t in templates)


# ---------------------------------------------------------------------------
# 非前端消费 9 条分类 (MCP 工具 7 + builtin_fetch 2) — 单列, 不计入前端消费
# ---------------------------------------------------------------------------
# MCP 工具里「前端也扫不到」的消费方 = MCP_TOOLS 中的 wiki_*/kl_*/profile 等。
# 这里按端点列出非前端消费方, 供报告单列; 与 MCP_TOOLS / tools_registry 对齐。
_NON_FRONTEND_CONSUMERS: dict[str, str] = {
    # MCP 工具 7 条
    "GET /api/profile": "mcp:get_personal_profile",
    "GET /api/wiki/graph": "mcp:wiki_graph",
    "POST /api/wiki/trace": "mcp:db_trace",
    "POST /api/wiki/write": "mcp:wiki_write",
    "POST /api/mcp/kl/enqueue": "mcp:kl_enqueue",
    "GET /api/mcp/kl/status": "mcp:kl_status",
    "POST /api/mcp/kl/retry": "mcp:kl_retry",
    # builtin_fetch 取数白名单 2 条
    "GET /api/intel/detail": "builtin_fetch:intel.detail",
    "GET /api/v1/run-receipts": "builtin_fetch:run.receipt",
}


def classify_non_frontend(endpoints: list[dict]) -> list[dict]:
    """从端点全集里挑出非前端消费的端点, 附消费方 (按 ``_NON_FRONTEND_CONSUMERS``)。"""
    out: list[dict] = []
    for ep in endpoints:
        key = f"{ep['method']} {ep['path']}"
        consumer = _NON_FRONTEND_CONSUMERS.get(key)
        if consumer:
            out.append({**ep, "consumer": consumer})
    return out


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
    ap.add_argument(
        "--no-fix",
        action="store_true",
        help="关闭 R1 两类假阳性修复 (复现旧 74 口径, 仅对照用)",
    )
    args = ap.parse_args()

    endpoints = scan_endpoints()
    if args.match_mode == "baseline":
        text = scan_frontend_text()
        zero = [ep for ep in endpoints if static_prefix(ep["path"]) not in text]
    else:
        literals = scan_consumers()
        if args.no_fix:
            zero = [ep for ep in endpoints if not is_consumed(ep["path"], literals)]
        else:
            templates = scan_frontend_templates()
            zero = [
                ep for ep in endpoints
                if not is_consumed_v2(ep["path"], literals, templates)
            ]

    by_module: dict[str, int] = defaultdict(int)
    for ep in zero:
        by_module[ep["module"]] += 1
    zero.sort(key=lambda e: (e["module"], e["path"]))

    non_frontend = classify_non_frontend(endpoints)

    summary = {
        "match_mode": args.match_mode,
        "false_positive_fix": not args.no_fix,
        "endpoints_total": len(endpoints),
        "consumed": len(endpoints) - len(zero),
        "zero_consumption": len(zero),
        "zero_by_module": dict(sorted(by_module.items(), key=lambda kv: -kv[1])),
        "zero_endpoints": zero,
        # 非前端消费 9 条 (MCP 7 + builtin_fetch 2) 单列, 不计入「前端消费」
        "non_frontend_consumed": non_frontend,
        "non_frontend_consumed_count": len(non_frontend),
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"口径: {summary['match_mode']}  (假阳性修复: {summary['false_positive_fix']})")
        print(f"端点总数: {summary['endpoints_total']}")
        print(f"有消费:   {summary['consumed']}")
        print(f"零消费:   {summary['zero_consumption']}")
        print("\n零消费按模块:")
        for mod, cnt in summary["zero_by_module"].items():
            print(f"  {mod}: {cnt}")
        print("\n零消费端点清单:")
        for ep in zero:
            print(f"  [{ep['method']}] {ep['path']}  (域: {ep['module']})")
        print(f"\n非前端消费 {summary['non_frontend_consumed_count']} 条 (MCP/builtin_fetch, 不计入前端消费):")
        for ep in non_frontend:
            print(f"  [{ep['method']}] {ep['path']}  ← {ep['consumer']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
