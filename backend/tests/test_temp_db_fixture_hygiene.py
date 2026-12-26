"""守卫：切 config.db_path 的测试 fixture 必须先关闭 thread-local 连接。"""

from __future__ import annotations

import ast
from pathlib import Path

TEST_ROOT = Path(__file__).resolve().parent

_CLOSE_DB = frozenset({"db.close_db", "backend.repository.db.close_db"})
_INIT_DB = frozenset({"db.init_db", "backend.repository.db.init_db"})
_CONFIG_TARGETS = frozenset({"config", "backend.config.config"})


def _canonical(node: ast.AST, aliases: dict[str, str]) -> str:
    if isinstance(node, ast.Name):
        return aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _canonical(node.value, aliases)
        return f"{base}.{node.attr}" if base else ""
    return ""


def _collect_aliases(nodes: list[ast.stmt]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                aliases[local] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                local = alias.asname or alias.name
                aliases[local] = f"{node.module}.{alias.name}"
    return aliases


def _is_fixture(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in func.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        name = _canonical(target, {})
        if name == "fixture" or name.endswith(".fixture"):
            return True
    return False


def _patches_db_path(func: ast.AST, aliases: dict[str, str]) -> bool:
    for node in ast.walk(func):
        if not isinstance(node, ast.Call) or len(node.args) < 3:
            continue
        fn = _canonical(node.func, aliases)
        if not (fn == "setattr" or fn.endswith(".setattr")):
            continue
        target, attr = node.args[0], node.args[1]
        if not (isinstance(attr, ast.Constant) and attr.value == "db_path"):
            continue
        target_name = _canonical(target, aliases)
        if target_name in _CONFIG_TARGETS:
            return True
        if (
            isinstance(target, ast.Constant)
            and isinstance(target.value, str)
            and target.value.endswith("config.db_path")
        ):
            return True
    return False


def _fixture_violations(tree: ast.Module, label: str) -> list[str]:
    module_aliases = _collect_aliases(tree.body)
    violations: list[str] = []
    for func in ast.walk(tree):
        if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        aliases = {**module_aliases, **_collect_aliases(func.body)}
        if not _is_fixture(func) or not _patches_db_path(func, aliases):
            continue
        close_seen = False
        for stmt in func.body:
            if not isinstance(stmt, ast.Expr):
                continue
            value = stmt.value
            if isinstance(value, ast.Call):
                target = _canonical(value.func, aliases)
                if target in _CLOSE_DB:
                    close_seen = True
                elif target in _INIT_DB and not close_seen:
                    violations.append(
                        f"{label}:{func.name}:{stmt.lineno} init_db 前缺少 db.close_db()"
                    )
            elif isinstance(value, (ast.Yield, ast.YieldFrom)) and not close_seen:
                violations.append(
                    f"{label}:{func.name}:{stmt.lineno} yield 前缺少 db.close_db()"
                )
    return violations


def _violations_for_source(src: str) -> list[str]:
    return _fixture_violations(ast.parse(src), "test_case.py")


def test_db_path_fixtures_close_cached_connection_first():
    violations: list[str] = []
    for path in sorted(TEST_ROOT.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        violations.extend(
            _fixture_violations(tree, str(path.relative_to(TEST_ROOT)))
        )
    assert not violations, "切换 db_path 后未先关闭旧连接:\n" + "\n".join(violations)

    # 反例：嵌套函数 / 错误对象 / import 别名都不能伪造“已先关闭”。
    assert _violations_for_source(
        """
import pytest
from backend.config import config
from backend.repository import db

@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    def cleanup():
        db.close_db()
    monkeypatch.setattr(config, "db_path", tmp_path / "x.db")
    db.init_db()
    yield tmp_path / "x.db"
    cleanup()
"""
    )
    assert _violations_for_source(
        """
import pytest
from backend.config import config
from backend.repository import db

@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "db_path", tmp_path / "x.db")
    cache.close_db()
    db.init_db()
    yield tmp_path / "x.db"
    db.close_db()
"""
    )
    assert _violations_for_source(
        """
import pytest
from backend.config import config as cfg
from backend.repository import db

@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "db_path", tmp_path / "x.db")
    db.init_db()
    yield tmp_path / "x.db"
    db.close_db()
"""
    )

    # 正例：别名同样能被识别，先 close 再 init/yield 通过。
    assert not _violations_for_source(
        """
import pytest
from backend.config import config as cfg
from backend.repository import db as database

@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "db_path", tmp_path / "x.db")
    database.close_db()
    database.init_db()
    yield tmp_path / "x.db"
    database.close_db()
"""
    )
