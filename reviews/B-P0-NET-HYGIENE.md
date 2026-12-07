# B-P0-NET-HYGIENE · 独立复核报告（F5 批次收尾门禁）

> 复核对象：commit `c3f00535`（`test(P0): 测试离线化(DNS fail-closed) + 根目录卫生守卫 [DEV-0527]`），基线为其父提交 `319e79cf`。
> 复核方式：只凭仓库文件原文 + 本复核员自己的复算（pytest / git / python）。commit message 仅用于定位「声称了什么」，不作成立依据。
> 结论仅取三态：`成立` / `不成立` / `无法判定`。

---

## §0 复核环境

- 仓库根：`/Users/duke/Documents/hotspot`（macOS）
- HEAD：`c3f005359c273fafd1f34e3ea433b4dda5dde17d`（父 `319e79cf`）
- Python：`.venv/bin/python3` → **3.14.6**；pytest 9.1.1
- 开关：`HOTSPOT_TEST_UNGUARDED` = **unset**（守卫处于生效态，符合复核前提）
- 工作树：仅 3 个与本提交无关的未跟踪文件（`docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md` / `docs/sentinel-v9-linked-demo.zip` / `workspace/2026-12-02_14-00-post-ai-cryptography-cryptanalysis.md`）
- 全量后端测试：本会话后台任务 `command_id=umbderkzkl`（`pytest backend/tests/ -q`）exit 0；实测 **4949 passed / 5 skipped / 747.16s**。另对本提交涉及的 4 个测试文件（isolation_guard / url_safety / repo_root_hygiene / liveness）单独复跑 → **84 passed / 1.75s**。

---

## §1 逐条判定表

### A. 测试离线化（P0-1）

| 编号 | 声称 | 复算方式 | 实际输出要点 | 结论 |
|---|---|---|---|---|
| A1 | conftest T01 守卫扩展到 `socket.getaddrinfo`，公网域名抛 `AssertionError`，本机名/字面 IP 放行 | 读 `git show c3f00535 -- backend/tests/conftest.py`；跑 `test_isolation_guard.py::test_dns_resolution_rejected` | 新增 `elif event=="socket.getaddrinfo":` 分支，`_is_local_host(host)` 为假即 raise AssertionError；`_is_local_host` 对 None/`_LOCAL_HOSTS`/`ipaddress` 字面 IP 返回 True。负例用例 PASS | **成立** |
| A2 | 新增 `offline_dns` fixture：任意域名→公网字面 IP，`*.invalid` 仍抛 `gaierror` | 读 conftest diff + 跑 `test_offline_dns_fixture_substitutes_resolver` | fixture 用 `monkeypatch` 替换 `getaddrinfo`，非本地/非字面 host 返回 `93.184.216.34`，`.invalid` 后缀抛 `socket.gaierror(EAI_NONAME)`；用例 PASS，断言 `infos[0][4][0]==offline_dns` | **成立** |
| A3 | 11 个测试文件接入该 fixture | `grep -rln '^pytestmark = pytest.mark.usefixtures("offline_dns")' backend/tests/*.py` | 恰好 **11** 个，且与 DEV_LOG 列表逐一吻合：alert_channels / arxiv_paper_collector / backend_session / crawl4ai_client / custom_source / fetch_chain_root_causes / liveness / proxy_builtin_fallback / rss_path / ssl_tls_guard / url_safety | **成立** |
| A4 | `test_isolation_guard.py` 新增 3 条守卫用例 | 读 diff + 跑该文件 | 新增 `test_dns_resolution_rejected` / `test_literal_ip_resolution_allowed` / `test_offline_dns_fixture_substitutes_resolver`，均 PASS | **成立** |
| A5 | `_parse_url` 新增「未加方括号 IPv6 按 RFC 3986 拒收」+ 用例；声称此前是 SSRF 旁路（`http://fc00::1/` 被切成 host="fc00"，只靠 DNS 失败兜底） | 读 diff；用 `/tmp/url_safety_parent.py`（父版本）与当前版本行为对比见 §2 | 新增 `if "[" not in netloc and netloc.count(":")>=2: raise`；用例 `test_unbracketed_ipv6_rejected_by_rfc3986` PASS。父版本实测：正常 DNS 下 `http://fc00::1/` 因「DNS 解析失败」被拒（非私有 IP 判定）；**模拟泛解析 DNS 时 `http://fd00::1/` 直接放行**（返回原 URL）。当前版本对 `fc00::1/fd00::1/fe80::1` 一律「方括号」拒收，与 DNS 无关 | **成立**（「旁路」表述准确，非夸大，见 §2 判断） |
| A6 | 全量 `4949 passed / 5 skipped / 0 failed` | 读后台全量任务输出文件 `.../umbderkzkl/output.log` 末尾 | `4949 passed, 5 skipped in 747.16s (0:12:27)`，exit 0，0 failed | **成立** |

