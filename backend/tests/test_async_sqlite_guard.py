"""D-3 守卫: ``async def`` 体内禁止同步 sqlite / 仓储调用.

背景: 仓储方法或 ``get_connection()`` 句柄都是同步 sqlite3 调用, 直接在
``async def`` (FastAPI handler / APScheduler coroutine / asyncio service) 体内
执行会阻塞事件循环。修复模式 = ``await asyncio.to_thread(fn, *args, **kwargs)``,
或把纯同步体改成 ``def`` (仅 FastAPI handler)。

口径 (AST 污点跟踪, 与 D-3 量测脚本一致):
1. 扫描 ``backend/`` 下所有 ``.py``, 排除 tests / repository / migrations /
   scripts / __pycache__ / .venv (repository 只作为污点源, 本身不在扫描面)。
2. 污点源: 从 ``*repository*`` 模块导入的仓储符号、``get_connection`` /
   ``connect_db``、以及由上述来源赋值出的局部变量 (含 ``with ... as conn``)。
3. ``async def`` 体内对污点对象的调用即违例; ``asyncio.to_thread`` /
   ``run_in_executor`` 的 callable 参数子树视为线程内 → 安全; 嵌套 ``def``
   体不在违例面 (其内部同步 DB 由外层 to_thread 承载)。

精化 (相对原量测脚本唯一差异): 从 repository 模块导入的**函数**符号, 仅当其
函数体 (含一层链式调用) 内确实触碰 sqlite (调用 SQLITE_METHODS / 引用
``get_connection``) 时才传染污点。纯工具函数不传染 —— 例如
``repository.event_technique_repo.new_ulid`` 只用 datetime + hashlib 生成 ID,
不构成事件循环阻塞。类 / 单例 (``*Repository`` / ``*Repo``) 一律照旧传染。

禁止: 把整份文件加入豁免清单来"消掉"违例 —— 新增违例必须修代码。
"""
from __future__ import annotations

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

SQLITE_METHODS = {
    "execute", "executemany", "executescript", "commit", "rollback",
    "cursor", "creates_function", "close",
}
CONN_FUNCS = {"get_connection", "connect_db"}

# 与 D-3 量测脚本同一排除口径
_SKIP_PARTS = ("/tests/", "/repository/", "/migrations/",
               "/__pycache__/", "/scripts/", "/.venv/")

_MAX_CALL_CHAIN = 3  # 「仓储函数 → 仓储函数」精化递归深度


def _iter_repo_files(root: Path) -> list[Path]:
    repo_dir = root / "repository"
    if not repo_dir.is_dir():
        return []
    out = []
    for py in sorted(repo_dir.rglob("*.py")):
        sp = str(py)
        if "migrations" in sp or "__pycache__" in sp:
            continue
        out.append(py)
    return out


def _load_repo_index(root: Path) -> tuple[set[str], dict[str, list[ast.AST]]]:
    """反推 repository 包顶层符号。

    Returns
    -------
    (opaque, funcs)
        ``opaque`` —— 类名 / 仓储单例名, 导入即视为脏 (行为不可由签名判定)。
        ``funcs`` —— 顶层函数 name → AST 节点, 供精化判定函数体是否触碰 sqlite。
    """
    opaque: set[str] = set()
    funcs: dict[str, list[ast.AST]] = {}
    for py in _iter_repo_files(root):
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.ClassDef):
                opaque.add(node.name)
            elif isinstance(node, ast.Assign):
                value = node.value
                if not isinstance(value, ast.Call):
                    continue
                f = value.func
                fname = (f.attr if isinstance(f, ast.Attribute)
                         else f.id if isinstance(f, ast.Name) else "")
                if (fname.endswith(("Repository", "Repo")) or "Repository" in fname
                        or fname in CONN_FUNCS):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            opaque.add(t.id)
    return opaque, funcs


def _body_touches_db(node: ast.AST) -> bool:
    """节点子树内是否出现 sqlite 触碰 (不区分接收者, 取保守判定)。"""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute):
            if sub.attr in SQLITE_METHODS or sub.attr in CONN_FUNCS or sub.attr == "connect":
                return True
        elif isinstance(sub, ast.Name):
            if sub.id in CONN_FUNCS or sub.id == "sqlite3":
                return True
    return False


def _func_is_db(func_node: ast.AST, funcs: dict[str, list[ast.AST]]) -> bool:
    """精化: 仓储模块内定义的函数是否"脏" (自身或一层链式调用触碰 sqlite)。"""
    for sub in ast.walk(func_node):
        if isinstance(sub, ast.Name) and sub.id in CONN_FUNCS:
            return True
    if _body_touches_db(func_node):
        return True
    seen: set[str] = set()
    frontier: list[ast.AST] = [func_node]
    for _ in range(_MAX_CALL_CHAIN):
        nxt: list[ast.AST] = []
        for cur in frontier:
            for sub in ast.walk(cur):
                if not isinstance(sub, ast.Call):
                    continue
                f = sub.func
                cname = f.attr if isinstance(f, ast.Attribute) else (
                    f.id if isinstance(f, ast.Name) else "")
                if not cname or cname in seen or cname not in funcs:
                    continue
                seen.add(cname)
                for callee in funcs[cname]:
                    if _body_touches_db(callee):
                        return True
                    nxt.append(callee)
        if not nxt:
            break
        frontier = nxt
    return False


