# DEV_LOG 归档：DEV-0567 ~ DEV-0567

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-19 00:05 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0567] 2026-12-13 · v0.11.0 B6：spec 验收首跑落档 + FR-1 P95 基线补采闭环 + B2 drill 口径更正

- **时间**: 2026-12-13 10:00–10:45（spec 首跑落档后的处置窗口；报告本体由独立 agent 于昨晚产出）
- **类型**：docs/验证闭环（实现与验证分离：spec 报告由无上下文独立 agent 产出，主线只闭环其可自闭环项）
- **关联文件**：`reviews/v0.11.0-spec-acceptance.md`（agent 产出入册）、`reviews/v0.11.0-observation/p95-baseline-2026-12-13.md`（新）、`scripts/p95_collect.py`（新）、`reviews/v0.11.0-b2/SUMMARY.md`（追加更正段）、`docs/v0.11.0/RELEASE_NOTES_v0.11.0.md`（数字修订）、`docs/v0.11.0/PROGRESS.md`
- **问题描述**：用户链要求批次收尾派独立 agent 做 spec 验收（无 SPEC 用 PLAN §9 既有条款）。首跑总判定**不满足通过条件**（P0 不成立 FR-1/2/3/6），其中主线可自闭环三项：①FR-1 验收件「三页 P95 基线」缺失；②B2 SUMMARY「FR-6 drill 25/25 成立」行依据错位（4/4+6/6 系 v0810/v0811 两演练，非 v090_v2 本体，实跑 24/25）；③RELEASE_NOTES 工程数字滞后（5,234/167 应更 5,238/169）。
- **实现思路**：P95 用副本库临时实例采集避免触活库（`HOTSPOT_DB_PATH=/tmp/p95_base.db` + 8100 后端 + vite 8899），Playwright headless 三路由各 11 轮独立 page，指标 nav/FCP/LCP，P95=nearest-rank；**不用 networkidle**（SSE 长连接永不空闲）改固定 settle 1500ms。副本起服顺带实证迁移 161 自愈（health components 全 ok）——E2E_VERDICT D2 复验项就此闭环。口径决策：dev 环境数字只作版本间锚点、如实注记非生产构建，生产基线留 FR-17 干净机复采，不假装是打包态性能。B2 更正采「末尾追加更正段、不覆盖原文」（复核件后补更正有 DEV-0560 先例）。
- **核心变更**：spec 报告 + P95 基线件 + 采集脚本入库（参数化 env：BASE/CHROME/ROUNDS）+ B2 更正段 + 发布说明 5,238/169/drill 细行 + PROGRESS B6 块 spec 首跑段。
- **环境实况登记**：venv playwright 1.61 钉 chromium r1228，本机 `playwright install chromium` 挂死 8 分钟零下载（CDN 连通），终止后复用缓存既有 r1234（`executable_path`，CDP 兼容验证通过），差异已写入基线件口径声明。
- **测试验证**（实测）：`HOTSPOT_P95_ROUNDS=2 .venv/bin/python3 -I scripts/p95_collect.py` 冒烟通过（三路由均出数）；主采 11 轮/页全量 JSON 无 null：`/` P95 nav 170.1/FCP 184/LCP 452（中位 59.6/124/184，P95 全由首轮 vite 冷启动样本决定）；`/work` 66.1/136/232；`/knowledge` 66.5/140/140。临时进程与副本库已清（`lsof -ti :8100 -ti :8899` 空、`/tmp/p95_base.db` 删）。
- **潜在风险**：n=11 nearest-rank P95 即 max，样本小偏保守；dev 口径不可与生产构建混比；阻断项（FR-2 owner 签字、FR-3/6 LLM 窗、FR-17 干净机、N1 决策卡）非本件所能闭环，如实留 owner。
