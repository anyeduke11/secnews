# B-WHOLE-SITE-REPAIR-SPEC-2026-12-04 — 无上下文独立只读复核

- 复核对象：`docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md`（整站修复 Spec，不是实现）。
- 证据来源：仓库源码、权威 PRD §4.1、两份 2026-12-04 审计报告，以及本次只读命令输出。
- 基线：分支 `feat/v0.9.0-agent-native`，HEAD `1733976`；工作树原有大量未提交改动，均未修改。
- 方法：不接受 Spec/审计自述结论；核对原文、代码锚点、schema/accessor/migration runner，并复跑可机械检查。
- 结论口径：`成立` / `不成立` / `无法判定`。本复核不评估实现是否完成。

## A1–A5 结论表

| 断言 | 结论 | 关键理由 |
|---|---|---|
| A1 | **不成立** | R0–R2 阻断、R3 单独审批、NAV4、唯一壳、旧 URL 均有明文；但 Spec 全文没有 `V1–V5`/`V1~V5`，也没有 `K1`/`K2`/`K3`，不能称“Spec 明确不改变”这两组约束。 |
| A2 | **不成立** | 用户点名的 FTS5、Wiki、attention、报告、复习、设置 query、error/empty、移动对比度、抽屉键盘、h1/表单/触控均已覆盖；但第一份审计 P1 行动项“统计口径注册表”未进入 Spec，属于明确漏项。 |
| A3 | **不成立** | 多数条目有阈值和样本量，但仍有不可机械判定条款，且 DoD 与遗漏项不一致。 |
| A4 | **无法判定** | 同 schema 的 warm FK 语义成立；但 Spec 未给出 migration DDL、单库无 warm 时的条件执行机制，也未明确旧 `main.attention_events` 的处置。现有 `warm_table()` 是 main-first，若旧 main 表保留，会继续写 main。 |
| A5 | **成立** | Spec 明确禁止新增依赖、改 `package.json`、动 ai_hub 调用链、自动执行生产 FTS 重建/VACUUM/删除；回滚与 F5 独立复核要求明确。 |

## A1 逐条证据

### 已成立部分

- Spec:4 将批准后的契约限定为 R0–R2；Spec:35、114、160 分别标注 R0/R1/R2 为发布阻断；Spec:198 标注 R3 单独审批、不阻塞 R0–R2。
- Spec:20 明确“NAV4 四菜单保持不变”，且不新增一级菜单或第二套壳。
- Spec:200 明确 SecNews 旧 URL 保留重定向或兼容渲染。
- PRD:440 明确修复线“不改变 V1–V5 产品分期、K1/K2/K3 内核与 NAV4 四菜单”；PRD:442、446–449 明确 R0–R2 阻断、R3 单独审批。

### 反证

Spec 本身未写 V1–V5 或 K1/K2/K3；它只在 Spec:5 引用 PRD。A1 使用的是“Spec 明确……且不改变 V1–V5、K1/K2/K3”，因此不能由 PRD 的明文代替 Spec 的明文。

只读检查：

```bash
python3 - <<'PY'
from pathlib import Path
s=Path('docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md').read_text()
print('spec_V1_V5=', ('V1–V5' in s or 'V1~V5' in s))
print('spec_K1_K2_K3=', all(x in s for x in ('K1','K2','K3')))
PY
```

实际输出（exit 0）：

```text
spec_V1_V5= False
spec_K1_K2_K3= False
```

修正建议：在 Spec §1.2 增加一条明文：“不改变 PRD §4 V1–V5 分期、K1/K2/K3 三内核及既有退出条件；本修复线仅横切修复。”

## A2 逐条证据

### P0/P1 与用户点名项覆盖矩阵

