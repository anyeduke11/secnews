"""LLM 三云通道 429 限流退避与冷却观测 (v0.11.0 D18 跟进, 2026-12-19)。

背景: 三云主链（Agnes / SenseNova / 七牛）共享池限流频繁（见
``docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md``）。此前 429 直接失败并
落入 fallback, 无冷却记忆, 下一次调用仍会撞同一限流池。

契约:
- **按 provider 配置退避**（``ProviderRetry``）: 配置了 ``retry`` 块的 provider
  才会在 429 时短重试并把该 provider 冷却 ``cooldown_seconds``; 未配置的
  provider（含手写/旧配置）保持原行为（只计数不冷却、不重试）。
- **冷却期跳过**: ``route_gate`` 把冷却中的 provider 标 ``reasons=["429"]``
  排除出默认路由（不占 breaker 探针）; ``AIService`` / ``image_service`` 直调
  路径同样快速失败; 拒绝不计健康窗口（与 breaker 一致）。
- **观测**: ``RateLimitTracker.snapshot`` 暴露 hits_429 / skipped_calls /
  cooldown_remaining_s / last_retry_after_s, 经 ``llm_health_snapshot`` 面板展示。
- **可复位**: 注册到 ``llm_usage_stats`` 的基线复位钩子; 测试经
  ``reset_rate_limit_tracker`` 隔离。
"""
from __future__ import annotations

import asyncio
import math
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

# 可注入默认 sleep（测试通过替换模块变量收窄 patch 面，不污染 stdlib time/asyncio.sleep）
_async_sleep = asyncio.sleep
_sleep = time.sleep

# 默认策略: 无 retry 配置 = 不重试、不冷却 (仅记录 429 计数供观测)
_NO_RETRY_POLICY_COOLDOWN = 0.0
_NO_RETRY_POLICY_MAX_RETRIES = 0


@dataclass(frozen=True)
class RetryPolicy:
    """单 provider 的 429 重试/冷却策略 (由 llm.yaml ``providers.<name>.retry`` 映射)。"""

    max_retries: int = 0
    backoff_seconds: float = 1.0
    max_backoff_seconds: float = 8.0
    cooldown_seconds: float = 30.0
    max_cooldown_seconds: float = 300.0

    def __post_init__(self) -> None:
        if self.max_retries < 0:
            raise ValueError("retry.max_retries 必须 >= 0")
        if self.max_retries > 10:
            raise ValueError("retry.max_retries 必须 <= 10")
        if self.backoff_seconds < 0:
            raise ValueError("retry.backoff_seconds 必须 >= 0")
        if self.max_backoff_seconds <= 0:
            raise ValueError("retry.max_backoff_seconds 必须 > 0")
        if self.cooldown_seconds < 0:
            raise ValueError("retry.cooldown_seconds 必须 >= 0")
        if self.max_cooldown_seconds < 0:
            raise ValueError("retry.max_cooldown_seconds 必须 >= 0")
        if self.max_cooldown_seconds and self.max_backoff_seconds > self.max_cooldown_seconds:
            raise ValueError("retry.max_backoff_seconds 必须 <= max_cooldown_seconds")


def _no_retry_policy() -> RetryPolicy:
    """未配置 retry 时的空策略: 不重试、不冷却（仅计数供观测）。"""
    return RetryPolicy(
        max_retries=_NO_RETRY_POLICY_MAX_RETRIES,
        backoff_seconds=0.0,
        max_backoff_seconds=0.001,
        cooldown_seconds=_NO_RETRY_POLICY_COOLDOWN,
        max_cooldown_seconds=0.0,
    )


