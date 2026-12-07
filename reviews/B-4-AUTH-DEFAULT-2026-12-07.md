# B-4 复核报告 — 鉴权默认态全量落地（DEV-0518）

- **复核时间**：2026-12-07
- **复核人**：无上下文独立只读 reviewer（B-4 收口门禁）
- **复核范围**：v0.9.0 B-4「token 三态 / 凭据双通道 / 来源守卫 / 装配 / 凭据链 / 验收测试 / 文档 / 红线」八项声称（C1~C8）
- **纪律**：只凭仓库文件原文 + 自跑命令下结论；未修改任何既有文件；唯一写操作为本报告
- **结论口径**：成立 / 不成立（附复现命令 + 实际输出）/ 无法判定（附缺口）

---

## 逐项结论

### C1 — token 三态 `resolve_api_token()`：**成立**

证据 [backend/api/token_auth_middleware.py](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L81-86)：

```python
def resolve_api_token() -> str:
    raw = os.environ.get(API_TOKEN_ENV)   # API_TOKEN_ENV = "HOTSPOT_API_TOKEN"
    if raw is None:                        # 未设置 → 默认启用态
        return _persisted_default_token()
    return raw.strip()                     # 显式 "" → ""（关闭态）；非空 → 设定值
```

- env 显式空串：`os.environ.get` 返回 `""`（非 None）→ `raw.strip()` = `""` → `dispatch` 中 `if not expected: return await call_next(...)`（[L126-127](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L126-127)）直通。三态中的「关闭态」语义与「未设置」严格区分（None vs `""`），符合声称。
- 默认启用落盘：[_persisted_default_token L51-78](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L51-78) — `secrets.token_urlsafe(32)` 生成；读 `config.data_dir / "api_token"`（[L32](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L32)）；缺失时 `os.open(path, O_WRONLY|O_CREAT|O_TRUNC, 0o600)` 落盘（[L66](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L66)）；异常 fail-soft 不落盘仅日志；`_cached_default_token` 进程内缓存（[L55-56, L77](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L55-56)）。
- 被守卫测试独立复算：`TestTokenTriState` 三条用例（0600 权限位断言 / 落盘值幂等 / 存储值复用 / 端到端默认态 401→放行）均通过（见 C6 输出）。

### C2 — 凭据双通道 + `compare_digest`：**成立**

- 头优先 / Bearer 回退：[_supplied_token L108-121](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L108-121) — 先取 `X-Hotspot-Token`，为空再匹配 `Authorization` 的 `bearer ` 前缀（大小写不敏感）。`TestCredentialExtraction` 四条（优先级 / 回退 / 大小写 / 忽略 Basic）通过。
- 防时序：[L132-134](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L132-134) `secrets.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))`，不匹配即 401。

### C3 — RequestGuardMiddleware 四项守卫：**成立**

[backend/api/request_guard_middleware.py](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py)：

1. **Host → 400**（[L92-94](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L92-94)）：`trusted_hosts()` = `{"127.0.0.1","localhost","::1"}`（[L35](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L35)）∪ `HOTSPOT_TRUSTED_HOSTS`（逗号解析、小写化，[L43-48](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L43-48)），非可信 → `_reject(400)`。
2. **Origin/Sec-Fetch-Site → 403**（[L99-104](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L99-104)）：仅非安全方法（[L96](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L96) 放行 GET/HEAD/OPTIONS）；带 Origin 且 hostname ∉ 可信 → 403；无 Origin 但 `sec-fetch-site: cross-site` → 403。
3. **表单 Content-Type → 415**（[L106-109](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L106-109)）：`_has_body` 且 CT ∈ `{x-www-form-urlencoded, multipart/form-data, text/plain}`（[L39-40](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L39-40)）→ 415。
4. **三态门控**（[L87-89](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L87-89)）：`if not resolve_api_token(): return await call_next(...)` — 显式关闭态整体直通，与 §8 回滚口径一致，`test_explicit_empty_full_passthrough` 复算通过（非回环 Host + 表单 CT + 无凭据 → 直达路由 404）。

