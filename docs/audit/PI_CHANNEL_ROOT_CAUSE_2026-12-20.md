# pi 通道崩塌根因结论（2026-12-20 复核）

> **关联**：v0.11.0 PRD FR-2「诊断 pi 崩塌根因（凭据/配额/上游）」；`docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md`（D18 三云主链）、`DEV_LOG.md` DEV-0578（P0-4 `--model` 接线）/ DEV-0582（D18）、`config/llm.yaml` `providers.pi`、`backend/services/ai_hub/pi_transport.py`、`backend/services/ai_hub/gateway.py:1041`。
> **性质**：只读诊断留痕，不改代码；结论均附可复算命令。复核日 2026-12-20。

## 1. 结论（三句）

1. **直接触发**：pi 的默认上游模型（`~/.pi/agent/settings.json` → `defaultProvider: magpie` / `defaultModel: agnes/agnes-3.0-flash`）指向的旧 Agnes 端点 `https://apihub.agnes-ai.com/v1` 自 12-07 起不可用（pi 会话原文报 `lookup apihub.agnes-ai.com: no such host`；12-20 复测 DNS 已可解析到 `128.242.245.125` 但 HTTPS 6s 无响应 `http=000`）。
2. **放大因素**：`config/llm.yaml` 的 `providers.pi.models.*` 12-18 前**全为空串**，`gateway` 调 `run_pi_print(prompt, model="")` 时 `if model:` 不成立 → **从不传 `--model`** → 所有 pi 调用固定撞同一个死上游；pi 内部重试直至子进程被 `timeout_seconds: 90` 杀掉 → `pi timeout after 90s`（`run_pi_print` 抛 `RuntimeError`）。
3. **不是**：凭据缺失（`~/.pi/agent/auth.json` 为空对象是 pi 设计——认证由 magpie 本地网关自管）、不是配额、不是本仓库代码回归（`pi_transport.py` 的 90s 超时与 NDJSON 解析逻辑前后未变）。

## 2. 证据链（时间线）

| 时间 | 事实 | 证据 |
|---|---|---|
| 11-25 10:54 | `~/.pi/agent/settings.json` 固定 `defaultProvider: magpie` / `defaultModel: agnes/agnes-3.0-flash` | `ls -l ~/.pi/agent/settings.json` |
| 12-07 | pi 会话首次出现 `dial tcp: lookup apihub.agnes-ai.com: no such host (502)` 与 `Request timed out.: This operation was aborted (20)`；当日 `ok=311 / timeout90=183` | `~/.pi/agent/sessions/--Users-duke-Documents-hotspot--/2026-12-07T01-00-57-133Z_*.jsonl`；`llm_usage_log` 按天聚合 |
| 12-08 00:00Z 起 | 全面崩塌：`ok=0`；此后仅 12-10 有 `17` 条 OK（偶发可达），其余日均 `ok=0`，错误几乎全是 `timeout after 90s` | 见下 §3 按天表 |
| 12-18 23:55 | commit `729b8869`（P0-4）：接通 `--model` 下传 + `pi.models.score = qwen-token-plan/qwen3.8-flash` → **次日 pi 超时归零** | `git log -- config/llm.yaml` |
| 12-19 08:39 / 09:03 | `magpie.app` 更新并重启（PID 18066，`magpie gui`），agnes 上游切到可用端点 | `ps -o lstart -p 18066` |
| 12-19 | DEV-0582（D18）：三云（Agnes `api.agnes-ai.cn` / SenseNova / 七牛）主链，pi 降为兜底 | `config/llm.yaml` / `reviews/llm-channels-2026-12-19/` |
| 12-20 | 复测：pi 默认模型 `5.5s` 返回 `OK`；`--model qwen-token-plan/qwen3.8-flash` `3.0s` 返回 `OK`；magpie 直连 `agnes/agnes-3.0-flash` HTTP `200` / `1.1s` | 见 §4 复算命令 |

## 3. 按天分布（活库只读，`provider='pi'`，12-06 起）

