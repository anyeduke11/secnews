# 第二轮独立只读复核：整站修复 Spec（A1–A5）

- **日期**：2026-12-04
- **对象**：`docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md`（295 行）
- **基线**：分支 `feat/v0.9.0-agent-native`，HEAD `1733976`；工作树已有未提交改动。
- **复核性质**：无上下文、独立只读；只评价修订后 Spec 的契约完整性、覆盖度、机械可判性与技术兼容性，不代替实现验收。
- **明确未读**：首轮复核文件 `reviews/B-WHOLE-SITE-REPAIR-SPEC-2026-12-04.md`。
- **证据来源**：仓库源码、权威 PRD、两份指定审计报告、只读命令及内存 SQLite 探针。
- **写入限制**：本文件是唯一写入产物；未修改业务代码/文档，未执行 git mutation，未写持久数据库。

## 结论表

| ID | 复核断言 | 结论 | 关键依据 |
|---|---|---|---|
| A1 | Spec 保持 V1–V5、K1/K2/K3、NAV4、唯一壳与旧 URL 兼容；R0–R2 阻断、R3 单独审批 | **成立** | Spec:20–24,209–228；PRD:438–451 |
| A2 | 两份审计 P0/P1 全部覆盖，含统计口径注册表；error/empty 范围与例外机制明确 | **成立** | 8/8 P0/P1 项映射闭合；Spec:134–168 |
| A3 | 成功标准机械可判：FTS/Wiki/attention/report/review、h1/ariaSnapshot、触控固定清单、token 16 组矩阵 | **成立** | Spec:48–113,172–207,254–261 |
| A4 | attention 采用 main 去跨库 FK + 服务层 accessor 校验 + 孤立审计/TTL，且不与 SQLite/migration/单库/attached-warm 冲突 | **成立** | 源码与内存探针复现旧 FK 失败、去 FK 后成功；accessor 与 warm_table 结果不同 |
| A5 | 不新增依赖、不改 package.json、不动 ai_hub、不自动执行生产破坏操作；回滚与 F5 明确 | **成立** | Spec:22–34,263–295；受保护路径状态为空 |

**总判定：A1–A5 全部成立；本轮无“不成立”项、无“无法判定”项。**

## 命令与关键输出台账

### C01 基线与文件行数

```bash
pwd; git status --short; git log -1 --oneline; \
wc -l docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md \
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md \
docs/audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md \
docs/audit/FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md
```

关键输出：

```text
/Users/duke/Documents/hotspot
1733976 docs(review): DEV-0489/0490 F5 独立复核报告（8/8 成立 · tsc/vitest 799/build 复跑全绿）
295 docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md
676 docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
185 docs/audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md
186 docs/audit/FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md
exit=0
```

`git status --short` 显示大量既有未提交改动；本复核未将其归因于本次操作。

### C02 PRD §4.1 与 Spec 约束锚点

```bash
nl -ba docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md | sed -n '438,451p'
nl -ba docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md | \
  sed -n '18,34p;209,228p;263,295p'
```

关键输出：PRD:440 明写“不改变 V1–V5……K1/K2/K3……NAV4”；PRD:442 明写 R0–R2 阻断、R3 独立审批；Spec:20–24、209–228 与之一致；Spec:269 明写每批 5 条无上下文 reviewer 三态结论、实现侧不得自评 PASS。`exit=0`。

### C03 两份审计 P0/P1 枚举

```bash
python3 - <<'PY'
from pathlib import Path
import re
for p in [Path('docs/audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md'),
          Path('docs/audit/FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md')]:
    print(p)
    for i, l in enumerate(p.read_text().splitlines(), 1):
        if re.search(r'\|\s*F1-\d+\s*\|\s*P[01]\s*\|', l):
            print(f'{i}:{l.split("|")[1].strip()} {l.split("|")[2].strip()} {l.split("|")[3].strip()}')
PY
```

关键输出：

```text
WHOLE_SITE_UX_CODE_AUDIT: F1-1 P0 FTS5；F1-2 P1 Wiki；F1-3 P1 日报；F1-4 P1 复习
FRONTEND_CONSISTENCY_DEEP_TEST: F1-1 P1 移动对比度；F1-2 P1 抽屉；F1-3 P1 Wiki；F1-4 P1 attention
exit=0
```

### C04 attention 旧/新 schema 内存探针

使用 `sqlite3.connect(':memory:')` 与 `ATTACH DATABASE ":memory:" AS warm`，不触碰持久库。旧表复刻 migration 054 的 FK；随后按 Spec 方案 DROP/重建 main 表、移除 FK、保留索引并回灌。

关键输出：

