# LLM 三通道主链（D18）+ 可审计评估基线 —— 复核汇总（2026-12-19）

> 对象：owner 指令「LLM 不降级」下的三云接入批次（DEV-0582）。复核按「实现与验证分离」执行：实现侧不自评 PASS，两视角无上下文只读 reviewer 分别复核路由/出站安全与测试/文档一致性，回改后二轮，再以第三轮只读复验收口。
> 结论用词限定：**成立 / 不成立 / 无法判定**。

## 1. 批次范围

- 三云 LLM 接入：Agnes（`agnes-3.0-flash` @ `https://api.agnes-ai.cn/v1`）、SenseNova（`https://token.sensenova.cn/v1`，多模型 + `thinking:{type:"disabled"}`）、七牛（`qiniu/conatus-free` @ `https://api.qnaigc.com/v1`）。
- 主链改为三云：`default_provider=agnes`，`fallback_order=[agnes, sensenova, qiniu, pi, ollama, qwen, openai]`，pi 降为兜底通道（保留 7 日豁免）。
- 可审计评估基线：`llm_provider_baseline` settings 键 + `scripts/llm_provider_baseline.py` CLI + 3 条 audit（无明文密钥），新凭据不受旧失败统计阻塞。
- 路由/出站安全回改：缺配置拒绝回落、scenario+显式 provider 模型配对、model 透传出站、evaluate 缓存键隔离、deep 权重含 pi、图像跟随 `route.provider`、统计失败 `degraded_unknown`、代理覆盖纳入 fallback、健康面板三态横幅。
- 文档/测试对齐：权威 PRD、v0.11.0 PRD 基线行、快照、对齐审计、DEV_LOG DEV-0582 与索引/归档。
- 范围外未动：真实上游未做压测；未注册降级模式（owner 签字项）；未重启活库 8000；历史 draft 文档不改。

## 2. 复核链与结论

| 轮次 | 视角/文件 | 时点结论 | 处置 |
|---|---|---|---|
| R1 | 路由与出站安全 `R1-路由与出站安全.md` | **不成立**（10 项可复现缺陷 + 1 项业务确认） | 回改：缺配置拒绝、gateway 收窄、scenario provider/model、model 透传、缓存键、deep 权重、基线复位、settings 失败语义、pi 文案、image provider；`/v1/v1` 与 `understand()` extras 登记观察池 |
| R1 | 测试与文档一致性 `R1-测试与文档一致性.md` | **不成立 / 部分成立**（10 项） | 回改：FR-2 无样本口径、`--status` 只读声明、PRD 数字/端点、快照精度、旧口径注释/测试名、覆盖缺口、env 隔离 |
| R2 | 路由与出站安全 `R2-路由与出站安全.md` | **不成立（部分闭合）**（6 项缺陷 + 3 项接受边界） | 回改：显式 provider 模型配对、image 跟随、基线只复位目标 provider、`stats_unavailable()`、代理覆盖 fallback、横幅三态；边界登记快照 §6.10 |
| R2 | 测试与文档一致性 `R2-测试与文档一致性.md` | **不成立（部分闭合）**（7 项 + 4 项覆盖缺口） | 回改：PRD 基线事实、快照 deep 权重/顺序/文案/时间戳、`_config` 跨测试污染、`SCENARIO_DEFAULT_MODEL[DEEP]`、旧口径清理、补 4 个覆盖测试 |
| R3 | 复验 `R3-复验.md` | **成立**（R2 全部闭环；4 项低级别残留已随即清理） | 清理：D3=b 文案、image 错误文案、degraded_mode reason、circuit_breaker 端点注释 |

R3 另列「无法判定」项（只读 reviewer 未外呼/未起服务）：外部上游网络探针与跨进程运行时基线复位。该两项由实现侧在隔离临时 DB 真实路径验证（见 §4），非 reviewer 结论。

## 3. 发现与处置终态

