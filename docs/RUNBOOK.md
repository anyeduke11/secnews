# 运维手册 (Runbook)

## 启动与停止

### 后端

```bash
# 启动后端 (FastAPI + APScheduler)
python run.py
# → http://127.0.0.1:8000，自动启动采集调度器

# 指定端口
PORT=8001 python run.py
```

### 前端

```bash
cd frontend && npm run dev
# → http://localhost:8898
```

### 停止

```bash
# 找到后端 PID
lsof -i :8000 | grep LISTEN

# 停止
kill <pid>
# 或直接 Ctrl+C (前台运行)
```

### 生产构建

```bash
cd frontend && npm run build
# → tsc + vite build，输出到 dist/
```

## API Token 鉴权（v0.9.0 B-4，DEV-0518）

后端默认启用本机回环凭据（FULLSITE_AUDIT P0-4 方案 A 全量落地）。三态由
env `HOTSPOT_API_TOKEN` 决定：

| env 状态 | 行为 |
|----------|------|
| 未设置（默认） | token 启用：读 `backend/data/api_token`，缺失自动生成随机值并 0600 落盘 |
| 显式非空 | token 启用：按设定值校验 |
| 显式 `""` | token 与来源守卫全部直通（回滚口径，见计划 §8；pytest 基线态） |

凭据双通道：`X-Hotspot-Token: <token>` 优先，回退 `Authorization: Bearer <token>`
（pi 引擎 SDK 原生走 Bearer）。豁免路径仅 `/api/health` 与静态资源；其余
`/api/*` `/mcp/*` 读写均需凭据。

携带面已自动接通（无需手工带头）：`frontend/vite.config.ts` dev 代理、
`desktop/main.js` 内嵌后端 env + 反代、`agent-engine` builtin_fetch / 出站网关、
`scripts/` 运维脚本（`scripts/common/api_token.py::auth_headers()`）。

> **v0.11.0 P1-7（F-10）受管引擎最小权限变更**：`backend/agent_engine/supervisor.py::_env`
> 改为 allowlist，默认**不再**把后端全权 admin token（`HOTSPOT_API_TOKEN` /
> `resolve_api_token()`）注入受管子进程；引擎自身只拿到 `AGENT_ENGINE_TOKEN`。
> 若开启 `AGENT_ENGINE_TOOLS` 让引擎 `builtin_fetch`/回写访问后端回环 API，需要显式
> opt-in（高风险，会把 admin bearer 暴露给子进程）：
> `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1 python run.py`；未设置时调用受鉴权端点会 401（预期）。

> **v0.11.0 P1 修复（2026-12-28 自动审查 item 11）**：默认启用引擎取数不再全 401。
> `supervisor._env` 总会注入 `AGENT_ENGINE_FETCH_TOKEN` — 由后端 token 经 sha256
> 派生（`api_token.resolve_fetch_token()`）的 scope 受限只读令牌：
> `TokenAuthMiddleware` 只放行「GET + `builtin_fetch` 白名单内 11 个静态路径」，
> 写方法/越界路径仍 401（实测：fetch token GET `/api/hotspots` 200、
> GET `/api/profile` 401、POST `/api/annotations` 401）。admin token 仍只在显式
> `AGENT_ENGINE_INJECT_BACKEND_TOKEN=1` 时注入（FR-9 `builtin_act` 写回仍需它）。
> 引擎侧 `config.ts::backendToken` 优先 admin token（若 opt-in），否则用 fetch token。

手工 curl 示例：

```bash
# 取 token（默认态直接读落盘文件；env 显式设定时同值）
TOK=$(python3 scripts/common/api_token.py)
curl -H "X-Hotspot-Token: $TOK" http://127.0.0.1:8000/api/hotspots?limit=5 | jq '.items|length'
curl -X POST -H "X-Hotspot-Token: $TOK" -H 'Content-Type: application/json' \
     -d '{"name":"demo"}' http://127.0.0.1:8000/api/<写接口>
```

来源守卫（同随 token 启用）：Host 必须是回环，写请求的 Origin/Sec-Fetch-Site
不得跨站，带体写请求 Content-Type 必须是 JSON（表单/text → 415，防简单请求
CSRF）。局域网访问需求显式追加可信 Host：

