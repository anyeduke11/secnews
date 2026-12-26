"""API 层收口守卫 (Batch 2, DEV-0196; D-4 扩围, v0.9.0 R3, DEV-0513)。

R3 规则 (docs/FEATURE_DECOMPOSITION_2026-09-12.md §3):
1. api 层**零直连 SQL** — AST 级检测 get_connection / sqlite3 连接 /
   execute / executemany 调用 (别名导入不漏), 数据访问只有 repository 一层
   (经 service 下沉), 违规即失败并指明文件。
2. api 层文件 **≤150 行** (backend/api/AGENTS.md 既有规格) — 存量超限文件
   入 _LINE_EXEMPTIONS 豁免清单, 新文件不在清单即失败; 清单必须单调收缩。

D-4 规则 (docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md R3 / 出口判据见
docs/audit/FULLSITE_AUDIT_2026-12-05.md D-4):
3. api → repository 直调 import 入 _REPO_IMPORT_FREEZE 冻结清单 (只降不升):
   新文件出现直调 / 计数超过冻结值即失败; 实测低于冻结值同样失败, 强制
   清单随重构同步收缩 (绊线单调性, 根治「豁免清单腐烂」)。
4. _LINE_EXEMPTIONS 条目必须持续有效 — 文件不存在或已降到 ≤150 行仍挂账
   即失败, 防止死条目让行数守卫静默失效。
"""
from __future__ import annotations

import ast
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "api"
LINE_LIMIT = 150

# 存量超限豁免清单 (实测行数 @ 2026-12-06 D-4 收口重基线, 供单调收缩跟踪) —
# 新文件禁止加入; 旧清单 27 条中 codegarden/skills/sync/secrets 域文件已随四域
# 删除 (2026-11-19) 或拆分而消失; v0.11.0 R1 剃刀批次后 kl_pipeline_api.py 降至
# 120 行达标移出, 现清单为 15 条。
# 收缩到 0 后本守卫的行数检查转为无条件生效。
_LINE_EXEMPTIONS: dict[str, int] = {
    "action_api.py": 204,
    "artifact_api.py": 197,
    "extract.py": 165,
    "favorites.py": 296,
    "history.py": 163,
    "info_filter_api.py": 158,
    "judgment_api.py": 164,
    # kl_pipeline_api.py: v0.11.0 R1 剃刀批次删 9 个 legacy handler 后 241→120 行,
    # 已达标 ≤150 → 移出豁免清单 (单调收缩)。
    "mcp_adapters.py": 233,
    "mcp_config.py": 177,
    "mcp_types.py": 247,
    "middleware.py": 159,
    "observability_router.py": 280,
    "quality.py": 227,
    "security.py": 192,
    "settings.py": 286,
}

# api → repository 直调 import 冻结清单 (实测 @ 2026-12-06 D-4 收口:
# 30 文件 / 47 处) — 只降不升: 新增文件、计数增长、计数下降未同步
# 均判失败 (test_api_layer_repo_import_freeze)。
_REPO_IMPORT_FREEZE: dict[str, int] = {
    "mcp_adapters.py": 6,
    "extract.py": 3,
    "source_stats_api.py": 3,
    "source_system_api.py": 3,
    # C-5 第二批 (v0.9.0): knowledge_classify_api.py 随零消费退役删除
    "knowledge_concepts.py": 2,
    "knowledge_ops.py": 2,
    "mcp_config.py": 2,
    "quality.py": 2,
    "reviews_manage.py": 2,
    "content_preferences_api.py": 1,
    "digests.py": 1,
    "event_technique_api.py": 1,
    "event_types_api.py": 1,
    "events.py": 1,
    "export.py": 1,
    "favorites.py": 1,
    "hotspots.py": 1,
    "kl_pipeline_api.py": 1,
    "knowledge_items.py": 1,
    "knowledge_plans.py": 1,
    "quality_api.py": 1,
    "quality_rules_api.py": 1,
    "quality_rules_dry_run_api.py": 1,
    "reviews.py": 1,
    "security.py": 1,
    "source_custom_api.py": 1,
    "source_health_api.py": 1,
    "source_probe_api.py": 1,
    "tags.py": 1,
}

# 禁止出现的调用尾缀 → 违规类别名 (仅用于报告文案, 不含任何可执行语句文本)
_FORBIDDEN_CALL_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("get_connection", "直接取连接"),
    ("connect", "直接建连接"),
    ("execute", "直接执行语句"),
    ("executemany", "直接批量执行语句"),
)


