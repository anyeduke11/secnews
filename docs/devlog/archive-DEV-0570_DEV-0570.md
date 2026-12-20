# DEV_LOG 归档：DEV-0570 ~ DEV-0570

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-20 11:31 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0570] 2026-12-16 · 修 test_intel_gate_service 三条时间炸弹 + npm audit 盲区补信号 + 后端依赖升级立项

- **时间**: 2026-12-16 09:58–10:30（UTC 02:00–02:30）
- **类型**: 测试修复 + CI 配置 + 立项文档（零生产代码改动、零依赖升级）
- **关联文件**: `backend/tests/test_intel_gate_service.py`（三条用例时间来源相对化）、`.github/workflows/ci.yml`（frontend job「Dependency audit (npm)」步骤）、`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`（新，立项计划）、`reviews/dispatch/P0_TIMEBOMB_SCAN_2026-12-16.md`（新，同型用例扫描）
- **问题描述**: ① 闸门守卫测试把 `2026-12-08` 硬编码为「今天」，而 `intel_gate_service.DEFAULT_WINDOW_HOURS = 168`（7 天）与 `LEASE_TIMEOUT = 10min` 均相对 `_utcnow()` 计算 —— 到 2026-12-16 该日期已出窗，`test_expired_lease_is_reclaimable` / `test_concurrent_gate_batch_is_skipped_not_duplicated` / `test_backlog_counts_out_of_window_pending` 三条变红（实测 3 failed / 13 passed）。② CI frontend job 的 `npm audit --omit=dev --audit-level=high || true` 在默认 registry 为 npmmirror（audit 端点 404）时静默通过，等于没有审计；官方源实测 4 条漏洞（2 moderate / 2 high）。
- **实现思路**: ① 复用 DEV-0565「测试与墙钟解耦」手法：文件内新增 `_now_iso(minutes_ago)` helper，用 `datetime.now(timezone.utc) - timedelta(minutes=...)` 生成 UTC ISO 串；窗口内样本取 `-60min`，超窗样本取 `-40d`，过期租约取 `-60min`（> 10min 租约超时）。**只换时间来源，断言意图与断言值零改动**。② npm audit 步骤改为显式 `--registry=https://registry.npmjs.org` + 捕获 rc + 非 0 时 `::warning::` 回显摘要，保持非阻断（对齐 weekly pip-audit 报告模式惯例）；末条 `echo` 使步骤退码为 0，CI 不会因已知 4 条漏洞挂红。
- **核心变更**: 测试文件 3 处 INSERT 的 4 个时间列全部相对化（`published_at`/`fetched_at`/`ingested_at`/`enrich_leased_at`）+ 1 个 helper；CI 单步骤改写（含注释说明 npmmirror 404 背景与 4 条已知漏洞去向）；新增依赖升级立项文档与扫描报告。
- **测试验证**（实测）:
  - `pytest backend/tests/test_intel_gate_service.py -q`：修复前 **3 failed / 13 passed** → 修复后 **16 passed in 1.48s**
  - `pytest backend/tests/ -q`：**5238 passed, 5 skipped in 800.50s (0:13:20)**，exit 0
  - `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` → **No known vulnerabilities found**
  - `.venv/bin/pip-audit --skip-editable` → **5 包 / 87 条**（pillow 12.3.0×42、filelock 3.29.5×36、soupsieve 2.8.4×6、brotli 1.2.0×2、msgpack 1.2.1×1），全部经 Crawl4AI（optional，不在 lock）/ pre_commit 引入
  - `cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **4 vulnerabilities (2 moderate, 2 high)**；本地模拟 CI 脚本逻辑 → `rc=1`，摘要正确提取为 `4 vulnerabilities (2 moderate, 2 high)`
  - YAML 解析校验：`yaml.safe_load('.github/workflows/ci.yml')` 通过，frontend job 的 audit 步骤含官方源与 `::warning::`
- **潜在风险**: ① 相对 now 的样本依赖墙钟单调前进；若系统时钟被回拨 >1h，「窗口内」样本可能落到未来（`>= cutoff` 仍成立，不影响断言）；② 三条用例的 40 天超窗样本与 `DEFAULT_WINDOW_HOURS` 耦合 —— 若未来把窗口改到 >960h，该用例会失效，需同步调偏移量；③ npm audit 仍为非阻断，4 条漏洞在依赖升级批落地前持续存在（react-router/browserslist 均为构建期或路由层，非服务端暴露面）；④ 全量后端漏洞（87 条）全部在 optional/dev 路径，CI 阻断门禁看不到，已列入 `DEP_UPGRADE_BATCH_2026-12-16.md` 处置。
