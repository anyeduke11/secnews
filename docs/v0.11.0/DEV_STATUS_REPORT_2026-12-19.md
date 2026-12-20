# 开发进展报告（首版 2026-12-19，2026-12-20 更新）

> **性质**：清单型状态快照，不改变任何 PRD 契约、不构成发布授权。
> **盘点基线**：HEAD `65b162a1`（工作树除本报告外干净）· 最新 tag `v0.10.0`（`v0.11.0` **未打**）· 最近提交 DEV-0584（pi 通道崩塌根因留痕，2026-12-20，零代码改动）。
> **证据来源**：`HANDOFF.md`、[`PROGRESS.md`](PROGRESS.md)、`DEV_LOG.md`（DEV-0575~0584）、`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`、[`reviews/v0.11.0-spec-acceptance.md`](../../reviews/v0.11.0-spec-acceptance.md)、`reviews/llm-optimize-2026-12-19/`、`reviews/llm-channels-2026-12-19/`、[`docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`](../audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md)。
> **更新记录**：2026-12-20 — 基线由 `7e42bf19` 前移至 `65b162a1`；新增 DEV-0584（pi 根因留痕，FR-2「诊断 pi 崩塌根因」子项闭合）；活库与端口状态按今日实测复核（数字未变）；时间线改按 12-20 计（距 12-27 剩 7 天）。
> **口径标注**：**〔今日实测〕/〔12-20 实测〕**＝本代理 2026-12-19 与 12-20 亲跑（git / 端口 / sqlite 只读 / `generate_meta --check`）；**〔DEV-0583 实测〕**＝引用其终局门禁数字（本报告未重跑全量）；**〔12-13 验收口径〕**＝spec 验收首跑时点，12-18/19 的修复尚未经新一轮 spec 复审翻正。
> 前一版（2026-12-15，偏 FR 清单 + FR-2 证据细节）见 [`PRD_DEV_PROGRESS_2026-12-15.md`](PRD_DEV_PROGRESS_2026-12-15.md)。

---

## 0. 当前门禁快照

| 项 | 数值 | 来源 |
|---|---|---|
| 后端 pytest | **5,345 passed / 5 skipped**（535.20s） | 〔DEV-0583 实测〕 |
| 前端 vitest | **131 files / 945 passed** | 〔DEV-0583 实测〕 |
| `tsc --noEmit` / `vite build` | 0 错 / rc=0 | 〔DEV-0583 实测〕 |
| `generate_meta --check` | OK：jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21 | 〔12-20 复跑〕与 DEV-0583 一致 |
| `generate_agent_docs --check` / ruff | OK / All checks passed | 〔DEV-0583 实测〕 |
| `llm_usage_log` 最新行 | `2026-12-18T07:50:11Z`（pi 失败）；**近 24h 0 行** | 〔12-20 实测〕只读 URI（与 12-19 同） |
| `attention_events` | **0 行** | 〔12-20 实测〕 |
| `advice_drafts` | 12 条，最新 `2026-12-03` | 〔12-20 实测〕 |
| `v1_runs` | 9 条，最新 `2026-12-02` | 〔12-20 实测〕 |
| settings 键 | 有 `llm_provider_baseline`，**无** `llm_degraded_mode` | 〔12-20 实测〕 |
| 后端监听 | 8000 **无监听**；magpie 3425 在监听 | 〔12-20 实测〕`lsof` |
| tag | `v0.10.0` / `v0.9.0` / `v0.8.10`；`v0.11.0` 未打 | 〔12-20 实测〕 |

---

## 1. 已完成功能模块清单

### 1.1 v0.11.0 批次（B0–B5 代码面收口，复核链均成立）

