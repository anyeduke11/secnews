# v0.11.0 B1 独立复核 — 汇总与处置（2026-12-12）

- 复核对象：commit `cc9cc959`（FR-3 门禁三态化）+ `bca1287d`（FR-2 降级一等状态 + provider 标注）
- 复核方式：两名无上下文只读 reviewer，视角互不沟通（R1 正确性与防作弊 / R2 向后兼容与用户数据盘）；修订后追加 **R2 轮**独立复验（同一 reviewer 续接，仅验修订兑现）
- 原始报告：`round1-correctness.md` / `round2-compat-data.md` / `round2-recheck.md`（未改动的 reviewer 结论存档）
- 处置提交：本批修复（见下表），对应 DEV-0543；R2 轮遗留 N1/G1 修复对应 DEV-0544

## 结论汇总

| 结论点 | reviewer | 判定 |
|---|---|---|
| FR-3 数值边界（0.5/0.3、trial 不落阻断、阈值未动） | R1 | 成立 |
| trial × relevance_caller 组合语义与实现一致 | R1 | **不成立 → 已修**（P1） |
| pilot 链对 trial 草稿处理 | R1 | **不成立 → 已修**（P2） |
| FR-2 provider 线程局部快照（asyncio.run 边界、不伪造、deep_read 兜底） | R1 | 成立 |
| 降级状态组合自洽 / unknown 处理 | R1 | 基本成立，unknown 部分不成立 → **已修**（P7） |
| 预置画像种子（幂等/fail-soft/ULID 合法/不进迁移） | R1+R2 | 成立 |
| 迁移 158/159 仅 ALTER 无 INSERT、活库应用、列读写对齐 | R2 | 成立（R2 时活库 159 未落 → 处置后已应用） |
| health/AdviceDraft 向后兼容、api dict 直传 | R2 | 成立 |
| suppression 阻断语义无错落/漏落 | R2 | 成立 |
| 验收数字真实性（5,105/5、69、123/885、meta、活库）防作弊 | R1+R2 | 成立（独立复算全吻合；「守卫 22」口径=守卫 17+degraded 5，措辞已在本记录澄清） |
| 修订轮 P1/P2/P7 兑现 + 回归面（8/8 组合矩阵、pilot 端到端 4 场景、无假通过） | R2 轮 | **成立**（附待修连锁 N1/G1 → DEV-0544 已修） |

## 逐条处置

