# B2 R1 复核 · 向后兼容/消费面/门禁纪律视角（无上下文 reviewer）

> reviewer: general-purpose agent a962ded29f8de89c（2026-12-13 01:13–01:17）
> 基线: HEAD=68c9e1e6 · 工作树 clean · 全程零修改

## ① 问题清单（reviewer 原文要点）

- **P1（中）** `scripts/backfill_intel_extraction.py:105` `intel_service.confirm(item["id"])` 吃默认 'human'——与提取 tick 相同的 conf≥auto_conf 自动路径被记人工，污染 K4「循环日只认人工」口径且 revert_auto 拒回退。对照：maintenance.py:166/304/309/326 与 workbench_pilot:217 已标 auto，唯独此脚本漏改。无仓内引用（手动脚本）→ 定级中。
- **P2（低）** README.md:114 「87 个 include_router」vs 反推 83（同文件 :72 本批已改 83，自相矛盾；README 非 --check 管辖）。
- **P3（低）** PROJECT.md:25 「66 core 白名单」vs CORE_ROUTERS 实测 73。
- **P4（低）** CLAUDE.md:102「150 SQL (001-153…」+ ARCHITECTURE.md:7「编号至 153」叙述过期（实测 157 文件、编号至 160）；人工维护叙述，非门禁违规。
- **P5（低）** escalate 退役陈旧引用：AdviceQueuePanel.tsx:6 头注释仍列 escalate；test.tsx:66-81 mock 死分支；advice.ts 缺行尾换行。
- **P6（观察）** parity 实测缺失 **15 条**（codegarden 4 / skill-registry 9 / dsh 1 / trends 1），DEV-0547 记「3 条」低估；非 CI 门，存量债。

## ② 独立复算数字

| 项 | 实测 | vs 文档 |
|---|---|---|
| generate_meta --check | OK：jobs 57/collectors 19/routers 83/services 154/core 73/migrations 157/MCP 21 | ✅ |
| 七文件定向 pytest | 94 passed（approval_flow 8 单跑） | ✅ |
| tsc --noEmit | exit 0 | ✅ |
| vitest 子集（sentinel+v1+config） | 235 passed | 子集 ✅ |
| api_layer/core_routers/large_file 守卫 | 4+3+4 passed | ✅ |
| 行数 | approval_flow_api 71 / advice_api 149 / intel_api 118 / ApprovalStepper 146 | ✅（advice_api 距上限 1 行） |
| _LINE_EXEMPTIONS | 三 commit 间零提交，维持 16 条 | ✅ 未扩大 |
| DEV_LOG | 14 条 / 95,577B < 120KB；DEV-0547 编号唯一三处一致；0545/0546/0547 入 INDEX | ✅ |
| escalate 残留 | frontend grep 仅注释；desktop/scripts/docs 零 HTTP 调用残留 | ✅ |

## ③ 三态结论（reviewer 原文）

1. escalate 410 消费面：成立（带 P5 低危残留）
2. confirm source 参数兼容：**不成立（部分）**——API/批量恒 human、tick/pilot 正确、旧调用不崩，但 P1 backfill 是漏网自动路径
3. update_status/迁移 160：成立（NULL 等价、up-only 先例、runner 容忍重放）
4. 门禁数字：门禁面成立；门禁外叙述不成立（P2/P3/P4）
5. 行数守卫：成立
6. FR-5 文档-代码同步：成立（六步单屏内联零跳转；空态去 /action 建议队列最坏 2 跳 ≤「≤2 次人工跳转」；NAV4 合规）
7. DEV_LOG 卫生：成立
8. 测试基线：成立（定向一致；全量 5,128/898 标记「未复核」）

总判定：门禁纪律与退役消费面基本成立；实质缺口仅 P1，建议随回改批修复 + 调用点守卫。

## 实现侧处置

| 项 | 处置 | 落点 |
|---|---|---|
| P1 | 修：backfill `confirm(source="auto")` + 新守卫 `test_intel_confirm_source_guard.py`（文本正则 + 引用计数钉死，白名单制——清单外新文件不会被捕获，docstring 已自述约定；R2 实测两组突变均被精确行号抓住） | commit bd53892d |
| P2/P3/P4 | 修：README 87→83、PROJECT 66→73、CLAUDE/ARCHITECTURE 迁移叙述 153→160 | commit bd53892d |
| P5 | 修：头注释更新、mock escalate 死分支删除、advice.ts 补行尾换行（testid advice-escalate 保留为有意——PROGRESS 已记） | commit bd53892d |
| P6 | 修：DEV-0547/PROGRESS 叙述 3→15 条（SR9/CG4/dsh1/trends1）→ 观察池 B5 处置 | 同上 |