| 批次 | 覆盖 FR | 完成度 | 验收状态 | 依据 |
|---|---|---|---|---|
| B0 交付链止血 | CI 六 job + 根目录卫生 | ✅ 100% | 收口（CI run 48988483055 全 job success） | PROGRESS 批次表 |
| B1 供给解锁 | FR-2 / FR-3 | 🟡 代码 100%，运行事实 0 | 代码面收口，观察窗未满 | `reviews/v0.11.0-b1/` |
| B2 行链贯通 | FR-4 / FR-5 / FR-6 | FR-5 ✅；FR-4/6 机制面 ✅ | 机制面收口；生产 run = 0 | `reviews/v0.11.0-b2/` |
| B3 复用+首印象 | FR-7 / FR-8 / FR-15 | ✅ 100% | 复核成立 | `reviews/v0.11.0-b3/` |
| B4 商业载体 | FR-9 / FR-16 / FR-17 | ✅ 代码面 100% | 复核成立；FR-17 走查待 owner | `reviews/v0.11.0-b4/` |
| B5 收敛与可见 | FR-10 / 11 / 12 / 13 / 14 / 18 | ✅ 代码面 100% | 复核成立（带尾账）；FR-18 N1 待裁决 | `reviews/v0.11.0-b5/` |
| B6 发布收口 | keygen + 观察窗 + tag | 🟡 硬步骤①完成 | **进行中** | DEV-0564 / HANDOFF |

### 1.2 工程与基础设施（12-07 起至 12-20）

| 模块 | 完成度 | 验收 | 依据 |
|---|---|---|---|
| 测试离线化（DNS fail-closed 守卫 + `offline_dns` fixture） | ✅ 100% | F5 复核成立 | DEV-0527 / `reviews/B-P0-NET-HYGIENE.md` |
| 根目录卫生守卫 + 遗留目录摘索引 | ✅ 100% | F5 复核成立 | DEV-0527 / `backend/tests/test_repo_root_hygiene.py` |
| 巨型文件行数守卫 + prompts / maintenance 拆分 | ✅ 100% | F5 复核成立 | DEV-0528 / `reviews/B-P0-SPLIT.md` |
| react-router 7.18.7 升级 + npm audit 转阻断 | ✅ 100% | 0 生产高危 | DEV-0576 |
| 3 个线上 5xx 修复 + 路由冒烟门禁 | ✅ 100% | 回归测试绿 | DEV-0575 / `test_api_fullssweep_regressions.py` |
| 规则文件漂移处置（owner 选 C） | ✅ 100% | `generate_agent_docs --check` OK | DEV-0577 |
| P0/P1/P2 修复计划 | **47/52 步**（90.4%） | 二轮复核 A6/A28/A29/A34/A35 转成立 | `docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md` |
| LLM 三通道主链（D18） | ✅ 代码 100% | R3 复核成立 | DEV-0582 / `reviews/llm-channels-2026-12-19/` |
| LLM 429 退避/冷却 + 并发观测 + 图像链修复 | ✅ 代码 100% | R3 复核**成立** | DEV-0583 / `reviews/llm-optimize-2026-12-19/` |
| FR-13 阅读回流接 v1 知识主表 + FR-12 研判队列 AI 质检入口 | ✅ 代码 100% | 定向 74 passed | DEV-0580 |
| **pi 通道崩塌根因诊断（FR-2 子项）** | ✅ 100% | 审计留痕 + FR-2 证据补注 | DEV-0584 / [`docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`](../audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md) |

### 1.3 产品子系统

| 子系统 | 状态 |
|---|---|
| SecNews 资讯雷达（19 采集器 / 14 质量门禁） | ✅ 已交付运行 |
| Knowledge LLM-Wiki（md 真源 + FTS5） | ✅ 已交付；FR-13 阅读回流已接 v1 主表（DEV-0580），`attention_events` 仍 0 行待重启 |
| Security Graph（ATT&CK / CVE / 合规） | ✅ 已交付 |
| SentinelShell NAV4 + V9 侧栏壳 | ✅ 已交付 |
| Pi 引擎（受管子进程，gate `agent_engine` 默认开） | ✅ 已交付；D18 后**降为兜底** |
| 审批一屏（FR-5）/ 首启向导（FR-15）/ 许可三态（FR-16） | ✅ 验收成立〔12-13 验收口径〕 |
| MCP 产品化（FR-18） | 🟡 代码面完成；默认暴露 16/21 vs 宣称 21，N1 裁决待 owner |

### 1.4 v0.11.0 spec 验收 18 FR 摘要（〔12-13 验收口径〕）