def _num(value: Any, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return default
    return value


def policy_for(cfg: Any) -> RetryPolicy:
    """从 ProviderConfig（或同形对象/字典）解析 429 策略。

    ``cfg.retry`` 缺失或不是有效数值配置（如测试里的 MagicMock / 旧配置）时返回
    「不重试、不冷却」的空策略，保证未声明 retry 的 provider 行为不变。
    """
    retry = getattr(cfg, "retry", None)
    if retry is None and isinstance(cfg, dict):
        retry = cfg.get("retry")
    if retry is None:
        return _no_retry_policy()

    def _field(name: str) -> Any:
        if isinstance(retry, dict):
            return retry.get(name)
        return getattr(retry, name, None)

    fields = {
        name: _field(name)
        for name in (
            "max_retries",
            "backoff_seconds",
            "max_backoff_seconds",
            "cooldown_seconds",
            "max_cooldown_seconds",
        )
    }
    if all(
        isinstance(v, bool) or not isinstance(v, (int, float))
        for v in fields.values()
    ):
        # MagicMock / 非数值对象 → 视为未配置 retry
        return _no_retry_policy()
    max_cooldown = max(0.001, _num(fields["max_cooldown_seconds"], 300.0))
    max_backoff = min(
        max(0.001, _num(fields["max_backoff_seconds"], 8.0)), max_cooldown
    )
    return RetryPolicy(
        max_retries=min(10, max(0, int(_num(fields["max_retries"], 0)))),
        backoff_seconds=max(0.0, _num(fields["backoff_seconds"], 1.0)),
        max_backoff_seconds=max_backoff,
        cooldown_seconds=min(
            max(0.0, _num(fields["cooldown_seconds"], 30.0)), max_cooldown
        ),
        max_cooldown_seconds=max_cooldown,
    )


def parse_retry_after(value: Any, *, now: datetime | None = None) -> float | None:
    """解析 HTTP ``Retry-After``（数字秒或 HTTP-date）→ 剩余秒数; 非法返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        seconds = float(value)
        if math.isnan(seconds) or math.isinf(seconds) or seconds < 0:
            return None
        return seconds
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        seconds = math.nan
    if not math.isnan(seconds):
        if math.isinf(seconds) or seconds < 0:
            return None
        return seconds
    try:
        dt = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    base = now or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    delta = (dt - base).total_seconds()
    return None if delta < 0 else delta


def retry_delay(
    attempt: int,
    policy: RetryPolicy,
    retry_after: float | None = None,
) -> float | None:
    """下一次重试前的等待秒数; ``None`` = 不再重试。

    ``attempt`` 为已用掉的重试次数（0 = 第一次重试机会）。
    ``Retry-After`` 大于 ``max_backoff_seconds`` 时不内联等待 — 已写入冷却,
    交给路由换下一 provider。
    """
    attempt = max(0, attempt)
    if attempt >= policy.max_retries:
        return None
    if retry_after is not None:
        if retry_after < 0 or retry_after > policy.max_backoff_seconds:
            return None
        return retry_after
    delay = policy.backoff_seconds * (2 ** min(attempt, 30))
    return min(delay, policy.max_backoff_seconds)


class RateLimitTracker:
    """进程内 provider 429 冷却与观测计数（线程安全，可注入时钟）。"""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._state: dict[str, dict[str, Any]] = {}

    def _entry(self, provider: str) -> dict[str, Any]:
        return self._state.setdefault(
            provider,
            {
                "hits_429": 0,
                "skipped_calls": 0,
                "cooldown_until": 0.0,
                "last_retry_after_s": None,
                "gen": 0,
            },
        )

    def begin_request(self, provider: str) -> int:
        """捕获请求开始时的冷却代际 (跨代旧成功不得清掉新冷却)。"""
        with self._lock:
            entry = self._state.get(provider)
            return int(entry.get("gen", 0)) if entry is not None else 0

    def record_429(
        self,
        provider: str,
        *,
        retry_after: float | None = None,
        policy: RetryPolicy | None = None,
    ) -> float:
        """记录一次 429 并延长冷却窗口; 返回当前冷却剩余秒数。

        未传 ``policy`` 时按「无 retry 配置 = 不重试、不冷却」契约仅计数，
        防止调用方漏传 policy 时意外产生 30s 默认冷却。
        """
        pol = policy if policy is not None else _no_retry_policy()
        now = self._clock()
        ra = None if retry_after is None else max(0.0, float(retry_after))
        cooldown = max(float(pol.cooldown_seconds), ra or 0.0)
        cooldown = min(max(cooldown, 0.0), float(pol.max_cooldown_seconds))
        with self._lock:
            entry = self._entry(provider)
            entry["hits_429"] += 1
            entry["last_retry_after_s"] = None if ra is None else round(ra, 3)
            if cooldown > 0:
                entry["cooldown_until"] = max(
                    entry["cooldown_until"], now + cooldown
                )
                entry["gen"] = int(entry.get("gen", 0)) + 1
            return max(0.0, entry["cooldown_until"] - now)

    def record_success(self, provider: str, *, token: int | None = None) -> None:
        """2xx 成功 → 清除冷却（计数保留供观测/审计）。

        ``token`` 为请求开始时的代际：若期间已有新的 429 建立冷却（代际变更），
        旧请求的成功响应不得清掉新冷却；不传 token 保持手动复位语义。
        """
        with self._lock:
            entry = self._state.get(provider)
            if entry is None:
                return
            if token is not None and int(entry.get("gen", 0)) != token:
                return
            entry["cooldown_until"] = 0.0

    def cooldown_remaining(self, provider: str) -> float:
        now = self._clock()
        with self._lock:
            entry = self._state.get(provider)
            if entry is None:
                return 0.0
            return max(0.0, entry["cooldown_until"] - now)

    def is_cooling_down(self, provider: str) -> bool:
        return self.cooldown_remaining(provider) > 0

    def mark_skipped(self, provider: str) -> None:
        """真实路由因 429 冷却跳过该 provider（拒绝 ≠ 失败，仅计数）。"""
        with self._lock:
            self._entry(provider)["skipped_calls"] += 1

    def reset(self, provider: str | None = None) -> None:
        with self._lock:
            if provider is None:
                self._state.clear()
            else:
                self._state.pop(provider, None)

    def snapshot(self, provider: str) -> dict[str, Any]:
        now = self._clock()
        with self._lock:
            entry = self._state.get(provider)
            if entry is None:
                return {
                    "hits_429": 0,
                    "skipped_calls": 0,
                    "cooldown_remaining_s": 0.0,
                    "last_retry_after_s": None,
                }
            remaining = max(0.0, entry["cooldown_until"] - now)
            return {
                "hits_429": entry["hits_429"],
                "skipped_calls": entry["skipped_calls"],
                "cooldown_remaining_s": round(remaining, 1),
                "last_retry_after_s": entry["last_retry_after_s"],
            }

    def snapshot_all(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            providers = list(self._state)
        return {p: self.snapshot(p) for p in providers}


_default_tracker = RateLimitTracker()


def get_rate_limit_tracker() -> RateLimitTracker:
    return _default_tracker


def reset_rate_limit_tracker() -> None:
    _default_tracker.reset()


def reset_rate_limit_state(provider: str) -> None:
    """基线复位钩子（与 provider_health 同步复位同模式）。"""
    _default_tracker.reset(provider)


def _header_value(resp: Any, name: str) -> Any:
    headers = getattr(resp, "headers", None)
    if headers is None:
        return None
    try:
        value = headers.get(name)
        if value is None:
            value = headers.get(name.lower())
        return value
    except Exception:
        return None


def response_retry_delay(
    provider: str,
    resp: Any,
    attempt: int,
    cfg: Any = None,
    *,
    tracker: RateLimitTracker | None = None,
    raise_on_error: bool = False,
    token: int | None = None,
) -> float | None:
    """记录一次 HTTP 响应并返回下次 429 重试等待秒数 (None = 不再重试)。

    仅 2xx 成功响应清除冷却（带请求代际 token 栅栏）；4xx/5xx 等非 429 错误
    不清除已建立的冷却。429 响应记录命中/冷却后按策略返回等待秒数（超过
    重试次数或 Retry-After 过大时为 None）。``raise_on_error=True`` 时对
    非 429 错误响应与最终 429 调 ``resp.raise_for_status()``。供需要把 HTTP
    调用保留在调用方函数体内（AST 凭据出站门禁可见）的场景内联使用。
    """
    tr = tracker or get_rate_limit_tracker()
    status = getattr(resp, "status_code", 0)
    if status != 429:
        if isinstance(status, int) and 200 <= status < 300:
            tr.record_success(provider, token=token)
        if raise_on_error:
            resp.raise_for_status()
        return None
    policy = policy_for(cfg)
    retry_after = parse_retry_after(_header_value(resp, "Retry-After"))
    tr.record_429(provider, retry_after=retry_after, policy=policy)
    delay = retry_delay(attempt, policy, retry_after)
    if delay is None and raise_on_error:
        resp.raise_for_status()
    return delay


def _is_cancelled_event(event: Any) -> bool:
    if event is None:
        return False
    try:
        if hasattr(event, "is_set") and callable(event.is_set):
            return bool(event.is_set())
        if hasattr(event, "cancelled") and callable(event.cancelled):
            return bool(event.cancelled())
        return bool(getattr(event, "_cancelled", False))
    except Exception:
        return False


async def wait_for_retry_async(
    provider: str,
    resp: Any,
    attempt: int,
    cfg: Any = None,
    *,
    tracker: RateLimitTracker | None = None,
    raise_on_error: bool = False,
    sleep: Callable[[float], Awaitable[Any]] | None = None,
    token: int | None = None,
    cancel_event: Any = None,
    deadline: float | None = None,
) -> bool:
    """记录响应并在 429 时等待一次重试; 返回 True 表示调用方应继续循环。

    ``cancel_event`` 触发或到达 ``deadline``（monotonic）时不再等待/重试。
    """
    if _is_cancelled_event(cancel_event):
        return False
    delay = response_retry_delay(
        provider, resp, attempt, cfg,
        tracker=tracker, raise_on_error=raise_on_error, token=token,
    )
    if delay is None:
        return False
    if _is_cancelled_event(cancel_event):
        return False
    if deadline is not None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        delay = min(delay, remaining)
    sleeper = sleep or _async_sleep
    if cancel_event is not None and hasattr(cancel_event, "wait"):
        sleep_task = asyncio.ensure_future(sleeper(delay))
        wait_task = asyncio.ensure_future(cancel_event.wait())
        done, pending = await asyncio.wait(
            {sleep_task, wait_task}, return_when=asyncio.FIRST_COMPLETED
        )
        for task in pending:
            task.cancel()
        if wait_task in done and _is_cancelled_event(cancel_event):
            return False
        if sleep_task in done:
            sleep_task.result()
            return not _is_cancelled_event(cancel_event)
        return False
    await sleeper(delay)
    return not _is_cancelled_event(cancel_event)


def wait_for_retry_sync(
    provider: str,
    resp: Any,
    attempt: int,
    cfg: Any = None,
    *,
    tracker: RateLimitTracker | None = None,
    raise_on_error: bool = False,
    sleep: Callable[[float], Any] | None = None,
    token: int | None = None,
    deadline: float | None = None,
) -> bool:
    """``wait_for_retry_async`` 的同步版本 (AIService 直调路径)。"""
    delay = response_retry_delay(
        provider, resp, attempt, cfg,
        tracker=tracker, raise_on_error=raise_on_error, token=token,
    )
    if delay is None:
        return False
    if deadline is not None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        delay = min(delay, remaining)
    (sleep or _sleep)(delay)
    return True


async def request_with_429_retry(
    make_request: Callable[[], Awaitable[Any]],
    *,
    provider: str,
    cfg: Any = None,
    raise_on_error: bool = True,
    tracker: RateLimitTracker | None = None,
    sleep: Callable[[float], Awaitable[Any]] | None = None,
) -> Any:
    """执行异步 HTTP 请求; 429 时记录冷却并按配置短重试。

    ``raise_on_error=True`` (gateway / AIService): 最终仍 429 调
    ``resp.raise_for_status()`` 上抛, 由调用方 fallback。
    ``raise_on_error=False`` (image_service): 返回最终 429 响应, 沿用现有状态码
    处理分支与错误文案。
    """
    tr = tracker or get_rate_limit_tracker()
    sleeper = sleep or _async_sleep
    retries = 0
    while True:
        token = tr.begin_request(provider)
        resp = await make_request()
        delay = response_retry_delay(
            provider, resp, retries, cfg,
            tracker=tr, raise_on_error=raise_on_error, token=token,
        )
        if delay is None:
            return resp
        retries += 1
        await sleeper(delay)


def request_sync_with_429_retry(
    make_request: Callable[[], Any],
    *,
    provider: str,
    cfg: Any = None,
    raise_on_error: bool = True,
    tracker: RateLimitTracker | None = None,
    sleep: Callable[[float], Any] | None = None,
) -> Any:
    """``request_with_429_retry`` 的同步版本 (AIService evaluate/gate_detect)。"""
    tr = tracker or get_rate_limit_tracker()
    sleeper = sleep or _sleep
    retries = 0
    while True:
        token = tr.begin_request(provider)
        resp = make_request()
        delay = response_retry_delay(
            provider, resp, retries, cfg,
            tracker=tr, raise_on_error=raise_on_error, token=token,
        )
        if delay is None:
            return resp
        retries += 1
        sleeper(delay)


def _maybe_record_429(
    provider: str | None,
    exc: BaseException,
    cfg: Any = None,
    *,
    tracker: RateLimitTracker | None = None,
) -> bool:
    """流式等异常路径: 若异常响应为 429 则记录计数与冷却（不内联重试）。"""
    if not provider:
        return False
    try:
        resp = getattr(exc, "response", None)
        if resp is None or getattr(resp, "status_code", None) != 429:
            return False
        retry_after = parse_retry_after(_header_value(resp, "Retry-After"))
        tr = tracker or get_rate_limit_tracker()
        tr.record_429(provider, retry_after=retry_after, policy=policy_for(cfg))
        return True
    except Exception:
        return False


try:  # 基线写入时同进程复位冷却（与 provider_health 同钩子机制）
    from backend.services.llm_usage_stats import register_baseline_reset_hook

    register_baseline_reset_hook(reset_rate_limit_state)
except Exception:  # noqa: S110  # 导入期异常不影响限流主功能
    pass


__all__ = [
    "RateLimitTracker",
    "RetryPolicy",
    "_maybe_record_429",
    "get_rate_limit_tracker",
    "parse_retry_after",
    "policy_for",
    "request_sync_with_429_retry",
    "request_with_429_retry",
    "reset_rate_limit_state",
    "reset_rate_limit_tracker",
    "response_retry_delay",
    "retry_delay",
    "wait_for_retry_async",
    "wait_for_retry_sync",
]