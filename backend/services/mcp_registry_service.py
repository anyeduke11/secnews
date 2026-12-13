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
    tool_names: Sequence[str], operation_ids: Sequence[str]
) -> list[str]:
    """按 registry.enabled 过滤 MCP 暴露面的 operation id。

    tool_names 与 operation_ids 为 index 对齐的双清单 (mcp_operations.py
    注释逐行标注对应关系) —— 两表长度不一致即返回全集并 warning
    (宁可全暴露也不让过滤静默吃 tool)。
    """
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