def _called_name(node: ast.AST) -> str:
    """调用表达式的点路径 (Name / Attribute 链), 其余返回空串."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def _classify_call(name: str) -> str | None:
    for suffix, label in _FORBIDDEN_CALL_SUFFIXES:
        if name == suffix or name.endswith("." + suffix):
            return label
    return None


def _iter_sql_violations() -> list[str]:
    violations: list[str] = []
    for path in sorted(API_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            label = _classify_call(_called_name(node.func))
            if label is not None:
                rel = path.relative_to(API_DIR.parent)
                violations.append(f"{rel}:{node.lineno} {label}")
    return violations


def test_api_layer_has_no_direct_sql():
    """api 层禁止 get_connection / 直接连接 / execute 类调用 (AST 全量, rglob 覆盖子包)."""
    violations = _iter_sql_violations()
    assert not violations, (
        "api 层出现直连数据访问 (应下沉 service/repo, 见 R3):\n  " + "\n  ".join(violations)
    )


def test_api_layer_line_limit():
    """api 层文件 ≤150 行; 豁免清单只许收缩不许扩张."""
    violations: list[str] = []
    for path in sorted(API_DIR.rglob("*.py")):
        if path.name == "__init__.py":
            continue
        rel = path.relative_to(API_DIR).as_posix()
        lines = len(path.read_text(encoding="utf-8").splitlines())
        exempt = _LINE_EXEMPTIONS.get(rel)
        if exempt is not None:
            assert lines <= exempt, (
                f"api/{rel} {lines} 行超出其豁免上限 {exempt} — "
                "豁免清单只许收缩, 超限请拆分而非调大上限"
            )
        elif lines > LINE_LIMIT:
            violations.append(f"api/{rel}: {lines} 行 > {LINE_LIMIT}")
    assert not violations, (
        "api 层新超限文件 (须拆分或显式入 _LINE_EXEMPTIONS 并说明原因):\n  "
        + "\n  ".join(violations)
    )


def _iter_repo_imports() -> dict[str, int]:
    """统计每个 api 文件 import backend.repository 的语句数 (AST).

    口径: `from backend.repository... import ...` / 相对导入 `from ..repository
    [.*] import ...` / `import backend.repository...` (按命中别名计) —
    每命中一条 import 语句 (或别名) 计 1。
    """
    counts: dict[str, int] = {}
    for path in sorted(API_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        n = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if mod.startswith("backend.repository") or (
                    (node.level or 0) > 0
                    and (mod == "repository" or mod.startswith("repository."))
                ):
                    n += 1
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("backend.repository"):
                        n += 1
        if n:
            counts[path.relative_to(API_DIR).as_posix()] = n
    return counts


def test_api_layer_repo_import_freeze():
    """api → repository 直调 import 冻结: 只降不升, 降了必须同步清单 (D-4 ①)."""
    actual = _iter_repo_imports()
    errors: list[str] = []

    new_files = sorted(set(actual) - set(_REPO_IMPORT_FREEZE))
    for rel in new_files:
        errors.append(
            f"api/{rel} 新增 repository 直调 import {actual[rel]} 处 — "
            "应经 service 层访问数据, 禁止加入冻结清单"
        )

    for rel, frozen in sorted(_REPO_IMPORT_FREEZE.items()):
        now = actual.get(rel, 0)
        if now > frozen:
            errors.append(
                f"api/{rel} repository 直调 import {now} 处 > 冻结值 {frozen} — 只降不升"
            )
        elif now < frozen:
            errors.append(
                f"api/{rel} repository 直调 import 实测 {now} 处 < 冻结值 {frozen} — "
                "已改善, 必须同步收缩 _REPO_IMPORT_FREEZE (现为 0 则删除该条目)"
            )

    assert not errors, "api→repository import 冻结绊线触发:\n  " + "\n  ".join(errors)


def test_line_exemptions_stay_valid():
    """_LINE_EXEMPTIONS 每条必须仍然有效: 文件存在且实测 >150 行 (D-4 ②)."""
    stale: list[str] = []
    for rel, recorded in sorted(_LINE_EXEMPTIONS.items()):
        path = API_DIR / rel
        if not path.exists():
            stale.append(f"api/{rel} 已不存在 (冻结值 {recorded}) — 删除该条目")
            continue
        lines = len(path.read_text(encoding="utf-8").splitlines())
        if lines <= LINE_LIMIT:
            stale.append(
                f"api/{rel} 实测 {lines} 行 ≤ {LINE_LIMIT} — 已达标, 删除豁免条目"
            )
    assert not stale, (
        "_LINE_EXEMPTIONS 存在死条目 (守卫静默失效风险):\n  " + "\n  ".join(stale)
    )