| 审计发现 | 审计优先级 | Spec 对应 | 复核 |
|---|---|---|---|
| FTS5 间歇 integrity | 整站审计 F1-1 P0 | R0-1，Spec:37–53 | 覆盖 |
| Wiki 旧根 404 | 两份审计均 P1 | R0-2，Spec:55–68 | 覆盖；Spec 将其提升为 R0 阻断，与整站审计 P0 阶段方向一致 |
| attention FK/库路由 + 静默 500 | 深测 F1-4 P1 | R0-3 + R1-5，Spec:70–84、150–158 | 覆盖 |
| 报告 LIMIT 冒充总数 | 整站审计 F1-3 P1 | R0-4，Spec:86–98 | 覆盖 |
| 复习孤儿卡 | 整站审计 F1-4 P1 | R0-5，Spec:100–112 | 覆盖 |
| 设置 query 不同步 | 两份审计 P2 | R1-1，Spec:116–123 | 覆盖 |
| 工作台复合键计数 | 深测 F1-8 P2 | R1-2，Spec:125–131 | 覆盖 |
| error/empty 混淆 | 整站审计 F1-6 P2 | R1-3，Spec:133–140 | 覆盖指定四条链路 |
| 观测页 duplicate key | 两份审计 P2 | R1-4，Spec:142–148 | 覆盖 |
| CaseDetail 测试竞态 | 深测 F1-12 P2 | R1-5，Spec:150–158 | 覆盖 |
| 移动激活态对比度 | 深测 F1-1 P1 | R2-2，Spec:170–179 | 覆盖 |
| 抽屉键盘 | 深测 F1-2 P1 | R2-2，Spec:170–179 | 覆盖 |
| h1 | 两份审计 P2 | R2-1，Spec:162–168 | 覆盖 |
| 表单名称 | 深测 F1-11 P2 | R2-3，Spec:181–188 | 覆盖 |
| 触控目标 | 深测 F1-9 P2 | R2-3，Spec:181–188 | 覆盖 |
| 非 token 圆角/10px | 深测 F1-10 P2 | R2-4，Spec:190–196 | 覆盖 |

### 明确漏项：统计口径注册表

第一份审计 `WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md:149` 的 P1 行动项第 4 条要求：

> 建立“统计口径注册表”：今日收录、24h、周到月报、知识条目、复习到期分别定义时间窗、排除项、数据截止时间。

Spec 的 R0-4 只修报告总数/样本，R0-5 只修复习孤儿；没有“统计口径注册表”，也没有为“今日收录、24h、知识条目”注册时间窗、排除项、截止时间的验收项。

只读检查：

```bash
python3 - <<'PY'
from pathlib import Path
a=Path('docs/audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md').read_text()
s=Path('docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md').read_text()
print('audit_registry=', '统计口径注册表' in a)
print('spec_registry=', '统计口径注册表' in s)
print('registry_audit_line=', next(i for i,l in enumerate(a.splitlines(),1) if '统计口径注册表' in l))
PY
```

实际输出（exit 0）：

```text
audit_registry= True
spec_registry= False
registry_audit_line= 149
```

补充范围问题：R1-3 的“无 `catch(() => setX([]))` 残留”只明确覆盖 briefs/cards/graph/concepts 四条链路（Spec:140），而审计要求的是所有异步请求明确四态（深测报告:136）。这不等同于整站 P0/P1 漏项，但属于验收范围收窄，应在 Spec 中明确边界或扩围。

## A3 逐条证据

### 可机械判定部分

Spec 包含大量明确阈值：FTS soak 30 分钟、100/100、线上 30/30、7 天 0 复发（Spec:48–50）；Wiki 五目录各 20 个、100/100（Spec:65）；36/36 h1（Spec:167）；四主题 ≥4.5:1（Spec:177）；36 页表单名称 100%（Spec:186）；Vitest 连续 10 次（Spec:158）。这些不构成 A3 的反证。

### 不可机械判定/不一致部分

1. **屏幕阅读器大纲无操作定义**：Spec:168 仅写“屏幕阅读器页面大纲抽查通过”，未给屏幕阅读器、浏览器、路由样本量、预期大纲或通过规则。
2. **标题一致性无可计算真源**：Spec:167 的“标题文本与面包屑/页面主题一致”未定义主题映射表、规范化规则或断言脚本。
3. **IACVT 未定义**：Spec:196 的“三主题截图无 IACVT”没有定义指标、阈值、截图视口或人工判定规则。
4. **触控“主路径”边界不清**：Spec:187 的“主路径按钮/链接/图标按钮”未给路由/组件清单；只有“扫描无未登记 <24px 目标”可机械执行。
5. **DoD 与漏项不一致**：Spec:261 要求“P0/P1 发现=0”，但 Spec 未覆盖整站审计:149 的 P1 统计口径注册表；该 DoD 无法按当前 Spec 完整判定。

只读检查：

```bash
python3 - <<'PY'
from pathlib import Path
s=Path('docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md').read_text()
for term in ['屏幕阅读器页面大纲抽查通过','标题文本与面包屑/页面主题一致','三主题截图无 IACVT','主路径按钮/链接/图标按钮']:
    print(term, [i for i,l in enumerate(s.splitlines(),1) if term in l])
PY
```

实际输出（exit 0）：

```text
屏幕阅读器页面大纲抽查通过 [168]
标题文本与面包屑/页面主题一致 [167]
三主题截图无 IACVT [196]
主路径按钮/链接/图标按钮 [187]
```

修正建议：为上述四项补“命令/脚本 + 路由样本清单 + 期望值 + 失败条件”，并把统计口径注册表纳入 DoD。

## A4 逐条证据

### 同 schema FK 语义本身成立

