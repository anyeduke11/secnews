# PRD 对齐审计 — 2026-12-31（生产工作台追加批次留痕）

> **分支基线说明（合并依赖）**：本工作树（分支 `anyeduke11/security-ai-workbench`）基线**不包含**主库工作区未提交的设计演示批 §5.4 及其审计正文（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 的 §5.4 与主库同名审计文件均未提交）。本文件仅记录 2027-01-01 owner 直接指令授权的**生产工作台追加批次**留痕，不复制、不改写主库未提交内容；合并时需与主库审计正文合并保留，设计演示批仍按主库 §5.4 的边界单独约束。

## 生产工作台追加批次（2027-01-01 owner 直接指令）

- **授权口径**：owner 于 2027-01-01 直接指令「根据 PRD、PRD 对齐审计、UI 复核报告、DEV_LOG 与截图完成前后端开发」。本轮对生产工作台（`/work`、`/action` 建议队列及对应工作流/建议/SLA API）的前后端改动属于该指令授权的独立追加批次，**不是**设计演示包交付；原设计演示批 §5.4 仍只约束该设计演示批（`frontend/design-demo/`），本批不改 `frontend/design-demo/`、不替换生产壳与主题、不接演示 Mock 数据。
- **实际修改范围**：
  - **后端 API / 校验**：`POST /api/v1/workflow/briefs/generate`、`POST /api/v1/workflow/briefs/backfill`（严格 `YYYY-MM-DD` + 回填日期下界：合法格式但无法安全回推的窗口返回 400 `INVALID_PARAM` 且不落任何行；`days=1,end_date=0001-01-01` 与 `days=2,end_date=0001-01-02` 保持合法）；`POST /api/v1/advice/generate`、`POST /api/v1/advice/generate-batch`（`intel_ref`/`profile_ref`/`limit` 校验）；`GET /api/v1/advice`、`GET /api/v1/workflow/slas`（枚举过滤白名单）；不存在/未确认情报维持 404/409。
  - **前端错误态/加载态**：`/work` 的简报、行动建议、SLA、hotspots、context（今日情报/知识库/到期复习）、管道状态（`fetchPipeStrict`）分别维护 loading/error/retry，失败不伪装为空态、不显示假零计数（未知显示 `—`/加载占位）；`IntelPipelineCard` 加载占位 + 失败重试；`/action` 建议队列加载失败独占错误态 + 重试，不与「暂无建议」空态混显。
  - **深链与上下文**：`/work` 识别并同步 `?tab=action|actions`；「去行动」携带 `?advice_id=`，`/action` 在列表（含加载失败重试恢复后）定位并高亮目标建议，缺失时显式提示。
- **验收口径**：
  1. 上述接口非法入参均返回 400 `INVALID_PARAM` 且无脏行；合法边界路径 200。
  2. 前端每个失败分支显示后端错误信息与可点击重试，重试成功后错误清除、状态正确重置；加载/失败期间不出现「暂无建议 / 暂无资讯输入 / 0 项跟踪中 / 0% 完成 / 0 / 0 已确认 / 0 sources registered」等误导计数。
  3. `?tab=` 与 `?advice_id=` 深链往返可用。
- **验证与留痕**：自动化命令与实测数字见 `DEV_LOG.md` `DEV-0620`；同批 PRD 小节见 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §5.5。
