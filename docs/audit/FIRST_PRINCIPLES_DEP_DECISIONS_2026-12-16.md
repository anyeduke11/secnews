# FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16 — 依赖风险与审计门禁的第一性原理决策

> 状态：**决策文档（先于执行）**。本文件写于任何升级动作之前，是本批（DEV-0572）的执行依据。
> 关联：`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`（立项计划）· `docs/SECURITY_AUDIT.md` §3.1/§3.4（历史清零口径）
> 证据口径：全部数字来自本机 `.venv` 与 `frontend/` 的实跑输出，命令见各议题末尾。

---

## 议题 1：依赖升级的风险分级，判据是什么

### 1.1 为什么不能用 semver 主版本号判风险

semver 的主版本号只说明「上游声明了不兼容变更」，**不说明对本仓库是否不兼容**。真正的风险由三个可测维度决定：

| 维度 | 问题 | 可测证据 |
|---|---|---|
| **实际兼容性** | 上游声明约束是否允许？依赖解析是否可行？我方代码是否直接调用被改的 API？ | `Requires-Dist` 原文 + `pip install --dry-run` + 仓库内 `import` 面 |
| **爆炸半径** | 失败时影响生产主路径，还是开发/可选路径？失败是否 fail-soft？ | 调用链代码 + 配置开关 + fallback 分支 |
| **可回滚性** | 回滚是 `pip install <old>` 一条命令，还是需要改代码/改 lock？ | 是否在 `requirements.lock`、是否有 DB/数据迁移 |

主版本号只是「实际兼容性」的一个**弱先验**，不能替代实测。

### 1.2 按此判据重审 5 个包

实测证据（本轮实跑）：

```
.venv/bin/pip install --dry-run pillow==13.0.0 filelock==4.3.0 soupsieve==4.0.0 brotli==1.2.1 msgpack==1.2.3
→ Would install brotli-1.2.1 filelock-4.3.0 msgpack-1.2.3 pillow-13.0.0 soupsieve-4.0
```

上游声明约束（`site-packages/*.dist-info/METADATA` 原文）：

| 包 | 消费方声明 | 是否容许目标版本 |
|---|---|---|
| pillow | `Crawl4AI: Requires-Dist: pillow>=10.4` | ✅ 无上界 |
| filelock | `huggingface_hub: filelock>=3.10.0`；`virtualenv: filelock<5,>=3.24.2`；`python_discovery: filelock>=3.16.1` | ✅ 4.3.0 < 5 |
| soupsieve | `beautifulsoup4: Requires-Dist: soupsieve>=1.6.1` | ✅ 无上界 |
| brotli | `Crawl4AI: Requires-Dist: brotli>=1.1.0` | ✅ |
| msgpack | `CacheControl` 消费 | ✅ |

仓库内直接 `import` 面（`Grep` 实测）：

```
backend/parsers/crawl4ai_parser.py:95   from crawl4ai.async_configs import CrawlerRunConfig
backend/utils/crawl4ai_client.py:53     from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
backend/utils/crawl4ai_client.py:298    from crawl4ai import CacheMode
→ PIL / filelock / soupsieve / bs4 / brotli / msgpack：仓库自有代码零直接 import
```

**爆炸半径的精确判定（本轮修正立项文档的一处低估）**：
立项文档 §1.3 称这些包「全部来自非 lock 的可选路径」。经代码核实，**「不在 lock」属实，但「可选」需分层**：

- `backend/collectors/base.py:75` **顶层无条件** `from backend.utils.crawl4ai_client import fetch_html, is_available`；
- `backend/utils/crawl4ai_client.py:52-58` 用 `try/except ImportError` 包裹 `from crawl4ai import ...`，缺失时 `HAS_CRAWL4AI=False` → fail-soft 降级 aiohttp；
- `backend/collectors/crawl_config.yaml` 的 `crawl4ai.enabled` 当前为 **`true`**（注释：生产默认开启，测试环境经 conftest 指向 disabled yaml 隔离）。

⇒ 结论：crawl4ai 在**已安装**的生产环境中**参与采集主路径**，不是纯旁路。但它有两层 fail-soft（ImportError 捕获 + aiohttp fallback），且仓库零直接调用 PIL/soupsieve API，**失败表现为「降级为 aiohttp」，而非「进程崩溃」**。
⇒ 进一步：`crawl4ai/async_crawler_strategy.py:13` 顶层 `from PIL import Image, ImageDraw, ImageFont` —— pillow 若在 import 期不兼容，会以 ImportError 形式被上述 try 捕获并静默降级（可用性损失，非可用性中断）。

