# 敏感信息泄露审计报告

| 项 | 内容 |
|---|---|
| 审计日期 | 2026-12-05 |
| 审计对象 | 仓库 `anyeduke11/secnews`（本地 `/Users/duke/Documents/hotspot`） |
| 分支 / HEAD | `main` @ `41ae4918`（`41ae491822f8287cae5b8a81633d3a1ad282fc98`） |
| 推送区间 | `85a16d40..41ae4918`（reflog 证实 `origin/main` 由 `85a16d40` 单次 push 到 `41ae4918`） |
| 审计方式 | 只读审计 + `gitleaks git` 全历史复算 + `git grep` 高置信模式抽查；除本报告外未改动任何文件，未执行任何 git 写操作 |
| 仓库可见性 | **PUBLIC（公开可见）** |

> 脱敏约定：凡疑似凭据只写「文件:行号 + 类型 + 前 4 字符…」，不写出完整值（含测试夹具）。

---

## 0. 与背景给定数字的复算差异（先声明）

- 背景称本次推送「44 个 commit，其中 9 个此前从未推送」。
- 实测 `git rev-list --count 85a16d40..41ae4918` = **49**；`--merges --count` = **0**。
- `git reflog show origin/main` 显示 `@{1}=85a16d40` → `@{0}=41ae4918`，为**一次性 push**。
- 结论：区间实际提交数为 **49**（非 44），且无法从 reflog 复核「9 个此前从未推送」的子集口径。该差异**不影响**下述审计事实，仅如实记录。

---

## 1. env 配置文件

命令：
```bash
git ls-tree -r HEAD --name-only | grep -iE '(^|/)\.env'
git log --all --diff-filter=A --name-only --pretty=format: | grep -iE '(^|/)\.env' | sort -u
```

输出（当前 HEAD）：`.env.example`、`backend/.env.example`（仅这两个）。
输出（历史新增）：同样仅 `.env.example`、`backend/.env.example`。

逐一读取两个 example：全部为注释或占位——
- `HOTSPOT_HOST=127.0.0.1`、`HOTSPOT_PORT=8000`、`HOTSPOT_LOG_LEVEL=INFO` 等均为非敏感默认；
- 密钥类全部**注释掉且为空/省略号**：`# HOTSPOT_COLD_DB_KEY=`、`# AGENT_ENGINE_TOKEN=`、`# OPENAI_API_KEY=sk-...`、`# ANTHROPIC_API_KEY=sk-ant-...` 均无真实值。
- 全历史**从未**入库任何非 example 的 `.env`。

**结论：通过。** 无真实凭据入库；仅 example 模板且全部为占位符。

---

## 2. 压缩包与二进制

命令：
```bash
git ls-tree -r HEAD --name-only | grep -iE '\.(zip|tar|tar\.gz|tgz|7z|rar|db|sqlite|sqlite3|pem|key|p12|pfx|kdbx|keystore)$'
git log --all --diff-filter=A --name-only --pretty=format: | grep -iE '\.(...)$' | sort -u
```

输出：
- 当前 HEAD：**(none)**。
- 历史新增：仅 `backend/cache_data.db` 一项。

对 `backend/cache_data.db` 逐判定：
- 首次入库于 `25f9761a`（initial release, 2026-07-10），后于 `83cf241c`（2026-08-14 停止追踪运行时产物）删除；**当前 HEAD 已不存在**。
- 其 blob 哈希为 `e69de29b…`，即 Git **空文件** SHA-1，`git cat-file -s` = **0 字节**。即历史上入库的是一个 0 字节占位，不含任何缓存数据或凭据。

**结论：通过。** 无压缩包；唯一历史二进制为 0 字节空文件，无数据泄露面。

---

## 3. 密钥/凭据形态扫描（gitleaks 复算 + grep 抽查）

### 3.1 gitleaks 全历史复算
命令：`gitleaks git --redact --no-banner -v .`（gitleaks 8.30.1）
输出摘要：`1114 commits scanned` / `scanned ~40545663 bytes (40.55 MB) in 5.49s` / `leaks found: 5`。

逐条（全部 RuleID = `generic-api-key`）：

