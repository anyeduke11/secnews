# v0.11.0 B5 复核链收口 SUMMARY（三态判定）

> 复核链：R1/R2/R3 首验（`R1-data-migration.md` / `R2-api-chain.md` /
> `R3-pricing-honesty.md`）→ 回改 commit `34ce78d5`（DEV-0562）→ R4×3 复验
> （`R4-*.md`）→ N1 处置 commit `15a0b8d0`（DEV-0563）。结论措辞只用
> 成立/不成立/无法判定（根 AGENTS.md 规则 2）。

## 1. 三视角终判

| 视角 | R1-R3 成立项 | R4 复验 | 终判 |
|---|---|---|---|
| 数据迁移与活库操作 | 8 项（F1 errors 死字段 / F7 schema_version / F8 COALESCE 等） | F1-F8 全部「已修复」，端到端探针 + 沙盒比对实证；F3/F6 各附一条观察性说明 | **成立**（R4-data 原句：「本轮 B5 可判定成立」） |
| api 链路与分层纪律 | 6 项（P1-1 清单读面 gated 等） | 6 项全部修复成立；新发现 **N1（P1）**：默认门暴露面 16/21 | 修复轮**成立**；N1 见 §2 |
| 商业诚实与素材-代码一致 | 4+ 低项（买断写成已定 / 23 行时态等） | 残留清零至原则句级别；附 N1-N5 注记 | **成立（附注）**（R4-honesty 原句：「通过（附注）」，无阻断项） |

## 2. N1 尾账状态（唯一 P1，不静默结转）

- 事实：`extensions.mcp` 默认关使 MCP handler 路由（mcp_adapters / kl_router）
  不注册，fastapi-mcp 静默丢弃 → 出厂默认暴露 16/21，卡片宣称 21。
- 已落地（`15a0b8d0`）：启动差集告警（`mcp_registry_service.enabled_operation_ids(app=…)`）
  + 双向守卫用例（gate-off 命中 5/21 / 全开零告警，test_fr18 10 passed）。
  R4-api「测试体系对 gate-off 态失明」的断言随之失效。
- 本体处置 = owner 决策卡（A 解绑 handler 路由 / B 豁免+如实显示，含代价与
  建议）→ `docs/v0.11.0/FR18_SPLIT_REVIEW.md` §6。**在 owner 裁决前，
  「MCP 21 tools 默认全暴露」这一表述判定为不成立**，FR18_SPLIT_REVIEW /
  PROGRESS / 本文件三处已按 16/21 如实登记。

## 3. R4 其余注记落点（全部三落点归位，无「增强条目」）

- N2（dsh 2 行渲染窗）→ PROGRESS FR-18 观察池⑤；N3（「升级内含」）→
  owner D16 定稿清单（FR18 §5 过审清单）；N4（19 路口径）→ 观察池（非阻断）；
  N5（settings/mcp 写端点不在锁表）→ FR18 边界④裁决记录。
- R4-honesty 复核基线 nit（HEAD=FR-14 → 34ce78d5）已改。

## 4. 门禁数字（本收口时点实测）

- 后端全量：5,234 passed / 5 skipped（556.60s）；前端 931 passed / tsc 0 错；引擎 91；
  `generate_meta --check` OK（jobs 58 / routers 86 / core 76 / services 156 /
  migrations 167 / mcp_tools 21）；drill 4/4+6/6；DEV_LOG 14 条/59KB（≤14/120KB 合规）。
- CI：@34ce78d5 success；@15a0b8d0 被并发组取代（cancel-in-progress，非失败）；@479366d5 backend 唯红=既有 FR-13 日桶测试跨午夜 flake（非 B5 改动引入），修复 `44138f17`（DEV-0565）→ **@44138f17 success（backend/frontend/e2e/engine 全 job，B5 代码面终门）**。

## 5. B5 判定与残留

- **B5 代码面收口：成立（带尾账）**——三视角回改闭环、复核链全绿、尾账全部
  登记至决策台账/观察池，无静默结转。
- 移交 B6 的残留（非 B5 阻断）：① FR-16 keygen+自签发已完成（`479366d5`，
  DEV-0564），**激活收尾待重启走查**（12-27 trial 到期硬线）
  ② 观察窗复核五项（adoption≥3 / attention>0 14 天 / FR-14⑥ 7 日失败率<10% /
  FR-12 非 intel 产出 / 活库 registry 23→21 收敛；基线快照已钉 PROGRESS B6 块）
  ③ R4-honesty N1：非锁定态重启后活实例三命令走查 ④ v0.11.0 tag / 发布说明 /
  干净机走查。
- 待 owner：N1 决策卡、FR-18 边界①-④、D16 定稿、register_llm_degraded 签字、
  id=716 告警处置。

## 6. 时间线

- 2026-12-13 R1/R2/R3 出报 → 回改 `34ce78d5`（DEV-0562）→ R4×3 出报 →
  N1 处置 `15a0b8d0`（DEV-0563）→ B6 首步 `479366d5`（DEV-0564 keygen）→ CI flake 修复 `44138f17` success（DEV-0565）→
  本 SUMMARY。
