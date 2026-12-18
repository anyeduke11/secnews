# DEP_UPGRADE_BATCH_2026-12-16 — 后端补丁/小版本升级批次立项

> 状态：**立项计划（未执行）**。本文件只出计划与实测数字，不改任何 `requirements*.txt`、不升级任何包。
> 关联：DEV-0570 · P2-A（2026-12-16 Codex 派发）· `docs/SECURITY_AUDIT.md` §3.1（上一轮清零记录，2026-08-30）

---

## 1. 实测基线（2026-12-16，本机 `.venv`）

### 1.1 lock 口径（CI 阻断式门禁同一命令）

```
.venv/bin/pip-audit -r backend/requirements.lock --skip-editable
→ No known vulnerabilities found
```

结论：**CI 主 job 的阻断式审计当前为绿**。`backend/requirements.lock` 共 75 个 pin，未含下列任何漏洞包。

### 1.2 全环境口径（weekly job 同一命令）

```
.venv/bin/pip-audit --skip-editable
→ 5 个包 / 87 条漏洞记录
```

| 包 | 当前版本 | 漏洞条数 | 最低修复版本 | 引入路径（`pip show Required-by`） | 是否在 lock |
|---|---|---|---|---|---|
| pillow | 12.3.0 | 42 | **13.0.0**（主版本） | Crawl4AI | 否 |
| filelock | 3.29.5 | 36 | **4.3.0**（主版本；CVE-2026-144405 修于 4.2.12，其余多数需 4.3.0） | huggingface_hub / python-discovery / virtualenv | 否 |
| soupsieve | 2.8.4 | 6 | **4.0.0**（主版本；逐条最低 2.9.0 / 2.10.0 / 3.0.2 / 4.0.0） | beautifulsoup4 ← Crawl4AI | 否 |
| brotli | 1.2.0 | 2 | **1.2.1**（补丁） | Crawl4AI | 否 |
| msgpack | 1.2.1 | 1 | **1.2.3**（补丁） | CacheControl ← Crawl4AI | 否 |

注：`filelock` / `soupsieve` 的「漏洞条数」按 pip-audit JSON 逐 advisory 计数，同一 CVE 在不同 fix 版本行会重复出现（如 brotli 的 PYSEC-2026-4322 计 2 条）；去重后的独立 advisory 数少于上表数字。

### 1.3 关键事实：漏洞全部来自非 lock 的可选/开发路径

- `pillow` / `brotli` / `soupsieve`(←beautifulsoup4) / `msgpack`(←CacheControl) 均由 **Crawl4AI 0.9.0** 带入；`crawl4ai` 只在 `backend/requirements-optional.txt` 声明（`crawl4ai>=0.8.9`，注释写明「仅当需要 crawl4ai 抓取路径时安装」），**不在 `requirements.lock`**。
- `filelock` 由 `virtualenv`（← `pre_commit`，开发工具链）与 `huggingface_hub`（← Crawl4AI）带入，同样不在 lock。
- 因此 **CI 阻断门禁看不到这些漏洞**，与 2026-08-30 记录的全环境缝隙（`docs/SECURITY_AUDIT.md` §3.2）同型。

### 1.4 前端（npm）现状

```
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
→ 4 vulnerabilities (2 moderate, 2 high)
```

| 包 | 严重度 | 说明 |
|---|---|---|
| react-router | high | 4 条 advisory（open redirect ×2、deserializeErrors 注入、matchPath ReDoS） |
| browserslist | high | 2 条（无界内存增长、custom stats 原型写入） |
| react-router-dom | moderate | 传递依赖 react-router |
| baseline-browser-mapping | moderate | invalid input 触发进程终止（DoS） |

本机默认 registry 为 npmmirror，其 audit 端点 404，故此前 CI 的 npm audit 实际是盲区。P2-B 已把 CI 步骤改为显式官方源 + 非阻断告警（`.github/workflows/ci.yml`）。

---

## 2. 本批范围（仅后端补丁/小版本）

### 2.1 逐包清单

| 包 | 当前 | 目标 | 依据 | 风险 |
|---|---|---|---|---|
| brotli | 1.2.0 | **1.2.1** | PYSEC-2026-4322 | 低：纯补丁；仅 Crawl4AI 路径使用 |
| msgpack | 1.2.1 | **1.2.3** | CVE-2026-114613 | 低：纯补丁；CacheControl 缓存路径 |
| soupsieve | 2.8.4 | **4.0.0** | PYSEC-2026-4170/4171、CVE-2026-126192/126193/126191/126190 | 中：主版本，但 bs4 声明 `soupsieve>=1.6.1` 无上界 + dry-run 无冲突；**2.10.0 不足**（仍留 3 条），故按 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1 修正为 4.0.0 |
| filelock | 3.29.5 | **4.3.0** | 35 条 CVE（主版本跃迁） | 中高：主版本；仅开发工具链（pre_commit/virtualenv）+ huggingface_hub 使用，**不在生产 lock**，可独立于 lock 升级；须验证 pre-commit 与 crawl4ai 缓存正常 |
| pillow | 12.3.0 | **13.0.0** | 42 条 PYSEC/CVE | 高：主版本；仅 Crawl4AI 图像路径使用，不在 lock。建议先做 Crawl4AI 冒烟（截图/图像提取） |

