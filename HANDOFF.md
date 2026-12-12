# HANDOFF

## 交接：v0.11.0 B3 代码面收口 @ 2026-12-13 04:20

1. **本会话做了什么**：B3 三 FR 代码面落地——FR-8 builtin_fetch 白名单 3→11（链闭环补登 action.list；新静态端点 `/api/v1/run-receipts`、`/api/intel/detail` 走 service 收口过 api_layer 冻结守卫）；FR-7 adoption→boost 只排序不放宽门槛 + 前端 recall 三态回执（decided_by='owner'）；FR-15 五步向导 = SentinelShell 内 fixed 覆盖层（零新路由/零新端点/desktop 零改动，localStorage `hotspot:onboarding.v1`）。DEV-0549 入册并归档 DEV-0535。
2. **未完成 / 剩余**：① FR-15 干净机走查 checklist 留 owner（B6 前）② FR-6 生产 run / FR-7 真实 adoption ≥3 / 循环日 ≥10 天留观察窗（自 12-13 00:53，两层制）③ `register_llm_degraded` 待 owner 签字 ④ B4-B6 未开始。
3. **下一步第一步（唯一、可直接执行）**：开 B4 商业载体（FR-16 许可三态 / FR-9 受控写回+告警闭环 / FR-17 签名），读 `docs/v0.11.0/V0.11.0_PLAN.md` §5 从许可机制 D11=a 起步。
4. **当前门禁数字**：后端 5,146 passed / 5 skipped · 前端 912 passed / tsc 0 · meta OK（jobs 57 / collectors 19 / routers 84 / services 154 / 迁移 157 编号至 160）· CI @edcfe077 全 job success · DEV_LOG 14 条 / ≤120KB · 活库后端 PID 76707、前端 8898 在跑。
5. **已知坑**：Edit 写中文落 `\uXXXX` 字面——改后必 `grep -c '\\u'`；`/api/v1/runs/{run_id}` 动态路由吞同前缀静态段 → 新端点用独立前缀；生产 app 路由断言走 `app.openapi()["paths"]`（app.routes 假阴性）；全局覆盖层打破既有 `queryByRole('dialog')` 断言（SentinelActionPage.test 已预置 done 记录）；vitest 必须 `cd frontend`；并发 push 取消在跑 CI（只盯 HEAD）。