| # | 来源 | 问题 | 处置 |
|---|---|---|---|
| P1 | R1 | relevance_caller 明确判 False 时字面分仍触发 trial 生成；AI 判 True 时文档口径歧义；生产主路径零测试 | `advice_service.generate_for_intel` 引入 `judged` 标志：AI 明确否决 → blocked；AI 肯定 → allowed 无标；仅无判定/判定异常走字面三态。补 3 组合用例；设计文档 §3.2 同步修正 |
| P2 | R1 | pilot 无条件 confirm 全部草稿，trial 草稿绕过人工研判 | `workbench_pilot_service` 跳过 `low_relevance=1` 草稿的 confirm（留队列研判） |
| P3 | R1 | 阻断留痕文案写死 `<0.5`（实际门槛 0.3） | `fallback_note` 改 `<{TRIAL_THRESHOLD}` |
| P4 | R1 | 设计文档 `decision='trial_low_relevance'` 值域未实现=静默 spec 漂移 | 设计文档 §3.2 数据流改写为「载体=advice_drafts.low_relevance，不落 suppressions」并注明复核修订来源 |
| P5 | R1 | 三处注释仍称 contextvar（实现为 threading.local） | 159 迁移/advice_service/deep_read_service 注释全部修正 |
| P6 | R1 | register_degraded_mode 无产品入口 | 新增 `scripts/register_llm_degraded.py` CLI（--status/--reason+--basis/--revoke，owner 单机器自助，不占路由门禁） |
| P7 | R1 | 「不可判得」被当作「确证全断」，两条异常路径行为相反 | compute_live_state 三态分列 usable/unavailable/indeterminate；status 加 `indeterminate` 标志；横幅新增「无法确认」文案；后端+前端各 1 用例 |
| P8 | R1 | 失败快照测试名不副实；provider 渲染无断言 | `test_record_llm_call_failure_does_not_overwrite` 改为先成功后失败断言保留；前端补 provider 渲染断言 + indeterminate 文案用例 |
| R2-P1 | R2 | 活库落后 HEAD 一个迁移（159 未应用） | 已执行 `init_db()`：活库 provider 列存在、schema_version 含 159（复核时点属部署时序事实，非代码缺陷） |
| R2-P2 | R2 | 种子使 381 条历史阻断按既有覆盖过期规则整体失效 → 重启后 24h 窗口情报重新生成 | 设计内行为（FR-3 目标本身）；量化声明补入 DEV-0543 风险段 |
| R2-P3 | R2 | health 端点异常路径无 degraded_mode（与 per-provider 路径不对称） | 保留 fail-quiet（R2 亦认定不构成兼容破坏；端点级失败时设置页已有显式错误态） |
| R2-P4 | R2 | 预置画像删除后启动复活未声明 | 观察池（见下） |
| R2-P5 | R2 | 前端类型将新字段声明必有（旧后端类型失真，运行时无损） | 观察池（见下） |
| N1 | R2 轮 | pilot escalate 目标未随 confirm-skip 联动：`advice_ids[0]` 可能是未确认 trial 草稿 → action 报 draft 错并吞掉本可立项的 confirmed 草稿 | 已修（DEV-0544）：confirm 循环维护 `confirmed_ids`，escalate 取首条 confirmed；全 trial 时 `skipped=all_trial_pending_manual` 显式留人工；伴生修正 `res.case_id` 旧取草稿 `"id"` 的既有错误 |
| G1 | R2 轮 | P2 修正（trial 不代确认）零自动化测试，仅探针实证 | 已补（DEV-0544）：`test_workbench_pilot_trial.py` 3 用例（混合/全 trial/无草稿） |
| 口径 +1 差 | R2 轮 | DEV-0543 记录 164→实得 165、18→实得 19（方向为少记非虚报） | 本 SUMMARY 与 DEV-0544 以复算数为准修正口径 |
| fallback_note 混合成因覆盖（既有观察） | R2 轮 | 多画像异常时循环内单变量只记最后一条文案 | 观察池（非本轮引入，无生产证据） |

## 观察池候选（四条准入测试判定）

1. **预置画像「删除即复活」语义** —— 来源：既有表面（org_profiles CRUD × 启动种子）实测发现；证据：R2 代码路径复核（get(id) is None 判断 + API 硬删）；去重：非既有验收项；范围：用户数据预期管理，服务商业诚实。**判定：并入 FR-15（onboarding）验收**——onboarding 设计时明确「预置包可隐藏/可恢复出厂」语义，不单列。
2. **digest/其余 AI 产出的 provider 列** —— 来源：FR-2 验收「每个 AI 输出标注」× 产出物表面，属「已声明未覆盖」缺口；证据：digests 表无 provider 列实测；去重：FR-2 本批只承诺决策链两件套；范围：溯源完整性。**判定：并入 B5-FR-14（工程债）验收**，llm_usage_log 溯源在案不构成 P0 缺口。
3. **前端 AdviceDraft 类型对旧后端的严格性** —— 来源：R2 实测（运行时 undefined 安全）；证据充分但影响仅类型层。**判定：不成立为独立条目**（nit，已在前端注释口径内）。
4. **`ensure_preset_pack` 走 repo 裸 insert 不经 pydantic 校验** —— R1 观察项；合法性靠常量+测试兜底。**判定：进观察池**，若 B3 onboarding 引入用户自填画像路径时一并收口。
5. **fallback_note 混合成因覆盖** —— 来源：R2 轮既有观察（非本轮引入）；多画像异常时循环内单变量只记最后一条文案。证据：代码路径；无生产场景实测。**判定：进观察池**（修订前结构相同，不构成新缺口）。
6. **compute_live_state 直断用例（R2 轮 nit）** —— status 层断言已由探针补验；直断建议在 B2 触碰 degraded 面时顺带补。**判定：并入 B2 相关验收顺带项**。

## 遗留待 owner

- FR-2「≥1 通道 7 日成功率 ≥80%」走降级注册路径：`scripts/register_llm_degraded.py --reason ... --basis ...` 待 owner 签字执行（活库注册）。