```bash
HOTSPOT_TRUSTED_HOSTS=192.168.1.10,hotspot.lan python run.py
```

临时回滚（不建议常开）：`HOTSPOT_API_TOKEN="" python run.py` 即回 B-4 前行为。

## 状态查询

```bash
# 后端健康检查（豁免路径，无需 token）
curl http://127.0.0.1:8000/api/health | jq '.'

# 调度器状态
curl http://127.0.0.1:8000/api/health | jq '.components.scheduler'

# 采集器状态
curl http://127.0.0.1:8000/api/health | jq '.components.collectors'

# 查看数据库大小
ls -lh backend/hotspot.db

# 查看调度器已注册 job (P4-9: apscheduler 未持久化到 SQLite, 改查健康接口)
curl http://127.0.0.1:8000/api/health | jq '.components.scheduler'
```

## 故障排查

| 症状 | 排查 |
|------|------|
| 端口 8000 占用 | `scripts/restart_backend.sh --stop-only`（TERM 整组→有界等→逃逸 KILL, R5 SOP）；手工兜底 `lsof -i :8000` → 找 PID → `kill <pid>` |
| 端口 8898 占用 | `lsof -i :8898` → 8898 是前端固定 dev 端口，先确认是否已有前端实例在跑 |
| 启动后端报错 | 检查 `.venv` 是否激活，`pip install -r backend/requirements.txt` |
| 前端启动报错 | `cd frontend && npm install` 重新安装依赖 |
| 采集无数据 | 检查 `backend/proxy_config.json` 代理配置 |
| 数据库损坏 | `sqlite3 backend/hotspot.db "PRAGMA integrity_check;"` |
| 22h 假死 (本周资讯空) | 见下面「如何手动追抓资讯」 |

### 日志路径

- 应用日志：`backend/logs/hotspot.log`
- 后端 stdout：终端输出（前端运行时不写文件）

## 如何手动追抓资讯

`collection_service.py` 的 `asyncio.Lock` 跨进程不释放的根因**未修**（独立 PR），
但加了「被动保护 + 主动补救」双保险：

### A. 被动保护：watchdog

每 60s 跑一次 `catchup_watchdog_job`，扫 `collection_runs` 找
`started_at < now-600s AND finished_at IS NULL` 的孤儿行：

1. 标 `status='failed', error_msg='watchdog: timeout after 600s'`
2. 防抖 5min 后自动 enqueue 一次 auto catchup
3. 写 `last_orphan_recovery_at` 时间戳到 `catchup_service` 模块级变量

健康检查暴露：

```bash
curl http://127.0.0.1:8000/api/health | jq '.components.collectors'
# 看 last_orphan_recovery_at — 最近一次 watchdog 触发时间
```

### B. 主动补救：API + UI

**API 调用**（无 UI 时直接调）：

```bash
# 1) 触发 24h 内追抓 (max_per_source=20 避免冲源)
curl -X POST http://127.0.0.1:8000/api/catchup/run \
  -H "Content-Type: application/json" \
  -d '{"since":"'$(date -u -v-24H +%Y-%m-%dT%H:%M:%SZ)'","max_per_source":20}'
# → 202 {"run_id": N, "status": "running", "mode": "manual"}

# 2) 看进度
curl http://127.0.0.1:8000/api/catchup/status?limit=5
# → { current_running: {...}, recent: [...], last_orphan_recovery_at: "..." }

# 3) 中止 (如果跑太久)
curl -X POST http://127.0.0.1:8000/api/catchup/abort \
  -H "Content-Type: application/json" -d '{}'
# → 200 {"ok": true, "aborted_run_id": N}
```

**UI 操作**（推荐）：

1. 打开首页 → Header 右侧 🔄 「追抓资讯」按钮
2. 点击 → 默认追 24h 内全分类 (max_per_source=20)
3. running 时按钮变「追抓中…」，旁边出现 ⏹ 中止按钮 + 实时进度 `run #N: 5/12 源, 28 条`
4. 终态后 toast 提示成功/部分/失败
5. 已有 manual 在跑时点击会弹 toast「已有 manual 追抓在跑」

### C. 紧急止血：冷启动

如果 22h+ 假死、watchdog 也没救回来：

**标准动作（DEV-0303 R5 SOP 脚本, 推荐）**：