### B. 根目录卫生（P0-2）

| 编号 | 声称 | 复算方式 | 实际输出要点 | 结论 |
|---|---|---|---|---|
| B1 | 新增 `test_repo_root_hygiene.py`，锁 tracked 根一级条目 ⊆ 白名单 + 禁产物类文件名 | 读文件全文；动态注入负例 | 两测：`test_root_entries_are_whitelisted`（`git ls-files` 根一级 - 白名单）与 `test_root_files_not_junk_artifacts`。动态注入 `ROOT_POLLUTION_PROBE.md` 到索引后 → 守卫变红（见 §2）；`--force-remove` 清理后 probe count=0、`git status --short` 恢复原 3 未跟踪文件 | **成立** |
| B2 | `skill_eval/`+`secnews-dashboard/` 被 `--force-remove` 摘索引（共 9 文件），本地保留，`.gitignore` 加两条 | `git show --name-status --diff-filter=D`；`ls` 本地；读 .gitignore diff | 恰 **9** 个 D 文件（secnews-dashboard 4 + skill_eval/fixtures 5）；本地两目录 9 文件仍在；`git ls-files skill_eval secnews-dashboard`=0；`.gitignore` 新增 `/skill_eval/` 与 `/secnews-dashboard/` 两规则 | **成立** |
| B3 | 两目录「仓内零代码引用」 | `git grep -n "skill_eval" c3f00535` / `"secnews-dashboard" c3f00535` | 命中全部为：`.gitignore` 新规则、DEV_LOG/CHANGELOG、`.trae/specs`、`docs/*`（含 archived/audit/code-wiki/progress-archive）、`backend/version.py`（第 33-43 行**历史 docstring**，原文注明「本节仅作历史记录」）、`feature_gates.toml:31`（注释）。**无 import / 构建 / CI 依赖**。全量测试 0 failed 亦旁证无运行时依赖 | **成立** |
| B4 | 根目录隐藏工具目录「本就被 `.*/` 忽略、不入库」，未搬动 | `ls -d .*/`；逐目录 `git check-ignore -q`；`grep '^\.\*/' .gitignore` | `.gitignore:50` 有 `.*/`。当前根下 31 个隐藏目录：29 个被 check-ignore 命中（含 `.git`），仅 `.github` / `.trae` 未命中——二者为**受跟踪的正式目录（在白名单内）**，非工具目录。所有隐藏工具/缓存目录均未入库 | **成立**（仅「30 个」计数措辞不精确，见 §3） |

### C. 附带项（DEV_LOG / CHANGELOG / 归档）

| 项 | 复算方式 | 实际输出要点 | 结论 |
|---|---|---|---|
| DEV-0527 全量数字 | 读 DEV_LOG 顶部 + 对照实跑 | 「4949 passed / 5 skipped / 0 failed」= 实跑一致；「较基线 4943 条净增 6 = isolation_guard +3 / repo_root_hygiene +2 / IPv6 +1」，4943+6=4949、3+2+1=6 均吻合（新增用例已逐一确认） | **成立** |
| DEV-0527「修复前 13 failed」 | 需切父版本离线复跑全量方可确认 | 未复跑父版本全量（12 分钟级），仅当前 0 failed 可验 | **无法判定（未复跑父版本全量）** |
| DEV-0527/CHANGELOG「30 个隐藏工具目录」 | `ls -d .*/` + check-ignore | 实际 31 个隐藏目录，其中工具/缓存类约 **28** 个（29 忽略含 `.git`；`.github`/`.trae` 为受跟踪正式目录） | **数字近似偏大（见 §3）** |
| 「四道静态门全绿」generate_meta 数字 | `python scripts/generate_meta.py --check` | `OK … {"jobs":56,"collectors":19,"routers":81,"services":149,"core_routers":71,"migrations":150,"mcp_tools":21}`，7/7 文档 OK | **成立** |
| CHANGELOG 顶部 Unreleased 与 DEV-0527 一致 | 读 `docs/CHANGELOG.md` 1-25 行 | 标题「v0.9.0 治理批 P0-1/P0-2…DEV-0527」；Added/Fixed/Changed 三节内容与 DEV-0527 逐条对应（守卫扩展/fixture/11 文件/3 用例/hygiene/SSRF 修复/摘 9 文件） | **成立** |
| DEV_LOG 满足「最近 25 条」 | `grep -c "^## \[DEV-" DEV_LOG.md` | = **25** | **成立** |
| `archive-DEV-0502_DEV-0502.md` 存在且为被拆出那一条 | `ls` + `grep` | 文件存在（3333B）；`DEV-0502` 在 DEV_LOG.md=**0**、在归档=**1**；DEV_LOG 最旧条目为 `DEV-0503`。归档为被拆出的单条 `DEV-0502` | **成立** |
| `DEV_LOG_INDEX.md` 同步 | `grep -nE "DEV-0527|DEV-0502"` | 有 `[DEV-0527]`（第 10 行）与 `[DEV-0502]`（第 35 行） | **成立** |

