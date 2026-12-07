# DEV_LOG 归档：DEV-0477 ~ DEV-0477

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:03 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0477] 挂账测试撑活模块裁决批（oauth_provider 删 / source_pipeline 删 / todo_repo 留）

- **时间**: 2026-12-03
- **类型**: 孤儿清理批延续（DEV-0476 F5 挂账的 owner 裁决落地）；无功能改动、无版本 bump
- **触发**: owner 指令「先裁决挂账的测试模块清理问题」。
- **三件裁决**:
  1. **`backend/services/oauth_provider.py` → 删**。依据三重：① 密钥域 2026-11-19 退役**漏删本体**——`/oauth-callback` 路由同批已删（`nav4_shell.test.tsx:346` 明文记录），provider 是残留；② 生产零 import（仅 conftest autouse mock + test_pipeline_p1_fix 两个源码契约用例撑活）；③ 与 CLAUDE.md 核心设计决策「Single-user: no multi-user auth」矛盾，v0.9.0 PRD 零提及 OAuth。〔修正 DEV-0476 期间判断链：子代理初判「sync 残留」→ 主会话首复算「活跃不删」→ F5 复算「仅测试消费者」→ 本批终判「域退役漏删，删」〕
  2. **`backend/services/source_pipeline.py` → 删**。v1.0 T06 上层并行管道，docstring 自述「不动现有 source_scheduler_service / collection_service; 调用方任选」= 刻意未接线、从未有生产调用方；v0.9.0 权威 PRD 与 docs/v0.9.0/ 零提及（T06 语境随 F0~F5 作废失效）；与 dsh / 四域物理删除先例一致。
  3. **`backend/repository/todo_repo.py` → 留**。R-13 为 owner 显式裁决「repo/表保留, 仅 router 退场」（core/routers.py:37），无新事实不推翻既有裁决；test_todos_repo.py 是其合法契约消费者。
- **删除文件 5**: `oauth_provider.py` · `source_pipeline.py` · `test_source_pipeline.py` · `test_c05_collection_to_source_pipeline.py` · `test_c05_pipeline_watermark.py`（后四件 = source_pipeline 专属测试链）。
- **联动编辑 4 处**: `conftest.py` 删 `_oauth_provider_mock` autouse fixture · `test_pipeline_p1_fix.py` 删 TestP18SessionContextManager 整类（仅 2 oauth 用例, DSHClient 用例早已随 dsh 退役消失）+ docstring P1.8 行 · `settings_service.py` `_ALLOWED_PREFIXES` 删 `secrets.oauth_allowlist` 精确键（oauth 删后该键写入自然 fail-loud, 符合 namespace 契约本意）· `test_settings_service.py` 删对应放行用例 ×1 + docstring 两处。
- **验证（2026-12-03）**: 后端全量 `pytest backend/tests/` → **4875 passed / 5 skipped**（5 为既有环境性 skip）；`import backend.main` OK；`generate_meta --fix/--check` OK（**services 146→144**）；全仓 grep oauth/source_pipeline 零残留引用（test_credential_egress_guard 注释与 agent_engine 的 pi provider 配置字段 `oauth` 为无关域, 保留）。
- **F5 独立复核（`reviews/DEV-0477.md`，裁决执行审计视角）**: 7 项 = 5 成立 / 1 部分成立 / 1 基本成立，**0 阻断，允许收口**。主会话复算：① 被删 c05 文件含 2 条 aggregator R03 **负向守卫**（断言 aggregator.py 不存在）复算属实 → 该守卫绑定 v1.0 C05「SourcePipeline 是新采集路径」语境，source_pipeline 已判删、aggregator 域已退役，守卫语义整体失效，**接受覆盖丢失**（不移植，fail-loud 记录于此）；② CHANGELOG DEV-0476 段旧措辞「实为活跃模块」与终判矛盾 → **已回改**为判断链四段式表述；③ code-wiki 两行「漂移」复算**驳回本批修复**——`docs/code-wiki/02-backend.md` 头部明文声明「基准: v0.7.x」= 版本化历史快照而非现行真源，部分修改反而破坏快照自洽；整体鲜度挂账后续文档整洁批。
- **关联文件**: `backend/services/{oauth_provider,source_pipeline}.py`(删) · `backend/tests/{test_source_pipeline,test_c05_collection_to_source_pipeline,test_c05_pipeline_watermark}.py`(删) · `backend/tests/conftest.py` · `backend/tests/test_pipeline_p1_fix.py` · `backend/services/settings_service.py` · `backend/tests/test_settings_service.py`
