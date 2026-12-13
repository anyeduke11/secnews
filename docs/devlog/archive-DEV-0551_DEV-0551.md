# DEV_LOG 归档：DEV-0551 ~ DEV-0551

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 09:21 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0551] 2026-12-13 · v0.11.0 B4 FR-16 许可与试用机制（Ed25519 离线激活 + 付费面锁定）

- **时间**: 2026-12-13 03:10–04:05
- **类型**: 功能实现（v0.11.0 B4 第一 FR，D11=a / D12=a+b 落地）
- **关联文件**: 新建 `backend/license/{__init__,license_service,gate}.py`、`backend/api/license_api.py`、`scripts/license_issue.py`、`backend/tests/test_fr16_license.py`、`frontend/src/api/license.ts`、`frontend/src/components/settings/LicenseCard.{tsx,test.tsx}`；改 `backend/main.py`（中间件+MCP 装配）、`backend/api/_registry_extensions.py`、`backend/core/routers.py`、`backend/requirements.txt`、`frontend/src/components/settings/SettingsPage.tsx`
- **问题描述**: 付费产品收费载体缺失（PRD FR-16）——无许可状态、无试用口径、过期后「行」域无锁定。
- **实现思路**:
  - 状态存储用 settings KV 单键 `license.v1`（先例 llm_degraded_mode：运行时可变状态不建新表不占迁移号；亦避免与 feature_gates.toml「开关」语义混淆）。命名显式避开 FR-3 的 `advice_trial_tier`（语义无关）。
  - 三态机: trial（首启懒起算 14 天全功能）/ active（Ed25519 验签 + 机器绑定 + 有效期）/ expired（试用尽且无有效 license、license 过期、或**时钟回拨超 300s 宽限**且无有效 license）。回拨口径：不猜哪边时钟真——无 license 用户锁付费面并提示校准（reason=clock_rollback 可解释）；持有效 license 者不受回拨误伤（签发链为准）。
  - 付费面锁定 = 中间件单点（非散布 21 个 handler）: `LicenseGateMiddleware` 锁表与 PRODUCT_DESIGN §6.3 切分表逐行对齐（cases/actions/runs/agents/agent-engine/mcp 写方法 + alerts POST=ack），GET 全免、「研判域」写面（intel/advice confirm）按免费层放行——口径注记进 gate.py 头注释，FR-18 定价页素材须与此一致。402 + 统一错误 envelope（code/retryable/trace_id/version + locked_domain/reason）。
  - 中间件顺序: add 在 TokenAuth 之前（Starlette 后加者在外）→ 许可判定位于 Host/token 守卫**内侧**，未认证探不到状态；`HOTSPOT_LICENSE_ENFORCE=0` 逃生阀（token 三态先例）。
  - MCP 锁定在**装配层**: lifespan expired → 不挂 /mcp/sse（外部 agent 404 不崩溃）+ 日志明示 withheld；/api/mcp 写面同锁表覆盖。
  - 机器指纹: ioreg IOPlatformUUID → /etc/machine-id → 弱兜底（warning 落日志），首次计算固化 settings（换机需重新申请激活码，「君子锁」强度 D11=a 已认）。
  - 签发链: `scripts/license_issue.py keygen|issue`，私钥 `~/.hotspot-license/ed25519.pem`（0600，**永不入库**——PRD 红线）；仓库内 `PUBLIC_KEY_B64` 当前为**空占位**（activate 显式报「公钥未配置」不静默放行），owner 发布前 keygen 后替换常量并入 B6 发布清单。
  - cryptography 此前仅传递依赖进 lock（crypto.py 已在隐式 import，干净机 install 有 ImportError 风险，R2 调研风险④）→ requirements.txt 显式声明。
  - 前端: `/api/license` 客户端 + LicenseCard 挂 设置→个人画像（OnboardingReplayCard 后，真实分区实证）——三态徽标/倒计时/机器指纹一键复制/激活码输入；state 形状校验（非法响应走错误态不猜徽标）。
- **核心变更**: 新许可包 + 2 端点（core 白名单 +1，routers 84→85）+ gate 中间件挂载 + MCP 装配判定 + 签发 CLI + 许可卡。
- **测试验证**（实测）: `test_fr16_license.py` → **20 passed**（三态/验签 4 拒因/回拨 3/gate 402+免费域直通+逃生阀/锁表钉值/生产装配/P95 均 200 次 <100ms/CLI 签发契约——fixture 与脚本各写各的漂移由末例抓出：keygen 写 PKCS8 PEM 而 issue 曾按 raw seed 读，`load_pem_private_key` 修正 + 签发→验签→激活 E2E 实测 blob 302B/tampered 拒）；LicenseCard.test → **6 passed**；结构守卫 layering/cycle/api_layer/large_file → 17 passed；settings 组 25 files/121 passed；前端全量 **918 passed** · `tsc --noEmit` **0 错**；后端全量 **5,181 passed / 5 skipped**（461.94s，终局轮；5,146 基线 + fr16 20 用例，与首轮 5,166@19 用例算术链吻合）；`generate_meta --check` OK（routers 85/core 75）。
- **潜在风险**: ① 活库首启即起算 trial（今天 12-13 起算 → **12-27 到期**），owner 须在到期前 keygen+自签发激活，否则行链 API 被自家锁——已列 B6 发布清单硬步骤；② 试用起算点为「后端进程首次读许可状态」，非 DMG 首装——单机自用口径可接受，定价页文案勿写成「装机起算」；③ 删库重装重置 trial（settings KV 与 DB 同生命周期）——「君子锁」已认，FR-18 宣传口径须一致；④ PUBLIC_KEY_B64 空占位期间 activate 恒拒——发布前替换是收口门槛；⑤ MCP stdio 入口（mcp_stdio_main）不经主 app lifespan，锁定仅覆盖 SSE 挂载面——stdio 直启属开发者路径，登记观察池。