---

## §2 复算证据（真实输出，未编造）

### A5 父子版本行为对比（`/tmp/verify_a5.py`）

```
=== urlparse on unbracketed IPv6 ===
netloc= 'fc00::1'  hostname= 'fc00'

=== PARENT (pre-fix) with REAL DNS (offline env) ===
RESULT: UrlSafetyError -> SSRF blocked: host 'fc00' DNS 解析失败: [Errno 8] nodename nor servname provided, or not known

=== PARENT (pre-fix) with SIMULATED wildcard DNS (any host -> public IP) ===
RESULT: PASSED (returned) http://fd00::1/ <-- bypass under wildcard DNS

=== CURRENT (post-fix) ===
  http://fc00::1/ -> UrlSafetyError: IPv6 字面地址必须加方括号 (RFC 3986): 'fc00::1'
  http://fd00::1/ -> UrlSafetyError: IPv6 字面地址必须加方括号 (RFC 3986): 'fd00::1'
  http://fe80::1/ -> UrlSafetyError: IPv6 字面地址必须加方括号 (RFC 3986): 'fe80::1'
```

**「旁路」严重性判断（依据上述实测）：**
- 父版本**不靠私有 IP 判定**拦该 URL——它把 `fc00::1` 切成 `host="fc00"`（单标签非字面 IP），走 DNS 路径；正常解析器对无搜索域的单标签名 `fc00` 返回 NXDOMAIN → 报「DNS 解析失败」而拒。**即：拦截依赖 DNS 失败，而非地址判定。**
- 一旦存在**泛解析 / 搜索域 / 攻击者可控 DNS**（`fc00` 被解析到任意地址，含公网），父版本直接放行（实测 `http://fd00::1/` PASSED）。因此「遇泛解析 DNS 即成 SSRF 旁路」的表述**准确，不夸大**；其可利用性确实**有条件地**依赖泛解析 DNS 的存在。
- 当前版本在 `_parse_url`（`validate_url` 调用点之外、无 try 包裹）直接抛 `UrlSafetyError`，与 DNS 状态完全解耦，旁路闭合。

### B1 动态负例（可失败性实证，已清理）

```
blob=1dc2b40c5b5e7af6ba6338bca72b85128d336b4e
=== inject probe entry into index ===
=== git ls-files top-level now includes probe? ===
1
=== run hygiene guard (expect RED) ===
FAILED backend/tests/test_repo_root_hygiene.py::test_root_entries_are_whitelisted
  - AssertionError: 根目录出现白名单外的一级条目: ['ROOT_POLLUTION_PROBE.md']; ...
1 failed, 1 passed in 1.18s
=== cleanup: force-remove probe from index ===
=== git ls-files probe count after cleanup (expect 0) ===
0
=== git status --short after cleanup ===
?? docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md
?? docs/sentinel-v9-linked-demo.zip
?? workspace/2026-12-02_14-00-post-ai-cryptography-cryptanalysis.md
```

> 清理说明：注入仅动索引（`git update-index --add --cacheinfo`），未创建任何工作区文件；`--force-remove` 后索引恢复，`git status --short` 仅剩本次复核开工时既有的 3 个未跟踪文件，工作树干净，无残留。

### B4 隐藏目录逐一核对

```
=== .gitignore has .*/ rule? ===
50:.*/
=== B4: which hidden dirs ignored by .*/ ===
NOT-IGNORED: .github
NOT-IGNORED: .trae
ignored=29 not_ignored=2
=== check-ignore detail sample ===
.gitignore:50:.*/	.venv
.gitignore:52:.claude/	.claude
.gitignore:53:.cursor/	.cursor
.gitignore:50:.*/	.zcode
.gitignore:50:.*/	.agents
```

### B2 摘索引与本地保留

