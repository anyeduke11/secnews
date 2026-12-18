#!/usr/bin/env python3
"""generate_meta.py — 从代码 AST 反推架构数字 + core 路径分类 + draft 规划登记校验。

主要职责：

1. **架构数字反推** (CI 校验 docs/ARCHITECTURE.md 与代码 AST 一致；D-4 起
   覆盖 jobs / collectors / routers / services / core_routers / migrations /
   mcp_tools 七量 × 「模块地图」槽位 + L7「数字口径」行双槽位源)
2. **core 路径分类 (--classify)** (v0.6+): 读取仓库根 core.include / core.exclude
   (gitignore-style glob), 对传入路径逐个判定 core|non-core;
   任一命中即整体为 core (CI 据此走完整门)。core.include 缺失时回退到
   v0.4.3 core/extension 软分层隐式约定的核心目录, 打一次性 WARN。
3. **draft 规划登记校验 (v0.6+)**: 扫描 docs/*.md 顶部 frontmatter,
   对 status: draft 的规划文档校验 docs/ARCHITECTURE.md 是否含
   backticked ``docs/<filename>.md`` 引用; 缺失即 CI reject。
   目的: 让规划文档与代码实现处于同一 review 视野。

用法::

    python scripts/generate_meta.py                          # 架构数字 JSON 到 stdout
    python scripts/generate_meta.py --fix                    # 反推值写回 ARCHITECTURE.md 槽位 + AGENTS.md 声明 (幂等)
    python scripts/generate_meta.py --check                  # 只读校验, 不一致 exit 1
    python scripts/generate_meta.py --drafts-only            # 仅输出 draft 规划清单 (JSON)
    python scripts/generate_meta.py --classify <path>...     # 单路径分类, 输出 core|non-core
    git diff --name-only origin/main | python scripts/generate_meta.py --classify --batch
                                                             # 批量: 任一 core → exit 0 (core), 否则 exit 1 (non-core)

docs/ARCHITECTURE.md 与各 AGENTS.md 中的架构数字由本脚本 AST 反推维护:
`--fix` 是唯一合法写入方 (DEV-0242 前该能力缺失, 文档声称"自动维护"
但实现只打印/校验 — 手改是当时唯一修复途径, 与"禁止手改"自相矛盾)。
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# DEV-0532: 按域注册方法搬进 job_registration.py (scheduler.py 体积守卫),
# add_job 现在分布在两个文件 —— 只扫 scheduler.py 会把 jobs 反推成 0,
# 让文档数字与 CI 门一起假绿。两个文件合计才是真实注册数。
SCHEDULER_SOURCES: tuple[Path, ...] = (
    ROOT / "backend" / "scheduler" / "scheduler.py",
    ROOT / "backend" / "scheduler" / "job_registration.py",
)
API_INIT = ROOT / "backend" / "api" / "__init__.py"
# P0-2 (v0.6.2): register_routers 已拆为薄壳, 实际注册在 _registry.register_all
# 此处显式登记多文件以保持数字稳定, 禁止仅扫描单文件绕过 CI。
# DEV-0287 (D5): _registry.py 再拆三半区 (core/flags/extensions), 注册调用分散,
# 全部登记 (注册点文件清单如实更新, 非绕过)。
API_ROUTER_SOURCES: tuple[Path, ...] = (
    API_INIT,
    ROOT / "backend" / "api" / "_registry.py",
    ROOT / "backend" / "api" / "_registry_core.py",
    ROOT / "backend" / "api" / "_registry_flags.py",
    ROOT / "backend" / "api" / "_registry_extensions.py",
)
COLLECTORS = ROOT / "backend" / "collectors"
SERVICES = ROOT / "backend" / "services"
CORE_ROUTERS_PY = ROOT / "backend" / "core" / "routers.py"
ARCHITECTURE = ROOT / "docs" / "ARCHITECTURE.md"
DOCS_DIR = ROOT / "docs"

# frontmatter 字段匹配 (key: value 每行一条)。
_FRONTMATTER_FIELD = re.compile(
    r"^\s*(?P<key>[a-zA-Z_][a-zA-Z0-9_-]*)\s*:\s*(?P<val>.*?)\s*$",
    re.MULTILINE,
)
# ARCHITECTURE.md 中 backticked 的 docs/<filename>.md 引用。
_ARCH_DOC_REF = re.compile(r"`(docs/[^`\s]+\.md)`")

CORE_INCLUDE = ROOT / "core.include"
CORE_EXCLUDE = ROOT / "core.exclude"

# AGENTS.md 数字/版本一致性校验 (v0.7+) 的受管文档集合。
# CLAUDE.md 在列 (DEV-0242): 它是根 AGENTS.md 的镜像, 同样携带 `N <kind>`
# 架构数字声明 — 此前未纳管导致 check 全绿而 CLAUDE.md 停留在旧值。
# README.md / PROJECT.md 在列: 同为携带 `N <kind>` 的 living doc, 未纳管时
# 对其改动失明 (对抗性审查 E1 消融实证 — 改未纳管文件 check 仍 PASS)。
# 注意: AGENTS.md 必须保持 index 0 — check_agents_version() 只读 [0]。
AGENTS_DOC_SOURCES: tuple[Path, ...] = (
    ROOT / "AGENTS.md",
    ROOT / "CLAUDE.md",
    ROOT / "backend" / "api" / "AGENTS.md",
    ROOT / "backend" / "services" / "AGENTS.md",
    ROOT / "scripts" / "AGENTS.md",
    ROOT / "README.md",
    ROOT / "PROJECT.md",
)
# `N routers` / `N services` / `N jobs` / `N collectors` (可带 "个")。
# 另有两处措辞按真值归一 (对抗性审查 R2 发现 — 此前逃逸正则, 手改才漂移):
#   - `N include_router`      → routers        (CLAUDE.md 架构树用词)
#   - `N [个] core router(s)` → core_routers   (backend/api/AGENTS.md; 独立量≠routers)
_AGENTS_NUM = re.compile(
    r"(?P<num>\d+)\s*(?:个\s*)?"
    r"(?P<kind>core\s+routers?|routers?|services?|jobs?|collectors?|include_routers?)\b"
)
_KIND_KEY = {
    "router": "routers", "routers": "routers",
    "service": "services", "services": "services",
    "job": "jobs", "jobs": "jobs",
    "collector": "collectors", "collectors": "collectors",
    "include_router": "routers", "include_routers": "routers",
    "core router": "core_routers", "core routers": "core_routers",
}
VERSION_PY = ROOT / "backend" / "version.py"
_AGENTS_VERSION = re.compile(
    r"当前状态\s*\(\s*\d{4}-\d{2}-\d{2}\s*,\s*v(?P<version>[0-9][0-9.]*)\s*\)"
)

# 回退: core.include 缺失时使用的硬编码核心目录
# 这是 v0.4.3 core/extension 软分层的隐式约定, 与 core.include 头部注释一致
_FALLBACK_CORE_DIRS: tuple[str, ...] = (
    "backend/services/",
    "backend/domain/",
    "backend/repository/",
    "backend/collectors/",
    "backend/parsers/",
    "backend/quality/",
    "backend/scheduler/",
    "backend/security/",
    "backend/api/",
    "backend/core/",
    "backend/extensions/",
    "frontend/src/",
)


def count_jobs() -> int:
    n = 0
    for path in SCHEDULER_SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_job"
            ):
                n += 1
    return n


def count_collectors() -> int:
    n = 0
    for py in sorted(COLLECTORS.glob("*.py")):
        if py.name == "__init__.py":
            continue
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    name = base.id if isinstance(base, ast.Name) else ""
                    if name == "BaseCollector":
                        n += 1
    return n


def count_routers() -> int:
    """扫描 API 入口文件, 数 app.include_router 调用总数。

    多源扫描: backend/api/__init__.py (薄壳) + backend/api/_registry.py (P0-2 拆分后)。
    """
    n = 0
    for src in API_ROUTER_SOURCES:
        if not src.exists():
            continue
        tree = ast.parse(src.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "include_router"
            ):
                n += 1
    return n


def count_services() -> int:
    return len(list(SERVICES.glob("*.py"))) - 1  # 减去 __init__.py


def count_core_routers() -> int:
    """AST 反推 backend/core/routers.py 的 CORE_ROUTERS 白名单项数。

    CORE_ROUTERS 是 `frozenset({...})` 字面量; 数其 set 元素个数。这是
    一个独立量, 与 count_routers() (全部 include_router 调用数) 不等 —
    前者是 core 白名单项数 (供 backend/api/AGENTS.md `N 个 core router` 声明),
    后者是注册调用总数。CORE_ROUTERS 缺失时返回 0 (会让 check 立刻 MISMATCH,
    失败不静默)。
    """
    if not CORE_ROUTERS_PY.exists():
        return 0
    tree = ast.parse(CORE_ROUTERS_PY.read_text(encoding="utf-8"))
    for node in tree.body:
        targets: tuple = ()
        if isinstance(node, ast.Assign):
            targets = tuple(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets = (node.target,)
        if not any(isinstance(t, ast.Name) and t.id == "CORE_ROUTERS" for t in targets):
            continue
        value = node.value
        if (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Name)
            and value.func.id == "frozenset"
            and value.args
            and isinstance(value.args[0], ast.Set)
        ):
            return len(value.args[0].elts)
    return 0


def count_migrations() -> int:
    """migrations/*.sql 文件数 — ARCHITECTURE.md 数字口径线「迁移 N 文件」口径
    (含 up/down 双文件, 与 D-4 前人工口径一致)。"""
    return len(list((ROOT / "backend" / "repository" / "migrations").glob("*.sql")))


def count_mcp_tools() -> int:
    """AST 反推 backend/api/mcp_types.py 的 MCP_TOOLS 列表元素数 —
    数字口径线「MCP N」口径 (与 test_mcp_server 21 断言同源)。"""
    path = ROOT / "backend" / "api" / "mcp_types.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "MCP_TOOLS"
                    and isinstance(node.value, (ast.List, ast.Tuple))
                ):
                    return len(node.value.elts)
    return 0


def collect() -> dict:
    return {
        "jobs": count_jobs(),
        "collectors": count_collectors(),
        "routers": count_routers(),
        "services": count_services(),
        "core_routers": count_core_routers(),
        "migrations": count_migrations(),
        "mcp_tools": count_mcp_tools(),
    }


def parse_doc_numbers(text: str) -> dict:
    """提取 ARCHITECTURE.md 对每个 key 声明的全部数字（与 collect() 的 key 对应）。

    槽位有两处（D-4 / v0.9.0 R3: 数字口径全覆盖, 根治「门绿而口径线漂移」）:
    1. 「模块地图」图内数字 — `_ARCH_NUM_PATTERNS` (全文搜索);
    2. L7 「> 数字口径：」行 — `_CALIBER_PATTERNS` (限定该行内搜索)。

    返回 dict[key, tuple[int, ...]] — 同一 key 的全部声明值; --check 要求
    每个声明值都等于 AST 反推值, 任一处漂移即报 (pytest / vitest 非 AST
    反推口径, 不在槽位内, 保持人工维护)。
    """
    claims: dict[str, list[int]] = {}
    for key, pat in _ARCH_NUM_PATTERNS.items():
        m = pat.search(text)
        if m:
            claims.setdefault(key, []).append(int(m.group("num")))
    cm = _CALIBER_LINE.search(text)
    if cm:
        body = cm.group("body")
        for key, pat in _CALIBER_PATTERNS.items():
            m = pat.search(body)
            if m:
                claims.setdefault(key, []).append(int(m.group("num")))
    return {k: tuple(v) for k, v in claims.items()}


# ARCHITECTURE.md 数字槽位 — parse_doc_numbers (check) 与 fix_doc_numbers (--fix)
# 必须共用同一组模式: 否则会出现 "check 报的漂移 --fix 修不掉" 的二次漂移。
# 命名组: pre/num/post — fix 只重写 num, 前后文原样保留。
_ARCH_NUM_PATTERNS: dict[str, re.Pattern] = {
    "jobs": re.compile(r"(?P<pre>scheduler/\s*)(?P<num>\d+)(?P<post>\s*job)"),
    "collectors": re.compile(r"(?P<pre>)(?P<num>\d+)(?P<post>\s*个\s*BaseCollector)"),
    "routers": re.compile(r"(?P<pre>api/\s*)(?P<num>\d+)(?P<post>\s*router)"),
    "services": re.compile(r"(?P<pre>services/\s*)(?P<num>\d+)(?P<post>\s*)"),
}

# ARCHITECTURE.md 「> 数字口径：」行槽位 (D-4 / v0.9.0 R3): migrations /
# core_routers / mcp_tools 已入 AST 反推 (count_migrations /
# count_core_routers / count_mcp_tools), 该行此前只靠人工同步, 现与
# parse_doc_numbers / fix_doc_numbers 共用同一组模式钉进门禁。
# 口径行格式约定: 每 key 一个「词 + 空格 + 数字」槽位; parse 取每个 key 的
# 首个匹配, fix 也只重写首个匹配 (count=1) — parse/fix 对称, 行内其余叙述
# 若误写「词 + 数字」形态会被 check 忽略但不被 --fix 改写。
_CALIBER_LINE = re.compile(r"^> 数字口径：(?P<body>.*)$", re.MULTILINE)
_CALIBER_PATTERNS: dict[str, re.Pattern] = {
    "migrations": re.compile(r"(?P<pre>迁移 )(?P<num>\d+)(?= 文件)"),
    "routers": re.compile(r"(?P<pre>(?<!core_)routers )(?P<num>\d+)"),
    "jobs": re.compile(r"(?P<pre>jobs )(?P<num>\d+)"),
    "collectors": re.compile(r"(?P<pre>collectors )(?P<num>\d+)"),
    "services": re.compile(r"(?P<pre>services )(?P<num>\d+)"),
    "core_routers": re.compile(r"(?P<pre>core_routers )(?P<num>\d+)"),
    "mcp_tools": re.compile(r"(?P<pre>MCP )(?P<num>\d+)"),
}


def fix_doc_numbers(actual: dict) -> list[str]:
    """把 docs/ARCHITECTURE.md 数字槽位写回 AST 反推值 (--fix)。

    与 parse_doc_numbers 共用 _ARCH_NUM_PATTERNS, 幂等。返回变更描述列表
    (空 = 已一致, 无写入)。变更按「文本实际变化」判定 — 值已正确的槽位
    不虚报 (subn 的 n 是匹配数, 不能当变更数用)。
    """
    if not ARCHITECTURE.exists():
        return [f"ERROR: {ARCHITECTURE} not found (skip)"]
    text = ARCHITECTURE.read_text(encoding="utf-8")
    changed: list[str] = []
    new_text = text
    for key, pat in _ARCH_NUM_PATTERNS.items():
        val = str(actual[key])
        candidate = pat.sub(lambda m: f"{m.group('pre')}{val}{m.group('post')}", new_text)
        if candidate != new_text:
            changed.append(f"docs/ARCHITECTURE.md: {key} → {val}")
            new_text = candidate
    # 「数字口径」行槽位 (D-4): 与 parse_doc_numbers 共用 _CALIBER_PATTERNS,
    # 仅重写每 key 首个匹配, 幂等。
    cm = _CALIBER_LINE.search(new_text)
    if cm:
        body = cm.group("body")
        new_body = body
        for key, pat in _CALIBER_PATTERNS.items():
            if key not in actual:
                continue
            val = str(actual[key])
            candidate = pat.sub(lambda m: f"{m.group('pre')}{val}", new_body, count=1)
            if candidate != new_body:
                changed.append(f"docs/ARCHITECTURE.md 数字口径线: {key} → {val}")
                new_body = candidate
        if new_body != body:
            new_text = (
                new_text[: cm.start("body")] + new_body + new_text[cm.end("body") :]
            )
    if new_text != text:
        ARCHITECTURE.write_text(new_text, encoding="utf-8")
    return changed


def fix_agents_numbers(actual: dict) -> list[str]:
    """把各 AGENTS.md / CLAUDE.md 中 `N <kind>` 声明写回反推值 (--fix)。

    与 check_agents_numbers 共用 _AGENTS_NUM 模式 — check 认定的每处声明,
    --fix 都会写回; 幂等。返回变更描述列表 (空 = 已一致)。
    """
    changed: list[str] = []
    for path in AGENTS_DOC_SOURCES:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")

        def _repl(m: re.Match) -> str:
            val = str(actual[_KIND_KEY[m.group("kind")]])
            return val + m.group(0)[len(m.group("num")):]

        new_text = _AGENTS_NUM.sub(_repl, text)
        if new_text != text:
            path.write_text(new_text, encoding="utf-8")
            changed.append(f"{path.relative_to(ROOT).as_posix()}: N <kind> 声明 → 反推值")
    return changed


# --------------------------------------------------------------------------- #
# AGENTS.md 数字/版本一致性校验 (v0.7+)
# --------------------------------------------------------------------------- #


def check_agents_numbers(actual: dict) -> list[tuple[str, str, int, int]]:
    """扫描各 AGENTS.md 中 `N <kind>` 形式的架构数字声明。

    返回不一致项 [(relpath, kind, doc_value, actual_value), ...]。
    """
    bad: list[tuple[str, str, int, int]] = []
    for path in AGENTS_DOC_SOURCES:
        if not path.exists():
            continue
        rel = path.relative_to(ROOT).as_posix()
        for m in _AGENTS_NUM.finditer(path.read_text(encoding="utf-8")):
            key = _KIND_KEY[m.group("kind")]
            doc_val = int(m.group("num"))
            if doc_val != actual[key]:
                bad.append((rel, key, doc_val, actual[key]))
    return bad


def get_app_version() -> str | None:
    """AST 提取 backend/version.py 的 APP_VERSION 字符串常量; 缺失返回 None。"""
    if not VERSION_PY.exists():
        return None
    tree = ast.parse(VERSION_PY.read_text(encoding="utf-8"))
    for node in tree.body:
        targets: tuple = ()
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = (node.target,)
        for target in targets:
            if isinstance(target, ast.Name) and target.id == "APP_VERSION":
                value = node.value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    return value.value
    return None


def check_agents_version() -> list[str]:
    """根 AGENTS.md 头部 `当前状态 (date, vX.Y.Z)` 必须与 version.py 一致。"""
    app_version = get_app_version()
    agents_md = AGENTS_DOC_SOURCES[0]
    if app_version is None or not agents_md.exists():
        return []
    m = _AGENTS_VERSION.search(agents_md.read_text(encoding="utf-8"))
    if m is None:
        return [
            "AGENTS.md 头部缺 `当前状态 (YYYY-MM-DD, vX.Y.Z)` 声明 — "
            "该形态是版本门禁的锚点，缺失即视为门禁失效"
        ]
    if m.group("version") != app_version:
        return [
            f"AGENTS.md 头部声明 v{m.group('version')} vs backend/version.py v{app_version}"
        ]
    return []


# --------------------------------------------------------------------------- #
# Draft 规划登记校验 (v0.6+ 增量)
# --------------------------------------------------------------------------- #


def parse_frontmatter(path: Path) -> dict:
    """读取文档顶部 YAML frontmatter, 返回 key→value 字典。

    零依赖逐行解析:
      - 第一行必须是 ``---`` (YAML 起始)
      - 直至下一个 ``---`` 之间的 ``key: value`` 行被收集
      - 字段值一律按 ``;`` 拆分为列表 (单值→1 元素列表),
        这样调用方拿到的类型稳定。
      - 无 frontmatter 或解析失败 → 空 dict。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        return {}
    fm: dict = {}
    for raw in lines[1:end]:
        m = _FRONTMATTER_FIELD.match(raw)
        if not m:
            continue
        key = m.group("key").lower()
        val = [v.strip() for v in m.group("val").split(";") if v.strip()]
        fm[key] = val
    return fm


def is_draft_planning_doc(path: Path) -> bool:
    """文档头部 frontmatter 是否声明 status: draft。"""
    fm = parse_frontmatter(path)
    status = fm.get("status", [])
    if isinstance(status, list):
        return "draft" in status
    return status == "draft"


def iter_planning_docs(docs_dir: Path = DOCS_DIR) -> Iterable[Path]:
    """遍历 docs/*.md, 仅返回含 frontmatter 的 .md。"""
    for path in sorted(docs_dir.glob("*.md")):
        if parse_frontmatter(path):
            yield path


def _first_scalar(values: list, default: str = "") -> str:
    """frontmatter 标量字段 (target_version/phase) 取首元素。"""
    return values[0] if isinstance(values, list) and values else default


def collect_planning_drafts(docs_dir: Path = DOCS_DIR) -> list:
    """收集所有 draft 状态的规划文档, 按文件名字母序返回。"""
    drafts = []
    for path in sorted(set(iter_planning_docs(docs_dir))):
        if not is_draft_planning_doc(path):
            continue
        fm = parse_frontmatter(path)
        drafts.append(
            {
                "filename": path.name,
                "relpath": f"docs/{path.name}",
                "target_version": _first_scalar(fm.get("target_version", [])),
                "related_code": fm.get("related_code", []),
                "depends_on": fm.get("depends_on", []),
                "phase": _first_scalar(fm.get("phase", [])),
            }
        )
    return drafts


def parse_architecture_registry(arch_text: str) -> set:
    """从 ARCHITECTURE.md 中提取所有 backticked docs 引用集合。

    不限定特定表格/章节 —— 任何以反引号包围的 docs/<name>.md
    形式均视作已登记。这样 §9.1 表格、行文中的引用均自动覆盖。
    """
    return set(_ARCH_DOC_REF.findall(arch_text))


def check_drafts_registration(arch_text: str, drafts: list) -> list:
    """返回未在 ARCHITECTURE.md 中登记的 draft 文档 relpath 列表。"""
    registry = parse_architecture_registry(arch_text)
    return [d["relpath"] for d in drafts if d["relpath"] not in registry]


def check(actual: dict) -> int:
    if not ARCHITECTURE.exists():
        print(f"ERROR: {ARCHITECTURE} not found", file=sys.stderr)
        return 1
    arch_text = ARCHITECTURE.read_text(encoding="utf-8")

    # 1) 架构数字 vs 文档声明 (模块地图槽位 + 数字口径线; doc[k] 为 key k 的
    # 全部声明值 tuple — 任一处 ≠ 反推值即 MISMATCH, D-4 根治口径线漂移盲区。
    # doc.get(k): actual 仍可能含 ARCHITECTURE.md 未设槽位的量 — 无槽位即跳过)。
    doc = parse_doc_numbers(arch_text)
    mismatches = {
        k: (actual[k], doc[k])
        for k in actual
        if doc.get(k) and any(v != actual[k] for v in doc[k])
    }

    # 2) draft 文档登记校验
    drafts = collect_planning_drafts()
    missing = check_drafts_registration(arch_text, drafts)

    # 3) scoped AGENTS.md 数字一致性校验 (v0.7+)
    agents_bad = check_agents_numbers(actual)

    # 4) 根 AGENTS.md 头部版本 vs version.py (v0.7+)
    version_bad = check_agents_version()

    failed = False
    if not mismatches:
        print(f"OK: ARCHITECTURE.md matches code ({json.dumps(actual)})")
    else:
        print(
            "MISMATCH: docs/ARCHITECTURE.md 与代码不一致 (code vs doc):",
            file=sys.stderr,
        )
        for k, (a, d) in sorted(mismatches.items()):
            print(f"  {k}: code {a} vs doc {d}", file=sys.stderr)
        print(
            "修复方式: `python scripts/generate_meta.py --fix` "
            "(按 AST 反推值写回数字槽位; 禁止手改)。",
            file=sys.stderr,
        )
        failed = True

    if agents_bad:
        print(
            "MISMATCH: AGENTS.md 架构数字声明与代码反推值不一致 (doc vs code):",
            file=sys.stderr,
        )
        for rel, kind, doc_val, real in agents_bad:
            print(f"  {rel}: {kind} {doc_val} vs {real}", file=sys.stderr)
        print(
            "  修复方式: `python scripts/generate_meta.py --fix` "
            "(数字唯一真源是本脚本的 AST 反推结果, 禁止手改)。",
            file=sys.stderr,
        )
        failed = True
    else:
        print(
            "OK: AGENTS.md 数字一致性校验通过 "
            f"({sum(1 for p in AGENTS_DOC_SOURCES if p.exists())}/{len(AGENTS_DOC_SOURCES)} 文档)"
        )

    if version_bad:
        for msg in version_bad:
            print(f"MISMATCH: {msg}", file=sys.stderr)
        print(
            "  修复方式: 更新根 AGENTS.md 头部 `当前状态 (date, vX.Y.Z)` 声明\n"
            "  (版本唯一真源是 backend/version.py 的 APP_VERSION)。",
            file=sys.stderr,
        )
        failed = True
    else:
        print("OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)")

    if missing:
        print(
            f"WARN: {len(missing)} 个 draft 规划文档未在 ARCHITECTURE.md 登记:",
            file=sys.stderr,
        )
        for rel in missing:
            print(f"  - {rel}", file=sys.stderr)
        print(
            "  修复方式: 在 docs/ARCHITECTURE.md §9.1 表格加一行 backtick 引用,\n"
            "  或在该文档 frontmatter 删除 status: draft。",
            file=sys.stderr,
        )
        failed = True
    elif drafts:
        print(f"OK: draft 规划登记校验通过 ({len(drafts)} 个 draft 文档全部登记)")

    return 1 if failed else 0


# ---------------------------------------------------------------------------
# core 路径分类 (--classify)
#
# 配置源: 仓库根 core.include / core.exclude (gitignore-style glob)
# 回退:   core.include 缺失时使用硬编码核心目录 (_FALLBACK_CORE_DIRS),
#         并向 stderr 打 WARN (一次性, 提醒显式声明)。
# 匹配:   前导 '/' = 锚定仓库根; 末尾 '/' = 目录前缀; '**' = 跨段; '*' = 非 /;
#         不支持 negation '!' (本仓库配置文件未使用)。
# ---------------------------------------------------------------------------

_GLOB_RESERVED = re.compile(r"[\\^$.|+(){}\[\]]")


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """gitignore-style glob → 锚定到段的 regex (path 用 posix 风格, 无前导 /)。

    尾随 '/' 视为"目录前缀"标记: pattern 等于 path 或 path 以 pattern + '/' 起始。
    """
    is_dir = pattern.endswith("/")
    if is_dir:
        pattern = pattern[:-1]
    parts = pattern.split("/")
    out: list[str] = []
    for p in parts:
        if p == "**":
            out.append(".*")
            continue
        # 段内: 转义所有 regex 保留字符后再还原通配符
        sub = _GLOB_RESERVED.sub(lambda m: "\\" + m.group(0), p)
        sub = re.sub(r"\\\*", "[^/]*", sub)
        sub = re.sub(r"\\\?", "[^/]", sub)
        out.append(sub)
    body = "/".join(out)
    # (?:^|/)...(?:$|/) 同时支持: 路径首段 / 段末边界
    return re.compile(r"(?:^|/)" + body + r"(?:$|/)")


def _parse_glob_file(path: Path) -> list[str]:
    """解析 gitignore-style 文件; 跳过 '#' 注释与空行; 不支持 negation '!'。

    保留尾随 '/' 作为"目录前缀"标记 (gitignore 语义), 由 _glob_to_regex 检测。
    """
    if not path.exists():
        return []
    patterns: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        # lstrip 去除行首缩进与 '\r' (保留尾随 '/' 作为目录标记)
        line = raw.lstrip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        # 锚定仓库根 (前导 '/') 时去掉, _glob_to_regex 已隐式锚段
        if line.startswith("/"):
            line = line[1:]
        if line:
            patterns.append(line)
    return patterns


def _matches_any(patterns: Sequence[str], path: str) -> bool:
    """path 是否命中任一 glob。path 用 posix 风格, 无前导 '/'。"""
    if not path:
        return False
    norm = path.lstrip("/")
    for pat in patterns:
        if _glob_to_regex(pat).search(norm):
            return True
    return False


def load_core_patterns() -> tuple[list[str], list[str], bool]:
    """读取 core.include / core.exclude; 返回 (includes, excludes, fell_back)。

    fell_back=True 表示 core.include 缺失, 调用方按需打 WARN。
    """
    if CORE_INCLUDE.exists():
        return _parse_glob_file(CORE_INCLUDE), _parse_glob_file(CORE_EXCLUDE), False
    return list(_FALLBACK_CORE_DIRS), _parse_glob_file(CORE_EXCLUDE), True


def classify_paths(
    paths: Iterable[str],
) -> tuple[bool, list[tuple[str, str]], bool]:
    """对 paths 中每个 posix 路径判定 core|non-core。

    返回:
      has_core   - 任一命中 include (且未被 exclude) 即 True
      per_path   - [(path, 'core'|'non-core'), ...] (保持输入顺序, 去空行)
      fell_back  - 是否因 core.include 缺失而走了回退
    """
    includes, excludes, fell_back = load_core_patterns()
    per_path: list[tuple[str, str]] = []
    has_core = False
    for raw in paths:
        norm = raw.strip().lstrip("/")
        if not norm:
            continue
        is_core = _matches_any(includes, norm) and not _matches_any(excludes, norm)
        if is_core:
            has_core = True
            per_path.append((norm, "core"))
        else:
            per_path.append((norm, "non-core"))
    return has_core, per_path, fell_back


def cmd_classify(args: argparse.Namespace) -> int:
    """--classify 子命令入口; 输出与退出码按 args 决定。"""
    if args.batch:
        paths = [line for line in sys.stdin.read().splitlines() if line.strip()]
    else:
        paths = list(args.paths)
        if not paths:
            print(
                "ERROR: --classify 需要至少一个 path, 或与 --batch 配合从 stdin 读",
                file=sys.stderr,
            )
            return 2

    has_core, per_path, fell_back = classify_paths(paths)

    if fell_back:
        if args.strict_config:
            print(
                "ERROR: core.include 缺失, --strict-config 拒绝回退命名推断; "
                "请在仓库根新增 core.include 显式声明核心路径。",
                file=sys.stderr,
            )
            return 2
        print(
            "WARN: core.include 缺失, 已回退到硬编码核心目录 (v0.4.3 core/extension 隐式约定). "
            "建议在仓库根新增 core.include 显式声明, 一次性提示, 后续不再 WARN。",
            file=sys.stderr,
        )

    if args.json:
        print(
            json.dumps(
                {
                    "has_core": has_core,
                    "fell_back": fell_back,
                    "items": [{"path": p, "kind": k} for p, k in per_path],
                },
                ensure_ascii=False,
            )
        )
    else:
        for p, k in per_path:
            print(f"{p}\t{k}")
        if has_core:
            print(
                f"# overall: core ({sum(1 for _, k in per_path if k == 'core')} of {len(per_path)})",
                file=sys.stderr,
            )
        else:
            print(f"# overall: non-core ({len(per_path)} paths)", file=sys.stderr)

    # 退出码约定:
    #   0 = 至少一个 core (CI 据此走完整门)
    #   1 = 全 non-core (CI 据此走轻量门)
    #   2 = 配置错误 (strict + 缺文件 / 参数缺失)
    return 0 if has_core else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="从代码 AST 反推架构数字 + core 路径分类 + draft 规划登记校验"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="对比 docs/ARCHITECTURE.md, 不一致时 exit 1",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="把 AST 反推值写回 docs/ARCHITECTURE.md 数字槽位 + 各 AGENTS.md "
        "`N <kind>` 声明 (幂等; 无漂移时零写入)",
    )
    parser.add_argument(
        "--drafts-only",
        action="store_true",
        help="仅输出 draft 规划清单 (JSON) 到 stdout",
    )
    parser.add_argument(
        "--classify",
        action="store_true",
        help="对给定路径判定 core|non-core (与 --batch 配合从 stdin 读路径)",
    )
    parser.add_argument(
        "--batch",
        action="store_true",
        help="批量模式: 从 stdin 读路径列表, 任一命中即整体为 core (exit 0); 全 non-core exit 1",
    )
    parser.add_argument(
        "--strict-config",
        action="store_true",
        help="配合 --classify 使用: core.include / core.exclude 缺失时 exit 2 而非回退命名推断",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="--classify 输出 JSON 而非逐行 path<TAB>core|non-core",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="--classify 模式下的待分类路径",
    )
    args = parser.parse_args()

    if args.classify:
        return cmd_classify(args)

    if args.drafts_only:
        print(json.dumps(collect_planning_drafts(), ensure_ascii=False, indent=2))
        return 0

    meta = collect()
    if args.fix:
        changes = fix_doc_numbers(meta) + fix_agents_numbers(meta)
        if changes:
            for c in changes:
                print(f"FIXED: {c}")
        else:
            print("OK: 数字声明已与 AST 反推值一致, 无需写入")
        return 0
    if args.check:
        return check(meta)
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
