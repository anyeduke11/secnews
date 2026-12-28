# DEV_LOG 归档：DEV-0595 ~ DEV-0595

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-28 14:39 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0595] 2026-12-24 · P0 时间炸弹扫尾：intel gate 测试残留固定日期字面量清零（零断言改动）

- **时间**: 2026-12-24
- **类型**: 测试健壮性（P0「顺手扫同类窗口/日期断言」的收尾项；前序 DEV-0570 已修三条窗口/租约/积压用例）
- **关联模块**: `tests:intel_gate`, `docs:timebomb-scan`
- **关联文件**: `backend/tests/test_intel_gate_service.py`、`reviews/dispatch/P0_TIMEBOMB_SCAN_2026-12-16.md`（扫描结论）
- **问题描述**: DEV-0570 修完三条**会随墙钟过期**的用例后，同文件仍留两处 `'2026-12-08T00:00:00+00:00'` 字面量（`test_save_gate_hides_on_reject_but_not_unhide_on_allow`、`test_reset_item_clears_semantic_flags` 的 hotspots 预置行）。这两处当前**不参与 now 比较**（断言只看 `is_hidden` 与 `quality_flags`），所以不会变红；但同文件混用「相对 now」与「固定日期」两种写法，后续若有人给这两条用例加时间断言，就会重演 DEV-0570 的时间炸弹。扫描报告 §四 已把「同文件残留」列为可选统一项。
- **实现思路**: 只换时间来源，不碰断言意图与断言值 —— 复用同文件已有的 `_now_iso(minutes_ago)`（DEV-0565「锚定今日时刻」手法）；两条用例均取 `_now_iso(60)`（1 小时前，与同文件其它用例一致），SQL 改为参数绑定而非内联字面量。
- **核心变更**:
  - `test_save_gate_hides_on_reject_but_not_unhide_on_allow`: 插入语句的 `published_at` / `fetched_at` 改 `?,?` + `(_now_iso(60), _now_iso(60))`。
  - `test_reset_item_clears_semantic_flags`: 同上两列改绑定参数，`quality_flags` 仍在第三位绑定，参数顺序 `(_now_iso(60), _now_iso(60), json.dumps([...]))`。
  - 文件内 `2026-12-` 字面量归零（`grep -c` = 0）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_intel_gate_service.py -q` → **16 passed**（修前 16 passed，修后 16 passed，断言强度不变）。
  - `.venv/bin/ruff check backend/tests/test_intel_gate_service.py` → All checks passed。
  - `grep -n "2026-12-0" backend/tests/test_intel_gate_service.py` → 无输出。
- **潜在风险**: ① 两处字面量本就不是时间炸弹，本次属**预防性统一**，收益是消除同文件双写法；② 若未来该文件引入「固定时钟」测试策略（`freezegun` 等），相对 now 的写法需与冻结时钟对齐，届时统一改 helper 即可；③ 其余 50+ 处硬编码日期经 `P0_TIMEBOMB_SCAN_2026-12-16.md` 逐条判读均不参与 now 比较，本轮不动。
