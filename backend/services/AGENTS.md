# backend/services — Agent Context

> **就近作用域**:此文件仅承载 `backend/services/` 子树进入时即时需要的约束。
> 跨项目路由、设计技能选择、根级命令、Feature Gates 总览见根 `AGENTS.md`。
> 架构数字(`149 services`)由 `scripts/generate_meta.py` AST 反推维护,不要手改。

## 子树身份

Python 3 服务编排层(149 services,`*_service.py` + `triggers/` 子目录)。
位于 `collectors/`(采集)与 `repository/`(数据访问)之上、`api/`(路由)之下,
**严禁反向依赖**(service → api 反向 import 会触发循环导入)。

| 子目录 | 角色 | 互斥命名 |
|--------|------|----------|
| 顶层 `*_service.py` | 业务编排服务 | 严禁 `<feature>.py`(无 `_service` 后缀)、严禁 `Service_<X>.py` 类前缀 |
| `triggers/` | Phase 14 状态机触发器,`t<N>_<from>_to_<to>.py` 命名 | 严禁混编普通 service 文件、严禁 `trigger_<X>.py` |
| `ai_hub/` | LLM 唯一入口(根 AGENTS.md 已声明权威性) | 禁止绕过 ai_hub 直接 import 各 provider SDK |

## 就近 Owner / 测试入口

- **Owner 模块**: 单服务改动后必须跑:
  ```bash
  python -m pytest backend/tests/ --tb=short -q -k <service_name>    # 单服务回归
  python -m pytest backend/tests/ --tb=short -q                      # 全量回归
  ```
- **新服务模板**: 复制同领域最近的服务文件(同 repo 表、同 scheduler job)
  → 改类名/函数名 → 在 `backend/api/__init__.py` 配 router(若是 HTTP 入口)
  或在 `backend/scheduler/jobs.py` 配 job(若是定时任务)。
- **Trigger 脚本**: `python -m backend.services.triggers.t1_raw_to_refine`
  等命令直接运行,不入 pytest;输出到 `processing/` 后由调度器消费。

## 进入此目录的硬约束

1. **依赖方向固定**: service 可 `import backend.repository.*`、
   `import backend.collectors.*`、`import backend.core.*`,**严禁**
   `import backend.api.*`(反向会触发循环导入,违反现有 `__init__.py` 的 lazy import 协议)。
   例外: repo→service lazy import 仅在 service 为纯函数模块(无 repo 依赖)时允许,
   首例 = hotspot_repo→auto_classifier (DEV-0229)。
2. **新服务必须在 `__init__.py` 显式登记或被 router/job 引用** — 否则
   `scripts/generate_meta.py` AST 扫描不到,但服务本身仍是死的;CI 不会拦,
   但 review 会拦。
3. **架构数字不要手改 `docs/ARCHITECTURE.md`** — 改完服务注册后必须:
   ```bash
   python scripts/generate_meta.py --fix      # 同步 docs/ARCHITECTURE.md + 各 AGENTS.md 数字声明
   python scripts/generate_meta.py --check    # CI 等价检查
   ```
4. **Feature Gate 服务(`mcp_*`/`tech_stack_*`/`security_graph_*`)**:
   函数入口必须 `if not is_extension_enabled("xxx"): return` 守卫,
   否则关闭后调度器 / router 404 后仍会执行。
5. **ai_hub 唯一性**: 所有 LLM 调用必须经过 `from backend.services.ai_hub import ...`,
   禁止直接 `import openai` / `import anthropic` / `import google.generativeai`。
   密钥来源 **env-only**(`llm_secrets` 表已随密钥域删除),fail-soft 不抛。

## §6.2 产品与技术原则 (v0.9.0 B-7 落地)

> 全文与论证见 `docs/audit/FULLSITE_AUDIT_2026-12-05.md` §6.2; 本节为该层硬约束速查, 改动违反即视为回归。

**产品五原则**: P1 诚实状态优先于更多功能 (错误 ≠ 空态, 降级声明原因, `ok:true` 必有结果) · P2 一个概念一个名字一个口径 (跨页数字走统计口径注册表, 同屏不出现两个「今日」) · P3 以对象做导航 (一级菜单挂情报/知识/行动/回执, 每路由至少一持久入口) · P4 自动化每一环留人工闸与审计面 (确认/发布/执行默认有闸, 状态可见可数) · P5 先全文、后摘要、再知识 (内容完整性分级是 AI 链路前置)。

**技术六原则**: T1 规则写成守卫测试, 不写在文档里 · T2 调度与请求循环隔离 (`to_thread` / 逐 job 超时 / 失败落账 + 启动对账) · T3 出站统一出口 + 引擎降权 + 默认鉴权 · T4 数据模型以 URL 为主键 (去重入库, 保留策略声明即执行且可观测) · T5 CI 是唯一验收环境 (测试零出网含子进程, e2e 用临时数据根) · T6 指令文件单一源 (`AGENTS.md` ≤40 行核心 + 历史外移, `CLAUDE.md` 由其生成, 数字纳入 `generate_meta` 门禁)。

## 命名约定互斥速查

| 类别 | 唯一合法形态 | 禁止形态 |
|------|-------------|----------|
| 普通业务服务 | `<domain>_service.py` | `<domain>.py`、`Service_<X>.py`、`<feature>Service.py`(驼峰) |
| 触发器(仅 triggers/) | `t<N>_<from>_to_<to>.py`(N 是 1-5 数字) | `trigger_<X>.py`、`t<X>_<from>_to_<to>.py`(无数字) |
| 测试文件 | `backend/tests/test_<service_name>.py` | `test_<X>.py` 散落其他目录 |