```text
sqlite_version= 3.54.0
old_schema_insert_error= FOREIGN KEY constraint failed
new_schema_insert=ok
main_attention_count= 1
main_fk_count= 0
main_tables= ['attention_events', 'knowledge_items', 'sqlite_sequence']
warm_table_choice=main.knowledge_items (main-first)
knowledge_items_table_choice=warm.knowledge_items (attached-mode resolver)
warm_parent_exists= 1
exit=0
```

首次预探针因测试 DDL 漏 `created_at` 默认值、随后索引重名而返回 `exit=1`；该失败属于探针编排错误，修正 DDL 与索引顺序后得到上示结果，不作为仓库缺陷证据。

### C05 真实 accessor 与 warm_table 对照

```bash
.venv/bin/python - <<'PY'
import sqlite3
from backend.repository import db
c = sqlite3.connect(':memory:')
c.execute('ATTACH DATABASE ":memory:" AS warm')
c.execute('CREATE TABLE main.knowledge_items(id TEXT PRIMARY KEY)')
c.execute('CREATE TABLE warm.knowledge_items(id TEXT PRIMARY KEY)')
c.execute("INSERT INTO warm.knowledge_items VALUES ('warm-1')")
old = getattr(db._tls, 'conn', None); db._tls.conn = c
try:
    print('knowledge_items_table=', db.knowledge_items_table())
    print('warm_table=', db.warm_table('knowledge_items', c))
finally:
    db._tls.conn = old
PY
```

关键输出：

```text
knowledge_items_table= warm.knowledge_items
warm_table= knowledge_items
exit=0
```

### C06 受保护路径与主观措辞扫描

```bash
git status --short -- package.json frontend/package.json backend/services/ai_hub.py
rg -n '人工|主观|抽查|友好|稳定|完善|优化|合理|显著|尽量|适当' \
  docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md || true
```

关键输出：受保护路径状态为空；Spec 中“稳定”等词均配有 fixture、计数、精确比较或自动化门，不以这些词单独作为通过条件。`exit=0`。

## 逐条证据

### A1 成立：产品约束与批次门禁保持

1. **分期与内核不变**：Spec:21 明确不改变 PRD §4 的 V1–V5、K1/K2/K3 及退出条件；PRD:428–436 保留五期与依赖方向。
2. **NAV4/唯一壳不变**：Spec:20 禁止新增一级菜单、第二套壳或新产品分期；PRD:78–79、169 锁定四菜单与唯一 V9 侧栏壳。
3. **旧 URL 兼容**：Spec:211、216 要求 R3 仍保留重定向或兼容渲染，并以 15/15 旧链接作为验收。
4. **阻断与审批边界**：Spec:36、115、170 将 R0/R1/R2 标为发布阻断；Spec:209、226–228 将 R3 限定为单独审批、不得混入阻断批；PRD:442、449 同口径。

### A2 成立：P0/P1 全覆盖，范围与例外明确

| 审计来源 | P0/P1 项 | Spec 落点 |
|---|---|---|
| UX F1-1 P0 | FTS5 间歇损坏 | R0-1，Spec:38–54 |
| UX F1-2 P1 | Wiki 404 | R0-2，Spec:56–69 |
| UX F1-3 P1 | 日报样本冒充总数 | R0-4，Spec:87–99 |
| UX F1-4 P1 | 复习孤儿卡 | R0-5，Spec:101–113 |
| Deep F1-1 P1 | 移动激活态对比度 | R2-2，Spec:181–190 |
| Deep F1-2 P1 | 抽屉 Esc/焦点 | R2-2，Spec:183–190 |
| Deep F1-3 P1 | Wiki 404（同根因） | R0-2，Spec:56–69 |
| Deep F1-4 P1 | attention 500/静默失败 | R0-3 + R1-5，Spec:71–85,151–159 |

- **统计口径注册表**：Spec:161–168 要求单一机器可读来源、六项必备字段、6/6 SQL/API/页面一致，并禁止第二套硬编码口径。
- **error/empty 范围**：Spec:136–141 从四条指定链路扩展到“生产 TSX 中所有异步取数块”，要求 loading/empty/error/success 四态。
- **例外机制**：Spec:141 唯一允许 `frontend/src/config/async-state-allowlist.json`，必须含 owner、原因、到期日；未登记 `catch(() => setX([]))` 必须为 0。Spec:33 另要求设计系统例外同样唯一登记并有守卫测试。

### A3 成立：关键验收均可用机器判定