| 级别 | FR | 判定 |
|---|---|---|
| P0 | FR-1 | ⚠️ 已补 P95 基线（`reviews/v0.11.0-observation/p95-baseline-2026-12-13.md`），待复审翻正 |
| P0 | FR-2 | ❌ 不成立 — 12-19 D18 三云主链 + 基线重置（代码完成），运行期未验；**「诊断 pi 崩塌根因」子项已由 DEV-0584 闭合**（审计 `PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`） |
| P0 | FR-3 | ❌ 不成立 — 画像 4 ✅；drafts 周增 0、generated 全 0、阻断率 100% |
| P0 | FR-4 | ⏳ 无法判定 — 积压 7.0% ✅，观察窗未闭 |
| P0 | FR-5 | ✅ 成立 |
| P0 | FR-6 | ❌ 不成立 — 生产 run = 0；drill 24/25（`.env` 覆盖型） |
| P0 | FR-7 | ⏳ 无法判定 — 真实 adoption = 0，窗未闭 |
| P0 | FR-15 | ✅ 成立 |
| P0 | FR-16 | ✅ 成立 |
| P1 | FR-8 / 9 / 10 / 11 | ✅ 成立 |
| P1 | FR-13 | ⏳ 无法判定 — `attention_events` 0 行（今日实测仍 0） |
| P1 | FR-17 | ⏳ 无法判定 — 交付物齐，owner 未走查 |
| P2 | FR-12 / FR-18 | ❌ 不成立（延后已登记） |
| P2 | FR-14 | ✅ 成立 |

**汇总**：✅ 8 · ❌ 6 · ⏳ 4。

---

## 2. 正在开发中的任务

| 任务 | 进度 | 阻塞点 | 时间约束 |
|---|---|---|---|
| **v0.11.0 B6 发布收口** | B0–B5 = 5/7 批次；spec 8✅/6❌/4⏳ | ① 后端未重启（8000 无监听），D18 新配置未生效；② 观察窗自 ≈12-13 起算已约 8 天（14 天窗）；③ owner 未执行 FR-17 走查、FR-18 N1 裁决 | **12-27 trial 到期硬线**（与 14 天观察窗同日，剩 7 天） |
| **D18 LLM 三通道运行验证** | 代码 100%，运行期验证 **0%** | `python run.py` 未执行 → 基线后 `total=0`；health 三云、真实 tick 出文未验 | 依赖 owner 一步命令 |
| **FR-2 / FR-3 / FR-6 收口** | 机制面完成，运行事实零 | 同源：活库 24h 0 调用、drafts 周增 0、生产 run 0 | 依赖上一行 |
| **P0/P1/P2 计划余 5 步** | 47/52（90.4%） | 全为 owner 待办：P0-5 Step 3（降级签字，D18 后 owner 已指示不降级）、P0-6 四步（重启验证） | — |

> **不给出明确的完成日期估算**：剩余项全部是 owner 动作或观察窗，开发侧无可推进的阻塞项。唯一明确的时间事实是 **12-27**（trial 到期日 = 观察窗到期日）。

---

## 3. 待启动任务列表

| 优先级 | 任务 | 依赖 |
|---|---|---|
| **P0** | owner 执行 `python run.py` 重启 → 确认 `/api/observability/llm/health` 三云 `allowed=true`、图像默认 `sensenova-u1.6-lite`、健康面板出现限流/并发字段、跑一次真实任务看 `llm_usage_log` 近 1 日 `ok>0` | owner（HANDOFF §3 唯一可直接执行的第一步） |
| **P0** | `self_license` 激活 + FR-16 活库走查 | 上一条重启 |
| **P1** | FR-17 干净机 3 步装机走查 | owner |
| **P1** | FR-18 N1 裁决（A 解绑 / B 豁免） | owner |
| **P1** | `u1.6-lite` 多模态 chat 复验（两次 503 `NO_AVAILABLE_POOL`） | 上游可用性 |
| **P2** | 观察窗满复核（FR-3/6 供给窗、FR-7 adoption、FR-13 attention、FR-14⑥ 失败率） | 12-27 到期 + 实际 tick 运行数据 |
| **P2** | spec 验收复审翻正 → `v0.11.0` tag + 发布说明定稿 | 上述全部 |
| **P2** | 5 个存量巨型文件拆分（`jobs/maintenance.py` 1599 等，已登记锁不增长） | 单独批次 |
| **P2** | 依赖大版本升级：Vite 8 / Vitest 5 / jsdom 31、mcp 1.x→2.x、fastapi 0.141→0.168 | 单独立项（计划明确「本轮未纳入」） |
| **P2** | 治理遗留：CR-3 路由口径裁决、C-5 第三批（68>60）、`tech_stack` 孤儿清理 + 410 垫片摘除（sunset 0.9.0 已过）、PRD 是否纳入 `--check` 受管集合、gateway.py 是否拆 | 需 owner 裁决 |