### 2.2 不在本批（排除项）

| 项 | 原因 |
|---|---|
| ~~`soupsieve → 4.0.0`~~ | **已并入本批**（原判断「bs4 有声明上界」经实查不成立：`Requires-Dist: soupsieve>=1.6.1` 无上界；见 DEV-0572） |
| 前端 `react-router` / `react-router-dom` 主版本（v6→v7） | 大版本升级，涉及路由 API 变化，单独立项 |
| `browserslist` / `baseline-browser-mapping` | 前端构建链，随前端大版本批处理 |
| React 19 / Vite 8 等前端框架大版本 | 单独立项 |
| `crawl4ai` 自身升级 | 可选路径依赖，先完成本批包级升级再评估 |

### 2.3 交付形态

1. `backend/requirements.lock`：本批 5 包均不在 lock，**lock 无需改动**（除非同时把 crawl4ai 纳入 lock，那属另一决策）。
2. `backend/requirements-optional.txt`：为 crawl4ai 增加传递依赖下限约束（`pillow>=13.0.0`、`brotli>=1.2.1`、`soupsieve>=4.0.0`、`msgpack>=1.2.3`、`filelock>=4.3.0`），防止重装回退到有漏洞版本。
3. `docs/SECURITY_AUDIT.md` §3 追加本批清零记录。

---

## 3. 验收命令（本批执行时须全部实跑）

```bash
# ① 依赖审计清零（lock + 全环境双口径）
.venv/bin/pip-audit -r backend/requirements.lock --skip-editable
.venv/bin/pip-audit --skip-editable

# ② 全量后端回归，不低于本批立项基线
.venv/bin/python3 -m pytest backend/tests/ -q

# ③ 静态检查
.venv/bin/ruff check backend/ scripts/

# ④ 启动冒烟
.venv/bin/python3 -c "import backend.main; print('import ok')"
python run.py &   # 监听 127.0.0.1:8000，curl /healthz 后 kill

# ⑤ Crawl4AI 路径冒烟（pillow/brotli/soupsieve 的消费方）
.venv/bin/python3 -c "import crawl4ai; print(crawl4ai.__version__)"
```

**通过线**：① 两条命令均 0 漏洞；② `passed ≥ 本批立项基线`（数字见 §4）、0 failed；③ ruff 0 错；④ `/healthz` 200。

---

## 4. 立项时基线（写入 DEV-0570）

- `pytest backend/tests/test_intel_gate_service.py -q` → **16 passed**（修复前 3 failed / 13 passed）
- `pytest backend/tests/ -q` → **5238 passed, 5 skipped in 800.50s (13:20)**（2026-12-16 10:03–10:17 UTC 实跑，exit 0）

本批执行后的通过线以此为准：**passed ≥ 5238 且 0 failed**。

---

## 5. 回滚方式

1. **venv 级**：`git checkout -- backend/requirements-optional.txt` 后 `pip install -r backend/requirements.lock -r backend/requirements-optional.txt` 重建。
2. **lock 级**（若本批未来触及 lock）：`git revert <commit>`，lock 版本回退即恢复旧 pin；CI 阻断式 pip-audit 会重新变红，属预期（回滚 = 接受已知漏洞）。
3. **单包级**：`pip install <pkg>==<旧版本>` 快速回退，验证后再决定是否改声明。

回滚后必须重跑 §3 的 ②③④，确认回到立项基线。

---

## 6. 风险与需 owner 拍板项

| # | 议题 | 选项 | 代价 / 风险 | 建议 |
|---|---|---|---|---|
| 1 | pillow 12→13 主版本 | A 本批升 / B 移出单独立项 | A：Crawl4AI 图像 API 可能破坏；B：42 条漏洞留存 | **A**，因 pillow 仅 Crawl4AI 可选路径使用，生产主路径不 import；配 ⑤ 冒烟 |
| 2 | filelock 3→4 主版本 | A 升 / B 只钉 `<4` 并接受漏洞 | A：pre-commit/virtualenv 兼容风险；B：35 条 CVE 留存于开发链 | **A**，开发链不进生产，风险面窄 |
| 3 | crawl4ai 是否纳入 lock | A 纳入 / B 保持 optional | A：lock 膨胀且 CI 安装变重；B：漏洞持续处于 CI 阻断门禁盲区 | **B**，但把 §2.3-2 的下限约束视为补偿控制 |
| 4 | 是否把全环境审计升为阻断 | A 升 / B 保持 weekly 报告模式 | A：新 CVE 披露即挂红；B：依赖人工跟踪 | **B**，对齐 `docs/SECURITY_AUDIT.md` 现有惯例 |

---

## 7. 本批未做的事（明确边界）

- 未修改 `backend/requirements.txt` / `requirements.lock` / `requirements-dev.txt` / `requirements-optional.txt`
- 未升级任何包
- 未改动前端 `package.json`
- 前端 4 条漏洞仅记录，不在本批处置