| 包 | 实际兼容性 | 爆炸半径 | 可回滚性 | 本批判定 |
|---|---|---|---|---|
| pillow 12.3.0→13.0.0 | 声明容许；仓库零直调；crawl4ai 顶层 import 受 try 保护 | 采集主路径，但有 aiohttp fallback | `pip install pillow==12.3.0`；不在 lock | **进本批**，以 import + 采集冒烟兜底 |
| filelock 3.29.5→4.3.0 | 三个消费方声明均容许 4.x | dev 工具链（pre_commit/virtualenv）+ huggingface_hub，不进服务运行路径 | 同上 | **进本批** |
| soupsieve 2.8.4→4.0.0 | bs4 声明无上界；bs4 是选择器 API 的唯一消费方 | 采集解析路径，有 fallback | 同上 | **进本批**（4.0.0 而非 2.10.0，见下） |
| brotli 1.2.0→1.2.1 | 补丁，声明容许 | 采集压缩解码 | 同上 | **进本批** |
| msgpack 1.2.1→1.2.3 | 补丁 | CacheControl 缓存 | 同上 | **进本批** |

**soupsieve 版本选择**：立项计划写「升 2.10.0」，但实测 2.10.0 仍留 3 条（CVE-2026-126190 fix=4.0.0；CVE-2026-126193/126191 fix=3.0.2），与「清零」目标互斥。按本议题判据，4.0.0 的**实际兼容性**由 bs4 的无上界声明 + dry-run 无冲突共同保证，故选 4.0.0 而非 2.10.0 —— 这是对计划文档的**有依据修正**，不是扩大范围。

> **决定 1**：依赖升级风险以「实际兼容性 + 爆炸半径 + 可回滚性」三维判据分级，**不以 semver 主版本号单独定级**；据此 pillow 13 / filelock 4 / soupsieve 4 全部**进本批**，理由是上游声明容许 + 仓库零直调 + 不在 lock 可一条命令回滚 + 存在 fail-soft 降级；soupsieve 目标版本由 2.10.0 **修正为 4.0.0**。

---

## 议题 2：漏洞计数的口径

### 2.1 三种口径实测

```
.venv/bin/pip-audit --skip-editable -f json
→ records（逐 advisory 行）= 87
→ unique advisory id（去重后）    = 86
→ 受影响包数                     = 5
```

逐包分解：

| 包 | records | unique id | 差异原因 |
|---|---|---|---|
| pillow | 42 | 42 | 一一对应 |
| filelock | 36 | 36 | 一一对应（4 种 fix 版本） |
| soupsieve | 6 | 6 | 一一对应（fix 2.9.0/2.10.0/3.0.2/4.0.0） |
| brotli | 2 | 1 | **同一 `PYSEC-2026-4322` 被输出两行**（同 fix 1.2.1） |
| msgpack | 1 | 1 | — |

跨包重复 id：**0**（无一个 advisory 同时命中两个包）。

### 2.2 各口径对决策的含义

| 口径 | 数值 | 适合做什么 | 不适合做什么 |
|---|---|---|---|
| **records**（逐行） | 87 | 观察工具输出变化、与历史记录逐字对账（§3.1/§3.4 用的就是这个） | 作为门禁阈值：同一 advisory 的重复行会让数字虚高，产生「升了版本条数没降」的假信号 |
| **unique advisory id** | 86 | 门禁阈值、风险排序（每条 CVE 只算一次） | 无法反映一个 CVE 需要跨多个版本才能修（如 soupsieve 的 4 种 fix） |
| **受影响包数** | 5 | 快速判断「要不要动」，与爆炸半径天然对齐 | 掩盖单包内 42 条与 1 条的严重度差异 |

关键洞察：**漏洞「条数」不是风险量纲**。pillow 42 条全在采集图像路径且有 fallback，msgpack 1 条在缓存路径——按条数排序会得出「先修 pillow」的结论，但按爆炸半径排序应「先修 filelock（开发链、零 fallback 风险）与补丁级」。因此条数只用于**对账**，不用于**排序**。

> **决定 2**：报告与人读记录采用 **records 口径**（与 `docs/SECURITY_AUDIT.md` §3.1/§3.4 历史一致，便于纵向对账），并**同时标注 unique id 与包数**；门禁阈值采用 **「unique advisory id = 0 且受影响包 = 0」双条件**，不使用 records 数作为阈值。

---

## 议题 3：审计门禁该阻断还是告警

### 3.1 从收益与噪声推导

阻断的收益 = 「已知漏洞进入可交付产物的概率」×「修复成本的可控性」；阻断的成本 = 「新 CVE 披露频率」×「修复所需时间（含等待上游发版）」。

两个变量把门禁分成两类：

