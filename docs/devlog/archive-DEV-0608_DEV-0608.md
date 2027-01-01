# DEV_LOG 归档：DEV-0608 ~ DEV-0608

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2027-01-01 15:20 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0608] 2026-12-28 · FR18 边界① owner 裁定 a：回退 `/api/wiki/write` 付费锁（知识库写免费）

- **时间**: 2026-12-28
- **类型**: 口径裁定落地（回退 1 个锁前缀 + 守卫测试拆出免费写豁免）
- **关联模块**: `backend:license`, `backend:tests`, `docs:v0.11.0`
- **关联文件**: `backend/license/gate.py`、`backend/tests/test_fr16_license.py`、`docs/v0.11.0/FR18_SPLIT_REVIEW.md`
- **问题描述**: owner 对自动审查 item 11 的 FR18 边界①（`POST /api/wiki/write` 域归属）答「解锁」= 选项 a：知识库写免费，MCP 卖的是接入方式不是能力 → 回退 DEV-0607 加的 `/api/wiki/write` 锁（其余 3 个新锁保留）。
- **实现思路**: HTTP 与 MCP 同路由，边界① 只能靠锁/不锁整条前缀决定；按 owner 裁定 a 摘除该前缀，守卫测试把「免费写豁免」与「只读类 POST 豁免」分成两张名单（避免把写工具混进只读名单）。
- **核心变更**: `gate.py` 摘除 `/api/wiki/write`，注释与 docstring 改记裁定 a（保留 `/api/favorites` `/api/annotations` `/api/knowledge/items` + 既有 `/api/mcp`）；`test_locked_rule_table_pinning` 去掉 wiki 前缀循环 + 加 `assert locked_rule("/api/wiki/write", "POST") is None`；`test_mcp_non_get_tools_locked_or_exempt` 新增 `_MCP_FREE_WRITE_EXEMPT = {"wiki_write"}`（断言 category=write、路由未锁、`actual_unlocked_write == _MCP_FREE_WRITE_EXEMPT`）；`FR18_SPLIT_REVIEW.md` §2 边界① 记 owner 裁定 a。
- **测试验证**（本轮实跑）: `.venv/bin/ruff check backend/license/gate.py backend/tests/test_fr16_license.py` → All checks passed；`.venv/bin/python3 -m pytest backend/tests/test_fr16_license.py --tb=short -q` → **30 passed in 4.35s**。
- **潜在风险**: 按裁定 a，`wiki_write` 的 MCP 路径对 expired 同样可写知识库（出售的是接入方式）；定价页文案不得写「Wiki 写入付费」。未 push（按任务边界）。
