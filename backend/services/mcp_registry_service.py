"""mcp_registry_service — mcp_tool_registry 数据访问的服务层门面 (v0.11.0 FR-18)。

api 层纪律 (`test_api_layer_guard`): ``backend/api/*`` 禁止新增 repository
直调 import。registry 的启停写回与暴露面过滤在此收敛为纯函数, SQL 仍在
mcp_tool_registry_repo。

依赖方向: 本服务**不得 import backend.api** —— tool 名清单与 operation id
清单由调用方 (api/mcp_config) 作为参数传入。

fail-open 口径: 启停是**收敛开关**——过滤逻辑遇空表/DB 异常/清单错位一律
回退全集暴露, 不得把故障放大成「MCP 全哑」(与设计 D6/FR-18 一致)。
"""
from __future__ import annotations

import logging
from collections.abc import Sequence

from backend.repository.mcp_tool_registry_repo import mcp_tool_registry_repo

log = logging.getLogger("hotspot.mcp_registry")


def enabled_operation_ids(
    tool_names: Sequence[str], operation_ids: Sequence[str], app=None
) -> list[str]:
    """按 registry.enabled 过滤 MCP 暴露面的 operation id。

    app 传入时额外做「注册面差集」告警 (R4-api N1): 保留的 op id 若因
    handler 路由被 extensions.mcp 门关闭而未注册到 OpenAPI, fastapi-mcp
    会**静默丢弃**该工具 → 暴露面 < 清单声明。此处 loud-log 差集, 使
    「卡片声称 N 个、实际暴露 M 个」不再无声 (不改返回值, fail-open 不变)。
    """
    kept = _filter_enabled_ids(tool_names, operation_ids)
    if app is not None:
        _warn_unregistered(app, kept)
    return kept


def mcp_exposure_snapshot(
    tool_names: Sequence[str], operation_ids: Sequence[str], app
) -> dict[str, object]:
    """P1-6 守卫快照：声明数 / 注册面可解析数 / registry 过滤后数。"""
    kept = _filter_enabled_ids(tool_names, operation_ids)
    registered = _registered_operation_ids(app)
    resolvable = [i for i in kept if i in registered]
    missing = sorted(i for i in kept if i not in registered)
    return {
        "declared": len(tool_names),
        "resolvable": len(resolvable),
        "missing": missing,
    }


def _registered_operation_ids(app) -> set[str]:
    """从 app OpenAPI 提取全部已注册 operationId (路由注册面实况)。"""
    registered: set[str] = set()
    for item in app.openapi().get("paths", {}).values():
        for op in item.values():
            if isinstance(op, dict) and op.get("operationId"):
                registered.add(op["operationId"])
    return registered


def _warn_unregistered(app, ids: Sequence[str]) -> None:
    """差集告警: ids 中不可解析项 = 将被 fastapi-mcp 静默丢弃的工具。"""
    try:
        registered = _registered_operation_ids(app)
    except Exception as e:
        log.warning("mcp openapi unreadable, skip exposure-gap check: %s", e)
        return
    missing = sorted(i for i in ids if i not in registered)
    if missing:
        log.warning(
            "mcp exposure gap: %d/%d op ids 未注册将被静默丢弃: %s "
            "— 检查 handler 路由是否被 extensions.mcp 门关闭",
            len(missing), len(ids), missing,
        )


def _filter_enabled_ids(
    tool_names: Sequence[str], operation_ids: Sequence[str]
) -> list[str]:
    """registry.enabled 过滤本体 (fail-open 口径, 见模块 docstring)。"""
    ids = list(operation_ids)
    if len(tool_names) != len(ids):
        log.warning(
            "mcp registry filter skipped: tools=%d != operation ids=%d "
            "(清单错位, 保守全集)", len(tool_names), len(ids),
        )
        return ids
    try:
        rows = mcp_tool_registry_repo.list_tools()
    except Exception as e:
        log.warning("mcp registry unreadable (全集暴露): %s", e)
        return ids
    if not rows:
        return ids  # 首启 seed 未跑
    if len(rows) != len(tool_names):
        # R2-P3-2: 部分行缺失 (registry 半旧) 时缺失工具按 enabled 处理 —
        # 方向符合 fail-open, 但不得无声, 留告警便于诊断「关不掉」问题。
        log.warning(
            "mcp registry partial: rows=%d != tools=%d (缺行工具按启用暴露)",
            len(rows), len(tool_names),
        )
    disabled = {r["name"] for r in rows if not r["enabled"]}
    if not disabled:
        return ids
    kept = [
        op for name, op in zip(tool_names, ids, strict=True)
        if name not in disabled
    ]
    log.info(
        "mcp exposure filtered: %d tool(s) disabled via registry (%s) — %d/%d ops",
        len(disabled), sorted(disabled), len(kept), len(ids),
    )
    return kept


def set_tool_enabled(name: str, enabled: bool) -> int:
    """单 tool 启停写回。Returns rowcount (0 = registry 未 seed)。"""
    return mcp_tool_registry_repo.update_enabled(name, enabled)


def prune_stale(keep_names: Sequence[str]) -> int:
    """清理代码清单外的残留行 (如 dsh_* 随 dsh 退役)。"""
    return mcp_tool_registry_repo.prune_except(keep_names)
