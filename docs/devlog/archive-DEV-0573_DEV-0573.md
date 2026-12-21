# DEV_LOG 归档：DEV-0573 ~ DEV-0573

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-21 08:15 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0573] 2026-12-17 · v0.11.0 PRD 开发进展复核 + 12 项机制消融实验（零生产代码改动）

- **时间**: 2026-12-17
- **类型**: 审计（PRD 进展盘点 + 反事实消融实验）
- **关联文件**: `docs/audit/V0110_ABLATION_2026-12-17.md`（新）、`docs/audit/ablation_v0110_runner.py`（新，可复现实验脚本）、`reviews/B-V0110-ABLATION.md`（独立复核）
- **问题描述**: 需要确认 v0.11.0 已开发功能是否真正必要，并复核最新 PRD 进展。12-16 三个提交均为依赖/审计，无新增 FR 代码；需判断哪些机制是承重件、哪些可简化。
- **实现思路**: 按 deep-audit F1–F5 框架：①只读复核活库（`sqlite3 -readonly`）与 18 条 FR 状态；②在 `tempfile.mkdtemp()` 隔离库中对 12 项机制做「机制在 vs 机制被移除（monkeypatch）」反事实对照；③用定向守卫测试作为「机制在」锚点；④派无上下文只读 reviewer 独立复算。
- **核心变更**:
  - `docs/audit/V0110_ABLATION_2026-12-17.md`: 新增 F1–F5 审计报告 + 12 项消融矩阵（E1–E12）+ 行动清单 + 需求空白
  - `docs/audit/ablation_v0110_runner.py`: 新增隔离实验脚本（9 个实验；E10–E12 为命令行单测，复现命令见报告）
  - 零业务代码改动
- **测试验证**:
  - 消融脚本: `PYTHONPATH=. .venv/bin/python docs/audit/ablation_v0110_runner.py` → 9 项实验全部产出 with/without 对照，12 项机制均判定必需/必需但未激活
  - 定向守卫: `pytest test_fr16_license.py test_fr11_bypass_guard.py test_fr8_read_surface.py test_fr9_writeback.py test_fr13_learning_loop.py test_fr14_silent_pass.py test_fr14_readonly_guard.py test_advice_trial_tier.py test_llm_degraded_mode.py test_fr18_mcp_tools.py test_fr12_advice_qa.py test_fr7_adoption_boost.py -q -p no:randomly` → **103 passed in 25.04s**
  - 活库实测: `llm_usage_log` 12-12 起 pi 0/921、agnes 0/669；`attention_events`=0；`v1_runs`=9 全演练；`advice_drafts`=12（最新 12-03）；`intel_items` 最新 confirmed 12-10；`advice_auto_tick` 12-16 最新轮 `ok` 但 `candidates=0`
  - FR-14 口径: 广义 `except-pass` 65 处，65/65 带原因 noqa；`ruff check --select S110 backend/` rc=0
- **潜在风险**: ①未重跑全量 5,243 用例（沿用 DEV-0572 的 5,238 passed）；②消融为进程内 monkeypatch 反事实，非真实部署 A/B；③E10/E11/E12 为机制级验证（阈值/告警/扫描口径），未走完整 job 链路；④12-12 起 LLM 全断的上游根因未排查。