> 备注（非缺陷）：[L93](file:///Users/duke/Documents/hotspot/backend/api/request_guard_middleware.py#L93) 为 `if host and host not in trusted`，Host 头缺失时跳过检查。HTTP/1.1 强制携带 Host、真实客户端恒有，DNS rebinding 防护目标不受影响，可接受。

### C4 — 装配顺序（RequestGuard 先于 TokenAuth）：**成立**

[backend/main.py L431-441](file:///Users/duke/Documents/hotspot/backend/main.py#L431-441)：注册顺序 CORSMiddleware(L417) → TraceID(L431) → GZip(L434) → **TokenAuth(L438)** → **RequestGuard(L441)**。Starlette `add_middleware` 语义为「后注册 = 更外层 = 先执行」，故最外层序列 security_headers(L461) → **RequestGuard → TokenAuth** → …。

- 实证：`TestCrossBoundaryMatrix` 中「跨站 Origin 写 / Sec-Fetch-Site / 表单 CT」均**带合法 token**（`auth()`），结果却是 403/415 而非 401（[test L105-117](file:///Users/duke/Documents/hotspot/backend/tests/test_b4_auth_default.py#L105-117)，注释「带合法 token 也先拒」）→ 证明 RequestGuard 在 TokenAuth 之前执行。44 用例全绿佐证。
- re-export 壳：[middleware.py L144-150](file:///Users/duke/Documents/hotspot/backend/api/middleware.py#L144-150) 将 `TokenAuthMiddleware` 从 `token_auth_middleware` 重导出，main.py 经壳导入（[L31](file:///Users/duke/Documents/hotspot/backend/main.py#L31)）；RequestGuard 直接 `from backend.api.request_guard_middleware`（[L32](file:///Users/duke/Documents/hotspot/backend/main.py#L32)）。

### C5 — 凭据链接通（逐文件）：**成立**

| 子项 | 文件:行 | 证据 | 结论 |
|------|---------|------|------|
| a supervisor 注入 | [supervisor.py L58-60](file:///Users/duke/Documents/hotspot/backend/agent_engine/supervisor.py#L58-60) | `env["HOTSPOT_API_TOKEN"] = resolve_api_token()`（注释：显式空串也写入，关闭态下子进程同样不带凭据，不断链） | 成立 |
| b agentdir 两态 | [agentdir.py L38-45](file:///Users/duke/Documents/hotspot/backend/agent_engine/agentdir.py#L38-45) | `_gateway_api_key()` = `resolve_api_token() or API_KEY_PLACEHOLDER`；`apiKey` 注入 [L119](file:///Users/duke/Documents/hotspot/backend/agent_engine/agentdir.py#L119)；启用态=真 token / 关闭态=占位符（与 gateway.py sha256(key\|secret) 契约一致） | 成立 |
| c builtin_fetch Bearer | [builtins.ts L181](file:///Users/duke/Documents/hotspot/agent-engine/src/builtins.ts#L181) | `...(options.token ? { authorization: \`Bearer ${options.token}\` } : {})`（fetch 调用 [L179](file:///Users/duke/Documents/hotspot/agent-engine/src/builtins.ts#L179)） | 成立 |
| d vite dev 代理 | [vite.config.ts L52-58](file:///Users/duke/Documents/hotspot/frontend/vite.config.ts#L52-58) | `proxy.on('proxyReq', … req.setHeader('x-hotspot-token', …))`，token 取 env 或读 `backend/data/api_token`；代理覆盖 `/api` 前缀含 `/api/events`（SSE/EventSource 无法自带头，由代理注入，[L51 注释](file:///Users/duke/Documents/hotspot/frontend/vite.config.ts#L51)） | 成立 |
| e desktop 携带 | [main.js L116-129, L295-296](file:///Users/duke/Documents/hotspot/desktop/main.js#L116-129) | `apiToken()` 解析 env/文件；反代注入 `headers['x-hotspot-token']`；后端子进程 env 注入 [L167](file:///Users/duke/Documents/hotspot/desktop/main.js#L167)；`node --check desktop/main.js` rc=0 | 成立 |
| f scripts helper | [api_token.py](file:///Users/duke/Documents/hotspot/scripts/common/api_token.py) | `resolve_api_token()` + `auth_headers()` 双通道头；被 **16 个** 运维/压测脚本 `from common.api_token import auth_headers` 消费（check_endpoints / drill_v0810_t3 / drill_v0811_t3 / quick_perf* / t085_* / loadtest/* / chaostest/* / soaktest/soak_24h 等） | 成立 |
| g verify_phase13 | [verify_phase13.py L9-13](file:///Users/duke/Documents/hotspot/backend/scripts/verify_phase13.py#L9-13) | 读 env 或 `backend/data/api_token`，构造 `{"X-Hotspot-Token": _TOKEN}` | 成立 |

### C6 — 验收测试与口径：**成立**

```
$ .venv/bin/python3 -m pytest backend/tests/test_b4_auth_default.py backend/tests/test_p0_security.py -q
44 passed, 1 warning in 5.58s

$ .venv/bin/python3 -m pytest backend/tests/test_alert_channels.py -q -k mask
1 passed, 22 deselected, 1 warning in 0.71s
```

三条验收口径（源自 [FULLSITE_AUDIT_2026-12-05 L333 §5 卡1](file:///Users/duke/Documents/hotspot/docs/audit/FULLSITE_AUDIT_2026-12-05.md)，测试 docstring L3-6 引用）逐条对齐：

- **① 未带凭据写请求全拒且不回显 token**：[TestNoCredentialWrites L57-82](file:///Users/duke/Documents/hotspot/backend/tests/test_b4_auth_default.py#L57-82) — 6 个 post/put/patch/delete 多路径目标，逐条 `assert status==401` 且 `assert TOKEN not in r.text`。
- **② 越界用例 ≥12 全拒**：[TestCrossBoundaryMatrix L90-132](file:///Users/duke/Documents/hotspot/backend/tests/test_b4_auth_default.py#L90-132) — 矩阵 15 例（401×10 / 403×2 / 415×3）+ 独立 Host 400 1 例，`assert len(cases) >= 12`，每例断言预期码 + `TOKEN not in r.text`。矩阵覆盖 401/403/415/400 四类。
- **③ 告警/凭据回传面无 token 命中**：上述各拒绝断言附带 token 不回显检查；另 `test_alert_channels.py -k mask` 告警响应掩码用例通过（1 passed）。
- **conftest 基线**：[conftest.py L86](file:///Users/duke/Documents/hotspot/backend/tests/conftest.py#L86) `os.environ["HOTSPOT_API_TOKEN"] = ""`，位于 [L181](file:///Users/duke/Documents/hotspot/backend/tests/conftest.py#L181) `_ENV_SNAPSHOT = {k:v for …}` **之前**，per-test env 复原（L242-244）保留该基线，保护存量用例直通（C1 关闭态）。

### C7 — 文档：**成立**

[docs/RUNBOOK.md L41-78](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L41-78)「API Token 鉴权（v0.9.0 B-4，DEV-0518）」章：
- 三态表（[L46-50](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L46-50)）：未设置 / 显式非空 / 显式 `""` 三行齐备；
- 双通道（[L52-53](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L52-53)）；
- LAN 追加 `HOTSPOT_TRUSTED_HOSTS`（[L70-76](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L70-76)）；
- 回滚（[L78](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L78)）：`HOTSPOT_API_TOKEN="" python run.py` 即回 B-4 前行为；
- 另附手工 curl 取 token 示例（[L60-68](file:///Users/duke/Documents/hotspot/docs/RUNBOOK.md#L60-68)）。

### C8 — 红线（净增端点 0 / routers 87）：**成立**

```
$ python scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 56, "collectors": 19, "routers": 87, "services": 149, "core_routers": 76, "migrations": 150, "mcp_tools": 21})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
```

- routers 计数持平 **87**，--check 通过。
- 两个中间件均为纯 `BaseHTTPMiddleware`，全文（token_auth 168 行 / request_guard 119 行）无 `@router.*` / `app.get/post/api_route` 端点定义 → CR-1 净增 0 端点。

---

## 发现项分级

- **Blocker**：无。
- **Major**：无。
- **Minor（建议，不阻断收口）**：
  1. **冷启动首请求 token 生成存在窄并发窗口**——`_persisted_default_token()`（[token_auth_middleware.py L55-77](file:///Users/duke/Documents/hotspot/backend/api/token_auth_middleware.py#L55-77)）的「缓存判空 → 生成 → 落盘 → 回填全局」非原子；BaseHTTPMiddleware 在 threadpool 执行，**全新安装 + api_token 文件不存在 + 首批并发请求**（如首屏多条并行 `/api` GET）时，两线程可能各自生成不同 token、`O_TRUNC` 互相覆盖，导致进程内缓存值与文件最终值短暂不一致（外部读文件方/子进程拿到后端不认的 token）。重启后文件已存在、走 `stored` 分支即自愈。仓库内 `resolve_api_token` 仅在请求期与 spawn/build 期被调（main.py 无启动预热）。**建议**：lifespan startup 预热一次 `resolve_api_token()`，或对生成分支加 `threading.Lock` + 原子落盘（`os.replace` 临时文件）。鉴于单机 WORKERS=1、单用户回环、自愈特性，定级 Minor。

---

## 总判定

**批次可收口。** C1~C8 八项声称全部「成立」，证据链完整（源码行引用 + 44/1 用例全绿 + generate_meta --check 通过 + node --check rc=0）。无 Blocker / Major；1 项 Minor 为冷启动并发窗口的加固建议，不影响验收口径达成，可择期处理。