---

## 4. 已发现的问题与风险

| 严重度 | 问题 | 状态 |
|---|---|---|
| 🔴 高 | **运行期 LLM 尚未验证**：8000 无监听、活库近 1 日 0 调用（〔今日实测〕；最新行 12-18 07:50Z）。D18 的 `llm.yaml` 新配置与 DEV-0582/0583 代码未进入运行进程 | 待 owner 重启；代码与复核链已就绪 |
| 🔴 高 | **12-27 许可试用到期硬线**（12-20 计剩 7 天），`self_license` 未激活 | owner 待办 |
| 🟠 中 | **FR-2 / FR-3 / FR-6 验收不成立**：基线后样本 0、drafts 周增 0、生产 run = 0 | 依赖上两项；按 D18 不注册降级 |
| 🟠 中 | **三云 429 限流**：SenseNova 共享池 429、qiniu 免费模型 429、agnes 偶发 500 | 已加退避/冷却/观测（DEV-0583 部分缓解），**未根治**，留观察池 |
| 🟠 中 | **观察窗全空**：`attention_events` 0 行〔今日实测〕、`advice_drafts` 12 条最新 12-03〔今日实测〕、真实 adoption = 0、生产 run 0 | 窗未闭（≈12-27） |
| 🟠 中 | **FR-12 / FR-18 未成立**：非 intel 真实产出 0；默认暴露 16/21 vs 宣称 21 | 前者依赖 LLM 恢复，后者待 owner N1 裁决 |
| 🟠 中 | **`sensenova-u1.6-lite` 多模态 chat 两次 503 `NO_AVAILABLE_POOL`** | 无法判定（仅文生图实测 200） |
| 🟠 中 | **pi 通道崩塌根因已落档**（DEV-0584，[`PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`](../audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md)）：默认模型指向的旧 Agnes 端点 `apihub.agnes-ai.com` 12-07 起不可用 + `--model` 未接线致全部撞同一死上游 → 90s 超时 1808 次；非凭据/配额/代码回归 | 已定位且修复（`729b8869` 接通 `--model`、D18 pi 降兜底）；12-20 复测 pi 5.5s 返回 OK，已无残留风险 |
| 🟡 低 | 429 冷却为单进程内存态，重启即清（单 worker 架构下有效） | 已登记边界 |
| 🟡 低 | 巨型文件：`gateway.py` 1370 行 + 5 个存量文件（1599/1578/1043/837/817） | 已登记基线锁「不增长」 |
| 🟡 低 | `tech_stack` service/repo/表孤儿 + 410 垫片 sunset 已过（v0.9.0 已发版） | 待裁决 |
| 🟡 低 | PRD 不在 `generate_meta --check` 受管集合（靠人工同步）；`core_routers` 正则逃逸已修但扩围待办 | 观察 |
| 🟡 低 | 依赖升级债（Vite 8 / mcp 2.x / fastapi 0.168） | 计划已登记「另行决策」 |

---

## 5. 与项目里程碑计划的对比

