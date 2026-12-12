# HANDOFF

## 交接：v0.11.0 B5 中段（FR-10/11/13 完成）→ 余 FR-12/14/18 @ 2026-12-13 09:20

1. **本会话做了什么**：B5 三个 FR 收口到工作树——FR-10 TLP 分级实化（网关服务端三级判定 resolve_level + tlp_source 审计 + 拒发留痕，commit6 527b6d89）；FR-11 旁路收敛 D13=b（llm_pi_service 等效检查同判定源 + BYPASS_EXEMPTION 豁免登记 + AST 守卫，commit7 8565b662，**CI @8565b662 success**）；FR-13 学习回路（ReviewMode 埋点 + `GET /api/attention/learning-loop` 单端点聚合 + LearningLoopPanel 三态挂 /knowledge + 四目录处置登记 100%，待 commit8）。
2. **未完成 / 剩余**：① B5 余 FR-12（多角色，建议 advice 角色）/FR-14（工程债：63 立即 pass/迁移 down/dead_letters 319/semantic_filter 20.6%）/FR-18（定价素材+MCP 卡，owner 参与面）② B5 收口后双/三 reviewer 复核链（同 B4 流程）③ FR-16 keygen+自签发（12-27 trial 到期硬步骤，B6）④ 生产观察项：FR-7 真实 adoption ≥3、FR-13 attention_events>0 且 14 天增长（活库现 0 行，埋点已接线）⑤ 待 owner：register_llm_degraded 签字、id=716 告警处置、干净机走查。
3. **下一步第一步（唯一、可直接执行）**：commit8（FR-13 组 11 文件：埋点 2 + 面板 3 + api/首页 4 + 后端 2 + 文档）→ push → 盯 CI → 开 FR-12：先读 `agent_engine/skills.py` 与 session-keys 角色面，把 intel 之外 ≥1 角色（advice）+ 3 闲置 skill 消费 ≥1 的接线点列成改动清单再动手。
4. **当前门禁数字**：后端 **5,201 passed / 5 skipped** · 前端 **927** / tsc 0 / build ✓ · 引擎 91 不变 · meta OK（jobs 58 / routers 85 / core 75 / services 154 / 迁移至 160）· drill 4/4+6/6 · DEV_LOG 14 条/60KB（DEV-0554~0558 在册）。
5. **已知坑**：路由存在性用 `app.openapi()["paths"]`；`gh run watch` exit 0 也可能 failure（必查 `--json conclusion`）；全量 pytest 期间勿改测试文件；pre-commit 要求数字与代码同 commit 全 staged；**钉值/过滤样例必须取自产生器实际输出形态**；**FR 问题描述里的快照数字实施当日必须复跑**（FR-13 实测推翻「summaries 停 W44/feed 停 11 月」）；后台 bash 相对路径按 frontend/ 起始——用 `cd <abs> &&` 或绝对路径。
