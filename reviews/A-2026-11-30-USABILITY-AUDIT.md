# 独立复核：V0810 易用性审计断言 A1-A5
复核时间: 2026-11-30
复核方式: 无上下文只读复验，仅凭仓库文件与命令输出
复核人: 独立只读 reviewer（未参考 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` 及任何审计文档的结论作为证据）

## A1 权威 PRD 第6章为「日常流/周期流/配置流」三节、全文无「晨检」；「晨检」在 V0.8.10_PRD.md 约 L65
结论: 成立
命令与输出:
- Read `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` L597-L609：
  - L597 `## 第6章 操作流分析`
  - L599 `### 6.1 日常流` / L603 `### 6.2 周期流` / L607 `### 6.3 配置流`（节内容与行号区间与断言一致）
- Grep `晨检` path=`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → `No matches found`（全文零命中）
- Grep `晨检` path=`docs/v0.8.10/V0.8.10_PRD.md` → L65：`| **晨检** | 打开首页，看昨晚新资讯按四类归档、提炼出的情报草案 | ...`（命中位置与断言「约 L65 附近」一致）

## A2 docs/ 中不存在以枚举/清单形式定义「168 个 PRD 功能点」的台账文件
结论: 成立
命令与输出:
- Grep `168` path=`docs/` （head_limit=60）：全部命中均为无关数字——commit 号 `168eb13`（v0.8.9 基线 3 处）、`hours=168` / `lookback_hours=168` / `168h` SLA 时限、`168 safe auto-fix`（ruff）、`CREATE INDEX 168`、`DEV-0168` 条目、sha256/行号中的 `168` 子串；唯一以「功能点总数」语义出现 168 的是被审报告自身 `docs/V0810_USABILITY_ANALYSIS_REPORT.md:28`（`| **总计** | **168** | ...`）与 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` 中对该报告的批评性引用。
- Grep `功能点` path=`docs/` → 仅 7 个文件命中；逐个核查：
  - `docs/V0810_USABILITY_ANALYSIS_REPORT.md`：L14 表头 + L16-L28 按功能域的**计数汇总表**（18/16/10/14/11/24/12/22/16/14/4/7 合计 168），§3.1「完全符合（135 项）」仅列 9 条核心链路 bullet，**无逐条 168 项枚举、无每项 PRD 出处**，不构成台账。
  - `docs/HOTSPOT_V0.8.6_AI_NATIVE_PRD.md` L159：「模块清单与优先级」表（M0~M5），非 168 功能点枚举。
  - 其余 5 个（CodeGarden PRD ×2、archived 计划、审计文档）与 168 台账无关。
- Glob `docs/**/*台账*` → `No file found`。
- 结论：不存在把 168 拆到各功能域、逐条列出功能点与 PRD 出处的清单文件。

## A3 IntelQueuePanel.tsx 存在可源码核查的加载/错误/空态处理
结论: 成立
命令与输出: Read `frontend/src/components/v1/panels/IntelQueuePanel.tsx`（全文 169 行）：
- 状态声明：L21 `const [loading, setLoading] = useState(false)`；L22 `const [error, setError] = useState<string | null>(null)`
- 加载：L30 `setLoading(true)` / L35 `.finally(() => ... setLoading(false))`
- 错误：L34 `.catch(e => { ... setError(...) ; setItems([]) })`；L46 `{error && <p ...>情报接口未就绪 (unavailable)</p>}`
- 空态：L47-L49 `{!error && !loading && items.length === 0 && (<p ...>暂无待确认情报</p>)}`
- 摘要行三态文案：L44 `{loading ? '…' : error ? '未就绪' : `${items.length} 条`}`
- 抽屉子组件另有 busy/error 态：L85-L86、L94-L98、L148-L153
三态处理逻辑齐备，可直接阅读源码核查，并非「无从查起」。

## A4 reviews/ 下不存在针对「易用性分析报告」的独立复核文件
结论: 成立（附注：断言括号内对现有文件的形态描述不完全准确，见下）
命令与输出:
- `ls -la /Users/duke/Documents/hotspot/reviews/` → 16 个文件：`B-devlog-owner-decision.md`、`B-devlog-split-fix.md`、`B-neat-freak-fix.md`、`B-neat-freak.md`、`B-P0b-B1.md`~`B-P0b-B5.md`、`B-P1.md`~`B-P6.md`、`B-P1P2-e2e.md`。无任何易用性/usability 主题文件名。
- Grep `易用性|USABILITY|usability` path=`reviews/` → `No matches found`（文件内容亦零命中，排除内容型复核）。
- 附注：现有文件除批次复核（B-P*、B-P0b-B*）外还有 devlog/neat-freak/e2e 类复核，「均为批次复核」的概括不完全精确，但不影响核心断言（无易用性复核文件）成立。本文件落盘后此状态即被改变，属预期留痕。

## A5 (a) workflow_sla_tick 注册受 _is_job_enabled 门控（约 L612-L619）；(b) pi_executor_enabled 在 backend/api/ 零引用
结论: 成立（两点均成立）
命令与输出:
- (a) Grep `workflow_sla_tick` path=`backend/scheduler/scheduler.py` -C 4 → L609 `def _register_workflow_jobs(...)`；L612 `if _is_job_enabled("workflow_sla_tick"):`；L613-L619 `self.scheduler.add_job(jobs.workflow_sla_tick_job, ... id="workflow_sla_tick", ...)`——注册确受门控，行号与断言「约 L612-L619」一致。
- (b) Grep `pi_executor_enabled` path=`backend/api/` → `No matches found`（零命中）。交叉验证 pattern 有效性：Grep 同词 path=`backend/` → 6 处命中，均在 `backend/version.py:125`、`backend/config/__init__.py:135`、`backend/services/execution_runner/runner.py:219,221`、`backend/tests/test_execution_runner.py:40,54`——即该字符串真实存在于代码库，仅 `backend/api/` 目录无引用，排除拼写错误导致的假零命中。

## 总结
5 条成立 / 0 条不成立 / 0 条无法判定