| 集合 | 是否可控 | 新漏洞来源 | 结论 |
|---|---|---|---|
| **lock 口径**（`pip-audit -r requirements.lock`） | 完全可控：每个 pin 由我方决定 | 仅「已钉版本被事后披露」 | **阻断**——升级是一条命令，且 lock 是 CI 安装的唯一来源 |
| **全环境口径**（`pip-audit --skip-editable`） | 不可控：含 optional/dev 路径与传递依赖 | 上游披露即变红，修复可能需等上游发版 | **告警**——阻断会因不可控外部事件挂红，训练出「绕过门禁」的习惯 |
| **npm audit** | 部分可控：直接依赖可控，传递依赖受上游约束 | 同上 | **当前告警**，见下 |

### 3.2 npm audit 升 blocking 的触发条件

现状：`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **4 条（2 moderate / 2 high）**，其中 `react-router` high 需要 **7.18.3+**（npm 实查：6.x 最新 6.30.6 仍在 `6.0.0 - 7.18.2` 受影响区间，react-router 最新 8.5.4，react-router-dom 最新 7.18.7）。不修大版本就无法清零 ⇒ 现在升 blocking 等于「永久红门」。

因此给出**明确触发条件**（三者满足其一即升 blocking）：

1. `npm audit --omit=dev --audit-level=high` 剩余 high+ 条目 = **0**（即 react-router 大版本落地后），此时阻断才有意义；
2. 新增漏洞位于**同 major 的可修区间**（即 `npm audit fix` 能在不跨大版本的前提下清零）——此时不修属我方责任；
3. 漏洞位于**前端运行时且可被外部输入触发**（如 XSS / 任意代码执行），且无等价缓解——此时即使需大版本也应阻断并立即排期。

补充约束：升 blocking 必须与 `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md` 的落地**同一批**完成，避免「门禁先红、修复后到」的空窗。

> **决定 3**：lock 口径审计**保持阻断**；全环境 pip-audit **保持 weekly 告警**（对齐 §3.2 惯例）；npm audit **本批保持 `::warning::` 不阻断**，升 blocking 的三条触发条件写入 react-router 立项文档，且与升级同批落地。

---

## 议题 4：本批执行决定汇总

| # | 做什么 / 不做什么 | 为什么 |
|---|---|---|
| 1 | **做**：venv 升级 pillow 13.0.0 / filelock 4.3.0 / soupsieve 4.0.0 / brotli 1.2.1 / msgpack 1.2.3 | 议题 1：声明容许 + dry-run 无冲突 + 不在 lock + 可一条命令回滚 |
| 2 | **做**：`backend/requirements-optional.txt` 追加五条下限约束 | 防止重装把 optional 路径拉回有漏洞版本；lock 不含这些包，下限约束是唯一补偿控制 |
| 3 | **做**：前端 `browserslist` 升 `^4.29.6` | 官方源实查最新 4.29.6，落在 `^4.28.4` 声明范围内，且修复 `<=4.28.6` 的 2 条 high；传递依赖 `baseline-browser-mapping` 随其抬升到 2.11.0+ |
| 4 | **不做**：react-router / react-router-dom 大版本 | 6.x 最新 6.30.6 仍在受影响区间，修于 7.18.3+；涉及路由 API 破坏性变更，单独立项 |
| 5 | **不做**：把 crawl4ai 纳入 lock | 会使 CI 安装变重且引入 playwright 浏览器依赖；以议题 1 的下限约束 + 冒烟测试作为补偿控制 |
| 6 | **不做**：npm audit 升 blocking | 议题 3：react-router high 未修前阻断=永久红门 |
| 7 | **不做**：修 API_FULLSWEEP 的 F1-F11 | 与本批主题无关，另批处置；本批仅把报告入册 |
| 8 | **不做**：改 `backend/requirements.lock` | 5 包均不在 lock，改动会引入无关 diff |

---

## 附：本文件引用的实测命令

```bash
.venv/bin/pip-audit -r backend/requirements.lock --skip-editable          # → No known vulnerabilities found
.venv/bin/pip-audit --skip-editable                                        # → Found 87 known vulnerabilities in 5 packages
.venv/bin/pip-audit --skip-editable -f json -o /tmp/audit_before.json      # → records 87 / unique 86 / packages 5
.venv/bin/pip install --dry-run pillow==13.0.0 filelock==4.3.0 soupsieve==4.0.0 brotli==1.2.1 msgpack==1.2.3
grep -iE "^Requires-Dist:" .venv/lib/python3.14/site-packages/{beautifulsoup4,crawl4ai,huggingface_hub,virtualenv,python_discovery}-*.dist-info/METADATA
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org   # → 4 vulnerabilities (2 moderate, 2 high)
cd frontend && npm view browserslist version --registry=https://registry.npmjs.org               # → 4.29.6
cd frontend && npm view react-router version --registry=https://registry.npmjs.org               # → 8.5.4
cd frontend && npm view react-router@6 version --registry=https://registry.npmjs.org             # → 6.30.5 / 6.30.6
cd frontend && npm view react-router-dom version --registry=https://registry.npmjs.org           # → 7.18.7
```