| # | 文件:行 | 提交 | 是否 origin/main 祖先 | 是否 85a16d40 之前已公开 | 性质判定 |
|---|---|---|---|---|---|
| 1 | `backend/services/content_pref_advisor.py:169` | `c56b3481` (2026-10-11) | 是 | 是 | **误报**：命中行为 `max_tokens=_MAX_TOKENS`（Python 常量名，非凭据） |
| 2 | `backend/tests/test_alert_channels.py:178`(@该提交) / 当前 HEAD L177 | `e158d9b6` (2026-09-01) | 是 | 是 | **测试夹具** `ding…`（钉钉签名用例） |
| 3 | `backend/tests/test_secrets_api.py:161` | `78e7177d` (2026-07-30) | 是 | 是 | **测试夹具** `test…`（`MASTER_KEY` 常量，定义见该文件 L78） |
| 4 | `backend/tests/test_secrets_api.py:140` | `25f9761a` (2026-07-10, initial) | 是 | 是 | **测试夹具** `sk-t…` |
| 5 | `backend/tests/test_secrets_api.py:175` | `25f9761a` (2026-07-10, initial) | 是 | 是 | **测试夹具** `wron…`（错误 master key 用例） |

补充：
- 5 条命中提交**全部**为 `85a16d40` 的祖先 → 均属**推送前早已公开**的历史，**本次推送区间未新增任何泄露**。
- `backend/tests/test_secrets_api.py` 所属「密钥域」已于 2026-11-19 整体删除，该文件**当前 HEAD 已不存在**（仅存在于公开历史）。
- 与背景给定事实一致：命中内容为测试夹具（`test-secret-abc`、`ding-secret-123` 等）与 `_MAX_TOKENS` 误报。

### 3.2 高置信模式 grep 抽查（HEAD，tracked）
命令与结果：
```bash
git grep -nI -E 'AKIA[0-9A-Z]{16}' HEAD          -> (none)
git grep -nI -E 'ghp_[A-Za-z0-9]{36}' HEAD       -> (none)
git grep -nI -E 'BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY' HEAD -> (none)
git grep -nI -E 'sk-[A-Za-z0-9]{20,}' HEAD (排除 test/example)    -> (none)
硬编码 password/pwd = "..."  (排除 test/dummy/placeholder)        -> (none)
硬编码 token = "..."         (排除 test/dummy/placeholder)        -> (none)
```
另：特殊凭据文件名（`id_rsa`/`.npmrc`/`.pypirc`/`.netrc`/`.git-credentials`/`credentials.json`/`service_account*.json` 等）tracked 清单 = **(none)**。

**结论：通过。** 代码区无真实高置信凭据；gitleaks 5 条全部为测试夹具或常量名误报，且均在已公开历史。

---

## 4. 配置默认值

检查文件：`backend/config/__init__.py`、`backend/config/feature_gates.toml`、`backend/proxy_config.example.json`、`.env.example`。

- `backend/config/__init__.py` 全部非空字符串默认值仅三条，均非敏感：`host="127.0.0.1"`、`log_level="INFO"`、`proxy_mode="off"`；`cold_db_key=""`（空）。
- 引擎 token：`backend/agent_engine/config.py` 仅 `TOKEN_ENV = "AGENT_ENGINE_TOKEN"`，**只从 env 读取、无默认值**（缺失即 fail-closed，不落库）。
- `feature_gates.toml`：仅布尔开关，无凭据。
- `backend/proxy_config.example.json`：`mode=builtin`，`http_proxy/https_proxy/socks_proxy/no_proxy` 全部为空串；注释仅提及本机 `127.0.0.1:7897`（通用本地代理端口，非个人内网地址）。
- 全仓（config + example）未出现 `192.168.*` / `10.*` / `172.16-31.*` 内网地址或 `@gmail.com` 等个人账号。

**结论：通过。** token/密码类默认值为空或占位，不指向个人内网/真实账号。

---

## 5. .gitignore 覆盖

命令：
```bash
git check-ignore -v backend/hotspot.db backend/proxy_config.json .env backend/.env data/x.db
```
输出：
```
.gitignore:112:hotspot.db                 backend/hotspot.db
.gitignore:122:backend/proxy_config.json  backend/proxy_config.json
.gitignore:84:.env                        .env
.gitignore:84:.env                        backend/.env
```
相关忽略行（`.gitignore`）：`.env`(84)、`backend/hotspot.db`(107) 及 `-wal/-shm`、`backend/data/*.db`(110)、`backend/proxy_config.json`(122)、`backend/cache_data.db`(132)。

**提示级缺口**：仓根 `data/*.db`（如 `data/foo.db`）**未被忽略**（`git check-ignore` 无输出）——仅 `data/export|schema|migrations|dsh|agent-sessions|agent-engine|gates/` 等子目录被逐条忽略。当前仓内**无任何 `.db` 被追踪**（`git ls-files | grep '\.db$'` 为空），故无实际泄露；但根级 `data/*.db` 属潜在遗漏，建议补 `data/**/*.db` 规则。

**结论：通过（附 1 条提示级加固建议）。** 关键敏感路径（backend/hotspot.db、proxy_config.json、.env）均被忽略且实测生效；根级 `data/*.db` 存在理论缺口但当前无此类文件入库。

---

## 6. git 历史提交者邮箱

