"""FastAPI app — Phase 4: lifespan + middleware + router 注册 + uvicorn 入口。

业务逻辑全部下沉到 :mod:`backend.api` 和 :mod:`backend.services`。

Phase 5: 启动耗时打 ``startup_complete`` 事件。
Phase 7: 集成 MCP server (Option A) — 启动时 seeding 9 tool 元数据,
         挂载 /mcp/sse SSE 端点, stdio 由 backend.mcp_stdio_main 启动。
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from backend.api import register_routers
from backend.api.mcp_config import (
    build_mcp_server,
    is_mcp_enabled,
    mcp_tool_registry_seed,
    mount_sse_endpoint,
)
from backend.api.middleware import TokenAuthMiddleware, TraceIDMiddleware
from backend.api.request_guard_middleware import RequestGuardMiddleware
from backend.cache import invalidate as cache_invalidate
from backend.cache import warmup
from backend.config import config
from backend.exceptions import register_exception_handlers
from backend.license.gate import LicenseGateMiddleware
from backend.logging_config import logger
from backend.logging_config import setup as setup_logging
from backend.observability import log_event, set_start_time
from backend.repository.db import close_db, init_db
from backend.scheduler.jobs import set_service
from backend.scheduler.scheduler import HotspotScheduler, get_scheduler
from backend.services.collection_service import CollectionService
from backend.services.export_service import rebuild_export_cache
from backend.version import APP_VERSION

log = logging.getLogger("hotspot.main")


def _apply_persisted_refresh_interval() -> None:
    """cadence 修正批: 启动时回读 settings 表持久化的采集间隔。

    POST /api/settings/refresh-interval 此前只改内存 config, 重启即回默认;
    现在该 API 同步写 ``collection.refresh_interval_seconds``, 此处在
    scheduler 构造前应用, 让前端改的间隔重启后仍生效。env 优先级不变
    (pydantic Settings 先读 env, 此处只是把持久值覆盖到同一起点)。
    读取失败静默走 config 默认 (settings 表缺失/损坏不阻断启动)。
    """
    try:
        from backend.repository.settings_repo import SettingsRepository

        persisted = SettingsRepository().get("collection.refresh_interval_seconds")
        if isinstance(persisted, int) and 60 <= persisted <= 86400:
            from backend.config import config

            config.collect_interval_seconds = persisted
            log.info(
                "refresh interval restored from settings: {}s", persisted
            )
    except Exception as e:  # pragma: no cover
        log.warning(f"persisted refresh interval restore failed (ignored): {e}")


def _apply_persisted_feature_flags() -> None:
    """设置重构 P2: 回读 API 写入的 feature flag 持久值, 覆盖 config 单例。

    settings kv ``feature.<name>`` ↔ ``config.feature_<name>`` 一一对应;
    仅覆盖显式写入过的 key (kv 存在才 setattr), 读取失败静默走默认。

    已知取舍: kv 回读会覆盖 env ``HOTSPOT_FEATURE_MCP`` — 与 feature_gates
    env>TOML 惯例相反 (kv 是 UI toggle 的持久层, 优先级高于 env 才能保证
    重启不丢)。勿与 extensions gate (feature_gates.toml) 的 env 语义混淆。
    """
    try:
        from backend.repository.settings_repo import SettingsRepository

        repo = SettingsRepository()
        for key, value in repo.list_all().items():
            if key.startswith("feature.") and isinstance(value, bool):
                attr = f"feature_{key.removeprefix('feature.')}"
                if hasattr(config, attr):
                    setattr(config, attr, value)
                    log.info("feature flag restored: {}={}", key, value)
    except Exception as e:  # pragma: no cover
        log.warning(f"persisted feature flags restore failed (ignored): {e}")


async def _run_startup(app: FastAPI) -> None:
    """启动半程: log → db → cache + export → scheduler → watchdog → catchup。

    可 raise 的裸调用 (init_db / version-check strict / warmup / sched.start)
    中断即启动失败 — 由 lifespan 包装器 (DEV-0309 R15) 捕获并尽力驱动
    关闭链。T17 E2E-10: 启动时校验 in-flight skill_runs.version 与 BUILTIN
    当前 version, 不一致仅 warning (T19 全量收口前容忍 in-flight 旧版本)。
    """
    boot_start = time.time()
    set_start_time(boot_start)
    setup_logging()
    # D-3: async 内同步 sqlite → to_thread
    await asyncio.to_thread(init_db)
    warmup()
    try:
        rebuild_export_cache()
    except Exception as e:  # pragma: no cover
        log.warning(f"export prebuild failed: {e}")

    # v1.7 Phase 7: MCP server — HTTP/SSE transport 挂载 + tool registry seeding
    # 幂等: mcp_tool_registry_seed 用 PRIMARY KEY name 保证重启不重复插入
    # 失败只告警不阻断启动 (MCP 是增强功能, 不因挂载失败拖垮整个服务)
    try:
        from backend.license import license_service
        # v0.11.0 FR-16: MCP 属付费面 (D12) — expired 时不挂载 SSE,
        # 外部 agent 连接即 404 (不崩溃), /settings 许可卡提示续期
        if is_mcp_enabled() and not license_service.paid_locked():
            mcp_tool_registry_seed()
            mcp = build_mcp_server(app)
            mount_sse_endpoint(app, mcp)
            log.info("MCP server enabled: SSE endpoint /mcp/sse + tool registry seeded")
        elif is_mcp_enabled():
            log.info("MCP server withheld: license expired (FR-16/D12)")
        else:
            log.info("MCP server disabled (feature.mcp_server=False), SSE endpoint not mounted")
    except Exception as e:
        log.warning(f"MCP setup failed (ignored): {e}")

    # v0.11.0 FR-3: 预置画像包幂等种子 (D14=d; 先例 mcp_tool_registry_seed, fail-soft)
    try:
        from backend.services.org_profile_service import ensure_preset_pack
        seeded = ensure_preset_pack()
        if seeded["seeded"]:
            log.info(f"preset profile pack seeded: +{seeded['seeded']}")
    except Exception as e:  # pragma: no cover
        log.warning(f"preset profile seed failed (ignored): {e}")
    # v0.8.2 X-B3: mcp 双开关契约显式化 — stdlib log 全仓不可见, 两态诊断走 loguru
    try:
        from backend.extensions import is_extension_enabled
        logger.info(
            "MCP switches: server={} (config.feature_mcp) | debug routes /api/mcp/*={} (gate mcp)",
            "on" if is_mcp_enabled() else "off",
            "on" if is_extension_enabled("mcp") else "off",
        )
    except Exception as e:  # pragma: no cover
        log.warning(f"MCP switch diagnostic failed (ignored): {e}")

    # v0.8.10 P0-b B2: 引擎基座受管子进程 — gate agent_engine v0.8.11 R1 起默认开;
    # 开启时 autostart (token/entry/argv 三前置校验失败只告警, 不阻断宿主启动,
    # 也可随后经 /api/agent-engine/start 手动拉起并读到 last_error)。
    try:
        from backend.agent_engine import supervisor
        snap = await asyncio.to_thread(supervisor.autostart_if_enabled)
        if snap is not None:
            log.info(
                "agent engine autostart: running={} last_error={}",
                snap.get("running"), snap.get("last_error"),
            )
    except Exception as e:  # pragma: no cover
        log.warning(f"agent engine autostart failed (ignored): {e}")

    svc = CollectionService()
    set_service(svc)
    # cadence 修正批: interval=300 硬编码曾压过 env/config 链 (调 HOTSPOT_
    # COLLECT_INTERVAL_SECONDS 无效的根因); 现回落构造器默认 → config →
    # settings 表持久值 (API 改间隔重启后不丢)。
    _apply_persisted_refresh_interval()
    _apply_persisted_feature_flags()  # 设置重构 P2: feature.<name> kv 回读 (MCP toggle 重启不丢)
    sched = get_scheduler() or HotspotScheduler()
    sched.attach_service(svc)
    # v085-review F5 (P0-3): dev 与生产后端并行时, dev 实例不再起全套
    # 采集/触发 job (实测双实例叠加会让采集背靠背连轴转 + 事件循环冻结)。
    # env 显式关闭, API 正常可用; 不设或非 "1" 时行为不变。
    if os.getenv("HOTSPOT_DISABLE_SCHEDULER") == "1":
        log.warning("HOTSPOT_DISABLE_SCHEDULER=1 — scheduler NOT started (dev 并行模式)")
        app.state.scheduler = None
    else:
        sched.start()
        # Phase 8: scheduler 注册到 app.state（替代模块级 singleton）
        app.state.scheduler = sched

    # C6-2: 知识回流事件直连 — v1_case_closed → 复盘提案 (人主律只起草)
    try:
        from backend.services.outbox_dispatcher import get_dispatcher
        from backend.services.retrospective_service import register as _register_retrospective
        _register_retrospective(get_dispatcher())
    except Exception as e:
        log.warning(f"retrospective handler registration failed (ignored): {e}")

    # C11 R18: outbox dispatcher — 业务 outbox 行 → SSE 广播
    try:
        from backend.services.outbox_dispatcher import get_dispatcher
        await get_dispatcher().start()
    except Exception as e:
        log.warning(f"outbox dispatcher start failed (ignored): {e}")

    # P1: 默认启用 knowledge watchdog — 文件↔DB 双向同步。
    # 此前仅手动 POST /api/obsidian/watchdog/start 才启动, 默认部署下
    # knowledge/*.md 变更不会自动回灌 SQLite。config.knowledge_watchdog_
    # enabled=False 可整体关闭 (start_watcher 幂等: 已运行返回 False)。
    try:
        if config.knowledge_watchdog_enabled:
            from backend.services.knowledge_watcher import start_watcher
            started = start_watcher()
            log.info(f"knowledge watchdog: started={started}")
        else:
            log.info("knowledge watchdog disabled by config.knowledge_watchdog_enabled")
    except Exception as e:
        log.warning(f"knowledge watchdog start failed (ignored): {e}")

    # v1.9 Phase 9: 启动后自动追抓「本周一 00:00 (Asia/Shanghai) → 现在」
    # 抓取流程已标准化 (per-source checkpoint + 结构化日志 + 数据完整性验证)
    # 用 background task 不阻塞 startup, 防 watchdog 5 分钟内重复 enqueue
    # v1.8: config.catchup_on_startup=False 可整体关闭 (测试环境必须关闭)
    try:
        from backend.services.catchup_service import (
            enqueue_catchup,
            mark_auto_enqueued,
            should_enqueue_auto,
        )
        from backend.utils.business_days import current_week_start
        if not config.catchup_on_startup:
            log.info("startup auto-catchup disabled by config.catchup_on_startup")
        elif should_enqueue_auto():
            since_iso = current_week_start().astimezone(timezone.utc).isoformat()
            run_id = await enqueue_catchup(
                mode="auto",
                since=since_iso,
                until=None,
                categories=None,
                max_per_source=30,
            )
            mark_auto_enqueued()
            log.info(
                f"startup auto-catchup enqueued: run_id={run_id} since={since_iso}"
            )
        else:
            log.info("startup auto-catchup skipped (within 5min debounce)")
    except Exception as e:
        log.warning(f"startup auto-catchup failed (ignored): {e}")

    startup_duration_ms = round((time.time() - boot_start) * 1000, 2)
    log_event(
        "startup_complete",
        startup_duration_ms=startup_duration_ms,
        db_wal=True,
        collectors_ready=True,
    )
    log.info(f"startup complete in {startup_duration_ms}ms")

    # MP-1 DEV-0217: 图谱点火 — 启动期同步 attack 静态数据 + MITRE STIX bundle
    # 1) attack_techniques + attack_cwe_map (data/stix/ 静态子集, ~200/700 行)
    # 2) security_entities + security_edges (完整 STIX bundle, ~1000+/5000+ 行)
    # 两步均幂等 (attack_loader 用 COUNT==0, MitreAttackClient.upsert 用 ON CONFLICT),
    # 失败仅 warning (graph 端点允许空数据回退)。
    # DEV-0226 根因③: sync_to_db 是同步网络调用 (STIX bundle 下载/HEAD 超时可达
    # 分钟级), 直接跑在 lifespan 里会阻塞 event loop → uvicorn 永不 bind 端口 →
    # API 不可达、前端全挂。改为线程池后台执行, lifespan 立即返回。
    # SQLite 走 repository.db thread-local 连接, 线程池执行安全。
    def _graph_ignition() -> None:
        try:
            from backend.services.attack_loader import load_attack_data as _load_attack
            _loaded = _load_attack()
            log.info(
                f"attack_loader: techniques={_loaded.get('techniques', 0)} "
                f"cwe_mappings={_loaded.get('cwe_mappings', 0)} "
                f"(background)"
            )
        except Exception as e:
            log.warning(f"attack_loader startup hook failed (ignored): {e}")

        try:
            from backend.security.mitre_attack import MitreAttackClient as _MitreClient
            _sync_result = _MitreClient().sync_to_db(force=True)
            log.info(
                f"mitre_attack sync: entities={_sync_result.get('entities', 0)} "
                f"edges={_sync_result.get('edges', 0)} from_cache={_sync_result.get('from_cache', False)} "
                f"(background)"
            )
        except Exception as e:
            log.warning(f"mitre_attack sync startup hook failed (ignored): {e}")

    asyncio.get_running_loop().run_in_executor(None, _graph_ignition)


async def _run_shutdown_chain(app: FastAPI) -> None:
    """关闭链 (原 lifespan 后半程) — 正常停机与启动失败路径共用 (DEV-0309 R15)。

    uvicorn 在 lifespan startup 抛错时不会驱动 shutdown 半程
    (server.py ``if self.started`` / on.py ``error_occurred`` 早退), 启动
    失败路径的残留清理此前完全依赖进程退出兜底。本链逐步隔离且**幂等**
    (未启动子系统 = no-op / 属性缺失被 try 吞), 半程失败也可安全整链调用。
    """
    # DEV-0302 R1: 停机首步 — 置 SSE 停机哨兵并唤醒订阅者, /api/events 流
    # 在 ≤5s 内自行终结, uvicorn 排空阶段秒级走完 (修复前 30s keepalive
    # 间隔让 SSE 吃满 15s 排空预算, 每次停机都走 cancel 路径)。
    # 置位于排空之前是关键: uvicorn cancel 任务在排空超时后才发生。
    try:
        from backend.core.events import request_shutdown
        request_shutdown()
    except Exception as e:
        log.warning(f"request_shutdown error (ignored): {e}")

    # v0.8.1 Day 0 (PRD F5/D-b): drain 必须在 sched.stop() 之前 —
    # AsyncIOScheduler.shutdown() 会 cancel pending futures (协作式打断
    # 在跑 job), 先等自然收尾 (有界, HOTSPOT_GRACEFUL_TIMEOUT 默认 30s)。
    # 统计日志由 drain_in_flight 内部走 loguru 输出。
    # DEV-0309 R15: sched 经 app.state 读取 (失败路径无局部变量)。
    try:
        from backend.utils.shutdown import drain_in_flight
        await drain_in_flight(getattr(app.state, "scheduler", None))
    except Exception as e:
        log.warning(f"graceful drain error (ignored): {e}")
    # gateway 方案 §3.1: crawl4ai/Playwright 单例优雅停机 — 进程 shutdown
    # 时关闭常驻 Chromium, 否则浏览器变僵尸进程 (第 1 步实施缺口)。
    # crawl4ai 未安装时 close_client 内部 no-op, 不影响无依赖环境。
    # DEV-0305 R9: close_client 走 multiprocessing channel + 浏览器 join,
    # 撞僵尸浏览器可无限挂 → wait_for 5s 有界 (挂则弃, 交由尾闸/总监时器兜底)。
    try:
        from backend.utils.crawl4ai_client import close_client
        await asyncio.wait_for(close_client(), timeout=5)
    except TimeoutError:
        log.warning("crawl4ai close_client timed out (5s) — abandoning (zombie browser possible)")
    except Exception as e:
        log.warning(f"crawl4ai close_client error: {e}")
    try:
        # F5: dev 并行模式 (scheduler 未启动) 时为 None, 跳过 stop
        if app.state.scheduler is not None:
            app.state.scheduler.stop(wait=False)
    except Exception as e:
        log.warning(f"scheduler.stop error: {e}")
    # v0.8.10 P0-b B2: 引擎基座受管子进程停机 (幂等; gate 关/未启动 → no-op)
    try:
        from backend.agent_engine import supervisor
        snap = await asyncio.to_thread(supervisor.stop, 5.0)
        if snap.get("running"):
            log.warning("agent engine still running after 5s stop budget")
    except Exception as e:
        log.warning(f"agent engine stop error (ignored): {e}")
    # C11 R18: outbox dispatcher 停机
    try:
        from backend.services.outbox_dispatcher import get_dispatcher
        await get_dispatcher().stop()
    except Exception as e:
        log.warning(f"outbox dispatcher stop error: {e}")
    # DEV-0302 R3: knowledge watchdog (watchdog Observer 线程) 优雅停机 —
    # 此前只 start 不 stop, 停机瞬间的文件事件丢批次且 Observer 线程靠
    # 进程退出兜底。与 start_watcher (L191) 对称挂载。
    try:
        from backend.services.knowledge_watcher import stop_watcher
        if stop_watcher():
            log.info("knowledge watchdog stopped (lifespan shutdown)")
    except Exception as e:
        log.warning(f"knowledge watchdog stop error (ignored): {e}")
    # Phase 8: 清理 app.state.scheduler
    try:
        app.state.scheduler = None
    except Exception:  # noqa: S110  # shutdown 期状态属性复位失败不阻塞退出
        pass
    # v0.8.1 Day 0: close_db 前显式折叠 WAL (PRD 验收项; busy 不致命, 下次
    # 打开时 SQLite 自动恢复)。
    try:
        from backend.utils.shutdown import wal_checkpoint
        wal_checkpoint()
    except Exception as e:
        log.warning(f"wal checkpoint error (ignored): {e}")
    # DEV-0309 R15: 末两步补 try — 失败路径可能在 init_db 之前/中途挂,
    # close_db 对未初始化连接须容忍 (正常路径行为不变)。
    try:
        cache_invalidate("*")
    except Exception as e:
        log.warning(f"cache_invalidate error (ignored): {e}")
    try:
        # D-3: async 内同步 sqlite → to_thread
        await asyncio.to_thread(close_db)
    except Exception as e:
        log.warning(f"close_db error (ignored): {e}")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """启动/关闭装配 — 关闭链在启动失败路径同样尽力执行 (DEV-0309 R15)。

    Phase 8: scheduler 写入 app.state.scheduler（替代模块 singleton），
    保证 /api/health 跨请求读到的总是当前 lifespan 的实例。
    """
    try:
        await _run_startup(app)
    except BaseException:
        # uvicorn 此路不走 shutdown 半程 → 残留 (子进程/watchdog/未折叠
        # WAL/已 start 的调度器) 原靠进程退出 + 下次启动收割兜底; 这里驱动
        # 同款关闭链 (幂等), 让"启动失败也体面"。原异常必须传播
        # (STARTUP_FAILURE / run.py traceback / rc=1 语义不变, fail-loud)。
        log.error("lifespan startup failed — running best-effort shutdown chain (R15)")
        try:
            await _run_shutdown_chain(app)
        except Exception as e:  # pragma: no cover - 链逐步已隔离, 双保险
            log.warning(f"startup-failure teardown error (ignored): {e}")
        raise
    yield
    await _run_shutdown_chain(app)


app = FastAPI(
    title="热点地图 - SecNews API",
    version=APP_VERSION,
    description="多域热点聚合仪表盘 — Phase 4 API 层",
    lifespan=lifespan,
)

# DEV-0307 R16: 停机哨兵 import 期兜底武装 — run.py 的 arm 只覆盖父进程,
# WORKERS>1 派生 worker / `uvicorn backend.main:app` 直起等入口重新 import
# 本模块时无哨兵 (SSE 不终结、无 deadline、信号重放复活)。arm 幂等且
# never-fail (uvicorn 缺失时内部跳过)。
try:
    from backend.utils.sigterm_sentinel import arm_sigterm_sentinel as _arm_sentinel

    _arm_sentinel()
except Exception as _e:  # pragma: no cover - 兜底武装失败不阻断 import
    import logging as _logging

    _logging.getLogger("hotspot").warning(f"sigterm sentinel import-arm failed: {_e}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8898",
        "http://127.0.0.1:8898",
        "http://localhost:8899",
        "http://127.0.0.1:8899",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)
app.add_middleware(TraceIDMiddleware, exclude_paths=["/api/health"])
# v0.8.2 X-C2 (CRITICAL_REVIEW §3.2): 全局 gzip 压缩 — >1000B 响应体才压,
# 小 JSON 不压缩避免 CPU 浪费; SettingsHub 17 cat / quality rules 等大 payload 显著省带宽
app.add_middleware(GZipMiddleware, minimum_size=1000)
# v0.11.0 B4 FR-16: 付费面锁定 — expired 态对「行」域写请求 402 (D12 切分表,
# 判定源 license_service; 逃生阀 HOTSPOT_LICENSE_ENFORCE=0 显式关闭)。
# 顺序: add 在 TokenAuth 之前 → 位于其内侧, 先过 Host/token 再判许可
# (add_middleware 后加者在外; 未认证请求探不到许可状态)。
app.add_middleware(LicenseGateMiddleware)
# v0.9.0 B-4 (DEV-0518, 裁决 D1=A): token 鉴权默认启用 — env 三态
# (显式 ""=关闭 / 非空=设定值 / 未设置=读或生成 data/api_token);
# 校验 X-Hotspot-Token 或 Authorization Bearer (引擎出站网关方案 α)。
app.add_middleware(TokenAuthMiddleware, exempt_paths=["/api/health"])
# v0.9.0 B-4 配套来源守卫: Host 回环 (DNS rebinding) + Origin/Sec-Fetch-Site
# + 写接口 JSON 强制; 跟随 token 三态门控 (显式关闭即直通)。
app.add_middleware(RequestGuardMiddleware)

# v0.9.0 B-4 (FULLSITE_AUDIT_2026-12-05 §5 安全): 安全响应头。
# 审计原文: 后端无 X-Content-Type-Options / X-Frame-Options / Referrer-Policy,
# 桌面内嵌静态层与 SPA 也无 CSP。此处给后端全部响应加基础头; CSP 仅约束
# text/html (API JSON 响应不需要), SPA 的 CSP 由桌面静态层 delivery 与
# frontend/index.html 的同域资源策略共同约束。
_SECURITY_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' data: https://fonts.gstatic.com; "
    "img-src 'self' data: blob:; "
    "connect-src 'self' ws: wss:; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


@app.middleware("http")
async def security_headers_middleware(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if response.headers.get("content-type", "").startswith("text/html"):
        response.headers.setdefault("Content-Security-Policy", _SECURITY_CSP)
    return response


register_exception_handlers(app)
register_routers(app)


@app.get("/")
async def root():
    return {
        "name": "热点地图 - SecNews API",
        "version": APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


# v0.8.8 R-13 (PRD §4.13 P1-18) + C-5 (v0.9.0 R2): 死接口退役统一 410 垫片 —
# B 档兼容, 观察一版后于 v0.9.0 收口。口径: 「已退役」必须可与「从未存在」
# 区分 (410 ≠ 404), 响应体恒定五键: detail / code / deprecated_since /
# replacement / sunset_date。不经 include_router, 故 generate_meta 的 router
# 计数不受影响。匹配顺序: 真实路由先于垫片 (register_routers 在前) — 存活
# 端点 (/api/alerts/v2/unread-count) 不会被前缀垫片吞掉。
_RETIRED_PREFIXES: tuple[tuple[str, dict], ...] = (
    (
        "/api/todos",
        {
            "detail": "todos 域已于 v0.8.8 退役",
            "code": "E_GONE",
            "deprecated_since": "0.8.8",
            "replacement": "/action",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/commands",
        {
            "detail": "对话式命令栏 (M4) 已于 v0.9.0 退役",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/alerts",
        {
            "detail": "告警规则/实例 API (v1) 已于 v0.9.0 退役; 告警评估由调度器自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/api/alerts/v2/unread-count",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/catchup",
        {
            "detail": "追抓手动 API 已于 v0.9.0 退役; 自动追抓由调度器 watchdog 执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "scheduler: catchup watchdog",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/dsh/legacy",
        {
            "detail": "legacy 数据迁移 API 已于 v0.9.0 退役; 迁移能力保留在 service 层与 job",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": None,
            "sunset_date": "0.9.0",
        },
    ),
    # C-5 第二批 (v0.9.0): 零消费 15 端点 / 6 路由退役, 7 条前缀按共享前缀
    # 冲突裁剪 — /api/kl/metrics 吞 counters/stage-counts 子路径;
    # /api/kl/health 与 /api/kl/rollback 分列 (互不吞并, 亦不吞 kl_* 存活路由);
    # /api/ops/kpi 不可写 /api/ops (ops_runs_api /api/ops/runs 存活);
    # /api/knowledge/classify 不吞 /api/knowledge 存活面。
    (
        "/api/tech-stack",
        {
            "detail": "技术栈管理 API 已于 v0.9.0 退役 (零消费 + tech_stack 扩展域整体退役)",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": None,
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/image",
        {
            "detail": "图片生成/图理解 HTTP 端点已于 v0.9.0 退役 (零消费); 能力保留在 ai_hub 服务层供内部链路调用",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/ai_hub.image_service",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/metrics",
        {
            "detail": "KL 触发器指标 HTTP 端点已于 v0.9.0 退役 (零消费); 指标仍由进程内单例采集",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: backend/metrics/kl_metrics",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/health",
        {
            "detail": "KL 管线健康检查端点已于 v0.9.0 退役 (零消费); 健康检查统一走 /api/health",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "/api/health",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/kl/rollback",
        {
            "detail": "KL 回滚 HTTP 端点已于 v0.9.0 退役 (零消费); 回滚能力保留在 T5Trigger 服务层",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/triggers.T5Trigger.rollback",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/knowledge/classify",
        {
            "detail": "知识分类 HTTP 端点已于 v0.9.0 退役 (零消费); 分类由管线 job 自动执行",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "job: knowledge_classify_job",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/ops/kpi",
        {
            "detail": "新口径 KPI HTTP 端点已于 v0.9.0 退役 (零消费); KPI 计算保留在 kpi_service 供内部消费",
            "code": "E_GONE",
            "deprecated_since": "0.9.0",
            "replacement": "internal: services/kpi_service",
            "sunset_date": "0.9.0",
        },
    ),
    (
        "/api/agents",
        {
            "detail": (
                "旧 pi agent 旁路 API 已于 v0.11.0 退役 (F-03 / D-01=①); "
                "旧接口绕过 agent_engine 网关/gate/token, 执行统一走受管引擎"
            ),
            "code": "E_GONE",
            "deprecated_since": "0.11.0",
            "replacement": "/api/agent-engine/sessions",
            "sunset_date": "0.11.0",
        },
    ),
)


def register_retired_endpoint_shims(app: FastAPI) -> None:
    """注册已退役端点的 410 Gone 垫片 (统一五键迁移说明)。"""
    methods = ["GET", "POST", "PUT", "PATCH", "DELETE"]

    for prefix, body in _RETIRED_PREFIXES:
        def _make(body: dict):
            # 用工厂闭包而非默认参数: 避免 FastAPI 把 _body 解析成请求体参数
            # (否则 POST 时响应体被请求 JSON 覆盖, 丢失五键迁移说明)
            def _retired(rest: str = ""):
                return JSONResponse(status_code=410, content=body)

            return _retired

        handler = _make(body)
        app.api_route(prefix, methods=methods, include_in_schema=False)(handler)
        app.api_route(
            f"{prefix}/{{rest:path}}", methods=methods, include_in_schema=False
        )(handler)


register_retired_endpoint_shims(app)


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    from backend.config import config, resolve_bind_host
    host = os.getenv("HOTSPOT_HOST") or os.getenv("HOST", config.host)
    # DEV-0305: 与 run.py 同款哨兵武装 (SSE 前置终结 + 停机总监时器),
    # 堵住备用入口无兜底的空窗。DEV-0307 R16 后模块级 arm 已覆盖 (本块
    # 执行同样跑模块级代码), 无需重复调用。
    # DEV-0303 R2: 与 run.py 同款退出尾闸 — 硬退出跳过 join 非守护线程阶段。
    _exit_code = 0
    try:
        uvicorn.run(
            "backend.main:app",
            # P0-B: 复用 run.py 的回环守卫 (backend.config.resolve_bind_host),
            # 修复此前 __main__ 分支绕过守卫直接绑 config.host 的问题。
            host=resolve_bind_host(host),
            port=int(os.getenv("HOTSPOT_PORT") or os.getenv("PORT", str(config.port))),
            reload=False,
            # DEV-0301: 与 run.py 同款有界停机 (SSE 长连接不设界会无限排空)。
            timeout_graceful_shutdown=float(os.getenv("HOTSPOT_SHUTDOWN_TIMEOUT", "15")),
        )
    except BaseException:
        import traceback
        traceback.print_exc()
        _exit_code = 1
        raise
    finally:
        from backend.utils.shutdown import guaranteed_exit
        guaranteed_exit(_exit_code)

