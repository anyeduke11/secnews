# HANDOFF

## 交接：LLM 三通道 D18 运行期加固 A/B/C @ 2026-12-19 13:05

1. **本会话做了什么**：按 owner「ABC全部考虑进去，进行优化」完成三件——A 图像链修复（`_join_url` 去重 `/v1`、`understand()` 合并 `extra_request_body` 且保护核心字段、429 冷却前置、并发槽移入尝试内）；B 图像默认模型 `sensenova-u1.5-lite` → `sensenova-u1.6-lite`；C 429 限流/退避与并发观测（新 `ai_hub/rate_limit.py`、`runtime_support.py`，gateway/AIService/image/route_gate 接入，`concurrency_snapshot` + 健康面板展示）。R1 两视角均判不成立 → 全部回改 → R2 复验（19/22 成立，3 项非阻断尾账）→ 尾账回改 → R3 复验**成立**（`reviews/llm-optimize-2026-12-19/`）；DEV-0583 登记 + DEV_LOG 14 条。
2. **未完成 / 剩余**：活库 8000 服务需 owner 重启验证 `/api/observability/llm/health` 与真实 tick 走三云；`u1.6-lite` 多模态 chat 两次 503 `NO_AVAILABLE_POOL`（无法判定，仅文生图实测 200）；429 冷却为单进程内存态，生产 429/退避表现留观察池；`register_llm_degraded.py` 不签字（当前 available=true）；12-27 许可试用硬线；FR-17 干净机走查；FR-18 N1 裁决；D16 定价。
3. **下一步第一步（唯一、可直接执行）**：owner 执行 `python run.py`，确认 `/api/observability/llm/health` 三云 `allowed=true`、图像默认显示 `sensenova-u1.6-lite`、健康面板出现限流/并发字段，并跑一次真实任务看 `llm_usage_log` 近 1 日 `ok>0`。
4. **当前门禁数字**：后端 **5,345 passed / 5 skipped（535.20s）** · 前端 **131 files / 945 passed** · tsc 0 · build rc=0 · 定向 10 文件 111 passed · `generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）· `generate_agent_docs --check` OK · ruff All checks passed · gateway 1370 行 · DEV_LOG 14 条（68,365 B）· 索引 448 条/35,820 B · 归档 `archive-DEV-0569_DEV-0569.md`。
5. **已知坑**：本 venv 无 `pytest-timeout`（不要传 `--timeout`）；`conftest` 会话级临时 DB 隔离并 autouse 复位限流/并发观测；pre-commit 失败会残留 staged；`sqlite3 -readonly` 不可用须用 `file:...?mode=ro`；`.env` gitignored 0600（不可入库/打印）；push 默认代理 127.0.0.1:7897 于 2026-12-19 实测可用（此前「不通」已过时）；Edit 以标题行做 old_string 会吞标题；`cd frontend` 会改变 Bash cwd；新增顶层 service 会被 `generate_meta` 计入（`ai_hub/` 子模块不计入 `count_services`）；工具输出对疑似 secret 自动脱敏。