```bash
scripts/restart_backend.sh
# TERM 整组 → 有界等端口释放 (默认 20s) → 超时逃逸 KILL → 前台启动
# 只停不起: scripts/restart_backend.sh --stop-only
# 自定义等待: HOTSPOT_STOP_WAIT=30 scripts/restart_backend.sh
```

停机现在是有界且快的（DEV-0301/0302/0303）：SSE 停机哨兵让长连接 1s 内终结、
退出尾闸保证进程必死不挂、残留进程组由启动闸自动收割（R4）。
典型停机 ~2s, 上界 ~20s（HOTSPOT_STOP_WAIT 可调）。

**手工兜底**（脚本不可用时）：

```bash
# 1) 找后端 PID
ps aux | grep "uvicorn\|python run.py" | grep -v grep

# 2) 杀进程 (优先整组, 含 uvicorn 子进程)
kill <pid>          # 或: kill -TERM -- -<pgid>

# 3) 重启 (冷启动重置 asyncio.Lock 残影; 残留进程组会被启动闸自动收割)
python run.py

# 4) 冷启动后会立即跑一次 collect_all (collect_all_job 启动触发),
#    并在 1 分钟内被 watchdog 检测 → 自动 enqueue auto catchup
```

### D. 死源复活

每天 03:00 (Asia/Shanghai) `source_revival_check_job` 跑一次，
对 `status='dead' AND last_checked_at < now-7d` 的源做 HEAD 探测：

- 2xx/3xx → 复活 (`status='active', zero_yield_runs=0`)
- 4xx/5xx/timeout → 保持 dead, 更新 `last_checked_at`

复活后**不主动**跑全量 collect — 下一个 `collect_all_job` (每 5min) 会自然带它。

### E. 追抓跳过的源

`source_stats.status='dead' AND last_checked_at < now-24h` 的源视为已知死,
不进入追抓配额。如果发现"追抓跑了 0 条"：

```bash
sqlite3 backend/hotspot.db \
  "SELECT category, source_name, status, last_checked_at, last_error
   FROM source_stats WHERE status='dead' ORDER BY last_checked_at DESC LIMIT 20;"
```

修复路径:
1. 配代理: `backend/proxy_config.json` 加 `http://127.0.0.1:7897`
2. 等次日 03:00 复活 job
3. 手动复跑: `python -c "from backend.services.source_revival_service import revive_all_dead; print(revive_all_dead())"`

## 数据库维护

```bash
# 手动 VACUUM
sqlite3 backend/hotspot.db "VACUUM;"

# 完整性检查
sqlite3 backend/hotspot.db "PRAGMA integrity_check;"

# 查看各表大小
sqlite3 backend/hotspot.db "
SELECT name, SUM(pgsize) as size_bytes
FROM dbstat GROUP BY name ORDER BY size_bytes DESC LIMIT 20;"

# 备份
cp backend/hotspot.db backend/hotspot.db.backup
```

## 本地运维与审计工具（不入门禁）

以下脚本**不在 CI / pre-commit 运行**（依赖活后端、主动出网、或只读运行数据），按需本地手动执行。
分类依据见 `docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`。

```bash
# ── 运行数据健康（2026-12-24 从 CI 移出，见 docs/audit/AUTOMATION_REVIEW_2026-12-24.md）──
# 这两个脚本断言 llm-wiki-2.0/*.json（gitignored），干净 checkout 无该文件故在 CI 里是死门；
# 本地有运行数据时才有意义。
python scripts/check_graph_schema.py          # llm-wiki-2.0/graph.json schema
python scripts/check_retention_decay.py       # retention 健康度 (注意: 与 decay job 口径见 §兴趣引擎周审计)

# ── 需活后端（本地起 8000 后）──
python scripts/check_endpoints.py             # 端点健康冒烟
python scripts/check_workstation_runtime.py   # 工作台运行态 / 端口

# ── 主动出网 / 抓取（勿在 CI 跑）──
python scripts/check_source_fetch.py --offline   # 信源抓取可用性（--offline 不联网预检）

# ── 一次性/周期审计（DB 只读）──
python scripts/audit_zero_consumption_endpoints.py   # 零消费端点
python scripts/audit_dead_source_triage.py           # 死源诊断 → reports/dead_source_triage.*
python scripts/audit_network_paths.py                # 抓取网络路径 → reports/network_paths.*
python scripts/audit_source_value.py                 # 源有用性排行 → reports/source_value.*
python scripts/audit_quality_gates.py                # 质量门
```

