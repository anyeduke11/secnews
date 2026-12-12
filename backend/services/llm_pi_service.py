"""pi CLI 真实 LLM 适配层 (v0.8.12)。

背景: v0.8.12 要求「资讯 → 知识 → 行动指南」全链路由 AI 自主推进。线上
``agent_engine`` 因 ``AGENT_ENGINE_TOKEN`` 缺失 fail-closed, ``ai_hub`` 上游
(agnes 401 / sensenova 429) 不可用, 当前唯一可用的真实 LLM 通道是本地 ``pi``
CLI。本模块把 pi 子进程封装成统一的 ``call(prompt) -> str`` 接口, 供工作台
自动推进器与消融实验注入使用。

边界 (owner 裁决):
- **不改 ai_hub 内部** (``gateway._try_order`` / ``service._resolve_provider`` 红线)。
- 本模块是编排层的旁路通道, 不替代 ai_hub; 调用方决定是否使用。
- 串行执行 (全局锁) + 超时 + 调用计数; 失败 fail-loud 抛异常, 由调用方决策。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from typing import Any

from backend.logging_config import logger

_BIN = os.environ.get("HOTSPOT_PI_BIN", "pi")
_DEFAULT_TIMEOUT = float(os.environ.get("HOTSPOT_PI_TIMEOUT", "180"))
_THINKING = os.environ.get("HOTSPOT_PI_THINKING", "off")

_LOCK = threading.Lock()
_state = {"calls": 0, "failures": 0, "last_error": ""}


def _record_usage(
    *,
    ok: bool,
    latency_ms: float,
    prompt: str,
    response: str | None = None,
    error: str | None = None,
) -> None:
    """v0.10.0 FR-6: pi 旁路记账（provider=pi），失败只 log 不阻塞主链。

    - ``cost_usd=0.0``: 本地 CLI 无计费, 不得按云端默认费率估算;
    - 同时写 ProviderHealth: pi 必须出现在健康面板（此前旁路永远不可见）;
    - 两段各自 try/except: 记账失败不能连带跳过健康记录。
    """
    try:
        from backend.services.ai_hub.usage import record_llm_call

        record_llm_call(
            provider="pi",
            model=_BIN,
            task="pi_bypass",
            prompt=prompt,
            response=response,
            cost_usd=0.0,
            latency_ms=latency_ms,
            ok=ok,
            error=error,
            scene="pi_bypass",
            config_source="pi_cli",
            key_source="none",
        )
    except Exception:
        logger.debug("llm_pi usage record failed", exc_info=True)
    try:
        from backend.services.ai_hub.provider_health import get_provider_health

        get_provider_health().record("pi", ok)
    except Exception:
        logger.debug("llm_pi provider health record failed", exc_info=True)


class PiUnavailable(RuntimeError):
    """pi CLI 不可用或调用失败。"""


def available() -> bool:
    """pi 可执行文件是否在 PATH 中。"""
    return shutil.which(_BIN) is not None


def call_count() -> dict[str, Any]:
    """累计调用/失败计数 (供实验报告统计真实 LLM 调用量)。"""
    return dict(_state)


def call(prompt: str, *, timeout: float | None = None) -> str:
    """调用 pi 生成文本。串行执行, 失败抛 :class:`PiUnavailable`。

    v0.10.0 FR-6: 每次调用（成功/失败）都写 ``llm_usage_log``（provider=pi），
    与 ai_hub 同口径记账 —— 旁路不再是无账黑洞；记账失败只 debug, 不阻塞主链。
    """
    if not prompt or not prompt.strip():
        raise PiUnavailable("空 prompt")
    if not available():
        raise PiUnavailable(f"pi 不可执行: {_BIN}")

    argv = [
        _BIN, "-p", "--mode", "text", "--no-tools",
        "--thinking", _THINKING, prompt,
    ]
    to = _DEFAULT_TIMEOUT if timeout is None else timeout
    started = time.monotonic()

    def _elapsed() -> float:
        return round((time.monotonic() - started) * 1000, 1)

    with _LOCK:
        _state["calls"] += 1
        try:
            proc = subprocess.run(
                argv, capture_output=True, text=True, timeout=to, check=False,
            )
        except subprocess.TimeoutExpired as e:
            _state["failures"] += 1
            _state["last_error"] = f"timeout {to}s"
            _record_usage(ok=False, latency_ms=_elapsed(), prompt=prompt,
                          error=_state["last_error"])
            raise PiUnavailable(f"pi 超时 {to}s") from e
        except OSError as e:
            _state["failures"] += 1
            _state["last_error"] = str(e)
            _record_usage(ok=False, latency_ms=_elapsed(), prompt=prompt,
                          error=_state["last_error"])
            raise PiUnavailable(f"pi 启动失败: {e}") from e

        if proc.returncode != 0:
            _state["failures"] += 1
            err = (proc.stderr or proc.stdout or "").strip()[:300]
            _state["last_error"] = f"exit {proc.returncode}: {err}"
            _record_usage(ok=False, latency_ms=_elapsed(), prompt=prompt,
                          error=_state["last_error"])
            raise PiUnavailable(f"pi 退出码 {proc.returncode}: {err}")

    out = (proc.stdout or "").strip()
    if not out:
        _state["failures"] += 1
        _state["last_error"] = "empty stdout"
        _record_usage(ok=False, latency_ms=_elapsed(), prompt=prompt,
                      error="empty stdout")
        raise PiUnavailable("pi 返回空")
    _record_usage(ok=True, latency_ms=_elapsed(), prompt=prompt, response=out)
    logger.debug(f"llm_pi call ok: {len(out)} chars")
    return out


def parse_json(text: str) -> dict[str, Any] | None:
    """从模型输出剥离 ``` 围栏并取首个平衡 ``{...}``; 失败返回 None。"""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # 去掉首行围栏标记
        nl = cleaned.find("\n")
        if nl >= 0:
            cleaned = cleaned[nl + 1:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    start = cleaned.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    escaped = False
    for idx in range(start, len(cleaned)):
        ch = cleaned[idx]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(cleaned[start: idx + 1])
                except json.JSONDecodeError:
                    return None
    return None


def call_json(prompt: str, *, timeout: float | None = None) -> dict[str, Any] | None:
    """调用 pi 并解析为 JSON 对象; 解析失败返回 None (保留原始输出计数)。"""
    return parse_json(call(prompt, timeout=timeout))