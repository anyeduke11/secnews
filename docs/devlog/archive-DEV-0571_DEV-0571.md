# DEV_LOG 归档：DEV-0571 ~ DEV-0571

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-21 07:57 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0571] 2026-12-16 · API 全量实测报告的二次审计与修订（独立复核落地，零生产代码改动）

- **时间**: 2026-12-16 10:37–11:05
- **类型**: 审计复核（对 DEV-0570 前批交付的 `docs/audit/API_FULLSWEEP_2026-12-16.md` 做二次审计；只改审计文档，零生产代码）
- **关联文件**: `docs/audit/API_FULLSWEEP_2026-12-16.md`（修订：§0 双口径、D4 计数、D3 机制、§4 补漏、新增 §6 复核记录）、`reviews/B-API-FULLSWEEP-RECHECK.md`（新，无上下文 reviewer 复核输出 125 行）
- **问题描述**: 首轮 API 全量实测报告（224 GET 实测、3×500 缺陷）交付后按 F5 门禁派独立 reviewer 复核。核心缺陷 D1（`backend/api/cache.py:36` 调不存在的 `list_cache.size()`）/ D2（`backend/api/security.py` get_entity 吞 `NotFoundException` 成 500）/ D3（`backend/services/federation_service.py:342` `title.lower()` 遇 int 500）经独立实测全部复现成立；但报告本身两处失守：① §0 数字求和 225≠224（3 条客户端编码误报既标"已排除"又计入分桶，双重计数）；② D4 反模式计数"全仓 9 处"不实——9 处全部在 `security.py` 单文件，backend 全域实为 **56 处 / 11 文件**（repository 45 + services 2），F9 改造面低估约 6 倍。
- **实现思路**: 派无上下文只读 reviewer（只给 token 接线 + 8 项断言清单 + 只读约束），逐条复算而非背书；本人再对 reviewer 的每条反检复验（其中"§4 漏 `/api/digests/latest`"一条经 results1.json 复核**证伪**——该路径有记录且 200，已如实记入 §4 注）。修订采用**双口径**呈现：请求层 224 次（模板归并后 206 个 GET operation）严格分桶 = 200:181 / 422:21 / 500:2 / 404:16 / status-0:4（超时 1 + 编码错 3），与证据文件逐行一致；缺陷层 = 3 个服务端 5xx（D3 系事后手工探针确证，不并入 224 分桶）。
- **核心变更**: D3 机制精确化——非 pyyaml 解析，是 `backend/services/knowledge_sync.py` 自研 `_coerce_scalar`（:90 定义、:147/:156 调用）对数字标量 `int()` 强转；本批补测 `q=zzzznotaword`→500、纯空格 q→200，证明**任何非空查询必挂**（与查询内容无关，初判只说中文是低估）；确证的吞 NotFound 站点收敛为 1 处（`attention_events_api.py:64` 系正确 re-raise，初版误计入 3 处）；wiki 文件数 5147→5156（时间漂移，"仅 1 例脏 title"断言经 reviewer 用仓库真源复算不变）。
- **测试验证**（实测，均 reviewer 复算 + 本方抽查双轨）:
  - openapi 口径 348 paths / 398 operations / get210+post145+put14+delete15+patch14 —— 双方一致
  - D1 连测 3/3 HTTP 500；`hasattr(list_cache,'size')=False`；`{**list_cache.stats()}` 展开正常（F1 可行）
  - D2 NOPE-9999→500（message 逐字吻合）/ CVE-2024-0001→200；行号 try:65→raise:69→except:71→raise:73 逐行命中
  - D3 双语义查询均 500；脏文件 frontmatter `title: 123`；全量 items 扫描非字符串 title 恰 1 例
  - D5：`test_feature_gates.py:139` 仅 `!=404` + 硬编码 3 路径；`backend/tests/` 全目录 `grep "cache/stats"` 零命中（路由级零覆盖）；collect-only = 5243
  - `grep -ro 'raise InternalException(f"' backend --include=*.py | wc -l` = **56**（11 文件），`backend/api/*.py` = 9（全在 security.py）
- **潜在风险**: ① F9 改造面从 9 处放大到 56 处，原 P2 工作量估算需按新口径重排；② 其余 55 处吞异常是否真吞业务异常未逐一动态验证，报告已标"潜在"而非"确证"；③ 本轮复核未跑全量 pytest（遵守只读约束，仅 collect-only），F5 全绿结论沿用 DEV-0570 批。
- **流程留痕**: 本报告是 AGENTS §2/§F5"实现与验证分离"的正例——初版自查虽已抓出 225≠224 但改错方向（"183"把复测并入分桶），独立复核才收敛到双口径；连续 2 次复核各有有效发现，未触发"3 次零问题失效"条款。