| 类别 | 终态 | 说明 |
|---|---|---|
| 路由/出站缺陷 | 成立（已修） | 缺配置跨厂商回落、gateway `openai_compatible` 缺 base_url、scenario/env/kv provider 固定、model 未透传、缓存键无 provider/model、deep_read pi 缀尾、基线全局复位误清、settings 失败 fail-open 未标注、代理判定忽略 fallback、健康横幅过度承诺、image 硬编码 provider |
| 文档/口径 | 成立（已修） | PRD 基线行、快照权重/顺序/文案/时间戳、v0.11 PRD、权威 PRD 与对齐审计数字、旧口径注释与测试名、`--status` 只读声明语义（快照注明） |
| 测试缺口 | 成立（已补） | qiniu env 映射、缓存键隔离、gateway chat/stream 缺 base_url、yaml 主机白名单反向校验、显式 provider 配对、image provider、代理 fallback、基线定向复位、`_config` 修复防跨测试污染 |
| 接受的设计边界 | 成立（登记） | env/kv 未知模型回落 sensenova（v0.7.4 兼容）；pi/anthropic evaluate `provider_unsupported`；未声明 sensenova legacy 映射；`type=openai` 回落官方端点；deep 尾部顺序刻意重排；`_auth_open_until` 不随基线复位；16 位指纹；`/v1/v1` 路径与 `understand()` extras（观察池） |
| 未证实 | 无法判定 | SenseNova 开放平台 SPA 文档正文（协议细节以 `/v1/models` 与实测为准）；外部多厂商稳定性未做压测 |

## 4. 实现侧实测证据（隔离临时 DB + 活库只读）

- 后端全量：**5296 passed / 5 skipped / 547.33s**（`/tmp/hotspot_pytest_full6_20261219.log`，EXIT 0，最终工作树态）。
- 前端：`tsc --noEmit` 0 错；`vitest run` **131 files / 942 tests passed**；`vite build` rc=0。
- 静态门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta.py --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs.py --check` OK（7/7 文档）。
- DEV_LOG：14 条（65,011 B）；索引 447 条（35,742 B）；归档 `docs/devlog/archive-DEV-0568_DEV-0568.md`。
- 隔离临时 DB 真实上游路径：score→agnes 750ms 8.5；gate_verdict→agnes 659ms `{"verdict":"keep","score":8}`；deep_read→sensenova-6.8-flash 577ms；evaluate_article 默认→agnes 1454ms ok=true；gate_detect→agnes 595ms 0.0；degraded_mode `active=false available=true usable=[agnes,sensenova] registered=null`。
- 活库只读 URI 核对（2026-12-19T01:31:16Z 基线）：基线 keys `[agnes, sensenova, qiniu]`；3 条 audit `llm_provider.baseline.set`（16 位指纹，无明文）；7 日窗口排除 agnes 871/871、sensenova 4/4、qiniu 0/0；基线后 0/0；pi 7d 1185/1185、24h 2/2；全历史 agnes 7285/5292、sensenova 5031/4082；`llm_usage_log` 总数 23672；无 `llm_degraded_mode` 键；8000 无监听。

## 5. 未完成（owner / 环境）

1. 活库服务重启：`python run.py` 后核对 `/api/observability/llm/health` 与真实 tick 走三云主链（8000 当前无监听）。
2. `register_llm_degraded.py --reason ... --basis ...` 签字：当前 `available=true / usable=[agnes, sensenova]`，不注册降级；是否留痕由 owner 决定。
3. SenseNova 图像模型：原 `sensenova-u1.5-lite` 不在当前 `/v1/models`（`sensenova-u1.6-lite` 为 image-only），图像通道需 owner 确认后切换（本批未改默认镜像模型）。
4. 三云共享池 429 频繁：观察池（限流/并发/重试参数待有真实流量后再定）。

## 6. 观察池（落点：`docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md` §6）

`/v1/v1` 图像路径拼接、`understand()` 未合并 `extra_request_body`、`_auth_open_until` 不随基线复位、`routing_writer` 最小 provider block 缺 extras、AIService 直调未用 semaphore、SenseNova 文档 SPA 正文未抓取、HTTP 级 scenario→AIService 联合用例。

## 结论

- **成立**：三轮回改后，路由/出站安全与测试/文档一致性两视角的 R2 发现全部闭环，R3 复验总体成立；终局全量门禁与隔离临时 DB 真实路径互证。
- **无法判定**：外部多厂商长时间稳定性（未压测）；SenseNova 文档正文（SPA 不可抓取）。
- **未完成**：见 §5（全部为 owner/环境项，不阻塞代码面收口）。