def _module_tainted_names(
    tree: ast.Module, opaque: set[str], funcs: dict[str, list[ast.AST]]
) -> set[str]:
    """模块级 ``from *repository* import X`` → 本地别名污点集。"""
    tainted: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        mod = node.module or ""
        if "repository" not in mod:
            continue
        for alias in node.names:
            local = alias.asname or alias.name
            if alias.name.endswith(("Repository", "Repo")) or alias.name in opaque:
                tainted.add(local)
            elif alias.name in funcs:
                # 精化: 纯工具函数不传染
                if any(_func_is_db(fn, funcs) for fn in funcs[alias.name]):
                    tainted.add(local)
    return tainted


def _assign_targets_tainted(node: ast.Assign, local_taint: set[str]) -> bool:
    value = node.value
    if not isinstance(value, ast.Call):
        return False
    f = value.func
    fname = (f.attr if isinstance(f, ast.Attribute)
             else f.id if isinstance(f, ast.Name) else "")
    base = f.value if isinstance(f, ast.Attribute) else None
    base_id = base.id if isinstance(base, ast.Name) else None
    return (fname in local_taint or base_id in local_taint
            or fname in CONN_FUNCS or fname.endswith(("Repository", "Repo")))


def collect_violations(root: Path | None = None) -> list[str]:
    """返回违例列表, 每项 ``file:line:async_fn -> call`` (空 = 通过)。"""
    base = root or BACKEND
    opaque, funcs = _load_repo_index(base)
    results: list[str] = []

    for py in sorted(base.rglob("*.py")):
        sp = str(py)
        if any(part in sp for part in _SKIP_PARTS):
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        rel = sp.replace(str(base) + "/", "")
        module_taint = _module_tainted_names(tree, opaque, funcs)

        for fn in [n for n in ast.walk(tree)
                   if isinstance(n, ast.AsyncFunctionDef)]:
            local_taint = set(module_taint)

            # 函数体内污点赋值 / with 绑定
            for node in ast.walk(fn):
                if isinstance(node, ast.Assign) and _assign_targets_tainted(node, local_taint):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            local_taint.add(t.id)
                if isinstance(node, ast.withitem) and node.optional_vars is not None:
                    ctx = node.context_expr
                    if isinstance(ctx, ast.Call):
                        f = ctx.func
                        fname = (f.attr if isinstance(f, ast.Attribute)
                                 else f.id if isinstance(f, ast.Name) else "")
                        base_node = f.value if isinstance(f, ast.Attribute) else None
                        base_id = base_node.id if isinstance(base_node, ast.Name) else None
                        if (fname in CONN_FUNCS or base_id in local_taint
                                or fname in local_taint) and isinstance(node.optional_vars, ast.Name):
                            local_taint.add(node.optional_vars.id)

            def walk(
                node: ast.AST,
                safe: bool,
                *,
                _taint=frozenset(local_taint),
                _rel=rel,
                _fn=fn.name,
            ) -> None:
                for child in ast.iter_child_nodes(node):
                    # 嵌套 def 由外层 to_thread 承载, 不计违例
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if isinstance(child, ast.Call):
                        f = child.func
                        call_name = None
                        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                                and f.value.id in _taint:
                            call_name = f.attr
                        elif isinstance(f, ast.Name) and (
                                f.id in CONN_FUNCS
                                or (f.id in _taint and not f.id[:1].isupper())):
                            call_name = f.id
                        if call_name:
                            if not safe:
                                results.append(f"{_rel}:{child.lineno}:{_fn} -> {call_name}")
                            # 违例调用的参数仍在事件循环线程内执行
                            for arg in child.args:
                                walk(arg, safe)
                            for kw in child.keywords:
                                walk(kw.value, safe)
                            continue
                        # to_thread / run_in_executor: callable 参数子树在线程内
                        if isinstance(f, ast.Attribute) and f.attr in ("to_thread", "run_in_executor"):
                            for arg in child.args:
                                walk(arg, True)
                            for kw in child.keywords:
                                walk(kw.value, True)
                            continue
                    walk(child, safe)

            walk(fn, False)

    return sorted(set(results))


def test_no_async_sqlite_violations() -> None:
    violations = collect_violations()
    assert not violations, (
        "async def 体内存在同步 sqlite / 仓储调用 (D-3), 共 "
        f"{len(violations)} 处 — 用 await asyncio.to_thread(...) 包裹, "
        "或把无 await 的同步体改成 def:\n" + "\n".join(violations)
    )
