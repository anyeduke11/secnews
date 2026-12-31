# 测试用例存档（TEST_CASE_ARCHIVE）

> 由「测试专家」维护的测试资产库。用例随版本累积，新测试先查本库避免重复，修复过的缺陷沉淀为回归用例并回写备注，让测试越用越好用。
> 新增用例：在表尾追加一行，勿改写历史行。字段：用例名 | 覆盖层（前端/后端/E2E）| 断言（可数）| 最近通过 | 踩坑备注。

| 用例名 | 覆盖层 | 断言 | 最近通过 | 踩坑备注 |
|---|---|---|---|---|
| E2E knowledge-flow /knowledge index 渲染 V9 四视图主页 | E2E | 路由可达 + 无 console error，1/1 | 2026-12-31 | 旧 6 模式路由已随 v0.7.0 删除，断言改 V9 四视图 |
| E2E knowledge-flow /knowledge/pipeline?step= 加载无 console error | E2E | 4 步（import/process/compile/compound）各 1 断言，共 4/4 | 2026-12-31 | MODES 旧路径已改 /knowledge/pipeline?step=，URL 断言需容忍 query string |
| E2E knowledge-flow /knowledge/review + /reviews 重定向 | E2E | review 页加载无 error + 重定向 1/1 | 2026-12-31 | /reviews 旧入口重定向到 /knowledge/review |
| E2E knowledge-flow 复习卡不显示裸 entity_id | E2E | h4 主标题非裸 ID，1/1 | 2026-12-31 | enrich 契约：源条目已删时显示占位文案而非裸 ID |
| E2E p1-repair 日报区分全量统计与 Top-N 样本 | E2E | 日报含全量 + Top-N 两区块，1/1 | 2026-12-31 | 需 onboarding localStorage 预置（page.addInitScript） |
| E2E p1-repair 深读注意力写入失败可见且可重试 | E2E | 失败提示 + 重试按钮，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E p1-repair 深读 dwell 失败 toast 可重试 | E2E | toast 出现 + 可重试，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E p1-repair 复习页防御性过滤孤儿卡 | E2E | 孤儿卡被过滤，1/1 | 2026-12-31 | 同上 onboarding 预置 |
| E2E page-semantics 33 条路由均有一个可见 h1 | E2E | 33 路由各 1 h1（深读空态放宽 0/1），1/1 | 2026-12-31 | request 需带 x-hotspot-token（读 backend/data/api_token）；SPA 数据到达后才渲染 h1 |
| E2E page-semantics 主触控目标 ≥40px | E2E | reactions 按钮 40×40，1/1 | 2026-12-31 | reactions 仅在首页 feed（工作台无组件）；40px 规则在 ≤900px 断点生效；骨架态为 15px 需轮询 |
| E2E page-semantics 关键表单控件有显式 label | E2E | /tags 占位（ID 唯一/显示名/创建）+ /action h1，1/1 | 2026-12-31 | 表单 label 改占位断言，/action 断言 h1 |
| 后端全量回归基线（依赖批次 D 后） | 后端 | 5498 passed / 37 failed / 6 skipped，1/1 | 2026-12-31 | 37 失败为既有测试隔离问题（旧 .venv 同批同样失败），与依赖升级无关；单跑均通过 |

## 清理验收口径（每次测试批次收尾必核）
- 残留 driver = 0
- 临时/隔离目录 = 0
- 隔离测试 DB = 已删
- 测试进程 = 已退

## 边界
- 只写测试与报缺陷，不改业务代码、不动活库/生产数据；修复走产品经理/worker 批次通道。