- **已退役**：`scripts/retired/check_v1_endpoint_parity.py`（检查 skill-registry/codegarden/dsh 等已删域，恒不过；不接入门禁）。
- **已接入门禁（advisory）**：`scripts/check_frontend_dead_modules.py`（前端不可达源文件，CI frontend job，仅告警不阻断）。

## 实践域词表周审计 (Workbench Focus P1, DEV-0179)

每周一次（建议周一早上），对词表打标做人工抽检，防漂移:

```bash
# 1. 采样近一周资讯 40 条, 词表预打标, 生成待标注报告 (DB 只读)
python scripts/audit_practice_domain_sample.py --sample 40 --window 7d
#    → reports/practice_domain_review_<时间戳>.md

# 2. 人工把报告里 truth 列填上真值 (8 域 id 或 none)

# 3. 回读计算真实准确率 (门槛 80%)
python scripts/audit_practice_domain_sample.py --grade reports/practice_domain_review_<时间戳>.md
```

- 低于 80%: 按 PRD 修订 `TAG_PRACTICE_MAP`/`TITLE_PRACTICE_RULES` 词表，改完必须跑
  `python scripts/check_practice_domain_lexicon.py --check`（同源回归护栏，须保持 100%）。
- 同时抽查 `GET /api/observability/audit` 与 info_filter 拒绝样本（Settings → 资讯筛选门禁），
  防止关键词误杀关键信息。

## 兴趣引擎周审计 (Interest PRD R2, DEV-0184/0187)

与词表周审计同周期执行; 四步全部 DB 只读:

| 步骤 | 命令 | 判据 |
|---|---|---|
| 1. 词表回归 | `python scripts/check_practice_domain_lexicon.py --check` | 100% 过, 否则先修词表 |
| 2. 引擎健康 | `python scripts/audit_interest_hit_rate.py --json > reports/interest_audit_<日期>.json` | 人工浏览信号分布 / 漂移状态 / Feed 覆盖率 |
| 3. 重校触发判断 | 看步骤 2 输出的 W30 饱和度 | 信号 ≥100 条或上线满 14 天 → 跑步骤 4 |
| 4. 权重重校判定 | `python scripts/audit_interest_recalibration.py` | 有建议项 → owner 裁决后手改 `interest_engine_service.py` 常数并 commit |

- 漂移提示阈值 (`DRIFT_TOP_N=3` / `DRIFT_OVERLAP_MIN=2`) 与步骤 4 同窗口调整, 变更走 commit。
- 审计是"人看"的动作, 不做调度自动化; 机器只产只读报告。
- 月度附加: 跑一次无偏人评采样 (`audit_practice_domain_sample.py --sample 40`),
  准确率 <80% 时优先修词表再动引擎。

## 工作台 θ 周抽检 (v0.8.12 FR-P1-03 / OQ-04 校准机制)

与词表/兴趣周审计同周期执行（建议周一早上）; 全程 DB 只读, 审计是"人看"的动作,
不做调度自动化。θ 现状: 默认 0.6（`_INTEL_AUTO_CONFIRM_DEFAULT`），
`HOTSPOT_INTEL_AUTO_CONFIRM_CONF` env 覆盖（越界值 clamp 到 [0,1]）; 存量 `created_by='agent'`
情报 97 条 confidence 呈双峰, 0.6 处自然分界（**取证快照 2026-12-01**, 数字随采集增长,
以当次 SQL 实测为准, 见 PRD §13 OQ-04）。

```bash
# 1. 采样: 近 7 天被自动确认的情报随机 10 条
sqlite3 -header -column backend/hotspot.db "
SELECT id, confidence, intel_domain,
       json_extract(payload,'$.summary') AS summary, created_at
FROM intel_items
WHERE created_by='agent' AND status='confirmed'
  AND created_at >= date('now','-7 day')
ORDER BY RANDOM() LIMIT 10;"

# 2. 反向抽检 (配合 S2 判据): 近 7 天 AI 判"画像均无关"的阻断条目
sqlite3 -header -column backend/hotspot.db "
SELECT id, intel_ref, decision, judged_by, reason_summary, created_at
FROM advice_suppressions
WHERE decision='no_relevant_profile' AND reverted=0
  AND created_at >= date('now','-7 day')
ORDER BY RANDOM() LIMIT 10;"
```

