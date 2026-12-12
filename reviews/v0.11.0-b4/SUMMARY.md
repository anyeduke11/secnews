# v0.11.0 B4 商业载体 — 复核链 SUMMARY

- **判定**: B4 代码面收口 **成立**
- **范围**: FR-16 许可与试用机制 · FR-9 Pi 受控写回 + 告警闭环 · FR-17 签名降级（D10=b 三文档）
- **commit 链**: d9375687（FR-16+FR-9 代码+数字文档）→ 712dbf62（FR-17 三文档+DEV-0551/52/53+PROGRESS/HANDOFF）→ d1dda426（R1/R2 回改 16 文件）→ 8b338791（复验轮 F-I 重做 + R3 报告 + DEV-0555）（复验轮 F-I 重做 + DEV-0555）
- **复核链**: R1 安全边界（18 项发现，4 缺陷成立）+ R2 兼容数字（8 项，6 项回改）→ 回改 commit3 → R3 复验轮（F-I 首判不成立→重做→复验成立）→ 四缺陷终态全成立

## 验收对照（PRD FR-16/FR-9/FR-17 可数断言）

| 断言 | 实测 | 判定 |
|---|---|---|
| FR-16 三态各有测试 | test_fr16_license.py 20 passed（trial/active/expired + rollback×3 + 时钟回拨 + gate 锁表钉值 9 前缀） | 成立 |
| FR-16 过期付费功能 100% 锁定不崩溃 | 402 统一 envelope；动态实测 186 写端点枚举 proposals 7+artifacts 4 全锁、GET 读面直通 | 成立 |
| FR-16 时钟回拨防御用例 ≥1 | rollback 300s 容差用例 | 成立 |
| FR-16 校验 P95 <100ms | 200 次实测 | 成立 |
| FR-16 离线可激活 | Ed25519 本地验签，签发→验签→激活 E2E 过（零网络） | 成立 |
| FR-9 写回白名单 ≥3 操作全审计默认关 | 3 op（alerts.ack/intel.confirm/artifact.register）+ 六层 fail-closed + kind:"writeback" 审计 | 成立 |
| FR-9 存量告警处置 | 活库 critical 90→0（triage 标注+快照可回滚）；复验确认 90 行新规则零拒绝、无覆写实害 | 成立 |
| FR-9 critical ack 闭环 | ack API + escalation job（jobs 58）+ UI 复用 AlertsPanel 零改动 | 成立 |
| FR-17 D10=b 交付物 | runbook/安装说明/豁免登记三文档；外部事实标未证实 | 成立 |
| 回归 | 后端 5,183 passed / 5 skipped · 前端 920 / tsc 0 · 引擎 91 / tsc 0 / build 过 · drill v0810 4/4 + v0811 6/6 · generate_meta --check OK · CI 全绿（前序 @712dbf62 success + @8b338791 success） | 成立 |

## 复核轮沉淀（先例纪律）
- **F-I 两轮才修对**（R1 子串条件化→复验发现键名恒命中→重做为 JSON 布尔真值权威）：钉值测试样例必须取自产生器实际输出形态——登记 PROGRESS B4 观察池⑧ + PITFALLS
- R1 其余观察池项（GET 读面 §6.3 字面差 / trial 时钟钉死 / tier 不校验 / autostart 门控 / stdio 盲区）+ R3 附带 N-2 wiki_write / N-4 classify 路径校验 → PROGRESS B4 观察池在册，多数并 FR-18/B6 裁决

## 待 owner（不阻断 B4 代码面收口）
- FR-16 keygen+自签发（12-27 trial 到期前，B6 硬步骤）
- FR-15/FR-17 干净机走查；register_llm_degraded 签字；id=716 真实活跃告警处置
