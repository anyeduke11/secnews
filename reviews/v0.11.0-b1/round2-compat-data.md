# v0.11.0 B1 独立复核 R2 — 视角：向后兼容与用户数据盘影响（无上下文只读 reviewer）

- 复核对象：commit `cc9cc959` + `bca1287d` 的 diff
- 复核时间：2026-12-12（agent 会话 aaa247f8594469b1b 报告转录，未改动其结论）
- 全程只读；探针均在 /tmp 副本，未触碰仓库与活库

## ① 可复现问题清单

**P1 活库落后 HEAD 代码一个迁移（159 未应用），重启前新代码读 advice_drafts 必炸**
- 复现：`sqlite3 -readonly backend/hotspot.db "PRAGMA table_info(advice_drafts);"` → 列止于 low_relevance；schema_version 无 159
- `advice_repo._COLUMNS` 已含 provider → 未迁移库读路径直接 OperationalError
- 缓解事实：迁移只在 init_db（main.py:110）应用，先于路由服务；文档未虚报。**处置：部署后必须先重启后端一次**（本会话随后已在活库执行 init_db，159 已落）

**P2 预置画像种子使活库 381 条历史阻断记录整体过期（一次性用户数据效应）**
- 381 条 `no_relevant_profile`（reverted=0）candidate_profiles 全只含支付画像；种子后 active 集扩为 3 → 按既有覆盖过期规则（advice_service.py:330）全部判过期 → 重启后最近 24h 窗口情报重新生成（每 tick ≤10 情报×3 类，trial 段带 low_relevance=1）
- 属设计目标（FR-3 解 100% 阻断）而非回归，但属对用户盘的显著一次性变更，收口文档未量化提示

**P3 health 异常路径响应不含 degraded_mode（与单元口径不一致，仅记录不阻断）**
- 端点级失败 → 横幅必不显示——与 fail-quiet 设计自洽，前端 `?? null` 兼容，无破坏

**P4 预置画像「删除后复活」未声明**
- ensure_preset_pack 只判 get(id) is None；DELETE API 为硬删 → 删除后下次启动重植（「恢复出厂」语义未写明）。观察池候选

**P5 类型层小噪**
- 前端 AdviceDraft 将 low_relevance/provider 声明必有，对旧后端响应类型失真；运行时消费点均 undefined 安全，实测无影响

## ② 独立复算关键数字 vs 文档

全量后端 5,105/5skip（657s）· 前端 123/885 · tsc 0 · 守卫口径 17+5=22 吻合 · 新文件 15 用例 + deep_read +1 · meta 153/156 · 迁移两文件各一条 ALTER 无 INSERT、全 migrations 无 INSERT INTO org_profiles · 活库 158 已应用/3 画像/ULID 合法/种子副本幂等 seeded=0 · advice_suppressions 381 全阻断。**全部一致，未见虚报。**

## ③ 结论（成立 / 不成立 / 无法判定）

1. 迁移 158/159 仅 ADD COLUMN、无 INSERT 业务数据、幂等：**成立**
2. 预置画像启动幂等 seed、fail-soft、id 合法：**成立**（附 P4 删除复活未声明）
3. health 只增字段向后兼容；AdviceDraft 新增字段：**成立**（api 层 dict 直传无白名单需改；仅 P3/P5 不构成破坏）
4. 既有语义保留（suppression 回转/二态查询/deep_read 兜底）：**成立**（provider 快照记录→读取窗口两链均经代码级核实；缓存命中与失败调用不写快照，「不伪造」诚实约束成立）
5. 三态化后阻断语义无错误落/漏落：**成立**（唯一用户可见效应是 P2 一次性重生成窗口，属设计目标）
6. 总体：**基本成立**；需处置 = P1 运维事实（已由实现方执行 init_db 落 159）+ P2/P4 补声明；未发现静默损坏既有用户数据的路径
