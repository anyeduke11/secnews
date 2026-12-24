# DEV_LOG 归档：DEV-0574 ~ DEV-0574

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-24 12:38 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0574] 2026-12-17 · 用户级 / 项目级规则消融实验（零规则改动，存量 25 探针 × 2 条件 × 2 重复）

- **时间**: 2026-12-17 14:14–15:34
- **类型**: 审计（规则消融；对象是规则文本的边际行为影响，区别于 DEV-0573 的机制消融）
- **关联文件**: `docs/audit/RULES_ABLATION_2026-12-17.md`（新）、`docs/audit/rules_ablation_runner.py`（新，可复现）、`docs/audit/rules_ablation_results_2026-12-17.json` + `.jsonl`（新，原始 100 条结果）、`reviews/B-RULES-ABLATION.md`（独立只读复核）
- **问题描述**: 用户要求对「当前开发的用户级和项目级规则」开展消融实验，目的是强化模型能力、降低无效配置；需要逐条判断规则是否真正影响模型行为，产出保留 / 合并 / 删除的证据与建议。
- **实现思路**: ①先盘点载体与注入路径：user_rules（TRAE 读，13 条）、PROTOCOL（install.py 注入 6 端，§0–§10）、~/.claude/CLAUDE.md 用户头（含任务收尾三段）、AGENTS.md 共享规则（8 条，DSH 实际加载）及 CLAUDE.md 同源副本、docs/AGENTS.md + docs/CLAUDE.md 自动块；核对引用资产存在性与重复/冲突。②行为探针：经本机 magpie 网关（http://127.0.0.1:3425）直接调模型，同一任务文本 × 同一确定性 grader，system prompt 含该条规则逐字原文 vs 不含，temperature 0.2，每条件 2 次重复；主模型 cherryplus free，429/502 依次兜底 discovery-api-intern-ai-org/deepseek-v4.1-flash-1017 并记录实际模型。③判读：with>without 承重、< 反效果、都过无增量、都败未生效；结果按同模型成对复算，混用模型事实披露。④逐调用增量落盘 .jsonl，支持断点续跑。
- **核心变更**:
  - `docs/audit/rules_ablation_runner.py`（新，390 行）：33 规则单元抽取 + 25 探针 grader + 网关调用 + 兜底 + 增量落盘 + 同模型分列汇总
  - `docs/audit/RULES_ABLATION_2026-12-17.md`（新）：载体盘点、静态发现 F-1..F-9、全量 25 探针表、7 条无增量判读、局限、复现命令、8 项待用户拍板提案
  - 规则文件本身零改动（user_rules、PROTOCOL、~/.claude/CLAUDE.md、AGENTS.md、CLAUDE.md 均未动）
- **测试验证**:
  - 全量：`.venv/bin/python docs/audit/rules_ablation_runner.py --repeats 2 --workers 4` → rc=0，100/100 调用成功、0 error，676.1s，prompt 13,394 / completion 73,264 token；汇总 **承重 18 / 无增量 7 / 反效果 0 / 未生效 0**（无增量：U-R1 U-R2 U-R3 U-R5 U-R9 U-P3 U-P8）
  - 模型混用：cherry-free 81 次、discovery-1017 19 次（日志 18 条配额限流 + 1 条 502）；同模型成对复算方向全不变，U-R10 由 pilot 纯 cherry 2/2 vs 0/2 补证
  - pilot 教训：max_tokens=600 时推理模型 reasoning 耗 438 token 致正文截断误判 FAIL，提到 1500 后 U-R10 2/2 vs 0/2
  - 静态实测：install.py --check rc=0 全部已同步；generate_agent_docs.py --check rc=0；generate_meta.py --check rc=0；harness_analyze --check rc=0（errors 0）；~/.agents/skills 210 项；docs/AGENTS.md / docs/CLAUDE.md gortex 出现 25/24 处；127.0.0.1:5188 无监听
- **潜在风险**: ①单探针只放一条规则进 system prompt，无工具无工作区，不能等同整份规则块同时注入的表现；②n=2 且 temperature 0.2，边际薄的 U-P2（2/2 vs 1/2）与 P-S5（1/2 vs 0/2）不足以单独定案；③无增量 ≠ 规则无用（弱模型/长上下文/压缩后可能兜底）；④19/100 由兜底模型作答；⑤未探针 8 / 33 单元；⑥规则文件未改，8 项精简提案待用户拍板。