| 验收域 | 机械判据 | 证据 |
|---|---|---|
| FTS | ≥30 分钟、2 写 1 读、full integrity 100/100、原生 integrity-check 100/100、rowid 缺失/多余=0、100 条 parity=100%、线上 30/30、7 天 0 复发 | Spec:48–54 |
| Wiki | 五目录各 20、100/100 GET 200、SHA-256 一致、404/400 负例、旧根不得读取 | Spec:65–69 |
| attention | 合法 warm 条目 201、main 落库、热力图 +1、非法 404/422、无 FK 错误、双模式测试、迁移行数一致、孤立 dry-run/TTL | Spec:81–85 |
| report | total 等于同口径 COUNT、分类和=total、sample_size≤limit、truncated 条件、三周期测试 | Spec:96–99 |
| review | 默认孤儿=0、orphan_count=2、include_orphans 可查、源命中率 100%、孤儿评分不改 SM-2 | Spec:110–113 |
| h1 | 36/36 恰 1 个可见非空 h1；`ROUTE_H1_REGISTRY` 36/36；`ariaSnapshot()` 恰 1 个 level-1 | Spec:172–179 |
| 触控 | 固定 10 条路由；按钮/图标 ≥40×40、链接 ≥24×24；<24 必须命中唯一例外 | Spec:192–199 |
| token | 4 主题 × 4 路由 × 2 视口 = 16 组；溢出、shell、h1、容器宽度、对比度与截图/JSON 全量断言 | Spec:201–207 |

Spec:254–261 为这些门指定了交付脚本/E2E 文件；Spec:265 要求复现命令、实际输出与证据包。因此不是仅靠“稳定/友好/合理”等人工描述放行。

### A4 成立：attention 方案与现有 SQLite 路由兼容

**源码事实：**

- `backend/repository/migrations/054_v1.7_chunks.sql:43–51`：`main.attention_events` 的 `item_id` 引用裸 `knowledge_items`，另有两个索引。
- `backend/repository/db.py:105`：连接强制 `PRAGMA foreign_keys=ON`。
- `backend/repository/db.py:161–178`：`knowledge_items_table()` 在 attached-warm 模式返回 `warm.knowledge_items`，单库模式返回裸表名。
- `backend/repository/db.py:181–202`：`warm_table()` 是 main-first；main 存在同名表时返回裸名。
- `backend/repository/db.py:379–439`：migration runner 对主连接按文件执行 SQL；新 migration 使用 main 表重建不依赖 warm schema 条件。
- `backend/services/attention_events_service.py:33–45`：当前 `record_event()` 尚未在 INSERT 前做父存在性校验；Spec:77 正是补齐此缺口。
- `backend/services/attention_events_service.py:72–78`：已有 `knowledge_item_exists()` 使用正确 accessor，可作为服务层校验基础。
- `backend/scheduler/jobs/maintenance.py:1193–1214`：已有 30 天 TTL 清理路径，与 Spec:78 的“沿用 TTL”一致。

**探针结论：**

1. 旧 FK 在 warm 有合法父条目时仍返回 `FOREIGN KEY constraint failed`，复现问题。
2. main 表移除 FK、保留行与索引后，同一 warm 父条目写入成功；`PRAGMA main.foreign_key_list` 返回 0。
3. 重建后 main 中只保留一张 `attention_events`，没有双表。
4. 真实 accessor 返回 `warm.knowledge_items`，`warm_table()` 返回裸名且看不到 warm 父条目，证明 Spec:73 对 main-first 风险的判断正确，Spec:77 选择 `knowledge_items_table()` 是必要而非可用 `warm_table()` 替代。

### A5 成立：依赖、ai_hub、生产操作、回滚与 F5

- **禁止项明文**：Spec:22 不新增依赖、不改 `package.json`、不改 ai_hub provider 链；C06 显示相关路径无本次状态项。
- **生产破坏操作不自动执行**：Spec:23 禁止自动 FTS 生产重建、VACUUM、删除、归档；Spec:30 要求脚本默认 dry-run、`--apply` 才写；Spec:46、222 要求 owner 维护窗批准。
- **回滚**：Spec:34 要求独立 commit、DB 备份/恢复步骤、前端 revert；Spec:287–295 给出 FTS、attention、报告、token 与外部改动的具体回滚路径。
- **F5**：Spec:265 要求完整证据包；Spec:269 要求每批 5 条无上下文只读 reviewer 三态结论，R0–R2 全部通过才收口，禁止实现侧自评 PASS；Spec:284 将未证实项显式列出。

## 无法判定项

**无。** 本结论限定为“Spec 是否满足 A1–A5 的契约要求”，不表示当前实现已经通过 Spec 中的验收门。

## 复核范围外

- 未执行 FTS 生产重建、VACUUM、REINDEX、数据删除/归档或任何持久数据库写操作。
- 未运行完整前后端测试、30 分钟 soak、7 天观察窗或浏览器 E2E；这些属于实施后的验收证据。
- 未审计两份报告全部 P2/P3 项的实现质量，仅核验 P0/P1 覆盖关系。
- 未读取首轮复核结论，未评价其正确性。
- 未修改 README、DEV_LOG、PRD、Spec、业务代码或 package 文件；未执行 git mutation。
