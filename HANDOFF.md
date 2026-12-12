# HANDOFF

## 交接：v0.11.0 B3 复用+首印象 @ 2026-12-13 02:58

1. **本会话做了什么**：B3 三 FR 代码面落地——FR-8 builtin_fetch 白名单 3→11（链闭环补登 action.list；新静态端点 `/api/v1/run-receipts`、`/api/intel/detail` 走 service 收口过 api_layer 冻结守卫）；FR-7 adoption→boost 只排序不放宽门槛 + 前端 recall 三态回执（decided_by='owner'）；FR-15 五步向导 = SentinelShell 内 fixed 覆盖层（零新路由/零新端点/desktop 零改动，localStorage `hotspot:onboarding.v1`）。DEV-0549 入册并归档 DEV-0535。
2. **未完成 / 剩余**：① 四组 commit+push（工作树 22 modified + 8 untracked 全 B3）② HEAD CI 绿后派双 reviewer（R1 链正确性 / R2 兼容门禁安全）→ `reviews/v0.11.0-b3/` 闭环 ③ FR-15 干净机走查留 owner ④ FR-6 生产 run / FR-7 真实 adoption ≥3 留观察窗（自 12-13 00:53）⑤ `register_llm_degraded` 待 owner 签字。
3. **下一步第一步（唯一、可直接执行）**：`git add` 按 FR 分组提交（FR-8 / FR-7 / FR-15 / docs+数字）→ push → 只盯 HEAD CI。
4. **当前门禁数字**：后端 5,143 passed / 5 skipped（471.83s）· 前端 910 passed / tsc 0 · meta OK（jobs 57 / collectors 19 / routers 84 / services 154 / 迁移 157 个编号至 160）· run_receipt_api 45≤150 行 · drill v0810 4/4 + v0811 6/6 · DEV_LOG 14 条 / 84KB · 活库后端 PID 76707（终版 11 端点代码）、前端 8898 在跑。
5. **已知坑**：Edit 写中文落 `\uXXXX` 字面——改后必 `grep -c '\\u'`；`/api/v1/runs/{run_id}` 动态路由吞同前缀静态段 → 新端点用独立前缀；生产 app 路由断言走 `app.openapi()["paths"]`（app.routes 假阴性）；全局覆盖层打破既有 `queryByRole('dialog')` 断言（SentinelActionPage.test 已预置 done 记录）；vitest 必须 `cd frontend`；并发 push 取消在跑 CI（只盯 HEAD）。