命令：`git log --all --format='%ae' | sort -u`
输出：
```
AnyeDuke@gmail.com
anyeduke11@users.noreply.github.com
ci@hotspot.local
codex@local
hotspot-bot@local
hotspot@local
Mavis@local
t09@hotspot.local
```
- **个人邮箱**：`AnyeDuke@gmail.com` 已随公开历史暴露（提示级，不阻断）。
- 其余为 GitHub noreply（`anyeduke11@users.noreply.github.com`）及本地占位（`*.local`），无泄露风险。

**结论：通过（提示级）。** 存在 1 个已公开的个人邮箱，属提示级，非凭据泄露。

---

## 7. 新推送区间增量扫描（85a16d40..41ae4918）

命令：
```bash
git rev-list --count 85a16d40..41ae4918          -> 49
git rev-list --merges --count 85a16d40..41ae4918 -> 0
git diff --name-only 85a16d40..41ae4918 | wc -l  -> 661
```
- 区间 661 个变更文件，均为常规源码 / 测试 / 文档 / 迁移 / 前端组件 / `desktop/` 打包脚本 / `docs/v0.8.12/ablation_results/*.json` 等实验结果文件；未出现非预期的证书、密钥、`.env`、生产数据库或日志转储。
- **排除文件确认**：对 `SENTINEL_V9` / `sentinel-v9-linked-demo` / `*.zip` 在区间 diff 与 HEAD 中检索，**均为空**——此前排除的 `docs/SENTINEL_V9_产品设计PRD_实现版.md` 与 `docs/sentinel-v9-linked-demo.zip` **确实未进入该区间、也未进入 HEAD**。
- `workspace/` 草稿仍为 untracked，未入库。

**结论：通过。** 区间内无新增敏感面；两个应排除文件确认未入库。

---

## 8. 总体判定

**总判定：通过。**

- **真实凭据暴露：无。** 未发现任何可用的 API Key / Token / 私钥 / 密码入库；env、config 默认值、proxy 模板全部为空或占位。
- **本次推送（85a16d40..41ae4918）新增敏感面：无。** 区间 661 文件均为正常源码/文档/测试/迁移；两个应排除文件确认未入库；gitleaks 5 条命中全部为 `85a16d40` 之前的既有公开历史。
- **历史内部为 0 字节空文件的 `backend/cache_data.db`** 无数据。
- 注：实际推送提交数经复算为 49（背景称 44），已在 §0 记录，不影响结论。

---

## 低风险但已公开清单（PUBLIC 仓库，暴露面已存在于公开历史）

| 项 | 位置 | 类型（前 4 字符） | 说明 |
|---|---|---|---|
| 1 | `backend/services/content_pref_advisor.py:169` @`c56b3481` | `_MAX_TOKENS`（常量名） | gitleaks 误报，非凭据；仍在 HEAD |
| 2 | `backend/tests/test_alert_channels.py:177`（HEAD）@`e158d9b6` | `ding…` | 钉钉签名测试夹具 |
| 3 | `backend/tests/test_secrets_api.py:140` @`25f9761a` | `sk-t…` | 密钥 API 测试夹具；文件已删除 |
| 4 | `backend/tests/test_secrets_api.py:161` @`78e7177d` | `test…` | `MASTER_KEY` 测试常量 |
| 5 | `backend/tests/test_secrets_api.py:175` @`25f9761a` | `wron…` | 错误 master key 测试夹具 |
| 6 | git 历史提交者 | `AnyeDuke@gmail.com` | 个人邮箱暴露（提示级） |

以上均为**不可用的测试夹具 / 常量名 / 邮箱**，不构成真实凭据泄露；因仓库为 PUBLIC，历史上已公开，单列备查。

---

## 修复 / 加固建议

1. **（可选，低优先）** 清除历史测试夹具：如希望彻底消除公开历史中的夹具形态命中，可用 `git filter-repo` 改写含 `test_secrets_api.py` 等的历史——但会改写全部 commit SHA，代价高、收益低（内容为不可用夹具），**不建议**为本次审计专门执行。
2. **（提示级）** 补 `.gitignore`：增加根级 `data/**/*.db`（及 `data/**/*.db-*`）规则，封堵 §5 的 `data/*.db` 例外缺口。
3. **（提示级）** 公开提交邮箱：后续提交保持使用 GitHub noreply 邮箱，避免 `AnyeDuke@gmail.com` 等个人邮箱继续进入公开历史。
4. 保持现状的既有良好实践：`.env` / `proxy_config.json` / `*.db` 忽略、example 模板全占位、引擎 token 仅 env 读取 fail-closed。

---

*本报告由无上下文的独立只读审计者生成；所有结论均可由文中命令复现，未参考任何设计说明文档的结论。*