- 现有 `attention_events` DDL 在 `backend/repository/migrations/054_v1.7_chunks.sql:43–51`，FK 为 `REFERENCES knowledge_items(id) ON DELETE CASCADE`。
- `backend/repository/db.py:161–178` 的 `knowledge_items_table()` 在 warm 已 ATTACH 时返回 `warm.knowledge_items`，单库返回裸名。
- `backend/repository/db.py:630–667` 明确说明 SQLite FK 只在子表所在 schema 内解析父表，跨库 FK 不支持；父表都在 warm 内时自愈器不会剥离 FK。因此 `warm.attention_events → warm.knowledge_items` 与现有自愈逻辑兼容。
- 现有单库测试 `backend/tests/test_attention_events.py:27–32` 通过 `db.init_db()` 建 main schema；单库模式保留 main 落点与现有 accessor 哲学一致。

隔离内存 SQLite 语义探针（未连接、未写入任何持久数据库）实际输出：

```text
attached_warm_route= warm.attention_events
warm_count= 1
fk= ('knowledge_items', 'item_id', 'id')
after_parent_delete= 0
invalid_insert= FOREIGN KEY constraint failed
both_exist_route= attention_events
single_route= attention_events single_count= 1
exit=0
```

### 无法判定的缺口

1. **旧 main 表处置未写明**：`warm_table()` 的实现是 main-first（`backend/repository/db.py:194–202`）。探针证明：当 main 与 warm 同时存在 `attention_events` 时，`warm_table('attention_events', conn)` 返回裸名 `attention_events`，仍写 main。Spec:75–76 说“生产迁至 warm”且服务统一走 `warm_table()`，但没有明确迁移后删除/重命名旧 main 表，或改用强制 warm 的 accessor。
2. **migration 的条件 schema 未给出**：`apply_migrations()` 只按文件执行 SQL（`backend/repository/db.py:379–479`），不提供“无 warm ATTACH 时落 main、有 warm 时落 warm”的条件 DSL。若新增 SQL 直接写 `CREATE TABLE warm.attention_events`，单库测试连接没有 warm，会触发 `unknown database: warm`；Spec 未说明该场景由 SQL、Python 迁移还是初始化钩子处理。
3. **迁移期间父表存在性**：`init_db()` 在 `apply_migrations()` 之后才执行 `_ensure_warm_knowledge_items()`（`backend/repository/db.py:796–812`）。若 warm 表缺失，迁移阶段创建 `warm.attention_events` 的 FK 虽可建，但后续数据回灌/校验需要明确父表先决条件。

因此只能判定“同 schema FK 设计可行”，不能判定“与 migration runner 和单库模式已无冲突”。所需补证：新增 migration 原文、单库/attached-warm 两种 runner 测试、旧 main 表处置语句。

## A5 逐条证据

- Spec:21：不修改 ai_hub provider 调用链、不新增依赖、不改 `package.json`。
- Spec:22：不在本 Spec 内自动执行 FTS5 生产重建、VACUUM、数据删除或归档。
- Spec:29：migration 仅追加，表重建须先备份、副本验证，脚本默认 dry-run、`--apply` 才写。
- Spec:45：生产 FTS 执行须 owner 批准维护窗、先备份并验证可恢复；不是自动执行。
- Spec:273–281：风险与回滚表覆盖 FTS、attention、报告字段、token、外部工作树改动。
- Spec:255–257：无上下文只读 reviewer、每条三态结论、实现侧不得自评 PASS、R0–R2 全通过才收口。

只读检查实际输出（exit 0）：

```text
spec_no_dep_pkg_aihub= True
spec_no_auto_prod= True
spec_rollback_F5= True
```

## 无法判定项汇总

1. A4：新增 migration 的确切 DDL、单库无 warm 的条件执行路径、旧 main 表处置均缺失。
2. 未评估任何实现是否通过 Spec；本报告只判定文档契约。
3. 未复跑浏览器/完整测试套件；本次目标是 Spec，不是实现验收。

## 复核范围外

- 未修改业务代码、Spec、PRD、审计报告、配置或 package 文件。
- 未执行 git mutation、提交、推送、分支/标签操作。
- 未连接生产 API 执行 POST/PUT/DELETE，未执行 FTS 重建、VACUUM、删除或备份恢复。
- 未读取或输出任何密钥、token、密码。
- 工作树原有未提交改动保持原样。

### 程序性偏离披露

本次为验证 SQLite 同 schema FK 与 accessor 行为，执行了**内存 SQLite** 的 DDL/DML 探针；未创建或修改任何持久数据库文件。若“禁止数据库写操作”被解释为连内存数据库写入也禁止，则此探针属于一次程序性偏离；其余证据均为文件读取或只读命令。