- **记录表**: 每周落 `reports/theta_weekly_<ISO周号>.md`，列:
  `周次 | intel_id/suppression_id | confidence | 摘要(截断) | 人工判定(正确/误确认|误挡) | 误判成因(抽取失真/无关/重复/其他) | 备注`。
- **判据与动作**（对齐 PRD §10.4）:
  - 正向误确认 ≥3/10（误判率 >20%，AC-03 退出线）→ 召开 θ 评审：上调
    `HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 或修抽取 prompt（θ 改动即调推送面）。
  - 反向（S2）抽检 10 条中 ≥3 条实为相关 → 关闭语义判定回退字面 `match_score`
    （pi 置不可用即自然回退, `relevance_caller=None` 路径）。
  - S1（驳回率 >50% 连续 5 工作日）/ S6（审核耗时 >30 分钟/日 连续 3 日）→ 分别
    暂停自动生成 / 提高 θ 或收紧相关性。
- **回滚底线**: `HOTSPOT_INTEL_AUTO_CONFIRM_CONF=1.0` ≈ 停自动确认回人工
  （即 v0.8.11 行为）。**非绝对全停**: 判定为 `conf >= θ`，θ=1.0 时 confidence 恰为 1.0
  的条目仍会被自动确认（快照 2026-12-01 实测该类 0 行；若抽取侧出现 1.0 满分需改用
  `> 1.0` 之外的手段，如关 job）。

## intel_domain 分类规则热修与存量重标（v0.9.0 R0.5，DEV-0519）

`backend/services/intel_domain_service.py` 的词表/匹配规则改动**不会在常驻进程内生效**：
`run.py` 启动时已加载模块，此后新入料仍按旧规则打标，会把重标结果增量回写。
（实测根因：PID 28412 启动 08:25:58 早于热修 mtime 10:06 → 现库复跑 `changed=13`。）

正确顺序 —— **改规则 → 重启后端 → re-tag 收敛 → 复算**：

```bash
# 1. 重启后端（否则第 2 步的结论会被旧规则回写）
#    见 §启动与停止；dev 并行模式加 HOTSPOT_DISABLE_SCHEDULER=1

# 2. dry-run 看转移（默认不写库，scripts/AGENTS.md 硬规则 3）
.venv/bin/python3 scripts/retag_intel_domain.py

# 3. 确认无误后落库
.venv/bin/python3 scripts/retag_intel_domain.py --apply

# 4. 复算现库「threat_intel 无关键词」占比（P0-3 出口 <10%）
.venv/bin/python3 scripts/retag_intel_domain.py --measure
# 现库实测（2026-12-07）: CURRENT: threat_intel=156 no_ti_keyword=7 ratio=4.5%
# 注：dry-run 的 AFTER(simulated) 行是**模拟投影**（同批 3.2%），不等于现库实测值。
```

回归基准：`backend/tests/test_intel_domain_golden.py`（金标 200 条，`assert acc >= 0.85`；
整体 88.5%，但分域 `threat_intel` 仅 4/10=40%、非 `other` 合并 55/68=80.9%，headline 由 `other` 主导）。
若扩域或改词表，须同批扩充金标集并重测下限。

## Agent 引擎（Pi，v0.8.10）运维

引擎默认**关闭**（gate `agent_engine`，裁决 D5=a），且工具**fail-closed**——
`AGENT_ENGINE_TOOLS` 未配置 / `"none"` / 全空白时引擎**不暴露任何工具**，
仅显式配置（如 `AGENT_ENGINE_TOOLS=bash,read`）才放开。启用与排查：

```bash
# 1. 引擎产物必须存在 (缺失先构建)
ls agent-engine/dist/main.js || (cd agent-engine && pnpm build)

# 2. 开 gate (默认关; env 覆盖优先级高于 feature_gates.toml)
HOTSPOT_FEATURE_GATES='{"extensions": {"agent_engine": true}}' python run.py