| 日期 | OK | timeout90 | exit143 | 备注 |
|---|---:|---:|---:|---|
| 2026-12-07 | 311 | 183 | — | 首次成片失败 |
| 2026-12-08 | 0 | 86 | 1 | 崩塌起点 |
| 2026-12-09 | 0 | 175 | — | |
| 2026-12-10 | 17 | 163 | 2 | 偶发可达 |
| 2026-12-12 | 0 | 106 | 1 | |
| 2026-12-13 | 0 | 248 | 1 | |
| 2026-12-14 | 0 | 252 | — | |
| 2026-12-15 | 0 | 157 | — | |
| 2026-12-16 | 0 | 226 | — | |
| 2026-12-17 | 0 | 192 | — | |
| 2026-12-18 | 0 | 1 | — | 末次 `pi timeout after 90s`；另有 1 条 `timeout 100s`（`pi_bypass`） |

累计（全量，只读复算）：`pi` 总调用 `9226` / `ok 7222`；`timeout after 90s` 共 `1808` 次；`pi exit rc=143` 共 `7` 次；`ok=1` 最后一天为 `2026-12-10`；`2026-12-08` 起 `ok=17 / 1630`（1.0%）。

## 4. 复算命令

```bash
# 1) 按天 × 错误类型（只读 URI）
.venv/bin/python3 - <<'PY'
import sqlite3, pathlib
p = pathlib.Path("backend/hotspot.db").resolve()
con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
for r in con.execute("""
SELECT substr(occurred_at,1,10) d,
       CASE WHEN ok=1 THEN 'OK'
            WHEN error LIKE '%timeout after 90s%' THEN 'timeout90'
            WHEN error LIKE 'pi exit rc=143%' THEN 'exit143'
            ELSE substr(coalesce(error,'(null)'),1,40) END e,
       COUNT(*)
FROM llm_usage_log WHERE provider='pi' AND occurred_at >= '2026-12-06'
GROUP BY d, e ORDER BY d, COUNT(*) DESC"""):
    print(r)
con.close()
PY

# 2) pi 会话原文里的真实报错
grep -h "apihub.agnes-ai.com" ~/.pi/agent/sessions/--Users-duke-Documents-hotspot--/2026-12-07T01-00-57-133Z_*.jsonl | head -3

# 3) pi 配置与默认模型
cat ~/.pi/agent/settings.json
grep -n -A10 '^  pi:' config/llm.yaml

# 4) 通道复测（当前可用）
printf 'Reply with exactly one word: OK' | pi -p --mode json > /tmp/pi_out.jsonl
printf 'Reply with exactly one word: OK' | pi -p --mode json --model qwen-token-plan/qwen3.8-flash > /tmp/pi_out2.jsonl
curl -s -m 8 -o /dev/null -w "old=%{http_code}\n" https://apihub.agnes-ai.com/v1/models
curl -s -m 10 -o /dev/null -w "magpie=%{http_code}\n" http://127.0.0.1:3425/v1/models
```

## 5. 修复与现状

| 动作 | 提交/时间 | 状态 |
|---|---|---|
| `--model` 接线（`gateway` → `run_pi_print(prompt, model, timeout)`；`config/llm.yaml` pi 档位填 `qwen-token-plan/qwen3.8-flash`） | `729b8869`（12-18，P0-4 / DEV-0578） | ✅ 已落地；12-18 后 pi 超时归零 |
| 三云主链 D18，pi 降兜底（`fallback_order` 第 4 位） | `7120abbc`（12-19，DEV-0582） | ✅ 已落地；代码面复核成立 |
| magpie 网关更新重启（默认模型通道恢复） | 12-19 09:03（PID 18066） | ✅ 实测 200 |
| 旧域 `apihub.agnes-ai.com` 退役 | — | 仍不可用（`http=000`），代码侧无需再依赖 |

**当前状态**：pi 通道可用（默认模型与显式模型均实测成功），且已不在主位。FR-2 的「诊断 pi 崩塌根因」一项由本文件闭合；FR-2 其余子项（7 日成功率 ≥80% / 降级注册 / provider 标注）见 FR-2 正文与 `reviews/v0.11.0-spec-acceptance.md`。

## 6. 遗留观察项

1. magpie 的 `agnes/agnes-3.0-flash` 端点何时切换为可用上游，属外部（magpie.app）维护事实——仓内不可复算；本文件按 12-19 09:03 进程重启时间记。
2. pi 会话中的 `Request timed out.: This operation was aborted (20)`（12-07）未单独定位驱动方（pi 内部重试/客户端 abort），仅记为同源现象。
3. `pi exit rc=143`（7 次）为 SIGTERM（超时杀进程），与 `timeout after 90s` 同因。
