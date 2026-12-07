# AGENTS.md 历史与状态档案

> 本文件承接原根 `AGENTS.md` 头部的「当前状态 / 历史决策」长叙述（2026-07 ~ 2026-12）。
> 根 `AGENTS.md` 只保留「现行规则核心」；历史逐条在此追溯，勿再回灌到根文件累积。
> 迁移来源：v0.9.0 B-7「指令文件单一源」（`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`）。

---

## 2026-12-01 v0.8.12 状态 (发布留痕)

- Sentinel 壳**唯一** = **NAV4 四菜单 + V9 左侧栏壳** (`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置)，232px 暗色侧栏 + 60px sticky topbar + 内容 max-width 1240px（demo 桌面**层叠生效**值）；二级导航为 topbar 下 `.sn-subtabs`（侧栏仅 4 个一级入口）；管道心跳为侧栏 `.sn-system-card`；Logo 首页指向 `/work`。设计源 `docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip`，自冲突以 demo 为准。
- `v0.8.10` annotated tag @ 39ad159 已打；远端推送与 GitHub release 待 owner；v0.8.11/v0.8.12 未打 tag。
- **2026-12-02 V9-B2 owner 裁决** (`DEV-0470`) 反转 **2026-12-01 R4 的 NAV3 收口**，并推翻 2026-09-10「左侧 AppNav 物理删除不得复活」条款；bandnav 独立版面条与偏好键 `bandnav-collapsed` 随之退役。
- 历史：v0.8 曾为**四菜单** (`/` 资讯 → `/knowledge` 知识 → `/action` 行动 → `/settings` 设置)；**2026-12-01 R4 曾反转为 NAV3**，路由树原样保留直达、仅菜单归属层合并，见 `docs/v0.8.11/V0.8.11_PLAN.md` §0 R4 + DEV-0445。
- v1.0 九领域对象/三类 receipt 只能以嵌入菜单的能力区块进入（CaseQueuePanel / ExecOverviewPanel；SignalPanel 已于 v0.9.0 B-6 下线）；v1 四入口 `/workbench` `/intel` `/cases` 仅为重定向兼容（透传 query）。
- 唯一权威产品文档 = `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`；唯一权威 spec = `docs/v0.8.5/V0.8.5_PLAN.md`（§5 路由表 / §6 接口消费表 / §10 一致性门）。
- dsh **已整体退役**（2026-11-24：运行时/控制面/gate/MCP 工具/前端卡全删，生成路径收敛 ai_hub 直调；argv 守卫迁至 `backend/services/command_guard.py`）。
- **v0.8.10 主线**（P0~P6 收口 2026-11-30 已交付）：Pi 引擎嵌入（`backend/agent_engine/` 受管子进程 + 出站网关；gate `agent_engine` v0.8.10 默认关 D5=a → **v0.8.11 R1 起默认开**，见 DEV-0444；引擎工具 fail-closed）+ 四类资讯→情报→知识→场景化三类建议→工作流理解跟踪；T3 红线演练四项全 PASS 归档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（发布门预审 `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`；F5 复核 `reviews/B-P6.md`）。
- 版本族文档与裁决史（`docs/v0.8.10/` 的 PRD/IMPLEMENTATION_PLAN/DECISION_BRIEF/P0_PI_VERIFICATION：dsh 去掉 + pi 核心保留，D1=a/D2=a/D4=a/D5=a，pi CLI 1.5.2 + SDK @earendil-works/* 1.7.0）见该目录 + `docs/CHANGELOG.md` + git log + `PROGRESS.md` 活跃段。
- v0.8.9 观测窗遗留（M-9/M-10/G1）加固见 DEV-0438（`scripts/drill_v089_m10.py` M-10 预跑 PASS 1.53% / `scripts/report_v089_window.py` 满窗报告器 / Watchdog 观测心跳），满窗判定节点 **2026-12-14**。

## 2026-12-02 v0.9.0 立项 (DEV-0460, 未发版)

- owner 第一性原理复诊裁决 → 权威 PRD **全面改写**：目标改为 K1 知识转化率 / K2 有回执的行动 / K3 可观测的学习回路 三内核；分期 **F0~F5 作废 → V1~V5** 每行带可数退出条件；事实基线以 `sqlite3 -readonly backend/hotspot.db` 全量复跑并撤销 blanket 免责；四轴本体收敛裁决；文件内叠加的 v0.8.6 九章版物理拆分至 `docs/archived/`。
- **Pi 引擎安全闸放开**（引擎获写/执行能力），现行边界契约唯一权威 = `docs/v0.9.0/V0.9.0_PI_SCOPE.md` §1：B1 目录 allowlist / B2 复用 command_guard 黑名单 / B3 env 显式白名单（`AGENT_ENGINE_TOOLS` 默认仍 "none"）/ B4 全工具审计 + 写快照；原「八条底线与四层防线全继承」「workspace 外写 = 不做」条款**已作废**（Rule 7 显式记录，不与历史折中）。
- 唯一待 owner 确认项 = `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单（**2026-12-02 已确认**：`workspace/,llm-wiki-2.0/`，见 DEV-0468；token/allowlist 配置后 V2 线上 5 run 闭环）。留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md`，依据 `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md`，断言复核 `reviews/A-2026-12-02-断言复核.md`（5/5 成立）。

## 历史决策指针

三层架构裁决 / wiki-first 存储哲学 / Phase 7 退役冻结 / v1.0 四入口弯路与回摆 — 见 `PROJECT.md`、`PROGRESS.md`、`docs/README.md` 与 `git log`。

## 2026-11-19 四域整体删除裁决

owner 裁决工坊 CodeGarden / 技能库 skills / 密钥 secrets / 跨端同步 sync **四域整体删除**（前端页面+路由、后端 router/service/repo、feature gate、数据库表、技能域内部运行时），gate 16 → 10、routers 99 → 88、services 155 → 138、jobs 56 → 48；阅读前提见权威 PRD `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`「阅读前提：2026-11-19 四域整体删除裁决」，审计留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-19.md`。