# 3. 健康/状态: supervisor 受管子进程 (max_restarts=3, poll 触发有限重启)
curl -s http://127.0.0.1:8000/api/agent-engine/status   # 进程快照 (last_error/log_tail)
curl -s http://127.0.0.1:8000/api/agent-engine/health

# 4. 红线演练复跑 (隔离临时库, 无外网; exit 0=四项全 PASS)
.venv/bin/python3 scripts/drill_v0810_t3.py --json

# 5. 出站链路: 引擎模型请求全部经本机出站网关 (TLP 拦截 + 脱敏),
#    agentDir models.json baseUrl = AGENT_ENGINE_GATEWAY_URL; 网关 403 =
#    TLP:RED 命中 (设计行为, 见 docs/audit/V0810_PILOT_DRILL_2026-11-30.md)
```

- 引擎 kill 后由 `supervisor.status()` 内部 poll 触发有限自动重启（无人轮询不自愈，属已知语义）。
- 引擎日志/取证：`supervisor.status()` 返回 `last_error` + `log_tail`。

## 观测窗（v0.8.9 遗留判定，2026-12-14 满窗）

```bash
# 满窗判定四件套 (只读): M-9 七段 p95 + status 分布 + G1 计数 + span gap
.venv/bin/python3 scripts/report_v089_window.py

# M-10 埋点开销 A/B 对照 (隔离临时库; 2026-11-30 预跑 PASS 1.53%/1.03%)
.venv/bin/python3 scripts/drill_v089_m10.py
```

Watchdog 日报含「观测心跳」节（trunk span 24h 增量，0 增量显式 ⚠️ 中断告警）。

## 测试

```bash
# 后端全部测试
.venv/bin/python3 -m pytest backend/tests/ -v

# 按类型筛选
.venv/bin/python3 -m pytest backend/tests/ -k "merge" -v
.venv/bin/python3 -m pytest backend/tests/ -m unit -v

# 前端测试
cd frontend && npx vitest run

# 前端类型检查
cd frontend && npx tsc --noEmit
```

## CI

`.github/workflows/ci.yml` — Python compile + pytest + tsc + vitest + vite build。

## 审计结论 → 守卫化回路（A7, 2026-12-25）

每一次审计 / 独立复核产出 finding 后，**P0 / P1 每条**必须在 7 天内落一条
「会失败的守卫测试或门禁 step」，否则在审计报告里登记为「接受风险」（owner 签字）。

- 守卫 = **能失败**的测试 / 门禁 step：把修复回退就必须红（负例实测，非空断言）。
- P2 / P3 不强制立即守卫化（成本过高，可批量）；可留待办。
- 落点：`backend/tests/test_*.py` / 前端 `*.test.tsx` / `.github/workflows/ci.yml` step。
- 登记：审计报告 finding 表加 `守卫` 列（文件:行）或 `接受风险: <owner 日期>`；
  两者皆无 → 该轮审计不算收口。结论只用三态：`成立` / `不成立（附复现命令）` / `无法判定`。

### 闭环样例：F-01（审计 2026-12-22）

| 步 | 内容 |
|---|---|
| finding | `docs/audit/HOTSPOT_FULL_REPO_DEEP_AUDIT_2026-12-22.md` F-01 — `POST /api/v1/actions/generate` 合法请求体必 500（`GenerateActionRequest` 缺 `submitted_by` 字段，处理函数却读 `req.submitted_by`） |
| 修复 | DEV-0588：`GenerateActionRequest.submitted_by` 默认 `"user"`（向后兼容） |
| 守卫 | `backend/tests/test_action_ops_generate_api.py` — 3 用例：带 submitted_by 透传 / 省略时缺省默认 / 非法 body 422 非 500 |
| 会失败 | 回退（删 `submitted_by` 字段）→ `test_generate_forwards_submitted_by` 与 `test_generate_defaults_submitted_by_when_omitted` 失败（AttributeError → 500） |
| 复现 | `.venv/bin/python -m pytest backend/tests/test_action_ops_generate_api.py -q` → 3 passed |

复核员 / 审计员收尾动作：为每条 P0/P1 写 `守卫:`（文件路径）或 `接受风险: <owner 日期>`；
无其一 → 该轮审计不算收口。
