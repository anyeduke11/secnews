# DEV_LOG 归档：DEV-0505 ~ DEV-0505

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 00:28 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0505] v0.9.0 R2 · C-6 出站统一出口（逐跳 SSRF 校验 + TLS 校验全开 + ssl=False 清零）

- **时间**: 2026-12-06
- **类型**: 安全加固批（TLS 默认 + 重定向逐跳校验 + 全仓守卫；无 migration / 无端点变更）
- **触发**: 计划 §3 R2 C-6（审计 P1-8）；验收「`ssl=False` 调用 = 0；恶意信源 302 → 内网用例被拒」。
- **内容**:
  - **helper 默认值收敛**：`utils/url_safety.py` 的 `safe_aiohttp_connector` / `safe_aiohttp_get` 默认 `ssl=False → True`；新增 `redirect_target(current, location)` — 逐跳解析 + 复用 `validate_url`（内网/回环目标在连接前被拒）。
  - **质量门禁逐跳校验**：`quality/url_content_gate.py::_fetch_title` 改 `allow_redirects=False` + 手动跳转循环（≤6 跳），每跳先 `redirect_target` 校验、再按当前 host 重建 pinned connector（锁 IP 防 rebinding）；恶意 302 → 内网返回 `SSRF blocked: redirect → …`。
  - **生产代码 `ssl=False` 清零**：`collectors/fetchers.py`（6 处）/`github_collector.py`（3）/`hn_collector.py`（2）/`services/summary_enricher.py`（1）/`utils/proxy_probe.py`（2）全部改 `ssl=True`；`proxy_session.py` 示例注释同步。
  - **全仓守卫**：新增 `backend/tests/test_ssl_tls_guard.py` — AST 扫 `backend/**/*.py`（排除 tests）任何 `ssl=False` 关键字调用即红；helper 默认值必须 True；`redirect_target` 内网 302 拒绝 + `_fetch_title` 端到端 fake-session 用例。
- **验证**: `pytest test_ssl_tls_guard + test_url_content_gate + test_url_safety` **67 passed**；采集/代理相关子集 `-k "collector or fetcher or proxy or github or summary_enricher or hn_"` **185 passed**；ruff 触碰文件全过。
- **风险/挂账**: ① TLS 强制校验后，依赖自签/MITM 代理（未在系统信任链）的源会抓取失败并在采集 telemetry 可见 — 需在 OS/代理层信任 CA（不再用代码侧关闭校验兜底）；② 逐跳校验目前落在质量门 URL 抓取与 `redirect_target` helper，collector 自身的重定向仍由 aiohttp 自动跟随（其请求目标来自配置源清单、非用户可控 item.url，风险面不同）——列后续可选项；③ 本批未提交。
- **关联文件**: `backend/utils/url_safety.py` · `backend/quality/url_content_gate.py` · `backend/collectors/{fetchers,github_collector,hn_collector}.py` · `backend/services/summary_enricher.py` · `backend/utils/proxy_probe.py` · `backend/proxy_session.py` · `backend/tests/test_ssl_tls_guard.py`(新) · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `DEV_LOG.md`(本条)
