# LLM 全通道健康快照 — 2026-12-18（P0-5 存档）

> 关联：`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md` Task P0-5；探针脚本 `scripts/probe_llm_channels.py`；降级登记脚本 `scripts/register_llm_degraded.py`（owner 签字项）
> 复现命令：`.venv/bin/python scripts/probe_llm_channels.py --all`（隔离临时 DB，不写活库；只输出状态码/耗时，不含提示词与密钥）

## 1. 全通道探针（2026-12-18 23:44 本机实跑，两次快照一致）

```
# 判定: rc==0 且 stopReason!=error 且 chars>0 才算 OK (prompt='Reply with exactly one word: OK')
[FAIL] (pi 默认)                         rc=-   stop=timeout  chars=0     60.01s
[OK  ] qwen-token-plan/qwen3.8-flash     rc=0   stop=stop     chars=2      1.77s  OK
[OK  ] qwen-token-plan/qwen3.8-flash     rc=0   stop=stop     chars=2      2.35s  OK
# 汇总: 2/3 可用
```

前一次快照（23:39–23:41）：`(pi 默认)` 60.03s timeout FAIL；`qwen-token-plan/qwen3.8-flash` OK 1.27s / 1.24s；汇总 2/3 可用。

- `pi 默认` 通道：不传 `--model` 时仍走用户 pi 默认模型，60s 超时（FAIL）。
- `qwen-token-plan/qwen3.8-flash`：经 P0-4 接线 `--model` 后可用（P0-4 选型依据：stopReason=stop、正文非空、耗时最短）。
- `--bypass` 通道：前测 OK 1.24s（记录见 2026-12-18 会话快照）。

## 2. 降级状态确认（只读，未代签）

```
$ .venv/bin/python scripts/register_llm_degraded.py --status
{
  "active": true,
  "available": false,
  "indeterminate": false,
  "usable_providers": [],
  "registered": null,
  "checked_at": "2026-12-18T15:43:39+00:00"
}
```

- 7 日成功率口径：无可用提供方（`usable_providers=[]`），但 `registered=null` —— **是否正式注册降级模式需 owner 亲自执行** `--reason/--basis` 签字（AI 不得代签）。
- 归属：本文件为 P0-5 Step 2 存档；Step 3 的「已注册 / 明确不注册」结论仍待 owner 签字，故计划中该步保持未勾选。