| 里程碑 | 计划/约定 | 实际 | 符合度 |
|---|---|---|---|
| v0.9.0 | 交付 | ✅ tag `v0.9.0` | 符合 |
| v0.10.0 | 交付 | ✅ tag `v0.10.0`（12-12） | 符合 |
| v0.11.0 | B0–B6 六批次 → spec 验收 → tag | B0–B5 代码面全部收口、复核成立；**spec 验收 12-13 判定不通过**（P0 仅 3/9 成立）；B6 进行中；**tag 未打** | **开发面符合，发布门不符合** |
| v0.11.0 关键依赖 | LLM 供给恢复 | 12-08 pi 崩塌（根因 12-20 已落档，DEV-0584）；12-15 三云前旧通道全断；12-19 D18 切三云主链 + 基线重置（代码完成），**运行期尚未验证** | 计划外新增（owner 12-19 指令「LLM 不降级」），进度受重启阻塞 |
| 12-27 硬线 | trial 到期 | 剩 7 天（12-20 计）；观察窗（≈12-13 起 14 天）同日到期 | ⚠️ 有风险 |

**总判断**：**代码交付符合计划节奏**（8 天内落 B5→B6 关键步骤、P0/P1/P2 47/52、D18 主链 + 运行期加固且每批有独立复核链）；**发布里程碑滞后**，滞后原因不是开发欠交付，而是「运行事实层」为零 + owner 侧动作未执行 + 观察窗未满。

---

## 6. 下一阶段核心工作安排

1. **立即（唯一可直接执行）**：owner 重启后端 `python run.py` → 验证三云 health `allowed=true`、图像默认 `sensenova-u1.6-lite`、健康面板限流/并发字段、跑真实任务看 `llm_usage_log` 近 1 日 `ok>0`。
2. **12-27 前**：`self_license` 激活 + FR-16 活库走查（顺带验收 registry 收敛与 migration 161 生效）。
3. **12-27 到期时**：观察窗满复核（FR-3/6 供给窗、FR-7 adoption、FR-13 attention、FR-14⑥ 失败率）。
4. **owner 待办并行**：FR-17 干净机走查、FR-18 N1 裁决、D16 定价素材（本版只出素材与切分表）。
5. **翻正后**：按 `reviews/v0.11.0-spec-acceptance.md` §2 逐条收口 → 复审 → `v0.11.0` tag + 发布说明定稿 + 收口终轮独立 reviewer。
6. **之后**：技术债批（巨型文件拆分 → 依赖大版本升级 → CR-3/C-5/tech_stack 清理）。

---

## 7. 复算命令（今日实测项可复跑）

```bash
git log --oneline -5 && git status --short && git tag --sort=-creatordate | head -4
lsof -nP -iTCP:8000 -sTCP:LISTEN        # 应无输出
lsof -nP -iTCP:3425 -sTCP:LISTEN        # magpie 在监听

.venv/bin/python3 - <<'PY'
import sqlite3, pathlib
p = pathlib.Path("backend/hotspot.db").resolve()
con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
cur = con.cursor()
print("latest llm_usage_log:", cur.execute("SELECT provider, ok, occurred_at FROM llm_usage_log ORDER BY id DESC LIMIT 1").fetchone())
print("attention_events:", cur.execute("SELECT COUNT(*) FROM attention_events").fetchone()[0])
print("advice_drafts:", cur.execute("SELECT COUNT(*), MAX(created_at) FROM advice_drafts").fetchone())
print("settings llm keys:", [r[0] for r in cur.execute("SELECT key FROM settings WHERE key LIKE 'llm%'")])
con.close()
PY
```

---

### 数据自证说明

- **12-20 亲测**：`git log/status/tag`、`lsof` 端口（8000 无监听 / 3425 在监听）、`generate_meta --check`（58/19/86/158/76/169/21 OK）、sqlite 只读查询（`llm_usage_log` 最新行与近 24h、`attention_events`、`advice_drafts`、`v1_runs`、settings 键）——与首版 12-19 实测一致。
- **12-19 亲测（首版）**：同口径的 git / 端口 / sqlite 查询。
- **未重跑**：全量 pytest / vitest（约 12 分钟），数字引用 DEV-0583 终局实测；DEV-0584 为零代码改动的文档留痕，未触发测试需求。
- **时点差**：`reviews/v0.11.0-spec-acceptance.md` 的 18 FR 判定为 **12-13** 时点；12-18/19 的修复（FR-12/13、LLM D18）与 12-20 的 FR-2 根因留痕尚未经新一轮 spec 验收复审——因此 FR 状态为「最新代码已动、验收结论仍为 12-13 口径」，待复验翻正。
