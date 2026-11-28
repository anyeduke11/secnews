# B-P0b-B5 独立复核 — 出站边界 GW-2/3/4 + B2.1 收拢 pi

**复核视角（单一）**：只凭仓库原文与自跑命令，复算「脱敏令牌化 / TLP 硬路由 / 审计脱敏 / B2.1 配置」四组主张是否如代码所述落地，且失败路径均 fail-closed；不采信任何设计文档、DEV_LOG 或 PRD 的结论性陈述。

**基线**：`cbe561e`（B4 提交）；本批改动未提交。`git status --short` 显示 3 个 `??`（`backend/agent_engine/outbound.py`、`backend/config/redaction_rules.toml`、`docs/devlog/archive-DEV-0396_DEV-0395.md`）+ 11 个 `M`（`AGENTS.md`/`DEV_LOG.md`/`DEV_LOG_INDEX.md`/`PROGRESS.md`/`backend/api/agent_engine_gateway_api.py`/`backend/tests/test_agent_engine.py`/`config/llm.yaml`/权威 PRD/`docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md`/实施计划/`V0.8.10_PRD.md`）。

**复核轮次**：本文件合并两轮独立复核结论（首轮 → 修复 → 二次复核），两轮均由无上下文只读 reviewer 出具。

---

## 逐项判定

| # | 待验证主张 | 首轮 | 二次 | 证据 |
|---|---|---|---|---|
| 1 | 脱敏规则加载 fail-closed：缺文件回退内置 4 条；`tomllib` 解析失败 / rules 为空 / 缺字段 / 正则编译失败 → `ValueError`（→ 422），不裸转发 | 成立 | 成立 | `backend/agent_engine/outbound.py:101-122` `load_rules` 分支；`:88-91` `_rules_path` 读 env 覆盖；`:93-99` `_compile` 异常包装；`redaction_rules.toml` 4 条（email → private_ip → internal_host(i) → bearer_token `rehydrate=false`），宽规则在窄规则之前。测试 `TestOutboundRedaction` 覆盖缺文件回退 / 坏正则 ValueError / 自定义文件覆盖。 |
| 2 | 令牌化语义：`messages[].content`（str 与 list-of-parts 的 `text`）替换为 `__PII_<name>_<n>__`；`rehydrate=true` 进 mapping 可还原，`bearer_token` 标 `rehydrate=false` 不进 mapping、永还原 | 成立 | 成立 | `outbound.py:124-170` `_tokenize_text` / `_tokenize_content`（`:137` `if rule.rehydrate` 才写 mapping）；`:216-221` `rehydrate` 按长度降序 replace；端点 `:85` 在 `llm_service.chat` 之前调 `prepare`。测试：email/IP 进 mapping、Bearer 不回显、list parts、roundtrip。 |
| 3 | TLP 硬路由：五档大小写不敏感 strip；`RED` → 403 **且不调 ai_hub**；None/空 → AMBER；未知 → 422 | 成立 | 成立 | `outbound.py:181-189` `normalize_tlp`；API `:85-89` `prepare` 抛 `OutboundBlocked` → 403 / `ValueError` → 422，均在 `:97` `await llm_service.chat` 之前；测试 `RED → 403 且 chat 零调用`、`green → 200`、`PURPLE → 422`。 |
| 4 | 审计脱敏：`data/agent-engine/gateway-audit.jsonl` 追加写（0600），字段固定且**不落原文**；`prompt_sha256` = 规范化 JSON（sorted keys + ensure_ascii=False）sha256；写失败仅 warning 不阻断 | 成立 | 成立 | `outbound.py:223-226` `_audit_path`（env `AGENT_ENGINE_AUDIT_LOG`）；`:249-259` `append_audit`（`os.open(O_APPEND|O_CREAT|O_WRONLY, 0o600)`）；`:172-179` `prompt_fingerprint`；`:261-305` `record_call` 字段集 `prompt_sha256/redaction_kinds/redactions/tlp/route/task/model_requested/stream/max_tokens/tokens/ok/error/duration_ms`。测试断言审计行内容 + 0600 + 无原文子串 + 失败仍写 `ok=False`。 |
| 5 | 端点契约未回归：140 行（≤150）；`response_model=None`；B4 的 SSE 帧序 / 失败在开流前 / `max_completion_tokens` 透传保持 | 成立 | 成立 | `wc -l` = 140；`_failure` 迁入 `outbound.classify_failure`（`:228-247`）；B4 既有 11 例测试未改动仍通过。 |
| 6 | B2.1：`config/llm.yaml task_overrides.t1_score` → `provider: pi` + `model: ""`（空串不下传 `--model`）；`t3_summary`/`t3_chunk_summary` 未动；冒烟 4 任务 PASS，未见 pi 失败 | 成立 | 成立 | `config/llm.yaml:132-136`；`/tmp/b21_smoke.py` `RESULT: PASS`（score 2.4s / summary 4.2s / ner 2.2s / semantic_filter 2.5s）；`llm_usage_log` 倒序 `semantic_filter=pi`、`ner=pi`、`summary=pi`（另见一次 `summary=sensenova ok=0 429` → 自动兜底 pi）。结论「未触发『回退 sensenova』条件」成立；429 兜底事实已登记为风险。 |
| 7 | 文档联动自洽：权威 PRD / V0.8.10_PRD / 实施计划 / audit / PROGRESS / DEV_LOG / AGENTS 计数互相一致，任务命名统一 | **不成立** | 成立 | 首轮三问题：① `reviews/B-P0b-B5.md` 缺失（F5 阻断，即本文件）；② 任务命名漂移 `verdict` vs `semantic_filter`（PRD L49 / V0.8.10_PRD L249 / llm.yaml / 实施计划 L54 / PROGRESS L32）；③ PRD summary 兜底表述与 DB 记录不符（写成「未触发回退」而 DB 有 429→pi 兜底）。修复后二次复核全项成立。 |
| 8 | 静态质量：`ruff check backend/` 干净；`generate_meta.py --check` 数字不变（87/10/138/66/48/19）；定向测试 58 passed 且不污染 `data/agent-engine/` | 成立 | 成立 | `pytest backend/tests/test_agent_engine.py -q` → `58 passed`；`generate_meta --check` OK；`git ls-files data/agent-engine` 为空且 `.gitignore` 命中；测试 fixture 定向 `tmp_path` 审计文件。 |

---

## 不成立项复现（首轮项 7，已闭合）

- 复现：`ls reviews/B-P0b-B5.md` → `No such file or directory`；`grep -rn "verdict" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md docs/v0.8.10/PROGRESS* config/llm.yaml` → 多处裸 `verdict` 与代码任务名 `semantic_filter` 不一致；`sqlite3 backend/hotspot.db "select task,provider,ok from llm_usage_log order by id desc limit 6"` → 存在 `summary|sensenova|0`（429）行，与 PRD 表述冲突。
- 处置：本文件落盘（问题①）；五处统一改为 `semantic_filter`（verdict 位）（问题②）；PRD summary 表述改为「未触发『回退 sensenova』条件；429 由 pi 兜底」（问题③）。
- 二次复核：项 7 = 成立，无残余。

## 无法判定项缺口

无（0 项）。本批机制层全部可在只读环境内复算；TLP 真实标签注入属 P1/P2 情报层，已在 DEV_LOG 显式登记「P0 机制 / P1 数据」，不计入本批缺口。

---

总计: 成立 8 / 不成立 0 / 无法判定 0（首轮: 成立 7 / 不成立 1 / 无法判定 0）