```
=== 9 files removed by commit? ===
9
D	secnews-dashboard/colors_and_type.css
D	secnews-dashboard/pages/dashboard.html
D	secnews-dashboard/secnews-dashboard.design
D	secnews-dashboard/validation-report.json
D	skill_eval/fixtures/compliance_query_b.yaml
D	skill_eval/fixtures/cve_correlate_d.yaml
D	skill_eval/fixtures/playbook_dryrun.yaml
D	skill_eval/fixtures/source_health_a.yaml
D	skill_eval/fixtures/weekly_top5_c.yaml
--- local dirs still exist (9 files present), tracked now = 0 ---
```

### test_liveness 语义变动判定（`.invalid.example` → `.invalid`）

- 旧值 `https://nonexistent.invalid.example`，新值 `https://nonexistent.invalid/`；断言 `== "dead"` **未变**。
- 判定链路：`check_url` → `safe_urlopen` → `validate_url` → `getaddrinfo` 抛 `gaierror` → `validate_url` 包装为 `UrlSafetyError` → `_probe` 命中 `except UrlSafetyError: return "dead"`。**新旧都走同一分支**（`validate_url` 本就把 DNS 失败转成 `UrlSafetyError`）。
- `.invalid` 与 `.invalid.example` 均为 RFC 2606 保留不可解析名；但新守卫下 `offline_dns` 仅对 `*.invalid` 后缀抛 `gaierror`（对 `.example` 会映射成公网 IP → 反而破坏「DNS 失败→dead」）。故该改动是**被新守卫所必需**，且**保留原测「不可解析 host → dead」语义**——`断言语义未削弱`。

---

## §3 需回改项清单

> 均为**措辞/计数**层面，不影响功能与门禁成立。

1. **`DEV_LOG.md` DEV-0527 第 4 点 + `docs/CHANGELOG.md` Changed 节：「30 个隐藏工具目录」计数不精确。**
   - 现状：`根目录 30 个隐藏工具目录本就被 .gitignore 的 .*/ 通配忽略`。
   - 实测：根下 31 个隐藏目录，`check-ignore` 命中 29 个（含 `.git`），其中 `.github`/`.trae` 为受跟踪正式目录、非工具目录 → 工具/缓存类约 **28** 个。
   - 建议：改为「约 28 个隐藏工具/缓存目录」或「全部隐藏工具目录（29 个，含 .git）」，避免「30」这一确切数被后审当作失实把柄。

### §3.x 范围外观察（**非本提交缺陷，父版本同样存在，供后续批**）

2. **`backend/utils/url_safety.py::validate_url` 第 2 步「字面 IP 判定」因 `UrlSafetyError(ValueError)` 自捕获而实际由第 3 步 DNS 兜底。**
   - 现象：第 2 步 `try: … raise UrlSafetyError(...) except ValueError: pass` —— `UrlSafetyError` 继承自 `ValueError`，raise 后立刻被自身 `except ValueError` 吞掉，落到第 3 步 DNS 路径。实测 `validate_url('http://127.0.0.1/')` 报错文案是「DNS 解析到 loopback IP」（第 3 步），而非「是 loopback 地址」（第 2 步）。
   - 严重性：低。真实 `getaddrinfo` 对数字字面 IP 本地换算、不经网络，故第 3 步仍能拦；仅在被伪造解析器（如本次 `offline_dns`/wildcard）时字面私网 IP 才可能漏判。
   - 关联：**不影响本提交**——A5 的 IPv6 守卫位于 `_parse_url`（在 `validate_url` 的 try 之外），已被实测证实可正确抛错。仅提示后续批可把第 2 步 `raise` 移出 `try` 或改用独立异常类。

---

## §4 总体结论

- **F5 程序门禁：成立。** 本提交声称的两大目标（P0-1 测试离线化、P0-2 根目录卫生）均有可执行守卫且经动态复算可失败；全量与目标测试如实通过。
- **子项汇总：**
  - A1/A2/A3/A4/A5/A6 → 全部 **成立**（含 A5「SSRF 旁路」经模拟泛解析 DNS 实证成立，非夸大）。
  - B1/B2/B3/B4 → 全部 **成立**（B1 动态负例实证红→清理复绿；B3 无代码/构建/CI 依赖）。
  - C：DEV-0527 核心数字（4949/5/0、净增 6=3+2+1）**成立**；CHANGELOG 一致、DEV_LOG 25 条、归档 `DEV-0502` 为被拆出那一条、索引同步 → 均 **成立**；「修复前 13 failed」**无法判定**（未复跑父版本全量）；「30 个隐藏工具目录」**计数近似偏大**（见 §3-1）。
- **回改项：** 仅 §3-1（「30」→约 28/29）为建议回改；§3.x-2 为范围外既有观察，不阻断本批。
- **结论：本批可按 F5 收口，前提是修订 §3-1 的措辞计数（不阻断）。**
