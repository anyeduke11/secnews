"""Phase 11 — crawl4ai 适配层 (Playwright-based async crawler).

背景
----
项目原始 6 个 collector 全部走 ``BaseCollector.fetch_source`` 默认实现
(aiohttp + raw HTML + 正则解析)。问题:

- JS 渲染的 SPA 页面 (GitHub Trending) 拿不到真实数据
- 有 anti-bot 的中文站点 (36kr/量子位/雪球) 经常被拦
- 复杂页面噪声多,标题/链接容易抓错

crawl4ai (https://github.com/unclecode/crawl4ai) 提供
``AsyncWebCrawler().arun(url)`` 接口,内部跑 Playwright + Chromium,
返回 fully-rendered HTML / Markdown,可直接喂给 ``_parse_html``。

设计要点
--------
1. **可选依赖** — ``import crawl4ai`` 失败时 ``HAS_CRAWL4AI=False``,
   ``BaseCollector`` 走原始 aiohttp 路径 (向后兼容)。
2. **进程级单例** — Playwright 启动一次 5-10s,每个请求都新建 crawler
   会把 50+ 源跑成分钟级。``get_client()`` 返回全局单例。
3. **优雅降级** — ``fetch_html()`` 任何异常都返回 ``None``,调用方
   (collector) 决定 fallback 到 aiohttp 还是放弃该源。
4. **超时严格** — 用 ``asyncio.wait_for`` 包裹 arun,避免 Playwright
   内部 hang 死锁整个 collect 任务。
5. **YAML 单一开关** — ``crawl_config.yaml`` 的 ``enabled`` 才走 crawl4ai
   路径 (gateway 方案第 1 步: 删除 USE_CRAWL4AI env 双轨, 配置单一真相源)。

Usage
-----
::

    from backend.utils.crawl4ai_client import fetch_html, close_client

    html = await fetch_html("https://news.ycombinator.com/", timeout=20)
    if html is None:
        # crawl4ai 失败 / 不可用 → caller 走 aiohttp 兜底
        ...
    await close_client()  # FastAPI shutdown 时调用
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

from backend.logging_config import logger

# ----------------------------------------------------------------------
# Optional import — crawl4ai 是可选依赖
# ----------------------------------------------------------------------
try:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig  # type: ignore
    HAS_CRAWL4AI = True
except ImportError:  # pragma: no cover — 没装 crawl4ai 时
    AsyncWebCrawler = None  # type: ignore
    CrawlerRunConfig = None  # type: ignore
    HAS_CRAWL4AI = False

# YAML 单一真相源 — 开关/并发/超时统一来自 crawl_config.yaml (gateway §3.1)
#   enabled: true            → 启用 crawl4ai
#   concurrent_requests: 3   → 渲染并发信号量大小
#   timeout_seconds: 30      → 单次抓取默认超时
#
# 注: ``_config_path`` 每次调用时重读, 便于测试 monkeypatch 指向 tmp yaml
# 和生产环境热切换; conftest autouse fixture 会把它指到 disabled yaml,
# 保证测试环境永远走 aiohttp 路径。
DEFAULT_CRAWL_CONFIG_PATH = (
    Path(__file__).resolve().parent.parent / "collectors" / "crawl_config.yaml"
)
_config_path: Path = DEFAULT_CRAWL_CONFIG_PATH


def _load_crawl4ai_config() -> dict:
    """惰性读取 crawl_config.yaml 的 ``crawl4ai`` 段 (每次调用重读)。

    文件缺失/解析失败/段落缺失一律返回 ``{}`` → 全部字段走默认值
    (enabled=False), 与旧 env 双轨的默认关闭语义一致。
    """
    try:
        import yaml

        with open(_config_path) as f:
            data = yaml.safe_load(f) or {}
        cfg = data.get("crawl4ai")
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


# ----------------------------------------------------------------------
# 连续超时退避 (v0.8.5 审查 P0-2)
# ----------------------------------------------------------------------
# 同一 URL 连续超时说明该目标当前不可渲染 (反爬/资源枯竭), 每轮照常重试
# 只会白付 60s×N 的 Chromium 渲染 (实测 github.com/trending 每轮 2×60s)。
# 退避: 第 n 次连续超时后跳过 min(BASE × 2^(n-1), CAP) 秒; 任何一次成功
# 即清零。进程内状态即可 — 重启等于重新给机会, 语义正确。
_BACKOFF_BASE_SECONDS = 300  # 与 collect_all 间隔对齐: 首次超时即跳过一整轮
_BACKOFF_CAP_SECONDS = 1800
_timeout_streaks: dict[str, tuple[int, float]] = {}  # url → (连续超时次数, 退避截止 monotonic ts)


def _backoff_deadline(url: str, now: float) -> float | None:
    """该 url 当前退避截止时间; 未在退避中返回 None。"""
    entry = _timeout_streaks.get(url)
    if entry is None:
        return None
    _streak, until = entry
    return until if now < until else None


def _backoff_record_timeout(url: str, now: float) -> float:
    """记录一次超时, 返回新的退避截止时间。"""
    streak = _timeout_streaks.get(url, (0, 0.0))[0] + 1
    delay = min(_BACKOFF_BASE_SECONDS * (2 ** (streak - 1)), _BACKOFF_CAP_SECONDS)
    until = now + delay
    _timeout_streaks[url] = (streak, until)
    return until


def _backoff_clear(url: str) -> None:
    _timeout_streaks.pop(url, None)


# 并发控制 — Playwright 单浏览器实例同时处理多 tab 会内存爆炸,
# 限制并发渲染请求个数 (其余排队等待,避免 OOM)。
# v0.8.2 Y-A1: 信号量迁入 backend.utils.concurrency 全局注册表 ("crawl4ai" 组)。


# Phase 30: 真实浏览器 stealth 配置 (绕过 Playwright 自动化检测)
# 之前 ``_client = AsyncWebCrawler()`` 用了默认 BrowserConfig(enable_stealth=False),
# 导致 GitHub Trending / 政府站被反爬 (HTTP 403) → 抓取失败。
# 现在显式开启 stealth + 真实 Mac/Chrome 130 UA + 真实 viewport + 真实 args。
STEALTH_BROWSER_CONFIG: dict = {
    "browser_type": "chromium",
    "headless": True,
    # Phase 30: 不用 enable_stealth=True (crawl4ai 0.9.0 + stealth 组合导致
    # ERR_ABORTED 60s 抓取失败), 改用真实 UA + 真实 args 已能绕过大多数反爬
    "enable_stealth": False,
    "user_agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "user_agent_mode": "real",  # 不随机化, 用真实 UA
    "viewport_width": 1440,
    "viewport_height": 900,
    "java_script_enabled": True,
    "ignore_https_errors": True,
    "extra_args": [
        "--disable-blink-features=AutomationControlled",  # 移除 navigator.webdriver
        "--disable-features=IsolateOrigins,site-per-process",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
    ],
}


def _get_semaphore() -> asyncio.Semaphore:
    """并发信号量 — v0.8.2 Y-A1 起委托全局注册表 (``crawl4ai`` 组)。

    并发大小来自 YAML ``concurrent_requests`` (默认 3); 首次取号定容,
    不随配置热更新, 重启进程生效。原先的本模块裸单例与 loop 键控语义
    一并由 ``backend.utils.concurrency`` 承担。
    """
    try:
        size = int(_load_crawl4ai_config().get("concurrent_requests", 3))
    except (TypeError, ValueError):
        size = 3
    from backend.utils.concurrency import get_semaphore

    return get_semaphore("crawl4ai", size=max(1, size))


def is_available() -> bool:
    """crawl4ai 是否可用 (装了 + YAML ``enabled`` 打开)。

    每次重新读 YAML,便于测试 monkeypatch 配置路径和运行时切换。
    """
    return HAS_CRAWL4AI and bool(_load_crawl4ai_config().get("enabled", False))


# ----------------------------------------------------------------------
# 进程级单例
# ----------------------------------------------------------------------
_client: AsyncWebCrawler | None = None  # type: ignore[type-arg]
_client_lock = asyncio.Lock()

# 启动失败退避 — Chromium 缺失等环境问题下,每次 get_client() 重试都会让
# Playwright 拉起一个新的 driver 进程 (start() 失败前已部分启动), 每轮
# 采集再重试一次就会持续泄漏。连续启动失败后暂停重试一段冷却时间,
# 避免每轮采集都重新拉起; 成功启动或显式 close 后清零。
_INIT_FAIL_BACKOFF_BASE_SECONDS = 300
_INIT_FAIL_BACKOFF_CAP_SECONDS = 1800
_init_fail_streak = 0
_init_fail_until = 0.0  # monotonic ts, 在此期间 get_client() 直接返回 None


def _init_backoff_active(now: float) -> bool:
    """当前是否处于启动失败冷却期。"""
    return now < _init_fail_until


def _record_init_failure(now: float) -> float:
    """记录一次启动失败, 返回新的冷却截止时间。"""
    global _init_fail_streak, _init_fail_until
    _init_fail_streak += 1
    delay = min(
        _INIT_FAIL_BACKOFF_BASE_SECONDS * (2 ** (_init_fail_streak - 1)),
        _INIT_FAIL_BACKOFF_CAP_SECONDS,
    )
    _init_fail_until = now + delay
    return _init_fail_until


def _reset_init_failure() -> None:
    """启动成功 / 显式关闭后清零启动失败账本。"""
    global _init_fail_streak, _init_fail_until
    _init_fail_streak = 0
    _init_fail_until = 0.0


async def _cleanup_failed_client(client: AsyncWebCrawler | None) -> None:  # type: ignore[type-arg]
    """尽力关闭启动失败的 crawler, 任何清理异常只记日志、不抛出。

    ``start()`` 可能已拉起 Playwright driver 后才抛错 (如浏览器可执行文件
    缺失), 不 close 会把 driver 进程留在父进程上。
    """
    if client is None:
        return
    close = getattr(client, "close", None)
    if close is None:
        return
    try:
        await close()
    except Exception as e:
        logger.warning(
            f"crawl4ai failed-client close failed: "
            f"{type(e).__name__}: {str(e)[:100]}"
        )


async def get_client() -> AsyncWebCrawler | None:  # type: ignore[type-arg]
    """获取 AsyncWebCrawler 单例,首次调用时启动 Playwright。

    连续启动失败时进入指数退避冷却期,冷却期内直接返回 None (不重新
    构造 crawler, 也不再拉起 Playwright driver)。

    Returns
    -------
    AsyncWebCrawler 实例,或 None (crawl4ai 不可用时)。
    """
    global _client
    if not is_available():
        return None
    if _client is not None:
        return _client
    if _init_backoff_active(time.monotonic()):
        return None
    async with _client_lock:
        # double-check (避免并发首次调用重复创建)
        if _client is not None:
            return _client
        if _init_backoff_active(time.monotonic()):
            return None
        try:
            # Phase 30: 真实 Mac/Chrome 130 UA, 通过 CrawlerRunConfig 设置
            # (BrowserConfig enable_stealth / user_agent_mode 跟 crawl4ai 0.9
            # 兼容性有问题, 暂时用纯 CrawlerRunConfig 真实 UA 方案)
            _client = AsyncWebCrawler()  # type: ignore[call-arg]
            await _client.start()
            _reset_init_failure()
            logger.info("crawl4ai AsyncWebCrawler started (real UA via CrawlerRunConfig)")
        except Exception as e:
            logger.warning(
                f"crawl4ai client init failed: "
                f"{type(e).__name__}: {str(e)[:100]}"
            )
            # 先摘掉单例再清理, 确保清理期间不会把半启动实例当可用返回;
            # 清理失败只记日志, 原始启动异常仍按原语义降级为 None。
            failed_client, _client = _client, None
            _record_init_failure(time.monotonic())
            await _cleanup_failed_client(failed_client)
        return _client


async def close_client() -> None:
    """关闭全局单例 (FastAPI shutdown / 测试 teardown)。"""
    global _client
    if _client is None:
        _reset_init_failure()
        return
    try:
        await _client.close()
    except Exception as e:
        logger.warning(f"crawl4ai client close failed: {e}")
    finally:
        _client = None
        _reset_init_failure()


# ----------------------------------------------------------------------
# Public API — 抓单个 URL 的 HTML
# ----------------------------------------------------------------------
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


async def fetch_html(
    url: str,
    *,
    timeout: int | None = None,
    user_agent: str = DEFAULT_UA,
    use_stealth: bool = True,
) -> str | None:
    """用 crawl4ai 抓取单个 URL 的 **fully-rendered HTML**。

    ``timeout`` 未显式传入时,回落 YAML ``timeout_seconds`` (默认 30s)。

    Returns
    -------
    HTML 字符串,或 ``None`` (crawl4ai 不可用 / 抓取失败)。

    失败原因覆盖:crawl4ai 未装 / 开关未开 / 启动失败 / 单次超时 /
    arun 内部异常 / 返回 success=False。**任何失败都返回 None**,
    caller 决定 fallback 到 aiohttp 还是放弃。
    """
    if not is_available():
        return None
    if timeout is None:
        try:
            timeout = int(_load_crawl4ai_config().get("timeout_seconds", 30))
        except (TypeError, ValueError):
            timeout = 30

    # 退避中的 URL 直接早退, 不再排队 semaphore / 启动渲染
    now_mono = time.monotonic()
    backoff_until = _backoff_deadline(url, now_mono)
    if backoff_until is not None:
        logger.debug(f"crawl4ai backoff skip ({backoff_until - now_mono:.0f}s left): {url}")
        return None

    client = await get_client()
    if client is None:
        return None

    # 并发限制 — 多个源同时 arun 会让单例浏览器 OOM
    sem = _get_semaphore()
    async with sem:
        try:
            # CrawlerRunConfig 用来设置 UA / 等待策略 / 反爬绕过
            # 防御性: CrawlerRunConfig 可能在不同 crawl4ai 版本 API 略有差异
            config = None
            if CrawlerRunConfig is not None:
                try:
                    # crawl4ai 0.8.9: bypass_cache deprecated → cache_mode=CacheMode.BYPASS
                    cfg_kwargs = {
                        "user_agent": user_agent,
                        "page_timeout": timeout * 1000,  # ms
                    }
                    # 优先用 cache_mode (新 API)
                    try:
                        from crawl4ai import CacheMode  # type: ignore
                        cfg_kwargs["cache_mode"] = CacheMode.BYPASS
                    except ImportError:
                        cfg_kwargs["bypass_cache"] = True  # 老版本 fallback
                    config = CrawlerRunConfig(**cfg_kwargs)
                except Exception:
                    # 老版本 CrawlerRunConfig 字段不同时 fallback
                    config = None

            try:
                coro = client.arun(url=url, config=config) if config else client.arun(url=url)
                result = await asyncio.wait_for(coro, timeout=timeout)
            except asyncio.TimeoutError:
                until = _backoff_record_timeout(url, time.monotonic())
                logger.warning(
                    f"crawl4ai fetch timeout ({timeout}s), backoff {until - time.monotonic():.0f}s: {url}"
                )
                return None
            except Exception as e:
                logger.warning(
                    f"crawl4ai fetch error: {url} - "
                    f"{type(e).__name__}: {str(e)[:100]}"
                )
                return None

            # crawl4ai 返回 CrawlResult 对象
            success = getattr(result, "success", None)
            if success is False:
                err = getattr(result, "error_message", "") or "unknown"
                logger.warning(f"crawl4ai success=False for {url}: {err[:100]}")
                return None

            # 优先拿 .html (与现有 _parse_html 正则兼容);fallback 到 markdown
            html = getattr(result, "html", None) or getattr(result, "markdown", None)
            if not html:
                logger.warning(f"crawl4ai returned empty content for {url}")
                return None
            _backoff_clear(url)
            return str(html)
        except Exception as e:
            # 任何未预期的异常,统一降级
            logger.warning(
                f"crawl4ai fetch_html unhandled error: {url} - "
                f"{type(e).__name__}: {str(e)[:100]}"
            )
            return None


__all__ = [
    "DEFAULT_CRAWL_CONFIG_PATH",
    "HAS_CRAWL4AI",
    "close_client",
    "fetch_html",
    "get_client",
    "is_available",
]
