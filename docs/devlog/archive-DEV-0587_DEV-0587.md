# DEV_LOG 归档：DEV-0587 ~ DEV-0587

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-26 08:42 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0587] 2026-12-21 · 仓库健康体检复核（P0/P1/P2 收尾状态核对，零生产代码改动）

- **时间**: 2026-12-21 07:40–08:15
- **类型**: 只读体检 + 文档指针修正（零生产代码改动）
- **关联模块**: `repo:health`, `devlog:archive`
- **关联文件**: `DEV_LOG.md`（前置指针）、`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`（状态核对，未改）
- **问题描述**: Orca 重启后需确认 2026-12-18 P0/P1/P2 计划（47/52 步已勾选）与后续 D18 批次的真实收尾状态，并回答「依赖更新 / 失败测试 / lint 与类型检查 / 有风险的开放改动」四问。
- **实现思路**: 全部以本机实跑取数，不用记忆；对 owner 专属项（降级注册签字、活库重启）只做状态核对不代签；对并发写入造成的文档破损（DEV-0586 重复条目、前置指针指向不存在的 `archive-DEV-0573`）只做最小修复。
- **核心变更**:
  - `DEV_LOG.md` 前置「历史条目见」指针从不存在 0573 改为真实的 `archive-DEV-0572_DEV-0572.md`（同时段并发会话重复写入的 DEV-0586 双份已由并发方收敛为 1 份，复核确认 14 条无重复）
  - **操作事故留痕**：本会话早期误判 `frontend/package-lock.json` 的 69 行变动为「npm audit 副作用」并 `git checkout` 回退，随后核实其为并发会话 DEV-0586 的真实产物；已用同一条 `npm audit fix`（非 `--force`）恢复，diff 形状一致（+28/−41），`npm audit` 复现 10 条（6 moderate / 4 critical）、`--omit=dev` 0 条
- **测试验证**（全部本轮实跑）:
  - 后端全量：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped**，561.88s，exit 0
  - 前端：`npx tsc --noEmit` 0 错；`npx vitest run` → **131 files / 945 passed**；`npx vite build --logLevel error` rc=0（均在恢复后的 lock 上复跑）
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`harness_analyze --check` errors 0 / warnings 5（全在 baseline 豁免）
  - 依赖：`pip-audit -r backend/requirements.lock` 0 漏洞；`-r backend/requirements-optional.txt` 0 漏洞；`npm audit --omit=dev --audit-level=high` 0 漏洞；`pip check` 仍 3 条旧元数据冲突（venv 内 crawl4ai 0.9.0 / pyopenssl 26.3.0，optional 文件已加 0.9.6 / 26.5.1 下限，属计划内「不动 venv」）
  - 启动冒烟（隔离临时库 + `HOTSPOT_API_TOKEN` 探针值，端口 8126）：`/api/health` 200；`/api/observability/llm/health` 200；`/api/ops/runs` 200；`/api/knowledge/items` 200；`/api/cache/stats` 200；`/api/security/entities/NOPE-9999` **404**；`/api/knowledge/search` 200
  - LLM 通道：`scripts/probe_llm_channels.py --all` → **3/3 可用**（pi 默认 1.88s、`qwen-token-plan/qwen3.8-flash` 1.23s / 1.49s），pi 默认模型已从 12-18 的 60s 超时恢复
  - 活库只读：`schema_version` 末条 `161_collection_runs_refix`（12-15 已应用）、`collection_runs` 表存在且列结构对齐 041、`mcp_tool_registry` = 21；`llm_usage_log` 最后成功仍为 12-18（自 12-18 09:45 起无服务运行）、`attention_events` = 0
  - 降级状态：`register_llm_degraded.py --status` → `available=true`、`usable_providers=[agnes,qiniu,sensenova,pi]`、`registered=null`（**是否注册仍待 owner 签字，未代签**）
  - 体量：`DEV_LOG.md` 14 条 / 64KB；`DEV_LOG_INDEX.md` 36KB / 451 行（历史重复行 20 条为既有，未动）；`.mimosa/hook-state` 5.1M
- **潜在风险**: ① 活库仍是 12-18 的旧进程数据，8000 端口无监听，P0-6（正常模式重启 + 观察一 tick + 确认 `llm_usage_log` 近 1 日 ok>0）仍需 owner 执行；② `pip check` 3 条旧冲突只在重装 venv 后才会归零；③ 并发会话在同一工作区写 `DEV_LOG` / lockfile，多次出现重复条目与指针错位，**多会话并行时应先确认归属再回退**（本次已踩）。
