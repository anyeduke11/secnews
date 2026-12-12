# DEV_LOG 归档：DEV-0527 ~ DEV-0527

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-12 22:56 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0527] 2026-12-07 · v0.9.0 治理批 P0-1/P0-2 · 测试离线化（DNS fail-closed 守卫）+ 根目录卫生守卫

- **类型**: 测试质量 / 仓库卫生；零产品功能变更、零端点/路由变更（CR-1 净增 0）。
- **背景**: 外部优劣分析指出「测试脱离真实网络即红」。复算确认：沙箱无 DNS 时 66 条用例成片红，而既有 T01 隔离守卫只拦 `socket.connect`，**拦不到先于 connect 失败的 `socket.getaddrinfo`** —— 解析走的是系统 resolver，不是 socket 连接。
- **内容**:
  1. **conftest `getaddrinfo` 守卫**（`backend/tests/conftest.py`）: `T01 隔离守卫` 扩展至 `socket.getaddrinfo`；本机名 / 字面 IP 放行（`_is_local_host` 走 `ipaddress` 字面判定，不解析），公网域名 fail-closed 抛 `AssertionError`。配套新增 `offline_dns` fixture：确定性假解析器把任意域名映射到公网字面 IP `93.184.216.34`，`*.invalid` 仍抛 `socket.gaierror`（保留「不可解析 host」语义）。
  2. **受影响用例离线化**（11 文件加 `pytestmark = pytest.mark.usefixtures("offline_dns")`）: `test_url_safety` / `test_ssl_tls_guard` / `test_rss_path` / `test_proxy_builtin_fallback` / `test_alert_channels` / `test_arxiv_paper_collector` / `test_backend_session` / `test_crawl4ai_client` / `test_custom_source` / `test_fetch_chain_root_causes` / `test_liveness`。
  3. **守卫自身用例**（`backend/tests/test_isolation_guard.py`）: 新增 3 条——域名解析被拒（负例）/ 字面 IP 放行（正例）/ `offline_dns` 假解析与 `.invalid` 语义。
  4. **P0-2 根目录卫生**（`backend/tests/test_repo_root_hygiene.py` 新建）: 锁「受版本控制的根一级条目 ⊆ 白名单」+ 根一级禁止备份/截图/临时副本类文件名。**只锁 tracked**——根目录一级 dot 条目实测 40 个（`ls -1A | grep -c '^\.'`），其中 33 个被 `.gitignore` 的 `.*/` 通配忽略（含 `.git`），受跟踪的仅 7 个（`.github` / `.trae` + 5 个配置文件），故不入库、不构成历史污染（避免误按「99 项」口径做无收益搬动）。
  5. **P0-2 真实污染摘索引**: `skill_eval/`（技能域 2026-11-19 退役后遗留 5 个黄金 fixture，仓内零代码引用）、`secnews-dashboard/`（设计工具导出静态页 4 文件，仓内零引用）—— `git update-index --force-remove` 摘除索引 + `.gitignore` 落盘规则，**本地文件保留不删**。
- **顺带修复的两个真缺陷（离线化暴露）**:
  1. `backend/utils/url_safety.py::_parse_url` —— 未加方括号的 IPv6 字面地址（`http://fc00::1/`）被 `urlparse` 切成 `host="fc00"`，字面 IP 私有判定被**绕过**，此前仅靠「DNS 解析失败」兜底（F5 复核实测：模拟泛解析 DNS 时 `http://fd00::1/` 直接放行）。现按 RFC 3986 在解析层直接拒收，新增用例 `test_unbracketed_ipv6_rejected_by_rfc3986`。
  2. `backend/utils/url_safety.py::validate_url` 第 2 步 —— 判定与 `ipaddress.ip_address` 解析写在同一个 `try` 里，而 `UrlSafetyError` 是 `ValueError` 子类，**自身 raise 被 `except ValueError: pass` 吞掉**，导致每个字面私网 IP 都退回第 3 步 DNS 兜底（无网时变成隔离守卫 `AssertionError`，有网时判据变成解析结果而非字面值）。已把「解析」与「判定」拆开，新增用例 `test_literal_private_ip_rejected_without_dns`（monkeypatch `getaddrinfo` 抛错，断言仍以「是 private 地址」拒绝）。父版本负例实证：`OLD: AssertionError(证明吞异常后退到 DNS)`。
- **验证**:
  - 全量 pytest **4949 passed / 5 skipped / 0 failed**（离线守卫下，未设 `HOTSPOT_TEST_UNGUARDED`）；修复前 13 failed。
    较基线 4943 条净增 **6 条**新守卫用例（isolation_guard +3 / repo_root_hygiene +2 / IPv6 解析 +1），另加第 2 步回归用例 1 条 = **4950**。
  - 四道静态门全绿：`generate_meta.py --check`（81/71/149/150/21 OK）、`generate_agent_docs.py --check`、`check_ci_workflows.py`、`ruff check`。
  - 负例实证：临时 `git update-index` 注入根目录 `ROOT_POLLUTION_PROBE.md` → `test_root_entries_are_whitelisted` 变红；清理后复绿。
- **F5 复核**: `reviews/B-P0-NET-HYGIENE.md` —— A1~A6 / B1~B4 全部**成立**（A5「旁路」表述经动态验证非夸大）；提出两项：① 隐藏目录计数措辞（已按上表可复算口径回改）；② 第 2 步吞异常（范围外既有缺陷，本批一并修复并登记）。
- **口径说明**: 不引入 `responses`/`vcr` 等第三方 mock 库（Rule 2/3），复用标准库 `monkeypatch`；不给已 gitignore 的隐藏目录做搬动（Rule 3「只清自己的烂摊子」）。
