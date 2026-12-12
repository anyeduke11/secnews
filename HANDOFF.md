# HANDOFF

## 交接：v0.11.0 B4 收口 → B5 开局 @ 2026-12-13 08:10

1. **本会话做了什么**：B4 复核链全闭环——R1/R2 双 reviewer 18 项处置（commit3 d1dda426）→ R3 复验抓出 **F-I 首修不成立**（triage 子串匹配恒命中产生器 detail 的 `"drill"` 键名，真实越界仍被静默归类）→ 重做为 `detail.drill` 布尔真值权威 + 不覆写原值（commit4 8b338791）→ 二轮复验**四缺陷终态全成立**，`SUMMARY.md` 判 **B4 收口成立**；四笔 commit 全 push、CI 全绿（@8b338791 success）；DEV-0554/0555 入册，PITFALLS 录「钉值样例须取产生器形态」。
2. **未完成 / 剩余**：① B5 六 FR 未开工（FR-10/11/13/12/14/18）② FR-16 公钥空占位，owner 12-27 trial 到期前 keygen+自签发（B6 硬步骤）③ FR-15/FR-17 干净机走查、`register_llm_degraded` 签字、活库 id=716 真实活跃告警（error_rate/llm_outage）处置留 owner ④ 观察池在册（wiki_write 锁外面、classify 路径校验、stdio 盲区、trial 时钟钉死、agent_engine core 口径等，见 PROGRESS）。
3. **下一步第一步（唯一、可直接执行）**：B5 起手 FR-10（TLP 分级实化）——预研已定位缺口：网关机制全（`outbound.py` normalize/RED 拒发/审计落盘齐，`agent_engine_gateway_api.py` 请求体带 tlp），但**引擎 TS 侧从不发 tlp**（`agent-engine/src` grep 0 命中）+ **业务表无分级来源字段**（v1_cases 18 列无 tlp/sens）；先定来源映射设计（PRD 先于实现），再做引擎侧接线。
4. **当前门禁数字**：后端 **5,183 passed / 5 skipped** · 前端 **920** / tsc 0 · 引擎 vitest 91 / tsc 0 / build 过 · meta OK（jobs 58 / routers 85 / core 75 / services 154 / 迁移至 160）· drill 4/4+6/6 · CI @8b338791 success · 活库 critical 存量 90→0 + 快照后新触发 1 条（id=716 真实活跃，归 escalation/owner 路径）。
5. **已知坑**：路由存在性断言用 `app.openapi()["paths"]`（app.routes 假阴性）；st_mode 掩码 `& 0o777`；时间窗同 isoformat 比较；Edit 写中文落 `\uXXXX`——改后 grep；`gh run watch` exit 0 也可能 failure（必查 `--json conclusion`）；全量 pytest 期间勿改测试；pre-commit 钩子对 stash 后树跑 `generate_meta --check`——数字文档与触发代码必须同一 commit 全部 staged，否则假红；**钉值/过滤类测试样例必须取自产生器实际输出形态**（先 `json.loads` 按键真值裁决，勿对 JSON 全文子串匹配——键名恒命中）。
