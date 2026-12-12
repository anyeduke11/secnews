# v0.11.0 B1 独立复核 R1 — 视角：正确性与防作弊（无上下文只读 reviewer）

- 复核对象：commit `cc9cc959` + `bca1287d` 的 diff
- 复核时间：2026-12-12（agent 会话 aec5682aa05190022 报告转录，未改动其结论）
- 全程只读；临时探针/DB 均在 /tmp 隔离目录，未触碰仓库与活库

## ① 可复现问题清单

**P1（中·语义偏差）trial 判定与 AI 相关性判定的组合行为与设计文档不符，且无任何测试覆盖**
- 落点：`backend/services/advice_service.py:420-440`；设计依据 `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md:137-140`
- 设计文档定义：trial=「相关性 0.3~0.5 → 生成但带低相关标注」；blocked=「与所有画像明确无关→不生成」。代码里 trial 仅在 `not relevant` 分支挂载，导致双向偏差（reviewer monkeypatch `match_score` 控制分值实测）：
  - AI 判相关 + score 0.4 → 生成但 `low_relevance=0`（按文档此带应带标注）
  - AI 判不相关 + score 0.4 → 照常生成（按文档「明确无关」应阻断）
- `test_advice_trial_tier.py` 全部用例不传 `relevance_caller`，trial×AI 交互零覆盖；DEV-0541 自述与代码矛盾。生产路径 `advice_tick.py:167-178` 与 `workbench_pilot_service.py:327-331` 在 LLM 可用时总是注入 relevance_caller，即生产实际语义就是这条未测路径。

**P2（中·行为放大）pilot 链把 trial 草稿直接确认并升格，绕过「供人工研判」定位**
- 落点：`backend/services/workbench_pilot_service.py:345-347`（`for d in drafts: advice_service.confirm(did)`；grep low_relevance 该文件 0 命中）

**P3（小·留痕失真）阻断记录成因文案仍写 <0.5，实际门槛已是 0.3**
- 落点：`backend/services/advice_service.py:439`；实测 reason_summary：`1 个画像经字面 match_score (<0.5) 均判与本情报无关`

**P4（小·静默 spec 漂移）设计文档要求的 suppressions `decision='trial_low_relevance'` 值域未实现且未登记**
- grep 全仓仅命中设计文档一行；迁移 145 CHECK 也只允许三值；按仓规「实现与 spec 冲突须同 commit 修正」应留痕

**P5（小·注释与实现矛盾）三处注释仍称「contextvar」，实现是 threading.local**
- `159_advice_provider.sql:4`、`advice_service.py:455-456`、`deep_read_service.py:387-389`

**P6（小·入口缺失）`register_degraded_mode` 无任何产品入口**
- grep backend/api scripts 0 命中（仅 service 定义 + 测试），「显式注册」半边目前是死代码

**P7（小·判定语义不一致）「不可判得」被当作「不可用」，且两条异常路径行为相反**
- 单 provider route_gate 抛异常 → routing=None → 计为不可用 → 全如此则横幅断言「当前无可用模型通道」（与「不得臆测」冲突）；快照整体异常路径返回 ok:False 不含 degraded_mode → 横幅 fail-quiet。同为「不可判得」，一个谎报全断、一个静默

**P8（小·测试名不副实）`test_record_llm_call_failure_does_not_overwrite` 并未测「不覆盖」**
- 先 clear 再记录失败断言 None——只证「失败不写」，不证「失败不覆盖既有成功快照」；前端 provider 文本渲染无断言

## ② 独立复算数字 vs 文档记录

| 断言 | 实测 | 一致 |
|---|---|---|
| 全量后端 5,105/5skip | 5105 passed, 5 skipped (642s) | ✅ |
| 5,089+4=5,093（FR-3） | 成立 | ✅ |
| 域五件套 69 | 69 passed | ✅ |
| degraded 5 / provider 6 / deep_read 23 | 5/6/23 | ✅ |
| 前端 123 files/885 · tsc 0 | 吻合 | ✅ |
| meta services 153 / migrations 156 | 吻合 | ✅ |
| 活库 org_profiles=3 + 158 应用 + ULID 合法 | 吻合（159 未落=尚未重启，代码顺序自洽） | ✅ |
| 守卫「22 passed」 | 四守卫实测 17；22=17+degraded 5，算术吻合但标签不严谨 | ⚠️ |
| 三态阈值 0.5/0.3 边界 | 0.5→allowed；0.4999→trial 标 1；0.3→trial 标 1；0.2999→blocked 且 ai_calls=0 | ✅ |
| 列对齐 _COLUMNS/INSERT | 13/13 对齐 | ✅ |

防作弊扫描：新增测试无 skip/xfail/放宽断言；auto_tick 是加严；test_low_match_skips_ai 保留原意图未迁就实现。

## ③ 结论（成立 / 不成立 / 无法判定）

1. FR-3 数值边界行为：**成立**
2. 「trial 逻辑在 relevance_caller 存在时正确」/「实现与 §3.2 设计一致」：**不成立**（P1/P2，生产主路径正是 relevance_caller 存在路径，零测试覆盖，pilot 放大后果）
3. FR-2 provider 线程局部快照方案：**成立**（保留 P8 测试缺口）
4. 降级状态组合自洽、与横幅渲染一致：**基本成立**，unknown 态处理使「不臆测」承诺**部分不成立**（P7）
5. 预置画像种子方案：**成立**；`ensure_preset_pack` 走 repo 裸 insert 不经 pydantic 校验（观察项）
6. 验收数字与测试记录真实性（防作弊）：**成立**（未发现伪造通过）
